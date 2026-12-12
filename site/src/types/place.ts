/** A place as GET /public/places returns it. Hosts publish these from the peg. */
export type ApiCategory =
  | 'Food'
  | 'Artisan'
  | 'Culture'
  | 'Nature'
  | 'Guide'
  | 'Supermarket'
  | 'Market'

export interface ApiPlace {
  id: string
  name: string
  tagline: string
  description: string
  category: ApiCategory
  neighborhood: string
  latitude: number
  longitude: number
  meeting_point: string
  languages: string
  momo_pay_code: string
  /** The host's public phone, + and digits, or "". */
  phone?: string
  photos: string[]
  rating: number | null
  /** Reviews from tourists the host checked in. */
  review_count?: number
}

export type PlaceCategory =
  | 'Food & Restaurants'
  | 'Artisans'
  | 'Culture'
  | 'Nature & Hikes'
  | 'Local Guides'
  | 'Supermarkets'
  | 'Local Markets'

export interface Place {
  id: string
  title: string
  tagline: string
  description: string
  apiCategory: ApiCategory
  category: PlaceCategory
  neighborhood: string
  coordinates: readonly [longitude: number, latitude: number]
  meetingPoint: string
  languages: string[]
  hasMomo: boolean
  phone: string
  photos: string[]
  rating: number | null
  reviewCount: number
}

/** A booking request the API accepted, kept on this device for Saved visits. */
export interface BookingRecord {
  reference: string
  placeId: string
  placeTitle: string
  visitDate: string
  guestCount: number
  payWithMomo: string
  createdAt: string
  status: 'requested'
}
