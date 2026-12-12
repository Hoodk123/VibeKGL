import { useEffect, useMemo, useState, type MouseEvent } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  HandCoins,
  Image as ImageIcon,
  MapPin,
  MapPinned,
  Shapes,
  ShoppingCart,
  Smartphone,
  Store,
  UsersRound,
  UtensilsCrossed,
  Check,
  type LucideIcon,
} from 'lucide-react'
import { CategoryTile } from '@/components/category-tile'
import { HeroGlow, HeroHeadline, HostCardFrame, Marquee, RevealOnScroll } from '@/components/landing-fx'
import { SiteImage, type ImageState } from '@/components/site-image'
import { creditGroups } from '@/data/credits'
import { categoryLabels } from '@/lib/api'
import { apiCategories, categoryIcons } from '@/lib/category-icons'
import { HOST_URL } from '@/lib/links'
import { explorePath, linkHandler, savedLinkHandler } from '@/lib/router'
import type { ApiCategory, Place } from '@/types/place'
import '@/landing.css'

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN ?? ''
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

const neighborhoods = ['Kimihurura', 'Nyamirambo', 'Kimironko']

interface BusinessType {
  title: string
  body: string
  categories: ApiCategory[]
  icon: LucideIcon
  tone: string
  photo?: { file: string; width: number; height: number; alt: string }
}

const businessTypes: BusinessType[] = [
  {
    title: 'Restaurants',
    body: 'Cafés, restaurants and home cooks.',
    categories: ['Food'],
    icon: UtensilsCrossed,
    tone: 'is-food',
    photo: { file: 'cafe-interior.webp', width: 697, height: 439, alt: 'A café counter in Kigali' },
  },
  {
    title: 'Supermarkets',
    body: 'Neighborhood shops for everyday groceries.',
    categories: ['Supermarket'],
    icon: ShoppingCart,
    tone: 'is-supermarket',
    photo: { file: 'supermarket.webp', width: 800, height: 500, alt: 'A supermarket aisle' },
  },
  {
    title: 'Local markets',
    body: 'Fresh produce stalls and market vendors.',
    categories: ['Market'],
    icon: Store,
    tone: 'is-market',
    photo: { file: 'kimironko-market-800.webp', width: 800, height: 389, alt: 'Kimironko Market' },
  },
  {
    title: 'Other local businesses',
    body: 'Artisans, guides, and culture and nature hosts.',
    categories: ['Artisan', 'Culture', 'Nature', 'Guide'],
    icon: Shapes,
    tone: 'is-other',
    photo: { file: 'local-crafts.webp', width: 800, height: 500, alt: 'A market stall of paintings and woven baskets' },
  },
]

const businessSteps = [
  {
    title: 'Publish your place',
    body: 'In Places, add your name, category, neighborhood, photos and MoMo Pay code. Press Publish places and it shows on this site’s map.',
    file: 'peg-home.webp',
    width: 1600,
    height: 812,
    caption: 'The workspace home, with Map, Bookings, Tourists and Places in the sidebar.',
  },
  {
    title: 'Set a public meeting point',
    body: 'Pin a public spot on the map, like your shop front or a café, and name it. Visitors see that meeting point, never a home address.',
    file: 'peg-map.webp',
    width: 1600,
    height: 857,
    caption: 'The Map page: each active place with its meeting point and guest ratings.',
  },
  {
    title: 'Manage booking requests',
    body: 'Collect bookings to bring visitors’ requests into Bookings. Mark a visit visited or no-show, cancel it, or record a refund.',
    file: 'peg-bookings.webp',
    width: 1600,
    height: 869,
    caption: 'Bookings, filtered by upcoming, visited, no-show and cancelled.',
  },
]


const plans = [
  {
    name: 'Visitor',
    price: 'Free',
    per: 'always',
    for: 'For anyone exploring Kigali.',
    features: [
      'Map of local places, with routes',
      'Book a visit without an account',
      'Pay the host with MTN MoMo',
      'Receipt by email, review after check-in',
    ],
    cta: 'explore',
    featured: false,
  },
  {
    name: 'Pilot',
    price: 'RWF 0',
    per: 'first 30 days',
    for: 'For the first Kigali businesses we onboard.',
    features: [
      'Everything in Business',
      'Help setting up your places',
      'A say in what we build next',
    ],
    cta: 'Join the pilot',
    featured: false,
  },
  {
    name: 'Business',
    price: 'RWF 10,000',
    per: 'a month, planned',
    for: 'Runs inside your Workpeg workspace.',
    features: [
      'Places published to the public map',
      'Bookings straight into your Workpeg tables',
      'Check-in with a review QR code',
      'Numbered receipts, sent by email',
      'Verified reviews and a dashboard',
      'Your team, roles and Workpeg AI on your data',
      'No commission on your sales',
    ],
    cta: 'List your business',
    featured: true,
  },
]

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

function scrollToSection(id: string) {
  return (event: MouseEvent<HTMLAnchorElement>) => {
    const target = document.getElementById(id)
    if (!target) return
    event.preventDefault()
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' })
    target.focus({ preventScroll: true })
  }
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

/** Our own Kigali photos; if the main one is missing, a host photo or the calm Kigali map panel. */
function HeroVisual({ heroPlace }: { heroPlace: Place | null }) {
  const [mainState, setMainState] = useState<ImageState>('loading')
  return (
    <div className={`landing-hero-gallery${mainState === 'loaded' ? ' has-gallery' : ''}`}>
      <figure className="landing-hero-main">
        <SiteImage
          file="kimironko-market.webp"
          srcSet="/img/kimironko-market-800.webp 800w, /img/kimironko-market.webp 1344w"
          sizes="(min-width: 960px) 36vw, 100vw"
          width={1344}
          height={653}
          alt="Kimironko Market"
          icon={ImageIcon}
          className="landing-hero-photo"
          priority
          onStateChange={setMainState}
          fallback={<HeroFallback key={heroPlace?.id ?? 'panel'} heroPlace={heroPlace} />}
        />
        {mainState === 'loaded' && (
          <figcaption className="landing-photo-tag">
            <MapPin aria-hidden="true" size={13} />
            Kimironko Market
          </figcaption>
        )}
      </figure>
      {mainState === 'loaded' && (
        <>
          <SiteImage
            file="nyamirambo-street-cafes.webp"
            width={499}
            height={313}
            alt="A street café in Nyamirambo"
            icon={MapPinned}
            className="landing-hero-side"
          />
          <SiteImage
            file="kozo-kimihurura.webp"
            width={294}
            height={220}
            alt="Kozo restaurant in Kimihurura"
            icon={UtensilsCrossed}
            className="landing-hero-side"
          />
        </>
      )}
    </div>
  )
}

function FeaturedHosts({ places, loadState }: { places: Place[]; loadState: LoadState }) {
  const [failedPhotos, setFailedPhotos] = useState<Set<string>>(() => new Set())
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
              {place.photos[0] && !failedPhotos.has(place.photos[0]) ? (
                <img
                  onError={() => setFailedPhotos((s) => new Set(s).add(place.photos[0]))}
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

function BusinessTiles({ places, loadState }: { places: Place[]; loadState: LoadState }) {
  return (
    <ul className="landing-businesses">
      {businessTypes.map(({ title, body, categories, icon: Icon, tone, photo }) => {
        const count = places.filter((place) => categories.includes(place.apiCategory)).length
        return (
          <li key={title}>
            <a className={`landing-business ${tone}`} href="/explore" onClick={linkHandler('/explore')}>
              {photo ? (
                <SiteImage
                  file={photo.file}
                  width={photo.width}
                  height={photo.height}
                  alt={photo.alt}
                  icon={Icon}
                  className="landing-business-photo"
                />
              ) : (
                <span className="landing-business-photo landing-business-icon" aria-hidden="true">
                  <Icon size={30} strokeWidth={1.6} />
                </span>
              )}
              <span className="landing-business-copy">
                <strong>{title}</strong>
                <span>{body}</span>
                {/* A number only when that kind of place is really on the map. */}
                {loadState === 'ready' && (
                  <span className="landing-business-count">
                    {count > 0 ? `${plural(count, 'place')} on the map` : 'Not on the map yet'}
                  </span>
                )}
              </span>
            </a>
          </li>
        )
      })}
    </ul>
  )
}

function BusinessSteps() {
  return (
    <ol className="landing-biz-steps">
      {businessSteps.map((step, index) => (
        <li key={step.title}>
          <RevealOnScroll index={0}>
            <div className="landing-biz-step">
              <figure className="landing-biz-shot">
                <SiteImage
                  file={step.file}
                  width={step.width}
                  height={step.height}
                  alt={step.caption}
                  icon={Store}
                  className="landing-biz-image"
                />
                <figcaption>{step.caption}</figcaption>
              </figure>
              <div className="landing-biz-copy">
                <span className="landing-step-number" aria-hidden="true">
                  {index + 1}
                </span>
                <h3>{step.title}</h3>
                <p>{step.body}</p>
              </div>
            </div>
          </RevealOnScroll>
        </li>
      ))}
    </ol>
  )
}

function useMarqueeItems(places: Place[]) {
  return useMemo(() => {
    const names = new Set(neighborhoods)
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

  // A link such as /#for-businesses: the section exists only after this renders.
  useEffect(() => {
    const id = window.location.hash.slice(1)
    if (id !== '') document.getElementById(id)?.scrollIntoView({ block: 'start' })
  }, [])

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
            <a className="landing-text-link" href="#how-it-works" onClick={scrollToSection('how-it-works')}>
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

      <section
        className="landing-section"
        id="businesses"
        tabIndex={-1}
        aria-labelledby="businesses-title"
      >
        <div className="landing-section-heading">
          <h2 id="businesses-title">Businesses we work with</h2>
          <a href="/explore" onClick={linkHandler('/explore')}>
            Open the map
          </a>
        </div>
        <BusinessTiles places={places} loadState={loadState} />
      </section>

      <section
        className="landing-section is-linen"
        id="for-businesses"
        tabIndex={-1}
        aria-labelledby="for-businesses-title"
      >
        <div className="landing-section-heading">
          <h2 id="for-businesses-title">How it works for businesses</h2>
          <p className="landing-section-note">Screenshots of the VibeKGL workspace, with sample data.</p>
        </div>
        <BusinessSteps />
        <div className="landing-for-hosts">
          <Store aria-hidden="true" size={22} />
          <div>
            <h3 id="hosts-title">Run a local business in Kigali? List it here.</h3>
            <p>
              Publish your place, pin a public meeting point and add your MoMo Pay code.
              Visitors’ requests arrive in your VibeKGL workspace, and they pay you directly.
            </p>
          </div>
          <a className="landing-primary" href={HOST_URL} target="_blank" rel="noreferrer">
            List your business
            <ArrowUpRight aria-hidden="true" size={16} />
          </a>
        </div>
      </section>

      <section className="landing-section" id="pricing" tabIndex={-1} aria-labelledby="pricing-title">
        <div className="landing-section-heading">
          <h2 id="pricing-title">Plans</h2>
          <p className="landing-section-note">Planned pricing. Pilot businesses pay nothing.</p>
        </div>
        <ul className="landing-plans">
          {plans.map((plan) => (
            <li key={plan.name} className={`landing-plan${plan.featured ? ' is-featured' : ''}`}>
              <h3>{plan.name}</h3>
              <p className="landing-plan-price">
                <strong>{plan.price}</strong> <span>{plan.per}</span>
              </p>
              <p className="landing-plan-for">{plan.for}</p>
              <ul className="landing-plan-features">
                {plan.features.map((feature) => (
                  <li key={feature}>
                    <Check aria-hidden="true" size={16} />
                    <span>{feature}</span>
                  </li>
                ))}
              </ul>
              {plan.cta === 'explore' ? (
                <a className="landing-plan-cta" href="/explore" onClick={linkHandler('/explore')}>
                  Explore the map
                </a>
              ) : (
                <a className="landing-plan-cta" href={HOST_URL} target="_blank" rel="noreferrer">
                  {plan.cta}
                  <ArrowUpRight aria-hidden="true" size={16} />
                </a>
              )}
            </li>
          ))}
        </ul>
        <p className="landing-plan-note">
          Visitors pay hosts directly on MTN MoMo; VibeKGL never holds their money. Paying for VibeKGL
          never changes a rating or the order places appear in: only visitors a business checked in
          can review it.
        </p>
      </section>

      <footer className="landing-footer">
        <div className="landing-footer-top">
          <div className="landing-footer-intro">
            <p className="landing-footer-brand">VibeKGL</p>
            <p>Kigali through local hosts, and the businesses they run.</p>
          </div>
          <nav className="landing-footer-columns" aria-label="Footer">
            <div>
              <h2>Visit</h2>
              <ul>
                <li>
                  <a href="/explore" onClick={linkHandler('/explore')}>
                    Explore the map
                  </a>
                </li>
                <li>
                  <a href="/saved" onClick={savedLinkHandler()}>
                    Saved visits
                  </a>
                </li>
                <li>
                  <a href="#how-it-works" onClick={scrollToSection('how-it-works')}>
                    How it works
                  </a>
                </li>
              </ul>
            </div>
            <div>
              <h2>Businesses</h2>
              <ul>
                <li>
                  <a href="#businesses" onClick={scrollToSection('businesses')}>
                    Businesses we work with
                  </a>
                </li>
                <li>
                  <a href="#for-businesses" onClick={scrollToSection('for-businesses')}>
                    How it works for businesses
                  </a>
                </li>
                <li>
                  <a href={HOST_URL} target="_blank" rel="noreferrer">
                    List your business
                  </a>
                </li>
              </ul>
            </div>
          </nav>
        </div>
        <div className="landing-footer-notes">
          <p>Pins show public meeting points, not host addresses.</p>
          {creditGroups().length > 0 && (
            <p className="landing-credits">
              Photo credits:{' '}
              {creditGroups().map((credit, index) => (
                <span key={credit.author}>
                  {index > 0 && ' · '}
                  {credit.url ? (
                    <a href={credit.url} target="_blank" rel="noreferrer">
                      {credit.author}
                    </a>
                  ) : (
                    credit.author
                  )}{' '}
                  ({credit.source}
                  {credit.license ? `, ${credit.license}` : ''})
                </span>
              ))}
            </p>
          )}
        </div>
        <p className="landing-wordmark" aria-hidden="true">
          VibeKGL
        </p>
      </footer>
    </main>
  )
}
