/**
 * Photos in public/img/ and who took them.
 *
 * Add one entry per photo with its real author and licence; never guess. The
 * footer's "Photo credits" line lists these entries. `alt` describes what the
 * photo shows and wins over the description passed where the photo is used.
 * Stock photos (such as the gorilla picture) are not ours and are not used.
 */
export interface PhotoCredit {
  /** File name in public/img/, for example 'hero-1.webp'. */
  file: string
  /** What the photo shows, for screen readers. */
  alt: string
  author: string
  /** Where it came from, for example 'Unsplash' or 'Taken by the host'. */
  source: string
  /** Only when the photo has a stated licence, for example 'CC BY 4.0'. */
  license?: string
  url?: string
}

// Photos and workspace screenshots taken by the team.
const TEAM = { author: 'VibeKGL team', source: 'own photos and screenshots' }

export const photoCredits: PhotoCredit[] = [
  {
    file: 'kimironko-market.webp',
    alt: 'Fruit and vegetable stalls inside Kimironko Market: watermelons, bananas, oranges and mangoes piled on wooden tables, with vendors and shoppers in the aisles.',
    ...TEAM,
  },
  {
    file: 'nyamirambo-street-cafes.webp',
    alt: 'People sharing a table at a street café in Nyamirambo, with yellow chairs and red parasols further along the road.',
    ...TEAM,
  },
  {
    file: 'kozo-kimihurura.webp',
    alt: 'The open-air bar at Kozo restaurant in Kimihurura, with a tree growing through the terrace and green hills behind.',
    ...TEAM,
  },
  {
    file: 'cafe-interior.webp',
    alt: 'A café counter with bar stools, open shelves of glasses and bottles, and tall windows at the back of the room.',
    ...TEAM,
  },
  {
    file: 'peg-home.webp',
    alt: 'The VibeKGL workspace home page: a sidebar with Map, Bookings, Tourists and Places, and cards for revenue, upcoming bookings and refunds, filled with sample data.',
    ...TEAM,
  },
  {
    file: 'peg-map.webp',
    alt: 'The workspace Map page: a map of Kigali with a restaurant pin, its rating and its meeting point, and filters for each category.',
    ...TEAM,
  },
  {
    file: 'peg-bookings.webp',
    alt: 'The workspace Bookings page: a table of sample bookings with tourist, experience, visit date, guests, amount and status, and filters for upcoming, visited, no-show and cancelled.',
    ...TEAM,
  },
  {
    file: 'supermarket.webp',
    alt: 'A supermarket aisle with shelves of breakfast cereals, tea and packaged food on both sides and fridges at the far end.',
    author: 'Franki Chamaki',
    source: 'Unsplash',
    license: 'Unsplash License',
    url: 'https://unsplash.com/photos/grocery-store-aisle-with-stocked-shelves-ivfp_yxZuYQ',
  },
  {
    file: 'local-crafts.webp',
    alt: 'A market stall hung with paintings, woven baskets and embroidered textiles, with a shopper walking past.',
    author: 'mathieu gauzy',
    source: 'Unsplash',
    license: 'Unsplash License',
    url: 'https://unsplash.com/photos/art-and-crafts-displayed-at-a-bustling-marketplace-stall-qLT3rBVwiLY',
  },
]

/** Credits grouped by who took the photos, for one short footer line. */
export function creditGroups() {
  const groups = new Map<string, PhotoCredit>()
  photoCredits.forEach((credit) => {
    const key = `${credit.author}|${credit.source}|${credit.license}`
    if (!groups.has(key)) groups.set(key, credit)
  })
  return [...groups.values()]
}

export function creditFor(file: string) {
  return photoCredits.find((credit) => credit.file === file)
}
