import { useEffect, useState, useSyncExternalStore } from 'react'

function useMediaQuery(query: string) {
  return useSyncExternalStore(
    (onChange) => {
      const list = window.matchMedia(query)
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    () => window.matchMedia(query).matches,
    () => false,
  )
}

export const usePrefersReducedMotion = () => useMediaQuery('(prefers-reduced-motion: reduce)')

/** A mouse or trackpad: tilt and spotlight make no sense on touch. */
export const useFineHover = () => useMediaQuery('(hover: hover) and (pointer: fine)')

/**
 * True once the page has loaded and the main thread is idle, so decorative
 * effects never compete with the first render or the visitor's first tap.
 */
export function useAfterLoad() {
  const [ready, setReady] = useState(false)
  useEffect(() => {
    let idleId: number | undefined
    let timerId: number | undefined
    const schedule = () => {
      if (typeof window.requestIdleCallback === 'function') {
        idleId = window.requestIdleCallback(() => setReady(true), { timeout: 2000 })
      } else {
        timerId = globalThis.setTimeout(() => setReady(true), 200)
      }
    }
    if (document.readyState === 'complete') schedule()
    else window.addEventListener('load', schedule, { once: true })
    return () => {
      window.removeEventListener('load', schedule)
      if (idleId !== undefined) window.cancelIdleCallback(idleId)
      if (timerId !== undefined) globalThis.clearTimeout(timerId)
    }
  }, [])
  return ready
}
