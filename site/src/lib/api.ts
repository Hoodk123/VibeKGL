import type { ApiCategory, ApiPlace, Place, PlaceCategory } from '@/types/place'

const API_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/+$/, '')

export const categoryLabels: Record<ApiCategory, PlaceCategory> = {
  Food: 'Food & Restaurants',
  Artisan: 'Artisans',
  Culture: 'Culture',
  Nature: 'Nature & Hikes',
  Guide: 'Local Guides',
  Supermarket: 'Supermarkets',
  Market: 'Local Markets',
}

/** An error the API explained: `title` comes from its RFC 9457 problem body. */
export class ApiError extends Error {
  status: number
  constructor(status: number, title: string) {
    super(title)
    this.status = status
  }
}

async function problemTitle(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (typeof body === 'object' && body !== null) {
      const title = (body as { title?: unknown }).title
      if (typeof title === 'string' && title.trim() !== '') return title
      if ('detail' in body) return 'Some details are not valid. Check the form and try again.'
    }
  } catch {
    // not JSON: fall through to a generic message
  }
  return `The request failed (${response.status}). Please try again.`
}

function requireApi() {
  if (API_URL === '') {
    throw new ApiError(0, 'The site is not connected to the VibeKGL API (VITE_API_URL is not set).')
  }
}

function toPlace(raw: ApiPlace): Place | null {
  const label = categoryLabels[raw.category]
  if (!label || !Number.isFinite(raw.latitude) || !Number.isFinite(raw.longitude)) return null
  return {
    id: raw.id,
    title: raw.name,
    tagline: raw.tagline ?? '',
    description: raw.description ?? '',
    apiCategory: raw.category,
    category: label,
    neighborhood: raw.neighborhood?.trim() || 'Kigali',
    coordinates: [raw.longitude, raw.latitude],
    meetingPoint: raw.meeting_point ?? '',
    languages: (raw.languages ?? '')
      .split(',')
      .map((item) => item.trim())
      .filter((item) => item !== ''),
    hasMomo: (raw.momo_pay_code ?? '') !== '',
    phone: /^\+?\d{7,15}$/.test(raw.phone ?? '') ? (raw.phone as string) : '',
    photos: (raw.photos ?? []).filter((url) => url.startsWith('https://')),
    rating: typeof raw.rating === 'number' ? raw.rating : null,
    reviewCount: typeof raw.review_count === 'number' ? raw.review_count : 0,
  }
}

export async function fetchPlaces(signal?: AbortSignal): Promise<Place[]> {
  requireApi()
  let response: Response
  try {
    response = await fetch(`${API_URL}/public/places`, { signal })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'The VibeKGL API did not answer. Check your connection and try again.')
  }
  if (!response.ok) throw new ApiError(response.status, await problemTitle(response))
  const body = (await response.json()) as { places?: ApiPlace[] }
  return (body.places ?? []).map(toPlace).filter((place): place is Place => place !== null)
}

export interface BookingRequest {
  place_id: string
  tourist_name: string
  email: string
  phone: string
  country: string
  visit_date: string
  guests: number
  notes: string
  website: string
}

export interface BookingResponse {
  status: string
  reference?: string
  /** True when the request went straight into the host's Workpeg bookings. */
  delivered?: boolean
  pay_with_momo?: string
}

export interface BookingStatus {
  reference: string
  experience?: string
  visit_date?: string
  /** The host has it in their bookings (live, or collected by the host). */
  with_host: boolean
  delivered_via: 'live' | 'collect' | null
  /** The host checked the tourist in, so they may review the visit. */
  checked_in: boolean
  reviewed: boolean
}

export interface ReviewRequest {
  rating: number
  comment: string
  recommend: boolean
}

/** A review of a visit the host checked in. Throws ApiError with the API's words. */
export async function postReview(reference: string, body: ReviewRequest): Promise<void> {
  requireApi()
  let response: Response
  try {
    response = await fetch(`${API_URL}/public/bookings/${encodeURIComponent(reference)}/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'The VibeKGL API did not answer. Check your connection and try again.')
  }
  if (!response.ok) throw new ApiError(response.status, await problemTitle(response))
}

/** Whether the host has a request yet. A 404 means the request expired. */
export async function fetchBookingStatus(
  reference: string,
  signal?: AbortSignal,
): Promise<BookingStatus | null> {
  requireApi()
  const response = await fetch(`${API_URL}/public/bookings/${encodeURIComponent(reference)}`, {
    signal,
  })
  if (response.status === 404) return null
  if (!response.ok) throw new ApiError(response.status, await problemTitle(response))
  return (await response.json()) as BookingStatus
}

export async function postBooking(
  body: BookingRequest,
  idempotencyKey: string,
): Promise<BookingResponse> {
  requireApi()
  let response: Response
  try {
    response = await fetch(`${API_URL}/public/bookings`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': idempotencyKey,
      },
      body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'The VibeKGL API did not answer. Your request may not have been sent; try again.')
  }
  if (!response.ok) throw new ApiError(response.status, await problemTitle(response))
  return (await response.json()) as BookingResponse
}
