# Day 4 — Practice Exercises: Connections, Hooks, Executors, Variables & Monitoring

> Estimated total time: 75–90 minutes.
> Pre-requisite: Docker Desktop is installed and running.

---

## Pre-Check

```bash
source /mnt/c/Users/hariom/Downloads/snowflake-dbt-airflow/airflow-project/airflow-env/bin/activate
export AIRFLOW_HOME=/mnt/c/Users/hariom/Downloads/snowflake-dbt-airflow/airflow-project/airflow-home

# Confirm Airflow is running
airflow dags list

# Confirm Docker is accessible from WSL
docker ps
```

---

## Exercise 1 — Start Postgres in Docker and Switch to LocalExecutor

### Step 1: Start the Postgres container

```bash
docker run -d \
  --name airflow-postgres \
  -e POSTGRES_USER=airflow_user \
  -e POSTGRES_PASSWORD=airflow_pass \
  -e POSTGRES_DB=airflow_db \
  -p 5432:5432 \
  postgres:15
```

Verify:
```bash
docker ps --filter name=airflow-postgres
# Expected: airflow-postgres   Up X seconds
```

### Step 2: Install the Postgres provider

```bash
pip install apache-airflow-providers-postgres psycopg2-binary
```

### Step 3: Update airflow.cfg

Open `airflow-project/airflow-home/airflow.cfg` in VS Code and change:

```ini
[core]
executor = LocalExecutor

[database]
sql_alchemy_conn = postgresql+psycopg2://airflow_user:airflow_pass@localhost:5432/airflow_db
```

### Step 4: Re-initialise and re-create user

Stop Airflow (Ctrl+C both terminals), then:

```bash
airflow db migrate
airflow users create \
  --username admin --firstname Admin --lastname User \
  --role Admin --email admin@example.com --password admin
```

### Step 5: Restart and verify

```bash
airflow scheduler &
airflow webserver --port 8080
```

```bash
airflow config get-value core executor
# Expected: LocalExecutor
```

**Checkpoint:** `LocalExecutor` shown. UI loads at `http://localhost:8080`.

---

## Exercise 2 — Create the demo_postgres Connection and Seed Data

### Step 1: Create the orders table

```bash
docker exec -it airflow-postgres psql -U airflow_user -d airflow_db
```

```sql
CREATE TABLE orders (
    order_id   SERIAL PRIMARY KEY,
    customer   VARCHAR(100),
    product    VARCHAR(100),
    amount     NUMERIC(10,2),
    status     VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO orders (customer, product, amount, status) VALUES
  ('Alice',  'Laptop',  1200.00, 'delivered'),
  ('Bob',    'Phone',    800.00, 'pending'),
  ('Diana',  'Laptop',  1200.00, 'returned'),
  ('Eve',    'Phone',    800.00, 'delivered'),
  ('Frank',  'Tablet',   500.00, 'delivered');

SELECT * FROM orders;
\q
```

### Step 2: Add the Connection via CLI

```bash
airflow connections add 'demo_postgres' \
  --conn-type 'postgres' \
  --conn-host 'localhost' \
  --conn-schema 'airflow_db' \
  --conn-login 'airflow_user' \
  --conn-password 'airflow_pass' \
  --conn-port 5432

# Verify
airflow connections get demo_postgres
```

### Step 3: Confirm in the UI

`http://localhost:8080` → Admin → Connections → find `demo_postgres`.

**Checkpoint:** Connection appears in UI. `airflow connections get demo_postgres` returns the details.

---

## Exercise 3 — Set Airflow Variables and Run the DAG

### Step 1: Set Variables via CLI

```bash
airflow variables set target_schema analytics
airflow variables set max_rows 500
airflow variables set pipeline_config '{"env": "dev", "notify": false}'

# List to confirm
airflow variables list
```

### Step 2: Trigger the DAG

```bash
airflow dags unpause day4_connections_demo
airflow dags trigger day4_connections_demo
```

### Step 3: Check task logs

In the UI → `day4_connections_demo` → Grid → click each task → Log.

Confirm:
- `check_connection` — shows Postgres version string
- `read_variable` — shows `target_schema = analytics`, `max_rows = 500`
- `query_with_hook` — shows rows from the `orders` table
- `run_sql_via_hook` — shows "Summary row inserted"
- `generate_report` — shows the formatted revenue report

**Checkpoint:** All 6 tasks green. Logs show real data from Postgres.

---

## Exercise 4 — Use PostgresHook Directly in a New Task

Add a new task to `day4_connections_demo.py` that counts orders by status:

```python
def count_by_status():
    from airflow.providers.postgres.hooks.postgres import PostgresHook
    hook = PostgresHook(postgres_conn_id='demo_postgres')
    rows = hook.get_records("""
        SELECT status, COUNT(*), SUM(amount)
        FROM orders
        GROUP BY status
        ORDER BY COUNT(*) DESC;
    """)
    log.info("Orders by status:")
    for row in rows:
        log.info(f"  {row[0]:12s}  count={row[1]}  total=${row[2]:,.2f}")
```

Add the task between `query_with_hook` and `run_sql_via_hook`:

```python
t_count = PythonOperator(task_id='count_by_status', python_callable=count_by_status)

t1 >> t2 >> t3 >> t_count >> t4 >> t5 >> t6
```

Trigger the DAG and verify `count_by_status` logs the grouped output.

**Checkpoint:** New task appears in Grid. Logs show status breakdown.

---

## Exercise 5 — Add an on_failure_callback to a Specific Task

### Step 1: Add a task that intentionally fails

```python
def failing_task():
    raise ValueError("Simulated failure — testing on_failure_callback")

t_fail = PythonOperator(
    task_id='intentional_failure',
    python_callable=failing_task,
    on_failure_callback=on_failure_callback,
    retries=0,
)
```

Wire it temporarily:
```python
t1 >> t_fail >> t2
```

### Step 2: Trigger and observe

```bash
airflow dags trigger day4_connections_demo
```

In the UI:
- `intentional_failure` goes red
- Click Log → see the `ValueError` traceback
- Also see the `on_failure_callback` log line: `ALERT: day4_connections_demo.intentional_failure failed at ...`

### Step 3: Fix and restore

Revert to `t1 >> t2 >> t3 >> ...` and remove the failing task.

**Checkpoint:** Callback log line visible. You understand how failure callbacks work.

---

## Exercise 6 — Add an Airflow Variable and Read It in a DAG

### Step 1: Set a new Variable

```bash
airflow variables set load_target snowflake
```

### Step 2: Read it in `generate_report`

Add to the `generate_report` function:

```python
from airflow.models import Variable
target = Variable.get('load_target', default_var='local')
log.info(f"Loading report to target: {target}")
```

### Step 3: Change the value and re-run

```bash
airflow variables set load_target postgres
airflow dags trigger day4_connections_demo
```

Confirm the log now shows `Loading report to target: postgres` without touching the DAG code.

**Checkpoint:** Variable value changed, DAG behaviour changed, zero code edits.

---

## Stretch Goals

1. **CeleryExecutor setup** — Install Redis via Docker (`docker run -d -p 6379:6379 redis:7`), install `apache-airflow[celery]`, update `airflow.cfg` to use `CeleryExecutor` with `broker_url = redis://localhost:6379/0`. Start a Celery worker: `airflow celery worker`.

2. **Environment variable Connection** — Instead of adding `demo_postgres` via UI/CLI, set it as an env var and restart Airflow:
```bash
export AIRFLOW_CONN_DEMO_POSTGRES='postgresql://airflow_user:airflow_pass@localhost:5432/airflow_db'
```
Confirm it appears in Admin → Connections.

3. **SLA in action** — Add a task that sleeps for 2 minutes, set `sla=timedelta(seconds=30)` on it, and trigger the DAG. Observe the SLA miss in the UI under Browse → SLA Misses.

4. **Variable JSON** — Set `pipeline_config` to `{"env": "prod", "notify": true, "max_rows": 2000}` and read it with `deserialize_json=True`. Use the `notify` flag to conditionally log a message.

5. **HttpHook** — Install `apache-airflow-providers-http`, add an HTTP connection pointing to `https://api.github.com`, and write a task that calls `GET /repos/apache/airflow` using `HttpHook` and logs the star count.
