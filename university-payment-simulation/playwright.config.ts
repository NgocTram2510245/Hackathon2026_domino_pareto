import { defineConfig } from '@playwright/test'
import hosts from './src/data/hosts.json' with { type: 'json' }

const resolverRules = Object.values(hosts).map((host) => `MAP ${host} 127.0.0.1`).join(', ')
const port = 5174
export default defineConfig({
  testDir: './tests',
  reporter: 'list',
  workers: 2,
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    launchOptions: { args: [`--host-resolver-rules=${resolverRules}`, '--no-proxy-server'] },
    channel: process.env.DEMO_BROWSER || undefined,
  },
  webServer: {
    command: `npm run dev -- --port ${port}`,
    url: `http://127.0.0.1:${port}`,
    reuseExistingServer: false,
  },
})
