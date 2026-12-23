# API guide for the frontend

Interactive documentation: `/api/docs/` (Swagger) and `/api/redoc/`. Machine-readable:
`/api/schema/`, also saved as [openapi.yaml](openapi.yaml). To generate TypeScript types:

```
npx openapi-typescript backend/docs/openapi.yaml -o lib/api-types.ts
```

Everything below is under `/api/v1`. Paths end with a slash.

## Signing in

1. `POST /auth/login/` with `{"username", "password"}` returns `{"access", "refresh"}`.
2. Send `Authorization: Bearer <access>` with every request. It lasts 15 minutes.
3. On a 401, `POST /auth/refresh/` with `{"refresh"}` returns a new `access`. The refresh token lasts
   7 days.
4. `GET /auth/me/` returns the user and their `role`.

Login allows 10 attempts per minute per address, then returns 429.

| Role | May |
|---|---|
| `admin` | Everything, including devices, synchronization and audit logs |
| `hr` | Read; manage employees, departments, schedules, faces, cards and PINs; assign people to devices |
| `viewer` | Read |
| `integration` | Only push device events. For machines, not people |

Accounts are created in the Django admin (`/admin/`).

## Conventions

- **Times** are ISO 8601 in UTC (`2026-12-23T04:00:00Z`). `attendance_date` and `date` are local
  working days, so do not convert them.
- **Lists** return `{"count", "next", "previous", "results"}`. Use `page` and `page_size` (default 25,
  at most 200), and `ordering` and `search` where Swagger lists them.
- **Updates** use `PATCH`; send only what changes.
- **Errors** always look like this. `errors` is filled only for 400:

```json
{"code": "validation_error", "message": "The request is invalid.", "errors": {"employee_code": ["employee with this employee code already exists."]}}
```

| Status | Meaning |
|---|---|
| 202 | Accepted; a device is updated in the background. Poll the status |
| 400 | Validation failed; show `errors` next to the fields |
| 401 | Token missing or expired |
| 403 | The role is not allowed to do this |
| 404 | Not found |
| 409 | Conflicts with the current state, for example enrolling a face before uploading it |
| 429 | Too many login attempts |

## Endpoints

| Method and path | Purpose |
|---|---|
| **Account** | |
| `POST /auth/login/`, `POST /auth/refresh/` | Get and renew tokens |
| `GET PATCH /auth/me/` | Own profile |
| **Employees** | |
| `GET POST /employees/`, `GET PATCH /employees/{id}/` | List, search, create, update |
| `POST /employees/{id}/deactivate/`, `…/activate/` | Leaving and returning. Deactivating removes the person from every device |
| `GET POST /departments/`, `GET PATCH DELETE /departments/{id}/` | Departments |
| `GET POST /schedules/`, `GET PATCH DELETE /schedules/{id}/` | Working hours and check-in/out windows |
| **Devices** | |
| `GET POST /devices/`, `GET PATCH /devices/{id}/` | Register and edit. Retire one with `{"is_active": false}` |
| `POST /devices/{id}/test-connection/` | Signs in to the device; takes up to about 20 seconds |
| `GET /devices/{id}/status/` | Connection, listener and last synchronization |
| `POST /devices/{id}/sync/` | Send outstanding people and fetch new events |
| `GET POST /devices/{id}/users/`, `DELETE /devices/{id}/users/{employee_id}/` | Who may use this device |
| `GET /sync-logs/`, `GET /sync-logs/{id}/` | Synchronization history |
| **Credentials** | |
| `GET PUT DELETE /employees/{id}/face/` | Face photo. Upload as `multipart/form-data`, field `image` |
| `POST /devices/{id}/capture-face/` | Photograph the person in front of the device, before the employee exists. Waits up to 20 seconds; 409 when nobody is scanned |
| `POST /employees/{id}/face/enroll/` | Put the face on devices: `{"devices": [1]}` |
| `GET POST /employees/{id}/cards/`, `DELETE …/cards/{card_id}/` | RFID cards |
| `GET PUT DELETE /employees/{id}/pin/` | PIN; reading only tells whether one is set |
| `GET /employees/{id}/enrollments/` | Status of each credential on each device |
| **Attendance** | |
| `GET /attendance/records/`, `GET /attendance/records/{id}/` | Punches; filter by date, employee, department, device |
| `GET /employees/{id}/attendance/` | One person's history |
| `GET /attendance/summary/daily/?date=2026-12-23` | One row per employee for a day |
| `GET /attendance/summary/monthly/?month=2026-12` | Totals per employee for a month |
| `POST /attendance/sync/` | Fetch up to 31 days of history from a device |
| **Events and audit** | |
| `GET /device-events/`, `GET /device-events/{id}/` | Everything devices reported, including failures |
| `POST /device-events/ingest/` | For an on-site bridge, not for the frontend |
| `GET /audit-logs/` | Who changed what (admin) |

## Typical flows

**Enroll a new employee**

1. `POST /employees/` with `employee_code` and `full_name`.
2. `PUT /employees/{id}/face/` with a JPEG or PNG up to 5 MB, one face, looking at the camera.
3. `POST /employees/{id}/face/enroll/` with the device IDs. This also assigns the person to them.
4. Poll `GET /employees/{id}/enrollments/` every few seconds until no `status` is `pending`.

**Enroll a new employee, scan first**

1. `POST /devices/{id}/capture-face/` while the person faces the device. It answers with an `id`.
2. `POST /employees/` with the details and that `id` as `face_capture`, within 30 minutes. This stores
   the face and puts the person on the device that took it.
3. Poll the enrollments as above.

| `status` | Show |
|---|---|
| `pending` | Waiting; an offline device keeps this until it returns |
| `synced` | On the device |
| `failed` | Refused; `message` has the reason, for example no face found in the photo |
| `removing` | Not yet removed. The credential may still work, so do not show it as gone |
| `removed` | Gone from the device |

Cards and PINs go to every device the employee is assigned to. For someone without a face, assign them
with `POST /devices/{id}/users/`.

**Device page:** `status` is `unknown`, `online`, `offline` or `auth_failed`. After `auth_failed`, all
background work stops so that the device does not lock its account. It resumes once the password is
corrected or a connection test succeeds. Changing `host` or `username` also requires `password`.

**Unrecognized people:** `GET /device-events/?processing=unknown_user` lists people whom a device knows
but this system does not. Assign them with `POST /devices/{id}/users/` using that `device_user_id`, then
run `POST /attendance/sync/` for the period to credit their punches.

## Reading attendance

`direction` is `in`, `out` or `unspecified`. It comes from the device's `direction_mode` and is never
guessed by alternating.

| `direction_mode` | Meaning |
|---|---|
| `unspecified` | One device for everything: first punch is the check-in, last the check-out |
| `entry`, `exit` | Every punch on this device is a check-in, or a check-out |
| `device` | Use the direction the device reports |
| `schedule` | Decide by the time windows of the employee's schedule |

In summaries, `status` is `present`, `incomplete` (check-in or check-out missing), `absent` or
`day_off`. `worked_minutes` runs from the first check-in to the last check-out, breaks included.
Employees without a schedule are expected every day and are never late.
