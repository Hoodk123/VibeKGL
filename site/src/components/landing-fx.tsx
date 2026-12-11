import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react'
import type { LogoItem } from '@/components/fx/LogoLoop'
import { useAfterLoad, useFineHover, usePrefersReducedMotion } from '@/lib/motion'

/*
 * Landing effects. Each one renders its static version first, loads its React
 * Bits component only after the page is idle, and never loads at all when the
 * visitor prefers reduced motion.
 */

const loadSplitText = () => import('@/components/fx/SplitText')
const Aurora = lazy(() => import('@/components/fx/Aurora'))
const SplitText = lazy(loadSplitText)
const LogoLoop = lazy(() => import('@/components/fx/LogoLoop'))
const TiltedCard = lazy(() => import('@/components/fx/TiltedCard'))
const SpotlightCard = lazy(() => import('@/components/fx/SpotlightCard'))
const AnimatedContent = lazy(() => import('@/components/fx/AnimatedContent'))

/** a) A slow, low-contrast warm glow behind the hero headline. */
export function HeroGlow() {
  const reduced = usePrefersReducedMotion()
  const ready = useAfterLoad()
  return (
    <div className="landing-glow" aria-hidden="true">
      {!reduced && ready && (
        <Suspense fallback={null}>
          <Aurora
            colorStops={['#F6D9A8', '#E9A23B', '#B9D3B1']}
            amplitude={0.7}
            blend={0.7}
            speed={0.25}
            height={0.6}
            glow={0.8}
            opacity={0.55}
            lightMode
            mouseInteraction={false}
            dpr={1}
          />
        </Suspense>
      )}
    </div>
  )
}

/**
 * b) The headline rises in word by word, but only when the effect is ready
 * within a moment of the first paint. Otherwise the static headline stays,
 * so the text never blinks out and back.
 */
export function HeroHeadline({ text }: { text: string }) {
  const reduced = usePrefersReducedMotion()
  const [animate, setAnimate] = useState(false)

  useEffect(() => {
    if (reduced) return
    let settled = false
    const timer = window.setTimeout(() => {
      settled = true
    }, 400)
    loadSplitText()
      .then(() => {
        const fontsReady = !document.fonts || document.fonts.status === 'loaded'
        if (!settled && fontsReady) setAnimate(true)
      })
      .catch(() => undefined)
    return () => {
      settled = true
      window.clearTimeout(timer)
    }
  }, [reduced])

  const staticTitle = <h1 className="landing-hero-title">{text}</h1>
  if (reduced || !animate) return staticTitle
  return (
    <Suspense fallback={staticTitle}>
      <SplitText
        tag="h1"
        text={text}
        className="landing-hero-title"
        textAlign="left"
        splitType="words"
        mask
        from={{ yPercent: 100 }}
        to={{ yPercent: 0 }}
        duration={0.9}
        delay={55}
        ease="power3.out"
        trigger="load"
      />
    </Suspense>
  )
}

/** c) A marquee of neighborhoods and host types. */
export function Marquee({ items, label }: { items: ReactNode[]; label: string }) {
  const reduced = usePrefersReducedMotion()
  const ready = useAfterLoad()
  const staticRow = (
    <ul className="landing-marquee-static" aria-label={label}>
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  )
  if (reduced || !ready) return <div className="landing-marquee">{staticRow}</div>

  const logos: LogoItem[] = items.map((node) => ({ node }))
  return (
    <div className="landing-marquee">
      <Suspense fallback={staticRow}>
        <LogoLoop
          logos={logos}
          speed={28}
          logoHeight={22}
          gap={28}
          pauseOnHover
          fadeOut
          fadeOutColor="#FAF9F6"
          intro={false}
          ariaLabel={label}
        />
      </Suspense>
    </div>
  )
}

/** d) A soft marigold spotlight and a gentle tilt on a featured host card. */
export function HostCardFrame({ children }: { children: ReactNode }) {
  const reduced = usePrefersReducedMotion()
  const fineHover = useFineHover()
  const ready = useAfterLoad()
  const plain = <div className="landing-host-frame">{children}</div>
  if (reduced || !fineHover || !ready) return plain

  return (
    <Suspense fallback={plain}>
      <TiltedCard
        className="landing-host-tilt"
        containerWidth="100%"
        containerHeight="auto"
        imageWidth="100%"
        imageHeight="auto"
        rotateAmplitude={5}
        scaleOnHover={1.015}
        perspective={900}
        radius={12}
        glare={0}
        shadow={0}
        parallax={0}
        showTooltip={false}
        flipOnClick={false}
        gyroscope={false}
        intro={false}
      >
        <SpotlightCard
          theme="light"
          spotlightColor="#D97706"
          intensity={0.35}
          spotlightSize={220}
          borderGlow={0.5}
          flare={false}
          className="landing-host-frame"
        >
          {children}
        </SpotlightCard>
      </TiltedCard>
    </Suspense>
  )
}

/**
 * Scroll reveal for a How it works step. It only arms itself while the step is
 * still below the fold, so content already on screen never disappears.
 */
export function RevealOnScroll({ children, index }: { children: ReactNode; index: number }) {
  const reduced = usePrefersReducedMotion()
  const ready = useAfterLoad()
  const ref = useRef<HTMLDivElement>(null)
  const [armed, setArmed] = useState(false)

  useEffect(() => {
    if (reduced || !ready || !ref.current) return
    const belowFold = ref.current.getBoundingClientRect().top > window.innerHeight
    if (!belowFold) return
    let active = true
    import('@/components/fx/AnimatedContent')
      .then(() => {
        if (active) setArmed(true)
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [reduced, ready])

  if (!armed) return <div ref={ref}>{children}</div>
  return (
    <Suspense fallback={<div>{children}</div>}>
      <AnimatedContent distance={28} duration={0.7} blur={3} delay={index * 0.08} threshold={0.15}>
        {children}
      </AnimatedContent>
    </Suspense>
  )
}
