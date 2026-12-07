# tts web client

React + TypeScript (Vite) frontend for the `tts-web` API. All UI text is Spanish and lives in
`src/i18n/es.ts` (including one message per API error code).

## Commands

| Command | What it does |
| --- | --- |
| `npm install` | Install the pinned dependencies (Node 24). |
| `npm run dev` | Vite dev server on http://localhost:5173, proxying `/api` to `http://127.0.0.1:8000` (start `uv run tts-web` first). |
| `npm run build` | Type-check and build into `web/dist`, which `tts-web` serves at `/`. |
| `npm run typecheck` | Run `tsc` without emitting. |
| `npm test` | Run the Vitest suite once (jsdom, mocked `fetch`). |

## Layout

- `src/api/` - typed fetch client, `ApiError`, the list of contract error codes.
- `src/jobs/JobsContext.tsx` - polls `/api/status` (5 s) and the running job (1.5 s); resumes a running
  job on load via `/api/jobs/current`; exposes `startJob` and `useJobFinished`.
- `src/tabs/registry.ts` - tab registry; add a model tab with one entry. The selected tab is kept in
  `location.hash`.
- `src/tabs/fishS2Pro/` - the Fish Audio S2-Pro tab: profiles, generation and audio library sections.
- `src/lib/` - pure helpers (error translation, formatting, audio grouping, seeds, limits).
- `src/styles.css` - plain CSS with variables for every color; light/dark via `prefers-color-scheme`.
