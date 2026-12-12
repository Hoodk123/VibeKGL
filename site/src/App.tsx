import { lazy, Suspense, useCallback, useEffect, useMemo, useState, type CSSProperties } from 'react'
import {
  Bookmark,
  Loader2,
  Locate,
  LocateFixed,
  MapPin,
  Navigation,
  SlidersHorizontal,
  Star,
} from 'lucide-react'
import { BookingDialog } from '@/components/booking-dialog'
import type { MapPadding } from '@/components/discovery-map'
import { ExperienceDetailSheet } from '@/components/experience-detail-sheet'
import { ExploreDrawer, useIsDesktop, type SheetSnap } from '@/components/explore-drawer'
import { MapsCompare } from '@/components/maps-compare'
import { RoutePanel } from '@/components/route-panel'
import { apiCategories, categoryIcons } from '@/lib/category-icons'
import {
  distanceMeters,
  estimateWalkSeconds,
  formatDistance,
  formatDuration,
  KIGALI_CENTRE,
  useLiveRoute,
  useUserLocation,
  type TravelMode,
  type UserLocation,
} from '@/lib/geo'
import { LandingPage } from '@/components/landing-page'
import { SiteHeader } from '@/components/site-header'
import { ApiError, fetchPlaces } from '@/lib/api'
import { CategoryTile } from '@/components/category-tile'
import { linkHandler, navigate, useLocation } from '@/lib/router'
import { readSavedVisits, writeSavedVisits } from '@/lib/saved-visits'
import type { BookingRecord, Place } from '@/types/place'
import './App.css'

// Mapbox GL is large: load it only when Explore opens, never on the landing page.
const DiscoveryMap = lazy(() =>
  import('@/components/discovery-map').then((module) => ({ default: module.DiscoveryMap })),
)

const categories = [
  'All',
  'Food & Restaurants',
  'Artisans',
  'Culture',
  'Nature & Hikes',
  'Local Guides',
  'Supermarkets',
  'Local Markets',
] as const

type CategoryFilter = (typeof categories)[number]
type SortMode = 'nearest' | 'top-rated' | 'name'
type LoadState = 'loading' | 'ready' | 'error'
/** Beyond this, a visitor is not in Kigali, so we offer the city-centre start point. */
const FAR_FROM_KIGALI_METERS = 60_000

interface NeighborhoodGroup {
  neighborhood: string
  experiences: Place[]
}

/** Where distances are measured from, and the one button to change that. */
function LocationBar({
  location,
  farFromKigaliMeters,
}: {
  location: UserLocation
  farFromKigaliMeters: number | null
}) {
  const { status, source, position } = location
  let message: string
  let actions: Array<{ label: string; onClick: () => void; primary?: boolean }> = []

  if (status === 'unsupported') {
    message = 'This browser cannot share a location.'
    actions = [{ label: 'Start from Kigali centre', onClick: location.useSample, primary: true }]
  } else if (status === 'idle') {
    message = 'See how far every place is from you, live.'
    actions = [{ label: 'Use my location', onClick: location.start, primary: true }]
  } else if (status === 'locating') {
    message = 'Finding where you are…'
  } else if (status === 'denied') {
    message = 'Location is blocked for this site in your browser settings.'
    actions = [{ label: 'Start from Kigali centre', onClick: location.useSample, primary: true }]
  } else if (status === 'unavailable' && !position) {
    message = 'No GPS fix yet. Step outside or try again.'
    actions = [
      { label: 'Try again', onClick: location.start, primary: true },
      { label: 'Use Kigali centre', onClick: location.useSample },
    ]
  } else if (source === 'sample') {
    message = 'Measuring from Kigali city centre (a sample start point).'
    actions = [{ label: 'Use my real location', onClick: location.start }]
  } else if (farFromKigaliMeters !== null) {
    message = `Live, but you are ${formatDistance(farFromKigaliMeters)} from Kigali.`
    actions = [{ label: 'Try from Kigali centre', onClick: location.useSample, primary: true }]
  } else {
    const accuracy = position?.accuracy
    message =
      accuracy != null
        ? `Live location, accurate to about ${formatDistance(accuracy)}.`
        : 'Live location on.'
  }

  const isLive = status === 'watching' && source === 'gps'
  return (
    <div className={`location-bar${isLive ? ' is-live' : ''}`} role="status">
      <span className="location-bar-icon" aria-hidden="true">
        {status === 'locating' ? (
          <Loader2 size={15} className="route-spin" />
        ) : isLive ? (
          <span className="route-live-dot" />
        ) : (
          <Locate size={15} />
        )}
      </span>
      <span className="location-bar-text">{message}</span>
      {actions.map((action) => (
        <button
          key={action.label}
          type="button"
          className={action.primary ? 'is-primary' : ''}
          onClick={action.onClick}
        >
          {action.label}
        </button>
      ))}
      {isLive && (
        <button type="button" onClick={location.stop}>
          Stop
        </button>
      )}
    </div>
  )
}

function PlacePhoto({ place, className }: { place: Place; className?: string }) {
  if (!place.photos[0]) return <CategoryTile place={place} />
  return (
    <img
      src={place.photos[0]}
      alt={`${place.title}, photo shared by the host.`}
      className={className}
      loading="lazy"
      referrerPolicy="no-referrer"
    />
  )
}

function formatVisitDate(visitDate: string) {
  const [year, month, day] = visitDate.split('-').map(Number)
  if (!year || !month || !day) return visitDate
  return new Intl.DateTimeFormat('en', {
    dateStyle: 'medium',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)))
}

function App() {
  const [category, setCategory] = useState<CategoryFilter>('All')
  const [sortMode, setSortMode] = useState<SortMode>('top-rated')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [hoveredId, setHoveredId] = useState<string | null>(null)
  const [sortTouched, setSortTouched] = useState(false)
  const location = useUserLocation()
  const isDesktop = useIsDesktop()
  const [sheetSnap, setSheetSnap] = useState<SheetSnap>('half')
  const [mapPadding, setMapPadding] = useState<MapPadding>({ top: 76, right: 0, bottom: 0, left: 0 })
  const [routeTargetId, setRouteTargetId] = useState<string | null>(null)
  const [travelMode, setTravelMode] = useState<TravelMode>('walking')
  const [follow, setFollow] = useState(false)
  const [locateNonce, setLocateNonce] = useState(0)
  const { route, params } = useLocation()
  const requestedPlaceId = route === 'explore' ? params.get('place') : null
  const [detailOpen, setDetailOpen] = useState(false)
  const [bookingOpen, setBookingOpen] = useState(false)
  const [savedVisitState, setSavedVisitState] = useState(readSavedVisits)
  const [places, setPlaces] = useState<Place[]>([])
  const [loadState, setLoadState] = useState<LoadState>('loading')
  const [loadError, setLoadError] = useState('')
  const [loadAttempt, setLoadAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchPlaces(controller.signal)
      .then((result) => {
        setPlaces(result)
        setLoadState('ready')
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        console.error('Unable to load places.', error)
        setLoadError(
          error instanceof ApiError ? error.message : 'Places could not be loaded.',
        )
        setLoadState('error')
      })
    return () => controller.abort()
  }, [loadAttempt])

  const retryLoad = () => {
    setLoadState('loading')
    setLoadError('')
    setLoadAttempt((count) => count + 1)
  }

  const userCoordinates = location.position?.coordinates ?? null
  // Live straight-line distance to every place, recomputed on each GPS update.
  const distances = useMemo(() => {
    const result = new Map<string, number>()
    if (!userCoordinates) return result
    places.forEach((place) => result.set(place.id, distanceMeters(userCoordinates, place.coordinates)))
    return result
  }, [places, userCoordinates])

  const farFromKigaliMeters = useMemo(() => {
    if (!userCoordinates || location.source !== 'gps') return null
    const meters = distanceMeters(userCoordinates, KIGALI_CENTRE)
    return meters > FAR_FROM_KIGALI_METERS ? meters : null
  }, [location.source, userCoordinates])

  // Nearest first once we know where the visitor is, unless they chose a sort.
  const effectiveSort: SortMode =
    sortMode === 'nearest' && !userCoordinates
      ? 'top-rated'
      : !sortTouched && userCoordinates
        ? 'nearest'
        : sortMode

  const visibleExperiences = useMemo(() => {
    const filtered = places.filter(
      (experience) => category === 'All' || experience.category === category,
    )

    return filtered.sort((first, second) => {
      if (effectiveSort === 'nearest') {
        return (distances.get(first.id) ?? 0) - (distances.get(second.id) ?? 0)
      }
      if (effectiveSort === 'name') return first.title.localeCompare(second.title)

      return (
        (second.rating ?? -1) - (first.rating ?? -1) ||
        first.title.localeCompare(second.title)
      )
    })
  }, [category, distances, effectiveSort, places])

  const routeTarget = places.find((place) => place.id === routeTargetId) ?? null
  const routeState = useLiveRoute(userCoordinates, routeTarget?.coordinates ?? null, travelMode)
  const currentRoute =
    routeState.status === 'ready'
      ? routeState.route
      : routeState.status === 'loading'
        ? routeState.previous
        : null

  // The route card covers the top of a phone and the top right of a wide screen.
  const cameraPadding = useMemo<MapPadding>(
    () =>
      routeTarget
        ? isDesktop
          ? { ...mapPadding, right: Math.max(mapPadding.right, 360) }
          : { ...mapPadding, top: mapPadding.top + 150 }
        : mapPadding,
    [isDesktop, mapPadding, routeTarget],
  )

  const handleStartRoute = useCallback(
    (id: string) => {
      setRouteTargetId(id)
      setDetailOpen(false)
      setFollow(false)
      if (!location.position && location.status !== 'locating') {
        if (location.status === 'denied' || location.status === 'unsupported') location.useSample()
        else location.start()
      }
      if (!isDesktop) setSheetSnap('peek')
    },
    [isDesktop, location],
  )

  const handleEndRoute = useCallback(() => {
    setRouteTargetId(null)
    setFollow(false)
  }, [])

  const handleFollowBreak = useCallback(() => setFollow(false), [])

  const handleLocate = () => {
    if (location.status !== 'watching' && location.status !== 'locating') location.start()
    setLocateNonce((count) => count + 1)
  }

  const neighborhoods = useMemo(() => {
    const groups = new Map<string, NeighborhoodGroup>()
    visibleExperiences.forEach((experience) => {
      const key = experience.neighborhood
      const group = groups.get(key)
      if (group) {
        group.experiences.push(experience)
      } else {
        groups.set(key, {
          neighborhood: experience.neighborhood,
          experiences: [experience],
        })
      }
    })
    return [...groups.values()]
  }, [visibleExperiences])

  const savedExperienceIds = useMemo(
    () =>
      [...new Set([
        ...savedVisitState.data.experienceIds,
        ...savedVisitState.data.bookings.map((booking) => booking.placeId),
      ])],
    [savedVisitState.data],
  )
  const savedExperiences = useMemo(
    () =>
      places.filter((experience) => savedExperienceIds.includes(experience.id)),
    [places, savedExperienceIds],
  )
  const selectedExperience =
    places.find((experience) => experience.id === selectedId) ?? null
  const storageWarning =
    savedVisitState.error === 'invalid'
      ? 'Saved visits could not be read because the stored data is invalid. Saving again will replace it with a fresh local copy.'
      : savedVisitState.error === 'unavailable'
        ? 'This browser could not access saved visits. Changes remain in this tab only and may not be available offline.'
        : null

  const persistSavedVisits = useCallback((data: typeof savedVisitState.data) => {
    const written = writeSavedVisits(data)
    setSavedVisitState({ data, error: written ? null : 'unavailable' })
    return written
  }, [])

  const handleToggleSaved = useCallback(
    (experienceId: string) => {
      const isSaved = savedVisitState.data.experienceIds.includes(experienceId)
      const experienceIds = isSaved
        ? savedVisitState.data.experienceIds.filter((id) => id !== experienceId)
        : [...savedVisitState.data.experienceIds, experienceId]
      persistSavedVisits({ ...savedVisitState.data, experienceIds })
    },
    [persistSavedVisits, savedVisitState.data],
  )

  const handleBookingCreated = useCallback(
    (booking: BookingRecord) =>
      persistSavedVisits({
        ...savedVisitState.data,
        bookings: [booking, ...savedVisitState.data.bookings],
      }),
    [persistSavedVisits, savedVisitState.data],
  )

  const handleSelectExperience = useCallback((id: string) => {
    setSelectedId(id)
    setDetailOpen(true)
  }, [])

  const handleCategoryChange = (nextCategory: CategoryFilter) => {
    setCategory(nextCategory)
    setSelectedId(null)
    setDetailOpen(false)
    setHoveredId(null)
  }

  // A landing card links to /explore?place=<id>: open that place once places arrive.
  const [openedRequest, setOpenedRequest] = useState<string | null>(null)
  if (requestedPlaceId && loadState === 'ready' && openedRequest !== requestedPlaceId) {
    setOpenedRequest(requestedPlaceId)
    if (places.some((place) => place.id === requestedPlaceId)) {
      setSelectedId(requestedPlaceId)
      setDetailOpen(true)
    }
  }
  useEffect(() => {
    if (requestedPlaceId && openedRequest === requestedPlaceId) {
      navigate('/explore', { replace: true })
    }
  }, [openedRequest, requestedPlaceId])

  const getBookingsForExperience = (experienceId: string) =>
    savedVisitState.data.bookings.filter(
      (booking) => booking.placeId === experienceId,
    )

  return (
    <div
      className={`app-frame${route === 'landing' ? ' is-landing' : ''}${route === 'explore' ? ' is-explore' : ''}`}
    >
      <SiteHeader
        route={route}
        savedCount={savedExperiences.length}
        onOpenSaved={() => setDetailOpen(false)}
      />

      {storageWarning && (
        <p className="storage-warning" role="alert">
          {storageWarning}
        </p>
      )}

      {route === 'landing' ? (
        <LandingPage places={places} loadState={loadState} />
      ) : route === 'explore' ? (
        <main
          className="explore-layout"
          aria-labelledby="discovery-title"
          style={
            {
              '--map-top-inset': `${mapPadding.top}px`,
              '--map-left-inset': `${mapPadding.left}px`,
              '--map-bottom-inset': `${mapPadding.bottom}px`,
            } as CSSProperties
          }
        >
          <section className="explore-map" aria-label="Experience map">
            <Suspense fallback={<div className="map-region" aria-label="Loading the map" />}>
              <DiscoveryMap
                experiences={visibleExperiences}
                selectedId={selectedId}
                hoveredId={hoveredId}
                distances={distances}
                userPosition={location.position}
                route={currentRoute}
                routeTargetId={routeTargetId}
                follow={follow}
                padding={cameraPadding}
                locateNonce={locateNonce}
                onSelect={handleSelectExperience}
                onHover={setHoveredId}
                onFollowBreak={handleFollowBreak}
              />
            </Suspense>

            <button
              type="button"
              className={`map-locate-button is-${location.status}`}
              aria-label={
                location.status === 'watching' ? 'Centre the map on my location' : 'Show my location'
              }
              onClick={handleLocate}
            >
              {location.status === 'locating' ? (
                <Loader2 aria-hidden="true" size={18} className="route-spin" />
              ) : location.status === 'watching' ? (
                <LocateFixed aria-hidden="true" size={18} />
              ) : (
                <Locate aria-hidden="true" size={18} />
              )}
            </button>

            <ul className="map-legend" aria-label="Pin colors by category">
              {apiCategories.map((item) => {
                const Icon = categoryIcons[item]
                return (
                  <li key={item} className={`is-${item.toLowerCase()}`}>
                    <Icon aria-hidden="true" size={12} strokeWidth={2.25} />
                    {item}
                  </li>
                )
              })}
            </ul>
          </section>

          {routeTarget && (
            <RoutePanel
              place={routeTarget}
              route={routeState}
              mode={travelMode}
              straightMeters={distances.get(routeTarget.id) ?? null}
              isSample={location.source === 'sample'}
              locating={location.status === 'locating'}
              follow={follow}
              onModeChange={setTravelMode}
              onFollowChange={setFollow}
              onEnd={handleEndRoute}
            />
          )}

          <ExploreDrawer
            snap={sheetSnap}
            onSnapChange={setSheetSnap}
            onPaddingChange={setMapPadding}
            collapsedLabel={`${visibleExperiences.length} ${visibleExperiences.length === 1 ? 'place' : 'places'}`}
            header={
              <>
                <div className="discovery-heading">
                  <h1 id="discovery-title">Experiences, rooted in place.</h1>
                  <p className="discovery-subtitle">
                    {loadState === 'ready'
                      ? `${visibleExperiences.length} ${visibleExperiences.length === 1 ? 'place' : 'places'}${
                          location.position ? ', nearest first' : ''
                        } · find a neighborhood story, then meet the people behind it.`
                      : 'Find a neighborhood story, then meet the people behind it.'}
                  </p>
                </div>

                <LocationBar
                  location={location}
                  farFromKigaliMeters={farFromKigaliMeters}
                />

                <div className="discovery-controls">
                  <div
                    className="filter-row"
                    role="group"
                    aria-label="Filter by experience category"
                  >
                    {categories.map((item) => (
                      <button
                        type="button"
                        className={`filter-chip${category === item ? ' is-active' : ''}`}
                        aria-pressed={category === item}
                        key={item}
                        onClick={() => handleCategoryChange(item)}
                      >
                        {item}
                      </button>
                    ))}
                  </div>

                  <div className="sort-row">
                    <label htmlFor="sort-experiences">
                      <SlidersHorizontal aria-hidden="true" size={15} />
                      Sort
                    </label>
                    <select
                      id="sort-experiences"
                      value={effectiveSort}
                      onChange={(event) => {
                        setSortTouched(true)
                        setSortMode(event.target.value as SortMode)
                      }}
                    >
                      <option value="nearest" disabled={!location.position}>
                        Nearest to me{location.position ? '' : ' (turn on location)'}
                      </option>
                      <option value="top-rated">Top rated</option>
                      <option value="name">Name · A to Z</option>
                    </select>
                  </div>
                </div>
              </>
            }
          >
            <div className="experience-list" aria-live="polite">
              <MapsCompare />

              {loadState === 'loading' ? (
                <div className="empty-state" role="status">
                  <MapPin aria-hidden="true" size={20} />
                  <p>Loading places…</p>
                </div>
              ) : loadState === 'error' ? (
                <div className="empty-state places-state" role="alert">
                  <p>{loadError}</p>
                  <button type="button" onClick={retryLoad}>
                    Try again
                  </button>
                </div>
              ) : neighborhoods.length === 0 ? (
                <div className="empty-state">
                  <MapPin aria-hidden="true" size={20} />
                  <p>
                    {places.length === 0
                      ? 'No places are published yet. Check back soon.'
                      : 'No places match this category yet.'}
                  </p>
                </div>
              ) : (
                neighborhoods.map((group) => (
                  <section
                    className="neighborhood-group"
                    key={group.neighborhood}
                    aria-label={group.neighborhood}
                  >
                    <div className="neighborhood-heading">
                      <h2>{group.neighborhood}</h2>
                    </div>
                    {group.experiences.map((experience) => {
                      const isSaved = savedVisitState.data.experienceIds.includes(
                        experience.id,
                      )
                      const meters = distances.get(experience.id)
                      const isRouting = routeTargetId === experience.id
                      return (
                        <article
                          className={`experience-card${selectedId === experience.id ? ' is-selected' : ''}`}
                          key={experience.id}
                          onMouseEnter={() => setHoveredId(experience.id)}
                          onMouseLeave={() =>
                            setHoveredId((current) =>
                              current === experience.id ? null : current,
                            )
                          }
                        >
                          <button
                            type="button"
                            className="experience-card-main"
                            aria-pressed={selectedId === experience.id}
                            onFocus={() => setHoveredId(experience.id)}
                            onBlur={() =>
                              setHoveredId((current) =>
                                current === experience.id ? null : current,
                              )
                            }
                            onClick={() => handleSelectExperience(experience.id)}
                          >
                            <div className="experience-photo-wrap">
                              <PlacePhoto place={experience} className="experience-photo" />
                            </div>
                            <div className="experience-card-copy">
                              <div className="experience-card-kicker">
                                <span>{experience.category}</span>
                              </div>
                              <h3>{experience.title}</h3>
                              {experience.tagline !== '' && (
                                <p className="experience-host-line">{experience.tagline}</p>
                              )}
                              <div className="experience-card-meta">
                                {experience.rating !== null && (
                                  <span className="experience-rating">
                                    <Star aria-hidden="true" size={14} fill="currentColor" />
                                    {experience.rating.toFixed(1)}
                                  </span>
                                )}
                                {meters !== undefined ? (
                                  <span className="experience-distance">
                                    {formatDistance(meters)}
                                    {meters < 25_000 &&
                                      ` · ~${formatDuration(estimateWalkSeconds(meters))} walk`}
                                  </span>
                                ) : (
                                  experience.languages.length > 0 && (
                                    <span>{experience.languages.join(', ')}</span>
                                  )
                                )}
                              </div>
                            </div>
                          </button>
                          <div className="card-side-actions">
                            <button
                              type="button"
                              className="card-save-button"
                              aria-label={
                                isSaved
                                  ? `Remove ${experience.title} from saved visits`
                                  : `Save ${experience.title} for later`
                              }
                              aria-pressed={isSaved}
                              onClick={() => handleToggleSaved(experience.id)}
                            >
                              <Bookmark
                                aria-hidden="true"
                                size={16}
                                fill={isSaved ? 'currentColor' : 'none'}
                              />
                            </button>
                            <button
                              type="button"
                              className="card-route-button"
                              aria-label={`Route to ${experience.title}`}
                              aria-pressed={isRouting}
                              onClick={() => handleStartRoute(experience.id)}
                            >
                              <Navigation aria-hidden="true" size={15} />
                            </button>
                          </div>
                        </article>
                      )
                    })}
                  </section>
                ))
              )}

              <p className="explore-location-note">
                Pins show public meeting points, not host addresses. Your location stays on this
                device; it is only sent to Mapbox to draw a route you ask for.
              </p>
            </div>
          </ExploreDrawer>
        </main>
      ) : (
        <main className="saved-page" aria-labelledby="saved-title">
          <div className="saved-page-heading">
            <h1 id="saved-title">Saved visits</h1>
            <p>
              Your saved places and booking references stay on this device. Saved
              places show here while they are still published.
            </p>
          </div>

          {savedExperiences.length === 0 ? (
            <div className="saved-empty-state">
              <Bookmark aria-hidden="true" size={23} />
              <h2>Start a short list for your trip.</h2>
              <p>Save a place or send a booking request to keep it here.</p>
              <a href="/explore" className="saved-empty-link" onClick={linkHandler('/explore')}>
                Explore experiences
              </a>
            </div>
          ) : (
            <div className="saved-visit-list">
              {savedExperiences.map((experience) => {
                const isSaved = savedVisitState.data.experienceIds.includes(experience.id)
                const bookings = getBookingsForExperience(experience.id)
                return (
                  <article className="saved-visit-card" key={experience.id}>
                    <div className="saved-visit-heading">
                      <button
                        type="button"
                        className="saved-visit-main"
                        onClick={() => handleSelectExperience(experience.id)}
                      >
                        <div className="saved-photo-wrap">
                          <PlacePhoto place={experience} />
                        </div>
                        <div>
                          <span className="saved-neighborhood">{experience.neighborhood}</span>
                          <h2>{experience.title}</h2>
                          <span className="saved-visit-price">{experience.category}</span>
                        </div>
                      </button>
                      <button
                        type="button"
                        className="saved-toggle-button"
                        aria-label={
                          isSaved
                            ? `Remove ${experience.title} from saved places`
                            : `Save ${experience.title} as a place`
                        }
                        aria-pressed={isSaved}
                        onClick={() => handleToggleSaved(experience.id)}
                      >
                        <Bookmark
                          aria-hidden="true"
                          size={16}
                          fill={isSaved ? 'currentColor' : 'none'}
                        />
                        {isSaved ? 'Saved' : 'Save place'}
                      </button>
                    </div>

                    {bookings.length > 0 && (
                      <div className="saved-booking-list">
                        {bookings.map((booking) => (
                          <div className="saved-booking" key={booking.reference}>
                            <div>
                              <span className="saved-booking-label">
                                Request sent · awaiting the host
                              </span>
                              <strong>{booking.reference}</strong>
                            </div>
                            <p>
                              {formatVisitDate(booking.visitDate)} · {booking.guestCount}{' '}
                              {booking.guestCount === 1 ? 'guest' : 'guests'}
                              {booking.payWithMomo !== '' &&
                                ` · Pay with MoMo: ${booking.payWithMomo}`}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </article>
                )
              })}
            </div>
          )}
        </main>
      )}

      <ExperienceDetailSheet
        experience={selectedExperience}
        open={detailOpen}
        isSaved={
          selectedExperience
            ? savedVisitState.data.experienceIds.includes(selectedExperience.id)
            : false
        }
        bookings={
          selectedExperience
            ? getBookingsForExperience(selectedExperience.id)
            : []
        }
        onOpenChange={(open) => {
          setDetailOpen(open)
          if (!open) setBookingOpen(false)
        }}
        onToggleSaved={handleToggleSaved}
        onBook={() => setBookingOpen(true)}
        distanceLabel={
          selectedExperience && distances.has(selectedExperience.id)
            ? formatDistance(distances.get(selectedExperience.id)!)
            : null
        }
        onRoute={
          route === 'explore' && selectedExperience
            ? () => handleStartRoute(selectedExperience.id)
            : undefined
        }
      />

      {selectedExperience && (
        <BookingDialog
          experience={selectedExperience}
          open={bookingOpen}
          onOpenChange={setBookingOpen}
          onBookingCreated={handleBookingCreated}
        />
      )}
    </div>
  )
}

export default App
