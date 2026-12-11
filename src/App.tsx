import { useCallback, useMemo, useState } from 'react'
import { Bookmark, MapPin, SlidersHorizontal, Star } from 'lucide-react'
import { DiscoveryMap } from '@/components/discovery-map'
import { ExperienceDetailSheet } from '@/components/experience-detail-sheet'
import { SandboxBookingDialog } from '@/components/sandbox-booking-dialog'
import { experienceHosts } from '@/data/experiences'
import { formatExperiencePrice } from '@/lib/format-price'
import { readSavedVisits, writeSavedVisits } from '@/lib/saved-visits'
import type {
  BookingRecord,
  ExperienceHost,
} from '@/types/experience'
import './App.css'

const categories = [
  'All',
  'Local Homes & Food',
  'Artisans & Culture',
  'Nature & Hikes',
  'Local Guides',
] as const

type CategoryFilter = (typeof categories)[number]
type SortMode = 'top-rated' | 'price-low-to-high'
type MobileView = 'list' | 'map'
type ActiveTab = 'discover' | 'saved'

interface NeighborhoodGroup {
  neighborhood: string
  district: string
  experiences: ExperienceHost[]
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

function priceSortValue(experience: ExperienceHost) {
  return experience.price.currency === 'USD'
    ? experience.price.amount * 1000
    : experience.price.amount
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
  const [activeTab, setActiveTab] = useState<ActiveTab>('discover')
  const [detailOpen, setDetailOpen] = useState(false)
  const [bookingOpen, setBookingOpen] = useState(false)
  const [savedVisitState, setSavedVisitState] = useState(readSavedVisits)

  const visibleExperiences = useMemo(() => {
    const filtered = experienceHosts.filter(
      (experience) => category === 'All' || experience.category === category,
    )

    return filtered.sort((first, second) => {
      if (sortMode === 'price-low-to-high') {
        return (
          priceSortValue(first) - priceSortValue(second) ||
          first.title.localeCompare(second.title)
        )
      }

      return (
        second.ratings.trustScore - first.ratings.trustScore ||
        second.ratings.overall - first.ratings.overall ||
        first.title.localeCompare(second.title)
      )
    })
  }, [category, sortMode])

  const neighborhoods = useMemo(() => {
    const groups = new Map<string, NeighborhoodGroup>()
    visibleExperiences.forEach((experience) => {
      const key = `${experience.neighborhood}-${experience.district}`
      const group = groups.get(key)
      if (group) {
        group.experiences.push(experience)
      } else {
        groups.set(key, {
          neighborhood: experience.neighborhood,
          district: experience.district,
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
        ...savedVisitState.data.bookings.map((booking) => booking.experienceId),
      ])],
    [savedVisitState.data],
  )
  const savedExperiences = useMemo(
    () =>
      experienceHosts.filter((experience) => savedExperienceIds.includes(experience.id)),
    [savedExperienceIds],
  )
  const selectedExperience =
    experienceHosts.find((experience) => experience.id === selectedId) ?? null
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

  const getBookingsForExperience = (experienceId: string) =>
    savedVisitState.data.bookings.filter(
      (booking) => booking.experienceId === experienceId,
    )

  return (
    <div className="app-frame">
      <header className="site-header">
        <a className="site-brand" href="/" aria-label="VibeKGL home">
          VibeKGL
        </a>
        <span className="site-header-note">Rwanda, through local hosts</span>
        <nav className="site-navigation" aria-label="Main navigation">
          <button
            type="button"
            className={`nav-button${activeTab === 'discover' ? ' is-active' : ''}`}
            aria-current={activeTab === 'discover' ? 'page' : undefined}
            onClick={() => {
              setActiveTab('discover')
              setDetailOpen(false)
            }}
          >
            Explore
          </button>
          <button
            type="button"
            className={`nav-button${activeTab === 'saved' ? ' is-active' : ''}`}
            aria-current={activeTab === 'saved' ? 'page' : undefined}
            onClick={() => {
              setActiveTab('saved')
              setDetailOpen(false)
            }}
          >
            Saved visits
            {savedExperiences.length > 0 && (
              <span className="saved-count">{savedExperiences.length}</span>
            )}
          </button>
        </nav>
      </header>

      {storageWarning && (
        <p className="storage-warning" role="alert">
          {storageWarning}
        </p>
      )}

      {activeTab === 'discover' ? (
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
                  <option value="top-rated">Top Rated · VibeKGL Score</option>
                  <option value="price-low-to-high">Price · Low to High</option>
                </select>
              </div>
            </div>

            <div className="list-disclosure">
              <span>
                Demo hosts, ratings, reviews, and prices. Pins show approximate public
                places, not host addresses.
              </span>
              <span className="price-sort-note">
                Price sort uses a demo-only 1,000 RWF / USD comparison rate.
              </span>
            </div>

            <div className="experience-list" aria-live="polite">
              <p className="result-count">
                {visibleExperiences.length} demo{' '}
                {visibleExperiences.length === 1 ? 'experience' : 'experiences'}
              </p>

              {neighborhoods.length === 0 ? (
                <div className="empty-state">
                  <MapPin aria-hidden="true" size={20} />
                  <p>No experiences match this category yet.</p>
                </div>
              ) : (
                neighborhoods.map((group) => (
                  <section
                    className="neighborhood-group"
                    key={`${group.neighborhood}-${group.district}`}
                    aria-label={`${group.neighborhood}, ${group.district}`}
                  >
                    <div className="neighborhood-heading">
                      <h2>{group.neighborhood}</h2>
                      <span>{group.district}</span>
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
                              <img
                                src={experience.photo.url}
                                alt={experience.photo.alt}
                                className="experience-photo"
                                loading="lazy"
                              />
                              <span>Illustrative · {experience.photo.source}</span>
                            </div>
                            <div className="experience-card-copy">
                              <div className="experience-card-kicker">
                                <span>{experience.category}</span>
                                <span className="demo-host-tag">DEMO HOST</span>
                              </div>
                              <h3>{experience.title}</h3>
                              <p className="experience-host-line">
                                {experience.host.name} · {experience.host.role}
                              </p>
                              <div className="experience-card-meta">
                                <span className="experience-rating">
                                  <Star aria-hidden="true" size={14} fill="currentColor" />
                                  {experience.ratings.overall.toFixed(1)}
                                </span>
                                <span>{experience.ratings.reviewCount} demo reviews</span>
                                <span>Trust {experience.ratings.trustScore} · demo</span>
                                <strong>{formatExperiencePrice(experience.price)}</strong>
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
              <span>{visibleExperiences.length} places in view</span>
            </div>
            <DiscoveryMap
              experiences={visibleExperiences}
              selectedId={selectedId}
              hoveredId={hoveredId}
              isVisible={mobileView === 'map'}
              onSelect={handleSelectExperience}
            />
          </section>
        </main>
      ) : (
        <main className="saved-page" aria-labelledby="saved-title">
          <div className="saved-page-heading">
            <h1 id="saved-title">Saved visits</h1>
            <p>
              Your places and sandbox references stay on this device. Listing details
              remain available offline; photos and map tiles are not stored.
            </p>
          </div>

          {savedExperiences.length === 0 ? (
            <div className="saved-empty-state">
              <Bookmark aria-hidden="true" size={23} />
              <h2>Start a short list for your trip.</h2>
              <p>Save a place or create a sandbox reference to keep it here.</p>
              <button type="button" className="saved-empty-link" onClick={() => setActiveTab('discover')}>
                Explore experiences
              </button>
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
                          <img src={experience.photo.url} alt={experience.photo.alt} />
                          <span>Illustrative · {experience.photo.source}</span>
                        </div>
                        <div>
                          <span className="saved-neighborhood">
                            {experience.neighborhood}, {experience.district}
                          </span>
                          <h2>{experience.title}</h2>
                          <span className="saved-visit-price">
                            {formatExperiencePrice(experience.price)} · {experience.durationMinutes}{' '}
                            min
                          </span>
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
                          <div className="saved-booking" key={booking.id}>
                            <div>
                              <span className="saved-booking-label">
                                Sandbox reference · no payment taken
                              </span>
                              <strong>{booking.bookingCode}</strong>
                            </div>
                            <p>
                              {formatVisitDate(booking.visitDate)} · {booking.guestCount}{' '}
                              {booking.guestCount === 1 ? 'guest' : 'guests'}
                              {booking.tipAmount > 0 &&
                                ` · tip ${formatExperiencePrice({
                                  amount: booking.tipAmount,
                                  currency: booking.tipCurrency,
                                })}`}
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
        <SandboxBookingDialog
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
