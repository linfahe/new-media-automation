import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

function resolveFrontendPort(origin?: string): number {
  if (!origin) return 5173
  try {
    const parsed = new URL(origin)
    return parsed.port ? Number(parsed.port) : 5173
  } catch {
    return 5173
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '..', '')
  const apiHost = env.APP_HOST === '0.0.0.0' ? '127.0.0.1' : env.APP_HOST || '127.0.0.1'
  const apiPort = env.APP_PORT || '8000'
  const apiTarget = env.VITE_API_PROXY_TARGET || `http://${apiHost}:${apiPort}`
  const frontendPort = Number(env.FRONTEND_PORT) || resolveFrontendPort(env.FRONTEND_ORIGIN)

  return {
    plugins: [react()],
    server: {
      port: frontendPort,
      proxy: {
        '/api': apiTarget,
      },
    },
  }
})
