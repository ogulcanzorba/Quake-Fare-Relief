import type {
  DiscountExplain,
  DiscountInfo,
  DiscountedFare,
  Earthquake,
  RouteSummary,
  TransportType,
} from "../types"

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`)
  if (!response.ok) {
    throw new Error(`API isteği başarısız oldu (${response.status}): ${path}`)
  }
  return (await response.json()) as T
}

async function sendJson<T>(path: string, method: "POST" | "DELETE", body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) {
    throw new Error(`API isteği başarısız oldu (${response.status}): ${path}`)
  }
  return (await response.json()) as T
}

export const api = {
  earthquakes(params?: { hours?: number; minMagnitude?: number; limit?: number }) {
    const query = new URLSearchParams()
    if (params?.hours !== undefined) query.set("hours", String(params.hours))
    if (params?.minMagnitude !== undefined) query.set("min_magnitude", String(params.minMagnitude))
    if (params?.limit !== undefined) query.set("limit", String(params.limit))
    const suffix = query.toString() ? `?${query}` : ""
    return getJson<Earthquake[]>(`/earthquakes${suffix}`)
  },

  routes() {
    return getJson<RouteSummary[]>("/routes")
  },

  discount(routeId: string) {
    return getJson<DiscountInfo>(`/routes/${routeId}/discount`)
  },

  discountedFares(routeId: string, transportType: TransportType) {
    return getJson<DiscountedFare[]>(`/fares/${routeId}/${transportType}/discounted`)
  },

  discountExplain(routeId: string) {
    return getJson<DiscountExplain>(`/discount/explain/${routeId}`)
  },

  addMockEarthquake(routeId: string, magnitude: number) {
    return sendJson<Earthquake>("/debug/mock-earthquake", "POST", { route_id: routeId, magnitude })
  },

  clearMockEarthquakes() {
    return sendJson<{ deleted: number }>("/debug/mock-earthquakes", "DELETE")
  },
}
