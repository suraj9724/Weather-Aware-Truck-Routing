import type { AnalyzeRequest, AnalyzeResponse, ApiError, GeocodeResult } from './types'

async function parseError(res: Response): Promise<Error> {
  try {
    const body = (await res.json()) as ApiError
    const details = body.errors ? ` (${JSON.stringify(body.errors)})` : ''
    return new Error(`${body.message || 'Request failed'}${details}`)
  } catch {
    return new Error(`Request failed with status ${res.status}`)
  }
}

export async function geocodePlaces(query: string): Promise<GeocodeResult[]> {
  const trimmed = query.trim()
  if (trimmed.length < 2) return []
  const res = await fetch(`/api/geocode?q=${encodeURIComponent(trimmed)}`)
  if (!res.ok) {
    throw await parseError(res)
  }
  const data = (await res.json()) as { results: GeocodeResult[] }
  return data.results ?? []
}

export async function analyzeTrip(payload: AnalyzeRequest): Promise<AnalyzeResponse> {
  const res = await fetch('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) {
    throw await parseError(res)
  }
  return (await res.json()) as AnalyzeResponse
}
