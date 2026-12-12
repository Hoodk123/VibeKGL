import { useCallback, useEffect, useRef, useState } from 'react'

/** A GeoJSON LineString, as Mapbox Directions returns it. */
export interface LineString {
  type: 'LineString'
  coordinates: Array<[number, number]>
}

/** [longitude, latitude], the order Mapbox and our Place type use. */
export type LngLat = readonly [number, number]

/** Kigali city centre: the start point offered when GPS is off or far away. */
export const KIGALI_CENTRE: LngLat = [30.0606, -1.9441]

const EARTH_RADIUS_M = 6_371_008.8

/** Straight-line ("as the crow flies") distance in metres. */
export function distanceMeters(from: LngLat, to: LngLat) {
  const toRad = (deg: number) => (deg * Math.PI) / 180
  const dLat = toRad(to[1] - from[1])
  const dLng = toRad(to[0] - from[0])
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(from[1])) * Math.cos(toRad(to[1])) * Math.sin(dLng / 2) ** 2
  return 2 * EARTH_RADIUS_M * Math.asin(Math.min(1, Math.sqrt(a)))
}

export function formatDistance(meters: number) {
  if (meters < 950) return `${Math.max(10, Math.round(meters / 10) * 10)} m`
  if (meters < 10_000) return `${(meters / 1000).toFixed(1)} km`
  return `${Math.round(meters / 1000).toLocaleString('en')} km`
}

export function formatDuration(seconds: number) {
  const minutes = Math.max(1, Math.round(seconds / 60))
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`
}

/**
 * A rough walking time for list cards, before a real route is asked for:
 * streets wind, so straight lines are stretched by 1.3 at about 4.8 km/h.
 */
export function estimateWalkSeconds(straightMeters: number) {
  return (straightMeters * 1.3) / (4.8 / 3.6)
}

// ---------------------------------------------------------------------------
// Live location

export type LocationStatus =
  | 'idle'
  | 'locating'
  | 'watching'
  | 'denied'
  | 'unavailable'
  | 'unsupported'

export interface UserPosition {
  coordinates: LngLat
  /** Metres; null for the sample start point. */
  accuracy: number | null
  /** Degrees clockwise from north, when the device reports a direction of travel. */
  heading: number | null
  timestamp: number
}

export interface UserLocation {
  status: LocationStatus
  source: 'gps' | 'sample' | null
  position: UserPosition | null
  start: () => void
  useSample: () => void
  stop: () => void
}

/**
 * Follows the visitor with watchPosition once they ask for it (or once the
 * browser already holds a grant). Nothing leaves the device: positions stay in
 * memory and are only sent to Mapbox as a route origin when a route is asked for.
 */
export function useUserLocation(): UserLocation {
  const supported = typeof navigator !== 'undefined' && 'geolocation' in navigator
  const [status, setStatus] = useState<LocationStatus>(supported ? 'idle' : 'unsupported')
  const [source, setSource] = useState<UserLocation['source']>(null)
  const [position, setPosition] = useState<UserPosition | null>(null)
  const watchRef = useRef<number | null>(null)

  const clearWatch = () => {
    if (watchRef.current !== null) navigator.geolocation.clearWatch(watchRef.current)
    watchRef.current = null
  }

  const start = useCallback(() => {
    if (!supported) return
    clearWatch()
    setStatus('locating')
    watchRef.current = navigator.geolocation.watchPosition(
      (next) => {
        setSource('gps')
        setStatus('watching')
        setPosition({
          coordinates: [next.coords.longitude, next.coords.latitude],
          accuracy: next.coords.accuracy,
          heading:
            next.coords.heading !== null && !Number.isNaN(next.coords.heading)
              ? next.coords.heading
              : null,
          timestamp: next.timestamp,
        })
      },
      (error) => {
        if (error.code === error.PERMISSION_DENIED) {
          clearWatch()
          setStatus('denied')
        } else {
          // A timeout or lost signal: keep the watch and the last position.
          setStatus((current) => (current === 'watching' ? current : 'unavailable'))
        }
      },
      { enableHighAccuracy: true, maximumAge: 5_000, timeout: 20_000 },
    )
  }, [supported])

  const useSample = useCallback(() => {
    clearWatch()
    setSource('sample')
    setStatus('watching')
    setPosition({ coordinates: KIGALI_CENTRE, accuracy: null, heading: null, timestamp: Date.now() })
  }, [])

  const stop = useCallback(() => {
    clearWatch()
    setSource(null)
    setStatus(supported ? 'idle' : 'unsupported')
    setPosition(null)
  }, [supported])

  // Resume tracking without a prompt when the visitor already allowed it.
  useEffect(() => {
    if (!supported || !navigator.permissions?.query) return
    let cancelled = false
    navigator.permissions
      .query({ name: 'geolocation' })
      .then((permission) => {
        if (!cancelled && permission.state === 'granted') start()
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [start, supported])

  useEffect(() => clearWatch, [])

  return { status, source, position, start, useSample, stop }
}

// ---------------------------------------------------------------------------
// Routes

export type TravelMode = 'walking' | 'driving'

export interface RouteResult {
  mode: TravelMode
  distance: number
  duration: number
  geometry: LineString
  /** The origin the route was asked from, to decide when to ask again. */
  origin: LngLat
}

export type RouteState =
  | { status: 'idle' }
  | { status: 'loading'; previous: RouteResult | null }
  | { status: 'ready'; route: RouteResult }
  | { status: 'error'; message: string }

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN ?? ''
const REROUTE_AFTER_METERS = 35
const REROUTE_MIN_INTERVAL_MS = 8_000

async function fetchRoute(
  origin: LngLat,
  destination: LngLat,
  mode: TravelMode,
  signal: AbortSignal,
): Promise<RouteResult> {
  const path = `${origin[0]},${origin[1]};${destination[0]},${destination[1]}`
  const url = new URL(`https://api.mapbox.com/directions/v5/mapbox/${mode}/${path}`)
  url.searchParams.set('geometries', 'geojson')
  url.searchParams.set('overview', 'full')
  url.searchParams.set('access_token', MAPBOX_TOKEN)
  const response = await fetch(url, { signal })
  if (!response.ok) throw new Error(`Directions failed (${response.status}).`)
  const body = (await response.json()) as {
    code: string
    routes?: Array<{ distance: number; duration: number; geometry: LineString }>
  }
  const best = body.routes?.[0]
  if (body.code !== 'Ok' || !best) throw new Error('No route was found to this place.')
  return { mode, distance: best.distance, duration: best.duration, geometry: best.geometry, origin }
}

/**
 * A live route to one place. It asks Mapbox again when the visitor has moved
 * far enough from where the last route started, so the distance and time
 * remaining shrink as they walk.
 */
export function useLiveRoute(
  origin: LngLat | null,
  destination: LngLat | null,
  mode: TravelMode,
): RouteState {
  const [state, setState] = useState<RouteState>({ status: 'idle' })
  const lastRef = useRef<{ key: string; origin: LngLat; at: number } | null>(null)
  const controllerRef = useRef<AbortController | null>(null)
  const destinationKey = destination ? `${destination[0]},${destination[1]}` : null

  useEffect(() => {
    if (!origin || !destination || !destinationKey || MAPBOX_TOKEN === '') {
      controllerRef.current?.abort()
      lastRef.current = null
      setState({ status: 'idle' })
      return
    }
    const key = `${destinationKey}|${mode}`
    const last = lastRef.current
    if (
      last &&
      last.key === key &&
      (distanceMeters(last.origin, origin) < REROUTE_AFTER_METERS ||
        Date.now() - last.at < REROUTE_MIN_INTERVAL_MS)
    ) {
      return
    }

    // Only a new request cancels the one in flight: GPS ticks in between do not.
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    lastRef.current = { key, origin, at: Date.now() }
    setState((current) => ({
      status: 'loading',
      previous:
        current.status === 'ready' && last?.key === key
          ? current.route
          : current.status === 'loading'
            ? current.previous
            : null,
    }))
    fetchRoute(origin, destination, mode, controller.signal)
      .then((route) => setState({ status: 'ready', route }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setState({
          status: 'error',
          message: error instanceof Error ? error.message : 'The route could not be loaded.',
        })
      })
    // origin is compared by distance above, so only its values matter here.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [origin?.[0], origin?.[1], destinationKey, mode])

  useEffect(() => () => controllerRef.current?.abort(), [])

  return state
}
