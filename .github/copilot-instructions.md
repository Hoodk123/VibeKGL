# VibeKGL Frontend & UI Guidelines

## Project Context
VibeKGL is a local discovery and smart tourism concierge web app for Kigali, Rwanda. It connects visitors with verified local hosts, artisans, food experiences, and neighborhood guides while routing tourist demand and tips directly to local providers.

## Tech Stack
- React + TypeScript + Vite
- Tailwind CSS + shadcn/ui components
- MapLibre GL JS (`maplibre-gl`) using free vector map tiles (such as OpenFreeMap or Carto Positron/Voyager)—do not require paid Google Maps API keys
- Local persistence (`localStorage` / IndexedDB) strictly for **Saved Places & Booked Visits** so users can view saved details offline without building full offline map tile sync or complex background sync engines

## Design & Anti-AI Slop Rules
- **Warm Editorial Travel Aesthetic:** Use a light, calm travel interface (`#FAF9F6` warm off-white background, `#FFFFFF` cards with `1px solid #E5E2DC` borders, `#1C1917` primary ink, `#57534E` secondary ink).
- **Accents:** Use warm amber/terracotta (`#D97706`) for top ratings/highlights and forest green (`#15803D`) for verified/eco experiences.
- **Strict Prohibitions:**
  - Do not use purple-to-blue or neon gradients.
  - Do not use dark glassmorphism cards, glowing borders, or heavy drop shadows.
  - Do not clutter cards with marketing buzzwords or fake stock-style metrics.
  - Do not invent unverified host phone numbers, addresses, or fake payment approvals—use clearly labeled mock/sandbox fixtures during development.

## Code Quality Rules
- Keep components modular, strongly typed in TypeScript, and easy to read.
- Handle loading, empty, and error states cleanly on every data view.
- Keep offline support scoped to saved trips/places and cached last-viewed host details.
