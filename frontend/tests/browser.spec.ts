import { expect, test, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const auth = (role: string) => {
  const value = process.env['WASTE_BROWSER_' + role.toUpperCase()]
  if (!value) throw new Error('Run the combined gate to provision browser test credentials.')
  return value
}
const required = (name: string) => {
  const value = process.env[name]
  if (!value) throw new Error('Missing browser fixture ' + name)
  return value
}
const nav = (page: Page, label: string) => page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: label })
async function signIn(page: Page, role: string) {
  if (await page.getByRole('button', { name: /Sign out/ }).count()) await page.getByRole('button', { name: /Sign out/ }).click()
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByLabel('Access token').fill(auth(role))
  await page.getByRole('button', { name: 'Connect' }).click()
  await expect(page.getByRole('dialog')).not.toBeVisible()
}
async function selectSite(page: Page) {
  await nav(page, 'Recovery').click()
  await page.getByRole('button', { name: /^Site / }).first().click()
}
async function transition(page: Page, state: string, assign = false) {
  await page.getByRole('combobox', { name: 'Next status', exact: true }).selectOption(state)
  if (assign) {
    await page.getByRole('combobox', { name: 'Collector', exact: true }).selectOption('collector')
    await page.getByRole('combobox', { name: 'Recycler facility', exact: true }).selectOption('recycler')
  }
  await page.getByLabel('Reason', { exact: true }).fill('Browser verification')
  await page.getByRole('button', { name: 'Save status' }).click()
  await expect(page.getByText('Update saved.')).toBeVisible()
  await expect(page.getByRole('heading', { name: /^Site / }).locator('..')).toContainText(state.toLowerCase().replaceAll('_', ' '))
}
function nearNow() {
  const now = new Date(Date.now() + 45_000)
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 19)
}
async function a11y(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  expect(results.violations).toEqual([])
}

test('mobile, keyboard, real missing-data and browser security', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const external: string[] = []
  const origin = new URL(required('WASTE_BROWSER_URL')).origin
  page.on('request', request => { if (request.url().startsWith('http') && new URL(request.url()).origin !== origin) external.push(request.url()) })
  const response = await page.goto('/')
  expect(response?.headers()['content-security-policy']).toContain("frame-ancestors 'none'")
  expect(response?.headers()['x-content-type-options']).toBe('nosniff')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('main')).toBeFocused()
  await a11y(page)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await a11y(page)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).not.toBeVisible()
  await signIn(page, 'verifier')
  await nav(page, 'Impact').click()
  await page.getByRole('button', { name: 'Load summary' }).click()
  await expect(page.getByText('No verified receipts in this date range.')).toBeVisible()
  await a11y(page)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
  expect(external).toEqual([])
  await page.getByRole('button', { name: /Sign out/ }).click()
  const unauthorized = await page.request.get('/api/session')
  expect(unauthorized.status()).toBe(401)
})

test('all five roles complete a real report-to-impact lifecycle', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveTitle(/ReclaimLoop/)
  await page.screenshot({ path: 'test-results/reclaimloop-overview.png' })
  await signIn(page, 'reporter')
  await nav(page, 'Report waste').click()
  await page.getByLabel('Waste image').setInputFiles({ name: 'plain.txt', mimeType: 'text/plain', buffer: Buffer.from('bad') })
  await expect(page.getByRole('alert')).toContainText('JPEG')
  await page.getByLabel('Waste image').setInputFiles(required('WASTE_BROWSER_PHOTO'))
  await page.getByLabel('Locality ID').fill('test-area')
  await page.getByRole('button', { name: 'Analyze image' }).click()
  await expect(page.getByText('Recyclability undetermined')).toBeVisible()
  await expect(page.getByText(/litter · [0-9]+% model confidence/).first()).toBeVisible()
  await a11y(page)
  await page.getByLabel('Longitude').fill('0.00001')
  await page.getByLabel('Latitude').fill('0.00001')
  await page.getByLabel('Accuracy (m)').fill('5')
  await page.getByRole('checkbox', { name: /consent/i }).check()
  await page.getByRole('button', { name: 'Submit report' }).click()
  await expect(page.getByText('Report saved')).toBeVisible()
  await page.getByRole('button', { name: 'Submit report' }).click()
  await expect(page.getByText('Report saved')).toBeVisible()

  await nav(page, 'Hotspots').click()
  await page.getByLabel('Longitude').fill('0')
  await page.getByLabel('Latitude').fill('0')
  await page.getByRole('button', { name: 'Search hotspots' }).click()
  await expect(page.getByText('1 sites found')).toBeVisible()
  await expect(page.getByRole('button', { name: /^Site / })).toBeVisible()
  await a11y(page)
  const rows = await page.request.get('/api/work-queue', { headers: { Authorization: 'Bearer ' + auth('reporter') } })
  const [{ site_id: site }] = await rows.json() as { site_id: string }[]
  expect((await page.request.get('/api/sites/' + site + '/assignment', { headers: { Authorization: 'Bearer ' + auth('reporter') } })).status()).toBe(404)

  await signIn(page, 'dispatcher')
  await selectSite(page)
  await transition(page, 'TRIAGED')
  const stale = await page.request.patch('/api/sites/' + site + '/status', {
    headers: { Authorization: 'Bearer ' + auth('dispatcher'), 'Idempotency-Key': 'stale-attempt' },
    data: { revision: 0, status: 'ASSIGNED', collector_id: 'collector', facility_id: 'recycler', reason: 'Verify stale race' },
  })
  expect(stale.status()).toBe(409)
  await transition(page, 'ASSIGNED', true)

  await signIn(page, 'collector')
  await selectSite(page)
  for (const state of ['ACCEPTED', 'IN_TRANSIT', 'COLLECTED', 'DELIVERED']) await transition(page, state)
  await page.getByLabel('After photo').setInputFiles(required('WASTE_BROWSER_AFTER'))
  await page.getByLabel('Accuracy (m)').fill('5')
  await page.getByLabel('Capture time').fill(nearNow())
  await page.getByRole('checkbox', { name: /consent/i }).check()
  await page.getByRole('button', { name: 'Send cleanup evidence' }).click()
  await expect(page.getByText('Update saved.')).toBeVisible()

  await signIn(page, 'verifier')
  await selectSite(page)
  await page.getByRole('button', { name: 'Load before and after photos' }).click()
  await expect(page.getByRole('img', { name: /After cleanup/ })).toBeVisible()
  await page.getByRole('combobox', { name: 'Decision', exact: true }).selectOption('approve')
  await page.getByRole('checkbox', { name: 'Same scene confirmed' }).check()
  await page.getByRole('checkbox', { name: 'Reduced waste confirmed' }).check()
  await page.getByLabel('Review reason').fill('Consented test evidence')
  await page.getByRole('button', { name: 'Record review' }).click()
  await expect(page.getByText('approved', { exact: true })).toBeVisible()

  await signIn(page, 'recycler')
  await selectSite(page)
  await page.getByLabel('Facility receipt ID').fill('browser-fixture')
  await page.getByLabel('Source receipt file (SHA-256 only)').setInputFiles({ name: 'demo-receipt.txt', mimeType: 'text/plain', buffer: Buffer.from('Demo weighing fixture') })
  for (const [label, amount] of [['Gross kg','12.3'], ['Tare kg','2.1'], ['Net kg','10.2']]) await page.getByLabel(label).fill(amount)
  await page.getByLabel('Weighing time').fill(nearNow())
  await page.getByRole('combobox', { name: 'Dataset', exact: true }).selectOption('demo')
  await page.getByRole('checkbox', { name: /facility accepted/i }).check()
  await page.getByRole('button', { name: 'Submit receipt' }).click()
  await expect(page.getByText('Update saved.')).toBeVisible()
  const duplicate = await page.request.post('/api/sites/' + site + '/receipts', {
    headers: { Authorization: 'Bearer ' + auth('recycler'), 'Idempotency-Key': 'duplicate-demo-receipt' },
    data: { revision: 9, external_id: 'browser-fixture', evidence_sha256: 'a'.repeat(64), measured_at: new Date().toISOString(),
      material: 'plastic', gross_kg: '12.3', tare_kg: '2.1', net_kg: '10.2', acknowledgement: true, dataset: 'demo' },
  })
  expect(duplicate.status()).toBe(409)

  await signIn(page, 'verifier')
  await selectSite(page)
  await page.getByRole('combobox', { name: 'Decision', exact: true }).selectOption('approve')
  await page.getByLabel('Review reason').fill('Checked demo facility receipt')
  await page.getByRole('button', { name: 'Record review' }).click()
  const closeForm = page.locator('form').filter({ has: page.getByRole('heading', { name: 'Close recovery' }) })
  await expect(closeForm).toBeVisible()
  await closeForm.getByLabel('Review reason').fill('Close browser fixture')
  await closeForm.getByRole('button', { name: 'Close recovery' }).click()
  await expect(page.getByRole('heading', { name: /^Site / }).locator('..').getByText('verified', { exact: true })).toBeVisible()
  await nav(page, 'Impact').click()
  await page.getByRole('combobox', { name: 'Dataset', exact: true }).selectOption('demo')
  await page.getByLabel('End date').fill(new Date(Date.now() + 86400000).toISOString().slice(0, 10))
  await page.getByRole('button', { name: 'Load summary' }).click()
  await expect(page.getByText('10.2 kg', { exact: true })).toBeVisible()
  await expect(page.getByText('Demo dataset · Test receipts')).toBeVisible()
  await a11y(page)
})
