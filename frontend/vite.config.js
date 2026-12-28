import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    // The browser only talks to Vite, so the backend needs no CORS setup.
    proxy: { '/api': process.env.API_URL ?? 'http://127.0.0.1:8000' },
    // File change events don't cross into Docker on Windows and macOS.
    watch: { usePolling: process.env.VITE_POLL === 'true' },
  },
})
