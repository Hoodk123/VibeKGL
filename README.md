# VibeKGL

VibeKGL connects visitors to Kigali with local businesses (restaurants,
artisans, markets, guides, nature walks) and gives those businesses one
place, a Workpeg peg, to run the bookings that come from it.

**For tourists:** find a place on the map, book a visit, get a reference,
see when the host has it, get a receipt (by email once mail is set up,
see below), and review the visit.
**For hosts:** publish your places, receive bookings in your Workpeg tables,
check visitors in, issue receipts, and watch revenue and no-shows on one
dashboard.

## The workflow

```text
Tourist (public site)                     Host (Workpeg peg)
---------------------                     ------------------
1. Finds a place on the map  <----------  Publishes places (Public site page)
2. Books: name, contact, date, guests
   gets a reference, e.g. 95ED86F6
                              ---------->  3. Booking lands in Bookings
                                              with "Collect bookings" (used
                                              today), or live once Workpeg
                                              approves live_bookings
4. Saved visits: "With the host"
                                           5. Checks the visitor in (Home)
                                           6. Issues the receipt (Home):
7. Receipt by email (if set)  <----------     numbered, VAT 18% included,
                                              booking marked visited + paid
8. Reviews the visit (only once checked in)
                              ---------->  9. Review lands in Reviews (Map page)
10. Place shows its verified rating
```

## Where Workpeg is used, and what stops without it

| Workpeg piece | What it does here |
| --- | --- |
| Tables (Places, Bookings, Tourists, Receipts, Reviews) | The host's records live in the business's own Workpeg tables, not on our server |
| `on_table_change` | Bookings, the dashboard and its charts update the moment a row changes |
| Sign in with Workpeg | The public site trusts a host only after Workpeg confirms they belong to that business (built; waiting on client registration, see below) |
| Inbound permission (`live_bookings`) | Our server adds each tourist booking straight into the host's Bookings table with a key Workpeg issues when the host presses Allow |
| Scaffold, Workpeg AI, search | The peg runs inside Workpeg; Workpeg AI can read every table above |

Without Workpeg the host has nowhere to keep bookings, nobody can vouch
that a host owns a business, and no booking reaches a host.

## What works now, what needs a setting, what is next

**Working now** (tested: 42 server tests, peg build and `workpeg doctor`):

- Places published from the peg appear on the public site's map
- Booking from the site, with a reference and idempotent retries
- "Collect bookings" writes requests into Bookings and Tourists
- Check-in, receipts (numbered, VAT included) and verified reviews
- Dashboard: revenue, upcoming visits, no-show rate, refunds owed
- "Add demo data" in the peg fills empty tables with sample rows marked
  DEMO, to show the dashboard; real bookings come only from the site

**Built, waiting on a setting we do not control:**

- *Live bookings* need Workpeg to approve the `live_bookings` permission
  and give the callback secret (`WORKPEG_PERMISSION_SECRET`). Until then
  bookings arrive with "Collect bookings"; nothing is lost.
- *Receipt emails* need a Gmail address and app password on the API
  (`GMAIL_USER`, `GMAIL_APP_PASSWORD`). Without them the receipt is still
  numbered and recorded, and the host is told it was not emailed.
- *Sign in with Workpeg* needs Workpeg to register our client and issue
  `WORKPEG_CLIENT_SECRET` (with `WORKPEG_REDIRECT_URI`). Until then the
  peg offers only the dev sign-in code.

**Not built (future):**

- EBM: receipts carry the EBM fields (TIN, items, VAT) but are the
  business's own receipts, **not** RRA EBM tax invoices. Signing them
  through RRA's certified EBM system is the next step.
- Payments: MTN MoMo collection using the booking reference as the
  payment note. Today the site shows the host's MoMo Pay code and the host
  records how the tourist paid.
- Availability and capacity per day (today any date can be requested; the
  host confirms).
- The tourist does not yet see "Confirmed" or "Cancelled" set in the peg.
- A custom domain; the site runs at `vibekgl.netlify.app`.
- The peg's `function/` is the Workpeg starter and is not called yet.

## Repository

```text
site/      the public site: React, Vite, Mapbox (Netlify)
server/    the VibeKGL API: FastAPI, Postgres (Render); see server/README.md
vibekgl/   the Workpeg peg: ui/ (Python, compiled by workpeg ui build)
render.yaml, netlify.toml   deployment
```

Run each part: `site/README.md`, `server/README.md`, `vibekgl/README.md`.
Server tests: `cd server && python -m pytest`.

## Privacy

- Tourists never see business ids; hosts never see a tourist's email in
  the peg except what the tourist gave with their booking.
- Booking requests nobody collected are deleted after 14 days; collected
  ones after 90 days (the window for a receipt). Reviews show a first name.
- Inbound keys are stored encrypted; secrets live in the host's
  environment, never in code.

## Disclosure of reused and AI-generated work

- **AI assistance:** large parts of the code, tests and documentation were
  written with Claude Code (Anthropic), directed and reviewed by the team.
- **Earlier mockup:** the public site started from our own mockup MVP
  (branch `mockup`), built before the hackathon.
- **Workpeg SDK starter:** `vibekgl/` began from `workpeg project create`
  (Scaffold, starter pages, `AGENTS.md`, `function/`).
- **React Bits:** `site/src/components/fx/*` are copied from React Bits
  (MIT + Commons Clause), each marked at the top of its file.
- **shadcn/ui:** `site/src/components/ui/*` were generated with the shadcn
  CLI.
- **Libraries:** React, Vite, Tailwind CSS, GSAP, lucide-react, Mapbox GL
  JS, FastAPI, psycopg, PyJWT, cryptography.
- **Photos:** our own, listed with their authors in
  `site/src/data/credits.ts`.
- Everything else (the booking, check-in, receipt and review workflow, the
  API, the peg's pages) is original work for this hackathon.
