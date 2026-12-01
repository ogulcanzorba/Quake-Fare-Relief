import { useState } from "react"
import type { DiscountedFare, TransportType } from "../types"
import { minutesSince, timeAgo } from "../lib/quake"

// Fares arrive sorted cheapest-first, so the first cards are the cheapest
// providers. Only the display is trimmed; every scraped fare stays in the DB.
const DEFAULT_VISIBLE_FARES = 10
// Fares are re-scraped hourly and hidden by the backend after 3 h; past this
// age the freshness badge turns amber as an early "stale soon" hint.
const FRESH_MINUTES = 90

interface Props {
  fares: DiscountedFare[]
  transportType: TransportType
  onTransportTypeChange: (transportType: TransportType) => void
  loading: boolean
}

function formatPrice(value: number, currency: string): string {
  return `${value.toLocaleString("en-US", { maximumFractionDigits: 2 })} ${currency}`
}

// Inline SVG icons (Lucide "bus" / "plane", ISC license) — no image assets needed.
function TransportIcon({ type }: { type: TransportType }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-5 w-5"
      aria-hidden="true"
    >
      {type === "bus" ? (
        <>
          <path d="M8 6v6" />
          <path d="M15 6v6" />
          <path d="M2 12h19.6" />
          <path d="M18 18h3s.5-1.7.8-2.8c.1-.4.2-.8.2-1.2 0-.4-.1-.8-.2-1.2l-1.4-5C20.1 6.8 19.1 6 18 6H4a2 2 0 0 0-2 2v10h3" />
          <circle cx="7" cy="18" r="2" />
          <path d="M9 18h5" />
          <circle cx="16" cy="18" r="2" />
        </>
      ) : (
        <path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z" />
      )}
    </svg>
  )
}

function FreshnessBadge({ scrapedAt }: { scrapedAt: string }) {
  const fresh = minutesSince(scrapedAt) < FRESH_MINUTES
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
        fresh
          ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400"
          : "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-400"
      }`}
      title="Real fares scraped from obilet.com"
    >
      <span className={`h-1.5 w-1.5 rounded-full ${fresh ? "bg-emerald-500" : "bg-amber-500"}`} />
      Prices updated {timeAgo(scrapedAt)} · obilet.com
    </span>
  )
}

function FareCard({ fare, isCheapest }: { fare: DiscountedFare; isCheapest: boolean }) {
  const discounted = fare.discount_percent > 0
  return (
    <li
      className={`flex flex-col rounded-xl border bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:bg-gray-900 ${
        discounted ? "border-red-200 dark:border-red-900" : "border-gray-200 dark:border-gray-700"
      }`}
    >
      <div className="flex items-start gap-3">
        <div
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${
            discounted
              ? "bg-red-50 text-red-600 dark:bg-red-950/40 dark:text-red-400"
              : "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300"
          }`}
        >
          <TransportIcon type={fare.transport_type} />
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold" title={fare.provider}>
            {fare.provider}
          </p>
          {fare.trip_count > 0 && (
            <p className="text-xs text-gray-500">
              {fare.trip_count} {fare.trip_count === 1 ? "trip" : "trips"} per day
            </p>
          )}
        </div>
        {isCheapest && (
          <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400">
            Cheapest
          </span>
        )}
      </div>

      <div className="mt-4 flex items-end justify-between gap-2">
        <div>
          {discounted && (
            <p className="text-sm text-gray-400 line-through">
              {formatPrice(fare.price, fare.currency)}
            </p>
          )}
          <p
            className={`text-2xl font-bold tracking-tight ${
              discounted ? "text-red-600 dark:text-red-400" : "text-gray-900 dark:text-gray-100"
            }`}
          >
            {formatPrice(fare.discounted_price, fare.currency)}
          </p>
          <p className="text-[11px] text-gray-400">
            {discounted ? "with relief discount" : "starting price"}
          </p>
        </div>
        {discounted && (
          <span className="rounded-lg bg-red-100 px-2 py-1 text-sm font-semibold text-red-700 dark:bg-red-950/50 dark:text-red-400">
            −{fare.discount_percent}%
          </span>
        )}
      </div>
    </li>
  )
}

export function FareTable({ fares, transportType, onTransportTypeChange, loading }: Props) {
  const [showAll, setShowAll] = useState(false)
  const visibleFares = showAll ? fares : fares.slice(0, DEFAULT_VISIBLE_FARES)
  const scrapedAt = fares[0]?.scraped_at

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-2">
          {(["bus", "flight"] as TransportType[]).map((type) => (
            <button
              key={type}
              onClick={() => onTransportTypeChange(type)}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-sm font-medium transition ${
                transportType === type
                  ? "bg-gray-900 text-white dark:bg-gray-100 dark:text-gray-900"
                  : "bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700"
              }`}
            >
              <TransportIcon type={type} />
              {type === "bus" ? "Bus" : "Flight"}
            </button>
          ))}
        </div>
        {scrapedAt && <FreshnessBadge scrapedAt={scrapedAt} />}
      </div>

      {loading && fares.length === 0 && <p className="text-sm text-gray-500">Loading fares…</p>}

      {!loading && fares.length === 0 && (
        <p className="text-sm text-gray-500">
          No current real fare data for this route and transport type right now.
        </p>
      )}

      {fares.length > 0 && (
        <>
          {/* Keep cards on screen during background refreshes (no flicker every poll). */}
          <ul
            className={`grid grid-cols-1 gap-3 transition-opacity sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 ${
              loading ? "opacity-60" : ""
            }`}
          >
            {visibleFares.map((fare, index) => (
              <FareCard
                key={`${fare.provider}-${fare.price}`}
                fare={fare}
                isCheapest={index === 0}
              />
            ))}
          </ul>
          {fares.length > DEFAULT_VISIBLE_FARES && (
            <button
              onClick={() => setShowAll((current) => !current)}
              className="mt-3 text-sm font-medium text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-gray-100"
            >
              {showAll
                ? `Show cheapest ${DEFAULT_VISIBLE_FARES} only`
                : `Show all (${fares.length} providers)`}
            </button>
          )}
        </>
      )}
    </div>
  )
}
