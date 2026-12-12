import { useEffect, useRef, useState, type FormEvent, type PointerEvent as ReactPointerEvent } from 'react'
import { Bookmark, Star, X } from 'lucide-react'
import { CategoryTile } from '@/components/category-tile'
import { ApiError, fetchBookingStatus, postReview, type BookingStatus } from '@/lib/api'
import { formatDistance } from '@/lib/geo'
import type { BookingRecord, Place } from '@/types/place'

interface SavedVisitsSheetProps {
  open: boolean
  onClose: () => void
  places: readonly Place[]
  /** Places to list: bookmarked ones and ones with a booking request. */
  savedIds: readonly string[]
  /** Places the visitor bookmarked, for the Save toggle. */
  bookmarkedIds: readonly string[]
  distances: ReadonlyMap<string, number>
  getBookings: (placeId: string) => readonly BookingRecord[]
  onSelect: (placeId: string) => void
  onToggleSaved: (placeId: string) => void
  onExplore: () => void
}

/** How far down a drag must go, or how fast, before letting go closes the sheet. */
const CLOSE_DISTANCE = 120
const CLOSE_VELOCITY = 0.55

function formatVisitDate(visitDate: string) {
  const [year, month, day] = visitDate.split('-').map(Number)
  if (!year || !month || !day) return visitDate
  return new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeZone: 'UTC' }).format(
    new Date(Date.UTC(year, month - 1, day)),
  )
}

function statusLabel(status: BookingStatus | null | undefined) {
  if (status === undefined) return 'Request sent · checking…'
  if (status === null) return 'Request sent'
  if (status.reviewed) return 'Visited · thank you for your review'
  if (status.checked_in) return 'Visited · checked in by the host'
  if (status.with_host) return 'With the host · awaiting their confirmation'
  return 'Request sent · the host has not picked it up yet'
}

/** One saved booking: its live status from the API (asked each time the
 *  sheet opens) and, once the host has checked the visitor in, a review. */
function SavedBooking({ booking }: { booking: BookingRecord }) {
  const [status, setStatus] = useState<BookingStatus | null | undefined>(undefined)
  const [failed, setFailed] = useState(false)
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [sending, setSending] = useState(false)
  const [reviewError, setReviewError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchBookingStatus(booking.reference, controller.signal)
      .then(setStatus)
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [booking.reference])

  async function sendReview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sending) return
    if (rating < 1) {
      setReviewError('Choose from one to five stars.')
      return
    }
    setSending(true)
    setReviewError(null)
    try {
      await postReview(booking.reference, { rating, comment: comment.trim(), recommend: rating >= 4 })
      setStatus((s) => (s ? { ...s, reviewed: true } : s))
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setStatus((s) => (s ? { ...s, reviewed: true } : s))
      } else {
        setReviewError(error instanceof ApiError ? error.message : 'Your review could not be sent.')
      }
    } finally {
      setSending(false)
    }
  }

  const canReview = status?.checked_in === true && !status.reviewed
  return (
    <div className="saved-booking">
      <div>
        <span className="saved-booking-label" role="status">
          {failed ? 'Request sent · awaiting the host' : statusLabel(status)}
        </span>
        <strong>{booking.reference}</strong>
      </div>
      <p>
        {formatVisitDate(booking.visitDate)} · {booking.guestCount}{' '}
        {booking.guestCount === 1 ? 'guest' : 'guests'}
        {booking.payWithMomo !== '' && ` · Pay with MoMo: ${booking.payWithMomo}`}
      </p>
      {canReview && (
        <form className="saved-review" onSubmit={sendReview}>
          <fieldset>
            <legend>How was your visit?</legend>
            <div className="saved-review-stars">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n}
                  type="button"
                  aria-label={`${n} ${n === 1 ? 'star' : 'stars'}`}
                  aria-pressed={rating === n}
                  onClick={() => setRating(n)}
                >
                  <Star aria-hidden="true" size={22} fill={n <= rating ? 'currentColor' : 'none'} />
                </button>
              ))}
            </div>
          </fieldset>
          <label htmlFor={`review-${booking.reference}`}>A few words for other visitors (optional)</label>
          <textarea
            id={`review-${booking.reference}`}
            rows={2}
            maxLength={500}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
          {reviewError && (
            <p className="saved-review-error" role="alert">
              {reviewError}
            </p>
          )}
          <button type="submit" className="saved-review-submit" disabled={sending}>
            {sending ? 'Sending…' : 'Post review'}
          </button>
        </form>
      )}
    </div>
  )
}

/**
 * Saved visits as a sheet that rises from the bottom over whatever page is
 * open, like a phone's share sheet: drag the handle down, tap outside or press
 * Escape to put it away. A native modal <dialog> gives focus trapping for free.
 */
export function SavedVisitsSheet({
  open,
  onClose,
  places,
  savedIds,
  bookmarkedIds,
  distances,
  getBookings,
  onSelect,
  onToggleSaved,
  onExplore,
}: SavedVisitsSheetProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [closing, setClosing] = useState(false)
  const [dragOffset, setDragOffset] = useState(0)
  const [dragging, setDragging] = useState(false)
  const dragRef = useRef<{ startY: number; lastY: number; lastT: number; velocity: number } | null>(
    null,
  )

  // Open and close the native dialog in step with `open`, animating the exit.
  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (open && !dialog.open) {
      setClosing(false)
      setDragOffset(0)
      dialog.showModal()
    } else if (open && dialog.open) {
      // Reopened while the exit animation was still playing.
      setClosing(false)
    } else if (!open && dialog.open) {
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      if (reduce) dialog.close()
      else setClosing(true)
    }
  }, [open])

  const finishClose = () => {
    if (!closing) return
    setClosing(false)
    setDragOffset(0)
    dialogRef.current?.close()
  }

  // Escape: let the exit animation play instead of vanishing.
  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    const handleCancel = (event: Event) => {
      event.preventDefault()
      onClose()
    }
    dialog.addEventListener('cancel', handleCancel)
    return () => dialog.removeEventListener('cancel', handleCancel)
  }, [onClose])

  // Keep the page behind still while the sheet is up.
  useEffect(() => {
    if (!open) return
    const previous = document.documentElement.style.overflow
    document.documentElement.style.overflow = 'hidden'
    return () => {
      document.documentElement.style.overflow = previous
    }
  }, [open])

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return
    if ((event.target as HTMLElement).closest('button:not(.saved-sheet-handle), a')) return
    event.currentTarget.setPointerCapture(event.pointerId)
    dragRef.current = { startY: event.clientY, lastY: event.clientY, lastT: event.timeStamp, velocity: 0 }
    setDragging(true)
  }

  const handlePointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current
    if (!drag) return
    const dt = Math.max(1, event.timeStamp - drag.lastT)
    drag.velocity = (event.clientY - drag.lastY) / dt
    drag.lastY = event.clientY
    drag.lastT = event.timeStamp
    const delta = event.clientY - drag.startY
    // Upward drags resist, like a rubber band: the sheet is already fully open.
    setDragOffset(delta >= 0 ? delta : -Math.sqrt(-delta) * 2)
  }

  const handlePointerUp = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current
    dragRef.current = null
    setDragging(false)
    if (!drag) return
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
    const moved = Math.abs(event.clientY - drag.startY)
    if (moved < 4) {
      setDragOffset(0)
      // A tap on the handle closes, as on phones.
      if ((event.target as HTMLElement).closest('.saved-sheet-handle')) onClose()
      return
    }
    if (dragOffset > CLOSE_DISTANCE || drag.velocity > CLOSE_VELOCITY) {
      onClose()
    } else {
      setDragOffset(0)
    }
  }

  const savedPlaces = places.filter((place) => savedIds.includes(place.id))

  return (
    <dialog
      ref={dialogRef}
      className={`saved-sheet${closing ? ' is-closing' : ''}${dragging ? ' is-dragging' : ''}`}
      aria-labelledby="saved-sheet-title"
      style={dragOffset !== 0 ? { translate: `0 ${Math.max(-24, dragOffset)}px` } : undefined}
      onClick={(event) => {
        // A click on the backdrop lands on the dialog element itself.
        if (event.target === event.currentTarget) onClose()
      }}
      onAnimationEnd={(event) => {
        if (event.target === event.currentTarget) finishClose()
      }}
    >
      <div className="saved-sheet-inner">
        <div
          className="saved-sheet-header"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
        >
          <button type="button" className="saved-sheet-handle" aria-label="Close saved visits">
            <span aria-hidden="true" />
          </button>
          <div className="saved-sheet-title-row">
            <div>
              <h2 id="saved-sheet-title">Saved visits</h2>
              <p>
                {savedPlaces.length === 0
                  ? 'Places you save and visits you request stay on this device.'
                  : `${savedPlaces.length} ${savedPlaces.length === 1 ? 'place' : 'places'} · kept on this device`}
              </p>
            </div>
            <button
              type="button"
              className="saved-sheet-close"
              aria-label="Close saved visits"
              onClick={onClose}
            >
              <X aria-hidden="true" size={18} />
            </button>
          </div>
        </div>

        <div className="saved-sheet-body">
          {savedPlaces.length === 0 ? (
            <div className="saved-empty-state">
              <Bookmark aria-hidden="true" size={23} />
              <h3>Start a short list for your trip.</h3>
              <p>Save a place or send a booking request to keep it here.</p>
              <button type="button" className="saved-empty-link" onClick={onExplore}>
                Explore experiences
              </button>
            </div>
          ) : (
            <div className="saved-visit-list">
              {savedPlaces.map((place) => {
                const isSaved = bookmarkedIds.includes(place.id)
                const bookings = getBookings(place.id)
                const meters = distances.get(place.id)
                return (
                  <article className="saved-visit-card" key={place.id}>
                    <div className="saved-visit-heading">
                      <button
                        type="button"
                        className="saved-visit-main"
                        onClick={() => onSelect(place.id)}
                      >
                        <div className="saved-photo-wrap">
                          {place.photos[0] ? (
                            <img
                              src={place.photos[0]}
                              alt={`${place.title}, photo shared by the host.`}
                              loading="lazy"
                              referrerPolicy="no-referrer"
                            />
                          ) : (
                            <CategoryTile place={place} />
                          )}
                        </div>
                        <div>
                          <span className="saved-neighborhood">{place.neighborhood}</span>
                          <h3>{place.title}</h3>
                          <span className="saved-visit-price">
                            {place.category}
                            {meters !== undefined && (
                              <span className="experience-distance"> · {formatDistance(meters)}</span>
                            )}
                          </span>
                        </div>
                      </button>
                      <button
                        type="button"
                        className="saved-toggle-button"
                        aria-label={
                          isSaved
                            ? `Remove ${place.title} from saved places`
                            : `Save ${place.title} as a place`
                        }
                        aria-pressed={isSaved}
                        onClick={() => onToggleSaved(place.id)}
                      >
                        <Bookmark aria-hidden="true" size={16} fill={isSaved ? 'currentColor' : 'none'} />
                        {isSaved ? 'Saved' : 'Save place'}
                      </button>
                    </div>

                    {bookings.length > 0 && (
                      <div className="saved-booking-list">
                        {bookings.map((booking) => (
                          <SavedBooking key={booking.reference} booking={booking} />
                        ))}
                      </div>
                    )}
                  </article>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </dialog>
  )
}
