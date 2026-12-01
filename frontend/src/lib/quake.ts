// Shared earthquake display helpers (map, live feed, route panels).

// Must match ELIGIBILITY_MIN_MAGNITUDE in backend/app/ml/discount_engine.py.
export const DISCOUNT_MIN_MAGNITUDE = 6.0

export function magnitudeColor(magnitude: number): string {
  if (magnitude >= 6) return "#dc2626" // red: discount-triggering strength
  if (magnitude >= 5) return "#f97316"
  if (magnitude >= 4) return "#eab308"
  if (magnitude >= 2) return "#3b82f6"
  return "#9ca3af"
}

// Backend timestamps (AFAD occurred_at, fare scraped_at) are naive Turkey local
// time (UTC+3, no DST). Pin the offset so "x min ago" is right no matter which
// timezone the viewer's browser is in.
export function parseTurkeyTime(timestamp: string): Date {
  const hasOffset = /([zZ]|[+-]\d{2}:\d{2})$/.test(timestamp)
  return new Date(hasOffset ? timestamp : `${timestamp}+03:00`)
}

export function formatQuakeTime(occurredAt: string): string {
  return parseTurkeyTime(occurredAt).toLocaleString("en-GB", {
    timeZone: "Europe/Istanbul",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  })
}

export function minutesSince(timestamp: string, now: number = Date.now()): number {
  return Math.max(0, Math.round((now - parseTurkeyTime(timestamp).getTime()) / 60000))
}

export function timeAgo(timestamp: string, now: number = Date.now()): string {
  const minutes = minutesSince(timestamp, now)
  if (minutes < 1) return "just now"
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} h ${minutes % 60} min ago`
  return `${Math.floor(hours / 24)} d ago`
}
