import { useMemo, useState, type MouseEvent } from 'react'
import {
  ArrowRight,
  HandCoins,
  Image as ImageIcon,
  MapPin,
  MapPinned,
  Smartphone,
  Store,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'
import { CategoryTile } from '@/components/category-tile'
import { HeroGlow, HeroHeadline, HostCardFrame, Marquee, RevealOnScroll } from '@/components/landing-fx'
import { SiteImage, type ImageState } from '@/components/site-image'
import { photoCredits } from '@/data/credits'
import { categoryLabels } from '@/lib/api'
import { apiCategories, categoryIcons } from '@/lib/category-icons'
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

const HEADLINE = 'Spend a day in Kigali like you live here.'

const steps: Array<{ title: string; body: string; file: string; alt: string; icon: LucideIcon }> = [
  {
    title: 'Pick a local host',
    body: 'Browse home cooks, artisans, guides and culture hosts by neighborhood, then send a request for the day you want.',
    file: 'step-1.webp',
    alt: 'Choosing a local host in Kigali',
    icon: UsersRound,
  },
  {
    title: 'Meet at a public spot',
    body: 'Each place lists a public meeting point, like a café, market gate or bus stop. You never need a home address.',
    file: 'step-2.webp',
    alt: 'A public meeting point in Kigali',
    icon: MapPin,
  },
  {
    title: 'Pay the host directly with MoMo',
    body: 'Your request shows the host’s MoMo pay code. You pay them yourself; VibeKGL takes no payment.',
    file: 'step-3.webp',
    alt: 'Paying a host with Mobile Money on a phone',
    icon: Smartphone,
  },
]

const neighborhoods = [
  { name: 'Kimihurura', file: 'nbhd-kimihurura.webp' },
  { name: 'Nyamirambo', file: 'nbhd-nyamirambo.webp' },
  { name: 'Kimironko', file: 'nbhd-kimironko.webp' },
]

function placesIn(places: Place[], neighborhood: string) {
  const name = neighborhood.toLowerCase()
  return places.filter((place) => place.neighborhood.toLowerCase().includes(name)).length
}

function plural(count: number, word: string) {
  return `${count} ${word}${count === 1 ? '' : 's'}`
}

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
    body: 'You pay with MoMo to the host’s own pay code. VibeKGL never holds your money.',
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

function HeroFallback({ heroPlace }: { heroPlace: Place | null }) {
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

  // Shown at once, not after the API answers: it is the largest thing above the fold.
  const showMap = KIGALI_STATIC_MAP !== '' && !mapFailed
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

/** hero-1..3 from public/img; without hero-1, a host photo or the calm Kigali map panel. */
function HeroVisual({ heroPlace }: { heroPlace: Place | null }) {
  const [mainState, setMainState] = useState<ImageState>('loading')
  return (
    <div className={`landing-hero-gallery${mainState === 'loaded' ? ' has-gallery' : ''}`}>
      <SiteImage
        file="hero-1.webp"
        alt="Kigali, seen with a local host"
        icon={ImageIcon}
        className="landing-hero-main"
        priority
        onStateChange={setMainState}
        fallback={
          <HeroFallback key={heroPlace?.id ?? 'panel'} heroPlace={heroPlace} />
        }
      />
      {mainState === 'loaded' && (
        <>
          <SiteImage
            file="hero-2.webp"
            alt="A street in Kigali"
            icon={MapPinned}
            className="landing-hero-side"
          />
          <SiteImage
            file="hero-3.webp"
            alt="A local host at work in Kigali"
            icon={UsersRound}
            className="landing-hero-side"
          />
        </>
      )}
    </div>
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
            <HostCardFrame>
            <div className="landing-host-photo">
              {place.photos[0] ? (
                <img
                  src={place.photos[0]}
                  alt={`${place.title}, photo shared by the host.`}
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
            </HostCardFrame>
          </a>
        </li>
      ))}
    </ul>
  )
}

function NeighborhoodCards({ places, loadState }: { places: Place[]; loadState: LoadState }) {
  return (
    <ul className="landing-neighborhoods">
      {neighborhoods.map(({ name, file }) => {
        const count = placesIn(places, name)
        return (
          <li key={name}>
            <a className="landing-neighborhood" href="/explore" onClick={linkHandler('/explore')}>
              <SiteImage
                file={file}
                alt={`${name}, a neighborhood of Kigali`}
                icon={MapPinned}
                className="landing-neighborhood-photo"
              />
              <span className="landing-neighborhood-copy">
                <strong>{name}</strong>
                {loadState === 'ready' && (
                  <span>{count === 0 ? 'No places listed yet' : `${plural(count, 'place')} listed`}</span>
                )}
              </span>
            </a>
          </li>
        )
      })}
    </ul>
  )
}

function useMarqueeItems(places: Place[]) {
  return useMemo(() => {
    const names = new Set(neighborhoods.map((item) => item.name))
    places.forEach((place) => {
      const name = place.neighborhood.split(',')[0].trim()
      if (name !== '' && name !== 'Kigali') names.add(name)
    })
    const items = [
      ...apiCategories.map((category) => {
        const Icon = categoryIcons[category]
        return (
          <span className={`landing-marquee-item is-${category.toLowerCase()}`} key={category}>
            <Icon aria-hidden="true" size={15} />
            {categoryLabels[category]}
          </span>
        )
      }),
      ...[...names].map((name) => (
        <span className="landing-marquee-item" key={name}>
          <MapPin aria-hidden="true" size={15} />
          {name}
        </span>
      )),
    ]
    // Alternate host types and neighborhoods so the strip reads as a mix.
    const types = items.slice(0, apiCategories.length)
    const areas = items.slice(apiCategories.length)
    const mixed = []
    for (let index = 0; index < Math.max(types.length, areas.length); index++) {
      if (types[index]) mixed.push(types[index])
      if (areas[index]) mixed.push(areas[index])
    }
    return mixed
  }, [places])
}

export function LandingPage({ places, loadState }: { places: Place[]; loadState: LoadState }) {
  const heroPlace = places.find((place) => place.photos.length > 0) ?? null
  const marqueeItems = useMarqueeItems(places)

  return (
    <main className="landing">
      <section className="landing-hero" aria-labelledby="landing-title">
        <div className="landing-hero-copy">
          <HeroGlow />
          <p className="landing-eyebrow">Kigali, through local hosts</p>
          <div id="landing-title">
            <HeroHeadline text={HEADLINE} />
          </div>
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
          {/* Always rendered, so the count arriving later does not shift the page. */}
          <p className="landing-count" aria-live="polite">
            {loadState === 'ready' && places.length > 0
              ? `${plural(places.length, 'place')} published by local hosts so far.`
              : '\u00a0'}
          </p>
        </div>
        <HeroVisual heroPlace={heroPlace} />
      </section>

      <Marquee items={marqueeItems} label="Neighborhoods and kinds of hosts on VibeKGL" />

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
              <RevealOnScroll index={index}>
                <SiteImage
                  file={step.file}
                  alt={step.alt}
                  icon={step.icon}
                  className="landing-step-photo"
                />
                <div className="landing-step-copy">
                  <span className="landing-step-number" aria-hidden="true">
                    {index + 1}
                  </span>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                </div>
              </RevealOnScroll>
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

      <section className="landing-section" aria-labelledby="neighborhoods-title">
        <div className="landing-section-heading">
          <h2 id="neighborhoods-title">Start with a neighborhood</h2>
          <a href="/explore" onClick={linkHandler('/explore')}>
            Open the map
          </a>
        </div>
        <NeighborhoodCards places={places} loadState={loadState} />
      </section>

      <section className="landing-section" aria-labelledby="hosts-title">
        <div className="landing-for-hosts">
          <Store aria-hidden="true" size={22} />
          <div>
            <h2 id="hosts-title">Run a local business in Kigali? List it here.</h2>
            <p>
              Publish your place, choose a public meeting point and add your MoMo pay code.
              Visitors’ requests arrive in your VibeKGL workspace.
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
        {photoCredits.length > 0 && (
          <p className="landing-footer-note landing-credits">
            Photo credits:{' '}
            {photoCredits.map((credit, index) => (
              <span key={credit.file}>
                {index > 0 && ' · '}
                {credit.url ? (
                  <a href={credit.url} target="_blank" rel="noreferrer">
                    {credit.author}
                  </a>
                ) : (
                  credit.author
                )}
                , {credit.source} ({credit.license})
              </span>
            ))}
          </p>
        )}
      </footer>
    </main>
  )
}
