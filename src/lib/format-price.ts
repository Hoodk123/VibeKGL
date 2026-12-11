import type { ExperienceHost } from '@/types/experience'

export function formatExperiencePrice(
  price: ExperienceHost['price'],
): string {
  if (price.currency === 'USD') {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      maximumFractionDigits: 0,
    }).format(price.amount)
  }

  return `${new Intl.NumberFormat('en-US').format(price.amount)} RWF`
}
