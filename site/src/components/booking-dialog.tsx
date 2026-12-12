import { useRef, useState, type FormEvent } from 'react'
import { CalendarDays, Check, Mail, Phone, User, Users } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { ApiError, postBooking } from '@/lib/api'
import { isMomoCode, momoDialHref, momoUssd } from '@/lib/momo'
import type { BookingRecord, Place } from '@/types/place'

interface BookingDialogProps {
  experience: Place
  open: boolean
  onOpenChange: (open: boolean) => void
  onBookingCreated: (booking: BookingRecord) => boolean
}

function getLocalDateInputValue() {
  const now = new Date()
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 10)
}

export function BookingDialog({
  experience,
  open,
  onOpenChange,
  onBookingCreated,
}: BookingDialogProps) {
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [country, setCountry] = useState('')
  const [visitDate, setVisitDate] = useState(getLocalDateInputValue())
  const [guestCountInput, setGuestCountInput] = useState('1')
  const [notes, setNotes] = useState('')
  const [website, setWebsite] = useState('') // honeypot: people never see or fill it
  const [booking, setBooking] = useState<BookingRecord | null>(null)
  const [wasSaved, setWasSaved] = useState(false)
  const [deliveredLive, setDeliveredLive] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  // One key per attempt: a retry of the same request reuses it, so the API
  // never records it twice. Any change to the form starts a new attempt.
  const attemptKey = useRef<string | null>(null)

  function edited<T>(setter: (value: T) => void) {
    return (value: T) => {
      attemptKey.current = null
      setter(value)
    }
  }

  function handleOpenChange(nextOpen: boolean) {
    if (sending) return
    if (!nextOpen) {
      attemptKey.current = null
      setBooking(null)
      setWasSaved(false)
      setDeliveredLive(false)
      setFormError(null)
      setVisitDate(getLocalDateInputValue())
      setGuestCountInput('1')
      setNotes('')
      setWebsite('')
    }
    onOpenChange(nextOpen)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sending) return
    const guestCount = Number(guestCountInput)

    if (name.trim() === '') {
      setFormError('Enter your name so the host knows who is coming.')
      return
    }
    if (email.trim() === '' && phone.trim() === '') {
      setFormError('Give an email or a phone number so the host can reply.')
      return
    }
    if (!visitDate || visitDate < getLocalDateInputValue()) {
      setFormError('Choose today or a future visit date.')
      return
    }
    if (!Number.isSafeInteger(guestCount) || guestCount < 1 || guestCount > 30) {
      setFormError('Enter a whole number of guests, from 1 to 30.')
      return
    }

    if (attemptKey.current === null) attemptKey.current = crypto.randomUUID()
    setSending(true)
    setFormError(null)
    try {
      const result = await postBooking(
        {
          place_id: experience.id,
          tourist_name: name.trim(),
          email: email.trim(),
          phone: phone.trim(),
          country: country.trim(),
          visit_date: visitDate,
          guests: guestCount,
          notes: notes.trim(),
          website,
        },
        attemptKey.current,
      )
      const nextBooking: BookingRecord = {
        reference: result.reference ?? '',
        placeId: experience.id,
        placeTitle: experience.title,
        visitDate,
        guestCount,
        payWithMomo: result.pay_with_momo ?? '',
        createdAt: new Date().toISOString(),
        status: 'requested',
      }
      attemptKey.current = null
      setDeliveredLive(result.delivered === true)
      setWasSaved(nextBooking.reference !== '' && onBookingCreated(nextBooking))
      setBooking(nextBooking)
    } catch (error) {
      setFormError(
        error instanceof ApiError
          ? error.message
          : 'Your request could not be sent. Please try again.',
      )
    } finally {
      setSending(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sandbox-dialog-content">
        {booking ? (
          <>
            <DialogHeader className="sandbox-dialog-header">
              <DialogTitle>Request sent</DialogTitle>
              <DialogDescription>
                {deliveredLive
                  ? 'Your request is already in the host’s booking list. They will contact you to confirm; it is not confirmed until they do.'
                  : 'Your request is saved and the host will see it soon. They will contact you to confirm; it is not confirmed until they do.'}
              </DialogDescription>
            </DialogHeader>
            {booking.reference !== '' && (
              <div className="booking-success" role="status">
                <span className="booking-success-icon">
                  <Check aria-hidden="true" size={18} />
                </span>
                <div>
                  <span>Reference</span>
                  <strong>{booking.reference}</strong>
                  {deliveredLive && <span>Delivered to the host live</span>}
                </div>
              </div>
            )}
            <dl className="booking-summary">
              <div>
                <dt>Experience</dt>
                <dd>{experience.title}</dd>
              </div>
              <div>
                <dt>Date · guests</dt>
                <dd>
                  {booking.visitDate} · {booking.guestCount}
                </dd>
              </div>
              {isMomoCode(booking.payWithMomo) && (
                <div>
                  <dt>MoMo Pay code</dt>
                  <dd>{booking.payWithMomo}</dd>
                </div>
              )}
            </dl>
            {isMomoCode(booking.payWithMomo) && (
              <>
                <p className="booking-sandbox-note">
                  Once the host confirms, pay them directly on MTN MoMo: dial{' '}
                  {momoUssd(booking.payWithMomo)} and quote your reference. VibeKGL does not hold
                  your money.
                </p>
                <a className="momo-pay-link" href={momoDialHref(booking.payWithMomo)}>
                  Pay with MoMo
                </a>
              </>
            )}
            <p className="booking-storage-note">
              {booking.reference === ''
                ? 'Request received.'
                : wasSaved
                  ? 'Saved on this device in your Saved visits tab.'
                  : 'This browser could not save it; note the reference above.'}
            </p>
            <Button type="button" className="booking-done-button" onClick={() => handleOpenChange(false)}>
              Done
            </Button>
          </>
        ) : (
          <>
            <DialogHeader className="sandbox-dialog-header">
              <DialogTitle>Request a visit</DialogTitle>
              <DialogDescription>
                {experience.title} · {experience.neighborhood}
              </DialogDescription>
            </DialogHeader>

            <form className="booking-form" onSubmit={handleSubmit} noValidate>
              <label className="booking-field" htmlFor="booking-name">
                <span>
                  <User aria-hidden="true" size={15} />
                  Your name
                </span>
                <Input
                  id="booking-name"
                  name="tourist_name"
                  autoComplete="name"
                  maxLength={120}
                  required
                  value={name}
                  onChange={(event) => edited(setName)(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-email">
                <span>
                  <Mail aria-hidden="true" size={15} />
                  Email
                </span>
                <Input
                  id="booking-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  maxLength={200}
                  value={email}
                  onChange={(event) => edited(setEmail)(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-phone">
                <span>
                  <Phone aria-hidden="true" size={15} />
                  Phone
                </span>
                <Input
                  id="booking-phone"
                  name="phone"
                  type="tel"
                  autoComplete="tel"
                  maxLength={40}
                  value={phone}
                  onChange={(event) => edited(setPhone)(event.target.value)}
                />
                <small>An email or a phone number is enough.</small>
              </label>

              <label className="booking-field" htmlFor="booking-country">
                <span>Country (optional)</span>
                <Input
                  id="booking-country"
                  name="country"
                  autoComplete="country-name"
                  maxLength={60}
                  value={country}
                  onChange={(event) => edited(setCountry)(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-date">
                <span>
                  <CalendarDays aria-hidden="true" size={15} />
                  Visit date
                </span>
                <Input
                  id="booking-date"
                  name="visit_date"
                  type="date"
                  min={getLocalDateInputValue()}
                  required
                  value={visitDate}
                  onChange={(event) => edited(setVisitDate)(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-guests">
                <span>
                  <Users aria-hidden="true" size={15} />
                  Guests
                </span>
                <Input
                  id="booking-guests"
                  name="guests"
                  type="number"
                  min="1"
                  max="30"
                  step="1"
                  required
                  value={guestCountInput}
                  onChange={(event) => edited(setGuestCountInput)(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-notes">
                <span>Message to the host (optional)</span>
                <textarea
                  id="booking-notes"
                  name="notes"
                  className="booking-textarea"
                  rows={3}
                  maxLength={1000}
                  value={notes}
                  onChange={(event) => edited(setNotes)(event.target.value)}
                />
              </label>

              <div className="booking-honeypot" aria-hidden="true">
                <label htmlFor="booking-website">Website</label>
                <input
                  id="booking-website"
                  name="website"
                  type="text"
                  tabIndex={-1}
                  autoComplete="off"
                  value={website}
                  onChange={(event) => setWebsite(event.target.value)}
                />
              </div>

              {formError && (
                <p className="booking-form-error" role="alert">
                  {formError}
                </p>
              )}

              <p className="booking-sandbox-note">
                This sends a request to the host. Nothing is charged here; the host confirms
                and you pay them directly.
              </p>

              <Button type="submit" className="booking-submit-button" disabled={sending}>
                {sending ? 'Sending…' : 'Send request'}
              </Button>
            </form>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
