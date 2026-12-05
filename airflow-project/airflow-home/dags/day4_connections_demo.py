from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.models import Variable
from datetime import datetime, timedelta
import logging

log = logging.getLogger(__name__)

# ── Callbacks ─────────────────────────────────────────────────────────────────

def on_failure_callback(context):
    task_id  = context['task_instance'].task_id
    dag_id   = context['dag'].dag_id
    exec_dt  = context['execution_date']
    log.error(f"ALERT: Task {dag_id}.{task_id} failed at {exec_dt}")
    log.error("In production: send Slack/PagerDuty alert here.")

def sla_miss_callback(dag, task_list, blocking_task_list, slas, blocking_tis):
    log.warning(f"SLA MISSED — tasks: {[str(t) for t in task_list]}")
    log.warning("In production: notify on-call engineer here.")

# ── Task functions ─────────────────────────────────────────────────────────────

def check_connection():
    """Test the demo_postgres connection using PostgresHook."""
    try:
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        hook = PostgresHook(postgres_conn_id='demo_postgres')
        conn = hook.get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT version();")
        version = cursor.fetchone()[0]
        log.info(f"Connection OK — Postgres version: {version}")
        cursor.close()
        conn.close()
    except ImportError:
        log.warning("apache-airflow-providers-postgres not installed.")
        log.warning("Run: pip install apache-airflow-providers-postgres psycopg2-binary")
    except Exception as e:
        log.warning(f"Could not connect to demo_postgres: {e}")
        log.info("Make sure Docker Postgres is running and the Connection is configured.")


def read_variable():
    """Read Airflow Variables — shows Variable.get() with defaults and JSON."""
    target_schema = Variable.get('target_schema', default_var='public')
    max_rows      = int(Variable.get('max_rows', default_var='1000'))
    env           = Variable.get('pipeline_config',
                                 default_var='{"env": "dev", "notify": false}',
                                 deserialize_json=True)
    log.info(f"target_schema  : {target_schema}")
    log.info(f"max_rows       : {max_rows}")
    log.info(f"pipeline_config: {env}")
    log.info("To set these: airflow variables set target_schema analytics")


def query_with_hook():
    """Use PostgresHook.get_records() to fetch query results as Python objects."""
    try:
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        hook = PostgresHook(postgres_conn_id='demo_postgres')
        rows = hook.get_records("SELECT customer, product, amount FROM orders LIMIT 10;")
        log.info(f"Fetched {len(rows)} rows from orders table:")
        for row in rows:
            log.info(f"  customer={row[0]}  product={row[1]}  amount={row[2]}")
        total = hook.get_first("SELECT SUM(amount) FROM orders WHERE status = 'delivered';")
        log.info(f"Total revenue (delivered): ${total[0]:,.2f}")
    except ImportError:
        log.warning("Provider not installed — run: pip install apache-airflow-providers-postgres psycopg2-binary")
    except Exception as e:
        log.warning(f"Hook query failed: {e}")
        log.info("Ensure Postgres is running and demo_postgres connection is configured.")


def run_sql_via_hook():
    """Use PostgresHook.run() to execute INSERT/DDL statements."""
    try:
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        hook = PostgresHook(postgres_conn_id='demo_postgres')
        hook.run("""
            CREATE TABLE IF NOT EXISTS order_summary (
                run_date        DATE,
                total_orders    INT,
                total_revenue   NUMERIC(12,2),
                delivered_count INT
            );
        """)
        hook.run("""
            INSERT INTO order_summary (run_date, total_orders, total_revenue, delivered_count)
            SELECT
                CURRENT_DATE,
                COUNT(*),
                SUM(amount),
                COUNT(*) FILTER (WHERE status = 'delivered')
            FROM orders;
        """)
        log.info("Summary row inserted into order_summary table.")
    except ImportError:
        log.warning("Provider not installed — skipping SQL run.")
    except Exception as e:
        log.warning(f"SQL run failed: {e}")


def generate_report():
    """Read from order_summary and log a formatted report."""
    try:
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        hook = PostgresHook(postgres_conn_id='demo_postgres')
        rows = hook.get_records("""
            SELECT run_date, total_orders, total_revenue, delivered_count
            FROM order_summary ORDER BY run_date DESC LIMIT 5;
        """)
        report = (
            f"\n{'='*50}\n"
            f"DAY 4 PIPELINE REPORT — ORDER SUMMARY\n"
            f"{'='*50}\n"
        )
        for row in rows:
            report += f"  {row[0]}  orders={row[1]}  revenue=${row[2]:,.2f}  delivered={row[3]}\n"
        report += f"{'='*50}"
        log.info(report)
        print(report)
    except Exception:
        log.info("Postgres not configured — see Day 4 notes Concept 4 for setup.")
        print("Pipeline completed. Configure Postgres for real query results.")


default_args = {
    'owner': 'hariom',
    'retries': 1,
    'retry_delay': timedelta(minutes=2),
    'on_failure_callback': on_failure_callback,
    # Uncomment after configuring SMTP in airflow.cfg:
    # 'email': ['hariom.s@simform.com'],
    # 'email_on_failure': True,
}

with DAG(
    dag_id='day4_connections_demo',
    default_args=default_args,
    description='Day 4 — Connections, Hooks, Variables, Callbacks, SLA',
    schedule='@daily',
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=['day4', 'connections'],
    sla_miss_callback=sla_miss_callback,
) as dag:

    t1 = PythonOperator(
        task_id='check_connection',
        python_callable=check_connection,
    )

    t2 = PythonOperator(
        task_id='read_variable',
        python_callable=read_variable,
    )

    t3 = PythonOperator(
        task_id='query_with_hook',
        python_callable=query_with_hook,
        sla=timedelta(minutes=10),
    )

    t4 = PythonOperator(
        task_id='run_sql_via_hook',
        python_callable=run_sql_via_hook,
    )

    t5 = BashOperator(
        task_id='verify_postgres_running',
        bash_command=(
            'docker ps --filter name=airflow-postgres --format "{{.Status}}" 2>/dev/null '
            '|| echo "Docker not available — check Docker Desktop is running"'
        ),
    )

    t6 = PythonOperator(
        task_id='generate_report',
        python_callable=generate_report,
    )

    t1 >> t2 >> t3 >> t4 >> t5 >> t6
