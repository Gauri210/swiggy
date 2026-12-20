import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Dev only: forward API calls to FastAPI so the frontend can use
    // same-origin "/api/..." URLs exactly like production.
    proxy: {
      '/api': process.env.BACKEND_URL || 'http://localhost:8000',
    },
  },
})
