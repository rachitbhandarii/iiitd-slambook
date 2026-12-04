# Experimental Google Drive setup (not used in production)

1. In Google Cloud Console, create or select a project while signed into the college account. Enable Google Drive API.
2. Configure the OAuth consent screen and a Desktop app OAuth client. If the app is external and in Testing, add the college account as a test user. Workspace policy may restrict OAuth apps.
3. Download the Desktop client JSON to `backend/google-oauth-client.json`. This file is ignored by git. Do not paste it into chat.
4. Install backend dependencies and run `python backend/authorize_drive.py`. Sign in to the intended account and consent. The script creates `Slam Book Responses` in that account's My Drive and writes the OAuth refresh token and folder ID to `backend/google-drive-token.json` (also ignored by git). It will not overwrite an existing token.
5. Store credentials as server-only Vercel environment variables when the API integration is implemented. Never use a VITE_ variable for credentials.

This experimental Drive integration is not used by the deployed backend. Vercel's function request size limit means uploads need a direct or chunked flow; verify browser compatibility and enforce private access before production. Google Drive storage quotas still apply. External OAuth apps in Testing normally receive refresh tokens that expire after seven days; check Google Workspace administrator policies and publishing settings before relying on this setup.

## Local Drive storage

The local single-process backend can use the authorized Drive folder by setting `STORAGE_BACKEND=google_drive` and `GOOGLE_DRIVE_TOKEN_FILE` to the private authorization JSON (default: `backend/google-drive-token.json`). Each completed response is stored in its own name-and-UTC-time folder, with `response.json`, both original photos, `signature.png`, and `response.html`. The JSON includes answers and delivery status. The original photos retain their detected formats. The local adapter writes response.json last, after the other files.

This adapter is not ready for a multi-instance or serverless deployment: its lock is local to one process. Vercel needs a direct or chunked upload path and a reliable shared mechanism for duplicate submissions and email delivery. The production startup guard intentionally does not permit this adapter yet. Do not deploy it as-is.

## Chunk upload progress

The experimental frontend chunk flow is enabled with `VITE_CHUNKED_UPLOAD=true` and requires the backend's `STORAGE_BACKEND=google_drive`. It sends files in 3 MiB chunks through the backend to Google Drive. A local Drive integration test passed with an HTML file larger than one chunk; the temporary test folder was moved to Trash. SMTP was mocked in that test. Set a persistent random `UPLOAD_SIGNING_SECRET` before using multiple processes; the development default is random per process.

The flow is not production-ready: Google Drive folder and email delivery updates currently use a process-local lock; separate Vercel instances can race. The finish request reads entire original files into the function's memory, and unfinished or staged uploads require cleanup. The Vercel adapter, environment configuration and production testing are still outstanding. Do not deploy the experimental endpoints until these are addressed.
