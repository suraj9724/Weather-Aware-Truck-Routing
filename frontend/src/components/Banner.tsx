import type { AnalyzeMeta } from '../api/types'

interface BannerProps {
  reason: string
  meta: AnalyzeMeta
}

export function Banner({ reason, meta }: BannerProps) {
  const isWarning = reason.toLowerCase().includes('warning:')

  return (
    <div
      className={`rounded-xl border p-3.5 ${
        isWarning
          ? 'border-rose-500/50 bg-rose-950/40 text-rose-100'
          : 'border-emerald-500/40 bg-emerald-950/30 text-emerald-100'
      }`}
    >
      <div className="flex items-center justify-between gap-2 text-[11px] uppercase tracking-wider opacity-80">
        <span>{isWarning ? 'Travel Warning' : 'Recommended Route'}</span>
        <span>
          {meta.interval_miles} mi spacing · {meta.weather_source}
        </span>
      </div>
      <p className="mt-1.5 text-sm font-medium leading-snug">{reason}</p>
      {meta.fewer_than_3_routes && (
        <p className="mt-1.5 text-xs text-amber-300/90">
          Note: Routing API returned {meta.route_count ?? 'fewer than 3'} route
          options for this corridor.
        </p>
      )}
    </div>
  )
}
