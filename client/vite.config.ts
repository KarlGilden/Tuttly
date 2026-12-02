import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: loadEnv(mode, '.', 'TUTTLY_').TUTTLY_API_ORIGIN || 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api\//, '/'),
      },
    },
  },
}))
