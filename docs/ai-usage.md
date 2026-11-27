# AI Usage

AI coding tools assisted with architecture, implementation drafts,
database migrations, tests, troubleshooting, and documentation.

## Issues and corrections

- Duplicate imports from a generated script: corrected the imports.
- Deprecated TestClient usage: switched to HTTPX ASGITransport.
- Finalization write ordering: flushed procedure decisions before
  finalizing the parent authorization.
- Destructive test cleanup: introduced disposable PostgreSQL databases.

## Verification

178 automated tests and 20 end-to-end workflow checks passed.
Migration round-trip verification, Ruff checks, and GitHub Actions
also passed.

