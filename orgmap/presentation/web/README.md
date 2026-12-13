# Cornucopia Console

Tier 1 · Presentation. React, TypeScript and d3-org-chart. The UI only calls the
HTTP API. The Node process serves the bundle, publishes its environment at
`/config.json` and proxies `/api/v1/` to one deployment.

Use Node 24 and run these commands in this directory after [starting the API](../../../docs/API.md).

```sh
npm ci
npm run build
node --env-file=test.env.example server.mjs
```

Open http://127.0.0.1:3000. Rebuild and restart after source changes.
`npm run check` runs the TypeScript compiler without writing output.

See [deployment and reviewer instructions](../../../docs/phase12.md) for production.
`src/tokens.css` defines the visual theme. The Oswald and Outfit variable fonts
are the Latin subsets distributed by Fontsource. Their SIL Open Font Licenses
are included in `public/fonts`. The Cornucopia emblem and artwork are original.
