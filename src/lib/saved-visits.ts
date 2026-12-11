import type { BookingRecord, CurrencyCode } from '@/types/experience'

export interface SavedVisitCollection {
  version: 1
  experienceIds: string[]
  bookings: BookingRecord[]
}

export type SavedVisitLoadError = 'invalid' | 'unavailable'

export interface SavedVisitLoadResult {
  data: SavedVisitCollection
  error: SavedVisitLoadError | null
}

const STORAGE_KEY = 'vibekgl:saved-visits:v1'

function emptyCollection(): SavedVisitCollection {
  return { version: 1, experienceIds: [], bookings: [] }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isCurrencyCode(value: unknown): value is CurrencyCode {
  return value === 'USD' || value === 'RWF'
}

function isBookingRecord(value: unknown): value is BookingRecord {
  if (!isRecord(value)) return false

  return (
    typeof value.id === 'string' &&
    typeof value.bookingCode === 'string' &&
    typeof value.experienceId === 'string' &&
    typeof value.visitDate === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(value.visitDate) &&
    Number.isSafeInteger(value.guestCount) &&
    Number(value.guestCount) > 0 &&
    typeof value.amount === 'number' &&
    Number.isFinite(value.amount) &&
    value.amount >= 0 &&
    isCurrencyCode(value.currency) &&
    typeof value.tipAmount === 'number' &&
    Number.isFinite(value.tipAmount) &&
    value.tipAmount >= 0 &&
    isCurrencyCode(value.tipCurrency) &&
    typeof value.createdAt === 'string' &&
    value.status === 'sandbox-requested' &&
    value.fixtureLabel === 'SANDBOX — NO PAYMENT TAKEN'
  )
}

function isSavedVisitCollection(value: unknown): value is SavedVisitCollection {
  return (
    isRecord(value) &&
    value.version === 1 &&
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
        version: 1,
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
