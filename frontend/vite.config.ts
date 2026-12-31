import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

function parsePort(value: string | undefined, fallback: number): number {
  if (!value) return fallback
  const port = Number(value)
  return Number.isInteger(port) && port >= 1 && port <= 65535 ? port : fallback
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '..', '')
  const appHost = env.APP_HOST || '127.0.0.1'
  const appPort = parsePort(env.APP_PORT, 8000)
  const proxyHost = appHost === '0.0.0.0' || appHost === '::' ? '127.0.0.1' : appHost

  const apiTarget = env.VITE_API_PROXY_TARGET || `http://${proxyHost}:${appPort}`

  // When launched via scripts/start.py (unified APP_PORT mode), FRONTEND_PORT is set to APP_PORT.
  // When running standalone `npm run dev` manually against a separate backend on APP_PORT,
  // fall back to 5173 unless FRONTEND_PORT or VITE_API_PROXY_TARGET is explicitly provided.
  const devPort = parsePort(
    env.FRONTEND_PORT,
    env.VITE_API_PROXY_TARGET ? appPort : 5173,
  )

  const proxyOptions = {
    target: apiTarget,
    changeOrigin: true,
    ws: true,
    xfwd: true,
  }

  return {
    envDir: '..',
    plugins: [react()],
    server: {
      host: appHost,
      port: devPort,
      strictPort: true,
      allowedHosts: true,
      proxy: {
        '/api': proxyOptions,
        '/docs': proxyOptions,
        '/redoc': proxyOptions,
        '/openapi.json': proxyOptions,
      },
    },
  }
})
