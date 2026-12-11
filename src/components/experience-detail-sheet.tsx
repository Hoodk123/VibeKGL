import { Bookmark, CalendarDays, ExternalLink, Languages, MapPin, Star } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { formatExperiencePrice } from '@/lib/format-price'
import type { BookingRecord, ExperienceHost } from '@/types/experience'

interface ExperienceDetailSheetProps {
  experience: ExperienceHost | null
  open: boolean
  isSaved: boolean
  bookings: readonly BookingRecord[]
  onOpenChange: (open: boolean) => void
  onToggleSaved: (experienceId: string) => void
  onBook: () => void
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
}: ExperienceDetailSheetProps) {
  const relatedBookings = experience
    ? bookings.filter((booking) => booking.experienceId === experience.id)
    : []

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      {experience && (
        <SheetContent side="right" className="detail-sheet-content">
          <div className="detail-sheet-scroll">
            <SheetHeader className="detail-sheet-header">
              <SheetTitle className="detail-title">{experience.title}</SheetTitle>
              <SheetDescription className="detail-summary">
                {experience.neighborhood}, {experience.district} ·{' '}
                {experience.durationMinutes} minutes
              </SheetDescription>
            </SheetHeader>

            <div className="detail-photo-wrap">
              <img src={experience.photo.url} alt={experience.photo.alt} />
              <span>Illustrative · {experience.photo.source} · demo listing</span>
            </div>

            <div className="detail-content">
              <p className="detail-fixture-note">
                Demo host and sample experience · not a verified listing
              </p>
              <p className="detail-description">{experience.description}</p>

              <div className="detail-price-row">
                <span>Sample price per guest</span>
                <strong>{formatExperiencePrice(experience.price)}</strong>
              </div>

              <section className="detail-section" aria-labelledby="detail-host-heading">
                <div className="detail-section-heading">
                  <h3 id="detail-host-heading">Your host</h3>
                  <span className="demo-host-tag">DEMO HOST</span>
                </div>
                <p className="detail-host-name">
                  {experience.host.name} <span>· {experience.host.role}</span>
                </p>
                <p className="detail-body-copy">{experience.host.bio}</p>
                <p className="detail-languages">
                  <Languages aria-hidden="true" size={15} />
                  <span>{experience.host.languages.join(', ')}</span>
                </p>
              </section>

              <section className="detail-section" aria-labelledby="detail-rating-heading">
                <div className="detail-section-heading">
                  <h3 id="detail-rating-heading">Sample trust breakdown</h3>
                  <span className="detail-overall-rating">
                    <Star aria-hidden="true" size={14} fill="currentColor" />
                    {experience.ratings.overall.toFixed(1)}
                  </span>
                </div>
                <p className="detail-trust-score">
                  VibeKGL Trust Score {experience.ratings.trustScore} · demo only ·{' '}
                  {experience.ratings.reviewCount} sample reviews
                </p>
                <dl className="detail-rating-list">
                  <div>
                    <dt>Hospitality</dt>
                    <dd>{experience.ratings.hospitality.toFixed(1)}</dd>
                  </div>
                  <div>
                    <dt>Authenticity</dt>
                    <dd>{experience.ratings.authenticity.toFixed(1)}</dd>
                  </div>
                  <div>
                    <dt>Safety & comfort</dt>
                    <dd>{experience.ratings.safety.toFixed(1)}</dd>
                  </div>
                </dl>
                {experience.reviews[0] && (
                  <blockquote className="detail-review">
                    <p>“{experience.reviews[0].comment}”</p>
                    <footer>
                      {experience.reviews[0].reviewerName} · DEMO REVIEW
                    </footer>
                  </blockquote>
                )}
              </section>

              <section className="detail-section" aria-labelledby="detail-includes-heading">
                <h3 id="detail-includes-heading">What’s included</h3>
                <ul className="detail-includes-list">
                  {experience.includes.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </section>

              <section className="detail-location-note" aria-label="Approximate location">
                <MapPin aria-hidden="true" size={16} />
                <p>
                  Map pin shows a named public place or neighborhood area, not a host
                  address.
                </p>
              </section>

              {relatedBookings.length > 0 && (
                <section className="detail-section" aria-labelledby="detail-bookings-heading">
                  <h3 id="detail-bookings-heading">Saved sandbox references</h3>
                  {relatedBookings.map((booking) => (
                    <div className="detail-booking-ref" key={booking.id}>
                      <CalendarDays aria-hidden="true" size={16} />
                      <div>
                        <strong>{booking.bookingCode}</strong>
                        <span>
                          {formatVisitDate(booking.visitDate)} · {booking.guestCount}{' '}
                          {booking.guestCount === 1 ? 'guest' : 'guests'} · no payment taken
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
                Book / Tip · Sandbox
              </Button>
            </div>
            <a
              className="detail-directions-link"
              href={`https://www.google.com/maps/dir/?api=1&destination=${experience.coordinates[1]},${experience.coordinates[0]}`}
              target="_blank"
              rel="noreferrer"
            >
              <MapPin aria-hidden="true" size={15} />
              Directions to approximate point
              <ExternalLink aria-hidden="true" size={13} />
            </a>
          </SheetFooter>
        </SheetContent>
      )}
    </Sheet>
  )
}
