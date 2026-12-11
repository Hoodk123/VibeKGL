import {
  Compass,
  Landmark,
  Mountain,
  Palette,
  ShoppingCart,
  Store,
  UtensilsCrossed,
  type LucideIcon,
} from 'lucide-react'
import type { ApiCategory } from '@/types/place'

export const categoryIcons: Record<ApiCategory, LucideIcon> = {
  Food: UtensilsCrossed,
  Artisan: Palette,
  Culture: Landmark,
  Nature: Mountain,
  Guide: Compass,
  Supermarket: ShoppingCart,
  Market: Store,
}

export const apiCategories = Object.keys(categoryIcons) as ApiCategory[]
