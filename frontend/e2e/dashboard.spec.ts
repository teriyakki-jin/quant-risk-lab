import { expect, test } from '@playwright/test'

test('runs portfolio risk analysis and captures the audited dashboard', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByText('INSTITUTIONAL RISK WORKBENCH')).toBeVisible()
  await expect(page.getByText('TOTAL WEIGHT')).toBeVisible()
  await page.getByRole('button', { name: 'Run risk analysis' }).click()

  await expect(page.getByText('AUDIT PASS')).toBeVisible({ timeout: 75_000 })
  await expect(page.getByText('Risk contribution')).toBeVisible()
  await page.waitForTimeout(1_500)
  await page.screenshot({
    path: '../docs/images/quant-risk-lab-dashboard.png',
    fullPage: true,
  })
})
