import type { BookingRecord } from '@/types/place'

export interface SavedVisitCollection {
  version: 2
  experienceIds: string[]
  bookings: BookingRecord[]
}

export type SavedVisitLoadError = 'invalid' | 'unavailable'

export interface SavedVisitLoadResult {
  data: SavedVisitCollection
  error: SavedVisitLoadError | null
}

// v2: real booking requests from the API. v1 held sandbox fixtures and is left alone.
const STORAGE_KEY = 'vibekgl:saved-visits:v2'

function emptyCollection(): SavedVisitCollection {
  return { version: 2, experienceIds: [], bookings: [] }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isBookingRecord(value: unknown): value is BookingRecord {
  if (!isRecord(value)) return false

  return (
    typeof value.reference === 'string' &&
    typeof value.placeId === 'string' &&
    typeof value.placeTitle === 'string' &&
    typeof value.visitDate === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(value.visitDate) &&
    Number.isSafeInteger(value.guestCount) &&
    Number(value.guestCount) > 0 &&
    typeof value.payWithMomo === 'string' &&
    typeof value.createdAt === 'string' &&
    value.status === 'requested'
  )
}

function isSavedVisitCollection(value: unknown): value is SavedVisitCollection {
  return (
    isRecord(value) &&
    value.version === 2 &&
    Array.isArray(value.experienceIds) &&
    value.experienceIds.every((id) => typeof id === 'string') &&
    Array.isArray(value.bookings) &&
    value.bookings.every(isBookingRecord)
  )
}

export function readSavedVisits(): SavedVisitLoadResult {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === null) return { data: emptyCollection(), error: null }

    const parsed: unknown = JSON.parse(stored)
    if (!isSavedVisitCollection(parsed)) {
      console.error('Saved visits data has an unsupported or invalid format.')
      return { data: emptyCollection(), error: 'invalid' }
    }

    return {
      data: {
        version: 2,
        experienceIds: [...new Set(parsed.experienceIds)],
        bookings: [...parsed.bookings],
      },
      error: null,
    }
  } catch (error) {
    console.error('Unable to read saved visits from local storage.', error)
    return { data: emptyCollection(), error: 'unavailable' }
  }
}

export function writeSavedVisits(data: SavedVisitCollection): boolean {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(data))
    return true
  } catch (error) {
    console.error('Unable to write saved visits to local storage.', error)
    return false
  }
}
