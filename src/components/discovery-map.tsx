import { useCallback, useEffect, useRef, useState } from 'react'
import {
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  setWorkerUrl,
} from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { formatExperiencePrice } from '@/lib/format-price'
import type { ExperienceHost } from '@/types/experience'
import 'maplibre-gl/dist/maplibre-gl.css'

setWorkerUrl(workerUrl)

const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty'

function toLngLat(coordinates: ExperienceHost['coordinates']) {
  return { lng: coordinates[0], lat: coordinates[1] }
}

interface DiscoveryMapProps {
  experiences: readonly ExperienceHost[]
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
  const mapRef = useRef<MapLibreMap | null>(null)
  const markersRef = useRef<Marker[]>([])
  const [mapReady, setMapReady] = useState(false)
  const [mapError, setMapError] = useState(false)
  const [mapRetryCount, setMapRetryCount] = useState(0)
  const reportMapError = useCallback(() => setMapError(true), [])

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    let map: MapLibreMap
    try {
      map = new MapLibreMap({
        container,
        style: MAP_STYLE_URL,
        center: [30.058, -1.96],
        zoom: 8,
        attributionControl: { compact: true },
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
    const handleError = reportMapError
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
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
      const bounds = new LngLatBounds()
      experiences.forEach((experience) => bounds.extend(toLngLat(experience.coordinates)))
      map.fitBounds(bounds, {
        padding: { top: 72, right: 64, bottom: 76, left: 64 },
        maxZoom: 9,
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
          Math.max(...xValues) - Math.min(...xValues) < 112 &&
          Math.max(...yValues) - Math.min(...yValues) < 34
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
        const clusterBounds = new LngLatBounds()
        cluster.forEach(({ experience }) =>
          clusterBounds.extend(toLngLat(experience.coordinates)),
        )

        if (cluster.length > 1) {
          const clusterButton = document.createElement('button')
          const memberNames = cluster.map(({ experience }) => experience.neighborhood)
          const isActive = cluster.some(
            ({ experience }) => experience.id === (hoveredId ?? selectedId),
          )
          clusterButton.type = 'button'
          clusterButton.className = `map-cluster-marker${isActive ? ' is-active' : ''}`
          clusterButton.textContent = `${cluster.length} places`
          clusterButton.setAttribute(
            'aria-label',
            `${cluster.length} experiences near ${memberNames.join(', ')}. Zoom in to compare prices.`,
          )
          clusterButton.setAttribute(
            'aria-pressed',
            String(cluster.some(({ experience }) => experience.id === selectedId)),
          )
          clusterButton.addEventListener('click', () => {
            map.fitBounds(clusterBounds, {
              padding: 88,
              maxZoom: 15,
              duration: 650,
            })
          })
          markersRef.current.push(
            new Marker({ element: clusterButton, anchor: 'center' })
              .setLngLat(clusterBounds.getCenter())
              .addTo(map),
          )
          return
        }

        const { experience } = cluster[0]
        const markerButton = document.createElement('button')
        const isActive = experience.id === (hoveredId ?? selectedId)
        markerButton.type = 'button'
        markerButton.className = `map-price-marker${isActive ? ' is-active' : ''}`
        markerButton.setAttribute(
          'aria-label',
          `${experience.title}, rating ${experience.ratings.overall.toFixed(1)}, ${formatExperiencePrice(experience.price)}`,
        )
        markerButton.setAttribute('aria-pressed', String(experience.id === selectedId))

        const rating = document.createElement('span')
        rating.textContent = experience.ratings.overall.toFixed(1)
        const separator = document.createElement('span')
        separator.setAttribute('aria-hidden', 'true')
        separator.textContent = '·'
        const price = document.createElement('span')
        price.textContent = formatExperiencePrice(experience.price)
        markerButton.append(rating, separator, price)

        markerButton.addEventListener('click', () => {
          map.flyTo({
            center: toLngLat(experience.coordinates),
            zoom: Math.max(map.getZoom(), 12),
            duration: 650,
          })
          onSelect(experience.id)
        })

        markersRef.current.push(
          new Marker({ element: markerButton, anchor: 'bottom' })
            .setLngLat(toLngLat(experience.coordinates))
            .addTo(map),
        )
      })
    }

    // Keep overlapping neighborhood pins reachable until the visitor zooms in.
    // This also rebuilds individual rating/price pills after map movement.
    map.on('moveend', renderMarkers)
    renderMarkers()

    return () => {
      map.off('moveend', renderMarkers)
      clearMarkers()
    }
  }, [experiences, hoveredId, mapReady, onSelect, selectedId])

  return (
    <div className="map-region" aria-label="Map of demo experiences">
      <div className="map-canvas" ref={containerRef} />
      {mapError && (
        <div className="map-error" role="status">
          <p>The map could not load. Experience listings are still available.</p>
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
        </div>
      )}
      <p className="map-location-note">
        Approximate public-place pins · not host addresses
      </p>
    </div>
  )
}
