import { useState, type ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import { creditFor } from '@/data/credits'

export type ImageState = 'loading' | 'loaded' | 'missing'

interface SiteImageProps {
  /** File name in public/img/. */
  file: string
  /** Used when credits.ts has no alt text for this file. */
  alt: string
  icon: LucideIcon
  className?: string
  priority?: boolean
  /** Rendered instead of the icon tile when the file is missing. */
  fallback?: ReactNode
  onStateChange?: (state: ImageState) => void
}

/**
 * A photo from public/img/ drawn over a warm-paper tile. The image stays
 * transparent until it has loaded, so a missing file leaves the calm tile with
 * its icon, never a broken-image glyph.
 */
export function SiteImage({
  file,
  alt,
  icon: Icon,
  className = '',
  priority = false,
  fallback,
  onStateChange,
}: SiteImageProps) {
  const [state, setState] = useState<ImageState>('loading')
  const update = (next: ImageState) => {
    setState(next)
    onStateChange?.(next)
  }

  if (state === 'missing' && fallback !== undefined) return <>{fallback}</>

  return (
    <div className={`site-image ${className}`.trim()} data-state={state}>
      <div className="site-image-tile" aria-hidden="true">
        <Icon size={26} strokeWidth={1.6} />
      </div>
      {state !== 'missing' && (
        <img
          src={`/img/${file}`}
          alt={creditFor(file)?.alt ?? alt}
          loading={priority ? 'eager' : 'lazy'}
          fetchPriority={priority ? 'high' : 'auto'}
          decoding="async"
          onLoad={() => update('loaded')}
          onError={() => update('missing')}
        />
      )}
    </div>
  )
}
