import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { Bookmark, MapPin, SlidersHorizontal, Star } from 'lucide-react'
import { BookingDialog } from '@/components/booking-dialog'
import { ExperienceDetailSheet } from '@/components/experience-detail-sheet'
import { LandingPage } from '@/components/landing-page'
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
  'Local Homes & Food',
  'Artisans',
  'Culture',
  'Nature & Hikes',
  'Local Guides',
] as const

type CategoryFilter = (typeof categories)[number]
type SortMode = 'top-rated' | 'name'
type LoadState = 'loading' | 'ready' | 'error'
type MobileView = 'list' | 'map'

interface NeighborhoodGroup {
  neighborhood: string
  experiences: Place[]
}

function MobileViewToggle({
  activeView,
  onChange,
  className = '',
}: {
  activeView: MobileView
  onChange: (view: MobileView) => void
  className?: string
}) {
  return (
    <div
      className={`mobile-view-toggle ${className}`.trim()}
      role="group"
      aria-label="Choose discovery view"
    >
      <button
        type="button"
        className={activeView === 'list' ? 'is-active' : ''}
        aria-pressed={activeView === 'list'}
        onClick={() => onChange('list')}
      >
        List
      </button>
      <button
        type="button"
        className={activeView === 'map' ? 'is-active' : ''}
        aria-pressed={activeView === 'map'}
        onClick={() => onChange('map')}
      >
        Map
      </button>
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
  const [mobileView, setMobileView] = useState<MobileView>('list')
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

  const visibleExperiences = useMemo(() => {
    const filtered = places.filter(
      (experience) => category === 'All' || experience.category === category,
    )

    return filtered.sort((first, second) => {
      if (sortMode === 'name') return first.title.localeCompare(second.title)

      return (
        (second.rating ?? -1) - (first.rating ?? -1) ||
        first.title.localeCompare(second.title)
      )
    })
  }, [category, places, sortMode])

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
    <div className={`app-frame${route === 'landing' ? ' is-landing' : ''}`}>
      <header className="site-header">
        <a className="site-brand" href="/" aria-label="VibeKGL home" onClick={linkHandler('/')}>
          VibeKGL
        </a>
        <span className="site-header-note">Rwanda, through local hosts</span>
        <nav className="site-navigation" aria-label="Main navigation">
          <a
            href="/explore"
            className={`nav-button${route === 'explore' ? ' is-active' : ''}`}
            aria-current={route === 'explore' ? 'page' : undefined}
            onClick={linkHandler('/explore')}
          >
            Explore
          </a>
          <a
            href="/saved"
            className={`nav-button${route === 'saved' ? ' is-active' : ''}`}
            aria-current={route === 'saved' ? 'page' : undefined}
            onClick={(event) => {
              setDetailOpen(false)
              linkHandler('/saved')(event)
            }}
          >
            Saved visits
            {savedExperiences.length > 0 && (
              <span className="saved-count">{savedExperiences.length}</span>
            )}
          </a>
        </nav>
      </header>

      {storageWarning && (
        <p className="storage-warning" role="alert">
          {storageWarning}
        </p>
      )}

      {route === 'landing' ? (
        <LandingPage places={places} loadState={loadState} />
      ) : route === 'explore' ? (
        <main className="discovery-layout">
          <section
            className={`discovery-panel${mobileView === 'map' ? ' is-mobile-hidden' : ''}`}
            aria-labelledby="discovery-title"
          >
            <div className="discovery-heading">
              <h1 id="discovery-title">Experiences, rooted in place.</h1>
              <p className="discovery-subtitle">
                Find a neighborhood story, then meet the people behind it.
              </p>
            </div>

            <MobileViewToggle activeView={mobileView} onChange={setMobileView} />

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
                  value={sortMode}
                  onChange={(event) => setSortMode(event.target.value as SortMode)}
                >
                  <option value="top-rated">Top rated</option>
                  <option value="name">Name · A to Z</option>
                </select>
              </div>
            </div>

            <div className="experience-list" aria-live="polite">
              {loadState === 'ready' && (
                <p className="result-count">
                  {visibleExperiences.length}{' '}
                  {visibleExperiences.length === 1 ? 'place' : 'places'}
                </p>
              )}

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
                                {experience.languages.length > 0 && (
                                  <span>{experience.languages.join(', ')}</span>
                                )}
                              </div>
                            </div>
                          </button>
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
                        </article>
                      )
                    })}
                  </section>
                ))
              )}
            </div>
          </section>

          <section
            className={`map-panel${mobileView === 'list' ? ' is-mobile-hidden' : ''}`}
            aria-label="Experience map"
          >
            <MobileViewToggle
              activeView={mobileView}
              className="map-view-toggle"
              onChange={setMobileView}
            />
            <div className="map-overlay-label">
              <MapPin aria-hidden="true" size={15} />
              <span>
                {visibleExperiences.length}{' '}
                {visibleExperiences.length === 1 ? 'place' : 'places'} in view
              </span>
            </div>
            <Suspense fallback={<div className="map-region" aria-label="Loading the map" />}>
              <DiscoveryMap
                experiences={visibleExperiences}
                selectedId={selectedId}
                hoveredId={hoveredId}
                isVisible={mobileView === 'map'}
                onSelect={handleSelectExperience}
              />
            </Suspense>
          </section>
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
