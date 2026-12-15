import type { RouteData } from '../api/types'
import { formatDuration, formatLocalEta } from '../lib/date'
import { RISK_META, RISK_ORDER } from '../lib/risk'

interface RouteCardProps {
  route: RouteData
  isRecommended: boolean
  isSelected: boolean
  onSelect: () => void
}

export function RouteCard({
  route,
  isRecommended,
  isSelected,
  onSelect,
}: RouteCardProps) {
  const maxRisk = RISK_META[route.summary.max_level]
  const totalMiles = Math.max(1, route.distance_miles)

  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full text-left rounded-xl border p-3.5 transition ${
        isSelected
          ? 'border-sky-400 bg-slate-800/90 ring-1 ring-sky-400/40'
          : 'border-slate-800 bg-slate-900/80 hover:border-slate-700 hover:bg-slate-900'
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-white">{route.label}</span>
          {isRecommended && (
            <span className="rounded-full bg-emerald-500/20 border border-emerald-400/40 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300">
              Best
            </span>
          )}
        </div>
        <span
          className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${maxRisk.badgeClass}`}
        >
          Max: {maxRisk.label}
        </span>
      </div>

      <div className="mt-2 grid grid-cols-3 gap-2 text-xs text-slate-300">
        <div>
          <span className="block text-[10px] uppercase text-slate-500">Duration</span>
          <span className="font-medium text-white">
            {formatDuration(route.duration_min)}
          </span>
        </div>
        <div>
          <span className="block text-[10px] uppercase text-slate-500">Distance</span>
          <span className="font-medium text-white">
            {route.distance_miles.toFixed(0)} mi
          </span>
        </div>
        <div>
          <span className="block text-[10px] uppercase text-slate-500">ETA</span>
          <span className="font-medium text-white">{formatLocalEta(route.eta)}</span>
        </div>
      </div>

      <div className="mt-2.5 flex h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
        {RISK_ORDER.map((level) => {
          const miles = route.summary.miles_by_level[level] ?? 0
          if (miles <= 0) return null
          return (
            <div
              key={level}
              className={RISK_META[level].barClass}
              style={{ width: `${(miles / totalMiles) * 100}%` }}
              title={`${RISK_META[level].label}: ${miles.toFixed(1)} mi`}
            />
          )
        })}
      </div>

      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-400">
        <span>
          No Travel:{' '}
          <strong className="text-slate-200">
            {Math.round(route.summary.miles_by_level.no_travel)} mi
          </strong>
        </span>
        <span>
          Severe:{' '}
          <strong className="text-slate-200">
            {Math.round(route.summary.miles_by_level.severe)} mi
          </strong>
        </span>
        <span>
          High:{' '}
          <strong className="text-slate-200">
            {Math.round(route.summary.miles_by_level.high)} mi
          </strong>
        </span>
        <span>
          Avg risk:{' '}
          <strong className="text-slate-200">{route.summary.avg_risk.toFixed(2)}</strong>
        </span>
      </div>
    </button>
  )
}
