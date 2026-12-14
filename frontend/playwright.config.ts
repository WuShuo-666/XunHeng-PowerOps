import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './tests', timeout: 60000, expect: { timeout: 10000 }, workers: 1,
  use: { baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://127.0.0.1:8080', viewport: { width: 1440, height: 1000 },
    screenshot: 'only-on-failure', trace: 'retain-on-failure', video: 'on' },
  reporter: [['list'], ['html', { open: 'never' }], ['json', { outputFile: '../verification/browser-results.json' }]],
})
