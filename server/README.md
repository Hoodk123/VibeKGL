# VibeKGL API

Bridge between the Workpeg peg (hosts, inside Workpeg) and the public site (tourists, no Workpeg account).
**The server never reads Workpeg tables.** It writes bookings into them only with the inbound key a host allows (see app/inbound.py).

| Route | Who | What |
|---|---|---|
| `POST /api/v1/auth/start`, `/auth/finish` | peg | Sign in with Workpeg (needs a registered client) |
| `POST /api/v1/auth/dev-sign-in` | peg | Dev only, while `VIBEKGL_DEV_SIGNIN_CODE` is set |
| `PUT /api/v1/peg/places` | peg | Publish the public copy of active places |
| `GET /api/v1/peg/bookings` | peg | Collect booking requests (leased 120 s) |
| `POST /api/v1/peg/bookings/ack` | peg | Confirm they were written to Workpeg (kept 90 days for receipts) |
| `GET /api/v1/peg/live` | peg | Whether bookings arrive live, and how many wait |
| `POST /api/v1/peg/checkins` | peg | Check a visitor in by reference (lets them review) |
| `POST /api/v1/peg/receipts` | peg | Issue and email a receipt by reference (Gmail SMTP) |
| `GET /api/v1/peg/reviews`, `POST /api/v1/peg/reviews/ack` | peg | Collect verified reviews into Workpeg |
| `POST /api/v1/workpeg/permissions` | Workpeg | Signed callback that delivers the inbound key for live bookings |
| `GET /api/v1/public/places` | site | Places for the tourist map |
| `POST /api/v1/public/bookings` | site | Booking request (needs `Idempotency-Key` header; honeypot field `website`); delivered live when a key is held |
| `GET /api/v1/public/bookings/{reference}` | site | The tourist's own booking status |
| `POST /api/v1/public/bookings/{reference}/review` | site | Review a visit the host checked in, once |

## Run locally (PowerShell)

```powershell
cd server
uv venv; .venv\Scripts\activate
uv pip install -r requirements.txt
copy .env.example .env   # fill VIBEKGL_SECRET (32+ chars) and VIBEKGL_DEV_SIGNIN_CODE
Get-Content .env | ? {$_ -and $_ -notmatch '^#'} | % { $n,$v = $_ -split '=',2; Set-Item "Env:$n" $v }
uvicorn app.main:app --reload --port 8000
python -m pytest -q tests
```

Deploy behind HTTPS (Render/Railway/Fly). Set the env vars in the host's dashboard, never in code.
