# Audit report (Phase 12)

Reviewed: ML pipeline and artifacts, engine, API, database, login, frontend, Docker and configuration.

## Fixed

| Finding | Severity | Fix |
|---|---|---|
| Unlimited password guessing | High | 5 failures per address and email per minute, then 429 |
| Client address could not be trusted behind nginx | Medium | nginx overwrites `X-Forwarded-For`; Uvicorn trusts it only where configured |
| Tuned model never checked on the test set | Medium (ML) | one-time confirmation run and recorded |
| No way to reset a forgotten password | Medium | `create_user.py --reset-password` |
| Readings table showed raw floating-point values | Low | rounded to two decimals |
| Line-ending conversion could break data hashes after a Git checkout | Medium | `.gitattributes` |
| All pages and the chart library loaded at once | Low | pages load on demand (first script 252 → 112 KB compressed) |
| Unused imports; incomplete `.gitignore` | Low | cleaned |

## Open

| Finding | Risk / reason left |
|---|---|
| Pure tool-wear failures are not detected | model limitation; needs different data or a separate rule |
| HTTP Basic; password can sit in `sessionStorage` if "stay signed in" is chosen | cookie sessions need new backend design |
| scrypt cost (n=2^14) is modest | raising it slows every request while Basic auth is used |
| No current-user endpoint, so the UI shows all actions to all roles (the server enforces them) | feature gap |
| No user disable or delete; no audit log beyond alert actions | feature gap |
| Login limit is in memory, per process; one address can temporarily lock an email it targets | acceptable for one instance |
| No request size limit if the backend is exposed without nginx | keep it behind the proxy |
| `/health` shows environment and versions without login | minor disclosure |
| Feature engineering exists in both `src/preprocessing` and `src/ml` | intentional packaging boundary; a change must be made twice |
| Dashboard makes one request per machine; statistics capped at 2,000 predictions | fine for small fleets; add server analytics to scale |
| Explanation shows internal feature names (`power_w`, `strain`) | cosmetic |

## Checked, no issue found

Parameterised ORM queries (no string-built SQL from input); passwords hashed with a per-user salt and never returned
or logged; no committed secrets in the delivered files; CORS off unless configured; errors carry no stack traces;
containers run as non-root; the database is not published to the host.
