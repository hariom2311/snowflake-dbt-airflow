# Day 4 — Interview Solutions: Connections, Hooks, Executors, Variables & Monitoring

---

**A1** — A Connection stores endpoint + credential details (host, port, login, password, schema) for an external system, referenced by a `conn_id` string. Benefits over hardcoding:

1. Credentials never appear in DAG code (which lives in Git — readable by anyone with repo access)
2. One connection is reused by many DAGs — change it once if the password rotates
3. The password field is encrypted in the metadata DB
4. Connections can be managed by ops/infra teams without touching DAG code

---

**A2** —

| | Connection | Hook |
|---|---|---|
| What it is | Config record (host, port, creds) stored in the DB | Python class that opens the actual connection |
| Who uses it | You — referenced by `conn_id` in operators and hooks | Operators use it internally; you use it directly in `PythonOperator` |
| Example | `conn_id='my_postgres'` in `PostgresOperator` | `PostgresHook(postgres_conn_id='my_postgres').get_records(sql)` |

A Hook reads a Connection to know how to connect. A Connection without a Hook is just a config record — it doesn't do anything by itself.

---

**A3** — Airflow Variables are key-value pairs stored in the metadata DB, readable by any DAG.

**Store in Variables:**
- Target table names, schema names
- Feature flags (`enable_new_pipeline: true`)
- File paths, S3 bucket names
- Environment names (`env: prod`)

**Do NOT store in Variables:**
- Passwords, API keys, tokens — the metadata DB is not a secret manager (not encrypted at rest by default)
- Large datasets or file contents — Variables are for config, not data

---

**A4** —

| | SequentialExecutor | LocalExecutor |
|---|---|---|
| Parallelism | 1 task at a time | Multiple tasks in parallel (multiprocessing) |
| DB required | SQLite (default) | Postgres or MySQL — NOT SQLite |
| Use | Dev/testing only | Single-machine production or local dev with Postgres |

**Why SQLite + LocalExecutor doesn't work:** SQLite uses file-level locking. With `LocalExecutor`, multiple worker processes try to write to the DB simultaneously, causing lock contention and corruption. Postgres handles concurrent connections properly.

---

**A5** — Three ways to create a Connection:

1. **UI** — `http://localhost:8080` → Admin → Connections → Add. Easiest for dev.

2. **CLI:**
```bash
airflow connections add 'my_conn' --conn-type postgres --conn-host localhost ...
```

3. **Environment variable:**
```bash
export AIRFLOW_CONN_MY_CONN='postgresql://user:pass@host:5432/db'
```

**Best for production:** Environment variable (or a secret manager like HashiCorp Vault). Reasons:
- Never stored in the metadata DB
- Can be managed by infra/secrets tooling (Vault, AWS Secrets Manager)
- Works in containerised deployments without UI access
- Rotated without restarting Airflow

---

**A6** — A provider package adds support for a specific external system — it includes the Hooks, Operators, Sensors, and Connection types for that system.

Examples:
- `apache-airflow-providers-postgres` — `PostgresHook`, `PostgresOperator`
- `apache-airflow-providers-amazon` — `S3Hook`, `S3KeySensor`, `RedshiftOperator`

They are separate because:
- Airflow core would be enormous if it bundled all 70+ providers
- You install only what your pipelines need
- Providers have their own release cycles — a Snowflake provider update doesn't require an Airflow upgrade

---

**A7** — `email_on_failure=True` in `default_args` is not enough on its own. It also requires:

1. **SMTP configuration in `airflow.cfg`:**
```ini
[smtp]
smtp_host = smtp.gmail.com
smtp_port = 587
smtp_starttls = True
smtp_user = your@gmail.com
smtp_password = your_app_password
smtp_mail_from = your@gmail.com
```

2. **`email` key in `default_args`** with the recipient address:
```python
default_args = {
    'email': ['oncall@company.com'],
    'email_on_failure': True,
}
```

Without valid SMTP config, Airflow logs an error about being unable to send email but the task still shows as failed in the UI.

---

**A8** —

| | SLA | retries / retry_delay |
|---|---|---|
| What it tracks | Time — how long a task takes | Failures — how many times it has failed |
| Trigger | Task takes longer than the defined duration | Task raises an exception |
| Effect | Calls `sla_miss_callback` (and optionally sends email) | Re-runs the task after `retry_delay` |
| Task state | Does NOT fail the task — it still runs | Task is `up_for_retry` during wait, then re-executed |

A task can exceed its SLA and still succeed. SLAs are for time-based alerts ("this must finish within 1 hour"), not failure handling.

---

**A9** — Two most likely causes:

**1. The connection doesn't exist in Airflow:**
The `conn_id='my_db'` was never added. Fix: add it via UI (Admin → Connections) or CLI.

**2. The connection exists but the name doesn't match:**
DAG uses `postgres_conn_id='my_db'` but the connection was saved as `my_postgres_db`. Fix: check the exact Conn Id spelling — it's case-sensitive.

Diagnose from CLI:
```bash
airflow connections list | grep my_db
airflow connections get my_db
```

---

**A10** — Use `PostgresHook` inside a `PythonOperator`:

```python
from airflow.providers.postgres.hooks.postgres import PostgresHook

def query_orders():
    hook = PostgresHook(postgres_conn_id='my_db')
    rows = hook.get_records("SELECT order_id, customer, amount FROM orders;")
    # rows is a list of tuples: [(1, 'Alice', 1200.0), (2, 'Bob', 800.0)]
    for row in rows:
        print(f"order_id={row[0]}  customer={row[1]}  amount={row[2]}")
    return len(rows)   # can push to XCom

task = PythonOperator(task_id='query_orders', python_callable=query_orders)
```

`hook.get_records(sql)` → list of tuples
`hook.get_first(sql)` → single tuple (first row)
`hook.run(sql)` → execute INSERT/UPDATE/DDL

---

**A11** — **One change.** You update the password in the single Airflow Connection record (`my_snowflake`). All 50 DAGs reference the same `conn_id` — none of them need to change.

This is the main reason to use Connections: centralised credential management. If you had hardcoded the password in each DAG, you would have to edit 50 files.

---

**A12** — `SequentialExecutor` runs exactly one task at a time regardless of the DAG structure. The fan-out `[t1, t2, t3, t4, t5]` describes the dependency graph (which is correct) but the Executor decides HOW they run, and `SequentialExecutor` serialises everything.

**Fix:** Switch to `LocalExecutor` (requires Postgres):
```ini
# airflow.cfg
[core]
executor = LocalExecutor

[database]
sql_alchemy_conn = postgresql+psycopg2://user:pass@localhost:5432/airflow_db
```

Then run `airflow db migrate` to migrate the metadata to Postgres.

---

**A13** — Three things to check:

1. **SMTP config in `airflow.cfg`** — verify host, port, user, password are correct. Test by sending a test email from Python directly:
```python
import smtplib
server = smtplib.SMTP('smtp.gmail.com', 587)
server.starttls()
server.login('your@gmail.com', 'app_password')
```

2. **`email` key in `default_args`** — `email_on_failure=True` without an `email` list sends nowhere. Check that `'email': ['recipient@company.com']` is set.

3. **Gmail App Password** — Gmail blocks sending via your login password. You need an App Password generated under Google Account → Security → App passwords. Using your regular password gives an `SMTPAuthenticationError`.

---

**A14** —

| | `on_failure_callback` | `sla_miss_callback` |
|---|---|---|
| Set on | Individual task | DAG |
| Triggers when | Task raises an exception and fails | Task runs longer than its `sla` duration |
| Task state after | `failed` | Still running or `success` — SLA miss does NOT fail the task |
| Scope | Per-task | Applies to all tasks in the DAG that have an `sla` parameter |

**Can both trigger on the same task?** Yes — if a task takes too long (SLA miss) AND then raises an exception (failure), both callbacks are called independently. The SLA miss callback fires when the duration is exceeded; the failure callback fires when the exception is raised.

---

**A15** — Why Variables are insecure for API keys:

The Airflow metadata DB stores Variable values in plain text by default (the password field on Connections is encrypted, but Variables are not). Anyone with DB read access or Admin UI access can read the value.

**Two better alternatives:**

1. **Environment variable:**
```bash
export MY_API_KEY='secret_key'
```
```python
import os
key = os.environ.get('MY_API_KEY')
```
Never stored in the DB — only in memory at runtime.

2. **HashiCorp Vault (or AWS Secrets Manager / GCP Secret Manager):**
Configure Airflow's Secrets Backend in `airflow.cfg`:
```ini
[secrets]
backend = airflow.providers.hashicorp.secrets.vault.VaultBackend
```
Airflow fetches secrets from Vault at runtime — values never touch the metadata DB.
