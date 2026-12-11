/**
 * Photos in public/img/ and who took them.
 *
 * Add one entry per photo once you know its author and licence. Never guess:
 * the footer's "Photo credits" line lists only these entries, and it stays
 * hidden while the list is empty. `alt` describes what the photo shows; the
 * page falls back to a plain description of the slot when a photo has no entry.
 */
export interface PhotoCredit {
  /** File name in public/img/, for example 'hero-1.webp'. */
  file: string
  /** What the photo shows, for screen readers. */
  alt: string
  author: string
  /** Where it came from, for example 'Unsplash' or 'Taken by the host'. */
  source: string
  license: string
  url?: string
}

export const photoCredits: PhotoCredit[] = []

export function creditFor(file: string) {
  return photoCredits.find((credit) => credit.file === file)
}
