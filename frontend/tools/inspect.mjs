import { chromium } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
mkdirSync('test-results/preview', { recursive: true })
const browser = await chromium.launch({
  channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : 'chromium'),
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1440, height: 1040 },
  deviceScaleFactor: 1,
})
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
await page.goto('http://127.0.0.1:5173/', { waitUntil: 'networkidle' })
await page.locator('[data-track-id]').first().waitFor()
await page.screenshot({ path: 'test-results/preview/home-desktop.png', fullPage: true })
console.log(
  JSON.stringify(
    {
      title: await page.title(),
      tracks: await page.locator('[data-track-id]').count(),
      errors,
    },
    null,
    2,
  ),
)
await page.setViewportSize({ width: 390, height: 844 })
await page.waitForTimeout(350)
await page.screenshot({ path: 'test-results/preview/home-mobile.png', fullPage: true })
const width = await page.evaluate(() => ({
  viewport: innerWidth,
  scroll: document.documentElement.scrollWidth,
}))
console.log('Mobile width:', width)
await page.setViewportSize({ width: 1440, height: 1040 })
for (const [url, name, selector] of [
  ['/tracks/1', 'track', '.comment-item'],
  ['/playlists/1', 'playlist', '[data-track-id]'],
  ['/login', 'login', '.auth-card'],
]) {
  await page.goto(`http://127.0.0.1:5173${url}`, { waitUntil: 'networkidle' })
  await page.locator(selector).first().waitFor()
  await page.screenshot({ path: `test-results/preview/${name}-desktop.png`, fullPage: true })
}
await page.getByRole('button', { name: '普通用户演示', exact: true }).click()
await page.waitForURL('http://127.0.0.1:5173/')
for (const [url, name, selector] of [
  ['/me?tab=tracks', 'profile', '[data-track-id]'],
  ['/upload', 'upload', '.upload-dropzone'],
]) {
  await page.goto(`http://127.0.0.1:5173${url}`, { waitUntil: 'networkidle' })
  await page.locator(selector).first().waitFor()
  await page.screenshot({ path: `test-results/preview/${name}-desktop.png`, fullPage: true })
}
await page.goto('http://127.0.0.1:5173/login', { waitUntil: 'networkidle' })
await page.getByRole('button', { name: '管理员演示', exact: true }).click()
await page.waitForURL('http://127.0.0.1:5173/')
await page.goto('http://127.0.0.1:5173/admin/reviews', { waitUntil: 'networkidle' })
await page.locator('.admin-table tbody tr').first().waitFor()
await page.screenshot({ path: 'test-results/preview/admin-desktop.png', fullPage: true })
writeFileSync('test-results/preview/errors.json', JSON.stringify(errors))
console.log('All-page runtime errors:', errors)
await browser.close()
