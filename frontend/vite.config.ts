import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Send /api/... requests to Spring Boot during development
    proxy: { '/api': 'http://localhost:8080' },
  },
  test: {
    globals: true,
    // Keep the long React/Tiptap flows reliable on slower team laptops.
    testTimeout: 15000,
    maxWorkers: 4,
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html', 'json-summary'],
      // Explicitly count even production files which no test imports.
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        '**/*.test.{ts,tsx}',
        '**/*.d.ts',
        'src/test/**',
        'eslint.config.*',
        'vite.config.ts',
      ],
    },
  },
})
