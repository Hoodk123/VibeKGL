# VibeKGL

VibeKGL is a local discovery and smart tourism experience for Kigali, Rwanda.
It connects visitors with local hosts, artisans, food experiences, nature guides,
and neighborhood stories.

## Project status

This repository currently contains a visual and interaction mockup for exploration.
It is not the production MVP.

The real MVP will be built in Workpeg SDK. It should preserve the strongest parts of
the mockup while replacing fixture data and design-only flows with real, verified
providers and approved product integrations.

## Mockup branch

The `mockup` branch contains the React and MapLibre prototype. It includes:

- Category and price discovery
- Map/list split view
- Synthetic local host profiles
- Host detail drawer
- Sandbox visit references
- Locally saved places

Demo listings, ratings, reviews, prices, host names, and photos are fixtures.
Map pins represent approximate public places, not host addresses.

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
