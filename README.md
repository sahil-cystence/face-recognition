# Attendance

Next.js frontend for the Django API in [backend/](backend/README.md): employees, Dahua devices, face,
card and PIN enrollment, and attendance.

## Development

Start the backend first (see [backend/README.md](backend/README.md)), then:

```
npm install
npm run dev
```

Open <http://localhost:3000> and sign in with an account from the Django admin. To change a setting,
copy `.env.example` to `.env.local`. `NEXT_PUBLIC_TIME_ZONE` must equal the backend's
`ATTENDANCE_TIME_ZONE`, and it is fixed when `npm run build` runs.

## Structure

| Folder in `src/` | Contents |
|---|---|
| `app` | Routes only; each page renders one view. `@modal/(.)modal` shows `modal/...` routes as dialogs |
| `views` | One component per page: loads the data and lays it out |
| `components` | `ui` (basics), `common` (shared), `forms`, `tables`, and per feature |
| `server-actions` | Every change sent to the API |
| `lib` | API client, reads (`queries.ts`), types generated from the API schema |
| `config`, `context`, `hooks`, `utils` | Routes and navigation, modal context, hooks, formatting |
| `proxy.ts` | Redirects to the login page and renews the session |

The browser never talks to Django. The tokens are in `httpOnly` cookies that only the Next.js server
reads. Hiding a button for a role is a convenience; the API enforces permissions.

After an API change, regenerate the types:

```
npx openapi-typescript backend/docs/openapi.yaml -o src/lib/api-types.ts
```

## Production

- Set `API_URL`, and serve the site over HTTPS (or set `COOKIE_SECURE=false` on a private network).
- All API calls come from the Next.js server, which forwards the visitor's address in
  `X-Forwarded-For`. Set `NUM_PROXIES` in `backend/.env` to the number of proxies in front of Django,
  counting Next.js. Otherwise all users share one login limit of 10 attempts per minute.
