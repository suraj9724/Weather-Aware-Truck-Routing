import { useEffect, useMemo, useRef, useState } from 'react'
import MapboxMap, {
  Layer as MbLayer,
  Marker as MbMarker,
  Popup as MbPopup,
  Source as MbSource,
} from 'react-map-gl'
import type { MapLayerMouseEvent as MbMouseEvent, MapRef as MbMapRef } from 'react-map-gl'
import MaplibreMap, {
  Layer as MlLayer,
  Marker as MlMarker,
  Popup as MlPopup,
  Source as MlSource,
} from 'react-map-gl/maplibre'
import type {
  MapLayerMouseEvent as MlMouseEvent,
  MapRef as MlMapRef,
} from 'react-map-gl/maplibre'
import type { Checkpoint, HeatmapData, RouteData } from '../api/types'
import { formatLocalEta } from '../lib/date'
import { RISK_META } from '../lib/risk'

interface MapViewProps {
  routes: RouteData[]
  recommendedRouteId: string | null
  selectedRouteId: string | null
  onSelectRoute: (routeId: string) => void
  heatmap: HeatmapData | null
  heatmapHour: number
  showHeatmap: boolean
}

type MapStyleChoice = 'light' | 'dark'

const MAPBOX_TOKEN = (import.meta.env.VITE_MAPBOX_PUBLIC_TOKEN as string | undefined)?.trim() || ''

const MAPBOX_STYLES: Record<MapStyleChoice, string> = {
  light: 'mapbox://styles/mapbox/streets-v12',
  dark: 'mapbox://styles/mapbox/dark-v11',
}

const OSM_RASTER_STYLE = {
  version: 8 as const,
  sources: {
    osm: {
      type: 'raster' as const,
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      attribution: '© OpenStreetMap contributors',
    },
  },
  layers: [
    {
      id: 'osm-tiles',
      type: 'raster' as const,
      source: 'osm',
    },
  ],
}

export function RouteMap({
  routes,
  recommendedRouteId,
  selectedRouteId,
  onSelectRoute,
  heatmap,
  heatmapHour,
  showHeatmap,
}: MapViewProps) {
  const mbRef = useRef<MbMapRef | null>(null)
  const mlRef = useRef<MlMapRef | null>(null)
  const [selectedCheckpoint, setSelectedCheckpoint] = useState<Checkpoint | null>(null)
  const [styleChoice, setStyleChoice] = useState<MapStyleChoice>('light')
  const [mapboxFailed, setMapboxFailed] = useState(false)
  const [mapError, setMapError] = useState<string | null>(null)

  const usingMapbox = Boolean(MAPBOX_TOKEN) && !mapboxFailed

  useEffect(() => {
    setSelectedCheckpoint(null)
  }, [routes, selectedRouteId])

  useEffect(() => {
    if (routes.length === 0) return

    let minLng = Infinity
    let minLat = Infinity
    let maxLng = -Infinity
    let maxLat = -Infinity

    for (const route of routes) {
      for (const [lng, lat] of route.geometry.coordinates) {
        if (lng < minLng) minLng = lng
        if (lat < minLat) minLat = lat
        if (lng > maxLng) maxLng = lng
        if (lat > maxLat) maxLat = lat
      }
    }

    if (!Number.isFinite(minLng)) return

    const activeRef = usingMapbox ? mbRef.current : mlRef.current
    activeRef?.fitBounds(
      [
        [minLng, minLat],
        [maxLng, maxLat],
      ],
      { padding: 56, duration: 700, maxZoom: 11 },
    )
  }, [routes, usingMapbox])

  const activeRoute = useMemo(
    () => routes.find((r) => r.id === selectedRouteId) ?? routes[0] ?? null,
    [routes, selectedRouteId],
  )

  const heatmapGeoJson = useMemo(() => {
    if (!heatmap) {
      return { type: 'FeatureCollection' as const, features: [] }
    }
    const activeRouteId = activeRoute?.id ?? null
    const points = activeRouteId
      ? heatmap.points.filter(
          (pt) => !pt.route_ids || pt.route_ids.includes(activeRouteId),
        )
      : heatmap.points

    return {
      type: 'FeatureCollection' as const,
      features: points.map((pt) => ({
        type: 'Feature' as const,
        properties: {
          weight: (pt.risk[heatmapHour] ?? 0) / 4,
        },
        geometry: {
          type: 'Point' as const,
          coordinates: [pt.lng, pt.lat],
        },
      })),
    }
  }, [heatmap, heatmapHour, activeRoute])

  const routesGeoJson = useMemo(() => {
    return {
      type: 'FeatureCollection' as const,
      features: routes.map((r) => ({
        type: 'Feature' as const,
        properties: {
          id: r.id,
          isSelected: r.id === selectedRouteId,
          isRecommended: r.id === recommendedRouteId,
        },
        geometry: r.geometry,
      })),
    }
  }, [routes, selectedRouteId, recommendedRouteId])

  const checkpointsGeoJson = useMemo(() => {
    if (!activeRoute) {
      return { type: 'FeatureCollection' as const, features: [] }
    }
    return {
      type: 'FeatureCollection' as const,
      features: activeRoute.checkpoints.map((cp) => ({
        type: 'Feature' as const,
        properties: {
          index: cp.index,
          finalRisk: cp.risk.final,
        },
        geometry: {
          type: 'Point' as const,
          coordinates: [cp.lng, cp.lat],
        },
      })),
    }
  }, [activeRoute])

  const recommendedMidpoint = useMemo(() => {
    const rec = routes.find((r) => r.id === recommendedRouteId)
    if (!rec || rec.geometry.coordinates.length === 0) return null
    const mid = Math.floor(rec.geometry.coordinates.length / 2)
    return rec.geometry.coordinates[mid]
  }, [routes, recommendedRouteId])

  const handleMapClick = (event: MbMouseEvent | MlMouseEvent) => {
    const features = event.features ?? []
    const cpFeature = features.find((f) => f.layer?.id === 'checkpoint-circles')
    if (cpFeature && activeRoute) {
      const idx = Number(cpFeature.properties?.index)
      const found = activeRoute.checkpoints.find((c) => c.index === idx)
      if (found) {
        setSelectedCheckpoint(found)
        return
      }
    }

    const routeFeature = features.find((f) => f.layer?.id === 'route-lines')
    if (routeFeature?.properties?.id) {
      onSelectRoute(String(routeFeature.properties.id))
      return
    }

    setSelectedCheckpoint(null)
  }

  const heatmapBasePaint = {
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 14, 6, 22, 9, 34],
    'circle-color': 'rgba(34, 197, 94, 0.24)',
    'circle-blur': 0.9,
  } as const

  const heatmapPaint = {
    'heatmap-weight': ['get', 'weight'],
    'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 3, 0.85, 8, 1.4],
    'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 3, 18, 6, 28, 9, 44],
    'heatmap-opacity': 0.78,
    'heatmap-color': [
      'interpolate',
      ['linear'],
      ['heatmap-density'],
      0.0,
      'rgba(0, 0, 0, 0)',
      0.15,
      'rgba(34, 197, 94, 0.45)',
      0.4,
      'rgba(234, 179, 8, 0.65)',
      0.65,
      'rgba(249, 115, 22, 0.8)',
      0.85,
      'rgba(239, 68, 68, 0.9)',
      1.0,
      'rgba(153, 27, 27, 0.95)',
    ],
  } as const

  const routeLinePaint = {
    'line-color': ['case', ['get', 'isSelected'], '#38bdf8', '#64748b'],
    'line-width': ['case', ['get', 'isSelected'], 6, 3],
    'line-opacity': ['case', ['get', 'isSelected'], 0.95, 0.55],
  } as const

  const checkpointPaint = {
    'circle-radius': 6,
    'circle-stroke-width': 1.5,
    'circle-stroke-color': '#0f172a',
    'circle-color': [
      'match',
      ['get', 'finalRisk'],
      'low',
      RISK_META.low.color,
      'moderate',
      RISK_META.moderate.color,
      'high',
      RISK_META.high.color,
      'severe',
      RISK_META.severe.color,
      'no_travel',
      RISK_META.no_travel.color,
      '#94a3b8',
    ],
  } as const

  const renderPopupBody = (cp: Checkpoint) => (
    <div className="min-w-[200px] text-xs text-slate-900">
      <div className="flex items-center justify-between gap-2 font-semibold">
        <span>Mile {cp.mile}</span>
        <span>{RISK_META[cp.risk.final].label}</span>
      </div>
      <p className="text-[11px] text-slate-600">ETA: {formatLocalEta(cp.eta)}</p>

      {cp.weather.available ? (
        <div className="mt-1.5 space-y-0.5 border-t border-slate-200 pt-1.5 text-[11px]">
          <div>Wind: {cp.weather.wind_mph} mph</div>
          <div>Rain: {cp.weather.rain_in_hr} in/hr</div>
          <div>Snow: {cp.weather.snow_in_hr} in/hr</div>
        </div>
      ) : (
        <p className="mt-1.5 text-[11px] italic text-slate-500">Forecast unavailable</p>
      )}

      {cp.risk.reasons.length > 0 && (
        <ul className="mt-1.5 list-disc pl-4 text-[11px] text-rose-700">
          {cp.risk.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  )

  return (
    <div className="relative flex-1 min-h-[450px] w-full overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
      {usingMapbox ? (
        <MapboxMap
          ref={mbRef}
          mapboxAccessToken={MAPBOX_TOKEN}
          mapStyle={MAPBOX_STYLES[styleChoice]}
          initialViewState={{ longitude: -96.0, latitude: 39.8, zoom: 4 }}
          interactiveLayerIds={['checkpoint-circles', 'route-lines']}
          onClick={handleMapClick}
          onError={(evt) => {
            const msg = evt.error?.message || 'Mapbox failed to load; using OSM fallback map.'
            setMapError(msg)
            setMapboxFailed(true)
          }}
          style={{ width: '100%', height: '100%' }}
        >
          <MbSource id="heatmap-source" type="geojson" data={heatmapGeoJson}>
            <MbLayer
              id="weather-heatmap-base"
              type="circle"
              layout={{ visibility: showHeatmap && heatmap ? 'visible' : 'none' }}
              paint={heatmapBasePaint as never}
            />
            <MbLayer
              id="weather-heatmap"
              type="heatmap"
              layout={{ visibility: showHeatmap && heatmap ? 'visible' : 'none' }}
              paint={heatmapPaint as never}
            />
          </MbSource>

          <MbSource id="routes-source" type="geojson" data={routesGeoJson}>
            <MbLayer
              id="route-lines"
              type="line"
              layout={{ 'line-join': 'round', 'line-cap': 'round' }}
              paint={routeLinePaint as never}
            />
          </MbSource>

          <MbSource id="checkpoints-source" type="geojson" data={checkpointsGeoJson}>
            <MbLayer
              id="checkpoint-circles"
              type="circle"
              paint={checkpointPaint as never}
            />
          </MbSource>

          {recommendedMidpoint && (
            <MbMarker
              longitude={recommendedMidpoint[0]}
              latitude={recommendedMidpoint[1]}
              anchor="bottom"
            >
              <span className="rounded-full border border-emerald-300/60 bg-emerald-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white shadow">
                Best
              </span>
            </MbMarker>
          )}

          {selectedCheckpoint && (
            <MbPopup
              longitude={selectedCheckpoint.lng}
              latitude={selectedCheckpoint.lat}
              anchor="top"
              closeOnClick={false}
              onClose={() => setSelectedCheckpoint(null)}
            >
              {renderPopupBody(selectedCheckpoint)}
            </MbPopup>
          )}
        </MapboxMap>
      ) : (
        <MaplibreMap
          ref={mlRef}
          mapStyle={OSM_RASTER_STYLE}
          initialViewState={{ longitude: -96.0, latitude: 39.8, zoom: 4 }}
          interactiveLayerIds={['checkpoint-circles', 'route-lines']}
          onClick={handleMapClick}
          onError={(evt) => {
            setMapError(evt.error?.message || 'Map tiles failed to load.')
          }}
          style={{ width: '100%', height: '100%' }}
        >
          <MlSource id="heatmap-source" type="geojson" data={heatmapGeoJson}>
            <MlLayer
              id="weather-heatmap-base"
              type="circle"
              layout={{ visibility: showHeatmap && heatmap ? 'visible' : 'none' }}
              paint={heatmapBasePaint as never}
            />
            <MlLayer
              id="weather-heatmap"
              type="heatmap"
              layout={{ visibility: showHeatmap && heatmap ? 'visible' : 'none' }}
              paint={heatmapPaint as never}
            />
          </MlSource>

          <MlSource id="routes-source" type="geojson" data={routesGeoJson}>
            <MlLayer
              id="route-lines"
              type="line"
              layout={{ 'line-join': 'round', 'line-cap': 'round' }}
              paint={routeLinePaint as never}
            />
          </MlSource>

          <MlSource id="checkpoints-source" type="geojson" data={checkpointsGeoJson}>
            <MlLayer
              id="checkpoint-circles"
              type="circle"
              paint={checkpointPaint as never}
            />
          </MlSource>

          {recommendedMidpoint && (
            <MlMarker
              longitude={recommendedMidpoint[0]}
              latitude={recommendedMidpoint[1]}
              anchor="bottom"
            >
              <span className="rounded-full border border-emerald-300/60 bg-emerald-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white shadow">
                Best
              </span>
            </MlMarker>
          )}

          {selectedCheckpoint && (
            <MlPopup
              longitude={selectedCheckpoint.lng}
              latitude={selectedCheckpoint.lat}
              anchor="top"
              closeOnClick={false}
              onClose={() => setSelectedCheckpoint(null)}
            >
              {renderPopupBody(selectedCheckpoint)}
            </MlPopup>
          )}
        </MaplibreMap>
      )}

      <div className="absolute top-3 right-3 z-10 flex items-center gap-1 rounded-lg border border-slate-700/80 bg-slate-950/90 p-1 text-[11px] shadow">
        {usingMapbox ? (
          <>
            <button
              type="button"
              onClick={() => {
                setMapError(null)
                setStyleChoice('light')
              }}
              className={`rounded px-2.5 py-0.5 ${
                styleChoice === 'light'
                  ? 'bg-sky-500 text-slate-950 font-semibold'
                  : 'text-slate-300 hover:text-white'
              }`}
            >
              Light
            </button>
            <button
              type="button"
              onClick={() => {
                setMapError(null)
                setStyleChoice('dark')
              }}
              className={`rounded px-2.5 py-0.5 ${
                styleChoice === 'dark'
                  ? 'bg-sky-500 text-slate-950 font-semibold'
                  : 'text-slate-300 hover:text-white'
              }`}
            >
              Dark
            </button>
          </>
        ) : (
          <span className="px-2 py-0.5 text-slate-300">Fallback: OSM</span>
        )}
      </div>

      {mapError && (
        <div className="absolute top-3 left-3 z-10 max-w-sm rounded-lg border border-amber-500/40 bg-slate-950/90 px-3 py-2 text-[11px] text-amber-200 shadow">
          {mapError}
        </div>
      )}
    </div>
  )
}
