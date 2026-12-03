# The College Slam Book

A React and Vite frontend for a personal college yearbook.

## Run locally

```sh
npm install
npm run dev
```

Open the local URL printed by Vite. Run `npm run build` for a production build.

The standalone Python service lives in `backend/`; see `backend/README.md` for setup and deployment. Until it is configured and running, submissions cannot be saved. Never put private credentials in frontend environment variables.

Edit the `chapters` array in `src/main.jsx` to update questions; the welcome and closing copy are in the same file. See `plan.md` for the creative brief and deferred decisions.

## Backend submission contract

The form sends `POST` using `multipart/form-data` to `/api/responses` by default. Set `VITE_SUBMISSION_URL` in `.env.local` to use a different public endpoint; restart Vite after changing it. This URL is visible to browsers and must never contain a secret. If the backend is on another origin, configure its CORS policy for the actual frontend origin.

Fields:

- `idempotency_key`: UUID identifying one submission and its retries.
- `answers`: JSON string containing each answer, including required `email` and the separately named fields for three words, hobbies, and happy things.
- `college_picture`: the original uploaded picture file.
- `shared_picture`: the original uploaded shared photograph.
- `shirt_signature`: saved signature as a PNG file.
- `response_html`: standalone read-only HTML copy of the completed webpage, including the selected photos and signature.

Return a 2xx status only after the backend has accepted the submission. The frontend retains answers and shows an error on failed requests. Email format is checked in the browser with an HTML email input; the server must independently validate all fields and file types and sizes. A syntactically valid email does not prove the address exists or belongs to the respondent. The backend is responsible for any owner email, respondent email, storage, abuse protection, deduplication, and secure handling of untrusted HTML and uploaded files. Do not trust or execute submitted HTML on the server.
