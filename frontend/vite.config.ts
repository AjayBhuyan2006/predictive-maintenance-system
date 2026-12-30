import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', '')
  // In development and preview, /api is forwarded to the backend, so no CORS setup is needed.
  const proxy = env.API_PROXY_TARGET ? { '/api': { target: env.API_PROXY_TARGET, changeOrigin: true } } : undefined
  // Address of this frontend; the backend needs it in PM_CORS_ORIGINS only if the proxy is not used.
  const url = new URL(env.FRONTEND_URL || 'http://localhost:5173')
  const listen = { host: url.hostname, port: Number(url.port || 5173), strictPort: true }
  return { plugins: [react(), tailwindcss()], server: { ...listen, proxy }, preview: { proxy } }
})
