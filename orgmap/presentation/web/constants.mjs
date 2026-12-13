export const api = '/api/v1/'
export const defaults = {
  host: '127.0.0.1',
  port: 3000,
  backend: 'http://127.0.0.1:3010',
  env: 'test',
  timeout: 120000,
}
export const types = {
  html: 'text/html; charset=utf-8',
  js: 'text/javascript',
  css: 'text/css',
  woff2: 'font/woff2',
  svg: 'image/svg+xml',
  txt: 'text/plain',
}
export const headers = {
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'Content-Security-Policy':
    "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
}

export const downloads = new Map([
  ['report', { mime: 'text/html', extension: 'html' }],
  ['graph.svg', { mime: 'image/svg+xml', extension: 'svg' }],
])
