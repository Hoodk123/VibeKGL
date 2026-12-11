export type ExperienceCategory =
  | 'Local Homes & Food'
  | 'Artisans & Culture'
  | 'Nature & Hikes'
  | 'Local Guides'

export type CurrencyCode = 'USD' | 'RWF'

export interface ReviewRating {
  id: string
  reviewerName: string
  rating: number
  category: 'hospitality' | 'authenticity' | 'safety'
  comment: string
  fixtureLabel: 'DEMO REVIEW'
}

export interface ExperienceHost {
  id: string
  title: string
  category: ExperienceCategory
  neighborhood: string
  district: string
  durationMinutes: number
  coordinates: readonly [longitude: number, latitude: number]
  coordinatePrecision: 'neighborhood' | 'named-place'
  coordinateSourceUrl: string
  description: string
  host: {
    name: string
    role: string
    bio: string
    languages: readonly string[]
    fixtureLabel: 'DEMO HOST'
  }
  photo: {
    url: string
    alt: string
    source: 'Pexels'
    fixtureLabel: 'ILLUSTRATIVE PHOTO'
  }
  price: {
    amount: number
    currency: CurrencyCode
  }
  ratings: {
    overall: number
    reviewCount: number
    trustScore: number
    hospitality: number
    authenticity: number
    safety: number
  }
  reviews: readonly ReviewRating[]
  includes: readonly string[]
  fixtureLabel: 'DEMO FIXTURE — NOT A REAL LISTING'
}

export interface BookingRecord {
  id: string
  bookingCode: string
  experienceId: string
  visitDate: string
  guestCount: number
  amount: number
  currency: CurrencyCode
  tipAmount: number
  tipCurrency: CurrencyCode
  createdAt: string
  status: 'sandbox-requested'
  fixtureLabel: 'SANDBOX — NO PAYMENT TAKEN'
}
