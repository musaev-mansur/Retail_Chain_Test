import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Фронтенд ходит в API по относительному пути /api — Vite проксирует на backend.
// В docker compose API_PROXY_TARGET=http://backend:8000, локально — localhost.
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // Bind-mount с Windows не шлёт inotify-события — включаем опрос в контейнере.
    watch: { usePolling: process.env.VITE_USE_POLLING === 'true' },
    proxy: {
      '/api': { target: apiTarget, changeOrigin: true },
    },
  },
})
