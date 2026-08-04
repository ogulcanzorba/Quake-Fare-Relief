import type { DiscountedFare, TransportType } from "../types"

interface Props {
  fares: DiscountedFare[]
  transportType: TransportType
  onTransportTypeChange: (transportType: TransportType) => void
  loading: boolean
}

export function FareTable({ fares, transportType, onTransportTypeChange, loading }: Props) {
  return (
    <div>
      <div className="mb-3 flex gap-2">
        {(["bus", "flight"] as TransportType[]).map((type) => (
          <button
            key={type}
            onClick={() => onTransportTypeChange(type)}
            className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${
              transportType === type
                ? "bg-gray-900 text-white dark:bg-gray-100 dark:text-gray-900"
                : "bg-gray-100 text-gray-600 hover:bg-gray-200 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700"
            }`}
          >
            {type === "bus" ? "Otobüs" : "Uçak"}
          </button>
        ))}
      </div>

      {loading && <p className="text-sm text-gray-500">Fiyatlar yükleniyor…</p>}

      {!loading && fares.length === 0 && (
        <p className="text-sm text-gray-500">
          Bu rota/ulaşım türü için şu anda güncel gerçek fiyat verisi yok.
        </p>
      )}

      {!loading && fares.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-gray-200 text-gray-500 dark:border-gray-700">
                <th className="py-2 pr-4 font-medium">Firma</th>
                <th className="py-2 pr-4 font-medium">Gerçek fiyat</th>
                <th className="py-2 pr-4 font-medium">İndirim</th>
                <th className="py-2 pr-4 font-medium">İndirimli fiyat</th>
              </tr>
            </thead>
            <tbody>
              {fares.map((fare) => (
                <tr
                  key={`${fare.provider}-${fare.price}`}
                  className="border-b border-gray-100 dark:border-gray-800"
                >
                  <td className="py-2 pr-4">{fare.provider}</td>
                  <td className="py-2 pr-4 text-gray-500">
                    {fare.price.toLocaleString("tr-TR")} {fare.currency}
                  </td>
                  <td className="py-2 pr-4">
                    {fare.discount_percent > 0 ? (
                      <span className="font-medium text-red-600 dark:text-red-400">
                        %{fare.discount_percent}
                      </span>
                    ) : (
                      <span className="text-gray-400">—</span>
                    )}
                  </td>
                  <td className="py-2 pr-4 font-semibold text-gray-900 dark:text-gray-100">
                    {fare.discounted_price.toLocaleString("tr-TR")} {fare.currency}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
