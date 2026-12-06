import { useState } from 'react'
import {
  Alert,
  AppBar,
  Box,
  CssBaseline,
  Divider,
  Paper,
  Stack,
  ThemeProvider,
  Toolbar,
  Typography,
  createTheme,
} from '@mui/material'
import LocalShippingIcon from '@mui/icons-material/LocalShipping'
import { analyzeRoutes } from './api'
import RouteForm from './components/RouteForm'
import RouteCards from './components/RouteCards'
import TripMap from './components/TripMap'

const theme = createTheme({
  palette: {
    primary: { main: '#1565c0' },
    background: { default: '#f4f6f8' },
  },
  typography: {
    fontFamily: '"Inter", "Roboto", "Helvetica", "Arial", sans-serif',
  },
})

export default function App() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [data, setData] = useState(null)
  const [selectedRouteId, setSelectedRouteId] = useState(null)

  const handleAnalyze = async (payload) => {
    setLoading(true)
    setError('')
    try {
      const result = await analyzeRoutes(payload)
      setData(result)
      const best = result.routes?.find((r) => r.recommended) || result.routes?.[0]
      setSelectedRouteId(best ? best.id : null)
    } catch (err) {
      setError(err.message || 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
        <AppBar position="static" elevation={1} sx={{ bgcolor: '#0f172a' }}>
          <Toolbar variant="dense" sx={{ gap: 1.25 }}>
            <LocalShippingIcon fontSize="small" color="primary" />
            <Typography variant="subtitle1" sx={{ fontWeight: 700, letterSpacing: 0.2 }}>
              Spotter AI — Weather-Aware Truck Routing
            </Typography>
          </Toolbar>
        </AppBar>

        <Box
          sx={{
            flex: 1,
            display: 'flex',
            flexDirection: { xs: 'column', md: 'row' },
            overflow: { xs: 'auto', md: 'hidden' },
          }}
        >
          {/* Left Panel: Inputs & Route Summaries */}
          <Paper
            square
            elevation={2}
            sx={{
              width: { xs: '100%', md: 390 },
              flexShrink: 0,
              overflowY: 'auto',
              p: 2,
              zIndex: 2,
            }}
          >
            <Stack spacing={2}>
              <RouteForm onSubmit={handleAnalyze} loading={loading} />

              {error && <Alert severity="error">{error}</Alert>}

              {data && (
                <>
                  <Divider />
                  <RouteCards
                    routes={data.routes}
                    selectedRouteId={selectedRouteId}
                    onSelectRoute={setSelectedRouteId}
                  />
                </>
              )}
            </Stack>
          </Paper>

          {/* Right Panel: Interactive Map + 0-48h Heatmap Slider */}
          <Box sx={{ flex: 1, position: 'relative', minHeight: { xs: 480, md: 'auto' } }}>
            <TripMap
              data={data}
              selectedRouteId={selectedRouteId}
              onSelectRoute={setSelectedRouteId}
            />
          </Box>
        </Box>
      </Box>
    </ThemeProvider>
  )
}
