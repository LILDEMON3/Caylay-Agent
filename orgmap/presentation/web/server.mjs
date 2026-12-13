import http from 'node:http'
import https from 'node:https'
import { readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'
import { api, defaults, downloads, headers, types } from './constants.mjs'

const env = process.env.UI_ENV ?? defaults.env
if (!['test', 'prod'].includes(env)) throw Error('UI_ENV must be test or prod')
const target = process.env.BACKEND_URL ?? (env === 'test' ? defaults.backend : '')
const backend = URL.parse(target)
if (!backend) throw Error('Configure BACKEND_URL with an absolute API server URL')
if (
  backend.username ||
  backend.password ||
  backend.search ||
  backend.hash ||
  !['http:', 'https:'].includes(backend.protocol) ||
  (env === 'prod' && backend.protocol !== 'https:')
) {
  throw Error(
    'Use a backend base URL without credentials or query parameters. Production requires HTTPS.',
  )
}
const client = backend.protocol === 'https:' ? https : http
const host = process.env.UI_HOST ?? defaults.host
const port = Number(process.env.UI_PORT ?? defaults.port)
if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error('Invalid UI_PORT')
const root = fileURLToPath(new URL('./dist/', import.meta.url))
const assets = new Map()
for (const file of readdirSync(root, { recursive: true, withFileTypes: true })) {
  const type = types[file.name.split('.').pop()]
  if (file.isFile() && type) {
    const path = join(file.parentPath, file.name)
    assets.set('/' + path.slice(root.length), { type, data: readFileSync(path) })
  }
}

function json(res, status, body) {
  res.writeHead(status, { 'Content-Type': 'application/json' })
  res.end(JSON.stringify(body))
}

function forward(req, res, url) {
  if (url.searchParams.getAll('env').some((value) => value !== env)) {
    return json(res, 403, { detail: 'Environment does not match this console' })
  }
  url.searchParams.set('env', env)
  const path = backend.pathname.replace(/\/$/, '') + url.pathname + url.search
  const route = url.pathname.slice(api.length).split('/')
  const file = req.method === 'GET' && route.length === 4 && route[1] === 'runs'
    ? downloads.get(route[3])
    : undefined
  const allowed = { accept: file?.mime ?? 'application/json' }
  for (const key of ['x-forwarded-user', 'content-type', 'idempotency-key', 'content-length']) {
    if (req.headers[key]) allowed[key] = req.headers[key]
  }
  // Stream both directions. Never forward cookies or follow upstream redirects with credentials.
  const upstream = client.request(
    backend,
    { method: req.method, path, headers: allowed },
    (response) => {
      if (response.statusCode >= 300 && response.statusCode < 400) {
        response.resume()
        return json(res, 502, { detail: 'Use the final backend URL without redirects' })
      }
      if (file && response.statusCode === 200) {
        if (response.headers['content-type']?.split(';')[0] !== file.mime) {
          response.resume()
          return json(res, 502, { detail: 'Unexpected report format' })
        }
        const revision = url.searchParams.get('snapshot_id')
        const name = revision && /^[a-f0-9-]{36}$/i.test(revision) ? 'cornucopia-' + revision : 'cornucopia'
        res.writeHead(200, {
          'Content-Type': file.mime + '; charset=utf-8',
          'Content-Disposition': 'attachment; filename="' + name + '.' + file.extension + '"',
        })
      } else {
        res.writeHead(response.statusCode, { 'Content-Type': 'application/json' })
      }
      response.on('error', () => res.destroy())
      response.pipe(res)
    },
  )
  upstream.setTimeout(defaults.timeout, () => upstream.destroy())
  upstream.on('error', () => {
    if (!res.headersSent) json(res, 502, { detail: 'Backend unavailable' })
    else res.destroy()
  })
  res.on('close', () => upstream.destroy())
  req.pipe(upstream)
}

http
  .createServer((req, res) => {
    for (const [key, value] of Object.entries(headers)) res.setHeader(key, value)
    const url = URL.parse(req.url, 'http://localhost')
    if (!url || !['GET', 'POST'].includes(req.method))
      return json(res, 400, { detail: 'Unsupported request' })
    if (url.pathname.startsWith(api)) return forward(req, res, url)
    if (url.pathname === '/config.json') return json(res, 200, { env, backend: backend.host })
    if (url.pathname === '/healthz') return json(res, 200, { status: 'ok' })
    const file = assets.get(url.pathname === '/' ? '/index.html' : url.pathname)
    if (!file) return json(res, 404, { detail: 'Not found' })
    res.writeHead(200, { 'Content-Type': file.type })
    res.end(file.data)
  })
  .listen(port, host, () => console.log('Cornucopia console listening', { env, host, port }))
