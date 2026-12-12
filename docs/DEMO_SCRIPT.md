# VibeKGL demo script

One golden path, about 4 minutes. Two windows side by side: the public
site (https://vibekgl.netlify.app) and the peg dev install
(https://vibekgl.dev.workpeg.com, from `workpeg ui serve ui/ --fake-cloud`).

Before you start: the peg is connected (step 1), at least one place is
published, and the browser has allowed location (or use the Kigali
centre fallback).

## The 10 steps

1. **Peg, connect.** Rail **Public site** → **Use dev code** (or **Sign
   in with Workpeg** if it shows). Toast: "Connected to the public site".
2. **Peg, publish.** Rail **Places** → check a place is there → back to
   **Public site** → **Publish places**.
3. **Site, find it.** Header **Explore**. The map fills the screen; hover
   a pin to see its card; the drawer lists places with the distance from
   you (sort **Nearest to me**).
4. **Site, route.** Click the place → **Route on the map**. The route
   card shows ETA and road distance; switch **Walk / Drive**. If location
   is off, press **Start from Kigali centre**.
5. **Site, book.** In the place sheet press **Request a visit** → fill
   name, email, date, guests → **Send request**. Note the reference shown
   (e.g. `95ED86F6`).
6. **Site, track it.** Header **Saved visits**. The sheet slides up from
   the bottom with the request: "Request sent · the host has not picked it
   up yet".
7. **Peg, receive it.** Rail **Public site** → **Collect bookings**. Rail
   **Bookings**: the new row is there with the same reference. Back on the
   site, Saved visits now says "With the host · awaiting their
   confirmation".
8. **Peg, check in.** Rail **Home** → *Visits & receipts* → **Check in**
   on the booking.
9. **Peg, receipt.** Same row → **Issue receipt**: numbered, VAT 18%
   included, booking marked visited and paid. The dashboard (revenue,
   upcoming, no-shows) updates on its own.
10. **Site, review.** Header **Saved visits** → the checked-in visit now
    has a review form → pick stars → **Post review**. Peg rail **Map**
    shows the review under that place.

## What is real and what is mocked

**Real**

- Places, bookings, references, check-in, receipts and reviews: real rows
  in the VibeKGL API and in the business's Workpeg tables.
- Distances, the live location dot and routes (Mapbox Directions).
- Review only after check-in; the receipt numbers and VAT maths.

**Mocked or waiting on a setting**

- **DEMO rows:** "Add demo data" in the peg fills empty tables with
  tourists and bookings whose names start with `DEMO`. They feed the
  dashboard only.
- **Sample markets:** "Add sample markets" adds example places.
- **Live bookings:** built, but Workpeg has not approved the
  `live_bookings` permission, so bookings arrive with **Collect bookings**.
- **Receipt email:** only sent if Gmail settings are on the API; otherwise
  the receipt is recorded and the host is told it was not emailed.
- **Sign in with Workpeg:** built, waiting on Workpeg client registration;
  the demo uses the dev sign-in code.
- **Kigali centre start:** a fixed start point used when location is
  denied, clearly labelled on the route card.
- **MoMo:** the site shows the host's MoMo Pay code; no payment is taken
  or verified by VibeKGL.
