import type { DiscountInfo, Earthquake, RouteSummary } from "../types"
import { DISCOUNT_MIN_MAGNITUDE, magnitudeColor, timeAgo } from "../lib/quake"

interface Props {
  routes: RouteSummary[]
  discountsByRoute: Record<string, DiscountInfo>
  earthquakes: Earthquake[]
  selectedRouteId: string | null
  onSelect: (routeId: string) => void
}

export function RouteSelector({
  routes,
  discountsByRoute,
  earthquakes,
  selectedRouteId,
  onSelect,
}: Props) {
  const now = Date.now()

  return (
    <ul className="flex flex-col gap-2">
      {routes.map((route) => {
        const discount = discountsByRoute[route.id]
        const isSelected = route.id === selectedRouteId
        // earthquakes arrive newest-first, so the first match is the latest one.
        const latestLocal = earthquakes.find((eq) => eq.province === route.origin_city)
        return (
          <li key={route.id}>
            <button
              onClick={() => onSelect(route.id)}
              className={`w-full rounded-lg border px-4 py-3 text-left transition ${
                isSelected
                  ? "border-emerald-500 bg-emerald-50 dark:bg-emerald-950/40"
                  : "border-gray-200 hover:border-gray-400 dark:border-gray-700 dark:hover:border-gray-500"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-medium text-gray-900 dark:text-gray-100">
                  {route.origin_city} → {route.destination_city}
                </span>
                <span
                  className={`h-2.5 w-2.5 rounded-full ${
                    discount?.eligible ? "bg-red-500" : "bg-gray-300 dark:bg-gray-600"
                  }`}
                  title={discount?.eligible ? "Discount active" : "No discount"}
                />
              </div>
              {discount?.eligible && (
                <p className="mt-1 text-sm font-medium text-red-600 dark:text-red-400">
                  {discount.discount_percent}% discount applied
                </p>
              )}
              <p className="mt-1 flex items-center gap-1.5 text-xs text-gray-500">
                {latestLocal ? (
                  <>
                    <span
                      className="inline-block h-2 w-2 shrink-0 rounded-full"
                      style={{
                        backgroundColor: latestLocal.is_test
                          ? "#f59e0b"
                          : magnitudeColor(latestLocal.magnitude),
                      }}
                    />
                    <span className="truncate">
                      Latest: M{latestLocal.magnitude.toFixed(1)}{" "}
                      {latestLocal.district ?? latestLocal.location} · {timeAgo(latestLocal.occurred_at, now)}
                      {latestLocal.magnitude < DISCOUNT_MIN_MAGNITUDE && " · below threshold"}
                    </span>
                  </>
                ) : (
                  "No earthquakes in the last 24 h"
                )}
              </p>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
