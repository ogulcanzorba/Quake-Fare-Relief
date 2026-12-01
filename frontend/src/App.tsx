import { useCallback, useEffect, useRef, useState } from "react"
import { api } from "./api/client"
import { DiscountPanel } from "./components/DiscountPanel"
import { EarthquakeMap } from "./components/EarthquakeMap"
import { FareTable } from "./components/FareTable"
import { LiveQuakeFeed } from "./components/LiveQuakeFeed"
import { RouteSelector } from "./components/RouteSelector"
import { TestPanel } from "./components/TestPanel"
import type {
  DiscountExplain,
  DiscountInfo,
  DiscountedFare,
  Earthquake,
  RouteSummary,
  TransportType,
} from "./types"

const AUTO_REFRESH_MS = 15000

function App() {
  const [earthquakes, setEarthquakes] = useState<Earthquake[]>([])
  const [routes, setRoutes] = useState<RouteSummary[]>([])
  const [discountsByRoute, setDiscountsByRoute] = useState<Record<string, DiscountInfo>>({})
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null)
  const [transportType, setTransportType] = useState<TransportType>("bus")
  const [fares, setFares] = useState<DiscountedFare[]>([])
  const [explain, setExplain] = useState<DiscountExplain | null>(null)
  const [faresLoading, setFaresLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const routesRef = useRef<RouteSummary[]>([])
  routesRef.current = routes

  const refreshEarthquakesAndDiscounts = useCallback(async () => {
    const fetchedRoutes = routesRef.current
    try {
      const [fetchedEarthquakes, entries] = await Promise.all([
        api.earthquakes({ hours: 24, minMagnitude: 0, limit: 300 }),
        Promise.all(
          fetchedRoutes.map(async (route) => {
            try {
              return [route.id, await api.discount(route.id)] as const
            } catch {
              return null
            }
          }),
        ),
      ])
      setEarthquakes(fetchedEarthquakes)
      setDiscountsByRoute(
        Object.fromEntries(entries.filter((entry): entry is [string, DiscountInfo] => entry !== null)),
      )
    } catch (err) {
      setError(String(err))
    }
  }, [])

  const refreshSelectedRoute = useCallback(async (routeId: string, transport: TransportType) => {
    setFaresLoading(true)
    setError(null)
    try {
      const [fetchedFares, fetchedExplain] = await Promise.all([
        api.discountedFares(routeId, transport),
        api.discountExplain(routeId),
      ])
      setFares(fetchedFares)
      setExplain(fetchedExplain)
    } catch (err) {
      setError(String(err))
    } finally {
      setFaresLoading(false)
    }
  }, [])

  // Initial load: routes, then everything that depends on them.
  useEffect(() => {
    api
      .routes()
      .then(async (fetchedRoutes) => {
        setRoutes(fetchedRoutes)
        routesRef.current = fetchedRoutes
        setSelectedRouteId((current) => current ?? fetchedRoutes[0]?.id ?? null)
        await refreshEarthquakesAndDiscounts()
      })
      .catch((err) => setError(String(err)))
  }, [refreshEarthquakesAndDiscounts])

  useEffect(() => {
    if (!selectedRouteId) return
    refreshSelectedRoute(selectedRouteId, transportType)
  }, [selectedRouteId, transportType, refreshSelectedRoute])

  // Live auto-refresh: picks up scheduled AFAD/fare updates and mock-earthquake
  // changes without the user having to touch anything.
  useEffect(() => {
    const interval = setInterval(() => {
      refreshEarthquakesAndDiscounts()
      if (selectedRouteId) refreshSelectedRoute(selectedRouteId, transportType)
    }, AUTO_REFRESH_MS)
    return () => clearInterval(interval)
  }, [selectedRouteId, transportType, refreshEarthquakesAndDiscounts, refreshSelectedRoute])

  const handleAddMock = async (magnitude: number) => {
    if (!selectedRouteId) return
    await api.addMockEarthquake(selectedRouteId, magnitude)
    await refreshEarthquakesAndDiscounts()
    await refreshSelectedRoute(selectedRouteId, transportType)
  }

  const handleClearMock = async () => {
    await api.clearMockEarthquakes()
    await refreshEarthquakesAndDiscounts()
    if (selectedRouteId) await refreshSelectedRoute(selectedRouteId, transportType)
  }

  const selectedRoute = routes.find((route) => route.id === selectedRouteId) ?? null
  const selectedDiscount = selectedRouteId ? (discountsByRoute[selectedRouteId] ?? null) : null
  const selectedLocalQuakes = selectedRoute
    ? earthquakes.filter((eq) => eq.province === selectedRoute.origin_city)
    : []

  return (
    <div className="mx-auto flex min-h-screen max-w-7xl flex-col gap-6 p-6 text-gray-900 dark:text-gray-100">
      <header>
        <h1 className="text-2xl font-semibold">QuakeFareRelief</h1>
        <p className="text-sm text-gray-500">
          Humanitarian fare simulation for tickets leaving earthquake-affected cities — built on live
          AFAD earthquake data and real scraped ticket prices. The page refreshes automatically every{" "}
          {AUTO_REFRESH_MS / 1000} seconds.
        </p>
      </header>

      {error && (
        <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-400">
          {error}
        </p>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="h-[460px] lg:col-span-6">
          <EarthquakeMap earthquakes={earthquakes} routes={routes} selectedRouteId={selectedRouteId} />
        </div>

        <div className="lg:col-span-3">
          <h2 className="mb-2 text-sm font-medium text-gray-500">Routes</h2>
          <RouteSelector
            routes={routes}
            discountsByRoute={discountsByRoute}
            earthquakes={earthquakes}
            selectedRouteId={selectedRouteId}
            onSelect={setSelectedRouteId}
          />
        </div>

        <div className="h-[460px] lg:col-span-3">
          <LiveQuakeFeed earthquakes={earthquakes} />
        </div>
      </div>

      {selectedRoute && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold">
            {selectedRoute.origin_city} → {selectedRoute.destination_city}
          </h2>

          <DiscountPanel
            discount={selectedDiscount}
            explain={explain}
            cityName={selectedRoute.origin_city}
            localQuakes={selectedLocalQuakes}
          />

          <TestPanel
            routeLabel={`${selectedRoute.origin_city} → ${selectedRoute.destination_city}`}
            onAddMock={handleAddMock}
            onClearMock={handleClearMock}
          />

          <FareTable
            key={`${selectedRoute.id}-${transportType}`}
            fares={fares}
            transportType={transportType}
            onTransportTypeChange={setTransportType}
            loading={faresLoading}
          />
        </section>
      )}

      <footer className="mt-auto pt-6 text-xs text-gray-400">
        An educational / portfolio demo. It does not change any real ticket prices; it only shows a
        simulation on top of live fares fetched from obilet.com.
      </footer>
    </div>
  )
}

export default App
