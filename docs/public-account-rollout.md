# Public account rollout

The former frontend kept the bearer token in `sessionStorage`. This is tab-scoped: a new tab or a browser restart can no longer restore that account. The old Google script could also wait without a deadline, and the desktop and mobile web used the same popup path. These are observable problems in the old implementation, but they do not establish the cause of the intermittent blank screen after a real Google callback.

## Session settings

- Serve the frontend and `/api/v1` on the same HTTPS origin. The account cookie is HttpOnly, host-scoped, SameSite=Lax, and Secure by default. The backend stores a keyed hash, not a raw session token, in persistent SQLite.
- Keep the existing deployment's long random `JWT_SECRET` as the token-hash key, and set `SESSION_TOKEN_TTL_SECONDS` if the default one-day lifetime is not appropriate. Tokens expire on the server. Signing out revokes the current session. Google sign-in sends no app token back in JSON.
- Include the exact HTTPS origin in `FRONTEND_ORIGINS` and in the Google OAuth client's **Authorized JavaScript origins**. Set the public `GOOGLE_CLIENT_ID` in the server only; no client secret is needed for this GIS ID-token flow. Never turn off Secure on a hosted site.
- Roll out the backend and frontend together. Existing browser bearer tokens stop working; shoppers sign in once again. Existing profiles, wishlists, orders and conversations retain their Google subject identifiers.
- For mobile full-page sign-in, first authorize the exact redirect URI `https://<frontend-host>/api/v1/auth/google/callback` for the same Google web client, then set `GOOGLE_REDIRECT_ENABLED=1`. Keep it off until registered and smoke-tested. The callback validates Google's double-submit CSRF token, mints a new session, and redirects to the same site. The client only resumes a safe in-app route. Desktop keeps the popup.

## Acceptance checklist

1. Record the deployed frontend and backend revisions, verify health, and keep rollback images. Preserve env and persistent volumes. An auth change must not rebuild away existing Langfuse content restrictions.
2. From Safari on iOS and Chrome on Android, visit a protected route as a guest, sign in with Google, and verify that the same route and account load. Repeat after canceling sign-in, with a brief network interruption, after refresh, and after closing and reopening the browser. Confirm sign-out and a fresh account login. Report separately what was tested with a mock, emulator or real phone.
3. Browse, filter by model, and compare existing products anonymously. Sign in for saving; chat and demo checkout still use the existing account gate.
4. If the hosted OAuth test fails, disable mobile redirect first; if this is not isolated to redirect, roll back both frontend and backend images. The additive SQLite session table does not change existing commerce data.

Reference: [Google Identity Services JavaScript API](https://developers.google.com/identity/gsi/web/reference/js-reference).

## Candidate verification

The API regression suite passed (172 tests), as did the frontend build and 14 frontend tests. In an isolated Chromium Pixel 7 emulation, the app passed full-page return to the requested wishlist route, cancellation, refresh, closing/reopening the browser with the same profile, account restoration after a failed network request, logout, and guest catalog search. Desktop popup exchange also passed in Chromium. These tests use a synthetic Google credential and a locally mocked GIS boundary with a real application/server/SQLite session. They do not verify Google Console configuration or a real Google sign-in on Android or iOS.
