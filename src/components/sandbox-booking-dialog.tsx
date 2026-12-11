import { useState, type FormEvent } from 'react'
import { CalendarDays, Check, Users } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { formatExperiencePrice } from '@/lib/format-price'
import type { BookingRecord, ExperienceHost } from '@/types/experience'

interface SandboxBookingDialogProps {
  experience: ExperienceHost
  open: boolean
  onOpenChange: (open: boolean) => void
  onBookingCreated: (booking: BookingRecord) => boolean
}

function getLocalDateInputValue() {
  const now = new Date()
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 10)
}

export function SandboxBookingDialog({
  experience,
  open,
  onOpenChange,
  onBookingCreated,
}: SandboxBookingDialogProps) {
  const [visitDate, setVisitDate] = useState(getLocalDateInputValue())
  const [guestCountInput, setGuestCountInput] = useState('1')
  const [tipInput, setTipInput] = useState('')
  const [booking, setBooking] = useState<BookingRecord | null>(null)
  const [wasSaved, setWasSaved] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  function handleOpenChange(nextOpen: boolean) {
    if (!nextOpen) {
      setBooking(null)
      setWasSaved(false)
      setFormError(null)
      setVisitDate(getLocalDateInputValue())
      setGuestCountInput('1')
      setTipInput('')
    }
    onOpenChange(nextOpen)
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const guestCount = Number(guestCountInput)
    const tipAmount = tipInput.trim() === '' ? 0 : Number(tipInput)

    if (!visitDate || visitDate < getLocalDateInputValue()) {
      setFormError('Choose today or a future visit date.')
      return
    }
    if (!Number.isSafeInteger(guestCount) || guestCount < 1) {
      setFormError('Enter a whole number of guests, starting at one.')
      return
    }
    if (!Number.isFinite(tipAmount) || tipAmount < 0) {
      setFormError('Enter a tip of zero or more, or leave it blank.')
      return
    }

    try {
      const id = crypto.randomUUID()
      const nextBooking: BookingRecord = {
        id,
        bookingCode: `TB-${id.slice(0, 8).toUpperCase()}`,
        experienceId: experience.id,
        visitDate,
        guestCount,
        amount: experience.price.amount,
        currency: experience.price.currency,
        tipAmount,
        tipCurrency: experience.price.currency,
        createdAt: new Date().toISOString(),
        status: 'sandbox-requested',
        fixtureLabel: 'SANDBOX — NO PAYMENT TAKEN',
      }

      setWasSaved(onBookingCreated(nextBooking))
      setBooking(nextBooking)
      setFormError(null)
    } catch (error) {
      console.error('Unable to create the sandbox booking reference.', error)
      setFormError('A booking reference could not be created. Please try again.')
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sandbox-dialog-content">
        {booking ? (
          <>
            <DialogHeader className="sandbox-dialog-header">
              <DialogTitle>Request recorded</DialogTitle>
              <p className="sandbox-label">SANDBOX · NO PAYMENT TAKEN</p>
              <DialogDescription>
                This is a local demo reference, not a confirmed booking or payment.
              </DialogDescription>
            </DialogHeader>
            <div className="booking-success" role="status">
              <span className="booking-success-icon">
                <Check aria-hidden="true" size={18} />
              </span>
              <div>
                <span>Reference code</span>
                <strong>{booking.bookingCode}</strong>
              </div>
            </div>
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
              <div>
                <dt>Sample price</dt>
                <dd>{formatExperiencePrice(experience.price)}</dd>
              </div>
              <div>
                <dt>Optional tip</dt>
                <dd>
                  {formatExperiencePrice({
                    amount: booking.tipAmount,
                    currency: booking.tipCurrency,
                  })}
                </dd>
              </div>
            </dl>
            <p className="booking-storage-note">
              {wasSaved
                ? 'Saved on this device for your Saved Visits tab.'
                : 'Created for this session only; this browser could not save it offline.'}
            </p>
            <Button type="button" className="booking-done-button" onClick={() => handleOpenChange(false)}>
              Done
            </Button>
          </>
        ) : (
          <>
            <DialogHeader className="sandbox-dialog-header">
              <DialogTitle>Plan a sample visit</DialogTitle>
              <p className="sandbox-label">SANDBOX · NO PAYMENT TAKEN</p>
              <DialogDescription>
                {experience.title} · {formatExperiencePrice(experience.price)} per guest
              </DialogDescription>
            </DialogHeader>

            <form className="booking-form" onSubmit={handleSubmit}>
              <label className="booking-field" htmlFor="booking-date">
                <span>
                  <CalendarDays aria-hidden="true" size={15} />
                  Visit date
                </span>
                <Input
                  id="booking-date"
                  name="visitDate"
                  type="date"
                  min={getLocalDateInputValue()}
                  required
                  value={visitDate}
                  onChange={(event) => setVisitDate(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-guests">
                <span>
                  <Users aria-hidden="true" size={15} />
                  Guests
                </span>
                <Input
                  id="booking-guests"
                  name="guestCount"
                  type="number"
                  min="1"
                  step="1"
                  required
                  value={guestCountInput}
                  onChange={(event) => setGuestCountInput(event.target.value)}
                />
              </label>

              <label className="booking-field" htmlFor="booking-tip">
                <span>Optional tip ({experience.price.currency})</span>
                <Input
                  id="booking-tip"
                  name="tipAmount"
                  type="number"
                  min="0"
                  step="1"
                  placeholder="0"
                  value={tipInput}
                  onChange={(event) => setTipInput(event.target.value)}
                />
                <small>Leave blank or enter zero to skip the tip.</small>
              </label>

              {formError && (
                <p className="booking-form-error" role="alert">
                  {formError}
                </p>
              )}

              <p className="booking-sandbox-note">
                Demo only. No host is contacted, no reservation is made, and no payment is
                collected.
              </p>

              <Button type="submit" className="booking-submit-button">
                Create sandbox reference
              </Button>
            </form>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
