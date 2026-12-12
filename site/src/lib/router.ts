import { useSyncExternalStore, type MouseEvent } from 'react'

/** A tiny History API router: the site has three pages, so no router library. */
export type Route = 'landing' | 'explore' | 'saved' | 'review'

const NAVIGATE_EVENT = 'vibekgl:navigate'

function subscribe(callback: () => void) {
  window.addEventListener('popstate', callback)
  window.addEventListener(NAVIGATE_EVENT, callback)
  return () => {
    window.removeEventListener('popstate', callback)
    window.removeEventListener(NAVIGATE_EVENT, callback)
  }
}

function getLocationKey() {
  return `${window.location.pathname}${window.location.search}`
}

export function routeFromPath(pathname: string): Route {
  const path = pathname.replace(/\/+$/, '')
  if (path === '/explore') return 'explore'
  if (path === '/saved') return 'saved'
  if (/^\/review\/[A-Fa-f0-9]{8}$/.test(path)) return 'review'
  return 'landing'
}

/** The current path and query, re-rendering on navigation. */
export function useLocation() {
  const key = useSyncExternalStore(subscribe, getLocationKey, getLocationKey)
  const url = new URL(key, window.location.origin)
  return {
    route: routeFromPath(url.pathname),
    params: url.searchParams,
    /** The booking reference on /review/<reference>, upper case. */
    reference: url.pathname.replace(/\/+$/, '').split('/')[2]?.toUpperCase() ?? '',
  }
}

export function navigate(to: string, { replace = false } = {}) {
  if (to === getLocationKey()) return
  if (replace) {
    window.history.replaceState(null, '', to)
  } else {
    window.history.pushState(null, '', to)
    window.scrollTo(0, 0)
  }
  window.dispatchEvent(new Event(NAVIGATE_EVENT))
}

/** Let an <a href> navigate in place, but keep new-tab and modified clicks native. */
export function linkHandler(to: string) {
  return (event: MouseEvent<HTMLAnchorElement>) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return
    }
    event.preventDefault()
    navigate(to)
  }
}

export function explorePath(placeId?: string) {
  return placeId ? `/explore?place=${encodeURIComponent(placeId)}` : '/explore'
}

const OPEN_SAVED_EVENT = 'vibekgl:open-saved'

/** Saved visits is a sheet over the current page, not a page: ask App to raise it. */
export function openSavedVisits() {
  window.dispatchEvent(new Event(OPEN_SAVED_EVENT))
}

export function onOpenSavedVisits(callback: () => void) {
  window.addEventListener(OPEN_SAVED_EVENT, callback)
  return () => window.removeEventListener(OPEN_SAVED_EVENT, callback)
}

/** A link to /saved that opens the sheet in place; new-tab clicks still load /saved. */
export function savedLinkHandler(before?: () => void) {
  return (event: MouseEvent<HTMLAnchorElement>) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return
    }
    event.preventDefault()
    before?.()
    openSavedVisits()
  }
}
