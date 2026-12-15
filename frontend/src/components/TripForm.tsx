import { useEffect, useRef, useState } from 'react'
import { geocodePlaces } from '../api/client'
import type { AnalyzeRequest, GeocodeResult, LocationInput } from '../api/types'
import { defaultDepartureLocalValue, localInputToUtcIso } from '../lib/date'

interface TripFormProps {
  onSubmit: (payload: AnalyzeRequest) => void
  isLoading: boolean
}

interface LocationFieldProps {
  id: string
  label: string
  placeholder: string
  value: LocationInput | null
  onChange: (loc: LocationInput | null) => void
}

function LocationAutocomplete({
  id,
  label,
  placeholder,
  value,
  onChange,
}: LocationFieldProps) {
  const [query, setQuery] = useState(value?.label ?? '')
  const [suggestions, setSuggestions] = useState<GeocodeResult[]>([])
  const [isOpen, setIsOpen] = useState(false)
  const [lookupError, setLookupError] = useState<string | null>(null)
  const suppressNextFetch = useRef(false)

  useEffect(() => {
    setQuery(value?.label ?? '')
  }, [value])

  useEffect(() => {
    if (suppressNextFetch.current) {
      suppressNextFetch.current = false
      return
    }
    const trimmed = query.trim()
    if (trimmed.length < 2 || (value && trimmed === value.label)) {
      setSuggestions([])
      return
    }

    const handle = window.setTimeout(async () => {
      try {
        setLookupError(null)
        const results = await geocodePlaces(trimmed)
        setSuggestions(results)
        setIsOpen(results.length > 0)
      } catch (err) {
        setSuggestions([])
        setLookupError((err as Error).message)
      }
    }, 300)

    return () => window.clearTimeout(handle)
  }, [query, value])

  return (
    <div className="relative">
      <label htmlFor={id} className="block text-xs font-medium text-slate-300 mb-1">
        {label}
      </label>
      <input
        id={id}
        type="text"
        value={query}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(e) => {
          setQuery(e.target.value)
          if (value) onChange(null)
        }}
        onFocus={() => suggestions.length > 0 && setIsOpen(true)}
        onBlur={() => window.setTimeout(() => setIsOpen(false), 150)}
        className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
      />
      {value && (
        <p className="mt-1 text-[11px] text-slate-400">
          {value.lat.toFixed(2)}, {value.lng.toFixed(2)}
        </p>
      )}
      {lookupError && (
        <p className="mt-1 text-[11px] text-amber-400">{lookupError}</p>
      )}
      {isOpen && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-1 max-h-48 w-full overflow-auto rounded-lg border border-slate-700 bg-slate-900 py-1 shadow-xl">
          {suggestions.map((item) => (
            <li key={`${item.label}-${item.lat}-${item.lng}`}>
              <button
                type="button"
                onMouseDown={() => {
                  suppressNextFetch.current = true
                  setQuery(item.label)
                  setIsOpen(false)
                  setSuggestions([])
                  onChange(item)
                }}
                className="w-full px-3 py-1.5 text-left text-xs text-slate-200 hover:bg-slate-800"
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

const PRESET_TRIPS: {
  name: string
  origin: LocationInput
  destination: LocationInput
}[] = [
  {
    name: 'Chicago → Denver',
    origin: { label: 'Chicago, IL', lat: 41.88, lng: -87.63 },
    destination: { label: 'Denver, CO', lat: 39.74, lng: -104.99 },
  },
  {
    name: 'Minneapolis → Kansas City',
    origin: { label: 'Minneapolis, MN', lat: 44.98, lng: -93.27 },
    destination: { label: 'Kansas City, MO', lat: 39.1, lng: -94.58 },
  },
]

export function TripForm({ onSubmit, isLoading }: TripFormProps) {
  const [origin, setOrigin] = useState<LocationInput | null>(PRESET_TRIPS[0].origin)
  const [destination, setDestination] = useState<LocationInput | null>(
    PRESET_TRIPS[0].destination,
  )
  const [departureLocal, setDepartureLocal] = useState<string>(() =>
    defaultDepartureLocalValue(),
  )
  const [loadLbs, setLoadLbs] = useState<string>('42000')
  const [intervalValue, setIntervalValue] = useState<string>('auto')
  const [formError, setFormError] = useState<string | null>(null)

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setFormError(null)

    if (!origin || !destination) {
      setFormError('Select both an origin and destination from autocomplete or presets.')
      return
    }
    const parsedLoad = Number(loadLbs)
    if (!Number.isFinite(parsedLoad) || parsedLoad < 1 || parsedLoad > 140000) {
      setFormError('Load weight must be between 1 and 140,000 lbs.')
      return
    }

    let departureIso: string
    try {
      departureIso = localInputToUtcIso(departureLocal)
    } catch {
      setFormError('Please enter a valid departure date and time.')
      return
    }

    onSubmit({
      origin,
      destination,
      departure_time: departureIso,
      load_lbs: parsedLoad,
      interval_miles: intervalValue === 'auto' ? null : Number(intervalValue),
    })
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/90 p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white">Trip Parameters</h2>
        <div className="flex gap-1.5">
          {PRESET_TRIPS.map((preset) => (
            <button
              key={preset.name}
              type="button"
              onClick={() => {
                setOrigin(preset.origin)
                setDestination(preset.destination)
              }}
              className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300 hover:border-sky-500 hover:text-white"
            >
              {preset.name}
            </button>
          ))}
        </div>
      </div>

      <LocationAutocomplete
        id="origin-input"
        label="Origin"
        placeholder="Search city or address..."
        value={origin}
        onChange={setOrigin}
      />

      <LocationAutocomplete
        id="destination-input"
        label="Destination"
        placeholder="Search city or address..."
        value={destination}
        onChange={setDestination}
      />

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label
            htmlFor="departure-input"
            className="block text-xs font-medium text-slate-300 mb-1"
          >
            Departure (local)
          </label>
          <input
            id="departure-input"
            type="datetime-local"
            value={departureLocal}
            onChange={(e) => setDepartureLocal(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="load-input"
            className="block text-xs font-medium text-slate-300 mb-1"
          >
            Load weight (lbs)
          </label>
          <input
            id="load-input"
            type="number"
            min={1}
            max={140000}
            step="any"
            value={loadLbs}
            onChange={(e) => setLoadLbs(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
        </div>
      </div>

      <div>
        <label
          htmlFor="interval-select"
          className="block text-xs font-medium text-slate-300 mb-1"
        >
          Checkpoint spacing
        </label>
        <select
          id="interval-select"
          value={intervalValue}
          onChange={(e) => setIntervalValue(e.target.value)}
          className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
        >
          <option value="auto">Auto (10 / 25 / 50 mi by route length)</option>
          <option value="10">Every 10 miles</option>
          <option value="25">Every 25 miles</option>
          <option value="50">Every 50 miles</option>
        </select>
      </div>

      {formError && (
        <p className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {formError}
        </p>
      )}

      <button
        type="submit"
        disabled={isLoading}
        className="w-full rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isLoading ? 'Analyzing Weather & Routes...' : 'Analyze Routes'}
      </button>
    </form>
  )
}
