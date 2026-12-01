import type { Earthquake } from "../types"
import { DISCOUNT_MIN_MAGNITUDE, magnitudeColor, timeAgo } from "../lib/quake"

const FEED_SIZE = 10

interface Props {
  earthquakes: Earthquake[]
}

// Ticker-style board of the latest AFAD events. Rows are keyed by event_id, so
// when a new earthquake arrives only its row mounts (and plays the slide-in
// highlight); rows already on screen just shift down.
export function LiveQuakeFeed({ earthquakes }: Props) {
  const latest = earthquakes.slice(0, FEED_SIZE)
  const now = Date.now()

  return (
    <div className="flex h-full flex-col rounded-lg border border-gray-200 bg-white dark:border-gray-700 dark:bg-gray-900">
      <div className="flex items-center justify-between border-b border-gray-200 px-3 py-2 dark:border-gray-700">
        <div className="flex items-center gap-2">
          <span className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-75" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-red-500" />
          </span>
          <h2 className="text-sm font-semibold">Live earthquake feed</h2>
        </div>
        <span className="text-xs text-gray-400">AFAD · latest {FEED_SIZE}</span>
      </div>

      {latest.length === 0 ? (
        <p className="p-3 text-sm text-gray-500">No earthquakes reported in the last 24 hours.</p>
      ) : (
        <ul className="flex-1 divide-y divide-gray-100 overflow-y-auto dark:divide-gray-800">
          {latest.map((eq) => {
            const triggersDiscount = eq.magnitude >= DISCOUNT_MIN_MAGNITUDE
            return (
              <li
                key={eq.event_id}
                className={`feed-row-enter flex items-center gap-3 px-3 py-2 ${
                  triggersDiscount ? "bg-red-50 dark:bg-red-950/30" : ""
                }`}
              >
                <span
                  className="w-12 shrink-0 rounded px-1.5 py-0.5 text-center font-mono text-sm font-semibold text-white"
                  style={{ backgroundColor: eq.is_test ? "#f59e0b" : magnitudeColor(eq.magnitude) }}
                >
                  {eq.magnitude.toFixed(1)}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium" title={eq.location}>
                    {eq.is_test && "🧪 "}
                    {eq.location}
                  </p>
                  <p className="text-xs text-gray-500">
                    {timeAgo(eq.occurred_at, now)} · {eq.depth_km.toFixed(1)} km deep
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      )}

      <p className="border-t border-gray-200 px-3 py-1.5 text-[11px] text-gray-400 dark:border-gray-700">
        <span className="font-semibold text-red-500">Red</span> = M{DISCOUNT_MIN_MAGNITUDE.toFixed(1)}+, the
        discount threshold
      </p>
    </div>
  )
}
