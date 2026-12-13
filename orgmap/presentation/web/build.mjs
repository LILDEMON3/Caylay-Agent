import { build } from 'esbuild'
import { cp } from 'node:fs/promises'
await cp('public', 'dist', { recursive: true })
await build({
  entryPoints: ['src/main.tsx'],
  outdir: 'dist',
  bundle: true,
  minify: true,
  target: 'es2022',
  external: ['/fonts/*', '/atlas.svg'],
  define: { 'process.env.NODE_ENV': '"production"' },
})
