import { formatHeatmapHour } from '../lib/date'
import { RISK_META, RISK_ORDER } from '../lib/risk'

interface SliderProps {
  startTime: string
  hours: number
  hour: number
  showHeatmap: boolean
  isPlaying: boolean
  onHourChange: (hour: number) => void
  onToggleHeatmap: (show: boolean) => void
  onTogglePlay: () => void
}

export function Slider({
  startTime,
  hours,
  hour,
  showHeatmap,
  isPlaying,
  onHourChange,
  onToggleHeatmap,
  onTogglePlay,
}: SliderProps) {
  const maxHour = Math.max(0, hours - 1)

  return (
    <div className="pointer-events-auto rounded-xl border border-slate-700/80 bg-slate-950/90 px-4 py-3 shadow-2xl backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-200">
            <input
              type="checkbox"
              checked={showHeatmap}
              onChange={(e) => onToggleHeatmap(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-600 bg-slate-900 accent-sky-500"
            />
            Weather Heatmap
          </label>

          <button
            type="button"
            onClick={onTogglePlay}
            disabled={!showHeatmap}
            className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-medium text-slate-100 hover:border-sky-500 disabled:opacity-40"
          >
            {isPlaying ? 'Pause' : 'Play'}
          </button>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-sky-300">
            +{hour}h
          </span>
          <span className="font-semibold text-white">
            {formatHeatmapHour(startTime, hour)}
          </span>
        </div>
      </div>

      <div className="mt-2.5 flex items-center gap-3">
        <span className="text-[10px] text-slate-400">0h</span>
        <input
          type="range"
          min={0}
          max={maxHour}
          step={1}
          value={hour}
          disabled={!showHeatmap}
          onChange={(e) => onHourChange(Number(e.target.value))}
          aria-label="Forecast hour offset"
          className="h-1.5 flex-1 cursor-pointer appearance-none rounded-lg bg-slate-800 accent-sky-400 disabled:opacity-40"
        />
        <span className="text-[10px] text-slate-400">{maxHour}h</span>
      </div>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-400">
        <span>Corridor risk forecast (local time)</span>
        <div className="flex items-center gap-2.5">
          {RISK_ORDER.map((level) => (
            <span key={level} className="inline-flex items-center gap-1">
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ backgroundColor: RISK_META[level].color }}
              />
              {RISK_META[level].label}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
