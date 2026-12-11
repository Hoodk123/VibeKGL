import { useMemo, useState, type MouseEvent } from 'react'
import { ArrowRight, HandCoins, MapPin, Store, UsersRound } from 'lucide-react'
import { CategoryTile } from '@/components/category-tile'
import { explorePath, linkHandler } from '@/lib/router'
import type { Place } from '@/types/place'
import '@/landing.css'

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN ?? ''
// Hosts publish places from the VibeKGL workspace on Workpeg.
const HOST_URL = import.meta.env.VITE_HOST_URL || 'https://vibekgl.workpeg.com'
const KIGALI_STATIC_MAP =
  MAPBOX_TOKEN === ''
    ? ''
    : `https://api.mapbox.com/styles/v1/mapbox/light-v11/static/30.0619,-1.9441,11.4,0/640x520@2x?logo=false&attribution=false&access_token=${encodeURIComponent(MAPBOX_TOKEN)}`

const steps = [
  {
    title: 'Pick a local host',
    body: 'Browse cooks, artisans, guides and storytellers by neighborhood, and choose someone whose day you want to share.',
  },
  {
    title: 'Meet at a public spot',
    body: 'Every host names a public meeting point, like a café, market gate or bus stop. You never need a home address.',
  },
  {
    title: 'Pay the host directly with MoMo',
    body: 'Your booking request shows the host’s MoMo pay code. You pay them yourself.',
  },
]

const differences = [
  {
    icon: UsersRound,
    title: 'Local hosts',
    body: 'People who live and work in Kigali publish their own places and set their own plans.',
  },
  {
    icon: MapPin,
    title: 'Public meeting points only',
    body: 'Pins on the map are public places to meet, never where a host lives.',
  },
  {
    icon: HandCoins,
    title: 'Money goes straight to the host',
    body: 'You pay with MoMo to the host’s own code. VibeKGL never holds your money.',
  },
]

type LoadState = 'loading' | 'ready' | 'error'

function scrollToHowItWorks(event: MouseEvent<HTMLAnchorElement>) {
  const target = document.getElementById('how-it-works')
  if (!target) return
  event.preventDefault()
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' })
  target.focus({ preventScroll: true })
}

function HeroVisual({ heroPlace, loadState }: { heroPlace: Place | null; loadState: LoadState }) {
  const [photoFailed, setPhotoFailed] = useState(false)
  const [mapFailed, setMapFailed] = useState(false)

  if (heroPlace && !photoFailed) {
    return (
      <figure className="landing-hero-visual has-photo">
        <img
          src={heroPlace.photos[0]}
          alt={`${heroPlace.title}, photo shared by the host.`}
          referrerPolicy="no-referrer"
          fetchPriority="high"
          onError={() => setPhotoFailed(true)}
        />
        <figcaption>
          <strong>{heroPlace.title}</strong>
          <span>
            {heroPlace.category} · {heroPlace.neighborhood}
          </span>
        </figcaption>
      </figure>
    )
  }

  // While places load, keep the panel quiet so a photo can replace it without a map flash.
  const showMap = loadState !== 'loading' && KIGALI_STATIC_MAP !== '' && !mapFailed
  return (
    <figure className="landing-hero-visual is-panel">
      {showMap && (
        <img
          className="landing-hero-map"
          src={KIGALI_STATIC_MAP}
          alt="Map of central Kigali."
          onError={() => setMapFailed(true)}
        />
      )}
      <figcaption>
        <strong>Kigali, Rwanda</strong>
        <span>Hosts across the city’s neighborhoods</span>
      </figcaption>
      {showMap && <small className="landing-map-credit">© Mapbox © OpenStreetMap</small>}
    </figure>
  )
}

function FeaturedHosts({ places, loadState }: { places: Place[]; loadState: LoadState }) {
  const featured = useMemo(
    () =>
      [...places]
        .sort(
          (first, second) =>
            Number(second.photos.length > 0) - Number(first.photos.length > 0) ||
            (second.rating ?? -1) - (first.rating ?? -1) ||
            first.title.localeCompare(second.title),
        )
        .slice(0, 3),
    [places],
  )

  if (loadState === 'loading') {
    return (
      <p className="landing-featured-state" role="status">
        Loading hosts…
      </p>
    )
  }
  if (loadState === 'error' || featured.length === 0) {
    return (
      <p className="landing-featured-state">
        {loadState === 'error'
          ? 'Hosts could not be loaded just now. '
          : 'Hosts are publishing their first places. '}
        <a href="/explore" onClick={linkHandler('/explore')}>
          Open the map
        </a>
      </p>
    )
  }

  return (
    <ul className="landing-featured-list">
      {featured.map((place) => (
        <li key={place.id}>
          <a
            className="landing-host-card"
            href={explorePath(place.id)}
            onClick={linkHandler(explorePath(place.id))}
          >
            <div className="landing-host-photo">
              {place.photos[0] ? (
                <img
                  src={place.photos[0]}
                  alt=""
                  loading="lazy"
                  referrerPolicy="no-referrer"
                />
              ) : (
                <CategoryTile place={place} size={28} />
              )}
            </div>
            <div className="landing-host-copy">
              <span className="landing-host-category">{place.category}</span>
              <h3>{place.title}</h3>
              <span className="landing-host-neighborhood">
                <MapPin aria-hidden="true" size={13} />
                {place.neighborhood}
              </span>
            </div>
          </a>
        </li>
      ))}
    </ul>
  )
}

export function LandingPage({ places, loadState }: { places: Place[]; loadState: LoadState }) {
  const heroPlace = places.find((place) => place.photos.length > 0) ?? null

  return (
    <main className="landing">
      <section className="landing-hero" aria-labelledby="landing-title">
        <div className="landing-hero-copy">
          <p className="landing-eyebrow">Kigali, through local hosts</p>
          <h1 id="landing-title">Spend a day in Kigali like you live here.</h1>
          <p className="landing-lede">
            Meet a local cook, artisan or guide at a public spot, spend a few hours in
            their part of the city, and pay them directly with MoMo.
          </p>
          <div className="landing-hero-actions">
            <a className="landing-primary" href="/explore" onClick={linkHandler('/explore')}>
              Explore Kigali
              <ArrowRight aria-hidden="true" size={17} />
            </a>
            <a className="landing-text-link" href="#how-it-works" onClick={scrollToHowItWorks}>
              How it works
            </a>
          </div>
        </div>
        <HeroVisual
          key={heroPlace?.id ?? 'panel'}
          heroPlace={heroPlace}
          loadState={loadState}
        />
      </section>

      <section
        className="landing-section"
        id="how-it-works"
        tabIndex={-1}
        aria-labelledby="how-title"
      >
        <h2 id="how-title">How it works</h2>
        <ol className="landing-steps">
          {steps.map((step, index) => (
            <li key={step.title}>
              <span className="landing-step-number" aria-hidden="true">
                {index + 1}
              </span>
              <h3>{step.title}</h3>
              <p>{step.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="landing-section is-linen" aria-labelledby="different-title">
        <h2 id="different-title">Why it’s different</h2>
        <ul className="landing-points">
          {differences.map(({ icon: Icon, title, body }) => (
            <li key={title}>
              <Icon aria-hidden="true" size={20} />
              <h3>{title}</h3>
              <p>{body}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="landing-section" aria-labelledby="featured-title">
        <div className="landing-section-heading">
          <h2 id="featured-title">Featured hosts</h2>
          <a href="/explore" onClick={linkHandler('/explore')}>
            See all on the map
          </a>
        </div>
        <FeaturedHosts places={places} loadState={loadState} />
      </section>

      <section className="landing-section" aria-labelledby="hosts-title">
        <div className="landing-for-hosts">
          <Store aria-hidden="true" size={22} />
          <div>
            <h2 id="hosts-title">Run a local business in Kigali? List it here.</h2>
            <p>
              Publish your place, choose a public meeting point and add your MoMo pay code.
              Visitors send requests straight to you.
            </p>
          </div>
          <a className="landing-secondary" href={HOST_URL} target="_blank" rel="noreferrer">
            List your place
          </a>
        </div>
      </section>

      <footer className="landing-footer">
        <div>
          <span className="landing-footer-brand">VibeKGL</span>
          <p>Rwanda, through local hosts.</p>
        </div>
        <nav aria-label="Footer">
          <a href="/explore" onClick={linkHandler('/explore')}>
            Explore
          </a>
          <a href="/saved" onClick={linkHandler('/saved')}>
            Saved visits
          </a>
          <a href={HOST_URL} target="_blank" rel="noreferrer">
            For hosts
          </a>
        </nav>
        <p className="landing-footer-note">
          Pins show public meeting points, not host addresses.
        </p>
      </footer>
    </main>
  )
}
