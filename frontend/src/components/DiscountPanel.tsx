import type { DiscountExplain, DiscountInfo } from "../types"

const FEATURE_LABELS: Record<string, string> = {
  magnitude: "Deprem büyüklüğü",
  depth_km: "Derinlik",
  distance_km: "Şehre mesafe",
  recency_hours: "Güncellik",
}

interface Props {
  discount: DiscountInfo | null
  explain: DiscountExplain | null
}

export function DiscountPanel({ discount, explain }: Props) {
  if (!discount) return null

  if (!discount.eligible) {
    return (
      <div className="rounded-lg border border-gray-200 bg-gray-50 p-4 dark:border-gray-700 dark:bg-gray-900">
        <p className="text-sm text-gray-600 dark:text-gray-400">{discount.reason}</p>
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
          %{discount.discount_percent} insani fiyat indirimi aktif
        </p>
        {eq?.is_test && (
          <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-medium text-white">
            🧪 TEST VERİSİ
          </span>
        )}
      </div>
      {eq && (
        <p className="mt-1 text-sm text-gray-700 dark:text-gray-300">
          Tetikleyen deprem: M{eq.magnitude.toFixed(1)} {eq.location} —{" "}
          {new Date(eq.occurred_at).toLocaleString("tr-TR")}
        </p>
      )}

      {Object.keys(contributions).length > 0 && (
        <div className="mt-4">
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-gray-500">
            Aciliyet skoruna katkılar (SHAP)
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
