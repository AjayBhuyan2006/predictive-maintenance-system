# API

Base path `/api/v1`. Interactive documentation: <http://127.0.0.1:8000/docs>.

## Login and roles

Every endpoint except `/health` uses HTTP Basic (email and password; in Swagger click **Authorize**).
Users are created with `create_user.py`, or, when `PM_ALLOW_REGISTRATION=true`, through
`POST /auth/register` (`name`, `email`, `password`; no login; always a viewer; 10 attempts per address per hour). Basic sends the password with each request, so use HTTPS for anything
beyond your own computer. Five failed logins per address and email in a minute are answered with 429.

| Role | May |
|---|---|
| viewer | read everything, request explanations |
| operator | also submit readings and ad-hoc predictions, change alert status |
| admin | also create, update and retire machines |

All users see all machines; there is no per-user ownership.

## Endpoints

| Method and path | Role | Success | Notes |
|---|---|---|---|
| `GET /health` | none | 200 | 503 if the model or database is unusable |
| `GET /model/info` | viewer | 200 | |
| `POST /machines` | admin | 201 | 409 duplicate code |
| `GET /machines` | viewer | 200 | `status`, `machine_type`, `include_deleted` |
| `GET /machines/{machine_id}` | viewer | 200 | |
| `PUT /machines/{machine_id}` | admin | 200 | replaces all fields |
| `DELETE /machines/{machine_id}` | admin | 204 | soft delete |
| `POST /machines/{machine_id}/readings` | operator | 201 | returns reading, prediction, alert |
| `GET /machines/{machine_id}/readings` | viewer | 200 | `from`, `to` (recorded time) |
| `GET /readings/{reading_id}` | viewer | 200 | reading and prediction |
| `GET /predictions` | viewer | 200 | `machine_id`, `risk_level`, `from`, `to` |
| `GET /machines/{machine_id}/predictions` | viewer | 200 | `risk_level`, `from`, `to` |
| `POST /predictions` | operator | 201 | ad hoc, no machine, no alert |
| `POST /predictions/explain` | viewer | 200 | not stored |
| `GET /predictions/{prediction_id}` | viewer | 200 | |
| `GET /alerts` | viewer | 200 | `status`, `severity`, `machine_id` |
| `GET /alerts/{alert_id}` | viewer | 200 | |
| `PATCH /alerts/{alert_id}/status` | operator | 200 | `{"status": "acknowledged"}` or `"resolved"` |

Lists take `limit` (1–100, default 20) and `offset`, and return `{"items", "total", "limit", "offset"}`, newest first
(machines by ID). `from` and `to` need a time zone, e.g. `2026-12-01T00:00:00Z`.

Errors: `{"error": {"code", "message", "details"}}` with 401, 403, 404, 409, 422, 429 (too many failed logins; see `Retry-After`), 500 or 503.

## Submitting a reading

```json
{"air_temperature_k": 298.1, "process_temperature_k": 308.6, "rotational_speed_rpm": 1551,
 "torque_nm": 42.8, "tool_wear_min": 0}
```

Optional: `recorded_at` (default now) and `objective` (`A`, `B`, `C`). The machine type comes from the machine.
The reading, prediction and alert are saved together or not at all. Retrying a request stores a second reading.

## Alerts

Raised when the model predicts a failure (`predicted_failure`) or the risk reaches `PM_ALERT_MIN_RISK_LEVEL`
without a failure prediction (`elevated_risk`). While one is open or acknowledged, the same type on the same machine
increases `occurrence_count` and can raise, but never lower, the severity. Resolved is final; a new occurrence opens a
new alert. A backdated reading can also raise an alert.
