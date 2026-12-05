# chandigarhdalaunda’s Slam Book

A playful, mobile-friendly college yearbook built with React and Vite. Friends can share memories, upload photos, and sign a T-shirt; the completed entry is emailed to both the owner and respondent.

The production frontend is hosted on Vercel at [chandigarhdalaundas-slambook.vercel.app](https://chandigarhdalaundas-slambook.vercel.app). A FastAPI backend runs on an Azure VM, stores responses and original uploads in a private SQLite database, and sends email through Gmail SMTP. See [DEPLOYMENT.md](DEPLOYMENT.md) for the deployed configuration, response export instructions, and backup considerations.

## Run locally

Requirements: Node.js and Python 3.10 or newer.

```sh
npm install
npm run dev
```

In a second terminal, prepare and start the backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Set the SMTP credentials and owner address in .env before submitting.
.\.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Copy `.env.example` to `.env.local` at the project root and set `VITE_SUBMISSION_URL=http://localhost:8000/api/responses`. Restart Vite after changing frontend environment variables. The backend requires `ALLOWED_ORIGINS` to include the frontend origin. For LAN testing, bind both services to an appropriate network interface and use the laptop’s LAN IP in the frontend URL and allowed origins.

Run `npm run build` to verify the frontend. For backend tests, install `backend/requirements-dev.txt` in the backend virtual environment and run `python -m unittest discover -s backend -q` from the project root. Tests mock email delivery.

## Submission and storage

The frontend sends `POST /api/responses` as multipart form data: `answers` (JSON), `idempotency_key` (UUID), the two original photos, a PNG shirt signature, and a standalone read-only HTML response. Only full name and email are required. If provided, dates and image formats are validated by the backend. Drafts are cached in the respondent’s browser and cleared after successful submission.

A `201` response means the entry was stored and Gmail accepted both messages; it does not guarantee inbox delivery. Repeating an unchanged submission with the same ID retains the same stored response and sends both emails again. Photos are reduced for email only; originals remain in storage. If photo preparation or an explicit email rejection prevents delivery, the backend attempts a photo-free email.

The API does not expose a public response-reading endpoint. Use the owner-only export commands in [DEPLOYMENT.md](DEPLOYMENT.md) to retrieve answers and photos. The VM database currently has no independent backup, so create and test one before relying on it. The public API has no CAPTCHA, and its in-process rate limit is not a complete abuse prevention mechanism. A valid-looking email address is not proof of ownership.

Never commit `.env` files, Google credentials, SSH keys, response exports, or database files. `VITE_` variables are public browser configuration and must not contain secrets. See [backend/README.md](backend/README.md) for the API and [plan.md](plan.md) for the creative brief.
