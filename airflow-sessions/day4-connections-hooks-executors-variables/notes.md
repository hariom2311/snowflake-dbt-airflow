# Day 4 — Connections, Hooks, Executors, Variables & Secrets, Monitoring

## What You Will Learn

1. **Connections** — how Airflow stores and manages credentials to external systems
2. **Hooks** — low-level interface that operators use to talk to external systems
3. **Executors** — how Airflow scales from local dev to production (Local, Celery, Kubernetes)
4. **Variables & Secrets** — parameterising DAGs without hardcoding values
5. **Monitoring, Alerts & SLAs** — email on failure, SLA miss, debugging failed runs
6. **Setup steps** — install Postgres (Docker), configure LocalExecutor, create real Connections

---

## Concept 1 — Connections

### What is a Connection?

A **Connection** stores credentials and endpoint details for an external system (database, API, cloud storage). Instead of hardcoding passwords in DAG files, you store them once in Airflow and reference them by a **connection ID**.

```
DAG file                 Airflow Connections       External System
──────────               ────────────────────      ───────────────
PostgresOperator  ─────▶  conn_id='my_postgres' ─▶  Postgres DB
  conn_id=              host, port, schema,          at host:5432
  'my_postgres'         login, password
```

### Why connections matter

- Credentials never appear in DAG code (which is in Git)
- One connection can be reused across many DAGs
- Connection details can be changed without touching DAG code
- Supports 30+ connection types: Postgres, MySQL, Snowflake, S3, HTTP, SFTP, Slack, etc.

### Connection fields

| Field | Example | What it means |
|---|---|---|
| `Conn Id` | `my_postgres` | The name your DAG code references |
| `Conn Type` | `Postgres` | Tells Airflow which Hook/Operator to use |
| `Host` | `localhost` | Hostname or IP of the external system |
| `Schema` | `airflow_demo` | Database name (for DB connections) |
| `Login` | `airflow_user` | Username |
| `Password` | `airflow_pass` | Password (stored encrypted) |
| `Port` | `5432` | Port number |
| `Extra` | `{"sslmode": "require"}` | JSON for additional driver options |

### Creating a Connection — 3 ways

**1. UI (easiest for dev):**
`http://localhost:8080` → Admin → Connections → ➕ Add

**2. CLI:**
```bash
airflow connections add 'my_postgres' \
  --conn-type 'postgres' \
  --conn-host 'localhost' \
  --conn-schema 'airflow_demo' \
  --conn-login 'airflow_user' \
  --conn-password 'airflow_pass' \
  --conn-port 5432
```

**3. Environment variable (best for production/CI):**
```bash
export AIRFLOW_CONN_MY_POSTGRES='postgresql://airflow_user:airflow_pass@localhost:5432/airflow_demo'
```
Airflow auto-detects env vars prefixed with `AIRFLOW_CONN_` and uppercased conn_id.

---

## Concept 2 — Hooks

### What is a Hook?

A **Hook** is the low-level Python class that actually opens a connection to an external system. Operators use hooks internally — you rarely write hook code directly unless building a custom operator.

```
Operator (high level)     Hook (low level)        External System
─────────────────────     ────────────────        ───────────────
PostgresOperator     ───▶ PostgresHook       ───▶ Postgres DB
HttpSensor           ───▶ HttpHook           ───▶ REST API
S3KeySensor          ───▶ S3Hook             ───▶ AWS S3
```

### When you USE a hook directly

When you need low-level access inside a `PythonOperator` — for example, running a custom query and getting results back as Python objects:

```python
from airflow.providers.postgres.hooks.postgres import PostgresHook

def query_postgres():
    hook = PostgresHook(postgres_conn_id='my_postgres')
    records = hook.get_records("SELECT count(*) FROM orders")
    print(f"Order count: {records[0][0]}")

task = PythonOperator(task_id='query_postgres', python_callable=query_postgres)
```

### Common Hooks

| Hook | Package | Use for |
|---|---|---|
| `PostgresHook` | `apache-airflow-providers-postgres` | Postgres queries, `get_records`, `run` |
| `MySqlHook` | `apache-airflow-providers-mysql` | MySQL queries |
| `SnowflakeHook` | `apache-airflow-providers-snowflake` | Snowflake queries |
| `S3Hook` | `apache-airflow-providers-amazon` | S3 upload, download, check existence |
| `HttpHook` | `apache-airflow-providers-http` | REST API calls |
| `SlackHook` | `apache-airflow-providers-slack` | Send Slack messages |

### Installing providers

Hooks and their operators are in **provider packages** — install only what you need:

```bash
pip install apache-airflow-providers-postgres
pip install apache-airflow-providers-amazon
pip install apache-airflow-providers-http
pip install apache-airflow-providers-slack
```

---

## Concept 3 — Executors

### What is an Executor?

The **Executor** decides how and where tasks run. The Scheduler sends tasks to the Executor; the Executor does the actual execution.

### Executor types

| Executor | Parallelism | Use when | Requires |
|---|---|---|---|
| `SequentialExecutor` | 1 task at a time | Never in real use — only SQLite testing | Nothing extra |
| `LocalExecutor` | Multiple tasks in parallel (multiprocessing) | Local dev, single-machine prod | Postgres (not SQLite) |
| `CeleryExecutor` | Tasks distributed across multiple workers | Multi-machine production | Postgres + Redis |
| `KubernetesExecutor` | Each task in its own pod | Cloud-native production | Kubernetes cluster |

### How to check your current executor

```bash
airflow config get-value core executor
# or
grep "executor" $AIRFLOW_HOME/airflow.cfg
```

Default on a fresh install: `SequentialExecutor` (because SQLite).

---

## Concept 4 — Setup: Switch to LocalExecutor + Postgres

The default SQLite + SequentialExecutor only runs one task at a time and can corrupt under load. For anything real, switch to **Postgres + LocalExecutor**.

### Step 1 — Install Docker (if not already installed)

**Windows:**
Download Docker Desktop from `https://www.docker.com/products/docker-desktop/`
Install → restart → open Docker Desktop → wait for it to start.

Verify:
```powershell
docker --version
# Docker version 24.x.x
```

> Docker Desktop on Windows uses WSL2 internally. Make sure WSL2 is set up (Day 1).

### Step 2 — Start a Postgres container

Run this in PowerShell (Windows) or WSL terminal:

```bash
docker run -d \
  --name airflow-postgres \
  -e POSTGRES_USER=airflow_user \
  -e POSTGRES_PASSWORD=airflow_pass \
  -e POSTGRES_DB=airflow_db \
  -p 5432:5432 \
  postgres:15
```

Verify it is running:
```bash
docker ps
# Should show: airflow-postgres   Up X seconds   0.0.0.0:5432->5432/tcp
```

### Step 3 — Install the Postgres provider for Airflow

Inside WSL with your Airflow venv activated:

```bash
source /mnt/c/Users/hariom/Downloads/snowflake-dbt-airflow/airflow-project/airflow-env/bin/activate
pip install apache-airflow-providers-postgres psycopg2-binary
```

### Step 4 — Update airflow.cfg

Open `airflow-project/airflow-home/airflow.cfg` and change two lines:

```ini
[core]
executor = LocalExecutor

[database]
sql_alchemy_conn = postgresql+psycopg2://airflow_user:airflow_pass@localhost:5432/airflow_db
```

> `airflow.cfg` is excluded from git (in `.gitignore`) so this change is local only.

### Step 5 — Re-initialise the database

```bash
export AIRFLOW_HOME=/mnt/c/Users/hariom/Downloads/snowflake-dbt-airflow/airflow-project/airflow-home

airflow db migrate
```

Airflow creates all its tables in the new Postgres database.

### Step 6 — Re-create admin user

The old SQLite user is gone — create again:

```bash
airflow users create \
  --username admin --firstname Admin --lastname User \
  --role Admin --email admin@example.com --password admin
```

### Step 7 — Start Airflow (same as before)

```bash
airflow scheduler &
airflow webserver --port 8080
```

Verify LocalExecutor is active:
```bash
airflow config get-value core executor
# Expected: LocalExecutor
```

Now tasks can run **in parallel** — multiple tasks execute simultaneously instead of one at a time.

---

## Concept 5 — Add a Real Postgres Connection

With Postgres running in Docker, create a connection so DAGs can query it.

### Step 1 — Create a demo database and table

Connect to Postgres from WSL:

```bash
docker exec -it airflow-postgres psql -U airflow_user -d airflow_db
```

Inside psql:

```sql
-- Create a demo schema
CREATE TABLE orders (
    order_id   SERIAL PRIMARY KEY,
    customer   VARCHAR(100),
    product    VARCHAR(100),
    amount     NUMERIC(10,2),
    status     VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

-- Insert sample data
INSERT INTO orders (customer, product, amount, status) VALUES
  ('Alice',  'Laptop',  1200.00, 'delivered'),
  ('Bob',    'Phone',    800.00, 'pending'),
  ('Diana',  'Laptop',  1200.00, 'returned'),
  ('Eve',    'Phone',    800.00, 'delivered');

SELECT * FROM orders;
\q
```

### Step 2 — Add the Connection in Airflow UI

`http://localhost:8080` → Admin → Connections → ➕

| Field | Value |
|---|---|
| Conn Id | `demo_postgres` |
| Conn Type | `Postgres` |
| Host | `localhost` |
| Schema | `airflow_db` |
| Login | `airflow_user` |
| Password | `airflow_pass` |
| Port | `5432` |

Click **Save**.

### Step 3 — Or add via CLI

```bash
airflow connections add 'demo_postgres' \
  --conn-type 'postgres' \
  --conn-host 'localhost' \
  --conn-schema 'airflow_db' \
  --conn-login 'airflow_user' \
  --conn-password 'airflow_pass' \
  --conn-port 5432
```

Verify:
```bash
airflow connections get demo_postgres
```

---

## Concept 6 — Variables & Secrets

### Airflow Variables

**Variables** store key-value pairs in the metadata DB — reusable config values that DAGs can read without hardcoding.

```
Use for: target table names, file paths, feature flags, environment names
Do NOT use for: passwords, API keys — use Secrets for those
```

**Create a Variable — 3 ways:**

UI: Admin → Variables → ➕
```
Key:   target_schema
Value: analytics
```

CLI:
```bash
airflow variables set target_schema analytics
airflow variables set max_retries 3
airflow variables set config '{"env": "dev", "notify": true}'   # JSON supported
```

**Read a Variable in a DAG:**
```python
from airflow.models import Variable

def my_task():
    schema = Variable.get('target_schema')                        # returns string
    config = Variable.get('config', deserialize_json=True)        # returns dict
    retries = int(Variable.get('max_retries', default_var=3))     # with default
    print(f"Loading to schema: {schema}")
```

**List all variables:**
```bash
airflow variables list
```

### Environment Variables

For non-secret config, plain environment variables work too:

```bash
export MY_SCHEMA=analytics
```

```python
import os
schema = os.environ.get('MY_SCHEMA', 'default_schema')
```

### Secrets — keeping credentials out of the metadata DB

For passwords and API keys, the metadata DB is not ideal (it's not encrypted by default). Options:

**Option 1 — Environment variable (simplest):**
```bash
export AIRFLOW_CONN_MY_POSTGRES='postgresql://user:pass@host:5432/db'
export MY_API_KEY='secret_key_here'
```

**Option 2 — `.env` file (local dev):**
```
# airflow-project/.env  (never commit this file)
AIRFLOW_CONN_DEMO_POSTGRES=postgresql://airflow_user:airflow_pass@localhost:5432/airflow_db
MY_SECRET_API_KEY=abc123
```

Load in WSL:
```bash
set -a && source /mnt/c/Users/hariom/Downloads/snowflake-dbt-airflow/airflow-project/.env && set +a
```

**Option 3 — HashiCorp Vault (production):**
Free open-source secret backend. Airflow has native integration via `airflow.cfg`:
```ini
[secrets]
backend = airflow.providers.hashicorp.secrets.vault.VaultBackend
backend_kwargs = {"connections_path": "airflow/connections", "variables_path": "airflow/variables", "url": "http://vault:8200", "token": "your_token"}
```

---

## Concept 7 — Monitoring, Alerts & SLAs

### Email alerts on task failure

Add email config to `airflow.cfg`:

```ini
[smtp]
smtp_host = smtp.gmail.com
smtp_starttls = True
smtp_ssl = False
smtp_user = your_email@gmail.com
smtp_password = your_app_password   # Gmail app password, not your login password
smtp_port = 587
smtp_mail_from = your_email@gmail.com
```

> For Gmail: go to Google Account → Security → App passwords → generate one for "Mail".

Enable email alerts in `default_args`:

```python
default_args = {
    'owner': 'hariom',
    'email': ['hariom.s@simform.com'],
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}
```

### SLA (Service Level Agreement)

An SLA defines the **maximum time** a task is allowed to take. If it exceeds the SLA, Airflow calls a callback function (and can send email).

```python
from airflow import DAG
from datetime import timedelta

def sla_miss_callback(dag, task_list, blocking_task_list, slas, blocking_tis):
    print(f"SLA MISSED for tasks: {task_list}")
    # You could send a Slack message here

with DAG(
    dag_id='my_dag',
    sla_miss_callback=sla_miss_callback,
    ...
) as dag:

    task = PythonOperator(
        task_id='slow_task',
        python_callable=my_function,
        sla=timedelta(minutes=30),   # alert if this task takes > 30 minutes
    )
```

### On-failure callbacks

Run any Python function when a specific task fails (more flexible than email):

```python
def on_failure(context):
    task_id = context['task_instance'].task_id
    dag_id = context['dag'].dag_id
    exec_date = context['execution_date']
    print(f"ALERT: {dag_id}.{task_id} failed at {exec_date}")
    # call Slack API, PagerDuty, etc.

task = PythonOperator(
    task_id='critical_task',
    python_callable=my_function,
    on_failure_callback=on_failure,
)
```

### Debugging failed runs — checklist

```bash
# 1. Check scheduler logs
tail -f $AIRFLOW_HOME/logs/scheduler/latest/dag_processor_manager.log

# 2. Check task logs for a specific run
# UI: Grid view → click red task → Log

# 3. Test a single task from CLI (fastest)
airflow tasks test <dag_id> <task_id> 2024-01-01

# 4. Check if DAG has import errors
python $AIRFLOW_HOME/dags/your_dag.py
# If this throws an exception, the DAG will not appear in the UI

# 5. Check DAG parse errors in the UI
# Admin → DAG Import Errors
```

### Useful monitoring CLI commands

```bash
# See all currently running tasks
airflow tasks states-for-dag-run <dag_id> <run_id>

# Clear a failed task (and all downstream) to re-run
airflow tasks clear <dag_id> --task-id <task_id> --yes

# Clear a full DAG run
airflow dags clear <dag_id> --yes

# See recent run history
airflow dags list-runs --dag-id <dag_id> --limit 10
```

---

## Concept 8 — Day 4 DAG: `day4_connections_demo`

**File:** `airflow-project/airflow-home/dags/day4_connections_demo.py`

Demonstrates:
- Reading from Postgres using `PostgresHook`
- Reading an Airflow Variable
- Using `PostgresOperator` to run SQL
- On-failure callback
- SLA on a task

### Pipeline flow

```
check_connection → read_variable → query_with_hook → run_sql → generate_report
```

---

## Setup Checklist for Day 4

```
[ ] Docker installed and running
[ ] Postgres container started (airflow-postgres on port 5432)
[ ] apache-airflow-providers-postgres installed in venv
[ ] airflow.cfg updated: executor=LocalExecutor, sql_alchemy_conn=postgres://...
[ ] airflow db migrate run against new Postgres DB
[ ] Admin user re-created
[ ] demo_postgres Connection added in UI or CLI
[ ] orders table created with sample data
[ ] Airflow Variable 'target_schema' set to 'analytics'
[ ] Airflow started (scheduler + webserver)
```

---

## File Structure After Day 4

```
airflow-project/
├── airflow-env/
├── airflow-home/
│   ├── airflow.cfg          ← executor=LocalExecutor, sql_alchemy_conn=postgres://...
│   ├── logs/
│   └── dags/
│       ├── day2_simple_dag.py
│       ├── day2_pipeline_dag.py
│       ├── day2_operators_demo.py
│       ├── day3_taskflow_pipeline.py
│       ├── day3_taskgroup_demo.py
│       └── day4_connections_demo.py   ✓ new
└── .env                     ← local secrets (never committed)
```

---

## Summary

| Concept | Key takeaway |
|---|---|
| Connection | Stores credentials for external systems — referenced by `conn_id` in operators |
| Hook | Low-level Python class that opens a connection — operators use hooks internally |
| Use hook directly | Inside `PythonOperator` when you need query results as Python objects |
| Provider package | Install separately — `apache-airflow-providers-postgres`, `-amazon`, `-http`, etc. |
| `SequentialExecutor` | One task at a time — dev/SQLite only |
| `LocalExecutor` | Parallel tasks on one machine — needs Postgres |
| `CeleryExecutor` | Distributed workers — needs Postgres + Redis |
| `KubernetesExecutor` | Each task in its own pod — needs k8s |
| Airflow Variable | Key-value config in metadata DB — not for secrets |
| Env var secrets | `AIRFLOW_CONN_*` and `AIRFLOW_VAR_*` — best for local and CI |
| `email_on_failure` | Add to `default_args` + configure SMTP in `airflow.cfg` |
| SLA | Per-task time limit — triggers callback if exceeded |
| `on_failure_callback` | Python function called when a task fails — use for Slack/PagerDuty alerts |
| Debugging | `airflow tasks test`, task logs in UI, `python your_dag.py`, Admin → DAG Import Errors |
