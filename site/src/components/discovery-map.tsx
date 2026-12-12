import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import mapboxgl from 'mapbox-gl'
import { apiCategories, categoryIcons } from '@/lib/category-icons'
import { estimateWalkSeconds, formatDistance, formatDuration, type RouteResult, type UserPosition } from '@/lib/geo'
import type { Place } from '@/types/place'
import 'mapbox-gl/dist/mapbox-gl.css'

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN ?? ''
// Mapbox Standard, faded, with its own shop and restaurant labels off: the only
// businesses on this map are the ones local hosts published here.
const MAP_STYLE_URL = 'mapbox://styles/mapbox/standard'
const KIGALI: [number, number] = [30.0619, -1.9441]
const ROUTE_SOURCE = 'vibekgl-route'

export interface MapPadding {
  top: number
  right: number
  bottom: number
  left: number
}

function toLngLat(coordinates: readonly [number, number]) {
  return { lng: coordinates[0], lat: coordinates[1] }
}

function addPadding(base: MapPadding, extra: number): MapPadding {
  return {
    top: base.top + extra,
    right: base.right + extra,
    bottom: base.bottom + extra,
    left: base.left + extra,
  }
}

interface DiscoveryMapProps {
  experiences: readonly Place[]
  selectedId: string | null
  hoveredId: string | null
  /** Straight-line metres from the visitor to each place, when their position is known. */
  distances: ReadonlyMap<string, number>
  userPosition: UserPosition | null
  route: RouteResult | null
  routeTargetId: string | null
  follow: boolean
  /** Space the drawer and floating bars cover, so the camera centres in what is left. */
  padding: MapPadding
  /** Increments when the visitor presses "my location". */
  locateNonce: number
  onSelect: (id: string) => void
  onHover: (id: string | null) => void
  onFollowBreak: () => void
}

export function DiscoveryMap({
  experiences,
  selectedId,
  hoveredId,
  distances,
  userPosition,
  route,
  routeTargetId,
  follow,
  padding,
  locateNonce,
  onSelect,
  onHover,
  onFollowBreak,
}: DiscoveryMapProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<mapboxgl.Map | null>(null)
  const markersRef = useRef<mapboxgl.Marker[]>([])
  /** Pin and cluster elements by place id, so hover only toggles classes. */
  const elementsRef = useRef(new Map<string, HTMLElement>())
  const popupRef = useRef<mapboxgl.Popup | null>(null)
  const userMarkerRef = useRef<mapboxgl.Marker | null>(null)
  /** False until the places have been framed once, so the first framing can jump. */
  const hasFramedRef = useRef(false)
  // Markers are plain DOM, so each pin clones its category icon from these React-rendered SVGs.
  const iconTemplatesRef = useRef<HTMLDivElement>(null)
  /** The map object exists: camera moves and DOM markers work. */
  const [cameraReady, setCameraReady] = useState(false)
  /** The style has loaded: sources and layers (the route line) can be added. */
  const [mapReady, setMapReady] = useState(false)
  const [mapError, setMapError] = useState(MAPBOX_TOKEN === '')
  const [mapRetryCount, setMapRetryCount] = useState(0)
  /** Bumps after markers are rebuilt, so highlight state is applied to the new elements. */
  const [markerVersion, setMarkerVersion] = useState(0)
  const reportMapError = useCallback(() => setMapError(true), [])
  // Which places are shown, ignoring order: re-sorting by distance on each GPS
  // update must not re-frame the camera or rebuild the pins.
  const placesKey = experiences
    .map((place) => `${place.id}@${place.coordinates[0]},${place.coordinates[1]}`)
    .sort()
    .join('|')

  // Callbacks read through refs so markers are not rebuilt on every render.
  const latest = useRef({ onSelect, onHover, onFollowBreak, distances, padding, experiences })
  useLayoutEffect(() => {
    latest.current = { onSelect, onHover, onFollowBreak, distances, padding, experiences }
  })

  useEffect(() => {
    const container = containerRef.current
    if (!container || MAPBOX_TOKEN === '') return

    let map: mapboxgl.Map
    try {
      map = new mapboxgl.Map({
        accessToken: MAPBOX_TOKEN,
        container,
        style: MAP_STYLE_URL,
        config: {
          basemap: {
            theme: 'faded',
            lightPreset: 'day',
            showPointOfInterestLabels: false,
            showTransitLabels: false,
            // 3D buildings and trees make Standard heavy on phones; a flat map is enough here.
            show3dObjects: false,
          },
        },
        center: KIGALI,
        zoom: 12,
        attributionControl: true,
      })
    } catch (error) {
      console.error('Unable to initialize the experience map.', error)
      queueMicrotask(reportMapError)
      return
    }

    mapRef.current = map
    // The camera and DOM pins work before the style finishes loading, so pins
    // and framing need not wait for the (slow, on phones) full style.
    queueMicrotask(() => setCameraReady(true))
    const handleLoad = () => {
      map.addSource(ROUTE_SOURCE, {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: [] },
      })
      map.addLayer({
        id: 'vibekgl-route-casing',
        type: 'line',
        source: ROUTE_SOURCE,
        slot: 'middle',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': '#ffffff', 'line-width': 9, 'line-opacity': 0.95 },
      })
      map.addLayer({
        id: 'vibekgl-route-line',
        type: 'line',
        source: ROUTE_SOURCE,
        slot: 'middle',
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': ['match', ['get', 'mode'], 'walking', '#15803d', '#2b5b84'],
          'line-width': 5,
        },
      })
      setMapError(false)
      setMapReady(true)
    }
    // Only a failed style or a refused token breaks the map; one missing tile does not.
    const handleError = (event: { error: Error }) => {
      const status = (event.error as Error & { status?: number }).status
      if (!map.isStyleLoaded() || status === 401 || status === 403) reportMapError()
    }
    // A hand on the map ends "follow me", like any navigation app.
    const handleDragStart = (event: { originalEvent?: Event }) => {
      if (event.originalEvent) latest.current.onFollowBreak()
    }
    map.addControl(new mapboxgl.NavigationControl({ showCompass: true, visualizePitch: true }), 'bottom-right')
    map.addControl(new mapboxgl.ScaleControl({ unit: 'metric' }), 'bottom-right')
    map.on('load', handleLoad)
    map.on('error', handleError)
    map.on('dragstart', handleDragStart)
    // Touch has no mouseleave: a tap on empty map closes the hover card.
    const handleMapClick = () => latest.current.onHover(null)
    map.on('click', handleMapClick)

    return () => {
      map.off('load', handleLoad)
      map.off('error', handleError)
      map.off('dragstart', handleDragStart)
      map.off('click', handleMapClick)
      markersRef.current.forEach((marker) => marker.remove())
      markersRef.current = []
      popupRef.current?.remove()
      popupRef.current = null
      userMarkerRef.current?.remove()
      userMarkerRef.current = null
      map.remove()
      mapRef.current = null
      setCameraReady(false)
      hasFramedRef.current = false
    }
  }, [mapRetryCount, reportMapError])

  // Keep the camera's centre in the part of the map the drawer leaves open.
  const paddingKey = `${padding.top},${padding.right},${padding.bottom},${padding.left}`
  useEffect(() => {
    const map = mapRef.current
    if (!map || !cameraReady) return
    const apply = () => map.easeTo({ padding: latest.current.padding, duration: 350 })
    // Never cut a camera move short (framing places, a route, a flight to a
    // pin): that left the map half-zoomed. Shift the padding once it settles.
    if (map.isMoving()) {
      map.once('moveend', apply)
      return () => {
        map.off('moveend', apply)
      }
    }
    apply()
  }, [cameraReady, paddingKey])

  // Frame the places whenever the filtered set changes.
  useEffect(() => {
    const map = mapRef.current
    const experiences = latest.current.experiences
    if (!map || !cameraReady || experiences.length === 0) return

    const frame = requestAnimationFrame(() => {
      if (map.getContainer().clientWidth === 0) return
      map.resize()
      const bounds = new mapboxgl.LngLatBounds()
      experiences.forEach((experience) => bounds.extend(toLngLat(experience.coordinates)))
      map.fitBounds(bounds, {
        padding: addPadding(latest.current.padding, 56),
        maxZoom: 15,
        // The first framing jumps straight there: no slow zoom from all of Kigali.
        duration: hasFramedRef.current ? 600 : 0,
      })
      hasFramedRef.current = true
    })
    return () => cancelAnimationFrame(frame)
  }, [placesKey, cameraReady])

  // The hover card: one popup, moved to whichever place is hovered (pin or list).
  const showPopup = useCallback((place: Place | null) => {
    const map = mapRef.current
    if (!map) return
    if (!place) {
      popupRef.current?.remove()
      return
    }

    const card = document.createElement('div')
    card.className = `pin-card is-${place.apiCategory.toLowerCase()}`
    const media = document.createElement('div')
    media.className = 'pin-card-media'
    if (place.photos[0]) {
      const img = document.createElement('img')
      img.src = place.photos[0]
      img.alt = ''
      img.referrerPolicy = 'no-referrer'
      media.append(img)
    } else {
      const icon = iconTemplatesRef.current?.querySelector(`[data-category="${place.apiCategory}"] svg`)
      if (icon) media.append(icon.cloneNode(true))
    }
    const body = document.createElement('div')
    body.className = 'pin-card-body'
    const kicker = document.createElement('span')
    kicker.className = 'pin-card-kicker'
    kicker.textContent = place.category
    const title = document.createElement('strong')
    title.className = 'pin-card-title'
    title.textContent = place.title
    body.append(kicker, title)
    if (place.tagline) {
      const tagline = document.createElement('span')
      tagline.className = 'pin-card-tagline'
      tagline.textContent = place.tagline
      body.append(tagline)
    }
    const meta = document.createElement('span')
    meta.className = 'pin-card-meta'
    const parts: string[] = []
    if (place.rating !== null) parts.push(`★ ${place.rating.toFixed(1)}`)
    const meters = latest.current.distances.get(place.id)
    if (meters !== undefined) {
      parts.push(`${formatDistance(meters)} away`)
      if (meters < 25_000) parts.push(`~${formatDuration(estimateWalkSeconds(meters))} walk`)
    } else {
      parts.push(place.neighborhood)
    }
    meta.textContent = parts.join(' · ')
    body.append(meta)
    card.append(media, body)

    if (!popupRef.current) {
      popupRef.current = new mapboxgl.Popup({
        closeButton: false,
        closeOnClick: false,
        closeOnMove: false,
        focusAfterOpen: false,
        className: 'pin-popup',
        maxWidth: '18rem',
        offset: {
          top: [0, 8],
          'top-left': [0, 8],
          'top-right': [0, 8],
          bottom: [0, -38],
          'bottom-left': [0, -38],
          'bottom-right': [0, -38],
          left: [20, -18],
          right: [-20, -18],
        },
      })
    }
    popupRef.current.setLngLat(toLngLat(place.coordinates)).setDOMContent(card).addTo(map)
  }, [])

  // Build markers when the places change or the camera settles (for clustering).
  useEffect(() => {
    const map = mapRef.current
    if (!map || !cameraReady) return

    const clearMarkers = () => {
      markersRef.current.forEach((marker) => marker.remove())
      markersRef.current = []
      elementsRef.current.clear()
    }

    const renderMarkers = () => {
      clearMarkers()
      const projected = latest.current.experiences.map((experience) => ({
        experience,
        point: map.project(toLngLat(experience.coordinates)),
      }))
      const clusters: Array<Array<(typeof projected)[number]>> = []
      const canJoinCluster = (
        cluster: Array<(typeof projected)[number]>,
        candidate: (typeof projected)[number],
      ) => {
        const points = [...cluster.map((member) => member.point), candidate.point]
        const xValues = points.map((point) => point.x)
        const yValues = points.map((point) => point.y)
        return (
          Math.max(...xValues) - Math.min(...xValues) < 40 &&
          Math.max(...yValues) - Math.min(...yValues) < 40
        )
      }

      projected.forEach((item) => {
        const nearbyCluster = clusters.find((cluster) => canJoinCluster(cluster, item))
        if (nearbyCluster) nearbyCluster.push(item)
        else clusters.push([item])
      })

      clusters.forEach((cluster) => {
        const clusterBounds = new mapboxgl.LngLatBounds()
        cluster.forEach(({ experience }) => clusterBounds.extend(toLngLat(experience.coordinates)))

        if (cluster.length > 1) {
          const clusterButton = document.createElement('button')
          const memberNames = cluster.map(({ experience }) => experience.title)
          clusterButton.type = 'button'
          clusterButton.className = 'map-cluster-marker'
          clusterButton.textContent = `${cluster.length} places`
          clusterButton.setAttribute(
            'aria-label',
            `${cluster.length} places: ${memberNames.join(', ')}. Zoom in to choose one.`,
          )
          clusterButton.addEventListener('click', () => {
            map.fitBounds(clusterBounds, {
              padding: 88,
              maxZoom: 17,
              duration: 650,
            })
          })
          cluster.forEach(({ experience }) => elementsRef.current.set(experience.id, clusterButton))
          markersRef.current.push(
            new mapboxgl.Marker({ element: clusterButton, anchor: 'center' })
              .setLngLat(clusterBounds.getCenter())
              .addTo(map),
          )
          return
        }

        const { experience } = cluster[0]
        const markerButton = document.createElement('button')
        markerButton.type = 'button'
        markerButton.className = `map-category-pin is-${experience.apiCategory.toLowerCase()}`
        markerButton.setAttribute(
          'aria-label',
          `${experience.title}, ${experience.category}, ${experience.neighborhood}`,
        )

        const shape = document.createElement('span')
        shape.className = 'map-pin-shape'
        shape.setAttribute('aria-hidden', 'true')
        const template = iconTemplatesRef.current?.querySelector(
          `[data-category="${experience.apiCategory}"] svg`,
        )
        if (template) shape.append(template.cloneNode(true))
        markerButton.append(shape)

        markerButton.addEventListener('mouseenter', () => latest.current.onHover(experience.id))
        markerButton.addEventListener('mouseleave', () => latest.current.onHover(null))
        markerButton.addEventListener('focus', () => latest.current.onHover(experience.id))
        markerButton.addEventListener('blur', () => latest.current.onHover(null))
        markerButton.addEventListener('click', () => {
          map.flyTo({
            center: toLngLat(experience.coordinates),
            zoom: Math.max(map.getZoom(), 15),
            duration: 650,
          })
          latest.current.onSelect(experience.id)
        })

        elementsRef.current.set(experience.id, markerButton)
        markersRef.current.push(
          new mapboxgl.Marker({ element: markerButton, anchor: 'bottom' })
            .setLngLat(toLngLat(experience.coordinates))
            .addTo(map),
        )
      })
      setMarkerVersion((version) => version + 1)
    }

    // Keep overlapping pins reachable until the visitor zooms in.
    map.on('moveend', renderMarkers)
    renderMarkers()

    return () => {
      map.off('moveend', renderMarkers)
      clearMarkers()
    }
  }, [placesKey, cameraReady])

  // Highlight state lives on the existing elements: no rebuild on hover.
  useEffect(() => {
    const active = hoveredId ?? selectedId
    const seen = new Set<HTMLElement>()
    elementsRef.current.forEach((element, id) => {
      if (!seen.has(element)) {
        element.classList.remove('is-active', 'is-target')
        element.setAttribute('aria-pressed', 'false')
        seen.add(element)
      }
      if (id === active) element.classList.add('is-active')
      if (id === routeTargetId) element.classList.add('is-target')
      if (id === selectedId) element.setAttribute('aria-pressed', 'true')
    })
    const hovered = hoveredId ? experiences.find((place) => place.id === hoveredId) ?? null : null
    showPopup(hovered)
  }, [experiences, hoveredId, markerVersion, routeTargetId, selectedId, showPopup])

  // The visitor's own dot.
  useEffect(() => {
    const map = mapRef.current
    if (!map || !cameraReady) return
    if (!userPosition) {
      userMarkerRef.current?.remove()
      userMarkerRef.current = null
      return
    }
    if (!userMarkerRef.current) {
      const element = document.createElement('div')
      element.className = 'user-location-marker'
      element.setAttribute('role', 'img')
      element.innerHTML =
        '<span class="user-location-heading"></span><span class="user-location-pulse"></span><span class="user-location-dot"></span>'
      userMarkerRef.current = new mapboxgl.Marker({ element, anchor: 'center' })
        .setLngLat(toLngLat(userPosition.coordinates))
        .addTo(map)
    }
    const element = userMarkerRef.current.getElement()
    userMarkerRef.current.setLngLat(toLngLat(userPosition.coordinates))
    element.classList.toggle('is-sample', userPosition.accuracy === null)
    element.classList.toggle('has-heading', userPosition.heading !== null)
    element.style.setProperty('--heading', `${userPosition.heading ?? 0}deg`)
    element.setAttribute(
      'aria-label',
      userPosition.accuracy === null
        ? 'Sample start point, Kigali city centre'
        : `Your location, accurate to about ${Math.round(userPosition.accuracy)} metres`,
    )
  }, [cameraReady, userPosition])

  // "My location": fly there once a position exists for this press.
  const handledLocateRef = useRef(0)
  useEffect(() => {
    const map = mapRef.current
    if (!map || !cameraReady || !userPosition || locateNonce === handledLocateRef.current) return
    handledLocateRef.current = locateNonce
    map.flyTo({ center: toLngLat(userPosition.coordinates), zoom: Math.max(map.getZoom(), 15), duration: 900 })
  }, [locateNonce, cameraReady, userPosition])

  // Follow mode keeps the visitor centred while they move.
  useEffect(() => {
    const map = mapRef.current
    if (!map || !cameraReady || !follow || !userPosition) return
    map.easeTo({ center: toLngLat(userPosition.coordinates), duration: 700 })
  }, [follow, cameraReady, userPosition])

  // Draw the route, and frame it the first time it arrives for a destination.
  const fittedRouteRef = useRef<string | null>(null)
  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady) return
    const source = map.getSource(ROUTE_SOURCE) as mapboxgl.GeoJSONSource | undefined
    source?.setData({
      type: 'FeatureCollection',
      features: route
        ? [{ type: 'Feature', properties: { mode: route.mode }, geometry: route.geometry }]
        : [],
    })
    if (!route || !routeTargetId) {
      fittedRouteRef.current = null
      return
    }
    const key = `${routeTargetId}|${route.mode}`
    if (fittedRouteRef.current === key || follow) return
    fittedRouteRef.current = key
    const bounds = new mapboxgl.LngLatBounds()
    route.geometry.coordinates.forEach((point) => bounds.extend(point as [number, number]))
    map.fitBounds(bounds, { padding: addPadding(latest.current.padding, 64), maxZoom: 16, duration: 800 })
  }, [follow, mapReady, route, routeTargetId])

  return (
    <div className="map-region" aria-label="Map of places">
      <div className="map-canvas" ref={containerRef} />
      <div ref={iconTemplatesRef} hidden>
        {apiCategories.map((category) => {
          const Icon = categoryIcons[category]
          return (
            <span key={category} data-category={category}>
              <Icon size={15} strokeWidth={2.25} />
            </span>
          )
        })}
      </div>
      {mapError && (
        <div className="map-error" role="status">
          <p>
            {MAPBOX_TOKEN === ''
              ? 'The map is not configured (VITE_MAPBOX_TOKEN is not set). Listings are still available.'
              : 'The map could not load. Listings are still available.'}
          </p>
          {MAPBOX_TOKEN !== '' && (
            <button
              type="button"
              onClick={() => {
                setMapError(false)
                setMapReady(false)
                setMapRetryCount((count) => count + 1)
              }}
            >
              Retry map
            </button>
          )}
        </div>
      )}
    </div>
  )
}
