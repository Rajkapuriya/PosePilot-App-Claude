# ADR-010: Tests on real PostgreSQL
**Status:** Accepted · 2026-11-28
**Context:** The schema relies on Postgres features (JSONB, partial unique indexes, `DISTINCT ON`, PL/pgSQL triggers). SQLite would hide real bugs. Docker is not available on the primary dev machine.
**Decision:** The test suite runs real Alembic migrations against PostgreSQL 16. CI uses a Postgres service container via `PP_TEST_DATABASE_URL`; locally, `pgserver` provides embedded Postgres binaries (kept running between runs because Windows cold starts can exceed its fixed 10 s startup timeout). Redis → fakeredis, S3 → moto.
**Consequences:** High-fidelity tests with no Docker requirement. The embedded Windows build lacks timezone data, so the app does not set a session TimeZone (all columns are `timestamptz` with aware UTC datetimes).
