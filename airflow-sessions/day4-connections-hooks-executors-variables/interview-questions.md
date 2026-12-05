# Day 4 — Interview Questions: Connections, Hooks, Executors, Variables & Monitoring

> 15 questions. Difficulty: (Warm-up) → (Conceptual) → (Scenario) → (Tricky)

---

**Q1 (Warm-up)** — What is an Airflow Connection? Why is it better to use a Connection than to hardcode credentials in a DAG file?

**Q2 (Warm-up)** — What is the difference between a Connection and a Hook? Which one do you interact with in a DAG and which one does Airflow use internally?

**Q3 (Warm-up)** — What is an Airflow Variable? Name two things you should store in Variables and two things you should NOT store in Variables.

**Q4 (Warm-up)** — What is the difference between `SequentialExecutor` and `LocalExecutor`? Why can't you use `LocalExecutor` with SQLite?

**Q5 (Conceptual)** — Name three ways to create an Airflow Connection. Which method is best for production and why?

**Q6 (Conceptual)** — What is a provider package? Give two examples. Why are they installed separately instead of bundled with Airflow core?

**Q7 (Conceptual)** — What does `email_on_failure=True` in `default_args` require to actually send emails? What configuration is needed?

**Q8 (Conceptual)** — What is an SLA in Airflow? How is it different from `retries` and `retry_delay`?

**Q9 (Scenario)** — You write a DAG that uses `PostgresOperator` with `postgres_conn_id='my_db'`. The task fails with `connection 'my_db' not found`. What are the two most likely causes and how do you fix each?

**Q10 (Scenario)** — You need to run a Postgres query inside a `PythonOperator` and get the results back as a Python list. How do you do this? Write the code.

**Q11 (Scenario)** — Your company has 50 DAGs that all connect to the same Snowflake warehouse. The password changes. What is the minimum number of changes you need to make and what do you change?

**Q12 (Scenario)** — You have a DAG running with `SequentialExecutor`. You add 5 tasks that can run in parallel using `[t1, t2, t3, t4, t5] >> t6`. After the change, the tasks still run one at a time. Why, and how do you fix it?

**Q13 (Scenario)** — You set `email_on_failure=True` and configure SMTP. Your task fails but no email arrives. What are three things you would check?

**Q14 (Tricky)** — What is the difference between `on_failure_callback` on a task and `sla_miss_callback` on a DAG? Can a task trigger both? Under what conditions?

**Q15 (Tricky)** — You store an API key in an Airflow Variable using the UI. A colleague points out this is insecure. Why, and what are two better alternatives?
