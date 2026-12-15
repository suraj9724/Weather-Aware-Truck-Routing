import { useCallback, useEffect, useRef, useState } from 'react'

export function useHeatmapHour(totalHours: number) {
  const [hour, setHourState] = useState(0)
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [isPlaying, setIsPlaying] = useState(false)
  const rafRef = useRef<number | null>(null)
  const pendingHourRef = useRef<number | null>(null)

  const maxHour = Math.max(0, totalHours - 1)

  const setHour = useCallback(
    (nextHour: number) => {
      const clamped = Math.max(0, Math.min(maxHour, nextHour))
      pendingHourRef.current = clamped
      if (rafRef.current !== null) return
      rafRef.current = window.requestAnimationFrame(() => {
        rafRef.current = null
        if (pendingHourRef.current !== null) {
          setHourState(pendingHourRef.current)
        }
      })
    },
    [maxHour],
  )

  const reset = useCallback(() => {
    setIsPlaying(false)
    setHourState(0)
  }, [])

  useEffect(() => {
    if (!isPlaying || maxHour <= 0) return
    const timer = window.setInterval(() => {
      setHourState((prev) => (prev >= maxHour ? 0 : prev + 1))
    }, 450)
    return () => window.clearInterval(timer)
  }, [isPlaying, maxHour])

  useEffect(() => {
    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current)
      }
    }
  }, [])

  return {
    hour,
    setHour,
    showHeatmap,
    setShowHeatmap,
    isPlaying,
    setIsPlaying,
    reset,
  }
}
