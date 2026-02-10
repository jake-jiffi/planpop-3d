import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [
    ['html', { open: 'never' }],
    ['list'],
  ],
  outputDir: './tests/e2e/test-results',
  expect: {
    toHaveScreenshot: {
      maxDiffPixelRatio: 0.08,
    },
  },
  use: {
    baseURL: 'http://127.0.0.1:3000',
    screenshot: 'on',
    trace: 'on-first-retry',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  /* Do not auto-start webServer - user must run dev servers manually */
});
