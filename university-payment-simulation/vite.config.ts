import type { IncomingMessage, ServerResponse } from 'node:http'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import hosts from './src/data/hosts.json' with { type: 'json' }

const localServer = {
  host: '127.0.0.1',
  port: 5173,
  strictPort: true,
  allowedHosts: Object.values(hosts),
  headers: { 'X-Robots-Tag': 'noindex, nofollow, noarchive' },
}

const localHosts = new Set(['127.0.0.1', 'localhost', ...localServer.allowedHosts])

function restrictHost(request: IncomingMessage, response: ServerResponse, next: () => void) {
  const host = /^([a-z0-9.-]+)(?::[0-9]+)?$/i.exec(request.headers.host ?? '')?.[1].toLowerCase()
  if (host && localHosts.has(host)) {
    next()
    return
  }
  response.writeHead(403, localServer.headers).end('Hostname is outside the local simulation allowlist.')
}

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'local-simulation-hosts',
      configureServer(server) { server.middlewares.use(restrictHost) },
      configurePreviewServer(server) { server.middlewares.use(restrictHost) },
    },
  ],
  server: localServer,
  preview: localServer,
})
