# VibeKGL API

Bridge between the Workpeg peg (hosts, inside Workpeg) and the public site (tourists, no Workpeg account).
Follows Workpeg's formnow pattern: **the server never reads Workpeg tables.**

| Route | Who | What |
|---|---|---|
| `POST /api/v1/auth/start`, `/auth/finish` | peg | Sign in with Workpeg (needs a registered client) |
| `POST /api/v1/auth/dev-sign-in` | peg | Dev only, while `VIBEKGL_DEV_SIGNIN_CODE` is set |
| `PUT /api/v1/peg/places` | peg | Publish the public copy of active places |
| `GET /api/v1/peg/bookings` | peg | Collect booking requests (leased 120 s) |
| `POST /api/v1/peg/bookings/ack` | peg | Confirm they were written to Workpeg; server deletes them |
| `GET /api/v1/public/places` | site | Places for the tourist map |
| `POST /api/v1/public/bookings` | site | Booking request (needs `Idempotency-Key` header; honeypot field `website`) |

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
