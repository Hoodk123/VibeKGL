/**
 * MTN Rwanda MoMo Pay: a tourist pays a merchant by dialing
 * *182*8*1*<merchant code># and confirming the amount on their phone.
 * No payment passes through VibeKGL. "#" must be written %23 in a tel: link.
 */
export function isMomoCode(code: string) {
  return /^\d{4,10}$/.test(code)
}

export function momoUssd(code: string) {
  return `*182*8*1*${code}#`
}

export function momoDialHref(code: string) {
  return `tel:${momoUssd(code).replace(/#/g, '%23')}`
}
