import { useEffect, useState } from 'react'
import { Banner } from './components/Banner'
import { RouteMap } from './components/Map'
import { RouteCard } from './components/RouteCard'
import { Slider } from './components/Slider'
import { TripForm } from './components/TripForm'
import { useAnalyze } from './hooks/useAnalyze'
import { useHeatmapHour } from './hooks/useHeatmapHour'

export default function App() {
  const analyze = useAnalyze()
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null)
  const heatmapHours = analyze.data?.heatmap.hours ?? 48
  const {
    hour,
    setHour,
    showHeatmap,
    setShowHeatmap,
    isPlaying,
    setIsPlaying,
    reset: resetHeatmap,
  } = useHeatmapHour(heatmapHours)

  useEffect(() => {
    if (analyze.data?.recommended_route_id) {
      setSelectedRouteId(analyze.data.recommended_route_id)
      resetHeatmap()
    }
  }, [analyze.data, resetHeatmap])

  return (
    <div className="flex h-screen flex-col lg:flex-row bg-slate-950 text-slate-100">
      <aside className="w-full lg:w-[400px] lg:shrink-0 overflow-y-auto border-b lg:border-b-0 lg:border-r border-slate-800 p-4 space-y-4">
        <header>
          <h1 className="text-lg font-bold tracking-tight text-white">
            Weather-Aware Truck Routing
          </h1>
          <p className="text-xs text-slate-400">
            Evaluate wind, rain, snow, and load rules along candidate routes.
          </p>
        </header>

        <TripForm
          onSubmit={(payload) => analyze.mutate(payload)}
          isLoading={analyze.isPending}
        />

        {analyze.isPending && (
          <div className="space-y-3 animate-pulse">
            <div className="h-20 rounded-xl bg-slate-900 border border-slate-800" />
            <div className="h-28 rounded-xl bg-slate-900 border border-slate-800" />
            <div className="h-28 rounded-xl bg-slate-900 border border-slate-800" />
          </div>
        )}

        {analyze.isError && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-3.5 text-xs text-rose-200">
            <strong className="block text-sm font-semibold text-rose-100">
              Analysis failed
            </strong>
            <p className="mt-1">{analyze.error.message}</p>
          </div>
        )}

        {analyze.data && !analyze.isPending && (
          <div className="space-y-3">
            <Banner
              reason={analyze.data.recommendation_reason}
              meta={analyze.data.meta}
            />

            <div className="space-y-2.5">
              {analyze.data.routes.map((route) => (
                <RouteCard
                  key={route.id}
                  route={route}
                  isRecommended={route.id === analyze.data.recommended_route_id}
                  isSelected={route.id === selectedRouteId}
                  onSelect={() => setSelectedRouteId(route.id)}
                />
              ))}
            </div>
          </div>
        )}
      </aside>

      <main className="relative flex flex-1 flex-col min-h-[480px] p-3 lg:p-4">
        <RouteMap
          routes={analyze.data?.routes ?? []}
          recommendedRouteId={analyze.data?.recommended_route_id ?? null}
          selectedRouteId={selectedRouteId}
          onSelectRoute={setSelectedRouteId}
          heatmap={analyze.data?.heatmap ?? null}
          heatmapHour={hour}
          showHeatmap={showHeatmap}
        />

        {analyze.data?.heatmap && (
          <div className="pointer-events-none absolute inset-x-6 bottom-6 z-10 mx-auto max-w-xl">
            <Slider
              startTime={analyze.data.heatmap.start_time}
              hours={analyze.data.heatmap.hours}
              hour={hour}
              showHeatmap={showHeatmap}
              isPlaying={isPlaying}
              onHourChange={setHour}
              onToggleHeatmap={setShowHeatmap}
              onTogglePlay={() => setIsPlaying((p) => !p)}
            />
          </div>
        )}
      </main>
    </div>
  )
}
