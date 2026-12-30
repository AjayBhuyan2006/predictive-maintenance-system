# Test report

Run on 2026-12-30, Linux, Python 3.12, PostgreSQL 16, Node 22, headless Chromium. All data was synthetic.

| Suite | Result | Covers |
|---|---|---|
| `pytest` | 224 passed, 0 failed | model loading and integrity, validation, preprocessing, reproducibility, thresholds, output schema, API status codes, transactions, pagination, filters, roles, login limit |
| `npm test` (Vitest, React Testing Library) | 7 passed | protected route, form validation, search and empty state, error state, safe error messages, table rendering (services mocked) |
| `scripts/e2e_check.py` (Playwright) | 18 passed | login to alert resolution through the real API and database, errors, CORS |
| Docker checks | passed on stand-in images | build, start, health, prediction, persistence across restart and `down`/`up`, non-root, login limit |
| `npm run build` | type check and build passed | |
| `pip-audit` (image requirements), `npm audit` | no known vulnerabilities | |

**Docker caveat:** the test machine could not reach Docker Hub, so this run used locally built Ubuntu-based
stand-ins for the four base images. Separately, the project owner built both images from the official base images
on Windows and reported the database and backend healthy; the frontend then needed a different port because 8080
was taken. A complete run on the official images has not been verified.

**Not covered:** line coverage was not measured; no load or soak test; no penetration test; one browser engine;
the request-timeout message and the error boundary are not exercised automatically; no CI pipeline.

## Performance (one local machine, no concurrency, median / 95th percentile of 20 calls)

| Request | ms |
|---|---|
| Health | 2 / 3 |
| List machines, including password check | 52 / 53 |
| Submit reading (predict and store) | 90 / 93 |
| Explanation | 125 / 160 |

With 100,000 stored predictions, history pages answered in 54–93 ms (single calls). About 50 ms of each
authenticated request is deliberate password hashing.
