export const RISK_COLORS = {
  Low: '#22c55e',
  Moderate: '#eab308',
  High: '#f97316',
  Severe: '#ef4444',
  'No Travel': '#9333ea',
}

export const RISK_ORDER = ['Low', 'Moderate', 'High', 'Severe', 'No Travel']

export const DEMO_PRESETS = [
  { label: 'Chicago → Dallas', origin: 'Chicago, IL', destination: 'Dallas, TX', weight: 42000 },
  { label: 'Denver → Salt Lake City', origin: 'Denver, CO', destination: 'Salt Lake City, UT', weight: 35000 },
  { label: 'Buffalo → Boston', origin: 'Buffalo, NY', destination: 'Boston, MA', weight: 45000 },
]

export function formatDuration(minutes) {
  const hrs = Math.floor(minutes / 60)
  const mins = Math.round(minutes % 60)
  return hrs > 0 ? `${hrs}h ${mins}m` : `${mins}m`
}

export function formatEta(isoString) {
  const dt = new Date(isoString)
  return dt.toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
