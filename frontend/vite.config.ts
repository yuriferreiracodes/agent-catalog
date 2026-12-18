import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The UI calls the backend on /api. In Docker the backend host is "backend".
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: { '/api': { target: apiTarget, changeOrigin: true } },
  },
})
