# FinanceConnect

[**Open the live demo on Render**](https://financeconnect.onrender.com/)

FinanceConnect is a responsive personal finance dashboard for exploring cash flow, planning budgets and comparing loan payments. It uses Python, Flask, Flask-SQLAlchemy, SQLite, HTML, CSS and vanilla JavaScript.

**All records are fictional. Never enter real financial or banking information.**

## Project features

| Feature | What you can do |
| --- | --- |
| Dashboard | Compare monthly income, expenses and net cash flow. Select a chart point to change months or a spending category to see its transactions. |
| Transactions | Create, edit and delete entries in a sandbox. Search descriptions and filter by category or transaction type. |
| Monthly budgets | Compare planned and actual spending by category. Totals include unplanned expenses and future entries in the selected month. |
| Savings goals | Update saved amounts and track progress independently of the transaction ledger. |
| Loan calculator | Enter a term in years or months. Explore monthly payments, an amortization schedule and an interactive chart of principal paid, interest paid and remaining balance. |
| Reports | Review monthly spending and export the ledger as CSV. Each row includes a positive USD amount and a separate income or expense type. |

## Try the demo and sandbox

The public demo is read-only. Select **Start sandbox** to edit an isolated copy of the fictional records. Select **Delete sandbox** to discard your changes and return to the demo.

- **Changes last up to 24 hours.** Activity does not extend the deadline. Render Free uses temporary storage, so a service spin-down, restart or redeploy can erase changes sooner.
- **Access depends on your browser cookie.** Tabs in the same browser profile share a sandbox. Clearing cookies removes access. Use a separate browser profile to try a second visitor session.
- **There is no recovery after a reset.** Start a new sandbox to get a fresh copy. Export the monthly CSV before leaving if you want to keep a transaction list.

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

## Automated tests

**27 automated backend tests passed locally** with pytest. Run the suite from the activated virtual environment.

```sh
python -m pytest -q
```

The suite uses isolated in-memory and temporary SQLite databases. It covers read-only demo protection, sandbox isolation and expiry, recovery after a Render storage reset, production settings, CSRF checks, transaction management, input validation, budgets, goals, CSV exports and loan calculations.

## Architecture

Flask serves a single HTML shell. Hash navigation switches views without reloading. JavaScript fetches workspace data from the same origin and calculates monthly income, expense totals and budget progress in integer cents. Net cash flow equals income less expenses. The server validates writes, performs loan calculations and generates CSV files.

The loan calculator converts whole years to months and accepts terms from 1 to 600 months. It assumes a fixed annual rate divided by 12, monthly payments, no fees and no extra payments. Monthly interest rounds half up to cents. The final payment clears the remaining balance.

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
| TRUSTED_HOSTS | Comma-separated additional hostnames without schemes or paths. Required in production only when RENDER_EXTERNAL_HOSTNAME is absent. |
| HTTPS_ONLY | Set to 1 to enable Secure cookies in local HTTPS testing. Production always enables them. |

Production mode requires debug off, uses a Secure host-only session cookie and sends HTTP Strict Transport Security. Both modes use signed HttpOnly, SameSite=Lax cookies, CSRF tokens, a content security policy and no-store responses. Sessions are browser-based. Anyone using the same browser profile shares the workspace.

The default limits are 200 active sandboxes and 2,000 records per collection per copy, including seeded records. Expired copies become inaccessible immediately. The next successful sandbox creation or deletion removes their rows. SQLite serializes writes.

## Render deployment

The [live website](https://financeconnect.onrender.com/) runs as a Render Free Python web service. To reproduce the deployment, connect the repository, select branch `main` and leave Root Directory blank.

| Setting | Value |
| --- | --- |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn --workers 1 --bind 0.0.0.0:$PORT app:app` |
| Health Check Path | `/` |
| FINANCE_ENV | `production` |
| SECRET_KEY | Generate a private random value in the Render dashboard with at least 32 characters. Keep it stable across restarts. |

Render provides PORT and RENDER_EXTERNAL_HOSTNAME. The app trusts that exact hostname automatically. For custom domains, add TRUSTED_HOSTS containing only the extra hostnames. Keep debug off. Render redirects HTTP to HTTPS and terminates TLS before forwarding requests to Gunicorn. Production mode always enables Secure cookies and HSTS. No HTTPS_ONLY setting or certificate files are needed.

Gunicorn imports the Flask object named app from app.py. The application creates the SQLite tables and seeds fictional records on first startup. A single worker keeps startup and writes simple. No manual database command or external database URL is needed.

If the SQLite file disappears, the next startup rebuilds the fictional demo. The app rejects stale edits and returns the visitor to read-only mode. See [sandbox limitations](#try-the-demo-and-sandbox) for details.

After deployment, verify the HTTPS URL, cookie settings and any custom hostnames. Consider edge rate limits for sandbox creation and loan requests. Capacity limits alone cannot prevent a visitor from consuming all sandboxes.

See [Render web services](https://render.com/docs/web-services), [provided environment variables](https://render.com/docs/environment-variables) and [free instance limits](https://render.com/docs/free).
