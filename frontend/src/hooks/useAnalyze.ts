import { useMutation } from '@tanstack/react-query'
import { analyzeTrip } from '../api/client'
import type { AnalyzeRequest, AnalyzeResponse } from '../api/types'

export function useAnalyze() {
  return useMutation<AnalyzeResponse, Error, AnalyzeRequest>({
    mutationFn: analyzeTrip,
  })
}
