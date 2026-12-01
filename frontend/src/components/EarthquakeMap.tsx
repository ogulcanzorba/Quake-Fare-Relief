import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip } from "react-leaflet"
import type { Earthquake, RouteSummary } from "../types"
import { formatQuakeTime, magnitudeColor } from "../lib/quake"

const TURKEY_CENTER: [number, number] = [39.0, 35.0]

function magnitudeRadius(magnitude: number): number {
  return Math.max(4, magnitude * 2.2)
}

interface Props {
  earthquakes: Earthquake[]
  routes: RouteSummary[]
  selectedRouteId: string | null
}

export function EarthquakeMap({ earthquakes, routes, selectedRouteId }: Props) {
  return (
    <MapContainer
      center={TURKEY_CENTER}
      zoom={6}
      scrollWheelZoom={false}
      className="h-full w-full rounded-lg"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      {earthquakes.map((eq) => (
        <CircleMarker
          key={eq.event_id}
          center={[eq.latitude, eq.longitude]}
          radius={magnitudeRadius(eq.magnitude)}
          pathOptions={{
            color: eq.is_test ? "#f59e0b" : magnitudeColor(eq.magnitude),
            fillColor: eq.is_test ? "#f59e0b" : magnitudeColor(eq.magnitude),
            fillOpacity: eq.is_test ? 0.35 : 0.6,
            dashArray: eq.is_test ? "4 3" : undefined,
            weight: eq.is_test ? 2 : 1,
          }}
        >
          <Popup>
            <div className="text-sm">
              {eq.is_test && <p className="font-semibold text-amber-600">🧪 TEST DATA</p>}
              <p className="font-semibold">{eq.location}</p>
              <p>Magnitude: M{eq.magnitude.toFixed(1)} ({eq.magnitude_type})</p>
              <p>Depth: {eq.depth_km.toFixed(1)} km</p>
              <p>{formatQuakeTime(eq.occurred_at)}</p>
            </div>
          </Popup>
        </CircleMarker>
      ))}

      {routes.map((route) => {
        const isSelected = route.id === selectedRouteId
        return (
          <CircleMarker
            key={route.id}
            center={[route.origin_lat, route.origin_lon]}
            radius={isSelected ? 9 : 6}
            pathOptions={{
              color: "#111827",
              fillColor: isSelected ? "#22c55e" : "#9ca3af",
              fillOpacity: 0.9,
              weight: 2,
            }}
          >
            <Tooltip direction="top" offset={[0, -8]} className="!text-xs">
              {route.origin_city}
            </Tooltip>
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}
