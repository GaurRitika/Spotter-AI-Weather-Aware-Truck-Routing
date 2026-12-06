const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api'

export async function analyzeRoutes(payload) {
  const res = await fetch(`${API_BASE}/analyze-routes/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await res.json()
  if (!res.ok) {
    throw new Error(data.error || 'Failed to analyze routes.')
  }
  return data
}

export async function fetchGeocode(query) {
  if (!query || query.trim().length < 2) return []
  const res = await fetch(`${API_BASE}/geocode/?q=${encodeURIComponent(query.trim())}`)
  if (!res.ok) return []
  const data = await res.json()
  return data.results || []
}
