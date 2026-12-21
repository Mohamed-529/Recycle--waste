import { defineConfig } from '@playwright/test'
const base = process.env.WASTE_BROWSER_URL ?? 'http://127.0.0.1:4190'
const temporaryLocalCertificate = process.env.WASTE_TEST_LOCAL_CERTIFICATE === '1' && new URL(base).hostname === 'localhost'
export default defineConfig({
  testDir: 'tests', workers: 1, timeout: 90_000, reporter: 'list',
  use: { baseURL: base, ignoreHTTPSErrors: temporaryLocalCertificate, actionTimeout: 15000, trace: 'off', screenshot: 'off', video: 'off' },
})
