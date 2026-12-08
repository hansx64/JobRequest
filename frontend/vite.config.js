import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Same-origin in dev, like Nginx in production: no CORS needed. Keep the browser's Host header
  // (changeOrigin: false) or Django's CSRF Origin check rejects every POST.
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false } } },
})
