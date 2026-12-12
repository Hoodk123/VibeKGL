# VibeKGL

VibeKGL is a local discovery and smart tourism experience for Kigali, Rwanda.
It connects visitors with local hosts, artisans, food experiences, nature guides,
and neighborhood stories.

## What it is

The tourist side of VibeKGL: a map and list of places hosts published from
their Workpeg peg, booking requests with a reference, booking status (saved / with the host),
and reviews of visits the host checked in. See the root README for the
whole workflow and what is live, waiting on settings, or future.

Places, ratings and bookings come from the VibeKGL API, as hosts published them.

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

What is next (payments, EBM, availability) is listed in the root README.
