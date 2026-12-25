# FinanceConnect

**All records are fictional. Never enter real financial or banking information.**

A responsive portfolio project for personal finance built with Python, Flask, Flask-SQLAlchemy, SQLite, HTML, CSS and vanilla JavaScript. All sample names and transactions are fictional. No bank connection, cloud account or external chart service is involved.

## Run locally

Use Python 3.9 or newer. For public hosting, choose a currently supported Python release. The frontend needs no build tools. From the FinanceConnect folder on macOS or Linux, run the following commands for a fresh installation.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

On Windows PowerShell, create the environment with `py -m venv .venv` and activate it with `.\.venv\Scripts\Activate.ps1`. The remaining Python commands are the same.

Open [FinanceConnect](http://127.0.0.1:5050). Stop the server with Ctrl+C. On subsequent launches, use the existing environment and run `.venv/bin/python app.py` on macOS or Linux.

The first startup creates `instance/finance.db`, sets up the tables and seeds 12 months ending in the current month. The data stays fixed after initialization. If a later month looks empty, select an earlier month. For a completely fresh local database, stop the server and move the database to a backup filename inside `instance/` before restarting. This also disconnects all existing sandboxes.

## Explore the app

- The public demo is read-only. **Start sandbox** copies the demo into a private workspace for this browser session. Use a different browser profile to try a second visitor. **Delete sandbox** discards the copy immediately.
- Select a month to update the dashboard, transactions, budgets and reports. Change the chart range, hover over points for values or select a month on the chart. Select a spending category to see matching transactions.
- Add, edit or delete transactions. Each fixed category determines whether the amount is income or an expense. Search descriptions or filter by category and type within the selected month.
- Set one spending plan per expense category per month. Actuals include all recorded expenses for that month, including unplanned categories and future dates.
- Edit the saved amount on a goal to track progress. Goals are independent of the transaction ledger.
- The loan term defaults to five years. Select **Years** for 1–50 whole years or **Months** for 1–600 whole months. The UI multiplies years by 12 before calling the API. Drag the chart slider to compare cumulative principal paid, cumulative interest paid and remaining balance at any month.
- The loan calculator assumes a fixed annual percentage rate divided by 12, monthly payments, no fees and no extra payments. Interest rounds half up to cents each month. The last payment clears the remaining balance.
- Reports show planned and actual expenses and the monthly ledger. CSV exports contain the selected month's transactions with positive USD amounts and a separate type column.

## Tests

```sh
.venv/bin/python -m pytest -q
```

The tests use independent in-memory SQLite databases. They cover demo protection, CSRF, isolation, expiry, transaction CRUD, validation, duplicate budgets, goals, CSV and loan calculations.

## Architecture

Flask serves a single HTML shell. Hash navigation switches views without reloading. JavaScript fetches workspace data from the same origin and calculates monthly income, expense totals and budget progress in integer cents. Net cash flow equals income less expenses. The server validates writes, performs loan calculations and generates CSV files.

Each transaction, budget and goal belongs to one workspace through a foreign key. Transactions and budgets also refer to shared categories. A unique constraint permits one budget per workspace, month and category. The server determines workspace ownership from the session and ignores any client-supplied ownership fields.

## Where to study the code

| File | Purpose |
| --- | --- |
| app.py | Local server entry point |
| finance/__init__.py | App factory, session configuration and SQLite foreign keys |
| finance/models.py | Workspace, category, transaction, budget and goal relationships |
| finance/seed.py | Database initialization and fictional data |
| finance/routes.py | Workspace checks, validation, REST endpoints and export |
| finance/calculations.py | Integer validation and Decimal loan arithmetic |
| templates/index.html | Page shell and editor dialog |
| static/app.js | Routing, forms, cent-based totals, SVG chart and API requests |
| static/repayment.js | Interactive SVG repayment chart and month slider |
| static/style.css | Responsive layout and theme |
| tests/test_app.py | Backend test examples |

## REST API

Call `GET /api/state` to read the current workspace, categories and CSRF token. Keep the session cookie and send the token in the `X-CSRF-Token` header for every POST, PUT and DELETE. Reload state after switching workspaces because the session rotates. Send JSON for record writes and loan calculations.

| Method and path | Purpose |
| --- | --- |
| POST or DELETE /api/sandbox | Create a copy or destroy the current copy |
| GET or POST /api/{collection} | List or create records |
| GET, PUT or DELETE /api/{collection}/{id} | Read, replace or delete one record |
| POST /api/loan | Calculate a schedule without saving it |
| GET /api/report.csv?month=2026-12 | Download a month of transactions |

Example JSON payloads for each collection and the calculator follow. Use category IDs from state.

```json
{
  "transactions": {"day":"2026-12-03","name":"Willow Market","category_id":4,"cents":4299},
  "budgets": {"month":"2027-01","category_id":4,"cents":60000},
  "goals": {"name":"Trip","saved":35000,"cents":200000},
  "loan": {"cents":2500000,"basis_points":650,"months":60}
}
```

Send only the inner object to the corresponding endpoint. Money is stored as integer US cents. The annual interest rate uses basis points, so 650 means 6.50%.

### Responses and validation

- State returns `demo`, `csrf`, `today`, `categories`, `transactions`, `budgets` and `goals`. Collection reads return arrays. Item reads and successful writes return one record with an integer ID. PUT requires the full set of editable fields.
- Monetary inputs must be integer cents from 1 to 100,000,000,000. Saved amounts can be zero up to the goal target. Names contain 1–80 printable characters. Dates use YYYY-MM-DD and months use YYYY-MM.
- The calculator accepts 0–10,000 basis points and a term in months. The result includes `payment`, total `interest` and a `schedule` array with month, principal, interest, payment and balance. The API rejects payments that would round to zero.
- Creates return 201. Sandbox switches and deletions return 204. Typical failures include 400 for invalid input, 403 for session or demo restrictions, 404 for inaccessible IDs, 409 for conflicting budgets or active sandboxes, 413 for payloads over 16 KiB, 415 for missing JSON content type and 429 for capacity limits. API validation errors include an `error` message.

## Session and deployment settings

The default local mode uses an ignored signing key in `instance/session.key` unless SECRET_KEY is set. Keep this file private. Rotating the key invalidates existing cookies. The application reads process environment variables directly. Use .env.example as a reference and keep real values out of source control.

| Variable | Purpose |
| --- | --- |
| FINANCE_ENV | Defaults to local. Set to production for public hosting. |
| SECRET_KEY | Required in production. Use a random, persistent value of at least 32 characters shared by all workers. Generate one privately with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| TRUSTED_HOSTS | Required in production. Comma-separated hostnames without URL schemes or paths. |
| HTTPS_ONLY | Set to 1 to enable Secure cookies in local HTTPS testing. Production always enables them. |

Production mode requires debug off, uses a Secure host-only session cookie and sends HTTP Strict Transport Security. Both modes use signed HttpOnly, SameSite=Lax cookies, CSRF tokens, a content security policy and no-store responses. Sessions are browser-based. Anyone using the same browser profile shares the workspace.

A sandbox expires 24 hours after creation even with continued activity. Access ends at expiry. Rows are removed during the next successful sandbox creation or deletion. Clearing cookies loses access to the copy. The default limits are 200 active sandboxes and 2,000 records per collection per copy, including seeded records. SQLite serializes writes.

### Before public hosting

1. Configure production variables through the host's secret manager. Keep debug and the interactive debugger disabled.
2. Serve the WSGI entry point `app:app` through a production WSGI server behind HTTPS. Use the Flask development server only for local testing.
3. Use a single instance with a persistent, writable local volume for `instance/`. Initialize the database once before starting concurrent workers. SQLite and automatic table creation suit a small portfolio demo. Schema changes require a migration plan.
4. Configure request rate limits at the hosting edge, especially for sandbox creation and loan calculations. Monitor disk usage and error rates. Capacity limits alone cannot prevent one visitor from consuming all available sandboxes.
5. Run the tests and verify the actual host, TLS, cookie settings and isolation in a staging environment before launch. Review staged files for credentials. The ignore rules cover local environments, database files, temporary files and signing keys.
