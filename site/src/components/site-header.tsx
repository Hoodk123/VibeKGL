import { useEffect, useId, useRef, useState, type MouseEvent } from 'react'
import { ArrowUpRight, Menu, X } from 'lucide-react'
import { HOST_URL } from '@/lib/links'
import { linkHandler, navigate, type Route } from '@/lib/router'
import '@/site-header.css'

interface SiteHeaderProps {
  route: Route
  savedCount: number
  /** Runs before leaving for Saved visits, so Explore can close its sheet. */
  onOpenSaved?: () => void
}

/** Scrolls to a landing section, going to the landing page first when needed. */
function sectionHandler(id: string, route: Route, done: () => void) {
  return (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return
    }
    event.preventDefault()
    done()
    const go = () => {
      const target = document.getElementById(id)
      if (!target) return
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' })
      target.focus({ preventScroll: true })
    }
    if (route === 'landing') go()
    else {
      navigate('/')
      requestAnimationFrame(() => requestAnimationFrame(go))
    }
  }
}

/**
 * A floating, rounded bar: brand left, links in the middle, the host call to
 * action right. Under 920px the links fold into a menu button.
 */
export function SiteHeader({ route, savedCount, onOpenSaved }: SiteHeaderProps) {
  const [open, setOpen] = useState(false)
  const menuId = useId()
  const buttonRef = useRef<HTMLButtonElement>(null)
  const close = () => setOpen(false)

  // Close the menu when the route changes or Escape is pressed.
  const [lastRoute, setLastRoute] = useState(route)
  if (lastRoute !== route) {
    setLastRoute(route)
    setOpen(false)
  }
  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false)
        buttonRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const links = (
    <>
      <a
        href="/explore"
        className={`site-nav-link${route === 'explore' ? ' is-active' : ''}`}
        aria-current={route === 'explore' ? 'page' : undefined}
        onClick={(event) => {
          close()
          linkHandler('/explore')(event)
        }}
      >
        Explore
      </a>
      <a
        href="/saved"
        className={`site-nav-link${route === 'saved' ? ' is-active' : ''}`}
        aria-current={route === 'saved' ? 'page' : undefined}
        onClick={(event) => {
          close()
          onOpenSaved?.()
          linkHandler('/saved')(event)
        }}
      >
        Saved visits
        {savedCount > 0 && (
          <span className="saved-count" aria-label={`${savedCount} saved`}>
            {savedCount}
          </span>
        )}
      </a>
      <a
        href="/#how-it-works"
        className="site-nav-link"
        onClick={sectionHandler('how-it-works', route, close)}
      >
        How it works
      </a>
      <a
        href="/#for-businesses"
        className="site-nav-link"
        onClick={sectionHandler('for-businesses', route, close)}
      >
        For businesses
      </a>
    </>
  )

  return (
    <header className="site-header">
      <div className="site-bar">
        <a className="site-brand" href="/" aria-label="VibeKGL home" onClick={linkHandler('/')}>
          <span className="site-brand-mark" aria-hidden="true">
            V
          </span>
          VibeKGL
        </a>

        <nav className="site-navigation" aria-label="Main navigation">
          {links}
        </nav>

        <a className="site-cta" href={HOST_URL} target="_blank" rel="noreferrer">
          List your business
          <ArrowUpRight aria-hidden="true" size={15} />
        </a>

        <button
          ref={buttonRef}
          type="button"
          className="site-menu-button"
          aria-expanded={open}
          aria-controls={menuId}
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X aria-hidden="true" size={20} /> : <Menu aria-hidden="true" size={20} />}
          {savedCount > 0 && !open && <span className="site-menu-dot" aria-hidden="true" />}
        </button>
      </div>

      <nav id={menuId} className="site-menu" aria-label="Menu" hidden={!open}>
        {links}
        <a className="site-menu-cta" href={HOST_URL} target="_blank" rel="noreferrer" onClick={close}>
          List your business
          <ArrowUpRight aria-hidden="true" size={15} />
        </a>
      </nav>
    </header>
  )
}
