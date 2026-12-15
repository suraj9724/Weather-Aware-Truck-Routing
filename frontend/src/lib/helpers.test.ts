import { describe, expect, it } from 'vitest'
import { formatDuration, formatHeatmapHour } from './date'
import { RISK_META, RISK_ORDER } from './risk'

describe('date helpers', () => {
  it('formats durations into hours and minutes', () => {
    expect(formatDuration(45)).toBe('45m')
    expect(formatDuration(120)).toBe('2h')
    expect(formatDuration(145)).toBe('2h 25m')
  })

  it('adds hour offsets for heatmap display', () => {
    const out = formatHeatmapHour('2026-12-16T20:00:00Z', 3)
    expect(out.length).toBeGreaterThan(3)
  })
})

describe('risk metadata', () => {
  it('maps all five risk levels in ascending order', () => {
    expect(RISK_ORDER).toEqual(['low', 'moderate', 'high', 'severe', 'no_travel'])
    expect(RISK_META.no_travel.numeric).toBe(4)
  })
})
