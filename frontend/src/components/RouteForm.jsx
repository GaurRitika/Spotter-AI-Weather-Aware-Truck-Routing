import { useEffect, useState } from 'react'
import {
  Autocomplete,
  Box,
  Button,
  Chip,
  CircularProgress,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material'
import RouteIcon from '@mui/icons-material/AltRoute'
import { fetchGeocode } from '../api'
import { DEMO_PRESETS } from '../constants'

function LocationInput({ label, value, onChange }) {
  const [options, setOptions] = useState([])

  useEffect(() => {
    let active = true
    const timer = setTimeout(async () => {
      if (value.trim().length < 2) {
        setOptions([])
        return
      }
      const results = await fetchGeocode(value)
      if (active) setOptions(results.map((r) => r.label))
    }, 280)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [value])

  return (
    <Autocomplete
      freeSolo
      options={options}
      inputValue={value}
      onInputChange={(_, newVal) => onChange(newVal)}
      renderInput={(params) => (
        <TextField {...params} label={label} size="small" fullWidth required />
      )}
    />
  )
}

export default function RouteForm({ onSubmit, loading }) {
  const defaultDeparture = new Date(Date.now() + 3600 * 1000)
    .toISOString()
    .slice(0, 16)

  const [origin, setOrigin] = useState('Chicago, IL')
  const [destination, setDestination] = useState('Dallas, TX')
  const [departureTime, setDepartureTime] = useState(defaultDeparture)
  const [loadWeight, setLoadWeight] = useState(42000)
  const [intervalMiles, setIntervalMiles] = useState(25)

  const handleSubmit = (e) => {
    e.preventDefault()
    onSubmit({
      origin,
      destination,
      departure_time: new Date(departureTime).toISOString(),
      load_weight: Number(loadWeight),
      interval_miles: intervalMiles,
    })
  }

  const applyPreset = (preset) => {
    setOrigin(preset.origin)
    setDestination(preset.destination)
    setLoadWeight(preset.weight)
  }

  return (
    <Box component="form" onSubmit={handleSubmit}>
      <Stack spacing={1.75}>
        <LocationInput label="Origin" value={origin} onChange={setOrigin} />
        <LocationInput label="Destination" value={destination} onChange={setDestination} />

        <Stack direction="row" spacing={1.25}>
          <TextField
            label="Departure"
            type="datetime-local"
            size="small"
            fullWidth
            value={departureTime}
            onChange={(e) => setDepartureTime(e.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
            required
          />
          <TextField
            label="Load Weight (lb)"
            type="number"
            size="small"
            fullWidth
            slotProps={{ htmlInput: { min: 0, max: 200000, step: 500 } }}
            value={loadWeight}
            onChange={(e) => setLoadWeight(e.target.value)}
            required
          />
        </Stack>

        <Box>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
            Weather Checkpoint Interval
          </Typography>
          <ToggleButtonGroup
            value={intervalMiles}
            exclusive
            size="small"
            fullWidth
            onChange={(_, val) => val && setIntervalMiles(val)}
          >
            <ToggleButton value={10}>Every 10 mi</ToggleButton>
            <ToggleButton value={25}>Every 25 mi</ToggleButton>
            <ToggleButton value={50}>Every 50 mi</ToggleButton>
          </ToggleButtonGroup>
        </Box>

        <Button
          type="submit"
          variant="contained"
          size="medium"
          disabled={loading}
          startIcon={loading ? <CircularProgress size={18} color="inherit" /> : <RouteIcon />}
          sx={{ fontWeight: 600, py: 1 }}
        >
          {loading ? 'Analyzing Routes & Weather...' : 'Analyze 3 Routes'}
        </Button>

        <Box>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
            Quick Demo Trips
          </Typography>
          <Stack direction="row" spacing={0.75} useFlexGap sx={{ flexWrap: 'wrap' }}>
            {DEMO_PRESETS.map((preset) => (
              <Chip
                key={preset.label}
                label={preset.label}
                size="small"
                variant="outlined"
                onClick={() => applyPreset(preset)}
              />
            ))}
          </Stack>
        </Box>
      </Stack>
    </Box>
  )
}
