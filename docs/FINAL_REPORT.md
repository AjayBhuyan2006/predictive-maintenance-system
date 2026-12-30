# Final project report

## What was built

Data analysis and a tuned Random Forest (Phases 1–6), REST API (7), PostgreSQL persistence (8), React dashboard
(9–10), Docker setup (11), audit, tests and documentation (12).

## Assessment

| Area | Verdict | Why |
|---|---|---|
| ML quality | Good for the dataset, unproven beyond it | disciplined split and tuning, test results match CV; synthetic data; misses tool wear |
| Architecture | Good for a single-instance app | clear layers; engine reused unchanged; no queue or scaling design |
| Backend | Good | validation, roles, transactions, tests; no user management |
| Database | Good | constraints and indexes, migrations; one migration so far, no restore drill |
| Frontend | Adequate to good | all flows work and are responsive; client-side analytics; limited component tests; no formal accessibility audit |
| Security | Adequate for local use, **not ready for the public internet** | needs HTTPS and better sessions |
| Testing | Good breadth | no coverage figure, load test or CI; Docker not fully verified on official images |
| Documentation | Good | written from measured results |

**Overall:** a complete, honest portfolio-grade system. It is not a production predictive-maintenance product.

## Open issues, most important first

1. No validation on real machine data; score not calibrated.
2. Tool-wear failures are not detected.
3. HTTPS and proper sessions are required before any network deployment.
4. Not deployed; Docker on official images and Windows only partly confirmed.
5. No CI, monitoring or automated backups.

The full list is in the [audit report](AUDIT_REPORT.md); test scope is in the [test report](TEST_REPORT.md).
