# Vercel Frontend Deployment (GreenNest) — Manual Setup

This documents **manual Vercel project configuration** for the existing React/Vite frontend. No deployment is performed.

## Confirmed repo facts
- Framework/build: Vite + React (`frontend/package.json`): build `vite build`, output `dist` (Vite default).
- SPA routing: `BrowserRouter` (`frontend/src/App.jsx`). `frontend/vercel.json` includes SPA rewrite fallback to `/index.html` for non-API paths.
- API client: `frontend/src/api/client.js` uses `import.meta.env.VITE_API_BASE_URL || '/api'` and `withCredentials: true`.
- Auth: access token memory-only (`frontend/src/utils/tokenStorage.js`); refresh uses HttpOnly cookie + `POST /api/auth/refresh/` with CSRF header; CSRF token fetched from `/api/auth/csrf/` and also falls back to `csrftoken` cookie. 401 triggers single-flight refresh then retries request.
- Razorpay: official checkout script loaded once from `https://checkout.razorpay.com/v1/checkout.js` (`frontend/src/utils/razorpay.js`); backend order/verify/failure APIs used; no secret keys in frontend.
- Maps/geocode/images/fonts: OpenStreetMap tiles + Nominatim, Cloudinary images, Google Fonts.
- Security headers: `frontend/vercel.json` serves **Content-Security-Policy-Report-Only** (not enforced) plus `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`.

## Vercel project settings (enter manually)
- **Root Directory:** `frontend`
- **Framework Preset:** Vite (or Other; Vite auto-detected)
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **Install Command:** default (`npm install`)
- **Node version:** use a current LTS supported by Vercel/build deps (confirm in Vercel dashboard; repo does not pin Node).

## Required Vercel environment variable NAMES (values set manually; never commit)
- `VITE_API_BASE_URL`

Recommended production value (confirmed backend): `https://greennest-backend-new.onrender.com`
- This repo cannot read deployed Vercel env values; confirm in Vercel dashboard that `VITE_API_BASE_URL` is set exactly to the confirmed backend origin.
- Do **not** point to localhost in production.

## SPA rewrite / routing
`frontend/vercel.json` keeps:
```json
{ "source": "/((?!api/|api$).*)", "destination": "/index.html" }
```
This preserves SPA deep links while excluding `/api`-style paths from SPA fallback. No backend API proxy rewrite is configured (frontend calls backend directly via `VITE_API_BASE_URL`).

## Production integration checklist (must remain functional)
- Auth/login/logout/refresh-cookie flow + CSRF (`/api/auth/csrf/`, `X-CSRFToken` on unsafe methods, `withCredentials`).
- Vercel -> Render cross-origin requests require backend CORS/CSRF/cookie envs to allow the actual deployed frontend origin (confirm in Render dashboard; repo default includes `https://greennest-frontend.vercel.app` but do not assume deployed origin).
- Razorpay checkout script load/init/failure/verify flow (no real payment in tests).
- Cloudinary images/uploads, OpenStreetMap tiles, Nominatim, Google Fonts.
- API error handling and protected routes.

## CSP / security headers
- Current CSP is **Report-Only** in `frontend/vercel.json` — keep Report-Only until real browser/staging verification is clean.
- `connect-src` includes `'self'` and `https://greennest-backend-new.onrender.com` plus required Nominatim/Razorpay endpoints. Localhost origins were removed.
- Do not add `unsafe-eval`, wildcard sources, or allow-all HTTPS. Do not invent SRI hashes.
- `lumberjack.razorpay.com` remains allowed in connect-src (not removed without browser evidence).

## Manual confirmations required in Vercel dashboard
1. `VITE_API_BASE_URL` exists and equals `https://greennest-backend-new.onrender.com`.
2. Actual deployed frontend origin (production/preview) matches backend CORS/CSRF allowed origins on Render.
3. SPA deep links work on deployed build.
4. Browser Report-Only CSP console has no blocked legitimate resources (API, Razorpay, fonts, OSM tiles, Nominatim, Cloudinary).
5. Auth refresh cookie works cross-origin (Secure + SameSite=None on backend; HTTPS only).
