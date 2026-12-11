# VibeKGL

VibeKGL is a local discovery and smart tourism experience for Kigali, Rwanda.
It connects visitors with local hosts, artisans, food experiences, nature guides,
and neighborhood stories.

## Mockup branch

The `mockup` branch contains the interactive React and MapLibre prototype. It includes:

- Category and price discovery
- Map/list split view
- Synthetic local host profiles
- Host detail drawer
- Sandbox visit references
- Locally saved places

Demo listings, ratings, reviews, prices, host names, and photos are fixtures.
Map pins represent approximate public places, not host addresses.

## Run the site locally

The site reads places from the VibeKGL API (`server/`) and books through it.

```sh
cp .env.example .env.local   # set VITE_API_URL and VITE_MAPBOX_TOKEN
npm install
npm run dev
```

The API must list this site's origin (for example `http://localhost:5173`) in
`VIBEKGL_SITE_ORIGINS`. Photos come from links hosts publish; a place without
one shows its category icon. Pins are public meeting points, not host addresses.

Pages: `/` is the landing story, `/explore` the map and list, `/saved` saved
visits. A static host must serve `index.html` for those paths (SPA fallback).
Optionally set `VITE_HOST_URL` to change where the "For hosts" links point.

Landing photos live in `public/img/` as `.webp`, at most 1600px wide: our own
Kigali photos (`kimironko-market*.webp`, `nyamirambo-street-cafes.webp`,
`kozo-kimihurura.webp`, `cafe-interior.webp`) and workspace screenshots
(`peg-*.webp`, sample data). `step-1..3.webp` are optional slots. A missing file
shows a warm-paper tile with an icon. Each photo's author, source and alt text
live in `src/data/credits.ts`, which feeds the footer's "Photo credits" line.
"Businesses we work with" counts come from `GET /public/places` and show a number
only for categories that have places. Landing effects (React Bits, in `src/components/fx/`) load after
the page is idle and stay static when the visitor prefers reduced motion.

Quality checks:

```sh
npm run build
npm run lint
```

## Product direction

VibeKGL should help visitors find local Kigali experiences, understand the people
behind them, and route demand and tips directly to verified providers.

Planned product areas:

- Verified host and business profiles
- Real availability and booking
- Payments and tips using approved providers
- Local itinerary and saved-trip tools
- Offline access to saved visits
- Map and neighborhood discovery

## Repository guidance

- `main`: project information and repository documentation
- `mockup`: current interactive React mockup
- Future SDK implementation: keep real provider data, payments, and verification
  separate from demo fixtures
