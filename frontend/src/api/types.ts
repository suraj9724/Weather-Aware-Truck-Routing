export type RiskLevel = 'low' | 'moderate' | 'high' | 'severe' | 'no_travel'

export interface LocationInput {
  label: string
  lat: number
  lng: number
}

export interface AnalyzeRequest {
  origin: LocationInput
  destination: LocationInput
  departure_time: string
  load_lbs: number
  interval_miles: number | null
}

export interface CheckpointWeather {
  wind_mph: number | null
  rain_in_hr: number | null
  snow_in_hr: number | null
  forecast_hour: string | null
  available: boolean
}

export interface CheckpointRisk {
  wind: RiskLevel
  rain: RiskLevel
  snow: RiskLevel
  final: RiskLevel
  reasons: string[]
}

export interface Checkpoint {
  index: number
  mile: number
  lat: number
  lng: number
  eta: string
  weather: CheckpointWeather
  risk: CheckpointRisk
}

export interface RouteSummary {
  miles_by_level: Record<RiskLevel, number>
  avg_risk: number
  max_level: RiskLevel
}

export interface RouteData {
  id: string
  label: string
  distance_miles: number
  duration_min: number
  eta: string
  geometry: {
    type: 'LineString'
    coordinates: [number, number][]
  }
  summary: RouteSummary
  checkpoints: Checkpoint[]
}

export interface HeatmapPoint {
  lat: number
  lng: number
  route_ids?: string[]
  risk: number[]
}

export interface HeatmapData {
  start_time: string
  hours: number
  points: HeatmapPoint[]
}

export interface AnalyzeMeta {
  interval_miles: number
  weather_source: string
  generated_at: string
  route_count?: number
  fewer_than_3_routes?: boolean
}

export interface AnalyzeResponse {
  meta: AnalyzeMeta
  recommended_route_id: string
  recommendation_reason: string
  routes: RouteData[]
  heatmap: HeatmapData
}

export interface GeocodeResult {
  label: string
  lat: number
  lng: number
}

export interface ApiError {
  code: string
  message: string
  errors?: Record<string, unknown>
}
