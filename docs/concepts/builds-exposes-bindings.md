---
title: Builds, Exposes, Bindings
description: The three core blocks of a contract - produce, surface, land - plus consumes[], which names the products a build reads.
---

# Builds, Exposes, Bindings

Every contract maps three questions onto three YAML blocks:

| Question | Block | Example |
|---------|-------|---------|
| **How is the data produced?** | `builds[]` | Embedded SQL, a dbt project, a Python script, an ingestion job. |
| **What does the product expose to consumers?** | `exposes[]` | A table, a view, a file, a Kafka topic. |
| **Where does it physically land?** | `binding` (inside each expose) | `gcp/bigquery_table`, `aws/s3_file`, `local/parquet`, etc. |

You can have many of each. Every `expose` must declare exactly one `binding`.

The examples on this page validate against schema `0.7.5`, a stable version. Fields that need `0.7.6` are in [their own section](#fields-that-need-fluidversion-0-7-6).

## `builds[]` - production logic

```yaml
builds:
  - id: load_orders
    pattern: embedded-logic            # or hybrid-reference, multi-stage, acquisition
    engine: sql
    properties:
      sql: SELECT order_id, customer_id, amount, region FROM raw_orders
      parameters:
        inputs:                        # which file backs the name raw_orders
          - name: raw_orders
            path: data/orders.csv
            format: csv
```

`pattern` decides which keys `properties` may hold. The schema rejects any other key:

| Pattern | `properties` keys | What runs it |
|---|---|---|
| `embedded-logic` | `sql` (required), `language` (`sql`, `flink_sql`, `pyspark`, `scala`, `python`, `r`), `parameters` | The local DuckDB engine, or the platform named in `execution.runtime.platform`. |
| `hybrid-reference` | `model` (required), `target`, `select`, `models`, `vars`, `materializations` | A dbt project at `repository`, or, with `engine: python`, the script `<repository>/<model>.py`. |
| `multi-stage` | `stages[]`: each has `name`, `pattern`, `properties`, `dependsOn`, `outputs` | Orchestration of named build steps. |
| `acquisition` | `source` (required), `sink`, `delivery`, `schemaEvolution`, `quality`, and engine blocks | An ingestion engine. See [Source-Aligned Acquisition](../advanced/source-aligned-acquisition.md). |

*(since 0.56.0)* `fluid verify` reads a build without a `pattern` as the schema does, as `hybrid-reference`: something outside forge-cli writes the table, so a missing one is information, not a failure. This holds when the only build that writes the table has no `pattern`. A build with `engine: sql` and no `pattern` is still one forge-cli runs.

A build with `properties` and no `pattern` fails validation: the schema cannot tell which key set applies, so it reports the missing and unexpected keys of several patterns at once (`'model' is a required property`, `'source' is a required property`, and `'sql' was unexpected`). Name the `pattern`.

There is no `script` key on `embedded-logic`: a build that carries `properties.script` fails validation with `properties: Additional properties are not allowed ('script' was unexpected)` and `'sql' is a required property`. A Python script is a `hybrid-reference` build, shown in [Build execution](#build-execution-where-sql-and-python-run).

### Which builds `fluid apply` runs

In the default `--mode amend`, the local provider runs the inline SQL of an embedded-SQL build itself. It binds `parameters.inputs`, and it does not resolve `consumes[]`. A Python build or an acquisition build is not run in this mode: run it with `--mode amend-and-build`. `--mode amend-and-build` runs each build through its own runner:

```bash
fluid apply contract.fluid.yaml --yes --mode amend-and-build
```

*(from 0.55.0, [forge-cli #1494](https://github.com/Agenticstiger/forge-cli/pull/1494))* `amend-and-build` and `replace-and-build` refuse an expose that an inline-SQL build on the local engine cannot land, on a platform it does not write to. It is refused before its SQL runs, with `--dry-run` too, and the error names the expose, its platform and what to do. An `s3://` path, a local file, a BigQuery table and a `pgvector` expose land as before, and so does what a dbt project or an acquisition build writes. Earlier releases wrote a local file and exited `0`.

*(since 0.56.0)* These are refused too, where an inline-SQL build wrote a local file and exited `0`:

- an `aws` binding with a `location.bucket`, `database` or `table` and no `location.path`. Add `location.path`, or bind the expose as `local`;
- a `location.path` from a variable such as `{{ env.LAKE }}` is now judged after the variable is read: an `s3://` value lands in the bucket, and a `gs://` value is refused with the reason;
- a further output on `kubernetes`, `postgres` or another platform the build cannot write to. Take it out of `outputs`. One on `pgvector`, `kafka` or `confluent` stays a warning: another stage delivers it.

A DuckDB or inline-SQL build also does not load into BigQuery when nothing names the project: set `binding.location.project` or `GOOGLE_CLOUD_PROJECT`.

*(since 0.56.0)* `fluid plan` and `fluid apply` refuse a contract with a cloud expose beside a `local` one (`apply_mixed_providers`), because one apply uses one provider and the local one wrote the cloud table as a file on this machine. Apply the cloud part with `--provider <cloud>`, and move the local exposes to a contract of their own. A `data_profile` expose can stay, and so can a cloud expose that something outside forge-cli writes. `--mode amend-and-build` and `replace-and-build` are not refused.

*(since 0.56.0)* A build whose `properties.language` is `python`, `pyspark`, `scala` or `r` is no longer run as SQL: `fluid apply` that would run it exits `1` and says how to declare the job, and `fluid plan` does the same for a local expose. Builds that forge's Spark runner, Flink or Databricks runs are unchanged. For Python, put the code in a script (`pattern: hybrid-reference`, `engine: python`, `repository` and `properties.model`). For PySpark, declare `engine: spark`. forge-cli has no runner for Scala or R. Remove `language` if the text is SQL.

Under `--mode amend-and-build`, each build goes to the runner that matches it:

- *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* a build with `engine: lakeflow` (schema 0.7.7) runs in the Databricks workspace as the Lakeflow pipeline the apply provisions, although its `pattern` is `embedded-logic`: the apply starts an update and waits for it, except for a continuous pipeline, which Databricks keeps running (see [Lakeflow pipelines](../providers/databricks.md#lakeflow-pipelines));
- *(since 0.21.0, [forge-cli #731](https://github.com/Agenticstiger/forge-cli/pull/731))* a Flink build (`engine: flink`, or `properties.language: flink_sql`) is not run: it is reported as run outside forge-cli (see [Flink jobs](#flink-jobs-engine-flink)). *(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* The exception is a 0.7.7 build with `properties.parameters.flink.management: operator`, which forge-cli deploys itself; see [Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md);
- an `acquisition` build runs on its ingestion engine;
- a build with `engine: sql`, or `pattern: embedded-logic` with `properties.sql`, runs as embedded SQL;
- a dbt build runs the dbt project at `repository`;
- any other build runs the Python script `<repository>/<model>.py`.

An embedded-SQL build runs on the platform its `execution.runtime.platform` declares. `local`, `duckdb`, or no value means the local DuckDB engine; `snowflake` runs on the declared warehouse. Any other platform, `gcp` for example, fails before the SQL runs:

```text
❌ Build 'summarize' declares execution.runtime.platform: 'gcp', which has no
embedded-SQL executor. forge-cli will not downgrade a declared platform to the
local DuckDB engine. Supported: duckdb, local, snowflake.
```

On the local DuckDB engine the SQL runs inside the [DuckDB sandbox](../advanced/duckdb-sandbox.md): it reads the contract's directory and the locations the contract declares, and nothing else.

### Naming the files a SQL build reads: `parameters.inputs`

Under `builds[].properties.parameters.inputs`, each `{name, path}` entry registers a file as a DuckDB view called `name`. Your SQL reads `name`:

```yaml
parameters:
  inputs:
    - name: raw_orders
      path: data/orders.csv
```

Four rules, each measured on 0.18.1:

- **The reader depends on the mode.** Under `--mode amend-and-build` it comes from the file extension: a `.csv` path is read as CSV, a `.parquet` path as Parquet, and the `format:` key, though the schema accepts it, is not read. A Parquet file named `orders.bin` with `format: parquet` fails there with `Invalid Input Error: Error when sniffing file "orders.bin"`, because it was read as CSV. A plain `fluid apply` honours `format:` for the same input and loads it as Parquet. Name the file with its real extension and both agree.
- **The path resolves against the directory you run `fluid` from**, not the contract's directory. `fluid apply orders/contract.fluid.yaml` from the parent directory fails with `Input file not found: data/orders.csv`. The same is true of a relative path you write inside the SQL (`read_csv_auto('./data/orders.csv')`).
- **`{{ env.NAME }}` works in `path`**, so a shared data directory can be set per run (`path: "{{ env.SHOP_DATA }}/orders.csv"`).
- **An input named like a `consumes[]` entry's `exposeId` wins over that entry.** See [`consumes[]`](#consumes-depending-on-another-product).

### `outputs`: which expose a build writes

`builds[].outputs` lists the `exposeId`s a build produces. What it does depends on the runner:

- **Acquisition builds** write to the expose their `outputs` name, and compare the source with that expose's declared schema *(since 0.41.0)*. A build with no `outputs` in a contract with several exposes is refused when it cannot be told which one is its own; see [Build ids and outputs](../advanced/source-aligned-acquisition.md#build-ids-and-outputs). *(since 0.56.0)* A DuckDB build writes one output per stream, so more outputs than streams is refused.
- **Embedded-SQL builds on the local DuckDB engine** write the exposes their `outputs` name *(since 0.41.0)*. An unknown `exposeId`, or no `outputs` beside several exposes, is refused before the build runs.
- **Streaming Iceberg sinks.** *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* A Kafka Connect or embedded Debezium Server build whose Iceberg sink config forge-cli derives writes the Iceberg exposes its `outputs` name: exactly one for Kafka Connect, and for Debezium Server one or more that share a database and a catalog. `fluid validate` refuses a build whose outputs its sink cannot write that way. See [Which exposes a streaming sink writes](../advanced/source-aligned-acquisition.md#which-exposes-a-streaming-sink-writes).

Two embedded-SQL builds in one contract therefore each name their own expose in `outputs`, and each writes its own file.

### dbt builds

A dbt build is a `hybrid-reference` build that runs the project at `repository`. [`fluid generate transformation`](../cli/generate.md#fluid-generate-transformation) writes the project, and these changed in 0.56.0:

- *(since 0.56.0)* **Models.** A build with `outputs` gets models, `schema.yml` entries and tests only for them. When several dbt builds use one folder, generate each. `--overwrite` deletes no file, so remove a skeleton an earlier version wrote for another build's expose.
- *(since 0.56.0)* **Unwritten SQL.** A placeholder model in a project generated with 0.56.0 stops when its table already holds a row or is no table, so it no longer replaces your data. Run dbt as a role that sees the rows. A project that is already on your disk does not have this check: read [the warning under `fluid generate transformation`](../cli/generate.md#fluid-generate-transformation) before you run it.
- *(since 0.56.0)* **Table names.** A model is named after the expose or the build ([How dbt models are named](../cli/generate.md#how-dbt-models-are-named)). On Databricks the declared `binding.location.table` is now the model's `alias`, except where a warning says why not: a table in another catalog or schema than the profile names, a name with a variable, or a dimensional or Data Vault model, among others. On BigQuery, the command and `fluid validate` name a declared table that no model builds. On every warehouse, both name a table that a model would replace and another build writes.
- *(since 0.56.0)* **BigQuery layout.** A model named like the declared table now names its `partition_by`, `cluster_by` and product labels, so a full dbt build no longer drops them. It still drops the partition expiry, and some models get no layout; the command warns about those. If dbt already rebuilt such a table, it may have lost its partitions, and `fluid apply` cannot give them back: look at the table, and do not use `--allow-data-loss`. Copy the table first, run `fluid generate transformation --overwrite`, rebuild only that model (`dbt build --select <model>`, with `--full-refresh` for an incremental model), then run `fluid apply`, which also sets the partition expiry back.
- *(since 0.56.0)* **Profiles.** For BigQuery, `fluid apply` and a generated `profiles.yml` take the location from `execution.runtime.resources.location`, else the region of the tables' binding, else `GCP_REGION`; and the project from `execution.runtime.resources.project`, else the project of the tables, else the [project variables](../advanced/environment-variables.md#verify-import-and-cloud-apis). A build stops before dbt starts when two exposes of one dataset disagree about its region. Projects generated earlier keep their old file until you generate again ([Where the dbt profile comes from](../cli/generate.md#where-the-dbt-profile-comes-from)).

<a id="dbt-warehouse-0-56-0"></a>

#### Which warehouse a dbt build runs on

*(since 0.56.0)* For a build that names no `execution.runtime.platform` and no adapter engine, the tables it writes in BigQuery, Snowflake, Databricks or Redshift decide, not the first expose of the contract. A build whose exposes are all `local` gets a DuckDB project, and the schema of a generated `profiles.yml` comes from an expose on the build's own warehouse.

`fluid validate`, `plan`, `generate transformation` and `apply` stop when a dbt build does not name its warehouse and either the first expose is a warehouse table while the build writes something else (another warehouse, an Athena table, files), or the build writes two warehouses. The message names the line to write: `builds[].execution.runtime.platform` (`gcp` for BigQuery, `aws` for Redshift), or an engine such as `dbt-snowflake` or `dbt-athena`.

- `validate`, `plan` and `apply` ask this only of a build that dbt runs: not of one without an `engine`, and not of inline SQL (`pattern: embedded-logic` with `properties.sql`).
- It holds for a dbt project you wrote yourself too, and for an `apply` in a mode or with a `--build-id` that does not run the build. `--mode reconcile` and `--mode maintain` do not stop.
- With the platform written down, dbt builds every model of the build there. Give an expose on another warehouse a build of its own.
- `fluid apply` also stops before dbt when the `profiles.yml` that forge wrote targets another warehouse than the build's.

#### A dbt project that names its own server

*(since 0.57.0)* A `profiles.yml` inside the project can name the host dbt signs in to, and read the credentials for it from the environment. When that host is not one you chose, the build stops before dbt starts. 0.56.0 printed a warning. No stop comes for a host that is one whole `env_var` (unless a `.env` file of the project sets the variable), the host in `DATABRICKS_HOST`, `SNOWFLAKE_ACCOUNT`, `REDSHIFT_HOST` or `PGHOST`, this machine, a private address, a name without a dot, a host of the vendor itself, or a host in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`. A link-local or cloud metadata address always stops. The same holds for `dbt-cloud.tenant_hostname` when dbt's artifact upload is on, and a `profiles.yml` that cannot be read stops too. Run only dbt projects you trust: their Python code runs with the same environment.

```text
❌ build 'plants': the dbt project sends the credentials of its profile to host 'db.garden.example.com'
(profiles.yml: garden.outputs.dev.host)
```

To name the host of a committed `profiles.yml` yourself, write it as one whole variable, such as `host: "{{ env_var('DATABRICKS_HOST') }}"`, and set it in the shell or CI. A filter behind the variable counts as text of the project. To keep the host in the file, add it to `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST` in the shell or CI that runs the build.

### Streams written outside forge-cli: `producer`

*(since 0.60.0, not released yet)* In a 0.8.0 contract, `producer` stands in the output's extension
`io.github.agenticstiger.forge.producers`. See
[Forge's parts in a 0.8.0 contract](../advanced/forge-extensions.md).

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Some streams are written by something this product does not run: a source system, a connector, a simulator, a scanner gateway. Mark such an expose with `producer` (schema 0.7.7) so that `fluid apply` leaves the stream to its producer instead of stopping the whole product:

```yaml
exposes:
  - exposeId: desk_scans
    kind: stream
    producer:
      kind: external
      system: front-desk scanner
      description: Written by the scanner gateway, not by a build of this product.
    binding:
      platform: kafka
      format: kafka_topic
      location:
        topic: library.desk-scans
        host: broker.example:9092
```

`kind: external` is the only value. `system` and `description` are optional and say who writes the records. The marker says who writes the records, not who creates the topic: a Kafka topic can still be created by [`fluid apply --provider kafka`](../providers/kafka.md).

- **`fluid apply`** applies everything forge-cli serves and leaves the stream alone, where it used to stop with `apply_platform_unsupported` unless a Flink build claimed the topic. On the local provider the plan says `expose 'desk_scans' declares an external producer; nothing to land`. `apply_platform_unsupported` now names `producer` as the first fix.
- **`fluid verify`** and **`fluid diff`** report the stream as skipped and as not checked (`desk_scans [kafka] not_checked`), never as passing. A Kafka topic that names a Confluent registry subject is still read from its registry.
- **No build is needed.** A build that declares no `outputs` does not count an external expose among the exposes it might write, so such a build beside a table and a marked topic plans the table; `fluid validate` adds a note.
- **`fluid validate` refuses the marker** on any kind other than `topic` and `stream`, because forge-cli lands the data of every other kind itself and the marker would make apply skip it without a word, and next to a build that names the expose in `outputs`: `builds[0] names 'desk_scans' in outputs, so forge-cli runs a writer for it, and one expose has one writer. Remove producer, or remove 'desk_scans' from the build's outputs.`
- The ODCS export carries the marker in `fluidExtras`. Until the FLUX simulator and Command Center take the schema, they refuse a contract that uses the field.

::: warning Known limit
`fluid verify --strict` of a contract whose only streams are marked external exits `1` with `nothing was verified: all 1 expose(s) were skipped (1 with no verifier for the binding: desk_scans)`. The exit code is right, since nothing was checked, but the cause it names is not: the stream is skipped because it has an external producer. A contract that also holds a table that is checked passes `--strict` with exit `0`.
:::

### Flink jobs: `engine: flink`

*(since 0.21.0, [forge-cli #731](https://github.com/Agenticstiger/forge-cli/pull/731))* A long-running Flink job, typically Flink SQL from Kafka to Kafka on the [Flink Kubernetes Operator](https://nightlies.apache.org/flink/flink-kubernetes-operator-docs-main/) or on AWS Managed Service for Apache Flink, declares `engine: flink` (schema 0.7.6). On 0.7.6 and earlier, forge-cli validates and plans the build but ships no runner for it: the platform that runs the job executes it.

*(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* A 0.7.7 build with `properties.parameters.flink.management: operator` is the one case where forge-cli does run the job: it deploys the build to a Kubernetes cluster that runs the Flink Kubernetes Operator, and `fluid plan`, `fluid apply`, `fluid diff` and `fluid verify` handle it. [Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md) covers that preview. The rest of this section describes the 0.7.6 and earlier behaviour, and a 0.7.7 build without `management: operator`.

```yaml
fluidVersion: "0.7.6"
builds:
  - id: reconcile
    engine: flink
    pattern: embedded-logic
    outputs: [service_instances_full]
    properties:
      language: flink_sql
      sql: |
        INSERT INTO service_instances_full
        SELECT i.id, i.status, v.location
        FROM service_instances i
        JOIN inventory v ON i.id = v.instance_id
      parameters:
        parallelism: 2
        upgradeMode: last-state
    execution:
      runtime:
        platform: kubernetes
```

- **Deployment settings go under `properties.parameters`.** `embeddedLogicPattern` is closed, so `parallelism` beside `sql` fails validation with `Additional properties are not allowed ('parallelism' was unexpected)`. Name them as the operator does: `parallelism` and `upgradeMode` (`savepoint`, `last-state`, `stateless`) from its job spec, and `flinkConfiguration`.
- **`fluid apply --mode amend-and-build`**, for a build that is not managed (0.7.6 and earlier, or 0.7.7 without `management: operator`), prints `Build 'reconcile' - engine 'flink' runs on kubernetes, outside forge-cli; there is nothing for forge-cli to run.` and counts the build on its own summary line, `Run outside forge-cli: 1`. A contract whose only builds run elsewhere exits 0; it is not "every build was skipped". The apply run report records the build as `skipped` with `reason: runs_outside_forge`.
- **No planner runs its SQL.** The local, AWS, GCP and Snowflake planners never turn it into a DuckDB, Athena, BigQuery or Snowflake statement, and the local planner lands nothing for an expose the job writes. In a contract that mixes a Flink build with a local one, name each build's exposes in `outputs`: when it cannot tell which build writes an expose, the local planner lands neither and warns.
- **Schedules and generated code.** `fluid generate schedule` gives the build no task or DAG, and a contract with no other build has nothing to schedule (exit 0). `fluid generate transformation` says there is no code to generate for it. Leave `execution.trigger` out for a continuous job, or *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* say so with `trigger: {type: continuous}` (see [Continuous builds](#continuous-builds-trigger-type-continuous)).
- **On 0.7.5**, `engine: flink` fails validation. A 0.7.5 contract declares the same job with `properties.language: flink_sql` (with `engine: sql`, say), and forge-cli treats it the same way.

### Continuous builds: `trigger.type: continuous`

*(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* A build whose job its platform keeps running, such as a Flink job or a `kafka-connect` or `debezium` connector, can say so (schema 0.7.6):

```yaml
fluidVersion: "0.7.6"
builds:
  - id: ingest
    engine: kafka-connect
    pattern: acquisition
    execution:
      trigger:
        type: continuous
```

- **No scheduler starts it.** `fluid generate schedule`, `fluid schedule-sync` and the `fluid apply` DAGs leave the build out. A connector used to get a nightly `0 2 * * *` task. A contract whose every build is continuous or runs outside forge-cli has nothing to schedule:

  ```text
  Every build runs outside forge-cli (a Flink job, for example) or continuously
  (trigger.type: continuous), so there is nothing to schedule. No files written.
  ```

- **It takes no other trigger.** `cron`, `schedule`, `datasets`, `event` and `timetable` are refused beside it, as Databricks Jobs refuses a continuous trigger beside any other, and the error names the field and the trigger type that takes it:

  ```text
   1. builds[0].execution.trigger: cron is not allowed with type continuous: a continuous job runs all the time, so its trigger takes no other trigger. Remove cron, or set type: schedule.
  ```

  It is not Airflow's `@continuous`, which starts batch runs back to back.
- **On 0.7.5**, `continuous` fails validation: `'continuous' is not one of ['schedule', 'event', 'manual', 'dependency', 'dataset', 'schedule_and_dataset', 'timetable']`.
- **Where it belongs.** Declare it on a build that runs outside forge-cli or on a connector. *(since 0.22.0, [forge-cli #737](https://github.com/Agenticstiger/forge-cli/pull/737))* On a build forge-cli runs as a batch run, [`fluid validate` warns](../cli/validate.md#a-continuous-trigger-on-a-batch-build), so `--strict` fails. The dbt and python runners refuse the trigger and say why (exit `1`), and the python runner takes every build no other runner does, such as one with no engine or a local `spark` script; an inline-SQL build, or a `duckdb`, `airbyte`, `meltano` or `dlt` acquisition, runs only when `fluid apply` runs builds. A continuous `spark`, `glue` or `custom` build that names a `runtime.platform` other than `local` gets no warning: `fluid apply --mode amend-and-build` leaves it to that platform, as it does a Flink job. [`fluid scaffold-composer`](../cli/scaffold-composer.md) writes no DAG for a contract whose every build is continuous or runs outside forge-cli.
- **Overlays.** An environment overlay cannot turn a scheduled build continuous: an overlay cannot delete the base's `cron` or `schedule`, and setting it to `null` is refused too. Declare the trigger in each environment's overlay instead of in the base.
- **A DAG deployed earlier stays.** When every build of a product becomes continuous, it gets no `schedule/` artifacts, so pipeline stage 11 skips `fluid schedule-sync`, and a DAG deployed for the product before stays in the scheduler: remove it by hand.

## `exposes[]` - the consumer-facing API

```yaml
exposes:
  - exposeId: bitcoin_prices
    title: Bitcoin Hourly Prices
    kind: table                        # see expose.kind enum below
    binding:
      platform: local
      format: parquet
      location:
        path: ./runtime/out/bitcoin_prices.parquet
    contract:
      schema:
        - name: price_timestamp
          type: TIMESTAMP
          required: true
        - name: price_usd
          type: NUMERIC
          required: true
```

An expose needs `exposeId`, `kind`, `binding` and `contract`. The schema lives at `exposes[].contract.schema`. Quality rules live one level deeper at `exposes[].contract.dq.rules` (see [Quality, SLAs & Lineage](./quality-sla-lineage.md)).

`expose.kind` is one of:
`table` · `view` · `api` · `file` · `stream` · `topic` · `feature_store` · `model` · `vector` · `graph` · `time_series` · `other`

## `binding` - the physical landing target

`binding.platform` is one of (schema `0.7.5`):
`gcp` · `aws` · `azure` · `snowflake` · `databricks` · `kafka` · `confluent` · `local` · `kubernetes` · `postgres` · `pgvector` · `other`

`binding.format` is one of (schema `0.7.5`):
`bigquery_table` · `snowflake_table` · `snowflake_view` · `gcs_file` · `s3_file` · `http_api` · `grpc_api` · `pubsub_topic` · `kafka_topic` · `delta_table` · `iceberg` · `parquet` · `csv` · `json` · `redshift_table` · `redshift_serverless` · `redshift_external_schema` · `postgres_table` · `athena_table` · `glue_table` · `pgvector_table` · `other`

`binding.location` is a closed set of keys: any key outside the schema, such as `prefix`, fails with `exposes[0].binding.location: Additional properties are not allowed`. The keys each format reads:

| Format | `location` keys to set |
|--------|--------------------------|
| `bigquery_table` | `project`, `dataset`, `table` (`region` optional) |
| `snowflake_table` | `database`, `schema`, `table` |
| `s3_file` | `bucket`, `path` (`region` recommended). `path` is the bucket-relative prefix. |
| `parquet` / `csv` on `aws` | `bucket`, `path`, plus `database` and `table` for the Glue table, and `region` |
| `parquet` / `csv` on `local` | `path` |

For `s3_file`, the key is `path`, and `prefix` is not a key. `fluid generate iac` with `bucket`, `path` and `region` writes the bucket; with `prefix` the contract does not validate.

### Where a local `path` points

The rules for every local path, inputs included, are in [Local provider: where paths resolve](../providers/local.md#where-paths-resolve).

A relative `location.path` on `platform: local` resolves against the **contract's directory**, not the directory you run `fluid` from. That holds for the build, for the local provider, and for `fluid verify` and `fluid diff`, so a relative output lands under the contract's directory:

```bash
fluid apply orders/contract.fluid.yaml --yes --mode amend-and-build   # from the parent directory
ls orders/out
```

```text
orders.parquet
```

`{{ env.NAME }}` in a local `path` resolves the same way in the writer, `verify` and `diff`, so products built in separate CI workspaces can share a data directory:

```yaml
location:
  path: "{{ env.SHOP_DATA }}/orders.parquet"
```

An absolute path outside the directories the engine may read and write is refused by the [DuckDB sandbox](../advanced/duckdb-sandbox.md). Declaring `/tmp/out/orders.parquet` as an output path fails with `The contract declares '/tmp/out/orders.parquet' ..., outside the directories it may read and write`.

### Moving a product to another platform

Changing `platform: local` to `platform: gcp` and nothing else does not retarget a contract. On 0.18.1, `fluid validate` passes with a warning, and `fluid generate iac` and `fluid apply` would emit nothing for the port:

```text
⚠️  1 warning(s)
 1. expose 'orders': platform=gcp resolves to no GCP resource — binding.format
is 'parquet' and binding.location names none of dataset (BigQuery), bucket
(Cloud Storage), topic (Pub/Sub). `fluid generate iac` and `fluid apply` would
emit nothing for this port.
```

The platform, the format and the location all change. Keep them out of the base contract by putting each cloud's binding in an overlay file beside it ([Environments and overlays](./environments-and-overlays.md) says how `--env` finds and merges it; [One contract, two clouds](../recipes/one-contract-two-clouds.md) deploys the result to both). The base stays on `local`:

```yaml
# contract.fluid.yaml (excerpt)
exposes:
  - exposeId: orders
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/orders.parquet
```

```yaml
# overlays/aws.yaml
exposes:
  - binding:
      platform: aws
      format: parquet
      location:
        bucket: <your-lake-bucket>
        path: bronze/orders/
        database: shop
        table: orders
        region: eu-west-1
```

```bash
fluid validate contract.fluid.yaml --env aws
fluid generate iac contract.fluid.yaml --env aws --out iac
```

```text
Wrote OpenTofu module: iac/main.tf.json  (provider: aws, 3 resources)
```

The three resources are a Glue database, a Glue table whose location is `s3://<your-lake-bucket>/bronze/orders/`, and the S3 bucket. The schema, quality rules and governance blocks stay as they are in the base file. The overlay patches `exposes[0]` by position and changes only the binding; see [Per-environment overlays](../recipes/per-environment-overlays.md) for the merge rules. The [switch-clouds recipe](../recipes/switch-clouds.md) covers `--provider`.

## Multi-expose products: one product, many surfaces

Most data products produce one output. Some produce several: a Gold table for analysts, a feature_store view for the ML team, a Pub/Sub topic for downstream consumers. Add multiple `exposes[]` entries:

```yaml
accessPolicy:
  grants:                                 # who reads which expose
    - principal: group:analysts@company.example.com
      permissions: [read]
      resources: ["$.exposes[?(@.exposeId=='customer_360_table')]"]
    - principal: group:ml-team@company.example.com
      permissions: [read]
      resources: ["$.exposes[?(@.exposeId=='customer_360_features')]"]
    - principal: serviceAccount:training@<project>.iam.gserviceaccount.com
      permissions: [read]
      resources: ["$.exposes[?(@.exposeId=='customer_360_features')]"]

exposes:
  - exposeId: customer_360_table          # for analysts
    kind: table
    binding:
      platform: gcp
      format: bigquery_table
      location: { project: prod, dataset: analytics, table: customer_360 }
    contract:
      schema:
        - { name: customer_id, type: STRING }

  - exposeId: customer_360_features       # for ML
    kind: feature_store
    binding:
      platform: gcp
      format: bigquery_table
      location: { project: prod, dataset: features, table: customer_360_v1 }
    contract:
      schema:
        - { name: customer_id, type: STRING }

  - exposeId: customer_changes            # for downstream
    kind: stream
    binding:
      platform: gcp
      format: pubsub_topic
      location: { project: prod, topic: customer-changes }
    contract:
      schema:
        - { name: customer_id, type: STRING }
```

`builds[]` is a list on the contract, not on an expose, and each BigQuery expose gets its own audience through the `resources` of an `accessPolicy` grant. A grant without `resources` covers every expose, and `policy.authz.readers` grants no table access on GCP. A grant that names only some of the tables in a dataset is written on those tables: see [Scoping a grant to an expose](../providers/gcp.md#scoping-a-grant-to-an-expose). The GCP emitter writes no access on a Pub/Sub topic, so grant who may read `customer_changes` outside the contract. Which build writes which expose is the `outputs` rule [above](#outputs-which-expose-a-build-writes).

### Two exposes on one table

*(since 0.56.0)* When two exposes stand on one table and only one restricts a column, `fluid validate` (as a note, so `--strict` and `fluid ship` end as before), `fluid generate vector` and the start of `fluid mcp output-port serve` name both exposes, the table and the column. What the output ports hand on stays as it was. To end the message, restrict the column in both exposes, or bind the open one to a view without it. The AI-ready agent does not label such a column for embedding. A data profile no longer releases a small public table whole when a rule names one of its columns in other letters or by a nested field, names no column of the table, or stands on another expose of the same table.

## `consumes[]` - depending on another product

When your product depends on another product (Silver reading Bronze, Gold reading Silver), declare it in `consumes[]`. Each entry is a logical address, the upstream's `productId` and the `exposeId` you read:

```yaml
consumes:
  - productId: bronze.shop.orders_v1
    exposeId: orders
    purpose: Revenue by region
    versionConstraint: "^1.0.0"
```

`productId` and `exposeId` are required. The entry also accepts `versionConstraint`, `qosExpectations`, `requiredPolicies`, `purpose`, `tags` and `labels`, and nothing else: a `consumeId`, a `contract:` block, or an `alias`/`product`/`expose` key fails validation with `consumes[0]: Additional properties are not allowed`. There is no `{{ alias }}` templating in SQL. An entry carries no physical address; it is resolved when a build runs.

### Worked example: a Silver product reading a Bronze product

Two contracts in one workspace ([Workspaces](./workspaces.md) covers the file and how a build finds its upstream). `fluid.workspace.yaml` marks the workspace root (create it by hand, or let `fluid init` write one beside a project it scaffolds):

```text
shop/
├── fluid.workspace.yaml
├── orders/
│   ├── contract.fluid.yaml
│   └── data/orders.csv
└── order-summary/
    └── contract.fluid.yaml
```

```yaml
# shop/fluid.workspace.yaml
schema_version: 1
kind: WorkspaceConfig
workspace:
  name: shop
  provider: local
```

`orders/contract.fluid.yaml` is the upstream. It reads a CSV and lands `out/orders.parquet`:

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: bronze.shop.orders_v1
name: Shop Orders
metadata:
  layer: Bronze
  owner:
    team: shop-data
    email: shop-data@example.com
builds:
  - id: load_orders
    pattern: embedded-logic
    engine: sql
    properties:
      sql: SELECT order_id, customer_id, amount, region FROM raw_orders
      parameters:
        inputs:
          - name: raw_orders
            path: data/orders.csv
            format: csv
exposes:
  - exposeId: orders
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/orders.parquet
    contract:
      schema:
        - name: order_id
          type: INTEGER
        - name: customer_id
          type: STRING
        - name: amount
          type: NUMERIC
        - name: region
          type: STRING
```

`order-summary/contract.fluid.yaml` is the downstream. Its SQL reads the upstream by `exposeId`, `FROM orders`:

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: silver.shop.order_summary_v1
name: Order Summary by Region
metadata:
  layer: Silver
  owner:
    team: shop-analytics
    email: shop-analytics@example.com
consumes:
  - productId: bronze.shop.orders_v1
    exposeId: orders
    purpose: Revenue by region
builds:
  - id: summarize
    pattern: embedded-logic
    engine: sql
    properties:
      sql: |
        SELECT region, COUNT(*) AS orders, SUM(amount) AS revenue
        FROM orders
        GROUP BY region
exposes:
  - exposeId: order_summary
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/order_summary.parquet
    contract:
      schema:
        - name: region
          type: STRING
        - name: orders
          type: INTEGER
        - name: revenue
          type: NUMERIC
```

Build the upstream, then the downstream, with `--mode amend-and-build`:

```bash
cd shop/orders && fluid apply contract.fluid.yaml --yes --mode amend-and-build
cd ../order-summary && fluid apply contract.fluid.yaml --yes --mode amend-and-build
```

```text
🔷 Build 'summarize' (embedded-SQL / local DuckDB)
   ⬅ consumes bronze.shop.orders_v1/orders as view "orders": .../shop/orders/out/orders.parquet
   ...
   ✅ Completed in 0.03s — 1 action(s) executed
```

`out/order_summary.parquet` holds one row per region:

| region | orders | revenue |
|---|---|---|
| eu | 2 | 162.25 |
| us | 1 | 80.5 |

Plain `fluid apply` (the default `--mode amend`) does not resolve `consumes[]`. The same downstream contract fails there, because nothing created a view called `orders`:

```text
❌ Deployment failed: Unknown error

Action Errors:
  1. ✗ unknown: Catalog Error: Table with name orders does not exist!
Did you mean "pg_prepared_statements"?
```

### How an embedded-SQL build resolves each entry

On the local DuckDB engine, `--mode amend-and-build` resolves `consumes[]` like this:

- **Which entries.** An entry is read when the SQL names a relation equal to its `exposeId`, as DuckDB's own parser sees the query. Each entry the SQL reads becomes a view named by its `exposeId`. An entry the SQL does not read is lineage only: the build prints `lineage only, the SQL reads no relation named 'ghost', so it is not resolved` and carries on.
- **Which contract.** The one declaring `id: <productId>` in a file named `contract.fluid.yaml` or `contract.fluid.json`, found under the nearest directory above the downstream contract that holds `fluid.workspace.yaml`, up to four directories deep. Directories such as `dist`, `build`, `out`, `runtime` and `.fluid` are skipped. Add other roots, colon-separated, with `FLUID_UPSTREAM_CONTRACTS`; an upstream kept outside the workspace builds when its root is listed there. An id declared by two files fails the build, naming both.
- **Which binding.** The upstream is loaded with the same `--env` overlay as the run, so `--env aws` reads the upstream's `aws` binding and a local run reads its local one. A local binding is read at the `location.path`, relative to the **upstream** contract's directory. An `aws` binding with `bucket` and `path` is read as `s3://<bucket>/<path>/*.<ext>`. A `gcp` `bigquery_table` binding is read from that table. Another warehouse's table, a stream, or a GCS or Azure prefix cannot be read and fails naming the platform. The AWS and BigQuery reads are described from the v0.18.1 source and were not run against a cloud.
- **An explicit input wins.** A `parameters.inputs` entry whose `name` equals the `exposeId` binds that view by hand, and the `consumes[]` entry is not resolved at all. This is how an upstream the engine cannot read, such as a federated one, is still bound.
- **Unresolved fails before any SQL runs.** An entry the SQL reads that matches no contract fails the build:

  ```text
  ❌ consumes bronze.shop.nope_v9/orders: no contract in the workspace declares id 'bronze.shop.nope_v9'
     why: Looked in .../shop (the workspace root), four directories deep, in files named contract.fluid.yaml or contract.fluid.json.
     fix: Check the productId, keep the upstream contract under the directory holding fluid.workspace.yaml, or add its repository to FLUID_UPSTREAM_CONTRACTS.
  Or bind it by hand: a builds[].properties.parameters.inputs entry named 'orders' (with the path to read) wins over the consumes entry and is used as is.
  ```

  An entry that names the contract's own `id` fails the same way (`the contract consumes its own id`), because it would read the file the build is about to overwrite.

A contract saved as `silver.orders.fluid.yaml` is not found by this walk. The composition check in `fluid validate` scans `*.fluid.yaml` instead, so the two lookups can disagree about the same file.

### What `consumes[]` does elsewhere

| Where | What it does with `consumes[]` |
|---|---|
| `fluid validate` | Checks the entry's shape. Does not check that the upstream exists: a `productId` that no contract declares validates. Applies the [composition rule](../data-products/product-type.md#composition-rules) when it can find the upstream's product type. |
| `fluid plan` | Nothing. A contract that consumes a product that does not exist plans and saves the plan. |
| `fluid apply --mode amend-and-build` | Resolves entries for embedded-SQL builds on DuckDB, as above. |
| `fluid generate transformation` (dbt engine) | Writes the entries as dbt `sources` in `models/sources.yml`. |
| `fluid generate transformation` (other engines) | Warns `consumes_not_wired`: the engine does not read `consumes[]`, so nothing it generates comes from the declared upstreams. |
| `fluid generate artifacts` | Writes each entry as a reference to the upstream product in the ODCS, ODPS-Bitol and OPDS output. |
| `fluid policy-compile` | Nothing. It derives grants from `accessPolicy` only, so a Silver product does not get read access on its upstream from `consumes[]`. |

`fluid forge` can pre-fill `consumes[]` from existing products with `--from-product`; see [Consume a data product](../data-products/consume.md).

## Build execution: where SQL and Python run

`builds[].execution` holds the trigger, retries and runtime. This `hybrid-reference` build runs a Python script and a schedule trigger:

```yaml
builds:
  - id: bitcoin_price_ingestion
    pattern: hybrid-reference
    engine: python
    repository: ./scripts
    properties:
      model: ingest                    # runs ./scripts/ingest.py
    execution:
      retries:
        maxAttempts: 3
        backoffStrategy: exponential   # fixed | exponential | linear
      trigger:
        type: schedule
        schedule: "0 * * * *"          # hourly
        timezone: UTC
```

`trigger.type` is one of `schedule`, `event`, `manual`, `dependency`, `dataset`, `schedule_and_dataset`, `timetable`, and in 0.7.6 `continuous` (see [Continuous builds](#continuous-builds-trigger-type-continuous)); `scheduled` is not a value, and the cron expression goes in `schedule` (`cron` is also accepted). `fluid apply --mode amend-and-build` runs the script with the contract's directory as its working directory.

With a `schedule` trigger, `fluid generate schedule contract.fluid.yaml --out <dir>` writes an Airflow DAG with `SCHEDULE = '0 * * * *'`. The DAG's task runs `fluid apply ... --mode amend-and-build --build-id <id> --yes`.

`execution.runtime` selects where the build runs. For an embedded-SQL build the key that matters is `platform`, described [above](#which-builds-fluid-apply-runs). The schema also defines `image`, `environment`, `resources`, `timeout`, `serviceAccount` and `executor` under `runtime`.

## Fields that need `fluidVersion` 0.7.6

These fields need schema `0.7.6` or later. The contract has to name it in `fluidVersion`. On `0.7.5` a new key fails with `Additional properties are not allowed`, and a new value of an existing field, such as `engine: flink` or `trigger.type: continuous`, fails as not one of the allowed values.

- **`consumers[]`** (top level) declares the dashboards, notebooks, analyses, ML jobs and applications built on this product: `name` and `type` (`dashboard`, `notebook`, `analysis`, `ml`, `application`) are required, and `label`, `owner`, `url`, `maturity` (`high`, `medium`, `low`), `description` and `exposeIds[]` are optional. It is shaped like a dbt exposure. Nothing reads it: the schema marks it reserved, and it is carried into `plan.json` unchanged.

  ```yaml
  consumers:
    - name: weekly_revenue_dashboard
      type: dashboard
      owner:
        team: finance
        email: finance@example.com
      maturity: high
      exposeIds: [revenue]
  ```

- **`consumes[].upstreamWorkspace` and `upstreamDigest`** pin an upstream that lives in another mesh ([Federated upstreams](./federation.md)). `upstreamWorkspace` is the federated workspace's id; `upstreamDigest` is the `sha256:<64 hex>` digest of the upstream contract, which `fluid contract digest <file>` prints. `fluid apply` compares it with the upstream's live digest.
- **`binding.principals`, `binding.encryption`, `binding.packaging`** (the first two, with `exposes[].lifecycle.expire`, are covered in [Governance parity](./governance-parity.md)) map the contract's logical principals to identities on a platform, set encryption at rest for S3 and BigQuery, and override packaging per expose.
- **`exposes[].lifecycle.expire`** deletes stored data once it is older than `retention`; it is `false` unless you set it.
- *(since 0.21.0, [forge-cli #731](https://github.com/Agenticstiger/forge-cli/pull/731))* **`builds[].engine: flink`** declares a job that runs outside forge-cli; see [Flink jobs](#flink-jobs-engine-flink).
- *(since 0.21.0, [forge-cli #732](https://github.com/Agenticstiger/forge-cli/pull/732))* **Overlays merge `builds`, `exposes` and `consumes` by identity**; see [How an overlay merges](./environments-and-overlays.md#how-an-overlay-merges).
- *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* **`builds[].execution.trigger.type: continuous`** declares a job its platform keeps running, which no scheduler starts; see [Continuous builds](#continuous-builds-trigger-type-continuous).

## Where to look next

- [Contract reference](../reference/README.md) - the field tables for each schema version, and [fields that need 0.7.6](../reference/preview-fields.md)
- [Semantic layer](./semantic-layer.md) - `exposes[].semantics`: entities, measures, dimensions and metrics
- [Contract fragments](./fragments.md) - split a contract into a root plus fragment files
- [Providers vs platforms](./providers-vs-platforms.md) - how `binding.platform` resolves to actual cloud SDKs
- [Quality, SLAs & Lineage](./quality-sla-lineage.md) - the `dq.rules`, `qos`, and `lineage` blocks
- [Governance & Policy](./governance-policy.md) - the `accessPolicy` and `agentPolicy` blocks
- [Product types](../data-products/product-type.md) - what an SDP, ADP or CDP may consume
- [DuckDB sandbox](../advanced/duckdb-sandbox.md) - what contract SQL may read and write
- [`fluid plan` walkthrough](/forge_docs/cli/plan) - what the planner emits per binding
