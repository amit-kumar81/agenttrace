import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// "npm run dev" serves only the website, so it passes API requests on to the
// backend. In the finished app the backend serves the website itself.
const backend = 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/project': backend, // also matches /projects
      '/runs': backend,
      '/rules': backend,
      '/tests': backend,
    },
  },
})
