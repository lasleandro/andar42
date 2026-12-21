/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

const projectRoot = fileURLToPath(new URL('..', import.meta.url))

export default defineConfig(({ mode }) => {
  // VITE_API_TARGET comes from the process environment or the repository .env; no other key is read.
  const env = loadEnv(mode, projectRoot, 'VITE_')
  const proxy = {
    target: env.VITE_API_TARGET || 'http://127.0.0.1:8042',
    changeOrigin: true,
  }

  return {
    plugins: [react()],
    test: { setupFiles: ['src/test/setup.ts'] },
    server: {
      port: 5142,
      strictPort: true,
      proxy: {
        '/api': proxy,
        '/health': proxy,
      },
    },
  }
})
