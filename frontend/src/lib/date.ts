import { addHours, format } from 'date-fns'

export function formatLocalEta(isoUtc: string): string {
  const date = new Date(isoUtc)
  if (Number.isNaN(date.getTime())) return isoUtc
  return format(date, 'EEE h:mm a')
}

export function formatHeatmapHour(startIsoUtc: string, hourOffset: number): string {
  const base = new Date(startIsoUtc)
  if (Number.isNaN(base.getTime())) return `+${hourOffset}h`
  return format(addHours(base, hourOffset), 'EEE h:mm a')
}

export function formatDuration(minutes: number): string {
  const rounded = Math.max(0, Math.round(minutes))
  const h = Math.floor(rounded / 60)
  const m = rounded % 60
  if (h === 0) return `${m}m`
  if (m === 0) return `${h}h`
  return `${h}h ${m}m`
}

export function toDateTimeLocalValue(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

export function defaultDepartureLocalValue(): string {
  const d = new Date(Date.now() + 60 * 60 * 1000)
  d.setMinutes(0, 0, 0)
  return toDateTimeLocalValue(d)
}

export function localInputToUtcIso(localValue: string): string {
  const parsed = new Date(localValue)
  if (Number.isNaN(parsed.getTime())) {
    throw new Error('Invalid departure date/time')
  }
  return parsed.toISOString()
}
