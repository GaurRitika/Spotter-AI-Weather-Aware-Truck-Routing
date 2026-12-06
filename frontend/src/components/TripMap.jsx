import { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, TileLayer, Polyline, CircleMarker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'
import {
  Box,
  Chip,
  FormControlLabel,
  IconButton,
  Paper,
  Slider,
  Stack,
  Switch,
  Typography,
} from '@mui/material'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import PauseIcon from '@mui/icons-material/Pause'
import { RISK_COLORS, RISK_ORDER, formatEta } from '../constants'

function FitBounds({ routes }) {
  const map = useMap()

  useEffect(() => {
    if (!routes || routes.length === 0) return
    const allCoords = routes.flatMap((r) => r.coordinates || [])
    if (allCoords.length > 0) {
      map.fitBounds(allCoords, { padding: [40, 40] })
    }
  }, [routes, map])

  return null
}

function scoreToRgba(score, alpha) {
  const palette = [
    `rgba(34, 197, 94, ${alpha})`,   // 0: Low
    `rgba(234, 179, 8, ${alpha})`,   // 1: Moderate
    `rgba(249, 115, 22, ${alpha})`,  // 2: High
    `rgba(239, 68, 68, ${alpha})`,   // 3: Severe
    `rgba(147, 51, 234, ${alpha})`,  // 4: No Travel
  ]
  return palette[Math.min(4, Math.max(0, Math.round(score)))]
}

function HeatmapLayer({ frame, visible }) {
  const map = useMap()
  const canvasRef = useRef(null)

  useEffect(() => {
    if (!visible) {
      if (canvasRef.current) {
        canvasRef.current.remove()
        canvasRef.current = null
      }
      return
    }

    const canvas = canvasRef.current || L.DomUtil.create('canvas', 'leaflet-heatmap-layer')
    if (!canvasRef.current) {
      canvas.style.position = 'absolute'
      canvas.style.top = '0'
      canvas.style.left = '0'
      canvas.style.pointerEvents = 'none'
      canvas.style.zIndex = '400'
      map.getPanes().overlayPane.appendChild(canvas)
      canvasRef.current = canvas
    }

    const draw = () => {
      const size = map.getSize()
      const topLeft = map.containerPointToLayerPoint([0, 0])
      L.DomUtil.setPosition(canvas, topLeft)
      canvas.width = size.x
      canvas.height = size.y

      const ctx = canvas.getContext('2d')
      ctx.clearRect(0, 0, size.x, size.y)
      if (!frame?.points?.length) return

      const radius = Math.max(26, Math.min(54, map.getZoom() * 5))
      for (const [lat, lon, , riskScore] of frame.points) {
        const pt = map.latLngToContainerPoint([lat, lon])
        const grad = ctx.createRadialGradient(pt.x, pt.y, 2, pt.x, pt.y, radius)
        grad.addColorStop(0, scoreToRgba(riskScore, 0.52))
        grad.addColorStop(0.6, scoreToRgba(riskScore, 0.22))
        grad.addColorStop(1, scoreToRgba(riskScore, 0))
        ctx.fillStyle = grad
        ctx.beginPath()
        ctx.arc(pt.x, pt.y, radius, 0, Math.PI * 2)
        ctx.fill()
      }
    }

    draw()
    map.on('moveend zoomend resize', draw)
    return () => {
      map.off('moveend zoomend resize', draw)
    }
  }, [frame, visible, map])

  useEffect(() => {
    return () => {
      if (canvasRef.current) {
        canvasRef.current.remove()
        canvasRef.current = null
      }
    }
  }, [])

  return null
}

export default function TripMap({ data, selectedRouteId, onSelectRoute }) {
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [sliderHour, setSliderHour] = useState(0)
  const [playing, setPlaying] = useState(false)

  const routes = data?.routes || []
  const heatmapFrames = data?.heatmap?.frames || []
  const currentFrame = heatmapFrames[sliderHour] || null

  useEffect(() => {
    setSliderHour(0)
    setPlaying(false)
  }, [data])

  useEffect(() => {
    if (!playing || heatmapFrames.length === 0) return
    const timer = setInterval(() => {
      setSliderHour((prev) => (prev >= heatmapFrames.length - 1 ? 0 : prev + 1))
    }, 350)
    return () => clearInterval(timer)
  }, [playing, heatmapFrames.length])

  const selectedRoute = useMemo(
    () => routes.find((r) => r.id === selectedRouteId) || routes[0] || null,
    [routes, selectedRouteId]
  )

  return (
    <Box sx={{ position: 'relative', width: '100%', height: '100%', minHeight: 480 }}>
      <MapContainer
        center={[39.5, -98.35]}
        zoom={4}
        style={{ width: '100%', height: '100%' }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <FitBounds routes={routes} />
        <HeatmapLayer frame={currentFrame} visible={showHeatmap} />

        {/* Unselected routes underneath */}
        {routes
          .filter((r) => r.id !== selectedRoute?.id)
          .map((route) => (
            <Polyline
              key={route.id}
              positions={route.coordinates}
              pathOptions={{
                color: '#64748b',
                weight: 4,
                opacity: 0.55,
                dashArray: '8 6',
              }}
              eventHandlers={{
                click: () => onSelectRoute(route.id),
              }}
            />
          ))}

        {/* Selected route on top */}
        {selectedRoute && (
          <Polyline
            key={selectedRoute.id}
            positions={selectedRoute.coordinates}
            pathOptions={{
              color: selectedRoute.recommended ? '#16a34a' : '#2563eb',
              weight: 6,
              opacity: 0.9,
            }}
          />
        )}

        {/* Checkpoints for selected route */}
        {selectedRoute?.checkpoints?.map((cp) => (
          <CircleMarker
            key={`${selectedRoute.id}-cp-${cp.index}`}
            center={[cp.lat, cp.lon]}
            radius={6}
            pathOptions={{
              color: '#ffffff',
              weight: 1.5,
              fillColor: RISK_COLORS[cp.risk_level] || '#22c55e',
              fillOpacity: 0.95,
            }}
          >
            <Popup>
              <Box sx={{ minWidth: 190 }}>
                <Stack
                  direction="row"
                  sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 0.5 }}
                >
                  <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                    Mile {cp.mile_marker}
                  </Typography>
                  <Chip
                    label={cp.risk_level}
                    size="small"
                    sx={{
                      height: 20,
                      fontSize: '0.7rem',
                      fontWeight: 700,
                      color: '#fff',
                      bgcolor: RISK_COLORS[cp.risk_level],
                    }}
                  />
                </Stack>
                <Typography variant="caption" display="block" color="text.secondary" sx={{ mb: 0.75 }}>
                  ETA: {formatEta(cp.eta)}
                </Typography>
                <Typography variant="body2" sx={{ fontSize: '0.78rem' }}>
                  Wind: <b>{cp.wind_mph} mph</b> &nbsp;|&nbsp; Temp: <b>{cp.temp_f ?? '—'}°F</b>
                </Typography>
                <Typography variant="body2" sx={{ fontSize: '0.78rem' }}>
                  Rain: <b>{cp.rain_in_hr} in/hr</b> &nbsp;|&nbsp; Snow: <b>{cp.snow_in_hr} in/hr</b>
                </Typography>
                <Box sx={{ mt: 0.75 }}>
                  {cp.reasons.map((reason, idx) => (
                    <Typography
                      key={idx}
                      variant="caption"
                      display="block"
                      sx={{
                        color: cp.load_rule_triggered ? 'error.main' : 'text.secondary',
                        fontWeight: cp.load_rule_triggered ? 600 : 400,
                      }}
                    >
                      • {reason}
                    </Typography>
                  ))}
                </Box>
              </Box>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>

      {/* Top-right Risk Legend */}
      <Paper
        elevation={3}
        sx={{
          position: 'absolute',
          top: 12,
          right: 12,
          zIndex: 1000,
          px: 1.5,
          py: 1,
          borderRadius: 2,
          bgcolor: 'rgba(255,255,255,0.94)',
        }}
      >
        <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
          {RISK_ORDER.map((level) => (
            <Stack key={level} direction="row" spacing={0.5} sx={{ alignItems: 'center' }}>
              <Box
                sx={{
                  width: 10,
                  height: 10,
                  borderRadius: '50%',
                  bgcolor: RISK_COLORS[level],
                }}
              />
              <Typography variant="caption" sx={{ fontWeight: 600 }}>
                {level}
              </Typography>
            </Stack>
          ))}
        </Stack>
      </Paper>

      {/* Bottom 0-48h Weather Heatmap Slider */}
      {heatmapFrames.length > 0 && (
        <Paper
          elevation={4}
          sx={{
            position: 'absolute',
            bottom: 16,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 1000,
            width: { xs: '92%', sm: 520 },
            px: 2,
            py: 1.25,
            borderRadius: 2.5,
            bgcolor: 'rgba(255,255,255,0.95)',
          }}
        >
          <Stack
            direction="row"
            sx={{ alignItems: 'center', justifyContent: 'space-between', mb: 0.5 }}
          >
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
              <IconButton
                size="small"
                color="primary"
                onClick={() => setPlaying((p) => !p)}
                disabled={!showHeatmap}
              >
                {playing ? <PauseIcon fontSize="small" /> : <PlayArrowIcon fontSize="small" />}
              </IconButton>
              <Typography variant="caption" sx={{ fontWeight: 700 }}>
                Corridor Forecast: +{sliderHour}h
              </Typography>
              {currentFrame && (
                <Typography variant="caption" color="text.secondary">
                  ({formatEta(currentFrame.timestamp)})
                </Typography>
              )}
            </Stack>

            <FormControlLabel
              control={
                <Switch
                  size="small"
                  checked={showHeatmap}
                  onChange={(e) => setShowHeatmap(e.target.checked)}
                />
              }
              label={<Typography variant="caption">Heatmap</Typography>}
              sx={{ mr: 0 }}
            />
          </Stack>

          <Slider
            size="small"
            min={0}
            max={48}
            step={1}
            value={sliderHour}
            disabled={!showHeatmap}
            onChange={(_, val) => setSliderHour(val)}
            marks={[
              { value: 0, label: '0h' },
              { value: 12, label: '12h' },
              { value: 24, label: '24h' },
              { value: 36, label: '36h' },
              { value: 48, label: '48h' },
            ]}
          />
        </Paper>
      )}
    </Box>
  )
}
