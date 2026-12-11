import { categoryIcons } from '@/lib/category-icons'
import type { Place } from '@/types/place'

/** Shown in place of a photo: the category's icon on its pin colour, never a broken image. */
export function CategoryTile({ place, size = 22 }: { place: Place; size?: number }) {
  const Icon = categoryIcons[place.apiCategory]
  return (
    <div className={`category-tile is-${place.apiCategory.toLowerCase()}`}>
      <Icon aria-hidden="true" size={size} strokeWidth={1.75} />
      <span className="category-tile-note">No photo yet</span>
    </div>
  )
}
