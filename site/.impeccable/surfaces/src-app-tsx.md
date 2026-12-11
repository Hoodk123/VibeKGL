---
version: 1
slug: "src-app-tsx"
primary_target: "src/App.tsx"
related_targets: []
---

# Discovery

## Surface

VibeKGL's responsive Kigali experience discovery screen. Visitor mode: Operate.

## Audience and task

Visitors to Rwanda compare local experiences by category, neighborhood, rating, price, and host. They open a host, check practical details, then save or book.

## Content and constraints

Use clearly labeled synthetic host, review, price, score, and approximate neighborhood-coordinate fixtures. Keep booking and tips in a sandbox. Directions may use approximate neighborhood pins; do not invent street addresses or phone numbers. Persist saved places and booking references locally. Do not cache map tiles.

## Direction contract

THESIS: Group experiences by neighborhood while keeping the map in view; avoid a generic feed disconnected from place.

OWN-WORLD: Warm off-white paper, white cards, thin warm borders, dark ink, restrained serif headings, amber rating highlights, and forest-green verified or eco states.

STORY: Filter and sort nearby fixtures, compare hosts and trust breakdowns, open details and directions, then save a place or create a sandbox booking.

FIRST VIEWPORT: Desktop starts with a compact brand header, then a 55% experience list at left and 45% live map at right. Filters and sorting sit above neighborhood headings and host cards. Rating-price pills mirror card selection. Mobile switches between list and map.

FORM: Neighborhood Brief, option 2 of 3, chosen by the user. Seed reference: seed:a4a6205de9038a23.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Open decisions

Real host verification, production payments, and backend booking remain outside this frontend MVP.
