export interface Earthquake {
  event_id: string
  location: string
  province: string
  district: string | null
  latitude: number
  longitude: number
  depth_km: number
  magnitude: number
  magnitude_type: string
  occurred_at: string
  is_test: boolean
}

export interface RouteSummary {
  id: string
  origin_city: string
  origin_lat: number
  origin_lon: number
  destination_city: string
}

export interface DiscountInfo {
  route_id: string
  eligible: boolean
  reason: string
  urgency_score: number
  discount_percent: number
  triggering_earthquake: Earthquake | null
}

export type TransportType = "bus" | "flight"

export interface DiscountedFare {
  route_id: string
  transport_type: TransportType
  provider: string
  price: number
  currency: string
  trip_count: number
  scraped_at: string
  discount_percent: number
  discounted_price: number
}

export interface DiscountExplain {
  eligible: boolean
  reason: string
  urgency_score?: number
  discount_percent?: number
  feature_contributions: Record<string, number>
}
