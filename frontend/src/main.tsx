import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

// react-leaflet's MapContainer doesn't tolerate StrictMode's dev-time
// double-mount (it throws "Invalid LatLng object" on the second mount), so
// StrictMode is intentionally left off here.
createRoot(document.getElementById('root')!).render(<App />)
