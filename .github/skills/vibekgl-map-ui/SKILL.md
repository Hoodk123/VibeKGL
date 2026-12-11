---
name: vibekgl-map-ui
description: Build and refine VibeKGL's interactive MapLibre map, local host discovery feed, rating/price markers, host detail drawer, and offline saved visits view. Use when working on map rendering, location filters, host cards, booking/tip triggers, or saved offline trips.
---

# VibeKGL Map & Discovery UI Skill

## Layout Structure
- **Desktop (`md:` and up):** Split view with a scrollable discovery list on the left (`~55%` width) and a sticky interactive MapLibre map on the right (`~45%` width).
- **Mobile:** Toggle or bottom-sheet pattern where the user can switch cleanly between **Map** and **List**, and tap a marker to inspect a compact host preview card.

## Core Discovery Features
1. **Category Filters:** Filter local experiences by clear categories:
   - `All`
   - `Local Homes & Food`
   - `Artisans & Culture`
   - `Nature & Hikes`
   - `Local Guides`
2. **Interactive Map Markers (`MapLibre GL JS`):**
   - Render compact pill markers showing rating and price (for example, `4.9 · $15` or `4.8 · 18,000 RWF`), styled cleanly with high contrast.
   - Highlight the active/selected marker when a user hovers or selects a host card, and focus/center the map when a marker is clicked.
3. **Host Discovery Cards:**
   - Show host/experience photo, title, neighborhood/sector (e.g., Nyamirambo, Kiyovu, Huye), rating + review count, verified local badge, price display, and a save/bookmark toggle.
   - Support sorting by **Top Rated (VibeKGL Score)** or **Price: Low to High**.
4. **Host Detail & Booking Flow:**
   - Opening a host shows full description, what is included, languages spoken, host profile, rating breakdown (Hospitality, Authenticity, Safety/Comfort), **Directions** action, and **Book / Tip (Sandbox)** action.
5. **Saved Offline Visits:**
   - Persist bookmarked/saved experiences and active booking details in `localStorage` so a tourist can open saved host info, neighborhood notes, and booking codes even when offline.

## Implementation Checklist
- Initialize `maplibre-gl` inside a `useEffect` hook with proper cleanup (`map.remove()`) on unmount.
- Keep map marker data and host listings driven by a single typed `ExperienceHost` array so selection stays in sync across list and map.
- Ensure keyboard accessibility and clear focus states on filter chips, cards, and map controls.
