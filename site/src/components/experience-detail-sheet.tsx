import { useState } from 'react'
import { Bookmark, CalendarDays, ExternalLink, Languages, MapPin, Navigation, Phone, Star } from 'lucide-react'
import { CategoryTile } from '@/components/category-tile'
import { Button } from '@/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import type { BookingRecord, Place } from '@/types/place'

interface ExperienceDetailSheetProps {
  experience: Place | null
  open: boolean
  isSaved: boolean
  bookings: readonly BookingRecord[]
  onOpenChange: (open: boolean) => void
  onToggleSaved: (experienceId: string) => void
  onBook: () => void
  /** Live straight-line distance, such as "1.2 km", when the visitor is located. */
  distanceLabel?: string | null
  /** Draws a live route on the Explore map; absent outside Explore. */
  onRoute?: () => void
}

function formatVisitDate(visitDate: string) {
  const [year, month, day] = visitDate.split('-').map(Number)
  return new Intl.DateTimeFormat('en', {
    dateStyle: 'medium',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)))
}

export function ExperienceDetailSheet({
  experience,
  open,
  isSaved,
  bookings,
  onOpenChange,
  onToggleSaved,
  onBook,
  distanceLabel = null,
  onRoute,
}: ExperienceDetailSheetProps) {
  const [failedPhoto, setFailedPhoto] = useState('')
  const relatedBookings = experience
    ? bookings.filter((booking) => booking.placeId === experience.id)
    : []

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      {experience && (
        <SheetContent side="right" className="detail-sheet-content">
          <div className="detail-sheet-scroll">
            <SheetHeader className="detail-sheet-header">
              <SheetTitle className="detail-title">{experience.title}</SheetTitle>
              <SheetDescription className="detail-summary">
                {experience.category} · {experience.neighborhood}
              </SheetDescription>
            </SheetHeader>

            <div className="detail-photo-wrap">
              {experience.photos[0] && failedPhoto !== experience.photos[0] ? (
                <img
                  onError={() => setFailedPhoto(experience.photos[0])}
                  src={experience.photos[0]}
                  alt={`${experience.title}, photo shared by the host.`}
                  referrerPolicy="no-referrer"
                />
              ) : (
                <CategoryTile place={experience} size={28} />
              )}
            </div>

            <div className="detail-content">
              {experience.tagline !== '' && (
                <p className="detail-fixture-note">{experience.tagline}</p>
              )}
              {experience.description !== '' && (
                <p className="detail-description">{experience.description}</p>
              )}

              {experience.rating !== null && (
                <div className="detail-price-row">
                  <span>Visitor rating</span>
                  <strong className="detail-overall-rating">
                    <Star aria-hidden="true" size={14} fill="currentColor" />
                    {experience.rating.toFixed(1)}
                    {experience.reviewCount > 0 &&
                      ` · ${experience.reviewCount} verified ${experience.reviewCount === 1 ? 'visit' : 'visits'}`}
                  </strong>
                </div>
              )}

              {experience.languages.length > 0 && (
                <section className="detail-section" aria-labelledby="detail-host-heading">
                  <h3 id="detail-host-heading">Languages</h3>
                  <p className="detail-languages">
                    <Languages aria-hidden="true" size={15} />
                    <span>{experience.languages.join(', ')}</span>
                  </p>
                </section>
              )}

              {experience.phone !== '' && (
                <a className="detail-call-host" href={`tel:${experience.phone}`}>
                  <Phone aria-hidden="true" size={16} />
                  Call the host · {experience.phone}
                </a>
              )}

              <section className="detail-location-note" aria-label="Meeting point">
                <MapPin aria-hidden="true" size={16} />
                <p>
                  {experience.meetingPoint !== ''
                    ? `Meet at ${experience.meetingPoint}. `
                    : ''}
                  The pin shows a public meeting point, not a host address.
                </p>
              </section>

              {relatedBookings.length > 0 && (
                <section className="detail-section" aria-labelledby="detail-bookings-heading">
                  <h3 id="detail-bookings-heading">Your requests</h3>
                  {relatedBookings.map((booking) => (
                    <div className="detail-booking-ref" key={booking.reference}>
                      <CalendarDays aria-hidden="true" size={16} />
                      <div>
                        <strong>{booking.reference}</strong>
                        <span>
                          {formatVisitDate(booking.visitDate)} · {booking.guestCount}{' '}
                          {booking.guestCount === 1 ? 'guest' : 'guests'} · awaiting the host
                        </span>
                      </div>
                    </div>
                  ))}
                </section>
              )}
            </div>
          </div>

          <SheetFooter className="detail-sheet-footer">
            <div className="detail-action-row">
              <Button
                type="button"
                variant="outline"
                className="detail-save-button"
                aria-pressed={isSaved}
                onClick={() => onToggleSaved(experience.id)}
              >
                <Bookmark aria-hidden="true" size={16} fill={isSaved ? 'currentColor' : 'none'} />
                {isSaved ? 'Saved' : 'Save visit'}
              </Button>
              <Button type="button" className="detail-book-button" onClick={onBook}>
                Request a visit
              </Button>
            </div>
            {onRoute && (
              <Button type="button" variant="outline" className="detail-route-button" onClick={onRoute}>
                <Navigation aria-hidden="true" size={15} />
                Route on the map
                {distanceLabel && <span className="detail-route-distance">{distanceLabel} away</span>}
              </Button>
            )}
            <a
              className="detail-directions-link"
              href={`https://www.google.com/maps/dir/?api=1&destination=${experience.coordinates[1]},${experience.coordinates[0]}`}
              target="_blank"
              rel="noreferrer"
            >
              <MapPin aria-hidden="true" size={15} />
              {onRoute ? 'Or open in Google Maps' : 'Directions to the meeting point'}
              <ExternalLink aria-hidden="true" size={13} />
            </a>
          </SheetFooter>
        </SheetContent>
      )}
    </Sheet>
  )
}
