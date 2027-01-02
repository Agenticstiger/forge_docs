# Generating Orchestration Code from Contracts

**Docs baseline:** CLI `0.60.0`

`fluid export` reads the tasks you declare under `orchestration` in a contract and writes orchestration code for Airflow, Dagster or Prefect. This page exports the same kind of contract for AWS, GCP and Snowflake, shows what comes out, and lists what the generated code does not do. The exports here show 0.56.0 and were run offline; paths are shortened to `...`.

::: tip Running a build on a schedule is a different job
To run a contract's own build on a cron schedule, declare the schedule on the build and let FLUID generate a DAG that runs `fluid apply`: see [Declarative Airflow](./airflow-declarative.md). `fluid export` is for contracts that describe cloud steps as `orchestration.tasks`, and what it writes is a skeleton you review and extend.
:::

## 1. Write the contract

The exporters read `schedule`, `timezone`, `dagConfig.schedule` and `tasks` under `orchestration`. The schema also requires `engine` (`airflow`, `dagster`, `prefect`, `kubeflow`, `custom` or `none`), and the contract needs at least one expose. This one declares three AWS steps:

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: aws.sales_analytics_v1
name: Sales Analytics
domain: Sales
metadata:
  layer: Gold
  owner:
    team: sales-data
    email: sales-data@example.com
exposes:
  - exposeId: transactions
    kind: table
    binding:
      platform: aws
      format: parquet
      location:
        bucket: sales-analytics-data
        path: transactions/
        region: us-east-1
    contract:
      schema:
        - {name: transaction_id, type: STRING}
        - {name: amount, type: DECIMAL}
orchestration:
  engine: dagster
  schedule: "0 */6 * * *"
  tasks:
    - taskId: create_bucket
      type: provider_action
      action: aws.s3.ensure_bucket
      params:
        bucket: sales-analytics-data
    - taskId: create_database
      type: provider_action
      action: aws.glue.ensure_database
      dependsOn: [create_bucket]
      params:
        database: sales
    - taskId: refresh_summary
      type: provider_action
      action: aws.athena.execute_query
      dependsOn: [create_database]
      params:
        database: sales
        query: SELECT count(*) FROM transactions
        outputLocation: s3://sales-analytics-data/athena-results/
```

A task is `taskId`, `type: provider_action`, an `action`, `params`, and `dependsOn` for ordering. Only `provider_action` tasks become code. Write the action as `<provider>.<service>.<operation>`, for example `aws.s3.ensure_bucket`. With two parts (`s3.ensure_bucket`) the export stops with exit 1 (on Airflow, `FLUID_AIRFLOW_ALLOW_UNMAPPED=1` renders such a task as a log-only task). *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554) and [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* The Dagster and Prefect exports stop with exit 1 for every task they have no code for, a task of another type included, and name it.

For an Athena query, set `outputLocation`.

## 2. Export

```bash
fluid --project 123456789012 --region us-east-1 export aws-sales.fluid.yaml --engine dagster -o pipelines/
```

```text
{"event": "provider_initialized", "provider": "aws", "account_id": "123456789012", "region": "us-east-1"}
{"event": "export_started", "contract_id": "aws.sales_analytics_v1", "engine": "dagster", "output_dir": "pipelines"}
{"event": "export_completed", "contract_id": "aws.sales_analytics_v1", "engine": "dagster", "output_file": "pipelines/aws.sales_analytics_v1_pipeline.py", "code_lines": 204}
```

- `--engine` is `airflow` (the default), `mwaa`, `dagster` or `prefect`. `-o` is the output directory.
- The AWS exporter takes the account from the global `--project`, else `FLUID_PROJECT`. Without them it reads `AWS_ACCOUNT_ID`, then asks STS who you are with your credentials.
- *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))* The region is `--region`, else `binding.location.region`, else `AWS_REGION`, `AWS_DEFAULT_REGION` or `FLUID_REGION`. For a contract with a top-level `provider`, `AWS_REGION`, `AWS_DEFAULT_REGION` and `FLUID_REGION` come before the binding. When none names one, the Airflow export uses `us-east-1` and the Dagster and Prefect exports stop.
- *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))* Without `--provider`, the cloud comes from `exposes[].binding`, so a GCP or Snowflake contract needs no flag. A top-level `provider`, where one is written, still wins.

## 3. AWS and Dagster

The generated file declares one resource per AWS service and one op per task, ordered so each op comes after the ops it depends on:

```python
# Task Ops

@op(
    required_resource_keys={"aws_s3_resource"},
)
def create_bucket(context):
    """Execute aws.s3.ensure_bucket."""
    logger.info('Executing: aws.s3.ensure_bucket')
    params = json.loads('{"bucket": "sales-analytics-data"}')

    # Execute provider action
    client = context.resources.aws_s3_resource
    bucket = params["bucket"]
    region = client.meta.region_name
    # us-east-1 is the one region that takes no location constraint.
    where = (
        {}
        if region == "us-east-1"
        else {"CreateBucketConfiguration": {"LocationConstraint": region}}
    )
    try:
        client.create_bucket(Bucket=bucket, **where)
    except client.exceptions.BucketAlreadyOwnedByYou:
        logger.info("The bucket exists already")
    client.head_bucket(Bucket=bucket)  # raises unless the bucket is there and is readable

    return {"status": "success", "task_id": 'create_bucket'}

@op(
    ins={"dep_create_bucket": In(Nothing)},
    required_resource_keys={"aws_glue_resource"},
)
def create_database(context):
    """Execute aws.glue.ensure_database."""
    logger.info('Executing: aws.glue.ensure_database')
    params = json.loads('{"database": "sales"}')

    # Execute provider action
    client = context.resources.aws_glue_resource
    database = params["database"]
    try:
        client.create_database(DatabaseInput={"Name": database})
    except client.exceptions.AlreadyExistsException:
        logger.info("The database exists already")
    client.get_database(Name=database)  # raises unless the database is there

    return {"status": "success", "task_id": 'create_database'}

# ... the refresh_summary op follows the same pattern, with ins={"dep_create_database": In(Nothing)}
```

```python
@job(
    resource_defs={
        "aws_s3_resource": aws_s3_resource,
        "aws_glue_resource": aws_glue_resource,
        "aws_athena_resource": aws_athena_resource,
        "aws_lambda_resource": aws_lambda_resource,
    },
    description='Sales Analytics',
    tags={
        "fluid": "auto-generated",
        "contract_id": 'aws.sales_analytics_v1',
        "provider": "aws",
    },
)
def aws_sales_analytics_v1_job():
    """Sales Analytics workflow."""
    create_bucket_result = create_bucket()
    create_database_result = create_database(dep_create_bucket=create_bucket_result)
    refresh_summary_result = refresh_summary(dep_create_database=create_database_result)
```

- A dependency is `ins={"dep_<task>": In(Nothing)}` on the op and a keyword argument at the call site.
- Task ids that collide after being made into Python names get `_2`, `_3` suffixes, and contract values reach the file through string-literal escaping.
- *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))* The ops call boto3 with the task's `params` and check the result, so a query or a function that fails also fails its op. The Dagster export has code for `s3.create_bucket`, `s3.ensure_bucket`, `glue.create_database`, `glue.ensure_database`, `athena.query`, `athena.run_query`, `athena.execute_query` and `lambda.invoke`; the Prefect export also for `redshift.execute_sql`. Any other action stops the export. The Glue op creates the database and treats an existing one as success.

The file ends with a `ScheduleDefinition` from the contract's `schedule` and a `@repository`. With `schedule: manual` or `none` there is no `ScheduleDefinition`.

## 4. GCP and Airflow

```yaml
orchestration:
  engine: airflow
  schedule: "@daily"
  tasks:
    - taskId: create_dataset
      type: provider_action
      action: gcp.bigquery.create_dataset
      params:
        dataset_id: analytics
        location: US
    - taskId: create_table
      type: provider_action
      action: gcp.bigquery.create_table
      dependsOn: [create_dataset]
      params:
        dataset_id: analytics
        table_id: customers
        schema:
          - {name: customer_id, type: INTEGER}
          - {name: name, type: STRING}
    - taskId: load_data
      type: provider_action
      action: gcp.bigquery.query
      dependsOn: [create_table]
      params:
        query: INSERT INTO analytics.customers SELECT * FROM raw.customer_data WHERE date = CURRENT_DATE()
```

```bash
fluid --project my-project-id --region us-central1 export gcp-analytics.fluid.yaml --provider gcp --engine airflow -o dags/
```

```python
# Task definitions
create_dataset = BigQueryCreateEmptyDatasetOperator(
    task_id='create_dataset',
    dataset_id='analytics',
    project_id='my-project-id',
    location='US',
    dag=dag,
)

if BigQueryCreateTableOperator is not None:
    create_table = BigQueryCreateTableOperator(
        task_id='create_table',
        dataset_id='analytics',
        table_id='customers',
        project_id='my-project-id',
        table_resource={"schema": {"fields": [{'name': 'customer_id', 'type': 'INTEGER'}, {'name': 'name', 'type': 'STRING'}]}},
        dag=dag,
    )
else:
    create_table = BigQueryCreateEmptyTableOperator(
        task_id='create_table',
        dataset_id='analytics',
        table_id='customers',
        project_id='my-project-id',
        schema_fields=[{'name': 'customer_id', 'type': 'INTEGER'}, {'name': 'name', 'type': 'STRING'}],
        dag=dag,
    )

load_data = BigQueryInsertJobOperator(
    task_id='load_data',
    configuration={'query': {'query': 'INSERT INTO analytics.customers SELECT * FROM raw.customer_data WHERE date = CURRENT_DATE()', 'useLegacySql': False}},
    project_id='my-project-id',
    location='us-central1',
    dag=dag,
)

# Task dependencies
create_dataset >> create_table
create_table >> load_data
```

The GCP exporter needs a project: `--project`, the binding's `location.project`, or a variable such as `GOOGLE_CLOUD_PROJECT`. *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))* The project of your credentials is not used. Its Airflow export reads `dataset_id` and `table_id` from `params` (not `dataset` and `table`) and stops with exit 1 when `dataset_id` is missing. It maps `gcp.bigquery.create_dataset`, `create_table` and `query`, plus the Cloud Storage, Pub/Sub and Dataflow services; other actions stop the Airflow export with exit 1. The imports are the `apache-airflow-providers-google` operators. The Dagster and Prefect exports have no code for `create_table`, so they stop for this contract and name the task.

## 5. Snowflake and Prefect

```yaml
orchestration:
  engine: custom
  schedule: "0 6 * * 1"
  tasks:
    - taskId: create_schema
      type: provider_action
      action: snowflake.sql.query
      params:
        query: CREATE SCHEMA IF NOT EXISTS INVENTORY
    - taskId: create_table
      type: provider_action
      action: snowflake.sql.query
      dependsOn: [create_schema]
      params:
        query: CREATE TABLE IF NOT EXISTS INVENTORY.T (ID INT)
    - taskId: load_data
      type: provider_action
      action: snowflake.sql.query
      dependsOn: [create_table]
      params:
        query: INSERT INTO INVENTORY.T VALUES (1)
```

```bash
SNOWFLAKE_ACCOUNT=<account> SNOWFLAKE_DATABASE=<database> \
SNOWFLAKE_WAREHOUSE=<warehouse> \
  fluid export sf-inventory.fluid.yaml --provider snowflake --engine prefect -o flows/
```

```python
def snowflake_connection():
    """The user and the password come from two Prefect ``Secret`` blocks. Make them once:

        from prefect.blocks.system import Secret
        Secret(value="...").save("snowflake-user")
        Secret(value="...").save("snowflake-password")
    """
    return connect(
        account='<account>',
        user=Secret.load("snowflake-user").value.get_secret_value(),
        password=Secret.load("snowflake-password").value.get_secret_value(),
        database='<database>',
        warehouse='<warehouse>',
        schema="PUBLIC",
    )


@task(name='create_schema')
def create_schema():
    """snowflake.sql.query"""
    logger = get_run_logger()
    query = 'CREATE SCHEMA IF NOT EXISTS INVENTORY'
    conn = snowflake_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query)
        results = cursor.fetchall()
        logger.info("Query executed: %s rows", len(results))
        return len(results)
    finally:
        cursor.close()
        conn.close()
```

```python
@flow(name='snowflake_inventory_analytics_v1', description='Inventory Analytics')
def snowflake_inventory_analytics_v1_flow():
    """Inventory Analytics"""
    create_schema_result = create_schema.submit()
    create_table_result = create_table.submit(wait_for=[create_schema_result])
    load_data_result = load_data.submit(wait_for=[create_table_result])
    futures = [create_schema_result, create_table_result, load_data_result]
    # A failed task stops those that wait for it, and no other: the rest run to their end. Then
    # its failure is raised, so it fails the flow.
    wait(futures)
    for future in futures:
        future.result()


if __name__ == "__main__":
    # Keeps running, and starts the flow on its schedule. With a work pool, call .deploy() here
    # instead: https://docs.prefect.io/v3/how-to-guides/deployments/create-deployments
    snowflake_inventory_analytics_v1_flow.serve(
        name='snowflake.inventory_analytics_v1',
        schedule=Cron('0 6 * * 1', timezone='UTC'),
        tags=['fluid', 'auto-generated', 'snowflake', 'snowflake.inventory_analytics_v1'],
    )
```

*(since 0.56.0, [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* The file is a Prefect 3 flow (3.2 or later). `dependsOn` becomes `wait_for`, and `python <file>` serves the flow on the contract's schedule. The Snowflake exporter has code for `query`, `run_query`, `execute_sql`, `execute` and `run` of `sql`, `query` or `snowflake`, reading `params.query` (or `sql`). It takes the user and password from the Prefect `Secret` blocks `snowflake-user` and `snowflake-password`. The account comes from `SNOWFLAKE_ACCOUNT`, `SF_ACCOUNT` or a stored login when you export, not from the binding, and is written into the file. The Dagster and Prefect exports stop when the account, database or warehouse is not named.

## What the exports do not do (0.56.0)

- **Actions it cannot map.** The export stops with exit 1 and names the tasks. Generate for Airflow if it has an operator for the action. On Airflow, `FLUID_AIRFLOW_ALLOW_UNMAPPED=1` renders them as log-only tasks.
- **Parameter names.** Each provider reads its own `params` keys, as sections 3 to 5 show. Since `0.55.0` the GCP Dagster and Prefect exports stop when a task that creates a dataset, a bucket or a topic does not name it (`params.dataset_id`, `params.bucket`, `params.topic`).

## Schedules

The AWS exporter wrote these schedules for the same contract:

| `orchestration.schedule` | Airflow | Dagster | Prefect |
| --- | --- | --- | --- |
| `@hourly` | `@hourly` | `0 * * * *` | `0 * * * *` |
| `@daily` | `@daily` | `0 0 * * *` | `0 0 * * *` |
| `@weekly` | `@weekly` | `0 0 * * 0` | `0 0 * * 0` |
| `0 6 * * 1` | `0 6 * * 1` | `0 6 * * 1` | `0 6 * * 1` |

*(since 0.56.0, [forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560))* `manual` or `none` means no schedule. A schedule that cannot be read, such as `rate(1 day)`, or a timezone that does not exist stops the export with exit 1, and no file is written.

## Validation

The export stops on a contract it cannot export, with exit 1:

```text
{"time": "2026-10-05T01:17:56Z", "level": "ERROR", "name": "fluid.cli", "message": "\u274c missing_orchestration: {'message': 'Contract missing orchestration section - cannot export DAG', 'hint': 'Add orchestration.tasks to your contract'}"}
```

```text
{"time": "2026-10-05T01:17:58Z", "level": "ERROR", "name": "fluid.cli", "message": "\u274c Error exporting orchestration code: Circular dependencies detected in tasks: task_a, task_b"}
```

## Keep the files current

Generate in CI and check the result compiles. `fluid export` takes one contract per call. Make every Prefect file written by an earlier release again: it does not load in Prefect 3. *(since 0.56.0, [forge-cli #1565](https://github.com/Agenticstiger/forge-cli/pull/1565))* `fluid export` does not replace a file that does not say it was generated for the same contract.

```bash
fluid export contracts/sales.fluid.yaml --engine airflow -o dags/
python -m py_compile dags/*.py
```

The generated code needs `apache-airflow-providers-amazon` for Airflow on AWS. Dagster and Prefect files need `dagster` or `prefect` (3.2 or later), and the client library of the cloud (`boto3` on AWS). An `ImportError` for an `airflow.providers` module means the matching provider package is not installed on the Airflow image; the GCP DAG needs `apache-airflow-providers-google`.

## Related

- [Declarative Airflow](./airflow-declarative.md): DAGs that run `fluid apply` on a schedule
- [`fluid export`](../cli/export.md)
- [GCP walkthrough](./gcp.md) and [Jenkins CI/CD](./jenkins-cicd.md)
