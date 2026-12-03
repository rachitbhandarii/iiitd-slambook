# Slam book backend

A standalone FastAPI service that validates and stores submissions in SQLite, then emails the rendered response as HTML to both the owner and respondent. No JSON dump is emailed. The database includes answers, both original photos, the signature, the submitted HTML, and delivery status. It is private local storage on the host, not Google Drive.

## Setup (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`:

- `SMTP_USERNAME`: your full Gmail address.
- `SMTP_PASSWORD`: a Google **App Password**, not your normal Gmail password. App Passwords require a suitable Google account with 2-Step Verification; their availability depends on account settings. Keep the file private and never put this password in the frontend.
- `OWNER_EMAIL`: where the owner copy should be delivered.
- `ALLOWED_ORIGINS`: comma-separated exact frontend origins, including the port for local use (for example, `http://192.168.44.193:5173`). Add the actual deployed frontend URL before deployment.
- `DATA_DIR`: persistent private disk location. The default is `backend/data`. On a hosted service, mount durable storage; ephemeral storage can disappear on restart or redeployment. Back up the database securely.

Start the API:

```powershell
.\.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

For local testing, copy the root `.env.example` to `.env.local` and set `VITE_SUBMISSION_URL=http://<laptop-LAN-IP>:8000/api/responses`, then restart Vite. Use a stable HTTPS URL for both services in production; browsers can block HTTP requests from an HTTPS website. Configure CORS to match the frontend origin.

## Contract

`POST /api/responses`, multipart fields: `answers` (JSON object), `idempotency_key` (UUID), `college_picture`, `shared_picture`, `shirt_signature` (PNG), and `response_html` (UTF-8 HTML). Photos have no application size limit by default and must be JPEG (including multi-picture JPEGs), PNG, WebP, HEIC, HEIF, or AVIF. Set MAX_IMAGE_MB and MAX_HTML_MB to positive values to enforce limits; zero disables those application limits. The signature limit is 1 MB. Gmail and hosting services still enforce their own request and message size limits. The server independently validates required answers, email syntax, birthday, and image contents. The submitted HTML is untrusted and is retained for private export only; the email body is generated separately from validated answers and images. Do not serve the submitted HTML from a trusted domain. Email apps can remove CSS, clip long messages, and do not run page scripts, so the email may not exactly match the interactive website. Email syntax validation does not establish email ownership.

A successful request returns 201 after SQLite storage and SMTP acceptance of both emails. It does not guarantee inbox delivery. If delivery fails after storage, the endpoint returns 503; retrying the same ID and unchanged answers/images resumes only the emails not yet marked sent. This protects normal retries, but a process crash between SMTP acceptance and recording the status can still cause a duplicate email. Run one API worker: the in-process send lock and request limiter are not shared across workers.

The optional respondent copy is sent automatically to the required email address. Both emails normally contain the photos and signature inline. A photo-free version is attempted for each recipient if the photo email is explicitly rejected or photo preparation fails; the signature remains. The success response reports whether photos were included. Original photos are kept unchanged in SQLite and are available with the private export command. A JSON export is also available locally but is never emailed. Google/email provider size limits and quotas still apply. A timeout or sending error does not mean that no email was delivered.

## Access and export responses

The service exposes no public read endpoint. On the backend host, with access to the private data directory:

```powershell
.\.venv\Scripts\python manage.py list
.\.venv\Scripts\python manage.py export <response-id> .\exported-response
```

The export directory must not already exist. It contains the answers JSON, two photos, signature and HTML. Treat it and database backups as private.

## Before exposing publicly

The API accepts anonymous submissions and can send to an address supplied by a visitor. The basic per-process IP limit is not a complete anti-abuse solution; use CAPTCHA and a rate-limiting proxy/WAF with sensible request size limits, and avoid trusting forwarded IP headers from untrusted clients. Google account quotas still apply. The current service does not prove ownership of the respondent email. Configure HTTPS, exact CORS origins, durable private storage and backups; test real delivery and recovery before sharing. CORS is not authentication. Use no multi-worker deployment until rate limiting and the delivery lock are shared across workers.

## Tests

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m unittest -v
```

Tests mock SMTP and do not send email.

Photos are resized and recompressed for email delivery only; SQLite retains the original uploaded image bytes. Very large submissions can still exceed mail-provider limits.

When the SMTP provider explicitly rejects a photo email, or when photo preparation fails, the backend tries a version without the two photos. It does not blindly resend after a network timeout, because the first message may already have been delivered. If fallback delivery also fails, the API returns an error and the stored response can be retried with the same submission ID.
