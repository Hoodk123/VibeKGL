import { useEffect, useState } from 'react'
import { Check } from 'lucide-react'
import { ReviewForm } from '@/components/review-form'
import { fetchBookingStatus, type BookingStatus } from '@/lib/api'
import { linkHandler } from '@/lib/router'

/** /review/<reference>: what the QR code the host shows at check-in opens. */
export function ReviewPage({ reference }: { reference: string }) {
  const [status, setStatus] = useState<BookingStatus | null | undefined>(undefined)
  const [failed, setFailed] = useState(false)
  const [done, setDone] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    fetchBookingStatus(reference, controller.signal)
      .then(setStatus)
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [reference])

  let body
  if (failed) {
    body = <p>We could not reach VibeKGL. Check your connection and open the link again.</p>
  } else if (status === undefined) {
    body = <p role="status">Finding your visit…</p>
  } else if (status === null) {
    body = <p>No visit has the reference {reference}. Check the code your host showed you.</p>
  } else if (done || status.reviewed) {
    body = (
      <p className="review-page-thanks" role="status">
        <Check aria-hidden="true" size={18} /> Thank you. Your review helps other visitors find good places.
      </p>
    )
  } else if (!status.checked_in) {
    body = <p>You can rate this visit once your host has checked you in. Ask them, then open this link again.</p>
  } else {
    body = <ReviewForm reference={reference} onDone={() => setDone(true)} />
  }

  return (
    <main className="review-page" aria-labelledby="review-title">
      <p className="review-page-kicker">Reference {reference}</p>
      <h1 id="review-title">{status?.experience ? `Rate ${status.experience}` : 'Rate your visit'}</h1>
      {status?.visit_date && <p className="review-page-date">Visit on {status.visit_date}</p>}
      {body}
      <a className="review-page-link" href="/explore" onClick={linkHandler('/explore')}>
        Find more places in Kigali
      </a>
    </main>
  )
}
