import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from 'react'
import { ChevronLeft, ChevronRight, List } from 'lucide-react'
import type { MapPadding } from '@/components/discovery-map'

export type SheetSnap = 'peek' | 'half' | 'full'

const DESKTOP_QUERY = '(min-width: 761px)'
/** Height of the floating site bar plus its margins. */
const HEADER_SPACE = 76
const SIDE_WIDTH = 408
const SIDE_GAP = 12
const PEEK_HEIGHT = 156

export function useIsDesktop() {
  return useSyncExternalStore(
    (callback) => {
      const query = window.matchMedia(DESKTOP_QUERY)
      query.addEventListener('change', callback)
      return () => query.removeEventListener('change', callback)
    },
    () => window.matchMedia(DESKTOP_QUERY).matches,
    () => true,
  )
}

function useViewportHeight() {
  const [height, setHeight] = useState(() => window.innerHeight)
  useEffect(() => {
    const update = () => setHeight(window.innerHeight)
    window.addEventListener('resize', update)
    return () => window.removeEventListener('resize', update)
  }, [])
  return height
}

interface ExploreDrawerProps {
  /** Always visible: the count, location status, and filters. */
  header: ReactNode
  children: ReactNode
  /** Text for the collapsed side tab, such as "4 places". */
  collapsedLabel: string
  snap: SheetSnap
  onSnapChange: (snap: SheetSnap) => void
  onPaddingChange: (padding: MapPadding) => void
}

/**
 * The list lives in a drawer over a full-screen map, like a maps app: a panel
 * on the left that slides away on wide screens, a bottom sheet with three
 * resting heights on phones. It reports how much of the map it covers.
 */
export function ExploreDrawer({
  header,
  children,
  collapsedLabel,
  snap,
  onSnapChange,
  onPaddingChange,
}: ExploreDrawerProps) {
  const isDesktop = useIsDesktop()
  const viewportHeight = useViewportHeight()
  const [sideOpen, setSideOpen] = useState(true)
  const sheetRef = useRef<HTMLElement>(null)
  const dragRef = useRef<{
    startY: number
    startVisible: number
    lastY: number
    lastT: number
    velocity: number
    moved: boolean
  } | null>(null)
  const [dragVisible, setDragVisible] = useState<number | null>(null)

  const fullHeight = Math.max(PEEK_HEIGHT + 80, viewportHeight - HEADER_SPACE)
  const snapHeights: Record<SheetSnap, number> = {
    peek: PEEK_HEIGHT,
    half: Math.round(viewportHeight * 0.5),
    full: fullHeight,
  }
  const visible = dragVisible ?? snapHeights[snap]

  // Report the covered area once per resting state (not on every drag frame).
  const restingVisible = snapHeights[snap]
  useLayoutEffect(() => {
    if (isDesktop) {
      onPaddingChange({
        top: HEADER_SPACE,
        right: 56,
        bottom: 0,
        left: sideOpen ? SIDE_WIDTH + SIDE_GAP * 2 : 0,
      })
    } else {
      onPaddingChange({
        top: HEADER_SPACE,
        right: 0,
        // A full sheet hides the map anyway: keep centring above the half sheet.
        bottom: Math.min(restingVisible, snapHeights.half),
        left: 0,
      })
    }
    // snapHeights.half follows viewportHeight
  }, [isDesktop, sideOpen, restingVisible, viewportHeight, onPaddingChange]) // eslint-disable-line react-hooks/exhaustive-deps

  const nearestSnap = (height: number, velocity: number): SheetSnap => {
      // A flick wins over position: fast up opens, fast down closes.
      const order: SheetSnap[] = ['peek', 'half', 'full']
      if (Math.abs(velocity) > 0.6) {
        const current = order.reduce((best, item) =>
          Math.abs(snapHeights[item] - height) < Math.abs(snapHeights[best] - height) ? item : best,
        )
        const index = order.indexOf(current)
        const step = velocity < 0 ? 1 : -1
        const target = order[Math.min(order.length - 1, Math.max(0, index + step))]
        // Do not skip back past where the drag already went.
        if (velocity < 0 && snapHeights[target] < height) return current
        if (velocity > 0 && snapHeights[target] > height) return current
        return target
      }
      return order.reduce((best, item) =>
        Math.abs(snapHeights[item] - height) < Math.abs(snapHeights[best] - height) ? item : best,
      )
  }

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (isDesktop || event.button !== 0) return
    // Let buttons, chips and selects inside the header keep their own taps.
    if ((event.target as HTMLElement).closest('button, select, input, a, [role="group"]')) return
    event.currentTarget.setPointerCapture(event.pointerId)
    dragRef.current = {
      startY: event.clientY,
      startVisible: visible,
      lastY: event.clientY,
      lastT: event.timeStamp,
      velocity: 0,
      moved: false,
    }
  }

  const handlePointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current
    if (!drag) return
    const delta = event.clientY - drag.startY
    if (!drag.moved && Math.abs(delta) < 4) return
    drag.moved = true
    const dt = Math.max(1, event.timeStamp - drag.lastT)
    drag.velocity = (event.clientY - drag.lastY) / dt
    drag.lastY = event.clientY
    drag.lastT = event.timeStamp
    const next = Math.min(fullHeight, Math.max(PEEK_HEIGHT - 40, drag.startVisible - delta))
    setDragVisible(next)
  }

  const handlePointerUp = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current
    dragRef.current = null
    if (!drag) return
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
    if (!drag.moved) {
      // A tap on the handle area steps the sheet open, or back down from full.
      onSnapChange(snap === 'peek' ? 'half' : snap === 'half' ? 'full' : 'half')
      return
    }
    const target = nearestSnap(dragVisible ?? drag.startVisible, drag.velocity)
    setDragVisible(null)
    onSnapChange(target)
  }

  if (isDesktop) {
    return (
      <>
        <aside
          className={`explore-drawer is-side${sideOpen ? '' : ' is-collapsed'}`}
          aria-label="Places list"
          inert={!sideOpen}
        >
          <div className="explore-drawer-header">{header}</div>
          <div className="explore-drawer-body">{children}</div>
          <button
            type="button"
            className="explore-drawer-collapse"
            aria-label="Hide the list"
            onClick={() => setSideOpen(false)}
          >
            <ChevronLeft aria-hidden="true" size={16} />
          </button>
        </aside>
        {!sideOpen && (
          <button type="button" className="explore-drawer-tab" onClick={() => setSideOpen(true)}>
            <List aria-hidden="true" size={16} />
            {collapsedLabel}
            <ChevronRight aria-hidden="true" size={15} />
          </button>
        )}
      </>
    )
  }

  return (
    <section
      ref={sheetRef}
      className={`explore-drawer is-sheet is-${snap}${dragVisible !== null ? ' is-dragging' : ''}`}
      aria-label="Places list"
      style={{
        height: fullHeight,
        transform: `translateY(${fullHeight - visible}px)`,
      }}
    >
      <div
        className="explore-drawer-header"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        <button
          type="button"
          className="explore-sheet-handle"
          aria-label={
            snap === 'full' ? 'Show more map' : snap === 'half' ? 'Expand the list' : 'Open the list'
          }
          onClick={() => onSnapChange(snap === 'peek' ? 'half' : snap === 'half' ? 'full' : 'peek')}
        >
          <span aria-hidden="true" />
        </button>
        {header}
      </div>
      <div className="explore-drawer-body">{children}</div>
    </section>
  )
}
