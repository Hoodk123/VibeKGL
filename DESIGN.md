---
name: VibeKGL
description: Discover Rwanda through local hosts and neighborhood stories.
colors:
  forest-green: "#15803D"
  marigold-amber: "#D97706"
  warm-paper: "#FAF9F6"
  surface-white: "#FFFFFF"
  ink: "#1C1917"
  stone-ink: "#57534E"
  warm-border: "#E5E2DC"
  linen: "#F1EEE8"
  soft-green: "#D6E5D6"
  warning-amber: "#FFF2D6"
  error-red: "#B42318"
typography:
  display:
    fontFamily: "Lora Variable, Georgia, serif"
    fontSize: "clamp(1.7rem, 2.4vw, 2.3rem)"
    fontWeight: 500
    lineHeight: 1.13
    letterSpacing: "-0.035em"
  body:
    fontFamily: "Geist Variable, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Geist Variable, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.3
rounded:
  card: "12px"
  control: "14px"
  small: "7px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
components:
  button-primary:
    backgroundColor: "{colors.forest-green}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 16px"
  button-primary-hover:
    backgroundColor: "#116B32"
  filter-chip-selected:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.pill}"
    padding: "7px 12px"
  experience-card:
    backgroundColor: "{colors.surface-white}"
    rounded: "{rounded.card}"
    padding: "8px"
  booking-input:
    backgroundColor: "{colors.surface-white}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "8px 12px"
---

# Design System: VibeKGL

## Overview

**Creative North Star: "The Neighborhood Field Guide"**

Warm, grounded, editorial, and quietly practical: VibeKGL should feel like a considered
local field guide, not a generic booking marketplace. Neighborhoods organize discovery;
the map stays beside the list on wide screens, while mobile gives each view its own
space. Lora headings bring an editorial voice to Geist's clear, compact interface text.

The interface is softly layered with warm paper, white surfaces, and quiet shadows.
Forest green marks primary actions and selected places; amber calls attention to ratings
and sandbox disclosures. Every host, review, score, and price is labeled as demo content;
Pexels stock photos are labeled illustrative, and location pins are explicitly approximate.

Listing photos are illustrative Pexels stock imagery, not photographs of VibeKGL hosts
or Rwanda locations. Their overlays identify Pexels as the source, and their alt text
preserves the full disclosure.

**Key Characteristics:**
- Neighborhood-first discovery with a persistent desktop map.
- Editorial serif headings paired with clear sans-serif interface text.
- Softly raised cards, restrained shadows, and direct, tactile controls.
- Honest fixture labels; no fabricated verification, reservations, or payment claims.

## Colors

Forest green and marigold amber are used sparingly against warm paper, ink, and stone.

### Primary
- **Forest Green** (`#15803D`): Primary actions, selected states, and location cues.

### Secondary
- **Marigold Amber** (`#D97706`): Rating emphasis and the visual vocabulary for sample or sandbox notices.

### Neutral
- **Warm Paper** (`#FAF9F6`): The main canvas.
- **Surface White** (`#FFFFFF`): Cards, drawers, and form surfaces.
- **Ink** (`#1C1917`): Primary text and selected filter surfaces.
- **Stone Ink** (`#57534E`): Secondary copy and supporting information.
- **Warm Border** (`#E5E2DC`): Dividers, inputs, and outlined controls.
- **Linen** (`#F1EEE8`): Soft grouping surfaces and selected-content backgrounds.
- **Soft Green** (`#D6E5D6`): Quiet supporting green states.
- **Warning Amber** (`#FFF2D6`): Sandbox and storage notices.
- **Error Red** (`#B42318`): Form and validation errors.

**The Trust Is Explicit Rule.** Green or amber must never imply real host verification,
ratings, or payment approval when the underlying content is a fixture.

## Typography

**Display Font:** Lora Variable (with Georgia, serif)
**Body Font:** Geist Variable (with sans-serif)
**Label/Mono Font:** Geist Variable; no separate mono face is used.

**Character:** Lora gives place and host stories an editorial tone. Geist keeps controls,
prices, filters, and map labels direct and easy to scan.

### Hierarchy
- **Display** (500, responsive 1.7–2.3rem, 1.13 line-height): Discovery and saved-visit page titles.
- **Headline** (600, about 1.2–1.45rem, 1.2–1.3 line-height): Drawer and experience titles.
- **Title** (600, about 1rem, 1.25 line-height): Neighborhood headings and section labels.
- **Body** (400, 0.82–1rem, 1.45–1.6 line-height): Host descriptions, directions, and explanatory copy.
- **Label** (500–700, 0.75–0.875rem, 1.3 line-height): Controls, categories, ratings, and fixture disclosures.

**The Story/Data Rule.** Use Lora for place-led headings; keep prices, scores, and controls in Geist.

## Layout

On desktop, discovery uses a 55/45 split: a scrollable neighborhood list on the left and a
sticky MapLibre view on the right. Filters and sorting stay above the list; selecting a
card or pin opens the host detail drawer without losing the map context. At mobile widths,
the list and map become full-height views with an explicit List/Map toggle. Saved visits
use a single-column reading layout, and drawer actions remain anchored at the bottom.

The layout uses compact control spacing and larger breaks between neighborhoods. Keep
cards within their text measure, allow category chips to scroll horizontally, and prevent
long names, labels, or prices from pushing the viewport wider.

## Elevation & Depth

Cards and drawers use soft, offset shadows to sit above warm paper; controls and section
dividers use thin warm borders instead. Map markers carry only a light shadow so they stay
legible over tiles. Selected cards add a green focus-like ring without a second card
border.

### Shadow Vocabulary
- **Raised listing** (`0 2px 9px rgba(28, 25, 23, 0.067)`): Experience and saved-visit cards.
- **Drawer** (`0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -4px rgba(0, 0, 0, 0.1)`): Focused detail and booking surfaces.
- **Map marker** (`0 1px 3px rgba(28, 25, 23, 0.11)`): Small floating price and cluster markers.

**The One Lift Rule.** Raised cards use shadow rather than a second perimeter border; reserve borders for controls and separators.

## Shapes

Cards use softly rounded corners (12px). Buttons and inputs use a more generous rounded
rectangle (14px), while compact filters and map price markers use pill shapes. Keep
clipping at image corners clean and avoid decorative geometry around photography.

## Components

### Buttons
- **Shape:** Rounded rectangles (14px) with clear touch-sized actions.
- **Primary:** Forest green with white text for the next meaningful action.
- **Hover / Focus:** Darken the green on hover; retain a visible amber or green focus ring.
- **Secondary:** White or transparent surfaces with warm borders; keep the label explicit.

### Chips
- **Style:** Compact pill controls with a light surface and warm outline.
- **State:** The selected filter uses ink and white text; unselected filters remain quiet and scroll horizontally on mobile.

### Cards / Containers
- **Corner Style:** Softly rounded (12px).
- **Background:** White against warm paper.
- **Shadow Strategy:** Use the raised-listing shadow; selected state adds a green ring.
- **Internal Padding:** About 8px for discovery cards and 12–16px for saved visits.

### Inputs / Fields
- **Style:** White or transparent fill, warm border, rounded rectangle (14px).
- **Focus:** Visible ring and border change; keep date, guest count, and tip labels adjacent.
- **Error / Disabled:** Red error copy with `role="alert"`; disabled controls retain an evident disabled state.

### Navigation
- **Style:** Compact text navigation in the header; the current view uses a forest-green underline.
- **Mobile:** Hide the secondary brand note before compressing navigation labels.

### Price Markers
Rating and price share one compact, high-contrast map pill. Clusters remain operable and
zoom into their member bounds; accessible names state the experience, rating, and price.

### Detail Drawer
The drawer keeps the host story, sample trust breakdown, approximate-point directions,
and saved references together. A fixed footer gives Save and Book / Tip · Sandbox clear
priority without obscuring the scrollable details.

## Do's and Don'ts

### Do:
- **Do** label synthetic hosts, reviews, ratings, and prices at the point of use.
- **Do** identify illustrative stock photos as Pexels-sourced, not photos of VibeKGL hosts or Rwanda locations.
- **Do** identify map points as approximate public places, never private host addresses.
- **Do** keep save and sandbox booking data local and explain when browser storage fails.
- **Do** keep focus states, rating contrast, readable labels, and responsive map controls.
- **Do** keep the map attribution visible and disclose that tiles and photos are not cached offline.

### Don't:
- **Don't** use generic booking-marketplace chrome or decorative AI-style flourishes.
- **Don't** imply a demo badge, trust score, or sample review is independently verified.
- **Don't** imply a booking is confirmed or a payment has been approved.
- **Don't** invent phone numbers, street addresses, or host contact details.
- **Don't** cache map tiles or imply remote imagery is available offline.
