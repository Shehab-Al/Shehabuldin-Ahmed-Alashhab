import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
// Dev: `npm run dev` proxies /api to the Flask server on :5000.  Build: output goes straight into backend/static.
export default defineConfig({
  plugins: [react()],
  base: './',
  server: { proxy: { '/api': 'http://localhost:5000' } },
  build: { outDir: '../backend/static', emptyOutDir: true },
})
