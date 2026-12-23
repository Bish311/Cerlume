import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  test: {
    environment: 'jsdom',
    env: { VITE_API_BASE_URL: 'http://127.0.0.1:9' },
    css: { include: [/theme\/.*\.css/, /index\.css/] },
  },
})
