import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: 'tests', workers: 1, timeout: 90_000, reporter: 'list',
  use: { baseURL: process.env.WASTE_BROWSER_URL ?? 'http://127.0.0.1:4190', actionTimeout: 15000, trace: 'off', screenshot: 'off', video: 'off' },
})
