# The College Slam Book

A React and Vite frontend for a personal college yearbook.

## Run locally

```sh
npm install
npm run dev
```

Open the local URL printed by Vite. Run `npm run build` for a production build.

The site is currently a frontend preview. It does not send or save responses; refreshing clears them. The submit handler in `src/main.jsx` is the future integration point for a Python backend. Before collecting responses, add server-side storage, image validation and storage, and authenticated owner-only access. Never put private response data or secrets in the frontend.

Edit the `chapters` array in `src/main.jsx` to update questions; the welcome and closing copy are in the same file. See `plan.md` for the creative brief and deferred decisions.
