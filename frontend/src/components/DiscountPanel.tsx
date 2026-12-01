import type { DiscountExplain, DiscountInfo, Earthquake } from "../types"
import { formatQuakeTime, magnitudeColor, timeAgo } from "../lib/quake"

const FEATURE_LABELS: Record<string, string> = {
  magnitude: "Magnitude",
  depth_km: "Depth",
  distance_km: "Distance to city",
  recency_hours: "Recency",
}

const LOCAL_QUAKES_SHOWN = 5

interface Props {
  discount: DiscountInfo | null
  explain: DiscountExplain | null
  cityName: string
  localQuakes: Earthquake[]
}

export function DiscountPanel({ discount, explain, cityName, localQuakes }: Props) {
  if (!discount) return null

  if (!discount.eligible) {
    const now = Date.now()
    return (
      <div className="rounded-lg border border-gray-200 bg-gray-50 p-4 dark:border-gray-700 dark:bg-gray-900">
        <p className="text-sm text-gray-600 dark:text-gray-400">{discount.reason}</p>

        <p className="mt-3 mb-1.5 text-xs font-medium uppercase tracking-wide text-gray-500">
          Recent earthquakes in {cityName} (last 24 h)
        </p>
        {localQuakes.length === 0 ? (
          <p className="text-sm text-gray-500">None reported.</p>
        ) : (
          <ul className="flex flex-col gap-1">
            {localQuakes.slice(0, LOCAL_QUAKES_SHOWN).map((eq) => (
              <li key={eq.event_id} className="flex items-center gap-2 text-sm">
                <span
                  className="w-11 shrink-0 rounded px-1 text-center font-mono text-xs font-semibold text-white"
                  style={{ backgroundColor: eq.is_test ? "#f59e0b" : magnitudeColor(eq.magnitude) }}
                >
                  {eq.magnitude.toFixed(1)}
                </span>
                <span className="truncate">{eq.location}</span>
                <span className="ml-auto shrink-0 text-xs text-gray-500">
                  {timeAgo(eq.occurred_at, now)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    )
  }

  const eq = discount.triggering_earthquake
  const contributions = explain?.feature_contributions ?? {}
  const maxAbs = Math.max(1e-6, ...Object.values(contributions).map((v) => Math.abs(v)))

  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4 dark:border-red-900 dark:bg-red-950/30">
      <div className="flex items-center gap-2">
        <p className="font-semibold text-red-700 dark:text-red-400">
          {discount.discount_percent}% humanitarian fare discount active
        </p>
        {eq?.is_test && (
          <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-medium text-white">
            🧪 TEST DATA
          </span>
        )}
      </div>
      {eq && (
        <p className="mt-1 text-sm text-gray-700 dark:text-gray-300">
          Triggered by: M{eq.magnitude.toFixed(1)} {eq.location} — {formatQuakeTime(eq.occurred_at)}
        </p>
      )}

      {Object.keys(contributions).length > 0 && (
        <div className="mt-4">
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-gray-500">
            Contributions to the urgency score (SHAP)
          </p>
          <div className="flex flex-col gap-1.5">
            {Object.entries(contributions).map(([feature, value]) => (
              <div key={feature} className="flex items-center gap-2 text-xs">
                <span className="w-32 shrink-0 text-gray-600 dark:text-gray-400">
                  {FEATURE_LABELS[feature] ?? feature}
                </span>
                <div className="h-2 flex-1 rounded bg-gray-200 dark:bg-gray-700">
                  <div
                    className={`h-2 rounded ${value >= 0 ? "bg-red-500" : "bg-blue-500"}`}
                    style={{ width: `${(Math.abs(value) / maxAbs) * 100}%` }}
                  />
                </div>
                <span className="w-14 shrink-0 text-right text-gray-500">{value.toFixed(3)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
