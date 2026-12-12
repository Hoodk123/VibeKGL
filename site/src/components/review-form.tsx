import { useState, type FormEvent } from 'react'
import { Star } from 'lucide-react'
import { ApiError, postReview } from '@/lib/api'

interface ReviewFormProps {
  reference: string
  /** Called once the review is in (or was already in). */
  onDone: () => void
}

/** Stars and a few words for a visit the host checked in. */
export function ReviewForm({ reference, onDone }: ReviewFormProps) {
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sending) return
    if (rating < 1) {
      setError('Choose from one to five stars.')
      return
    }
    setSending(true)
    setError(null)
    try {
      await postReview(reference, { rating, comment: comment.trim(), recommend: rating >= 4 })
      onDone()
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) onDone()
      else setError(err instanceof ApiError ? err.message : 'Your review could not be sent.')
    } finally {
      setSending(false)
    }
  }

  return (
    <form className="saved-review" onSubmit={send}>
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
      <label htmlFor={`review-${reference}`}>A few words for other visitors (optional)</label>
      <textarea
        id={`review-${reference}`}
        rows={2}
        maxLength={500}
        value={comment}
        onChange={(event) => setComment(event.target.value)}
      />
      {error && (
        <p className="saved-review-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="saved-review-submit" disabled={sending}>
        {sending ? 'Sending…' : 'Post review'}
      </button>
    </form>
  )
}
