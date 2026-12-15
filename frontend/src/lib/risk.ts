import type { RiskLevel } from '../api/types'

export const RISK_ORDER: RiskLevel[] = ['low', 'moderate', 'high', 'severe', 'no_travel']

export const RISK_META: Record<
  RiskLevel,
  {
    label: string
    color: string
    badgeClass: string
    barClass: string
    numeric: number
  }
> = {
  low: {
    label: 'Low',
    color: '#22c55e',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    barClass: 'bg-emerald-500',
    numeric: 0,
  },
  moderate: {
    label: 'Moderate',
    color: '#eab308',
    badgeClass: 'bg-yellow-500/15 text-yellow-300 border-yellow-500/30',
    barClass: 'bg-yellow-500',
    numeric: 1,
  },
  high: {
    label: 'High',
    color: '#f97316',
    badgeClass: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
    barClass: 'bg-orange-500',
    numeric: 2,
  },
  severe: {
    label: 'Severe',
    color: '#ef4444',
    badgeClass: 'bg-red-500/15 text-red-300 border-red-500/30',
    barClass: 'bg-red-500',
    numeric: 3,
  },
  no_travel: {
    label: 'No Travel',
    color: '#991b1b',
    badgeClass: 'bg-rose-900/40 text-rose-200 border-rose-500/50',
    barClass: 'bg-rose-800',
    numeric: 4,
  },
}
