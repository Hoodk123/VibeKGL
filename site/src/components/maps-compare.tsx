import { ChevronDown } from 'lucide-react'

const rows = [
  {
    topic: 'What is on the map',
    google: 'Every listed business, ranked partly by ads and review volume.',
    ours: 'Only local hosts who published themselves, so small places are not buried.',
  },
  {
    topic: 'Distance',
    google: 'One place at a time, after you search and pick it.',
    ours: 'Live distance to every place at once, re-sorted as you walk.',
  },
  {
    topic: 'Where pins point',
    google: 'Exact addresses, including homes people run businesses from.',
    ours: 'Public meeting points the host chose, never their home address.',
  },
  {
    topic: 'After you find it',
    google: 'Call, message or turn up; booking happens somewhere else.',
    ours: 'Request a visit and pay the host with MoMo; saved on your device.',
  },
  {
    topic: 'What you learn',
    google: 'Star ratings and crowd reviews.',
    ours: 'The neighborhood story, the host, and the languages they speak.',
  },
] as const

/** A short, honest comparison: what this map does that a general map does not. */
export function MapsCompare() {
  return (
    <details className="maps-compare">
      <summary>
        <span>
          <strong>How is this different from Google Maps?</strong>
          <span className="maps-compare-hint">Five things this map does on purpose</span>
        </span>
        <ChevronDown aria-hidden="true" size={16} />
      </summary>
      <table>
        <thead>
          <tr>
            <th scope="col">
              <span className="sr-only">Topic</span>
            </th>
            <th scope="col">Google Maps</th>
            <th scope="col">VibeKGL</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.topic}>
              <th scope="row">{row.topic}</th>
              <td>{row.google}</td>
              <td>{row.ours}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="maps-compare-note">
        Google Maps is still the better tool for turn-by-turn driving across the country. VibeKGL is
        for finding the people worth the trip.
      </p>
    </details>
  )
}
