from datetime import datetime, timezone
import os
from urllib.request import Request, urlopen

from airflow import DAG
from airflow.operators.python import PythonOperator


def check_clickhouse():
    request = Request(
        "http://clickhouse:8123/",
        data=b"SELECT 1",
        headers={
            "X-ClickHouse-User": os.environ["CLICKHOUSE_USER"],
            "X-ClickHouse-Key": os.environ["CLICKHOUSE_PASSWORD"],
        },
    )
    with urlopen(request, timeout=10) as response:
        result = response.read().strip()
    if result != b"1":
        raise ValueError("ClickHouse returned an unexpected result for SELECT 1")
    print("SELECT 1 returned 1")


with DAG(
    dag_id="clickhouse_check",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
) as dag:
    PythonOperator(task_id="select_one", python_callable=check_clickhouse)
