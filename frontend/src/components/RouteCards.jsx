import { Box, Card, CardActionArea, CardContent, Chip, Stack, Tooltip, Typography } from '@mui/material'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import WarningAmberIcon from '@mui/icons-material/WarningAmber'
import { RISK_COLORS, formatDuration } from '../constants'

function RiskBar({ summary }) {
  const total = summary.distance_miles || 1
  const segments = [
    { key: 'Low', miles: summary.low_miles },
    { key: 'Moderate', miles: summary.moderate_miles },
    { key: 'High', miles: summary.high_miles },
    { key: 'Severe', miles: summary.severe_miles },
    { key: 'No Travel', miles: summary.no_travel_miles },
  ].filter((s) => s.miles > 0)

  return (
    <Box
      sx={{
        display: 'flex',
        height: 7,
        borderRadius: 4,
        overflow: 'hidden',
        bgcolor: 'grey.200',
        mt: 1,
      }}
    >
      {segments.map((seg) => (
        <Tooltip key={seg.key} title={`${seg.key}: ${seg.miles} mi`} arrow>
          <Box
            sx={{
              width: `${(seg.miles / total) * 100}%`,
              bgcolor: RISK_COLORS[seg.key],
            }}
          />
        </Tooltip>
      ))}
    </Box>
  )
}

export default function RouteCards({ routes, selectedRouteId, onSelectRoute }) {
  if (!routes || routes.length === 0) return null

  return (
    <Stack spacing={1.25}>
      <Typography variant="subtitle2" color="text.secondary" sx={{ fontWeight: 600 }}>
        Route Options (Ranked by Safety & Time)
      </Typography>
      {routes.map((route) => {
        const s = route.summary
        const isSelected = route.id === selectedRouteId
        const hasNoTravel = s.no_travel_miles > 0

        return (
          <Card
            key={route.id}
            variant="outlined"
            sx={{
              borderWidth: isSelected ? 2 : 1,
              borderColor: isSelected ? 'primary.main' : 'divider',
              bgcolor: isSelected ? 'rgba(25, 118, 210, 0.04)' : 'background.paper',
              transition: 'border-color 0.15s ease',
            }}
          >
            <CardActionArea onClick={() => onSelectRoute(route.id)}>
              <CardContent sx={{ p: 1.5, '&:last-child': { pb: 1.5 } }}>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
                  <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
                    <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
                      #{route.rank} {route.name}
                    </Typography>
                    {route.recommended && (
                      <Chip
                        icon={<CheckCircleIcon />}
                        label="Recommended"
                        size="small"
                        color="success"
                        sx={{ height: 22, fontSize: '0.7rem', fontWeight: 600 }}
                      />
                    )}
                    {hasNoTravel && (
                      <Chip
                        icon={<WarningAmberIcon />}
                        label="No Travel"
                        size="small"
                        color="secondary"
                        sx={{ height: 22, fontSize: '0.7rem', fontWeight: 600 }}
                      />
                    )}
                  </Stack>
                  <Typography variant="body2" sx={{ fontWeight: 700 }}>
                    {formatDuration(s.duration_minutes)}
                  </Typography>
                </Stack>

                <Stack direction="row" spacing={1.5} sx={{ mt: 0.75, flexWrap: 'wrap' }}>
                  <Typography variant="caption" color="text.secondary">
                    <b>{s.distance_miles}</b> mi
                  </Typography>
                  <Typography
                    variant="caption"
                    sx={{ color: s.severe_miles > 0 ? RISK_COLORS.Severe : 'text.secondary' }}
                  >
                    Severe: <b>{s.severe_miles}</b> mi
                  </Typography>
                  <Typography
                    variant="caption"
                    sx={{ color: s.high_miles > 0 ? RISK_COLORS.High : 'text.secondary' }}
                  >
                    High: <b>{s.high_miles}</b> mi
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    Avg Risk: <b>{s.avg_risk.toFixed(2)}</b>
                  </Typography>
                </Stack>

                <RiskBar summary={s} />
              </CardContent>
            </CardActionArea>
          </Card>
        )
      })}
    </Stack>
  )
}
