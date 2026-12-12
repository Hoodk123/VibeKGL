import { Car, Crosshair, ExternalLink, Footprints, Loader2, MapPinCheck, X } from 'lucide-react'
import {
  formatDistance,
  formatDuration,
  type LocationStatus,
  type RouteState,
  type TravelMode,
} from '@/lib/geo'
import type { Place } from '@/types/place'

interface RoutePanelProps {
  place: Place
  route: RouteState
  mode: TravelMode
  /** Live straight-line metres to the place; null until the visitor is located. */
  straightMeters: number | null
  isSample: boolean
  locating: boolean
  /** Why there may be no start point yet: blocked, no fix, or unsupported. */
  locationStatus: LocationStatus
  follow: boolean
  onModeChange: (mode: TravelMode) => void
  onFollowChange: (follow: boolean) => void
  onEnd: () => void
  onRetryLocation: () => void
  onUseSample: () => void
}

const ARRIVED_WITHIN_METERS = 40

/** The live trip card: distance and time left, refreshed as the visitor moves. */
export function RoutePanel({
  place,
  route,
  mode,
  straightMeters,
  isSample,
  locating,
  locationStatus,
  follow,
  onModeChange,
  onFollowChange,
  onEnd,
  onRetryLocation,
  onUseSample,
}: RoutePanelProps) {
  const current =
    route.status === 'ready' ? route.route : route.status === 'loading' ? route.previous : null
  const arrived = !isSample && straightMeters !== null && straightMeters <= ARRIVED_WITHIN_METERS
  // No start point and none on the way: say why instead of spinning forever.
  const noStart = straightMeters === null && !locating
  const noStartMessage =
    locationStatus === 'denied'
      ? 'Location is blocked for this site, so there is no start point for the route.'
      : locationStatus === 'unsupported'
        ? 'This browser cannot share a location, so there is no start point for the route.'
        : 'Your phone has not found a GPS fix yet. Step outside, or start from the city centre.'

  return (
    <section className="route-panel" aria-label={`Route to ${place.title}`} aria-live="polite">
      <div className="route-panel-top">
        <div className="route-panel-title">
          <span>{mode === 'walking' ? 'Walking to' : 'Driving to'}</span>
          <strong>{place.title}</strong>
        </div>
        <button type="button" className="route-panel-close" aria-label="End route" onClick={onEnd}>
          <X aria-hidden="true" size={17} />
        </button>
      </div>

      {arrived ? (
        <p className="route-panel-arrived">
          <MapPinCheck aria-hidden="true" size={18} />
          You have arrived at the meeting point.
        </p>
      ) : noStart ? (
        <div className="route-panel-nostart">
          <p className="route-panel-status">{noStartMessage}</p>
          <div className="route-panel-nostart-actions">
            <button type="button" className="is-primary" onClick={onUseSample}>
              Start from Kigali centre
            </button>
            {(locationStatus === 'unavailable' || locationStatus === 'idle') && (
              <button type="button" onClick={onRetryLocation}>
                Try my location again
              </button>
            )}
          </div>
        </div>
      ) : locating && straightMeters === null ? (
        <p className="route-panel-status">
          <Loader2 aria-hidden="true" size={15} className="route-spin" />
          Finding where you are…
        </p>
      ) : route.status === 'error' ? (
        <p className="route-panel-status is-error">{route.message}</p>
      ) : current ? (
        <div className="route-panel-numbers">
          <span className="route-panel-eta">{formatDuration(current.duration)}</span>
          <span className="route-panel-distance">
            {formatDistance(current.distance)} by road
            {route.status === 'loading' && (
              <Loader2 aria-label="Updating" size={13} className="route-spin" />
            )}
          </span>
        </div>
      ) : (
        <p className="route-panel-status">
          <Loader2 aria-hidden="true" size={15} className="route-spin" />
          Working out the route…
        </p>
      )}

      {straightMeters !== null && !arrived && (
        <p className="route-panel-live">
          <span className="route-live-dot" aria-hidden="true" />
          {formatDistance(straightMeters)} in a straight line
          {isSample ? ' from Kigali city centre' : ', live'}
        </p>
      )}

      <div className="route-panel-actions">
        <div className="route-mode" role="group" aria-label="Travel mode">
          <button
            type="button"
            aria-pressed={mode === 'walking'}
            onClick={() => onModeChange('walking')}
          >
            <Footprints aria-hidden="true" size={15} />
            Walk
          </button>
          <button
            type="button"
            aria-pressed={mode === 'driving'}
            onClick={() => onModeChange('driving')}
          >
            <Car aria-hidden="true" size={15} />
            Drive
          </button>
        </div>
        {!isSample && straightMeters !== null && (
          <button
            type="button"
            className="route-follow"
            aria-pressed={follow}
            onClick={() => onFollowChange(!follow)}
          >
            <Crosshair aria-hidden="true" size={15} />
            {follow ? 'Following you' : 'Follow me'}
          </button>
        )}
      </div>

      <a
        className="route-panel-handoff"
        href={`https://www.google.com/maps/dir/?api=1&destination=${place.coordinates[1]},${place.coordinates[0]}&travelmode=${mode}`}
        target="_blank"
        rel="noreferrer"
      >
        Hand off to Google Maps for turn-by-turn
        <ExternalLink aria-hidden="true" size={12} />
      </a>
    </section>
  )
}
