# Airflow Integration

Generate Apache Airflow DAGs from a contract. `fluid generate schedule` writes one DAG per scheduled build; each run of the DAG executes `fluid apply` for that build on the Airflow worker. *(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* Builds that `builds[].dependencies` link run in one DAG, one task for each build, and a build can run on a dataset trigger: see [Build graphs and dataset triggers](#build-graphs-and-dataset-triggers). The older `fluid generate-airflow` command is deprecated and is described [below](#fluid-generate-airflow-deprecated). For the tasks of an `orchestration` section, and for Dagster and Prefect, see [Schedules of hand-declared tasks](#schedules-of-hand-declared-tasks) and [Dagster and Prefect](#dagster-and-prefect).

## Quick start

A build becomes a DAG when it declares a cron trigger:

```yaml
builds:
  - id: customer_360_pipeline
    execution:
      trigger:
        type: schedule
        cron: "0 2 * * *"
        timezone: Europe/Dublin
```

Generate the DAG into a directory named after the product id, then check what it wrote:

```bash
fluid generate schedule contract.fluid.yaml -o dags/gold.customer.analytics_360_v1
```

```text
Generated 1 files (airflow scheduler):

  dags/gold.customer.analytics_360_v1/customer_360_pipeline_dag.py

Tip: To regenerate after editing the contract: fluid generate schedule
```

`fluid generate schedule` renders these DAGs when the contract's `orchestration.engine` is `airflow` and the contract declares no explicit `orchestration.tasks`. A contract with no `orchestration.engine` at all but a build with a cron trigger defaults to Airflow.

*(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* A build with a `dataset` or `schedule_and_dataset` trigger gets a DAG too, and a contract with no `orchestration.engine` and such a build defaults to Airflow. Builds that `builds[].dependencies` link run in one DAG. [Build graphs and dataset triggers](#build-graphs-and-dataset-triggers) covers both. A build with a trigger of type `event`, `manual` or `timetable` still gets no DAG, because a DAG on a cron or on datasets would silently drop what those types mean. In 0.32.0 and earlier, `dataset` and `schedule_and_dataset` were left out too, and a contract with no `orchestration.engine` whose only trigger was `dataset` stopped with `No scheduler engine specified`. *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* A `continuous` build gets no DAG either: its platform keeps it running (see [Continuous builds](../concepts/builds-exposes-bindings.md#continuous-builds-trigger-type-continuous)). `--env` is the overlay for the generation and the `--env` every scheduled run passes to `fluid apply`; leave it out for a contract with no overlays.

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* A contract whose builds all have such a trigger, or run outside a scheduler, writes no DAG. `fluid generate schedule` prints `No build needs a DAG, so there is nothing to schedule` with the reason for each build, writes no file and exits `0`, also when `--scheduler` is omitted or `orchestration` names only an engine. Through 0.50.1 a `manual`, `event` or `timetable` build got a synthesized nightly task when it was the only kind of build in the contract. With a scheduled build beside it, 0.50.1 already left that build out, without a note. When other builds do get a DAG, the command prints a `Note:` for each build it leaves out. See [`fluid generate schedule`](../cli/generate.md#fluid-generate-schedule) for the output.

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* The renderer makes operators of `provider_action` tasks only. A contract that hand-declares an `orchestration.tasks` entry of another type, such as `bash` or `python`, stops with exit `1`, and the message names the task id and its type. Through 0.50.1 the renderer left such a task out of a DAG that had other tasks, and the command still exited `0`. `fluid validate` warns about such a task (`ERR_CONTRACT_UNRENDERED_ORCHESTRATION_TASK`), and `--strict` fails on it.

## What the DAG does

The generated file says it in its own docstring (real output, trimmed):

```text
Every run executes this on the Airflow worker, with the constants below
filled in (`--env` is left out when FLUID_ENV_NAME is empty):

    cd "$FLUID_PROJECT_DIR"
    fluid apply "$FLUID_PROJECT_DIR/$CONTRACT_PATH" --env "$FLUID_ENV_NAME" \
        --mode amend-and-build --build-id "$BUILD_ID" --yes

Worker requirements:

- FLUID_PROJECT_DIR names the directory that holds the product checkout,
  the directory CI ran the pipeline from.
- `fluid` is on PATH, or FLUID_BIN names the executable.
- The credentials the apply needs are in the worker environment. Only
  these reach the fluid process:

    PATH HOME USER LOGNAME LANG LANGUAGE LC_ALL LC_CTYPE TZ TMPDIR
    SSL_CERT_FILE SSL_CERT_DIR REQUESTS_CA_BUNDLE CURL_CA_BUNDLE HTTP_PROXY
    HTTPS_PROXY NO_PROXY http_proxy https_proxy no_proxy GLUE_ROLE_ARN
    S3_STAGING_DIR S3_DATA_DIR GOOG_SERVICE_ACCOUNT_NAME
    TESTCONTAINERS_HOST_OVERRIDE

  every name matching

    FLUID_* AWS_* GOOGLE_* GCP_* GCLOUD_* CLOUDSDK_* AZURE_* ARM_*
    SNOWFLAKE_* DATABRICKS_* PG* POSTGRES_* REDSHIFT_* ATHENA_* VAULT_* BAO_*
    DBT_* DLT_* DATAHUB_* DMM_* ODCS_* ODPS_* TF_* OPENLINEAGE_* OTEL_*

  the variables the contract reads (CONTRACT_ENV_NAMES), and any names
  listed, space separated, in FLUID_DAG_ENV_PASSTHROUGH. fluid starts with
  nothing else, and never with a variable whose name starts AIRFLOW.
```

*(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* `BAO_*` joins `VAULT_*` among the prefixes, so the OpenBao address, token, namespace and CA variables reach a `vault://` reference's lookup. A 0.30.1 DAG passes only `VAULT_*`.

In practice:

- Set `FLUID_PROJECT_DIR` on the worker. Without it the task fails with `set FLUID_PROJECT_DIR on the Airflow worker to the directory that holds the product checkout`. The contract path is the path you gave the generator, relative to the working directory, or `--contract-path` when the worker's layout differs.
- Put the credentials the apply needs in the worker environment. The DAG starts `fluid` with an empty environment plus the names above, so a variable that is neither on the list nor named by a `{{ env.NAME }}` or `${NAME}` placeholder in the contract, nor an `env://NAME` `secretRef`, does not arrive. Add one with `FLUID_DAG_ENV_PASSTHROUGH="NAME1 NAME2"`.
- A DAG uses `max_active_runs=1` and `catchup=False`, retries from the build's `execution.retries.maxAttempts` (attempts minus one), and sets a three-hour execution timeout.
- *(since 0.34.0, [forge-cli #1009](https://github.com/Agenticstiger/forge-cli/pull/1009))* The task's `fluid apply` runs a dbt or Python build once, whichever of these its `trigger.type` is: `schedule`, `dataset`, `schedule_and_dataset`, `event`, `dependency` or `timetable`. The apply runs the build once. What decides when is the DAG for `schedule`, `dataset` and `schedule_and_dataset`, the DAG of the builds it depends on for `dependency`, and another scheduler or an event for `event` and `timetable`, which get no DAG. In 0.33.0 only `schedule` ran: a dbt or Python build of any other of these types failed with `Unknown trigger type` and exit code `1`, so the task of a `dataset` or `schedule_and_dataset` build, which this page generates a DAG for, failed. A `manual` build keeps its `iterations`, `continuous` is refused, and a `trigger.type` that is none of the names the schema knows fails with `Unknown trigger type` and the list `manual, dataset, dependency, event, schedule, schedule_and_dataset, timetable`. On 0.33.0 a `schedule_and_dataset` build printed this, and in 0.34.0 it runs once:

  ```text
     Trigger: schedule_and_dataset
     Command: dbt build
     ❌ Unknown trigger type: schedule_and_dataset
     Supported types: manual, schedule
  ```

  ```text
     Trigger: schedule_and_dataset (manual apply override)
     Command: dbt build
     Iterations: 1
  ```
- The same product on two clouds needs a directory each (`<product>` with no env, `<product>__<env>` with one), so each [schedule sync](#pushing-dags-to-the-scheduler) mirrors only its own DAGs.

## Build graphs and dataset triggers

*(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* This whole section describes it. Builds that `builds[].dependencies` link run in one DAG, one `fluid apply --build-id` task per build, each after the builds it names. A build with a `dataset` or `schedule_and_dataset` trigger gets a DAG that runs when the datasets it names are updated. *(since 0.59.0)* `fluid apply` on its own follows the same conditions: see [Builds that wait for other builds](../cli/apply.md#builds-that-wait-for-other-builds). A task declares, as `outlets`, the assets of the exposes its build writes (see [Outlets](#outlets) for the exposes that name none), so one product's DAG can start another's. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* Every expose also has a logical asset, `x-fluid://<productId>/<exposeId>`, which needs no binding, so a DAG can start on another product's expose whatever its binding.

### Example: ingest, transform, publish, then a second product

`sales.orders_daily` has three builds. Only `ingest` has a trigger. The other two name the build they run after:

```yaml
id: sales.orders_daily
builds:
  - id: ingest
    engine: duckdb
    execution:
      trigger:
        type: schedule
        cron: "0 2 * * *"
        timezone: Europe/Dublin
    outputs: [orders_raw]
  - id: transform
    engine: duckdb
    dependencies:
      - buildId: ingest
        condition: success
    outputs: [orders_clean]
  - id: publish
    engine: duckdb
    dependencies:
      - buildId: transform
        condition: success
    outputs: [orders_daily]
exposes:
  - exposeId: orders_daily
    binding:
      platform: aws
      format: parquet
      location:
        bucket: acme-lake
        path: gold/orders_daily/
        region: eu-west-1
  # orders_raw and orders_clean are S3 exposes in the same bucket
```

```bash
fluid generate schedule contract.fluid.yaml -o dags/sales.orders_daily
```

```text
Generated 1 files (airflow scheduler):

  dags/sales.orders_daily/ingest_dag.py
...
```

One file, named after `ingest`, the build that carries the trigger. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* The `outlets` below are from `main`: each task declares the logical asset of the expose it writes, then its storage asset (see [Outlets](#outlets)). Through 0.45.0 each list holds the storage asset only, such as `Asset('s3://acme-lake/raw/orders')`. Its DAG, trimmed:

```python
with DAG(
    dag_id='sales.orders_daily__ingest',
    description='fluid apply sales.orders_daily --build-id each of ingest, transform, publish',
    schedule=SCHEDULE,
    ...
) as dag:
    tasks = {}
    tasks['ingest'] = BashOperator(
        task_id='ingest',
        ...
        env={
            "FLUID_DAG_CONTRACT": CONTRACT_PATH,
            "FLUID_DAG_ENV": FLUID_ENV_NAME,
            "FLUID_DAG_BUILD_ID": 'ingest',
            "FLUID_DAG_CONTRACT_ENV": CONTRACT_ENV_NAMES,
        },
        ...
        outlets=[
            Asset('x-fluid://sales.orders_daily/orders_raw'),
            Asset('s3://acme-lake/raw/orders'),
        ],
    )
    tasks['transform'] = BashOperator(
        task_id='transform',
        ...
        trigger_rule='all_success',
        outlets=[
            Asset('x-fluid://sales.orders_daily/orders_clean'),
            Asset('s3://acme-lake/silver/orders_clean'),
        ],
    )
    tasks['publish'] = BashOperator(
        task_id='publish',
        ...
        trigger_rule='all_success',
        outlets=[
            Asset('x-fluid://sales.orders_daily/orders_daily'),
            Asset('s3://acme-lake/gold/orders_daily'),
        ],
    )

    tasks['ingest'] >> tasks['transform']
    tasks['transform'] >> tasks['publish']
```

A second product, `finance.revenue_daily`, runs when the `orders_daily` table is updated. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* It names the expose by its product id and expose id, which needs nothing but the producer's contract, and not its binding:

```yaml
id: finance.revenue_daily
builds:
  - id: revenue
    engine: duckdb
    execution:
      trigger:
        type: dataset
        datasets:
          - productId: sales.orders_daily
            exposeId: orders_daily
    outputs: [revenue_daily]
```

```bash
fluid generate schedule contract.fluid.yaml -o dags/finance.revenue_daily
```

Its DAG, trimmed:

```python
DATASETS = [
    'x-fluid://sales.orders_daily/orders_daily',
]
...
with DAG(
    dag_id='finance.revenue_daily__revenue',
    description='fluid apply finance.revenue_daily --build-id revenue',
    schedule=[Asset(uri) for uri in DATASETS],
    ...
```

When the `publish` task succeeds, Airflow marks `x-fluid://sales.orders_daily/orders_daily` as updated and starts the `revenue` DAG. The full contracts pass `fluid validate`, and the output above came from forge-cli `main`. With 0.32.0, the first contract writes only `ingest_dag.py`, a one-task DAG with no `outlets` (`transform` and `publish` have no trigger of their own, so they get no DAG), and the second stops with `No scheduler engine specified`.

Through 0.45.0 `generate schedule` refused another product's `{productId, exposeId}` (`trigger.datasets[0] names sales.orders_daily/orders_daily, an expose of another product`), so the second product named the storage asset that the DAG above declares in `outlets`, and only an expose with a storage asset could be named. That form still works on `main`, because the producer declares the storage asset too:

```yaml
datasets:
  - s3://acme-lake/gold/orders_daily
```

### How linked builds share a DAG

- **One DAG per linked group.** Builds that depend on each other, in either direction, run in one DAG. A build that nothing links and that carries a trigger keeps its own DAG.
- **One trigger per DAG.** The DAG runs on the one trigger its builds declare, whichever build declares it. A build with no trigger of its own (or `trigger.type: dependency`) runs in the DAG of the builds it depends on. Builds of one group may repeat the same trigger.
- **Names.** The DAG id is `<product id>__<build id>`, or `<product id>__<env>__<build id>` with `--env`, and the file is `<build id>_dag.py`. Both are named after the build that carries the trigger (the first of them in `builds[]` when several builds of the group repeat it), and `BUILD_ID` in the file holds that build. In the file name, a character of the build id other than a letter, digit or `_` becomes `_`.
- **Task ids.** Each task's `task_id` is its build id, and its `FLUID_DAG_BUILD_ID` is the same value, so the task runs `fluid apply --build-id <build id>`. A DAG with one task keeps the task id `fluid_apply`.
- **Per task.** A task takes its `retries` from its own build's `execution.retries.maxAttempts`, and has its own execution timeout: three hours, plus the run's wait for a Spark build.

A dependency's `condition` becomes the task's Airflow trigger rule. A dependency with no condition is `success`.

| `condition` | Trigger rule | The task starts |
| --- | --- | --- |
| `success` | `all_success` | once the builds it names succeeded |
| `completion` | `all_done` | once they finished, whatever their outcome |
| `always` | `always` | at once, without waiting for them |

A dependency on a build that `fluid apply` keeps running, such as a Spark stream, is not waited for, and the DAG's own documentation says so:

```text
A build here depends on these, but no DAG runs them, so no task waits
for them: stream-raw (a Spark stream that fluid apply keeps running).
```

A contract whose only builds are such streams gets `No build needs a DAG` from `fluid generate schedule`, not `No scheduler engine specified`, and no file is written. *(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* A stream that declares `execution.retries` is the exception on Airflow: it gets a keepalive DAG, and a contract of such streams writes a file. See [Keeping a stream running](#keeping-a-stream-running).

### Dataset triggers

| `trigger.type` | The DAG runs |
| --- | --- |
| `schedule` | on `trigger.cron` (or `trigger.schedule`) |
| `dataset` | when the datasets in `trigger.datasets` are updated |
| `schedule_and_dataset` | on its cron, and when those datasets are updated |

`trigger.datasets` lists the datasets. `datasetsOperator` is `all` (the default: every dataset has been updated since the DAG's last run) or `any` (one of them). `dataset` takes no cron. `schedule_and_dataset` needs one that recurs, so `@once` is refused. A dataset is one of:

- **An asset URI**, as a string. It is checked as Airflow checks it and written in the form Airflow stores: a lower-case scheme and no trailing slash after a path (a bare `s3://bucket` keeps its slash). A URI with user info, a query, a fragment, a space or a `{{ ... }}` or `${...}` placeholder is refused.
- **`{productId, exposeId}`** of an expose. Through 0.45.0 it had to name an expose of this contract, and the generator turned it into that expose's asset URI (see [Outlets](#outlets)): the `productId` had to be this contract's id, and for another product's expose you wrote the URI. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* It can name an expose of any product, and the generator turns it into that expose's logical asset, `x-fluid://<productId>/<exposeId>`, with `/<env>` last for DAGs generated with `--env`: see [Outlets](#outlets). For this contract's own `productId` the `exposeId` must be one the contract declares. For another product it is not checked, because only that product's contract can say.

An `any` trigger on a cron renders like this (trimmed):

```python
schedule=asset_or_time_schedule(
    CronTriggerTimetable(SCHEDULE, timezone=TIMEZONE),
    AssetAny(*(Asset(uri) for uri in DATASETS)),
),
```

The files load on Airflow 2.6 and later, and on Airflow 3. On Airflow 2, a `datasetsOperator: any` or `schedule_and_dataset` trigger needs 2.9 or later. The generator does not render `event`, `manual` or `timetable` triggers: a build with one gets no DAG.

### Outlets

Each task declares the exposes its build writes as `outlets`, so Airflow starts a DAG scheduled on one of them when the task succeeds, in this product's DAGs or another's. A build writes the exposes in its `outputs`. A build with no `outputs` counts as writing every expose that no build lists.

*(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* Each task also declares the logical asset of every expose its build writes, ahead of the storage asset. It is `x-fluid://<productId>/<exposeId>`, built from the two ids and nothing else, so every expose has one whatever its binding: a relative `local` path, a value filled in on the worker and a platform that is not in the table below included. Every part, the env included, must be a valid identifier, or generation stops. Airflow leaves a scheme that starts with `x-` alone, so the files load unchanged: forge-cli's CI loads the generated DAGs in Airflow 2.6, 2.11 and 3.x. The [writer pools](#writer-pools) read storage assets only, so they do not change.

An expose is named by the URI that Airflow's own providers use for the same storage, built from its `binding`:

| `binding.platform` | Asset URI |
| --- | --- |
| `aws` with `location.bucket` | `s3://<bucket>/<path>` (with no `path`, `<database>/<table>` under the bucket) |
| `gcp` with `location.project`, `dataset` and `table` | `bigquery://<project>/<dataset>/<table>` |
| `gcp` with `location.bucket` | `gs://<bucket>/<path>` |
| `snowflake` | `snowflake://<account>/<database>/<schema>/<table>` |
| `databricks` with `location.host` | `databricks://<host>/<database>/<schema>/<table>` |
| `postgres`, `pgvector` | `postgres://<host>:<port>/<database>/<schema>/<table>` (port 5432 when none is given) |
| `kafka`, `confluent` | `kafka://<first bootstrap server>/<topic>` |
| `local` with an absolute `location.path` | `file://` and the path: `/data/out/x.parquet` gives `file:///data/out/x.parquet` |

An expose gets no outlet when its URI cannot be fixed at generation: a relative `local` path (the project directory is somewhere else on each worker), a value filled in on the worker (`{{ env.X }}`, `${X}`), a missing location field, or a platform not in the table. The task is generated without it. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* On `main` the task still declares the expose's logical asset.

A one-build DAG you generated before gains the `Asset` import and an `outlets=` list when its build writes an expose that has an asset URI, and nothing else. When none of them has one, the file does not change. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* On `main` every expose has a logical asset, so a DAG whose build writes an expose always gains the list: a build that writes a relative `local` path has no `outlets=` on 0.45.0, and declares `Asset('x-fluid://garden.beds_v1/beds')` on `main`. A DAG that gains them:

```python
try:  # Airflow 3
    from airflow.sdk import Asset
except ImportError:  # Airflow 2.x
    from airflow.datasets import Dataset as Asset
...
        outlets=[
            Asset('s3://lake/iceberg/curated/events_daily'),
        ],
```

### Generating a producer and its consumers

*(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* DAGs generated with `--env` carry the env as the last segment of the logical asset, `x-fluid://<productId>/<exposeId>/<env>`: the env that is in the DAG id `<product>__<env>__<build>`. The DAGs of several environments of one product can share one Airflow, and the env keeps a producer in `dev` from starting a consumer in `prod`. So generate a producer and the consumers that trigger on it with the same `--env`. With `--env prod`, the `publish` task of the first product above declares this, beside its storage asset:

```python
        outlets=[
            Asset('x-fluid://sales.orders_daily/orders_daily/prod'),
            Asset('s3://acme-lake/gold/orders_daily'),
        ],
```

and the `revenue` DAG of the second product waits for it:

```python
DATASETS = [
    'x-fluid://sales.orders_daily/orders_daily/prod',
]
```

The same consumer generated with `--env dev` waits for `x-fluid://sales.orders_daily/orders_daily/dev`, which the `prod` producer never declares. A producer and a consumer generated with different `--env` values, or one with `--env` and one without, never agree.

A consumer that waits for another product's logical asset fires only after that product's DAGs have been generated by a version that declares it, because an older DAG file does not. `fluid generate schedule` reads one contract, so it cannot tell that an expose of another product does not exist, or that no producer DAG declares it yet: such a consumer is generated, and never fires. Generate a product's DAGs and the DAGs of the products that trigger on it again together, with the same `--env`.

### Errors that stop generation

Each of these stops `fluid generate schedule` with `generate_schedule_invalid_schedule` and exit code 2, and the message says what to change:

- a cycle in `builds[].dependencies`;
- a dependency on the build itself, or on no build;
- two different triggers in one linked group;
- two conditions among one build's dependencies, because Airflow gives a task one trigger rule;
- a dependency on a build that another engine runs (its `execution.orchestration.engine` names another engine, or `none`);
- a DAG that its own output would trigger, or two or more DAGs that trigger each other through their outputs;
- a dataset Airflow would refuse, or a `{productId, exposeId}` that names another product or an expose the contract does not declare. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* Another product's expose is no longer refused. This contract's own `productId` with an `exposeId` it does not declare still is, and so is a product id or expose id that is not a valid identifier, or an env with a character the identifier grammar does not allow, such as a space. An env with a `/` is refused earlier, by `--env` itself, as `contract_env_invalid` with exit 1.

Two messages (trimmed):

```text
generate_schedule_invalid_schedule: {'error': "builds[].dependencies form a cycle: 'ingest' -> 'transform' -> 'publish' -> 'ingest' (each runs after the one before it), so none of them could ever start. Remove one of these dependencies"}
```

```text
generate_schedule_invalid_schedule: {'error': "builds 'ingest' and 'publish' are linked by builds[].dependencies, so they run in one DAG, but their triggers differ (schedule '0 2 * * *' (Europe/Dublin) vs schedule '0 5 * * *' (UTC)). One DAG runs on one trigger: keep it on one build and remove the other's, or drop the dependency and give 'publish' a dataset trigger on what 'ingest' writes"}
```

Both came from forge-cli `main`, the first with `publish` made a dependency of `ingest`, the second with a second cron on `publish`.

*(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* Two more (trimmed). The first is the message for a DAG that its own output would trigger, which now names the logical asset: it came from a `revenue` build that writes `revenue_daily` and triggers on `{productId: finance.revenue_daily, exposeId: revenue_daily}`. The second came from the first product above with the expose `orders_raw` renamed `orders raw`:

```text
generate_schedule_invalid_schedule: {'error': "the DAG of build 'revenue' writes x-fluid://finance.revenue_daily/revenue_daily, which is also one of its own trigger.datasets, so each run would start the next. Trigger it by another build's output, or on a schedule. If its builds do not write that expose, list what each writes in builds[].outputs: a build with no outputs counts as writing every expose no build lists"}
```

```text
generate_schedule_invalid_schedule: {'error': "build 'ingest', expose 'orders raw': exposeId 'orders raw' is not a valid identifier: start and end with a letter, digit or underscore, and hold only letters, digits, '_', '.' and '-'"}
```

`fluid generate schedule` reads one contract, so two products whose DAGs trigger each other through their logical assets are not seen as a loop.

### Regenerating

With `--overwrite`, `fluid generate schedule` also removes the DAG files an earlier run wrote into the output directory for the same product and env that the contract no longer makes. A build that now runs as a task of another build's DAG would otherwise run twice. Regenerating over the three one-build DAGs that 0.32.0 wrote when each build had a cron trigger of its own prints (from forge-cli `main`):

```text
Removed dags/sales.orders_daily/publish_dag.py: an earlier run wrote it for this product and env, and the contract no longer makes that DAG.
Removed dags/sales.orders_daily/transform_dag.py: an earlier run wrote it for this product and env, and the contract no longer makes that DAG.
```

Only a `.py` file that opens with the generated DAG's docstring and sets the same `PRODUCT_ID` and `FLUID_ENV_NAME` is removed.

`fluid validate` warns about an Airflow task's `buildStepRef` under `orchestration`: it names a `transformations[]` step, and no generated DAG runs one. To run a build after another, list it in `builds[].dependencies`.

## A task that asks for an approval

*(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* No schedule file forge-cli writes waits for an approval. So a task with `accessControl.approvalRequired: true` is not scheduled, in every `fluidVersion`. `fluid generate schedule`, `fluid generate artifacts`, `fluid export`, `fluid init` and `fluid scaffold-composer` write no file for Airflow, Dagster or Prefect, and `fluid plan`, `fluid apply` and `fluid generate iac` stop when the contract declares work that starts by itself.

```text
orchestration.tasks[make_orders].accessControl.approvalRequired asks for an approval before the task runs, and nothing forge writes or starts waits for one, so the task would run without it. Nothing was written. Run this work where the approval is given (a pipeline with a manual approval step, for example) and remove approvalRequired from the task. To keep it, declare the task in a build whose execution.trigger.type is manual, and start the work yourself.
```

Give the approval where the work is started and remove the field. To keep it, declare the task in a build whose `execution.trigger.type` is `manual`: `fluid plan` and `fluid apply` accept it there. `requiredRoles` and `approvers` are not checked, and a note says so.

A schedule file written earlier for such a task is still in place. Remove it where it runs.

## Schedules of hand-declared tasks

A contract with `orchestration.tasks` gets one DAG, `<contract id>_dag.py` (each character other than a letter, digit or `_` becomes `_`), on `orchestration.schedule`, or else on `orchestration.dagConfig.schedule`, in `orchestration.timezone`. *(since 0.56.0)* Airflow reads `dagConfig.schedule` too; through 0.55.0 that DAG ran at 02:00.

| You write | The tasks run |
|---|---|
| A cron of five fields, or `hourly`, `daily`, `midnight`, `weekly`, `monthly`, `yearly`, with or without `@` | on it. `@midnight` is 00:00 on every engine |
| `manual` or `none` *(since 0.56.0)* | only when somebody starts them |
| `@once` | once, on Airflow only |
| nothing | every night at 02:00 in the timezone, and the command says so |

*(since 0.56.0)* A schedule or a timezone that cannot be read stops `fluid generate schedule`, `fluid export` and `fluid scaffold-composer` with exit `1`, and no file is written. That includes `fortnightly`, `rate(1 day)`, a cron with six fields or in the AWS form `cron(...)`, and `timezone: Zurich` (write `Europe/Zurich`):

```text
Error generating schedule artifacts: orchestration.schedule 'fortnightly' is not a five-field cron expression (minute hour day-of-month month day-of-week) or an Airflow preset such as @daily. For tasks that no schedule starts, write manual.
```

`fluid validate` warns about it, and `--strict` fails. `fluid generate iac` refuses it too for a DAG that it deploys to Cloud Composer. Through 0.55.0 such a value could end up in the file as a nightly run, or as a cron the scheduler could not load.

*(since 0.56.0)* **Make your files again** if the contract says `manual` or `none` (the tasks ran every night until now), sets `dagConfig.schedule` (the Airflow DAG ran at 02:00), or uses `@midnight` with Dagster or Prefect (it ran at 02:00).

The DAG of these tasks has the same DAG id in every environment. To keep two in one Airflow, give each its own:

```bash
fluid generate schedule contract.fluid.yaml --env dev --dag-id orders_dev --overwrite
```

*(since 0.56.0)* A contract does not choose the Airflow connection. `fluid generate schedule` refuses `metadata.snowflake_connection_id`: remove the key. Set `FLUID_AIRFLOW_SNOWFLAKE_CONNECTION` where you generate the DAG, for `fluid generate schedule`, `fluid generate artifacts` and `fluid export`; without it the tasks use `snowflake_default`.

## Names of files and DAGs

*(since 0.56.0)* **An id that starts with a digit keeps it.** The file and the DAG id of `orchestration.tasks` for the contract `1orders` are `task_1orders`, as the Dagster job and Prefect flow already were, and not `orders`, which a contract `orders` has too. The DAG of `fluid scaffold-composer`, and a `--dag-id` that starts with a digit, keep it in the same way. `fluid export` keeps `1orders_dag.py`. For a contract with scheduled builds, `fluid generate schedule` refuses such an id, as before: rename the contract. When you make the schedule again, delete the old file (`orders_dag.py`, or `orders.py` from `scaffold-composer`), or Airflow runs the tasks twice. The new DAG starts without the history of the old one.

*(since 0.56.0)* **One contract's schedule does not take another's place.** `gold.garden` and `gold-garden` give the same file name, and so do two contracts with a scheduled build of the same id. Into one folder, `fluid generate schedule --overwrite` now exits `1` for the second, names both contracts and changes nothing, as `fluid export`, and `fluid generate-airflow` and `fluid scaffold-composer` without `--force`, do. They also refuse a DAG whose DAG id another contract's DAG in the folder already has. For Dagster and Prefect, `fluid export` keeps `.` and `-` in the file name, so `gold.garden` and `gold-garden` give two files and nothing is refused.

```text
Error generating schedule artifacts: shared/load_beds_dag.py is the schedule of the contract 'gold.garden', and the contract 'gold-garden' would be written to the same file. Nothing was changed. If the first one is gone, or is the old name of the second, delete the file. Otherwise write to another folder with -o, or give one of the two builds another id.
```

If you renamed a contract, delete the file it had under its old id.

**Files forge did not write.** *(since 0.56.0)* `fluid export`, `fluid scaffold-composer` and `fluid generate-airflow` leave such a file, for example a DAG you wrote by hand, and exit `1`. Move it, or write elsewhere; `scaffold-composer` and `generate-airflow` also take `--force`. A DAG that an earlier release of `scaffold-composer` wrote does not name its contract, and is replaced as before. `fluid generate schedule --overwrite` replaces a file that does not say which contract it is for, so give it a folder of its own.

## Dagster and Prefect

`orchestration.engine: dagster` or `prefect` (or `--scheduler`) renders the `provider_action` tasks of `orchestration.tasks` as a Dagster job (`<contract id>_pipeline.py`) or a Prefect flow (`<contract id>_flow.py`). *(since 0.56.0)* `fluid generate schedule` and `fluid export --engine dagster|prefect` write the same job or flow. `export` names the file after the contract id as written (`library.loans_pipeline.py`).

Neither engine starts builds. A contract with scheduled builds and no `orchestration` section is refused:

```text
Error generating schedule artifacts: The dagster scheduler starts no builds, so these would not run: load_beds. Generate for Airflow (--scheduler airflow), whose DAG runs `fluid apply` on their trigger, or have dagster run `fluid apply --mode amend-and-build --build-id <build>` for each.
```

*(since 0.56.0)* Both have code for these operations, and each checks its result, so a failed query or function fails its task:

| Cloud | Operations |
|---|---|
| AWS | `aws.s3.create_bucket`, `aws.s3.ensure_bucket`, `aws.glue.create_database`, `aws.glue.ensure_database`, `aws.athena.query`, `run_query` and `execute_query` (each with `params.output_location`), `aws.lambda.invoke`; Prefect also `aws.redshift.execute_sql` (with `params.sql`, `params.cluster` and `params.database`) |
| GCP | `gcp.bigquery.create_dataset`, `query` and `run_query`, `create_bucket` and `ensure_bucket` of `gcp.gcs` or `gcp.storage`, `gcp.pubsub.create_topic` |
| Snowflake | `query`, `run_query`, `execute_sql`, `execute` and `run` of `snowflake.sql`, `snowflake.query` or `snowflake.snowflake`, with their SQL |

Every other task is refused by its id and its action. `fluid validate` warns about it when the contract names that engine. `fluid export` used to leave such a task out, or write one that did nothing and reported success.

With `engine: dagster` or `prefect` and no tasks, the message says that the orchestration section names no tasks and which builds would not run. The files that start an ingest build are the ones under `.fluid/artifacts/<id>/schedule/`.

**Where the tasks run.** The cloud, project and region come from `exposes[].binding`, then from your environment (`GOOGLE_CLOUD_PROJECT`, `AWS_REGION`, `SNOWFLAKE_DATABASE` and the like). Exposes bound to two clouds, projects or regions are refused by name. For Airflow tasks too, `fluid generate schedule` reads the bindings since 0.56.0; through 0.55.0 it asked for a top-level `provider` that no contract schema has, and refused every task. A Snowflake job or flow logs in with your own user. `fluid generate schedule` writes your `SNOWFLAKE_ACCOUNT` into the file and refuses a contract bound to another account. `fluid export` writes the account that your provider settings give and does not compare it with the binding. To run against another account, make the file again. A dataset or bucket made on GCP is in the region of the job; set `params.location: US` to keep it in `US`.

**Running a Prefect flow.** It needs Prefect 3.2 or later. Connect to a Prefect server and run `python <file>`: it serves the flow on the contract's schedule and timezone. With a work pool, call `.deploy()` instead of `.serve()`. The deployment is named after the contract id, or `<contract id>__<env>` with `--env`. A Snowflake flow reads its user and password from the Prefect `Secret` blocks `snowflake-user` and `snowflake-password`, and the file says how to make them. A task that waits for a failed one does not start; the others finish.

*(since 0.56.0)* **Make your files again.** A Prefect file from an earlier release imports a class that Prefect 3 does not have, and does not start. A Dagster job for Snowflake printed the failing SQL into the run log. A deployment that an earlier Prefect file made stays in Prefect until you delete it. The Dagster and Prefect files of an ingest build, those under `.fluid/artifacts/<id>/schedule/`, passed `--build` to `fluid apply`, which refuses it, so every run failed; the new ones pass `--build-id`.

## Pushing DAGs to the scheduler

`fluid generate artifacts` writes the schedule artifacts under `schedule/<product-id>/`, and stage 11 of a [generated Jenkins pipeline](./operating-in-ci.md) hands that directory to `fluid schedule-sync`:

```bash
fluid generate artifacts contract.fluid.yaml --out dist/artifacts
fluid schedule-sync --scheduler airflow --dags-dir dist/artifacts/schedule --destination dest --dry-run
```

```text
[schedule-sync] → /usr/bin/rsync -av --delete -- .../dist/artifacts/schedule/gold.customer.analytics_360_v1/ .../dest/gold.customer.analytics_360_v1/
[schedule-sync] ✔ airflow sync complete (1 subprocess(es))
```

`--dags-dir` must contain one directory per product. With the default `--delete-scope product`, a loose file in `--dags-dir` is refused with `schedule_sync_dags_dir_not_product_scoped` and exit code 2, so one product's sync cannot delete another's DAGs. If you generated with `fluid generate schedule`, write into `-o <dags-dir>/<product-id>/` as in the quick start. `schedule-sync` takes no contract argument: it needs `--scheduler` and `--dags-dir`, plus `--destination` for `airflow` and `mwaa`.

*(since 0.37.0)* Add `--airflow-url` and the push waits until Airflow (2 or 3) has parsed every pushed file, and fails the stage on an import error. See [Waiting for Airflow to parse the files](../cli/schedule-sync.md#waiting-for-airflow-to-parse-the-files-since-0-37-0).

### A product with nothing left to schedule

*(since 0.56.0)* When a product's last scheduled build becomes continuous, manual or a Flink job, stage 11 of [`fluid ship`](../cli/ship.md) runs `fluid schedule-sync --nothing-scheduled <product id>`, which pushes nothing and retires the DAGs that forge deployed for that product and `--env`. Only files with forge's own mark for both are deleted; a hand-written file in the folder stays. A DAG made from hand-declared `orchestration.tasks` has no such mark: delete it yourself.

It deletes on a local path and on `git+ssh://`. For the other destinations (S3, GCS, SSH, Azure, MWAA, Composer and Astronomer) it prints the folder and how to know the files. `--delete-scope none` deletes nothing, and on a local path names the DAGs that stay.

```text
[schedule-sync] DAGs to retire: gold.garden__dev/load_beds_dag.py
```
A dry run, or a run that fails, prints `DAGs to retire:`. A real run that succeeds prints `DAGs retired:`.


With `orchestration.engine: none` stage 11 deletes nothing: on a local path it names the DAGs that stay, and elsewhere it is skipped. On a local path or `git+ssh://`, the first `fluid ship` with stage 11 after the upgrade to 0.56.0 deletes such DAGs that earlier runs left.

## Running each build in a container or a pod

*(since 0.60.0, not released yet)* In a 0.8.0 contract, `airflow.taskRunner` stands in the build's
extension `io.github.agenticstiger.forge.operations`. See
[Forge's parts in a 0.8.0 contract](./forge-extensions.md).

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* By default each task runs `fluid apply` on the Airflow worker, so the worker needs the checkout and `fluid`. For a DAG that runs a `fluid apply`, `--task-kind container` runs it in a `DockerOperator` and `--task-kind kubernetes` in a `KubernetesPodOperator`, from an image that holds the checkout and `fluid`:

```bash
fluid generate schedule contract.fluid.yaml -o dags/gym.members \
  --task-kind kubernetes \
  --task-image ghcr.io/example/runner@sha256:<64 hex> \
  --task-namespace data-jobs --task-secret fluid-runner \
  --task-env FLUID_STATE_BACKEND --task-env FLUID_OBJECT_STORE_ALLOWLIST
```

```text
Note: each kubernetes task passes only these variables, by name:
FLUID_OBJECT_STORE_ALLOWLIST, FLUID_STATE_BACKEND. Unlike the bash task, it
passes no FLUID_*, AWS_* or GOOGLE_* variable you did not name: add each one the
apply needs (FLUID_STATE_BACKEND, cloud credentials) with --task-env.

Generated 1 files (airflow scheduler):

  dags/gym.members/load_members_dag.py
```

- **The image is pinned by digest.** `--task-image` takes `name@sha256:<64 hex>`. A tag alone is refused.
- **Only names are written into the DAG.** A pod reads each value from the Secret `--task-secret` names, so no value reaches Airflow. A Docker task reads them from the worker's environment.
- **Name every variable the apply needs.** A container or pod task passes no `FLUID_*`, `AWS_*` or `GOOGLE_*` variable by prefix. `FLUID_OBJECT_STORE_ALLOWLIST` must be passed with `--task-env` to stay in force in the task.
- **Airflow 2.9 or later, and the provider package** (`apache-airflow-providers-docker` or `apache-airflow-providers-cncf-kubernetes`) where Airflow parses the file and where it runs the tasks. `fluid schedule-sync --airflow-url` reports a missing one.
- **Optional release check.** `--task-verify-release DIR` adds a task that runs `fluid runs verify-release DIR` before the builds.
- **Known issue: `fluid ship` cannot set it.** Stage 3 passes no `--task-*` flag, so run `fluid generate schedule` with the flags as a separate step.
- **Known issue: a pod has no working-directory setting.** It starts in the image's `WORKDIR`, which must be the project folder (`--task-project-dir`, default `/workspace`).

Every flag and its rules are in [`fluid generate schedule`](../cli/generate.md#running-each-build-in-a-container-or-a-pod).

### Naming the runner in the contract

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A build can say where its own scheduled `fluid apply` runs, in `builds[].execution.orchestration.airflow.taskRunner` (schema 0.7.7), in the contract or in an overlay:

```yaml
builds:
  - id: load_members
    pattern: embedded-logic
    engine: sql
    execution:
      trigger: {type: schedule, cron: "0 6 * * *"}
      runtime: {platform: local}
      orchestration:
        engine: airflow
        airflow:
          taskRunner:
            kind: kubernetes
            image: registry.example/team/runner@sha256:<64 hex>
    outputs: [members]
```

`kind` is `bash` (the default), `container` or `kubernetes`, and `image` is pinned by digest, `name@sha256:<64 hex>`; a tag is refused. `fluid generate schedule` and `fluid generate artifacts --emit schedule` read it per build, so one set of DAG files can mix kinds. An overlay can set another digest for each environment.

- **A flag beats the field, field by field.** `--task-kind` and `--task-image` override the contract's `kind` and `image`, and `--task-kind bash` turns the block off. The namespace, the Secret, the service account, the user and the variable names are never read from the contract: they stay `--task-*` flags, and a pod named by the contract still needs `--task-namespace`.
- **An image a contract or overlay names must be on the operator's list.** `FLUID_SCHEDULE_IMAGE_ALLOWLIST` holds comma separated `host[:port]/path` entries, set where the schedule is generated. Nothing is allowed when it is unset or malformed, and the run exits `2` with `generate_schedule_task_image_not_allowed`. An image given with `--task-image` is the operator's own and needs no entry. A project `.env` cannot set the variable (every `FLUID_SCHEDULE_*` name is protected).
- **The match is by whole path components.** `registry.example/team` admits `registry.example/team/runner@sha256:...` and refuses `registry.example/team-evil/x`, `registry.example.com.evil.net/x` and `registry.example:5000/x`. An entry without a registry host, such as `acme/tool`, names `docker.io/acme/tool` as Docker reads it, and a private registry needs a dot, a port or the name `localhost`.
- **The list matches the registry path, not the digest.** Whoever can push to a listed path can have a contract run that image, so list paths you control.
- **One runner image per DAG file.** Two runners in one DAG file, a `--task-*` flag that no scheduled build uses and a block on a build that has no task are refused before either command writes or clears anything: `fluid generate schedule` exits `2`, and `fluid generate artifacts` exits `1` for a flag that has no schedule to shape. A contract that declares a `taskRunner` and is generated for another scheduler is refused with `generate_schedule_task_kind_not_supported`, never ignored.

With `FLUID_SCHEDULE_IMAGE_ALLOWLIST` unset, the contract above stops:

```text
generate_schedule_task_image_not_allowed: builds[load_members] taskRunner.image is refused: FLUID_SCHEDULE_IMAGE_ALLOWLIST is not set, so no image can come from a contract. List its registry path in FLUID_SCHEDULE_IMAGE_ALLOWLIST (comma separated host[:port]/path entries, set by the operator where the schedule is generated), or pass the image with --task-image
```

With `FLUID_SCHEDULE_IMAGE_ALLOWLIST=registry.example/team` the same command writes `dags/gym/load_members_dag.py` and exits `0`; `registry.example/tea` (a prefix of a name, not a component) and `team/runner` (which names `docker.io/team/runner`) are both refused.

### Applying a sealed release in the task

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* `taskRunner.release`, or `--task-release DIR` (which beats it), names the absolute path of a sealed release inside the image, for the kinds `container` and `kubernetes`. The scheduled task applies with `--mode amend-and-build`, so seal the release with `fluid ship --apply-mode amend-and-build`. A release sealed with the default mode (`amend`) is refused when the task runs, with `apply_plan_mode_mismatch`. The task then applies the release, not a checkout:

```bash
fluid apply "$TASK_RELEASE" [--env "$FLUID_ENV_NAME"] \
    --mode amend-and-build --build-id "$BUILD_ID" --yes --ensure-opentofu
```

`--env` is passed only when the DAGs are made for an environment. One more task, `fluid runs verify-release <release>`, runs before it. How the release gets into the image (baked in or mounted) is the operator's. The apply task passes `--ensure-opentofu`: for a sealed or offline run, bake OpenTofu into the image, otherwise the task downloads the pinned, checksum-verified version when it runs.

- **Every build of a DAG that applies a release runs in the same runner with the same release.** A `bash` build beside one is refused.
- **`--task-verify-release` alone still only verifies first,** and a verify folder that differs from the release is refused.
- **What is refused, with exit `2`, before anything is written:** a release with kind `bash`, a release with a keepalive or maintenance task (those need the checkout, and the message names the build), and a release for another scheduler.
- **The release path is not covered by the image allowlist.** It is a path, not a secret.

See [`fluid apply RELEASE_DIR`](../cli/apply.md#applying-from-a-sealed-release) for what a release may run.

### Building a runner image

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* The image a `container` or `kubernetes` task runs holds `fluid` and what the apply needs. A task that applies a sealed release needs nothing else from your workspace; any other task runs in an image that also holds the checkout. A minimal recipe:

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir "data-product-forge[local]==0.59.0"
WORKDIR /workspace
```

- **Install with the `[local]` extra** when a build runs DuckDB in the task (`fluid apply --mode amend-and-build`). A bare install has no DuckDB.
- **OpenTofu has two routes.** The apply task passes `--ensure-opentofu`, which installs a pinned, checksum-verified build only when no `tofu` is on `PATH`. A sealed or offline run bakes OpenTofu into the image (at 1.12 or later) and the task never downloads anything; otherwise the task downloads the pinned version at run time.
- **Pin the image by digest.** Push it, read its digest, and give `name@sha256:<64 hex>` to the contract's `taskRunner.image` or to `--task-image`. An image a contract or overlay names must match an entry of `FLUID_SCHEDULE_IMAGE_ALLOWLIST`.
- **The working folder must be where the project or the release is.** A pod starts in the image's `WORKDIR` (`/workspace` here, which is the default of `--task-project-dir`). A task that applies a release also needs a writable working folder, which a container must mount: `.fluid/`, `runtime/` and what the builds write stay there.
- **Bake the release in, or mount it.** `taskRunner.release` names the absolute path of the sealed release inside the image; how it gets there is yours.

## Writer pools

*(since 0.60.0, not released yet)* In a 0.8.0 contract, `airflow.poolPerOutputTable` stands in the
extension `io.github.agenticstiger.forge.operations` of the contract or a build. See
[Forge's parts in a 0.8.0 contract](./forge-extensions.md).

*(since 0.38.0, [forge-cli #1062](https://github.com/Agenticstiger/forge-cli/pull/1062))* Two DAGs that write the same table can run together, because Airflow knows nothing about the table. `orchestration.airflow.poolPerOutputTable: true` (contract 0.7.7) makes each task of a `fluid apply` DAG that writes an output table run in a one-slot Airflow pool named after that table, so the writers of one table take turns, across DAGs and across products. It is off by default, and a DAG changes only when the contract sets it.

```yaml
fluidVersion: "0.7.7"
orchestration:
  engine: airflow
  airflow:
    poolPerOutputTable: true
```

- **One output per build.** A build that writes more than one table is refused, by `fluid validate` and by the DAG renderer, because a task has one pool. Declare one table in `builds[].outputs`, or split the build. A build with no `outputs` writes every expose.
- **`dagId` is optional.** `orchestration.airflow.dagId` is optional in schema 0.7.7, so a contract can set `poolPerOutputTable` without a placeholder id. A `dagId` that is given is still checked.
- **What the DAG holds.** A `FLUID_TABLE_POOLS` constant maps each pool name to its description, and the task carries `pool` and `pool_slots=1`. The pool name is `fluid_tbl_` followed by the table's location and a short digest, so two products that write one table share a pool.
- **Creating the pools.** `fluid generate schedule` and `fluid schedule-sync` print one line for each pool when they cannot create it:

  ```text
  1 one-slot Airflow pool(s) serialize the writers of each output table.
  `fluid schedule-sync --airflow-url ...` creates the ones Airflow lacks; or run:
    airflow pools set fluid_tbl_s3_commerce_lake_iceberg_commerce_orders_545531cb83 1 "fluid: one writer at a time for s3_commerce_lake_iceberg_commerce_orders"
  ```

  With [`--airflow-url`](../cli/schedule-sync.md#waiting-for-airflow-to-parse-the-files-since-0-37-0), `fluid schedule-sync` creates the pools Airflow lacks before it pushes any DAG, and never changes a pool that already exists. The user or token needs permission to create pools (Airflow's Op role has it); a 403 is reported with the `airflow pools set` lines as the fallback. Without `--airflow-url`, `fluid schedule-sync` prints the same lines as `[schedule-sync] pool: ...`.
- **Concurrency.** *(since 0.38.0, [forge-cli #1062](https://github.com/Agenticstiger/forge-cli/pull/1062))* The DAGs `fluid generate schedule` writes for AWS, GCP and Snowflake set `max_active_runs=1`, as the `fluid apply` DAGs already did, so two runs of one DAG never write the same tables at the same time.

## Alerts

*(since 0.60.0, not released yet)* In a 0.8.0 contract, `alerts` stands in the contract's extension
`io.github.agenticstiger.forge.operations`. See
[Forge's parts in a 0.8.0 contract](./forge-extensions.md).

The DAGs forge generates can alert on a failure, a retry, a success and a missed SLA, through Airflow's own notifiers. The contract declares the routes in a top-level `alerts` block (contract 0.7.7). *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

```yaml
fluidVersion: "0.7.7"
alerts:
  sla: PT2H                # an ISO duration, at most P30D; a route on sla_miss needs it
  routes:
    - name: oncall-email
      kind: email
      connection: smtp_default
      to: [data-oncall@example.org]
      events: [failure, retry]
    - name: team-slack
      kind: slack
      connection: slack_data_alerts
      events: [failure, success]
    - name: opsgenie
      kind: webhook
      format: opsgenie
      connection: opsgenie_alerts
      events: [failure, sla_miss, success]
```

Run [`fluid generate schedule`](../cli/generate.md) or [`fluid generate artifacts`](../cli/generate-artifacts.md) as usual. The DAG files carry the alerts. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

### Routes

- A route has a `name` (letters, digits, `_` and `-`, at most 64, unique in the contract) and a `kind`. `connection` is the id of the Airflow connection that holds the address, URL or key. It is required for `webhook` and for a plugin kind that asks for one and names no default. *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))* A kind that names a `default_connection` needs none: a route that names no connection uses the default, in the notifier's arguments and in the DAG's notes, and a connection the route names wins. In 0.38.0 a route of a kind with `requires_connection` and a default was refused all the same. `email`, `slack` and `pagerduty` use `smtp_default`, `slack_default` and `pagerduty_events_default` when it is left out. A key a route does not read is refused. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `events` is a list of distinct events and picks what the route sends: `failure` (the default: a task failed for good), `retry` (a task failed and will retry), `success` (the run succeeded) and `sla_miss`. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `alerts.sla` is the SLA: an ISO 8601 duration from `PT1S` to `P30D`, in weeks, days, hours, minutes and seconds (`PT4H`, `P1DT6H`), never months or years. A route that names `sla_miss` without it is refused. An `alerts.sla` that no route uses for `sla_miss` is a warning. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `severity` is `critical`, `error`, `warning` or `info`. Without it a `failure` alerts as `critical` and a `retry` or `sla_miss` as `warning`; a `success` is always `info`. Each service gets it in its own terms (PagerDuty's severity, Zenduty's `alert_type`, Opsgenie's `priority` from P1 to P5). `options` passes settings to a plugin kind, and the built-in kinds refuse it. `to` and `from` belong to `email` routes and `format` to `webhook` routes. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `alerts.defaults: false` leaves out the routes an organisation's pack adds to every product (see [Extending alerts](#extending-alerts)). A contract replaces such a route by giving a route the same `name`. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- A product may have at most 20 routes, its own and the pack's defaults together. More is refused at `fluid validate` and when the DAG is rendered, not cut to 20. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

### Kinds and their connections

- `email` uses Airflow's `SmtpNotifier`. `to` is required: a list of one to 50 addresses. Set `from` if the connection's default sender is not what you want. The connection is an SMTP connection. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `slack` uses `SlackWebhookNotifier`. The connection is a Slack incoming-webhook connection: it holds the webhook, and so fixes the channel. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `webhook` uses `HttpNotifier` and needs the Airflow `http` provider 5.5.0 or newer. `format` picks the body. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
  - `generic` (the default) sends forge's own JSON. The connection's host is the whole URL. A header the service wants, such as a key, goes in the connection's extra, which Airflow sends as request headers. If the URL itself holds a key, put it in the connection's password too: Airflow's secrets masker does not hide a host, and a failed delivery can quote the URL. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
  - `zenduty` sends a Generic Integration event. Set the integration URL as the HTTP connection's host. `success` sends `alert_type: resolved`. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
  - `opsgenie` sends an Alert API request. Set the alerts URL as the host, and put `{"Authorization": "GenieKey <key>"}` in the connection's extra, which Airflow sends as headers. `success` closes the alert by its alias. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `pagerduty` uses `PagerdutyNotifier`. The connection holds the routing key. It is its own kind because Events API v2 puts the routing key in the request body, and a generic webhook would have written it into the DAG. `success` resolves the incident. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `success` resolves the incident in Zenduty, Opsgenie and PagerDuty. One dedup key is used per DAG. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- A plugin adds more kinds (see [Extending alerts](#extending-alerts)). *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

Install the provider each kind needs on the Airflow side. The floors are `smtp` 1.2.0, `slack` 8.1.0, `pagerduty` 3.3.0 and `http` 5.5.0. For an `sla_miss` alert on Airflow 3.1 and newer, which runs the notifier in the triggerer, the floors are `smtp` 2.3.0, `slack` 9.2.0, `pagerduty` 5.1.0 and `http` 5.5.0. The DAG's documentation lists what its routes need. An import error from a missing provider shows up in the [parse check](#pushing-dags-to-the-scheduler) of `fluid schedule-sync`. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

### What each Airflow version does

- `failure`, `retry` and `success` work on Airflow 2 and 3. A `failure` or `retry` alert names the task and carries the run id, the try number and the log URL, from Airflow's own context. A `success` alert carries the run id. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `sla_miss` on Airflow 2.7 and newer sets every task's `sla`, measured from the end of the run's data interval, and the DAG's `sla_miss_callback`. Airflow 2.6 gets no SLA wiring, because its notifiers cannot take the callback's arguments. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `sla_miss` on Airflow 3.1 and newer, which has no SLAs, adds a `DeadlineAlert` per route that fires `alerts.sla` after the run was queued. Its callback runs the notifier in the triggerer. Airflow's deadline API is experimental, so the DAG builds it inside a `try`: if a later Airflow changes it, the DAG loses its deadline alerts and still imports. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- Airflow 3.0 has neither SLAs nor deadlines, so a missed SLA alerts no one there. The DAG's documentation says so. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- A plugin kind whose notifier has no `async_notify` cannot run in the triggerer, so its `sla_miss` route alerts on Airflow 2 only. `fluid validate` warns about it. The built-in kinds all have it. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

### No secret in a contract or a DAG

A route never holds a secret. The secret stays in the Airflow connection, which your secrets backend can serve. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

- `connection` takes only the characters of an Airflow connection id. A URL, an address with a password, or a key-shaped value (a long hex string, a UUID, a random token) is refused at `fluid validate` and when the DAG is rendered. The value is not shown in the message. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- Every string a route gives holds no `{` or `}` (Airflow renders notifier fields as templates), no URL, and nothing the redactor masks. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- A plugin route's option named like a secret (`api_key`, `password`, `routingKey`) is refused whatever its value. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- Both redaction layers mask Zenduty and PagerDuty integration URLs, Opsgenie `GenieKey` values and `routing_key` / `integration_key`, in case one reaches a log. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

### Extending alerts

- An organisation's pack adds default routes to every product through the `fluid_build.alert_defaults` entry point group. A contract replaces one by its `name`, or leaves them all out with `alerts.defaults: false`. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- A package adds a route kind through the `fluid_build.alert_notifiers` entry point group. The kind is a subclass of `fluid_build.alerts.AlertNotifier`, or any object with its attributes, so a pack needs no forge import. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))* A kind's `requires_connection` says whether a route must name a connection, and its `default_connection` (a plain Airflow connection id) is the one a route that names none uses. The kind's `check` and `kwargs` both see it as `route.connection`, so the route that is validated, the DAG that is rendered and its notes agree. *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))*
- A kind is read by name and loaded only when a route names it. `FLUID_PLUGINS_ALLOWLIST` and `FLUID_PLUGINS_BLOCKLIST` apply before the import. A built-in kind name is reserved, and two distributions of one name are both refused. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- A kind that is missing or fails refuses the route (the message names only the exception type). It never drops the route silently. An installed pack the allow or block policy leaves out is named. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- [`fluid plugins`](../cli/plugins.md) lists both groups without importing them. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- To write a kind or a set of default routes, use the SDK: `AlertNotifier` and `alert_route` in [`data-product-forge-sdk`](https://pypi.org/project/data-product-forge-sdk/) 0.12.0 and later, with a conformance harness. See [Alert, maintenance and command plugins](../sdk-and-plugins/reference/roles.md#alertnotifier-maintenanceaction-and-commandplugin).

### Checks and limits

- `fluid validate` runs `contract_alerts`, and in its plugin phase `contract_alert_plugins`, so a contract that passes renders. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- `fluid plan` and `fluid apply` run the same route checks, so a route that names a URL, an address or a key as its `connection` stops the plan before any file is written. A schema error under `alerts` does not quote the field's value. *(since 0.38.0, [forge-cli #1063](https://github.com/Agenticstiger/forge-cli/pull/1063))*
- A contract without routes renders the same DAG as before. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- The acquisition DAGs that [`fluid schedule-sync`](../cli/schedule-sync.md) writes carry no alerts, and the run warns about it. *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*

## MWAA on AWS

*([forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715), since 0.20.0)* `fluid apply` does not create an Amazon MWAA environment. Create the environment yourself, in your own VPC, or use one you already run, and push the DAGs to the S3 folder it reads. Schedule the builds with `builds[].execution.trigger`, and leave `orchestration.schedule` out:

```yaml
orchestration:
  engine: airflow
builds:
  - id: load_orders
    execution:
      trigger:
        type: schedule
        cron: "0 6 * * *"
```

```bash
fluid generate schedule contract.fluid.yaml -o dags/sales_orders_daily
fluid schedule-sync --scheduler mwaa --dags-dir dags --destination s3://acme-airflow-dags/dags/ --dry-run
```

```text
[schedule-sync] scheduler=mwaa dags-dir=.../dags env=dev delete-scope=product dry-run=True
[schedule-sync] → /usr/local/bin/aws s3 sync .../dags/sales_orders_daily/ s3://acme-airflow-dags/dags/sales_orders_daily/ --delete
[schedule-sync] ✔ mwaa sync complete (1 subprocess(es))
```

Drop `--dry-run` to push. `--destination` is the S3 folder the environment reads its DAGs from, in its source bucket. Each scheduled run executes `fluid apply` on the MWAA worker, which needs what [What the DAG does](#what-the-dag-does) lists.

An `aws` contract that keeps `orchestration.schedule` with `orchestration.engine: airflow` asks `fluid apply` for the environment itself, and is refused with `unsupported_binding`, kind `mwaa-environment-not-emitted`, before anything is applied; see [Scheduling on AWS](../providers/aws.md#scheduling-on-aws). Before this change the apply reported success and no environment existed. The refusal's own next step names `fluid generate schedule --scheduler airflow --output dags/<contract id>` and `fluid schedule-sync --scheduler mwaa --dags-dir dags`, the product-scoped layout above, so the two commands run as printed.

## `fluid generate-airflow` (deprecated)

*(since 0.31.0, [forge-cli #923](https://github.com/Agenticstiger/forge-cli/pull/923))* `fluid generate-airflow` is an alias of `fluid generate schedule --scheduler airflow`, and one renderer writes both. What changed is on [its page](../cli/generate-airflow.md#what-it-writes). The notes below describe 0.30.1 and earlier.

`fluid generate-airflow` still runs, and prints a warning that points at its replacement. *(since 0.56.0)* It leaves a file forge did not write, unless you pass `--force`:

```bash
fluid generate-airflow contract.yaml -o dag.py --dag-id my_pipeline --schedule "0 * * * *"
```

```text
{"time": "2026-10-05T00:40:54Z", "level": "WARNING", "name": "fluid.cli", "message": "Note: 'generate-airflow' is deprecated. Use 'fluid generate schedule --scheduler airflow' instead."}
DAG written to dag.py
```

It renders one `BashOperator` task per provider action in the plan, and its flags are `-o`, `--dag-id`, `--schedule`, `--env` and `--verbose`. For the quickstart contract the tasks are placeholders:

```python
provision_customer_360_master = BashOperator(
    task_id='provision_customer_360_master',
    bash_command="echo 'Provision customer_360_master on local'",
    dag=dag
)
```

Notes for the DAGs it writes:

- It targets Airflow 2 APIs: the file imports `days_ago` and sets `schedule_interval`.
- Contract values that reach a `bash_command` are stripped of `{` and `}`, because Airflow renders `bash_command` as a Jinja template at run time, and then shell-quoted, so a build `script` arrives as one token, not a shell line.
- Task ids are sanitized, and two actions whose ids differ only in punctuation get `_2`, `_3` suffixes instead of one silently replacing the other.
- A dbt build runs `dbt run --select <script or build id>`; `--models`, which dbt 2 rejects, is not used.

For a walkthrough that builds a pipeline from a contract, see the [Declarative Airflow Walkthrough](../walkthrough/airflow-declarative.md).

## Scheduled Spark builds

*(since 0.31.0, [forge-cli #950](https://github.com/Agenticstiger/forge-cli/pull/950))* A build of `engine: spark` (its `parameters.spark` lives under `builds[].properties`) whose run ends on its own, a batch job or a stream with `trigger.availableNow`, gets the standard `fluid apply` DAG, like every scheduled build. Its one task, `fluid_apply`, runs:

```text
fluid apply <contract> --mode amend-and-build --build-id <id> --yes
```

The build phase of that apply starts one run on EMR Serverless, Glue, EMR on EC2 or EMR on EKS, waits for it, and fails unless the run succeeded, so the task fails when the run does. Ctrl-C, SIGTERM or SIGHUP cancel the run. The task goes through the same hardened `env -i` script as every `fluid apply` DAG.

- **Timeouts.** `execution.runtime.timeout`, an ISO-8601 duration such as `PT2H`, is how long the run may take; six hours when unset. The task's timeout is the three hours every apply DAG gets plus that wait. A value that is not a duration of at least one second is refused before `tofu apply` changes anything (`apply_spark_invalid`).
- **Retries** come from `execution.retries.maxAttempts`, as for every scheduled build.
- **A streaming build gets no DAG**, unless its `properties.stream.trigger` is `availableNow: true`. A stream runs continuously, and `fluid apply` keeps it running. *(since 0.34.0, [forge-cli #1013](https://github.com/Agenticstiger/forge-cli/pull/1013))* A scheduler task can keep a stream running between applies: it runs `fluid apply <contract> --mode reconcile --build-id <stream> --yes` every few minutes, and starts the stream again when it died, within its restart budget. See [Reconcile mode](../cli/apply.md#reconcile-mode). *(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* `fluid generate schedule` writes that task, as a keepalive DAG, for a stream that declares `execution.retries`: see [Keeping a stream running](#keeping-a-stream-running). A build is a stream when `parameters.spark.mode` says so, or when it declares `properties.stream` and sets no mode. *(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* A build that depends on a stream does not wait for it; see [Build graphs and dataset triggers](#build-graphs-and-dataset-triggers).
- **The worker runs the whole apply**, `tofu` included, so it needs the apply's permissions and the state backend, as for any scheduled build, plus `fluid` with boto3 (`data-product-forge[aws]` in MWAA's `requirements.txt`). The scheduler policy forge emits for a Spark product covers the run only. The operator settings (`FLUID_SPARK_*`) and the run's AWS actions are the ones [Spark to Iceberg on AWS](./spark-iceberg-aws.md#the-caller-s-permissions) lists.
- A build that is not Spark gets the standard DAG, as before. A contract of dbt and Spark builds gets a DAG for each scheduled build. *(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* Builds that `builds[].dependencies` link share one DAG instead (see [Build graphs and dataset triggers](#build-graphs-and-dataset-triggers)).

### Keeping a stream running

*(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* A forge Spark stream that declares `execution.retries` gets a small DAG of its own, a keepalive. Its one task runs [`fluid apply --mode reconcile`](../cli/apply.md#reconcile-mode) every few minutes, so a stream that a Spot interruption or a failed driver stopped starts again on its checkpoint, within the restart budget that `execution.retries` sets.

- **Who gets one.** A Spark stream (a build with `properties.stream`) that is not `trigger.availableNow` and not `trigger.type: continuous`, and declares `execution.retries` as an object such as `{maxAttempts: 5}`, on Airflow, the default engine. It is opt-in: a stream without `execution.retries` gets no DAG, although `--mode reconcile` would restart it too (5 restarts per rolling hour when unset). A contract whose only builds are such streams gets this DAG, and no longer `No build needs a DAG`. Prefect, Dagster and [`fluid scaffold-composer`](../cli/scaffold-composer.md) write nothing for a stream, and their messages point at the Airflow keepalive (`--scheduler airflow`, or `fluid generate schedule`). A batch that depends on the stream does not wait for it: the stream is in no build graph. With no `orchestration.engine` in the contract, such a stream makes Airflow the default, as a build with a cron trigger does, and `fluid generate artifacts` (stage 3 of a pipeline) writes its DAG under `schedule/`.
- **What the DAG is.** A file `<build>_dag.py`, with the `-` of the build id as `_`. Its DAG id is `<product>[__<env>]__<build>`, and its one task is `fluid_keepalive`. The task runs, with the same `env -i` script and environment allowlist as every `fluid apply` task:

  ```text
  cd "$FLUID_PROJECT_DIR"
  fluid apply "$FLUID_PROJECT_DIR/$CONTRACT_PATH" --env "$FLUID_ENV_NAME" --mode reconcile --build-id "$BUILD_ID" --yes
  ```

  `--env` is left out when `FLUID_ENV_NAME` is empty.
- **Schedule and limits.** It runs every 5 minutes, `*/5 * * * *`, or on the build's `execution.orchestration.airflow.dagConfig.schedule`, which is validated like any DAG's cron. `@once` is refused, because a keepalive has to recur. It runs one run at a time (`max_active_runs=1`), with no catch-up, no Airflow retries and a 30-minute task timeout. The build's `execution.retries` is the restart budget (`maxAttempts` restarts per rolling hour, 5 when unset, at most 10), and `--mode reconcile` applies it. Each wait inside a run is bounded by [`FLUID_SPARK_WAIT_SECONDS`](./environment-variables.md#spark-on-aws-preview), 900 seconds by default.
- **No outlets.** A stream updates its tables all the time, and an asset event every 5 minutes would start every DAG scheduled on them. A dataset trigger on an expose that only the stream writes is refused, as before.
- **What a run does.** A healthy stream is a no-op. A stream that died starts again on its checkpoint. A run succeeds (exit `0`) when the stream is unchanged, restarted and still running, left stopped because it was cancelled on purpose, or there is nothing to reconcile. It fails (exit `1`, which Airflow's alerting picks up) when the stream drifted from the contract, nothing is deployed, the job config the last apply deployed cannot be read, the restarts are spent, EMR Serverless's or EMR on EKS's own retries are spent, the EMR on EC2 cluster ended, the restarted run ends at once, or an AWS call fails (a missing permission, say). Where forge restarts (EMR on EC2, Glue and a local build), a spent budget is not final: once the oldest restart is an hour old, the next run restarts the stream, and the runs before it fail.
- **Stopping it.** A stream cancelled on purpose stays stopped: `--mode reconcile` leaves a cancelled run alone. `fluid apply` starts it again.
- **The worker.** It needs the settings and the forge release that the CI apply has: the `FLUID_SPARK_*` operator settings (a missing allowlist refuses the build, and a setting that changes the compiled config reads as drift), and the role of the product's `fluid-<product>-spark-caller` policy, which lets it read the stream's job config and runner, and, on EMR on EC2, read the cluster and the step role. See [The caller's permissions](./spark-iceberg-aws.md#the-caller-s-permissions).

For a stream with `execution.retries` and no other build, on Airflow:

```text
Generated 1 files (airflow scheduler):

  dags/ingest_orders_dag.py

Tip: To regenerate after editing the contract: fluid generate schedule
```

The DAG's docstring says what a run does:

```text
Every run reconciles one always-on stream on the Airflow worker, with the
constants below filled in (`--env` is left out when FLUID_ENV_NAME is empty):

    cd "$FLUID_PROJECT_DIR"
    fluid apply "$FLUID_PROJECT_DIR/$CONTRACT_PATH" --env "$FLUID_ENV_NAME" \
        --mode reconcile --build-id "$BUILD_ID" --yes

It runs no tofu apply. When the stream died (a Spot interruption, a failed
driver), it starts again on its checkpoint, within the restart budget the
build's execution.retries sets, so the task itself never retries. The run
fails when the stream cannot be kept running: it drifted from the contract,
nothing is deployed, the job config the last apply deployed cannot be read,
its cluster ended, or the restarts are spent. It can also fail when this
worker's FLUID_SPARK_* settings or forge release differ from the CI apply's.
A run cancelled on purpose stays stopped until fluid apply starts it. It
runs on SCHEDULE, one run at a time, with no catch-up. The build's
execution.orchestration.airflow.dagConfig.schedule sets SCHEDULE.
```

With `--scheduler prefect` or `--scheduler dagster`, the same contract writes nothing:

```text
No build needs a DAG: every build runs outside forge-cli (a Flink job, for example), as a stream that fluid apply keeps running, or continuously (trigger.type: continuous), so there is nothing to schedule. No files written.
A stream that declares execution.retries gets a keepalive DAG on Airflow: fluid generate schedule --scheduler airflow.
```

`fluid scaffold-composer`, which writes a Cloud Composer DAG, writes nothing for it either:

```text
Every build runs outside forge-cli (a Flink job, for example), as a stream that
fluid apply keeps running, or continuously (trigger.type: continuous), so there
is nothing to schedule. No DAG written.
A stream that declares execution.retries gets a keepalive DAG from fluid
generate schedule, which restarts it when it stops.
```

`@once` as the schedule is refused:

```text
generate_schedule_invalid_schedule: {'error': "'ingest-orders': execution.orchestration.airflow.dagConfig.schedule: a keepalive DAG reconciles the stream on a recurring cron, and @once is not one"}
```

These outputs are from the real `fluid generate schedule` and `fluid scaffold-composer` on `main`, on the example stream with `execution: {retries: {maxAttempts: 5}}` added; the DAG file's constants are `SCHEDULE = '*/5 * * * *'`, `RETRIES = 0` and a task timeout of 1800 seconds. No Airflow ran here: forge-cli's own tests load the DAG in a real Airflow 2 and Airflow 3 when one is named.

## Cloud Composer deployment

Upload a generated DAG to the environment's bucket:

```bash
BUCKET=$(gcloud composer environments describe my-env \
  --location us-central1 \
  --format="get(config.dagGcsPrefix)")

gsutil cp customer_360_pipeline_dag.py $BUCKET/dags/
```

Create the environment with the image version your organisation supports (`gcloud composer environments create my-env --location us-central1 --image-version <composer-image-version>`). The worker also needs `FLUID_PROJECT_DIR`, the `fluid` CLI and the product checkout; see [What the DAG does](#what-the-dag-does).

### `fluid scaffold-composer`

[`fluid scaffold-composer`](../cli/scaffold-composer.md) writes one Composer DAG into `--out-dir`. *(since 0.56.0)* It runs when the contract says: a build's `trigger.schedule`, else `trigger.cron`, with presets, day names and the timezone. `orchestration.schedule` and its timezone count when no build names a schedule, or when that section also declares the tasks. Through 0.55.0 it read `cron` only, so a contract with `schedule` ran at 02:00.

It refuses builds on different schedules and a build that runs when a dataset updates (`fluid generate schedule` writes a DAG for each), and what `generate schedule` refuses, such as `daily` without the `@` in a build's trigger (`orchestration.schedule: daily` is accepted). Six-field crons and Quartz day forms (`15W`, `L-3`, `5L`) are refused too. Run it again for a contract that uses `schedule`, `timezone` or `orchestration.schedule`.

## Local Airflow testing

Parse the DAG file before deploying it:

```bash
python3 dags/gold.customer.analytics_360_v1/customer_360_pipeline_dag.py
```

If the file imports, Airflow can load it. *(since 0.37.0)* Every DAG forge generates is also loaded by a real Airflow 2 and a real Airflow 3 in a gated test. Running it needs `FLUID_PROJECT_DIR` and the `fluid` CLI on the machine that runs the Airflow worker.

## See also

- [Declarative Airflow Walkthrough](../walkthrough/airflow-declarative.md): a build-by-build tour
- [Operating in CI](./operating-in-ci.md): stage 11 and `schedule-sync` in a pipeline
- [`fluid generate`](../cli/generate.md): the `generate` subcommands
- [GCP walkthrough](../walkthrough/gcp.md): Cloud Composer, end to end
