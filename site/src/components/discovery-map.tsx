import { useCallback, useEffect, useRef, useState } from 'react'
import mapboxgl from 'mapbox-gl'
import { apiCategories, categoryIcons } from '@/lib/category-icons'
import type { Place } from '@/types/place'
import 'mapbox-gl/dist/mapbox-gl.css'

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN ?? ''
const MAP_STYLE_URL = 'mapbox://styles/mapbox/streets-v12'
const KIGALI: [number, number] = [30.0619, -1.9441]

function toLngLat(coordinates: Place['coordinates']) {
  return { lng: coordinates[0], lat: coordinates[1] }
}

interface DiscoveryMapProps {
  experiences: readonly Place[]
  selectedId: string | null
  hoveredId: string | null
  isVisible: boolean
  onSelect: (id: string) => void
}

export function DiscoveryMap({
  experiences,
  selectedId,
  hoveredId,
  isVisible,
  onSelect,
}: DiscoveryMapProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<mapboxgl.Map | null>(null)
  const markersRef = useRef<mapboxgl.Marker[]>([])
  // Markers are plain DOM, so each pin clones its category icon from these React-rendered SVGs.
  const iconTemplatesRef = useRef<HTMLDivElement>(null)
  const [mapReady, setMapReady] = useState(false)
  const [mapError, setMapError] = useState(MAPBOX_TOKEN === '')
  const [mapRetryCount, setMapRetryCount] = useState(0)
  const reportMapError = useCallback(() => setMapError(true), [])

  useEffect(() => {
    const container = containerRef.current
    if (!container || MAPBOX_TOKEN === '') return

    let map: mapboxgl.Map
    try {
      map = new mapboxgl.Map({
        accessToken: MAPBOX_TOKEN,
        container,
        style: MAP_STYLE_URL,
        center: KIGALI,
        zoom: 11,
        attributionControl: true,
      })
    } catch (error) {
      console.error('Unable to initialize the experience map.', error)
      queueMicrotask(reportMapError)
      return
    }

    mapRef.current = map
    const handleLoad = () => {
      setMapError(false)
      setMapReady(true)
    }
    // Only a failed style or a refused token breaks the map; one missing tile does not.
    const handleError = (event: { error: Error }) => {
      const status = (event.error as Error & { status?: number }).status
      if (!map.isStyleLoaded() || status === 401 || status === 403) reportMapError()
    }
    map.addControl(new mapboxgl.NavigationControl({ showCompass: false }), 'top-right')
    map.on('load', handleLoad)
    map.on('error', handleError)

    return () => {
      map.off('load', handleLoad)
      map.off('error', handleError)
      markersRef.current.forEach((marker) => marker.remove())
      markersRef.current = []
      map.remove()
      mapRef.current = null
    }
  }, [mapRetryCount, reportMapError])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady || experiences.length === 0) return

    const frame = requestAnimationFrame(() => {
      if (map.getContainer().clientWidth === 0) return

      map.resize()
      const bounds = new mapboxgl.LngLatBounds()
      experiences.forEach((experience) => bounds.extend(toLngLat(experience.coordinates)))
      map.fitBounds(bounds, {
        padding: { top: 72, right: 64, bottom: 76, left: 64 },
        maxZoom: 14,
        duration: 450,
      })
    })

    return () => cancelAnimationFrame(frame)
  }, [experiences, isVisible, mapReady])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !mapReady) return

    const clearMarkers = () => {
      markersRef.current.forEach((marker) => marker.remove())
      markersRef.current = []
    }

    const renderMarkers = () => {
      clearMarkers()
      const projected = experiences.map((experience) => ({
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
        if (nearbyCluster) {
          nearbyCluster.push(item)
        } else {
          clusters.push([item])
        }
      })

      clusters.forEach((cluster) => {
        const clusterBounds = new mapboxgl.LngLatBounds()
        cluster.forEach(({ experience }) =>
          clusterBounds.extend(toLngLat(experience.coordinates)),
        )

        if (cluster.length > 1) {
          const clusterButton = document.createElement('button')
          const memberNames = cluster.map(({ experience }) => experience.title)
          const isActive = cluster.some(
            ({ experience }) => experience.id === (hoveredId ?? selectedId),
          )
          clusterButton.type = 'button'
          clusterButton.className = `map-cluster-marker${isActive ? ' is-active' : ''}`
          clusterButton.textContent = `${cluster.length} places`
          clusterButton.setAttribute(
            'aria-label',
            `${cluster.length} places: ${memberNames.join(', ')}. Zoom in to choose one.`,
          )
          clusterButton.setAttribute(
            'aria-pressed',
            String(cluster.some(({ experience }) => experience.id === selectedId)),
          )
          clusterButton.addEventListener('click', () => {
            map.fitBounds(clusterBounds, {
              padding: 88,
              maxZoom: 17,
              duration: 650,
            })
          })
          markersRef.current.push(
            new mapboxgl.Marker({ element: clusterButton, anchor: 'center' })
              .setLngLat(clusterBounds.getCenter())
              .addTo(map),
          )
          return
        }

        const { experience } = cluster[0]
        const markerButton = document.createElement('button')
        const isActive = experience.id === (hoveredId ?? selectedId)
        markerButton.type = 'button'
        markerButton.className = `map-category-pin is-${experience.apiCategory.toLowerCase()}${isActive ? ' is-active' : ''}`
        markerButton.setAttribute(
          'aria-label',
          `${experience.title}, ${experience.category}, ${experience.neighborhood}`,
        )
        markerButton.setAttribute('aria-pressed', String(experience.id === selectedId))
        markerButton.title = experience.title

        const shape = document.createElement('span')
        shape.className = 'map-pin-shape'
        shape.setAttribute('aria-hidden', 'true')
        const template = iconTemplatesRef.current?.querySelector(
          `[data-category="${experience.apiCategory}"] svg`,
        )
        if (template) shape.append(template.cloneNode(true))
        markerButton.append(shape)

        markerButton.addEventListener('click', () => {
          map.flyTo({
            center: toLngLat(experience.coordinates),
            zoom: Math.max(map.getZoom(), 14),
            duration: 650,
          })
          onSelect(experience.id)
        })

        markersRef.current.push(
          new mapboxgl.Marker({ element: markerButton, anchor: 'bottom' })
            .setLngLat(toLngLat(experience.coordinates))
            .addTo(map),
        )
      })
    }

    // Keep overlapping pins reachable until the visitor zooms in.
    map.on('moveend', renderMarkers)
    renderMarkers()

    return () => {
      map.off('moveend', renderMarkers)
      clearMarkers()
    }
  }, [experiences, hoveredId, mapReady, onSelect, selectedId])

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
      <ul className="map-legend" aria-label="Pin colors by category">
        {apiCategories.map((category) => {
          const Icon = categoryIcons[category]
          return (
            <li key={category} className={`is-${category.toLowerCase()}`}>
              <Icon aria-hidden="true" size={12} strokeWidth={2.25} />
              {category}
            </li>
          )
        })}
      </ul>
      <p className="map-location-note">
        Pins show public meeting points · not host addresses
      </p>
    </div>
  )
}
