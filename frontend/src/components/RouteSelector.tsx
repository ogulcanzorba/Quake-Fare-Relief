import type { DiscountInfo, RouteSummary } from "../types"

interface Props {
  routes: RouteSummary[]
  discountsByRoute: Record<string, DiscountInfo>
  selectedRouteId: string | null
  onSelect: (routeId: string) => void
}

export function RouteSelector({ routes, discountsByRoute, selectedRouteId, onSelect }: Props) {
  return (
    <ul className="flex flex-col gap-2">
      {routes.map((route) => {
        const discount = discountsByRoute[route.id]
        const isSelected = route.id === selectedRouteId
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
                  title={discount?.eligible ? "İndirim aktif" : "İndirim yok"}
                />
              </div>
              {discount?.eligible && (
                <p className="mt-1 text-sm text-red-600 dark:text-red-400">
                  %{discount.discount_percent} indirim uygulanıyor
                </p>
              )}
            </button>
          </li>
        )
      })}
    </ul>
  )
}
