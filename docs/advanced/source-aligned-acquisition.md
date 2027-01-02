# Source-Aligned Acquisition

A source-aligned (Bronze, SDP) data product copies data out of a source system and lands it as it is. The `acquisition` build pattern lets you declare that copy in the contract, rather than writing the ingestion code or an Airflow DAG: you say what to read, which engine reads it, and where the result goes.

Acquisition arrived with schema `0.7.3`. The examples on this page use `0.7.5`, a stable schema.

<iframe
  src="/forge_docs/reels/source-aligned-bronze.html"
  width="100%"
  height="500"
  style="border: 1px solid #232a3d; border-radius: 12px; max-width: 1100px;"
  loading="lazy"
  title="Six months → sixty seconds — Fluid Forge source-aligned Bronze">
</iframe>

::: tip Where this fits
This page is the reference for the acquisition block: engines, where data lands, what each key does, and what the CLI enforces today. Pair it with [Product Types](../data-products/product-type.md) (the SDP/ADP/CDP vocabulary) and the [Postgres → DuckDB walkthrough](../walkthrough/source-aligned-postgres-duckdb.md) (a worked example).
:::

## Example: a CSV file to Parquet

Save this as `contract.fluid.yaml` next to a `data/orders.csv`, and install the local engine with `pip install "data-product-forge[local]"`.

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: bronze.orders
name: Orders Bronze
domain: sales
metadata:
  layer: Bronze
  owner:
    team: ingestion
    email: ingestion@example.com

builds:
  - id: ingest_orders
    pattern: acquisition
    engine: duckdb            # a build-level key, not under properties
    properties:
      source:
        kind: filesystem
        connection:
          uri: data/orders.csv
        mode: full_refresh
        streams: [orders]
      sink:
        format: parquet
      quality:
        gates:
          - rule: not_null
            columns: [order_id]
            severity: error
        onError: route_to_dlq
    outputs:
      - orders_raw

exposes:
  - exposeId: orders_raw
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/orders.parquet
    contract:
      schema: []
```

A source requires `kind` and `mode`. The build names the expose it fills in `outputs`, and that expose's `binding` decides where the data lands (see [Where the build lands data](#where-the-build-lands-data)).

```bash
fluid validate contract.fluid.yaml
fluid apply contract.fluid.yaml --mode amend-and-build --build-id ingest_orders --yes
```

```text
✅ Valid FLUID contract (schema v0.7.5)
...
duckdb.run stream=orders sql_chars=294
...
✅ Executed: 1
❌ Failed: 0
```

`--mode amend-and-build` is what runs the build. A plain `fluid apply` on a local contract takes the local provider's materialisation path and does not run the acquisition engine.

The run writes the Parquet file and one run record, next to a `.fluid/run-id.txt` that holds the run's id:

```text
.fluid/run-id.txt
.fluid/runs/bronze.orders/ingest_orders/runs/<run-id>.json
out/orders.parquet
```

`fluid runs status bronze.orders` and the other [`fluid runs`](../cli/runs.md) commands read those records.

## Ingestion engines

The engine is the build's `engine` key. The values the schema accepts for an acquisition build are `duckdb`, `dlt`, `meltano`, `airbyte`, `kafka-connect` and `debezium`. All of them implement the public `Runner` protocol in `fluid_build.api.runner` (see [API stability](./api-stability.md)).

| Engine | Reads | Needs |
|---|---|---|
| `duckdb` | `source.kind` of `filesystem` (CSV, Parquet, JSON), `postgres`, `mysql` or `mariadb`, `sqlite`, `http` | `pip install "data-product-forge[local]"` (DuckDB 1.5.0 or newer) |
| `dlt` | A dlt verified source, or your own `@dlt.source` module named in `properties.dlt.source_module` | The `dlt` package, for example `pip install "dlt[sql_database]"` for SQL sources |
| `meltano` | A Singer tap | The tap installed in the same environment, or an existing Meltano project named in `properties.meltano.project_dir` |
| `airbyte` | An Airbyte connector, through an Airbyte server or PyAirbyte | A reachable Airbyte server for `bring-your-own` and `managed`; the `airbyte` package for `embedded` |
| `kafka-connect` | A Kafka Connect source connector, driven over the Connect REST API | A Kafka Connect cluster |
| `debezium` | Change data capture from a database, through Kafka Connect or Debezium Server | A Kafka Connect cluster, or the `debezium-server` binary for `embedded` |

There are no `dlt`, `meltano`, `airbyte`, `kafka-connect` or `debezium` extras on the `data-product-forge` package: `pip install "data-product-forge[dlt]"` installs nothing extra. Install the engine's own dependency as shown.

Each runner declares which capabilities and deployment modes it supports. These are the values in the 0.18.1 runner classes:

| Engine | Capabilities | Deployment modes |
|---|---|---|
| `duckdb` | `full_refresh`, `incremental_append`, `schema_discovery`, `at_least_once` | `embedded` |
| `dlt` | `full_refresh`, `incremental_append`, `incremental_merge`, `schema_evolution`, `schema_discovery`, `at_least_once` | `embedded` |
| `meltano` | `full_refresh`, `incremental_append`, `incremental_dedup`, `schema_discovery`, `at_least_once` | `embedded`, `bring-your-own` |
| `airbyte` | `full_refresh`, `incremental_append`, `incremental_dedup`, `cdc`, `schema_discovery`, `at_least_once` | `embedded`, `bring-your-own`, `managed` |
| `kafka-connect` | `streaming`, `cdc`, `schema_discovery`, `at_least_once`, `exactly_once` | `bring-your-own`, `managed` |
| `debezium` | `streaming`, `cdc`, `schema_discovery`, `at_least_once` | `embedded`, `bring-your-own`, `managed` |

::: warning Rows lost by earlier releases
Through 0.56.0, `incremental_dedup` and `incremental_merge` with `duckdb`, and `incremental_append` and `incremental_dedup` with `meltano` into a local DuckDB file, kept only the rows of the last run. Through 0.55.0, `incremental_append` into BigQuery or one object in a bucket could also lose rows. Each still ended with success. All are repaired, but rows that are already lost do not come back by themselves: see [Get lost rows back](../upgrading.md#lost-rows-0-57-0).
:::

*(since 0.57.0)* A `duckdb` build refuses `incremental_dedup` and `incremental_merge`: use `incremental_append` or `full_refresh`. A `meltano` build in `incremental_append`, `incremental_dedup` or `cdc` into a local DuckDB file reads the whole source on each run and warns, and `fluid validate` says the same as a note. Rows that the source no longer has are not in the table. Set `full_refresh` to say so, or bind the expose to a platform that a Singer target writes.

*(since 0.56.0, [forge-cli #1616](https://github.com/Agenticstiger/forge-cli/pull/1616))* A DuckDB `incremental_append` build into BigQuery moves its position after the load, so a failed load is read again. Into one object in a bucket the mode cannot add rows: a run that would replace the object of an earlier run is refused before it reads anything. Use `full_refresh`, `binding.location.partitionBy` for a Glue table in Parquet or CSV, or without a Glue table a path of its own for each run. See [Incremental builds](../upgrading.md#incremental-append-0-56-0).

*(since 0.56.0)* Each `dlt`, `meltano` and `airbyte` build runs with its own `properties`. Through 0.55.0, in a contract with several builds, these engines read `properties.dlt`, `properties.meltano`, `properties.airbyte`, and for Meltano `properties.delivery` and `properties.quality`, from the first build, whichever build ran. Copy shared settings to each build. A run warns when the first build has such a block and the build of the same engine that runs has none. Each `dlt` build also has a working folder of its own.

### Build ids and outputs

*(since 0.56.0)* Give each build an `id` and name its `outputs`. These are refused now:

- two builds of one of the `duckdb`, `dlt`, `meltano` or `airbyte` engines, both without an `id`;
- an ingest build without an `id` whose `outputs` name no expose, as for one with an `id`;
- a `duckdb`, `dlt`, `meltano` or `airbyte` build with neither an `id` nor `outputs`, beside another build, in a contract with several exposes. The only build of a contract still writes to the first expose.

Two builds of different engines, both without an `id`, landed in the first one's expose; each lands in the expose its `outputs` name now. If you had two DuckDB builds without an `id`, or an SQL build on DuckDB before one, one build wrote over the other's output: give each an `id` and run both again. A DuckDB build without an `id` is also held to its own quality gates now, so a run can fail on rows that passed before.

### Asking for a capability

A build lists the capabilities it needs in `builds[].capabilities`. At apply time, the CLI compares that list with the engine's declared set and refuses a mismatch before running anything. `fluid validate` does not make this check.

```yaml
    engine: duckdb
    capabilities: [exactly_once]
```

```text
✗ runner `duckdb` does not support capability ['exactly_once']
why  build asks for capabilities=['exactly_once']; runner declares ['at_least_once',
'full_refresh', 'incremental_append', 'schema_discovery'].
fix  Switch engine to one declaring ['exactly_once'], or remove from build.capabilities.
```

This is the typed `CapabilityMismatchError`. Its `doc` link prints [Capability warnings](./capability-warnings.md), which is about LLM model capabilities for `fluid forge`, not about runners. The runner check is the one above.

### Contract text a connector expands

*(since 0.37.0, [forge-cli #1051](https://github.com/Agenticstiger/forge-cli/pull/1051))* Debezium Server reads its `application.properties` through SmallRye Config, which expands a `${...}` expression in any value, from its environment too. A Kafka Connect worker resolves `${provider:path:key}` in a connector config with the config providers it declares. So a `${` in contract text that reaches a connector could carry a variable or a file of the machine it runs on to a host the contract chose. A `kafka-connect` or `debezium` build, embedded Debezium Server included, now fails before it reads a secret, writes a file or makes a REST call when any of this text holds `${`, in a value of any type or in a key:

- the build's source: `kind`, `mode`, `connection` (its `secretRef` aside), `cursor_field`, `watermark`, `streams` and `reader`;
- the whole of `properties.debezium` or `properties.kafka-connect`, every setting in it, `extra_config` and `sink_connector_config` included, and for embedded Debezium Server the sink's type and config (`server.sink.type`, `server.sink.config`).

The runners check what they send as well: each line of Debezium Server's `application.properties`, the merged sink config, and each source connector config just before its REST call, so a setting forge derives from another part of the contract is covered too. The message names the key path and never the value:

```text
properties.source.cursor_field holds a ${...} expression (the value is not shown). The connector expands it where it runs, Debezium Server from its environment and a Kafka Connect worker through its config providers, so it could carry a variable or a file of that machine to a host the contract chose. Write the value itself; a secret belongs in a secretRef.
```

A key that holds `${` reads `a key under properties.source.connection.options holds a ${...} expression`, and an item of a list is named by its index, as in `properties.source.streams[1]`. A Java named-group replacement such as `transforms.route.replacement: "${tbl}"` in an `extra_config` is refused too, and `$1` still works, because it holds no `${`. The check runs when the build does, so `fluid validate` passes such a contract and `fluid apply` fails it.

A secret is a different case. The source's `secretRef` is not contract text, so the check does not read what it resolves to, and a Kafka Connect build sends that value as it is. Embedded Debezium Server expands a value from its environment too, so there a credential that holds `${` is refused, one the operator's store resolved included:

```text
debezium config entry debezium.source.database.password holds ${ in its value (the value is not shown), which Debezium Server would expand from its environment. A credential that holds ${ cannot be handed to Debezium Server: change it.
```

forge's own `${FLUID_DBZ_...}` lines, which carry the credentials it moves to the environment as [the derived config](#what-the-derived-config-holds) shows, are not affected.

### A password that a connector needs

Do not write a password in clear into a contract. For the source, `secretRef` in `source.connection` stays the way. A hand-written sink, `sink_connector_config` of a `kafka-connect` build, has no `secretRef`: write a placeholder for an environment variable.

```yaml
      kafka-connect:
        sink_connector_config:
          connection.url: jdbc:postgresql://dwh.shop.example:5432/dwh
          connection.user: loader
          connection.password: "{{ env.SINK_PASSWORD }}"
```

Where `fluid apply` runs, set the variable, and name it in the operator's list:

```bash
export FLUID_ACQUISITION_SECRET_REF_ALLOWLIST=SINK_PASSWORD
```

The connector then gets the value. The entry holds for every host, because Forge does not read the host inside a JDBC address. Without it the run stops:

```text
{{ env.SINK_PASSWORD }} is sent to a destination this check cannot read (builds[0].properties.kafka-connect.sink_connector_config.connection.url), and the operator has not paired SINK_PASSWORD with that host
```

The list is one value with commas, so keep the entries that the source already needs, such as `SHOP_PW@db.shop.example,SINK_PASSWORD`.

The same placeholder works in Debezium's `extra_config`, under the name of the setting that takes the password, such as `database.sslpassword`. `connection.password` is refused there: it would move where the source's secret is sent.

## Three deployment modes

Airbyte, Meltano, Kafka Connect and Debezium take a `deployment` block under their own properties key (`properties.airbyte.deployment`, `properties.meltano.deployment`, and so on). `duckdb` and `dlt` run inside the `fluid` process and have no `deployment` key.

| `deployment.mode` | Runs where |
|---|---|
| `embedded` *(schema default)* | Inside the `fluid` process, or for Debezium as a local Debezium Server. |
| `bring-your-own` | On a server you already run. Set `server_url`, and `auth.secretRef` for the credential. |
| `managed` | On infrastructure the contract describes in a `managed` block. |

```yaml
      airbyte:
        connector_image: airbyte/source-postgres
        deployment:
          mode: managed
          managed:
            target: kubernetes     # docker | kubernetes | terraform | opentofu
            profile: small         # small | medium | large
```

`managed.target` is required when the mode is `managed`. The block also accepts `chart`, `values_overlay`, `secrets` and `network.egressAllowList`.

When `deployment.mode` is not set, the Airbyte runner uses `bring-your-own`, not the schema's `embedded` default.

## Where the build lands data

The expose binding that the build lists in `outputs` decides where the build writes. This table is for the DuckDB engine; [the other engines](#dlt-meltano-and-airbyte) are below. `sink` only decides the file format. There is no `location` key under `sink`, and a contract that sets one fails validation.

The destination is chosen in this order:

| Binding | The build writes |
|---|---|
| A BigQuery table | A staging file, which a load job then loads into the table. |
| A Databricks table | The rows of one stream, loaded into the table. |
| `aws`, `gcp` or `azure`, with `location.bucket` and `location.path` | `<s3, gs or azure>://<bucket>/<path>/<table>.<ext>`. `path` is relative to the bucket and is always treated as a prefix. `<table>` is `location.table`, or the stream name when the binding has none. |
| `local`, `duckdb` or no platform, with `location.path` (also `aws` with a local path and no bucket) | A local file at that path, relative to the contract's directory. |
| `local`, `duckdb` or no platform (or `aws`), naming no place | `out/<stream>.<ext>` in the contract's directory. |

A `path` that is already a full URI (`s3://...`) is used as written. When the build reads more than one stream into local exposes, `location.path` is not used and each stream lands at `out/<stream>.<ext>`.

*(since 0.58.0)* Where the files are named after the streams, a stream that is a relative path keeps its folders: `./data/people.csv` lands at `out/data/people.csv.csv`. A stream with `..` in it is refused, and so are two streams that would write one file. A stream that is an absolute path writes its file beside the source, as before.

*(since 0.56.0)* A DuckDB build no longer reports success for rows it left on this machine. The following are refused before anything connects, with what to change:

- `aws` with a bucket, a database or a table, or `gcp` or `azure` with a bucket, and no `location.path`;
- several streams with an `s3://`, `gs://` or `azure://` location, or a bucket, and several streams when an output is a BigQuery or Databricks table. Write one build per stream;
- a `location.bucket` from a variable that is not set;
- a platform that DuckDB does not write, such as `snowflake`, `kafka`, `confluent`, `postgres`, `pgvector`, `kubernetes` or `other`. Bind the expose as `local` to keep a file here;
- `gcp` or `azure` with no bucket and no full address such as `gs://` in `location.path` (a Pub/Sub topic, for example), and a Kinesis stream or Redshift on `aws` without a `location.path`;
- more outputs than streams. The build writes one output per stream. Two exposes with the same path or table count as one, and a further output on `pgvector`, `kafka` or `confluent`, which another stage delivers, is a warning.

`platform: s3`, `glue`, `athena`, `redshift`, `gcs` or `google` with a bucket and a path lands in the bucket, as `aws` and `gcp` do.

If an earlier release ran such a build, its rows are in `out/` beside the contract and the table or bucket it names is empty: fix the binding and run it again. A build that wrote `out/` on purpose needs `platform: local`. With more outputs than streams, the first output holds the rows and only the later ones are empty.

*(since 0.56.0)* A DuckDB build does not load into BigQuery when neither the binding's `location.project` nor `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT` or `CLOUDSDK_CORE_PROJECT` names a project. It stops before it reads the source.

```yaml
exposes:
  - exposeId: orders_raw
    kind: table
    binding:
      platform: aws
      format: parquet
      location:
        bucket: acme-lake
        path: bronze/orders
        database: bronze
        table: orders
        region: eu-west-1
```

With this binding the build writes `s3://acme-lake/bronze/orders/orders.parquet`. The Glue table that `fluid generate iac` emits for the same binding points at `s3://acme-lake/bronze/orders`, so the catalog and the data share one prefix. The destination's DuckDB extensions and credentials come from the destination, not from the source. The AWS-side view of the same landing is in [Where a build lands data](../providers/aws.md#where-a-build-lands-data).

`sink.format` takes `iceberg`, `delta`, `parquet`, `csv`, `json`, `snowflake_table`, `bigquery_table`, `redshift_table` or `duckdb_table`, with optional `catalog` and `partitionBy`. The DuckDB runner writes `parquet`, `csv` and `json` files. A streaming build's `sink.catalog` must name the same Iceberg catalog as the expose it writes *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)*; see [Iceberg catalogs](#iceberg-catalogs-location-catalog).

### dlt, Meltano and Airbyte

*(since 0.56.0)* A `dlt`, `meltano` or `airbyte` build no longer reports success when its rows would go to a local store instead of where its expose is bound. It fails before it reads a row, names the binding and says what to set. An expose is on this machine when its platform is `local` or `duckdb`, or it has none, and its path is no address such as `s3://`. For any other expose, these fail:

| Build | Fails | What to do |
|---|---|---|
| `dlt` | Without `properties.dlt.destination`, or with `destination: filesystem`, which writes a local folder. `destination: duckdb` still runs and warns that the bound table is not filled. | Set the destination where the rows belong. |
| `meltano` | Unless the platform is `snowflake`, `bigquery`, `redshift` or `postgres`, or the format starts with one of these names and `_`. | Use another engine, or bind the expose as `local`. |
| `airbyte`, `embedded` | When forge finds no PyAirbyte cache for the platform. BigQuery is such a case for now. | Run it on an Airbyte server, use another engine, or bind as `local`. |
| `airbyte`, on a server | Without `properties.airbyte.destination_definition_id`, unless the platform is `snowflake` or `gcp`, or the format names Snowflake, BigQuery or Postgres. | Set the destination. |

One build of these engines writes all its rows to one place, so outputs bound to different platforms fail too (a `dlt` build with a destination and an Airbyte build with a `destination_definition_id` are not checked). `fluid validate`, `fluid plan` and `fluid apply --dry-run` do not report these builds yet.

If a `dlt` build loads incrementally and you now give it another destination, set a new `properties.dlt.pipeline_name` too, or only newer rows arrive. If you set `DLT_DATA_DIR` yourself, all dlt builds share that folder.

*(since 0.56.0)* For BigQuery:

- A `dlt` or `meltano` build makes a missing dataset in the region of the binding (`binding.location.region`). For Meltano, `location` in `properties.meltano.target_config` wins. For dlt, `DESTINATION__BIGQUERY__LOCATION` wins.
- A `dlt` build writes into the project of its binding, then into the one named by `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT`, `CLOUDSDK_CORE_PROJECT`, `GCP_PROJECT`, `BIGQUERY_PROJECT` or `PROJECT_ID`, in that order. With none, it stops before it opens the source. `DESTINATION__BIGQUERY__PROJECT_ID` or dlt's own config files win.
- BigQuery outputs of one build in different projects or regions are refused.

BigQuery cannot move a dataset, and runs a load only where the dataset is. If a dataset an earlier release made is in another region than the binding, load into a new dataset. Check the project and region of your datasets after the upgrade if your data must stay in a region.

### What the DuckDB sandbox allows

For the DuckDB engine, each connection runs in DuckDB's own sandbox ([DuckDB sandbox](./duckdb-sandbox.md)). For an acquisition build that means:

- A local source and each landing path must sit in the contract's directory, its FLUID workspace, or a directory in `FLUID_DUCKDB_ALLOWED_DIRS`. Anything else is refused before the build runs:

  ```text
  ✗ The contract declares '/data/landing/orders.csv' (...), outside the directories it may read
  and write (...). The operator can allow a directory with FLUID_DUCKDB_ALLOWED_DIRS.
  fix  Move the file under the contract's directory or its workspace, or, as the operator, list
  its directory in FLUID_DUCKDB_ALLOWED_DIRS (separated by ':').
  ```

- Name a file or a glob as the source `uri`. As of 0.18.1, a `uri` that names a directory outside the contract's directory is refused even when `FLUID_DUCKDB_ALLOWED_DIRS` lists it; `<dir>/orders.csv` or `<dir>/*.csv` works.
- A `source.kind: http` source is read from the URL you declare, and a declared `s3://` location is reachable. These are acquisition builds; SQL written inside a contract cannot read an `http(s)` URL.

*(since 0.56.0)* A DuckDB source that cannot be set up (a sqlite source without a path, a file outside the allowed directories, a refused `connection.s3` or `connection.azure` block) fails its own build with a run record, instead of stopping the whole apply. A sqlite source is attached read-only, and a path with no database fails instead of creating an empty one. When the source's columns cannot be read, the schema check gives the warning `schema_gate_skipped`.

## Connector names

*(since 0.56.0)* `fluid validate`, `fluid plan` and `fluid apply` refuse two `kafka-connect` or `debezium` builds that lead to one connector name on one Kafka Connect cluster, and two Debezium builds with one `server_name` there. Before, the build that ran last replaced the other's connector without a word. A value written as `{{ env.X }}` is compared as what it stands for where the variable is set.

Leave the build that ran last as it is, so its connector keeps its name. Set `connector_name` on the other build, and for Debezium also `server_name`. Two builds that read one database also need a reader each there: see [One slot for each connector](#one-slot-for-each-connector).

## One slot for each connector

*(since 0.58.0)* A change-data-capture connector takes a place in the database it reads: a replication slot on PostgreSQL, which serves one reader, and a server id on MySQL, where two readers with one id throw each other out. This holds for `engine: debezium`, and for `engine: kafka-connect` with Debezium's PostgreSQL, MySQL or MariaDB connector.

- A new connector gets its own: the replication slot `fluid_<product id>_<build id>_` and eight characters, or on MySQL a server id of its own. The slot name is written with `a` to `z`, `0` to `9` and `_`. The eight characters keep two names apart that would read the same without them, and a long name is cut so that the whole stays within 63 characters.
- A connector that exists keeps what it has.
- `source.connection.slot_name`, `publication_name` and `server_id` count with both engines, also for a connector that exists.
- `fluid validate`, `fluid plan` and `fluid apply` refuse two builds of one contract on one slot of one database.
- `fluid apply` stops when another connector on the same Kafka Connect reads the same slot. It sees only the connectors of the Kafka Connect it talks to. So the same contract applied to two Kafka Connect clusters that read one database needs another `source.connection.slot_name` for one of them.

Each connector takes a slot, so check that `max_replication_slots` and `max_wal_senders` of the PostgreSQL server leave room. When no slot is left, the task fails and `fluid apply` exits `1`. Free a slot or raise `max_replication_slots`, then run the same `fluid apply` again: it [restarts the failed task](#a-failed-task-is-a-failed-run) and the connector heals.

### Two products on one database

Through 0.57.0 every `debezium` connector without a slot name read `fluid_slot`, and every `kafka-connect` connector of Debezium's PostgreSQL kind read Debezium's `debezium`. Of two products on one database, one got its first copy and then no change, while `fluid apply` exited `0` and both connectors said RUNNING.

To see whether you have this:

- new rows of one product do not arrive in its topics, although its connector says RUNNING;
- Kafka Connect's log says `replication slot "fluid_slot" is active`, or `"debezium"` for a `kafka-connect` build. The connector that logs it is the one that gets no changes.

`fluid apply` of either product now exits `1`, writes nothing and names both connectors:

```text
debezium: connector 'forge-debezium-bronze-shop-orders' on this Kafka Connect cluster reads replication slot 'fluid_slot' of database 'shop' on db.shop.example:5432, and connector 'forge-debezium-bronze-shop-customers' would read it too. A slot serves one reader: one of the two gets its first copy and then no change, while both say RUNNING. Nothing was written. Move the one that gets no changes (Kafka Connect's log says its slot is active). If that is 'forge-debezium-bronze-shop-customers': the contract needs no change, forge picks a slot; remove the connector and its position (PUT http://localhost:8083/connectors/forge-debezium-bronze-shop-customers/stop, DELETE http://localhost:8083/connectors/forge-debezium-bronze-shop-customers/offsets, DELETE http://localhost:8083/connectors/forge-debezium-bronze-shop-customers); then run fluid apply. It takes the first copy of its tables again: a new slot name alone copies nothing again. If 'forge-debezium-bronze-shop-customers' is the one that gets changes, do the same for 'forge-debezium-bronze-shop-orders' and apply its contract.
```

Move the connector that gets no changes, not the other one. Send the three requests that the message prints, then apply that product's contract:

```bash
curl -X PUT http://localhost:8083/connectors/forge-debezium-bronze-shop-customers/stop
curl -X DELETE http://localhost:8083/connectors/forge-debezium-bronze-shop-customers/offsets
curl -X DELETE http://localhost:8083/connectors/forge-debezium-bronze-shop-customers
fluid apply contract.fluid.yaml --yes --mode amend-and-build
```

Kafka Connect deletes the offsets of a stopped connector only, so wait until its status says `STOPPED` before the second request. The requests need Kafka Connect 3.6 or later. On an older one, give the connector a new `connector_name`, delete the old connector, and apply.

The new connector copies its tables again. The copy holds the rows that are there now, so a row deleted in the meantime is not reported: empty or compare the tables that are filled from its topics.

A new slot name alone is not enough: the connector's stored position is not in the new slot, the task stops, and `fluid apply` exits `1`.

When no connector reads `fluid_slot` or `debezium` any more, drop the slot. A slot that nobody reads keeps the database's write-ahead log until the disk is full. Look first:

```sql
SELECT slot_name, active FROM pg_replication_slots;
SELECT pg_drop_replication_slot('fluid_slot');
```

### What else to check

- **`slot_name` or `publication_name` in a `kafka-connect` build** was not used before. It is used now, also by a connector that runs, and a new slot does not hold the changes since the connector's last position. To stay where it is, remove the line before you apply.
- **A connector you deleted whose stored position you kept** is a new connector on the next apply, with a new slot. To go on where it was, name the old slot in `source.connection.slot_name` (`fluid_slot` for `debezium`, `debezium` for `kafka-connect`).
- **Debezium Server** (`deployment.mode: embedded`) keeps `fluid_slot` when its offsets file under `.fluid/` shows that it ran. If it keeps its position somewhere else, or `.fluid/` is not kept between runs, set `source.connection.slot_name: fluid_slot`.
- **MySQL.** Through 0.57.0 every `debezium` connector had the server id `184054`, and a connector that exists keeps it. `fluid apply` does not look for two that share one: give one of them its own `source.connection.server_id` and apply.

### A failed task is a failed run

*(since 0.58.0)* Kafka Connect says RUNNING for a connector whose task has stopped. Both engines now wait for the tasks to report, and they do not judge at once:

1. `fluid apply` restarts a failed connector or task once.
2. It waits up to 10 seconds for Kafka Connect to restart it, and then for the tasks to report.
3. Only then it judges. The reason is the first line of Kafka Connect's trace and, in brackets, the last cause in it.

Kafka Connect leaves the task of a connector whose settings did not change as it is. So once the cause is repaired, the same `fluid apply` heals the connector by itself. A connector that a person paused or stopped is left alone.

A run that ends well after a restart exits `0` and warns, because what failed once can fail again. Its run record names the connector and the reason under `restarted`. A run whose task fails again, or that cannot restart it, exits `1`.

Healed, exit `0`:

```text
⚠️  debezium: connector 'forge-debezium-bronze-shop-orders' had failed: Creation of replication slot failed (ERROR: all replication slots are in use Hint: Free one or increase max_replication_slots). forge restarted it and it runs.
```

Failed again after the restart, exit `1`:

```text
❌ debezium build 'ingest' failed: debezium: a task of connector 'forge-debezium-bronze-shop-orders' FAILED: Creation of replication slot failed (ERROR: all replication slots are in use Hint: Free one or increase max_replication_slots). Repair the cause and run `fluid apply` again: it restarts the task.
```

Kafka Connect refused the restart, exit `1`. Here you restart the task yourself:

```text
❌ debezium build 'ingest' failed: debezium: a task of connector 'forge-debezium-bronze-shop-orders' FAILED: Creation of replication slot failed (ERROR: all replication slots are in use Hint: Free one or increase max_replication_slots). forge could not restart it (HTTP 500). Repair the cause, restart it in Kafka Connect and run `fluid apply` again.
```

With `engine: kafka-connect` the lines read the same, with that name in them.

Where the run changed a connector, forge-cli also gives Kafka Connect 10 seconds before it reads the tasks, because until then it shows the earlier ones.

## Iceberg catalogs (`location.catalog`)

::: tip Since `0.20.0`
This section describes forge-cli [PR #707](https://github.com/Agenticstiger/forge-cli/pull/707) and the follow-up fixes in [forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709) and [forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), the Lakekeeper, Polaris and Unity checks of [forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), and `sink.catalogAuth` from [forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712). All five shipped in `0.20.0`. forge-cli 0.19.0 and earlier behave as described in [On 0.19.0 and earlier](#on-0-19-0-and-earlier), at the end of this section.
:::

An Iceberg expose names the catalog that owns its table in `binding.location.catalog`. The streaming sinks (Kafka Connect and Debezium Server), dbt's `catalogs.yml`, the AWS and Confluent modules, `fluid policy compile`, `fluid diff`, `fluid test` and `fluid validate` read the value through one table in forge-cli (`fluid_build/providers/_iceberg_catalog.py`), so they agree on which catalog holds the table. The Snowflake module reads it for the Iceberg prerequisites only: the EXTERNAL VOLUME and the Glue catalog integration follow the table. It still emits a `snowflake_database`, `snowflake_schema` and `snowflake_table` for the expose's `location.database`, `location.schema` and `location.table`, whatever the catalog.

### Example: stream into Lakekeeper

A Kafka Connect build streams Postgres changes into an Iceberg table that Lakekeeper catalogs, stored in S3:

```yaml
fluidVersion: 0.7.5
kind: DataProduct
id: bronze.orders_stream
name: Orders stream
domain: sales
metadata:
  layer: Bronze
  owner:
    team: data-platform
exposes:
  - exposeId: orders
    kind: table
    binding:
      platform: aws
      format: iceberg
      location:
        catalog: lakekeeper
        uri: http://lakekeeper:8181/catalog   # Lakekeeper's Iceberg REST endpoint
        warehouse: analytics                  # a Lakekeeper warehouse NAME, not s3://
        database: streaming                   # the Iceberg namespace
        table: orders
        bucket: acme-lake                     # the S3 bucket behind the warehouse
        region: eu-west-1
    contract:
      schema:
        - name: order_id
          type: integer
          required: true
        - name: amount_cents
          type: integer
builds:
  - id: stream_orders
    pattern: acquisition
    engine: kafka-connect
    outputs: [orders]
    properties:
      source:
        kind: postgres
        mode: incremental_append
        streams: [public.orders]
      sink:
        format: iceberg
      kafka-connect:
        streamingSink:
          autoCreate: true
          commitIntervalMs: 5000
```

The contract validates as written. *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* With an `s3://` warehouse it would not, and a `uri` that does not end in `/catalog` draws a warning; see [What a Lakekeeper, Polaris or Unity sink needs](#what-a-lakekeeper-polaris-or-unity-sink-needs). `fluid validate` requires `uri` and `warehouse` for a REST catalog such as Lakekeeper; without `uri` it fails:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.5)
Validation completed in 0.001s

Validation Errors:
==================
 1. iceberg sink (build 'stream_orders'): lakekeeper catalog requires binding.location.uri
```

These are the table and catalog keys of the sink config the Kafka Connect runner derives from it:

```json
{
  "iceberg.tables": "streaming.orders",
  "iceberg.catalog.type": "rest",
  "iceberg.catalog.warehouse": "analytics",
  "iceberg.catalog.client.region": "eu-west-1",
  "iceberg.catalog.uri": "http://lakekeeper:8181/catalog"
}
```

There is no `iceberg.catalog.io-impl`, no storage credential, and no catalog credential. *([forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712), since 0.20.0)* For a Lakekeeper that requires a token, see [Authenticate a sink to a REST catalog](#authenticate-a-sink-to-a-rest-catalog). forge-cli picks a FileIO only for a warehouse with an object-store scheme (`s3://`, `gs://`, `abfss://`); a catalog addressed by warehouse name returns the table's storage settings with its metadata. With `autoCreate: true`, the Apache Iceberg sink creates the table and its namespace itself, as it has since Iceberg 1.6.0 ([apache/iceberg#10186](https://github.com/apache/iceberg/pull/10186)). It ignores a refusal to create the namespace, so if the catalog principal the sink uses may not create namespaces, create the `streaming` namespace for it first.

On AWS, the module holds the bucket and nothing in Glue, because the table lives in Lakekeeper:

```bash
fluid generate iac contract.fluid.yaml --out infra
```

```text
Wrote OpenTofu module: infra/main.tf.json  (provider: aws, 1 resources)
```

The one resource is `aws_s3_bucket.bronze_orders_stream_acme_lake`. Without `bucket` the module would hold nothing, and `fluid generate iac` fails with `generate_iac_empty_module` (pass `--allow-empty` if that is what you want).

### How a value is read

- **Spelling.** Case, surrounding whitespace, and `-` against `_` are folded, so `Lakekeeper` is `lakekeeper` and `SNOWFLAKE_MANAGED` is `snowflake-managed`. Two spellings are aliases: `iceberg-rest` (or `iceberg_rest`) is `rest`, and `snowflake` is `snowflake-managed`.
- **No value.** An Iceberg expose with no `location.catalog` gets its platform's default: `glue` on `platform: aws` and `platform: confluent`, `snowflake-managed` on `platform: snowflake`, and `rest` on any other platform. *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* `platform: confluent` reads as `glue` because the Tableflow module publishes such a table to AWS Glue, so `fluid policy compile` and dbt read the catalog the table is in. With #707 and #709 alone it read as `rest`, and `fluid policy compile` dropped the expose's grants with a warning that the table was cataloged in `rest`; see [Other commands](#other-commands). On `platform: gcp` the default means two things: a streaming sink writes through a REST catalog, while dbt-bigquery and the GCP module create a BigLake table. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* So a `platform: gcp` Iceberg expose that a streaming sink writes must name its catalog. Without one, `fluid validate` fails, and so does the Kafka Connect or embedded Debezium Server run before it creates anything. Set `catalog: bigquery`, or the REST kind your catalog is. #707 alone accepted it. An expose that no streaming sink writes may still leave the catalog out. The error, for a Kafka Connect build `stream_events` writing a GCP expose with no catalog:

  ```text
   1. iceberg sink (build 'stream_events'): the GCP Iceberg expose sets no binding.location.catalog, so it is read two ways: the sink would write through a REST catalog (the 'gcp' platform default) while dbt-bigquery and the GCP IaC, which read only binding.location.catalog, create a BigLake metastore table. Set binding.location.catalog: bigquery, or the REST kind your catalog is (e.g. rest, lakekeeper)
  ```

  Without `uri` and `warehouse`, the same build also draws the `rest` errors for them. When `sink.catalog`, `iceberg_catalog_overrides` or a hand-written sink config sets the catalog, the parentheses name it instead of the platform default. The check reads the catalog that reaches the worker, whether a `type` or a `catalog-impl` class selects it, and refuses every catalog but BigLake (`type=bigquery`, or `catalog-impl=org.apache.iceberg.gcp.bigquery.BigQueryMetastoreCatalog`). A Glue catalog is refused too, from `sink.catalog: glue` or from a hand-written `iceberg.catalog.catalog-impl: org.apache.iceberg.aws.glue.GlueCatalog`. For `sink.catalog: glue`:

  ```text
   1. iceberg sink (build 'stream_events'): the GCP Iceberg expose sets no binding.location.catalog, so it is read two ways: the sink would write through a glue catalog (sink.catalog 'glue') while dbt-bigquery and the GCP IaC, which read only binding.location.catalog, create a BigLake metastore table. Set binding.location.catalog: bigquery, or the REST kind your catalog is (e.g. rest, lakekeeper)
  ```

  Once the expose names its catalog, a hand-written sink config must select that same catalog (below).
- **`sink.catalog`.** A streaming build may set `properties.sink.catalog`, but it must name the expose's catalog, because dbt and the modules read only the expose. Spellings are compared after folding. Leave it unset and the sink uses the expose's catalog. *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* The schema takes `sink.catalog` from a list, in exactly these spellings: `rest`, `glue`, `nessie`, `unity`, `snowflake-managed` and `hive` on 0.7.5, and those plus `lakekeeper` and `polaris` on [0.7.6](../cli/validate.md#schema-versions-stable-and-preview). With #707 to #710 alone, 0.7.6 had the 0.7.5 list. A 0.7.5 contract whose expose is in Lakekeeper or Polaris leaves `sink.catalog` unset; setting it fails:

  ```text
   1. builds[0].properties.sink.catalog: 'lakekeeper' is not one of ['rest', 'glue', 'nessie', 'unity', 'snowflake-managed', 'hive']
  ```
- **Any other value** is refused by `fluid validate` on every Iceberg expose, with the accepted spellings. A `platform: confluent` expose has its own rule, [below](#other-commands). `fluid apply` on AWS refuses the value too, with `unsupported_binding` of kind `unknown-iceberg-catalog`, because whether a Glue table exists depends on it. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* So does the native AWS planner that [`fluid diff`](../cli/diff.md) runs; on #707 alone it planned the S3 buckets and no Glue table. A typo on an expose that also declares `governance.lakeFormation` draws only the two errors below, not a Lake Formation refusal that names the typo as a catalog.

```text
❌ Invalid FLUID contract (2 error(s)) (schema v0.7.5)
Validation completed in 0.001s

Validation Errors:
==================
 1. iceberg sink (build 'stream_orders'): unknown Iceberg catalog 'lakekeper' in binding.location.catalog; use one of: bigquery, dynamodb, glue, hadoop, hive, jdbc, lakekeeper, nessie, polaris, rest, snowflake-managed, unity, iceberg-rest, snowflake
 2. expose 'orders': binding.location.catalog 'lakekeper' is not a catalog kind FLUID knows. Use one of: bigquery, dynamodb, glue, hadoop, hive, jdbc, lakekeeper, nessie, polaris, rest, snowflake-managed, unity, iceberg-rest, snowflake. Each emitter guesses differently for an unknown value (the streaming sink writes over Iceberg REST, dbt and the Snowflake IaC treat it as Snowflake-managed), so the table would be written to two different catalogs.
```

A `sink.catalog` that names another catalog than the expose:

```text
 1. iceberg sink (build 'stream_orders'): sink.catalog 'glue' disagrees with the expose's catalog 'lakekeeper' (binding.location.catalog); the sink would write through glue while dbt and the IaC read lakekeeper. Set binding.location.catalog: glue and drop sink.catalog
```

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* A hand-written sink config or an override must select the expose's catalog too. A `sink_connector_config` or `iceberg_catalog_overrides` on a Kafka Connect build, or a `server.sink.config` on an embedded Debezium Server build, whose `type` or `catalog-impl` selects another catalog than the expose's is an error on every platform: the sink would write one catalog while dbt and the modules read the other. They are compared as the catalog the worker builds, so `type=rest` matches `rest`, `lakekeeper`, `polaris`, `unity` and `snowflake-managed`, and `glue` matches `type=glue` or `catalog-impl=org.apache.iceberg.aws.glue.GlueCatalog`. #707 alone accepted such a config. A hand-written `iceberg.catalog.type: rest` for an AWS expose with no `location.catalog`, whose catalog is Glue:

```text
 1. iceberg sink (build 'stream_orders'): sink_connector_config sets iceberg.catalog.type='rest', so the sink would write through a REST catalog while dbt and the IaC read the expose's catalog 'glue' (the 'aws' platform default). Declare the catalog the sink writes to in binding.location.catalog; a REST endpoint that fronts Glue (Glue's Iceberg REST endpoint) is catalog: rest
```

Declare the catalog the sink writes to in `binding.location.catalog`. A REST endpoint that fronts Glue, such as Glue's Iceberg REST endpoint, is `catalog: rest`, with its `uri` and `warehouse`. On `platform: aws` the expose is then [a table in another catalog](#on-aws-a-table-in-another-catalog): the module creates its bucket and nothing in Glue, and Lake Formation governance on it is refused.

### What each kind produces

| `location.catalog` | Sink catalog selector | dbt `catalogs.yml` on Snowflake | Snowflake module | AWS module | A streaming sink needs |
|---|---|---|---|---|---|
| `glue` | `catalog-impl=org.apache.iceberg.aws.glue.GlueCatalog` | `iceberg_rest` | Glue `CATALOG INTEGRATION` | the bucket, a Glue database and a Glue table | nothing (warns without `region`) |
| `rest` | `type=rest` | `iceberg_rest` | nothing; validate warns | the bucket only | `uri`, `warehouse` |
| `lakekeeper` | `type=rest` | `iceberg_rest` | nothing; validate warns | the bucket only | `uri`, `warehouse` as a name (warns when `uri` does not end in `/catalog`) |
| `polaris` | `type=rest` | `iceberg_rest` | nothing; validate warns | the bucket only | `uri`, `warehouse` as a name |
| `unity` | `type=rest` | `iceberg_rest` | nothing; validate warns | the bucket only | `uri`, `warehouse` as a name |
| `nessie` | `type=nessie` | `iceberg_rest` | nothing; validate warns | the bucket only | `uri`, `warehouse` |
| `bigquery` | `type=bigquery` | `iceberg_rest` | nothing; validate warns | the bucket only | `project` (warns with no `gs://` warehouse to derive, and on a Kafka Connect build) |
| `hive` | `type=hive` | left out, with a warning | nothing; validate errors | the bucket only | nothing |
| `jdbc` | `type=jdbc` | left out, with a warning | nothing; validate errors | the bucket only | `uri`, and `warehouse` or a `bucket` to derive it from |
| `hadoop` | `type=hadoop` | left out, with a warning | nothing; validate errors | the bucket only | `warehouse` |
| `dynamodb` | `catalog-impl=org.apache.iceberg.aws.dynamodb.DynamoDbCatalog` | left out, with a warning | nothing; validate errors | the bucket only | `warehouse`, or a `bucket` to derive it from |
| `snowflake-managed` | `type=rest` | `built_in` | `EXTERNAL VOLUME` | the bucket only | `uri`, `warehouse` |

How to read the columns:

- **Sink catalog selector.** Kafka Connect takes the key with the `iceberg.catalog.` prefix (`iceberg.catalog.type`, `iceberg.catalog.catalog-impl`), and Debezium Server with `debezium.sink.iceberg.`. The `type` values are catalog types Apache Iceberg defines. Iceberg has no `lakekeeper`, `polaris` or `unity` type, so those catalogs are reached over Iceberg REST, and no `dynamodb` type, so DynamoDB is selected by class. `type=bigquery` needs an Iceberg runtime of 1.10 or later. For `nessie` the sink uses Iceberg's Nessie client, which the stock Apache Iceberg Kafka Connect runtime does not bundle, so `fluid validate` warns on a `kafka-connect` build. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* A `kafka-connect` build that sends `type=bigquery` draws a warning too, because the published Apache Iceberg Kafka Connect sink predates it:

  ```text
   1. iceberg sink (build 'stream_events'): the sink config sets iceberg.catalog.type=bigquery, which the published Apache Iceberg Kafka Connect sink (1.9.2 on Confluent Hub) cannot load: Iceberg's CatalogUtil gains the bigquery type in 1.10, so on that sink the connector fails at start. Run a sink built from Iceberg >= 1.10
  ```

  Both warnings follow the catalog that reaches the worker, selected by `type` or by a `catalog-impl` class (`org.apache.iceberg.nessie.NessieCatalog`, `org.apache.iceberg.gcp.bigquery.BigQueryMetastoreCatalog`), after `iceberg_catalog_overrides` and a hand-written `sink_connector_config` are merged in. A hand-written config that sets `iceberg.catalog.type: rest` for a `bigquery` or `nessie` expose draws neither, and is an error instead, because it selects another catalog than the expose's ([How a value is read](#how-a-value-is-read)).
- **dbt `catalogs.yml` on Snowflake** and **Snowflake module** apply to `platform: snowflake`. The **Snowflake module** column lists the Iceberg prerequisite the module creates; for every kind it also emits the database, schema and `snowflake_table` the binding's `location` names. Apart from `glue`, Snowflake reaches the `iceberg_rest` kinds through a catalog integration that authenticates with a secret. The module is credential-free, so it creates none, and `fluid validate` warns (an error under `--strict`). Snowflake has no catalog integration for `hive`, `jdbc`, `hadoop` or `dynamodb`, so an expose naming one fails `fluid validate`. The prerequisites each emitted object needs are in [Iceberg tables via dbt](../providers/snowflake.md#iceberg-tables-via-dbt-since-0-13-1).
- **AWS module** applies to `platform: aws`: the bucket is the one the binding names. See [On AWS](#on-aws-a-table-in-another-catalog).
- **A streaming sink needs** the listed `binding.location` keys when a Kafka Connect build, or a Debezium Server build in `embedded` mode, writes the expose. *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* A `dynamodb` or `jdbc` warehouse may instead derive from a `bucket` or come from an override, and a `bigquery` project from an override; see [What a DynamoDB, JDBC or BigQuery sink needs](#what-a-dynamodb-jdbc-or-bigquery-sink-needs). *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* A `lakekeeper`, `polaris` or `unity` warehouse is the catalog's warehouse name, never an object-store URI; see [What a Lakekeeper, Polaris or Unity sink needs](#what-a-lakekeeper-polaris-or-unity-sink-needs). *([forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712), since 0.20.0)* A REST catalog that requires a token also needs `sink.catalogAuth`, which `fluid validate` does not ask for; see [Authenticate a sink to a REST catalog](#authenticate-a-sink-to-a-rest-catalog). Debezium in `bring-your-own` or `managed` mode creates only the source connector, so these checks do not apply to it. The Kafka Connect runner and the embedded Debezium Server runner run the same checks before they create anything, so a contract `fluid validate` refuses also fails its run, for these builds:
  - *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* a build that declares `sink.format: iceberg`, whether the runner derives the sink config or pushes a hand-written one: `sink_connector_config` on Kafka Connect, `server.sink.config` on an embedded Debezium Server build whose `server.sink.type` is `iceberg` (the default). On #707 alone the runners checked only a config they derived, so a hand-written config that `fluid validate` refuses was still deployed;
  - an embedded Debezium Server build that derives its sink: `server.sink.type: iceberg` (the default) with no hand-written `server.sink.config`, or with `server.sink.iceberg_sink_enabled: true`.

  *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* In a contract with several builds, each of these two runners reads its properties from the build it runs, the build the checks read. They used to read the first build's.

### What a Lakekeeper, Polaris or Unity sink needs

*([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* Lakekeeper, Polaris and Unity address a warehouse by name. `location.warehouse` is the name the catalog knows it by, such as `analytics`, or `<project-id>/analytics` on Lakekeeper, and the catalog owns the storage location behind it. When a Kafka Connect build, or a Debezium Server build in `embedded` mode, writes such an expose, `fluid validate` refuses an object-store URI in `location.warehouse` (`s3://`, `s3a://`, `s3n://`, `gs://`, `gcs://`, `abfs://` or `abfss://`, in any case), and so does the run, before it creates anything. The [Lakekeeper example](#example-stream-into-lakekeeper) with `warehouse: s3://acme-lake/warehouse`:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.5)
Validation completed in 0.000s

Validation Errors:
==================
 1. iceberg sink (build 'stream_orders'): lakekeeper addresses a warehouse by NAME (e.g. "analytics" or "<project-id>/<name>"), not an object-store URI; binding.location.warehouse is 's3://acme-lake/warehouse'
```

The check reads the warehouse that reaches the sink. An `iceberg.catalog.warehouse` in `iceberg_catalog_overrides` or `sink_connector_config` on Kafka Connect, or `warehouse` in `server.sink.config` on embedded Debezium Server, is refused the same way, and the error names where it came from:

```text
 1. iceberg sink (build 'stream_orders'): lakekeeper addresses a warehouse by NAME (e.g. "analytics" or "<project-id>/<name>"), not an object-store URI; iceberg_catalog_overrides iceberg.catalog.warehouse is 's3://acme-lake/warehouse'
```

Leading or trailing spaces do not hide a URI. Put the warehouse's name there instead; on `platform: aws`, `location.bucket` still names the bucket the module creates. On `platform: gcp` a `gs://` warehouse is refused too, although the [GCP Iceberg checks](../providers/gcp.md#iceberg-on-bigquery-via-dbt-since-0-14-0) accept one on an expose no streaming sink writes. `polaris` and `unity` draw the same error with their own kind in it, suggesting a plain name such as `"analytics"`; only Lakekeeper is offered the `<project-id>/<name>` form. With #707 to #710 alone `fluid validate` accepted an object-store warehouse for all three. A missing warehouse draws the error it drew before, which says what the value is:

```text
 1. iceberg sink (build 'stream_orders'): lakekeeper catalog requires binding.location.warehouse (the catalog name)
```

**Lakekeeper's `/catalog` path.** Lakekeeper serves the Iceberg REST API under `<host>/catalog`, so its `uri` is `http://lakekeeper:8181/catalog`, not the bare host. A `lakekeeper` `uri` that does not end in `/catalog` is a warning rather than an error, because a reverse proxy may rewrite the path. With `uri: http://lakekeeper:8181`:

```text
✅ Valid FLUID contract (schema v0.7.5)
⚠️  1 warning(s)
Validation completed in 0.000s

Validation Warnings:
====================
 1. iceberg sink (build 'stream_orders'): binding.location.uri 'http://lakekeeper:8181' does not end in '/catalog'; lakekeeper serves the Iceberg REST API under <host>/catalog
```

A trailing `/` is ignored, so `http://lakekeeper:8181/catalog/` passes; a path after `/catalog`, such as `/catalog/v1`, draws the warning. Under `--strict`, `fluid validate` exits `1` on it. The run preflight logs it and goes on. `polaris` and `unity` have no path check.

What the checks do not cover:

- **An expose no streaming sink writes.** The checks run per Kafka Connect or embedded Debezium Server build, so a `lakekeeper` expose with an `s3://` warehouse that no such build writes validates.
- **`catalog: rest`.** A generic REST catalog, such as Apache Iceberg's REST fixture, takes an object-store warehouse, so `rest` gets neither check. Name the catalog's own kind to get them.

### Authenticate a sink to a REST catalog

*([forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712), since 0.20.0)* A catalog that requires a token, such as a Lakekeeper behind Keycloak, needs the sink to authenticate. `builds[].properties.sink.catalogAuth` names the environment variable that holds the secret. forge-cli writes `env:<NAME>` into the sink config it derives, and Apache Iceberg's REST client reads the value from the environment of the process that runs the sink. The secret's value is in no config forge-cli writes or pushes.

`catalogAuth` applies to the sink config forge-cli derives for a Kafka Connect build with `sink.format: iceberg` or an embedded Debezium Server build, when the expose's catalog is reached over Iceberg REST: `rest`, `lakekeeper`, `polaris`, `unity` or `snowflake-managed`. It needs schema 0.7.6 or later (0.7.6 is stable since 0.26.0; see [schema versions](../cli/validate.md#schema-versions-stable-and-preview)).

*([forge-cli #818](https://github.com/Agenticstiger/forge-cli/pull/818), since 0.27.0)* The contract names the variable and the hosts that receive its value, so the operator has to allow both. Every host the credential reaches, the catalog and an OAuth2 token endpoint, must be `https://` (a loopback host included), and the operator pairs the variable with each host in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`; see [Operator allowlists](#operator-allowlists). The examples below use `https://` for that reason.

#### Example: Lakekeeper behind Keycloak

The [Lakekeeper example](#example-stream-into-lakekeeper), for a Lakekeeper that accepts only tokens Keycloak issues for it. `fluidVersion` becomes `"0.7.6"`, the build's `sink` gains `catalogAuth`, and the expose's `location.uri` becomes `https://lakekeeper:8181/catalog`, because the sink sends a token to it; the rest of the exposes are unchanged:

```yaml
fluidVersion: "0.7.6"
# kind, id, name, domain, metadata and exposes as in the Lakekeeper example
builds:
  - id: stream_orders
    pattern: acquisition
    engine: kafka-connect
    outputs: [orders]
    properties:
      source:
        kind: postgres
        mode: incremental_append
        streams: [public.orders]
      sink:
        format: iceberg
        catalogAuth:
          type: oauth2
          credentialEnv: LAKEKEEPER_CREDENTIAL   # a variable NAME; its value is <client-id>:<client-secret>
          oauth2ServerUri: https://keycloak:8443/realms/iceberg/protocol/openid-connect/token
          scope: lakekeeper
      kafka-connect:
        streamingSink:
          autoCreate: true
          commitIntervalMs: 5000
```

```bash
fluid validate contract.fluid.yaml
```

```text
✅ Valid FLUID contract (schema v0.7.6)
⚠️  1 warning(s)
Validation completed in 0.013s

Validation Warnings:
====================
 1. iceberg sink (build 'stream_orders'): sink.catalogAuth.credentialEnv names LAKEKEEPER_CREDENTIAL. Iceberg resolves it from the Kafka Connect worker's environment and sends it to hosts this contract names, and the run refuses until the operator allows each: the Iceberg catalog host 'lakekeeper' is a name not in FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST; LAKEKEEPER_CREDENTIAL is not paired with the Iceberg catalog host 'lakekeeper' in FLUID_ACQUISITION_SECRET_REF_ALLOWLIST; the OAuth2 token endpoint host 'keycloak' is a name not in FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST; LAKEKEEPER_CREDENTIAL is not paired with the OAuth2 token endpoint host 'keycloak' in FLUID_ACQUISITION_SECRET_REF_ALLOWLIST. A contract names both the variable and the hosts, so without the operator's lists any variable there could go to a host the contract chose; a hostname needs an entry because the sink resolves it itself, later, where no lookup made here applies. If this is intended, add the entries in the OPERATOR environment (a shell or CI variable, not a project .env, which is ignored for these settings); this keeps the ones set here: export FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="LAKEKEEPER_CREDENTIAL@lakekeeper,LAKEKEEPER_CREDENTIAL@keycloak" FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST="lakekeeper,keycloak". Leave the port off: a host written with a port never matches. A loopback host needs no entry, and a private IP address needs only the pairing
```

`fluid validate` reads the variable's name, not its value, so it passes whether or not `LAKEKEEPER_CREDENTIAL` is set where it runs. It warns, and does not fail, when the operator's lists do not yet allow the hosts, because validate may run where those lists are not set. The warning carries the `export` line the run needs. The Kafka Connect or Debezium Server run refuses the same case with the same text as an error, before it calls anything. With both entries exported, as in [Operator allowlists](#operator-allowlists), the contract validates with no warning:

```text
✅ Valid FLUID contract (schema v0.7.6)
Validation completed in 0.013s
```

Set the variable on the Kafka Connect workers ([Where to set the variable](#where-to-set-the-variable)). The Keycloak client and the Lakekeeper settings that go with this contract are in [Lakekeeper and Keycloak](#lakekeeper-and-keycloak).

The same contract declaring `fluidVersion: "0.7.5"` fails, because the 0.7.5 schema has no `catalogAuth`:

```text
 1. builds[0].properties.sink: Additional properties are not allowed ('catalogAuth' was unexpected)
```

#### `catalogAuth` fields

| Field | `type` | Required | Becomes the catalog property |
|---|---|---|---|
| `type` | both | yes | `rest.auth.type=oauth2`, for both types |
| `credentialEnv` | `oauth2` | yes | `credential=env:<credentialEnv>` |
| `oauth2ServerUri` | `oauth2` | yes | `oauth2-server-uri` |
| `scope` | `oauth2` | yes | `scope` |
| `audience` | `oauth2` | no | `audience` |
| `resource` | `oauth2` | no | `resource` |
| `tokenEnv` | `bearer` | yes | `token=env:<tokenEnv>` |

- **`type: oauth2`** is the OAuth2 client-credentials grant. The variable `credentialEnv` names holds `<client-id>:<client-secret>`; Iceberg splits it on the first `:`. `oauth2ServerUri` is the identity provider's token endpoint, and `scope` is the scope the sink requests. Both are required: without `oauth2ServerUri`, Iceberg would send the credential to the catalog's own `v1/oauth/tokens`, and without `scope` it would request `catalog`, which most identity providers do not know. `audience` and `resource` are sent as parameters of the token request when set.
- **`type: bearer`** presents a static token. The variable `tokenEnv` names holds the token. It takes no other field.
- **`rest.auth.type=oauth2` for both types.** Iceberg sends a static `token` through its OAuth2 auth manager too. forge-cli always emits the property rather than leave Iceberg to infer the auth type from the other properties.
- **A variable name** is letters, digits and `_`, not starting with a digit, with nothing after it, not even a trailing newline. A name that holds a run of 20 or more letters and digits, with a digit among them, bounded by underscores or the ends of the name, is refused as the shape of a personal access token, such as a Databricks or Unity `dapi` token. The rule is a heuristic: a shorter token, or one with no digit, still passes as a name. A real variable name with such a run passes once you split the run with `_`.
- **`oauth2ServerUri`** starts with a lowercase `http://` or `https://` and has no `user:password@` part. *(since 0.27.0, [forge-cli #818](https://github.com/Agenticstiger/forge-cli/pull/818))* `fluid validate` and the run then refuse `http://`; see [Operator allowlists](#operator-allowlists). Iceberg treats any other spelling as a path on the catalog host and sends the credentials there. The query string is not checked, so keep secrets out of it too.
- **`oauth2ServerUri`, `scope`, `audience` and `resource`** are written as they are. None may hold a `${...}` expression, which Debezium Server would expand in `application.properties` while Kafka Connect would pass it to Iceberg as text, a control character such as a line break or a tab, or a value starting with `env:`, which Iceberg would resolve from the environment. Only the secret comes from the environment.

- **Override text.** *(since 0.28.0, [forge-cli #830](https://github.com/Agenticstiger/forge-cli/pull/830))* With `catalogAuth`, a catalog URL that holds `${`, starts with `env:` or holds a control character is refused wherever it is set, in `binding.location.uri` or in an override map, at `fluid validate` and in the run's preflight. The check reads the text before the sink expands it: Debezium Server expands a `${...}` expression when it starts, Kafka Connect resolves a `${provider:path:key}` reference with the worker's config providers, and Iceberg replaces a value that starts with `env:` by that variable. The same text is refused in every other override value Iceberg reads: Kafka Connect `iceberg_catalog_overrides`, the `iceberg.*` keys of `sink_connector_config` except `iceberg.kafka.*`, and every key of an embedded Debezium `server.sink.config`. A storage credential comes from the worker's or the server's own credential chain, not from the contract. Kafka-side keys such as `consumer.override.*` and `iceberg.kafka.*` keep their config providers. A build without `catalogAuth` is unchanged.

A message about a `catalogAuth` field that fails a check never shows the field's value, because it may be a secret pasted in place of a name. A variable name appears in a message only after it has passed the name checks.

#### What the derived config holds

The catalog keys of the sink config the Kafka Connect runner derives from the example:

```json
{
  "iceberg.catalog.type": "rest",
  "iceberg.catalog.warehouse": "analytics",
  "iceberg.catalog.client.region": "eu-west-1",
  "iceberg.catalog.uri": "https://lakekeeper:8181/catalog",
  "iceberg.catalog.rest.auth.type": "oauth2",
  "iceberg.catalog.credential": "env:LAKEKEEPER_CREDENTIAL",
  "iceberg.catalog.oauth2-server-uri": "https://keycloak:8443/realms/iceberg/protocol/openid-connect/token",
  "iceberg.catalog.scope": "lakekeeper"
}
```

The runner pushes the config to the Kafka Connect REST API as it is. When forge-cli's live test against Lakekeeper and Keycloak last ran, on http (its streaming tests are skipped in 0.27.0, which refuses http for `catalogAuth`), the connector config Kafka Connect served and stored in its internal config topic held the `env:` reference, and neither it nor the worker's log held the secret.

The same build as an embedded Debezium Server build, `cdc_orders` (`engine: debezium` and `properties.debezium.deployment.mode: embedded` in place of the `kafka-connect` block), writes these sink lines to `application.properties`:

```properties
debezium.sink.type=iceberg
debezium.sink.iceberg.warehouse=analytics
debezium.sink.iceberg.table-namespace=streaming
debezium.sink.iceberg.type=rest
debezium.sink.iceberg.uri=https://lakekeeper:8181/catalog
debezium.sink.iceberg.client.region=eu-west-1
debezium.sink.iceberg.rest.auth.type=oauth2
debezium.sink.iceberg.credential=env:LAKEKEEPER_CREDENTIAL
debezium.sink.iceberg.oauth2-server-uri=https://keycloak:8443/realms/iceberg/protocol/openid-connect/token
debezium.sink.iceberg.scope=lakekeeper
```

The source password, and any other property whose value is a credential, is not written to the file. Its line holds an expression, and forge-cli passes the value to Debezium Server in that environment variable: the `secretRef` from the source connection becomes `debezium.source.database.password=${FLUID_DBZ_SOURCE_DATABASE_PASSWORD}`. Quarkus resolves the expression when the server starts. A `server_binary` wrapper that replaces the environment must pass the `FLUID_DBZ_*` variables through. The file is created readable by your user only (mode 0600). A sink value that starts with `env:` is Iceberg's own reference and is written as it is, as above.

`type: bearer` with `tokenEnv: UC_TOKEN` gives `iceberg.catalog.rest.auth.type=oauth2` and `iceberg.catalog.token=env:UC_TOKEN` on Kafka Connect, and `debezium.sink.iceberg.rest.auth.type=oauth2` and `debezium.sink.iceberg.token=env:UC_TOKEN` on Debezium Server. `audience: lakekeeper` adds `iceberg.catalog.audience=lakekeeper`, and `resource` adds `iceberg.catalog.resource` the same way.

#### Operator allowlists

*([forge-cli #818](https://github.com/Agenticstiger/forge-cli/pull/818), since 0.27.0)* A contract names the environment variable (`credentialEnv` or `tokenEnv`) and the hosts that receive its value: the catalog (`binding.location.uri`) and, for `oauth2`, the token endpoint (`oauth2ServerUri`). Iceberg resolves `env:<NAME>` on the Kafka Connect worker, or, on embedded Debezium Server, from the `fluid` process's whole environment, so without a limit a contract could send any variable there to a host it picked. The operator sets that limit in two lists:

| Variable | Entry | Allows |
|---|---|---|
| `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` | `NAME@host` | the variable `NAME` to be sent to `host` |
| `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST` | `host` | a hostname the worker will resolve itself |

*(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* The table shows the `NAME@host` entry that a `catalogAuth` variable needs. For an acquisition source's `secretRef`, the variable takes more forms and covers every scheme: see [the allowlist](../cli/secrets.md#fluid-acquisition-secret-ref-allowlist).

For each host the credential reaches, the run needs:

- **`https://`.** A loopback host included. `http://` fails `fluid validate`, and nothing lists it away.
- **The pairing**, `NAME@host` in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, unless the host is loopback.
- **A host entry for a hostname**, in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`, because the worker (or Debezium Server) resolves the name after forge-cli's check, so no lookup made by forge-cli shows where it will connect. `localhost` needs none.

An IP address keeps the deployment host list's rules instead of needing an entry as a name does: a link-local or cloud metadata address is never allowed, a private one needs no host entry (only the pairing), and a public one only when listed. A loopback host needs neither entry. *(since 0.28.0, [forge-cli #828](https://github.com/Agenticstiger/forge-cli/pull/828))*

An OAuth2 credential reaches two hosts, so it needs a pairing for the token endpoint and one for the catalog (one entry covers both when they are the same host, as with the Polaris recipe below). The example contract needs:

```bash
export FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="LAKEKEEPER_CREDENTIAL@lakekeeper,LAKEKEEPER_CREDENTIAL@keycloak"
export FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST="lakekeeper,keycloak"
```

Leave the port off: a host written with a port never matches.

Two cautions on how entries match:

- A bare `NAME` entry, with no `@host`, allows that variable to go to every host.
- A listed hostname also covers its subdomains.

So prefer `NAME@host`, and list the exact host.

The run refuses before it makes any Connect REST call, writes `application.properties` or reads the variable. `fluid validate` may run where the operator's lists are not set, so for a host that only lacks an entry it warns, with the `export` line the run needs (the warning above), and does not fail. It refuses outright, with no `export` line, an `http://` URL and a link-local, unspecified or cloud metadata address, which no entry allows. *(since 0.28.0, [forge-cli #828](https://github.com/Agenticstiger/forge-cli/pull/828))* With `oauth2ServerUri: http://keycloak:8080/...`:

```text
 1. iceberg sink (build 'stream_orders'): sink.catalogAuth.oauth2ServerUri must be an https:// URL: the OAuth2 token endpoint receives the credential in LAKEKEEPER_CREDENTIAL (the client id and secret) on every request, and http would carry it in clear text, so a loopback host needs https too
```

With `binding.location.uri: https://169.254.169.254`, a cloud metadata address, the message reads as follows. *(since 0.28.0, [forge-cli #828](https://github.com/Agenticstiger/forge-cli/pull/828))*

```text
 1. iceberg sink (build 'stream_orders'): the Iceberg catalog host '169.254.169.254' (binding.location.uri) is link-local, unspecified or a known cloud metadata endpoint; no Iceberg catalog is ever there, and this is refused even with an allowlist entry
```

Both lists are operator-only: a value set in a project `.env`, `.env.<env>` or `FLUID_SECRETS_FILE` is ignored (`credentials/protected_env.py` lists both). Set them in the shell or the CI job that runs `fluid`. [Network safety](network-safety.md) lists the further metadata addresses that the orchestrator guard, the OpenLineage emitter and the managed Flink host check refuse; this sink check refuses those too. *(since 0.28.0, [forge-cli #828](https://github.com/Agenticstiger/forge-cli/pull/828))* It refuses the same addresses as the orchestrator guard, the OpenLineage emitter and the managed Flink host check, even when listed. Before that change it refused link-local and unspecified addresses only.

Related text checks, which apply whether or not the sink has a `catalogAuth`: `binding.location` text that reaches the derived sink config may not start with `env:`, hold `${`, or hold a control character, and `binding.location.region` must be one host label (letters, digits and inner hyphens, at most 63). Only `sink.catalogAuth` may name a variable. A value is never quoted in the message. With `warehouse: "env:AWS_SECRET_ACCESS_KEY"`:

```text
 1. iceberg sink (build 'stream_orders'): binding.location.warehouse starts with env:, or holds ${ or a control character (the value is not shown). The derived sink config hands it to the Kafka Connect worker, where Iceberg's REST catalog replaces a value that starts with env: by that variable from the worker's environment and Kafka Connect resolves a ${provider:key} expression with the worker's config providers, so it could send any variable there to a host the contract chose. Write the value itself; only sink.catalogAuth may name a variable, and the operator pairs it with the hosts it reaches
```

With `region: "eu-west-1.evil.example"`:

```text
 1. iceberg sink (build 'stream_orders'): binding.location.region is not a region name such as eu-central-1 (the value is not shown: at run it may have come from a {{ env.* }} template). The derived sink config passes it to Iceberg's AWS client as client.region, which builds the S3 and Glue endpoint hosts from it, so it must be one host label: letters, digits and inner hyphens, at most 63 characters
```

*(since 0.56.0)* The hosts of a JDBC Iceberg catalog are on this list too, with fixed address forms and settings. See [Allowlists for outbound integrations](./network-safety.md#allowlists-for-outbound-integrations).

#### Where to set the variable

Iceberg reads the variable in the process that runs the sink, when the sink builds its catalog, from the environment that process started with. A changed value takes effect when that process restarts.

- **Kafka Connect.** The variable belongs in the environment of the Kafka Connect workers that run the sink's tasks. forge-cli cannot see a worker's environment, so neither `fluid validate` nor the run checks it. With Docker Compose, for example:

  ```yaml
  services:
    connect:
      environment:
        LAKEKEEPER_CREDENTIAL: ${LAKEKEEPER_CREDENTIAL}   # <client-id>:<client-secret>
  ```

  When the variable is unset on the worker, the connector is still created, and on a catalog that requires a token its sink task fails; see [Caveats](#caveats).
- **Embedded Debezium Server.** forge-cli starts Debezium Server with its own environment, so the variable belongs in the environment of the `fluid` process that runs the build:

  ```bash
  export LAKEKEEPER_CREDENTIAL='<client-id>:<client-secret>'
  fluid apply contract.fluid.yaml --mode amend-and-build --build-id cdc_orders --yes
  ```

  The run checks that the variable is set and not empty before it writes `application.properties`. Only its presence is tested; the value is never logged. Without it the run stops:

  ```text
  iceberg sink preflight failed: iceberg sink (build 'cdc_orders'): sink.catalogAuth.credentialEnv names LAKEKEEPER_CREDENTIAL, which is unset or empty in the runner's environment. The embedded Debezium Server inherits that environment, and Iceberg drops a catalog property whose env: variable is unset, so the sink would reach the catalog without credentials. Set LAKEKEEPER_CREDENTIAL before the run
  ```

  `fluid validate` does not make this check, since the variable may be set only where the build runs.

#### What `fluid validate` refuses

`fluid validate` refuses each case below. The Kafka Connect and embedded Debezium Server runs refuse the same cases before they create anything, the message prefixed with ``iceberg sink preflight failed (see `fluid validate`):``, except a build that writes no derived Iceberg sink: its run does not reach the sink checks, so only `fluid validate` refuses `catalogAuth` there. The examples change one thing in the example contract.

**A malformed `catalogAuth`.** A problem is usually reported twice: once by the schema, naming the path, and once by the sink check, saying what to do. With `credentialEnv: LK-CREDENTIAL`:

```text
❌ Invalid FLUID contract (2 error(s)) (schema v0.7.6)
Validation completed in 0.001s

Validation Errors:
==================
 1. builds[0].properties.sink.catalogAuth.credentialEnv: does not match '^[A-Za-z_][A-Za-z0-9_]*(?![\\s\\S])' (value not shown)
 2. iceberg sink (build 'stream_orders'): sink.catalogAuth.credentialEnv must NAME an environment variable (letters, digits and _, not starting with a digit, nothing after the name, not even a newline); the value is not shown, because it may be a pasted secret. Put the secret in that variable, not in the contract
```

A pasted `<client-id>:<client-secret>` and a name with a trailing newline draw the same two lines. For each other problem, the sink check's line, which follows the schema's:

- A token-shaped name:

  ```text
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.credentialEnv looks like a token, not an environment variable name: it holds a run of 20 or more letters and digits, with a digit, between underscores, the shape of a personal access token. The value is not shown. Put the token in an environment variable and name that variable here (a real name with such a run: split it with _)
  ```

- An `oauth2ServerUri` that does not start with a lowercase `http://` or `https://` (`HTTPS://...`, or no scheme), or that has a `user:password@` part:

  ```text
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.oauth2ServerUri must be an absolute http(s) URL of the identity provider's token endpoint, starting with a lowercase http:// or https:// (Iceberg treats any other spelling as a path on the catalog and sends the credentials there), with no user:password@ part (for Keycloak, <keycloak>/realms/<realm>/protocol/openid-connect/token); the value is not shown, because a user:password@ part may hold the client secret. The client id and secret go in the variable credentialEnv names
  ```

- A `${...}` expression, a control character, or an `env:` value in `oauth2ServerUri`, `scope`, `audience` or `resource`, here in `scope`:

  ```text
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.scope holds a ${...} expression. Debezium Server expands one in application.properties and Kafka Connect sends it to Iceberg as literal text, so the sink would differ by engine. Write the value itself; only the secret comes from the environment, through credentialEnv
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.scope contains a control character, such as a line break or a tab; the value is not shown. Write it on one line
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.scope starts with env:, which Iceberg resolves from the environment (and drops when the variable is unset). Write the value itself; only the secret comes from the environment, through credentialEnv
  ```

- A missing field, a field the type does not take, an empty optional field, and an unknown type:

  ```text
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.scope is required for type oauth2
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth of type oauth2 does not take ['tokenEnv']; it takes ['audience', 'credentialEnv', 'oauth2ServerUri', 'resource', 'scope']
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.audience must be a non-empty string when set
   2. iceberg sink (build 'stream_orders'): sink.catalogAuth.type must be one of: oauth2, bearer
  ```

Every Iceberg sink message, in `fluid validate`'s output, the run preflight's log and a run error, passes through forge-cli's secret redactor: a `user:password@` part of a URL (a catalog `uri`, an override warehouse), a `key=value` secret, and the value of the variable `credentialEnv` or `tokenEnv` names once the embedded Debezium run has read it, show as `***REDACTED***`. The schema's lines have these forms, and none quotes the value: `'scope' is a required property`, `tokenEnv is not allowed here`, `does not match '<pattern>' (value not shown)`, `must not match '<pattern>' (value not shown)`, `fails minLength: 1 (value not shown)` and `fails enum: ['oauth2', 'bearer'] (value not shown)`. At the edges the two checks differ: the schema alone refuses spaces around `oauth2ServerUri`, which the sink check, the one the runs use, trims; the sink check alone refuses a `scope` of only spaces.

**A build that writes no derived Iceberg sink.** A Kafka Connect build with another `sink.format`, or a Debezium build in `bring-your-own` or `managed` mode:

```text
 1. build 'stream_orders': sink.catalogAuth has no effect: it configures the Iceberg sink config forge-cli derives for a kafka-connect build with sink.format: iceberg or an embedded debezium build, and this build writes no such sink. Remove it
```

An `iceberg` sink on another engine, `dlt` here:

```text
 1. iceberg sink (build 'stream_orders'): sink.catalogAuth has no effect on engine 'dlt': only the kafka-connect and debezium runners derive an Iceberg sink config. Remove it
```

**A sink config forge-cli does not derive.** A hand-written `sink_connector_config`, or a hand-written `server.sink.config` on Debezium Server, is pushed as written. The error lists the properties to write into it yourself:

```text
 1. iceberg sink (build 'stream_orders'): sink.catalogAuth applies to a sink config forge-cli derives, and this build's sink config is hand-written (properties.kafka-connect.sink_connector_config), so nothing reads it. Set the catalog's auth properties in the sink config yourself (set iceberg.catalog.rest.auth.type to oauth2, iceberg.catalog.credential to env:LAKEKEEPER_CREDENTIAL, iceberg.catalog.oauth2-server-uri to <oauth2ServerUri>, iceberg.catalog.scope to <scope>), or remove sink.catalogAuth
```

With `iceberg_sink_enabled: false` and no hand-written config, the reason reads `this build does not derive its sink config (derivation is turned off)`. On Debezium Server the listed properties are bare keys (`rest.auth.type to oauth2, credential to env:LAKEKEEPER_CREDENTIAL, ...`), as `server.sink.config` takes them.

**A catalog not reached over REST.** For `glue`; `nessie`, `bigquery`, `hive`, `jdbc`, `hadoop` and `dynamodb` draw the same error with their own kind in it:

```text
 1. iceberg sink (build 'stream_orders'): sink.catalogAuth configures an Iceberg REST catalog's auth, and the glue catalog is not reached over REST (the sink builds Iceberg's glue catalog), so nothing would read it. Remove sink.catalogAuth, or use a REST catalog kind
```

**An override that also sets the catalog's auth.** `iceberg_catalog_overrides` or a `sink_connector_config` merged over a derived config (Kafka Connect), or `server.sink.config` with `server.sink.iceberg_sink_enabled: true` (Debezium Server), may not set `rest.auth.type`, `credential`, `token`, `oauth2-server-uri`, `scope`, `audience`, `resource`, `rest.sigv4-enabled` or a `header.Authorization` in any case:

```text
 1. iceberg sink (build 'stream_orders'): sink.catalogAuth and iceberg_catalog_overrides both set the catalog's auth (iceberg.catalog.credential), so which one reaches the catalog is ambiguous (Iceberg uses a token over a credential when it gets both). Remove those keys from iceberg_catalog_overrides, or remove sink.catalogAuth
```

**A literal secret in an override.** Where no `catalogAuth` applies, an override or a hand-written sink config that sets `credential` or `token` to a literal value is a warning (next to a `catalogAuth` that applies, the override is refused, above), because the secret sits in the contract, and forge-cli would push it to the Kafka Connect REST API or pass it to Debezium Server. Under `--strict`, `fluid validate` exits `1` on it. A value that starts with `env:` or carries a `${...}` expression, such as a Kafka Connect config provider reference, draws no warning:

```text
✅ Valid FLUID contract (schema v0.7.6)
⚠️  1 warning(s)
Validation completed in 0.001s

Validation Warnings:
====================
 1. iceberg sink (build 'stream_orders'): iceberg_catalog_overrides sets iceberg.catalog.credential to a literal value (not shown), so the secret is inlined into the sink config forge-cli pushes to the Kafka Connect REST API. Use sink.catalogAuth, or set iceberg.catalog.credential to env:<VARIABLE>, which Iceberg resolves from the environment of the process that runs the sink
```

On Debezium Server the warning names `debezium.server.sink.config` and says the value is passed to Debezium Server. The runs log the warning and go on.

What `catalogAuth` does not cover:

- **Other readers of the table.** It authenticates the streaming sink only. On `platform: snowflake`, the Snowflake module still creates no catalog integration for a REST catalog, and `fluid validate` still warns about it ([Iceberg prerequisite checks](../cli/validate.md#iceberg-prerequisite-checks-since-0-14-0)).
- **SigV4.** There is no SigV4 type, and an override that turns on `rest.sigv4-enabled` is refused next to `catalogAuth`.
- **The value.** forge-cli never reads the secret, so a wrong client id, secret or token shows up only when the sink calls the identity provider or the catalog.

#### Recipes

##### Lakekeeper and Keycloak

This follows the setup forge-cli's live test (`tests/integration/test_lakekeeper_oauth_live.py`) was written against, with Keycloak 26.7.5 and Lakekeeper v0.13.6. That test serves both over http, which 0.27.0 refuses for `catalogAuth`, so its three streaming tests are skipped until the stack runs TLS; only its Lakekeeper-direct test runs. The https URLs below are not exercised by it. It follows the Keycloak recipe in [Lakekeeper's authentication guide](https://github.com/lakekeeper/lakekeeper/blob/v0.13.6/docs/docs/authentication.md).

In the Keycloak realm Lakekeeper trusts (`iceberg` in the example):

1. Create a client scope `lakekeeper` with an **Audience** mapper that adds `lakekeeper` to the access token's `aud` claim.
2. Create a client for the sink, `fluid-sink` say, with client authentication on, **Service accounts roles** on (the client-credentials grant), and **Standard Token Exchange** on ([Caveats](#caveats) says why). Add the `lakekeeper` scope to the client as **Optional**: a token then carries the `lakekeeper` audience only when it is requested with `scope=lakekeeper`, which is what `catalogAuth.scope` requests.
3. Set the variable on the workers to `<client-id>:<client-secret>`, the client's id and the secret from its **Credentials** tab.

A realm imported from a JSON file that lists `clientScopes` gets none of Keycloak's built-in scopes. The `basic` scope carries the `sub` claim Lakekeeper takes the principal's id from, so define it in the file too, as the live test's realm does.

In Lakekeeper:

```bash
LAKEKEEPER__OPENID_PROVIDER_URI=https://keycloak:8443/realms/iceberg
LAKEKEEPER__OPENID_AUDIENCE=lakekeeper
```

Lakekeeper reads the realm's discovery document from `LAKEKEEPER__OPENID_PROVIDER_URI` and checks a token's issuer against it. Keycloak derives the issuer from the host the token was requested from, so `oauth2ServerUri` should reach Keycloak by the same host as `LAKEKEEPER__OPENID_PROVIDER_URI` (`keycloak:8443` in the example). Lakekeeper accepts a token issued under another host name only when `LAKEKEEPER__OPENID_ADDITIONAL_ISSUERS` lists that issuer.

In the live test, Lakekeeper v0.13.6 refused a request with no token, a malformed token, and a token issued for another audience. It accepted a token with no `aud` claim at all, although `LAKEKEEPER__OPENID_AUDIENCE` was set.

##### Polaris

With Polaris's internal authentication, Polaris issues the token itself. The expose's `location` and the build's `sink`, the rest as in the example:

```yaml
      location:
        catalog: polaris
        uri: https://polaris:8181/api/catalog
        warehouse: analytics          # the Polaris catalog's name
        # database, table, bucket and region as in the example
```

```yaml
      sink:
        format: iceberg
        catalogAuth:
          type: oauth2
          credentialEnv: POLARIS_CREDENTIAL   # its value: a Polaris principal's <client-id>:<client-secret>
          oauth2ServerUri: https://polaris:8181/api/catalog/v1/oauth/tokens
          scope: PRINCIPAL_ROLE:ALL
```

The catalog and the token endpoint share the host `polaris`, so the operator needs `POLARIS_CREDENTIAL@polaris` and `polaris` in the two lists. `oauth2ServerUri` is Polaris's own token endpoint here, which Iceberg would also use without it; `catalogAuth` requires it anyway, so the contract names where the credential goes. `PRINCIPAL_ROLE:ALL` requests all of the principal's roles. To activate fewer, list them, space-separated, as `PRINCIPAL_ROLE:<role name>`.

With an external identity provider, Polaris validates tokens the provider issues, and its internal token endpoint answers HTTP 501 when its authentication type is `external`. Set `oauth2ServerUri` to the provider's token endpoint and `scope` to the scope the provider expects, and keep `credentialEnv` for the provider's client. Which Polaris principal and roles the token maps to is Polaris configuration; see [Identity Providers](https://github.com/apache/polaris/blob/apache-polaris-1.8.0/site/content/in-dev/unreleased/managing-security/external-idp/_index.md) in the Polaris documentation.

##### Unity Catalog OSS

Unity Catalog OSS offers no client-credentials grant for a sink to use, so the sink presents a bearer token:

```yaml
      location:
        catalog: unity
        uri: https://unity:8080/api/2.1/unity-catalog/iceberg
        warehouse: unity              # the Unity catalog's name
        # database, table, bucket and region as in the example
```

```yaml
      sink:
        format: iceberg
        catalogAuth:
          type: bearer
          tokenEnv: UC_TOKEN
```

The operator pairs the variable with the catalog host: `UC_TOKEN@unity` in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` and `unity` in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`. The token does not come from forge-cli: you obtain it, and when you replace it, set the new value in the variable and restart the process that runs the sink. Name the variable in `tokenEnv`; a token pasted there is refused when it has the token shape above.

#### Caveats

- **Keycloak needs Standard Token Exchange.** The published Apache Iceberg Kafka Connect sink (1.9.2 on Confluent Hub) refreshes its token through OAuth 2.0 Token Exchange (RFC 8693), and Iceberg 1.9.2 has no property that turns it off (`token-exchange-enabled` arrives in Iceberg 1.10.0). Keycloak (26.7.5 in the live test, which showed this when it last ran on http and is skipped in 0.27.0) refuses that exchange unless the client has Standard Token Exchange enabled, so enable it on the sink's client. Without it, the sink cannot refresh its token.
- **The catalog can move the token endpoint.** Iceberg applies the `overrides` of the catalog's `GET /v1/config` response over the sink's own properties, `oauth2-server-uri` included, before it sets up the session that authenticates the sink's catalog calls. A catalog can therefore have the sink send its credential to another endpoint. Use `catalogAuth` only with a catalog you trust with the credential.
- **An unset variable drops the property.** Iceberg leaves out a property whose `env:` variable is unset. With `credential` gone, the sink sends its catalog requests with no token. On Kafka Connect nothing stops this before the sink starts: forge-cli cannot see the worker's environment, the connector is created and stays `RUNNING`, and its task fails. In the live test against Lakekeeper, when it last ran on http (its streaming tests are skipped in 0.27.0), the task failed with this trace, and no table was written:

  ```text
  org.apache.iceberg.exceptions.NotAuthorizedException: Not authorized: Missing Authorization Header
  ```

  The embedded Debezium Server run refuses to start instead ([Where to set the variable](#where-to-set-the-variable)).
- **Set the variable where the sink runs, and limit what connectors can read.** Iceberg resolves `env:` in any catalog property from the whole environment of the sink's process. On a Kafka Connect worker, any connector config can name any variable the worker has, and send its value as a `credential` to the `oauth2-server-uri` the same config names. Give the workers only the variables their sinks need, and limit who can create or change connectors.

### What a DynamoDB, JDBC or BigQuery sink needs

*([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* Apache Iceberg's `DynamoDbCatalog` and `JdbcCatalog` refuse to start without a warehouse, and its `BigQueryMetastoreCatalog` refuses to start without `gcp.bigquery.project-id`. A sink config forge-cli derives now carries them, and `fluid validate` and the run preflight refuse a build whose sink would start without them. With #707 and #709 alone forge-cli derived neither and checked for neither, so the connector failed when it started.

**DynamoDB and JDBC.** The warehouse is `location.warehouse`. Without one, forge-cli derives it from an explicit `location.bucket` on `platform: aws` (`s3://`) or `platform: gcp` (`gs://`): `<scheme>://<bucket>/<path>`, where `path` defaults to `<database>/<table>/`. A bucket on any other platform derives nothing, and the account-derived bucket a Glue table falls back to is never used, because no module creates it for a table in another catalog. A DynamoDB expose that a Kafka Connect build writes:

```yaml
exposes:
  - exposeId: orders
    kind: table
    binding:
      platform: aws
      format: iceberg
      location:
        catalog: dynamodb
        bucket: acme-lake        # the warehouse derives from it
        database: streaming
        table: orders
        region: eu-west-1
```

The table and catalog keys of the sink config the Kafka Connect runner derives from it:

```json
{
  "iceberg.tables": "streaming.orders",
  "iceberg.catalog.catalog-impl": "org.apache.iceberg.aws.dynamodb.DynamoDbCatalog",
  "iceberg.catalog.warehouse": "s3://acme-lake/streaming/orders/",
  "iceberg.catalog.io-impl": "org.apache.iceberg.aws.s3.S3FileIO",
  "iceberg.catalog.client.region": "eu-west-1"
}
```

The sink's own `warehouse` property counts too: `iceberg.catalog.warehouse` in `iceberg_catalog_overrides` or `sink_connector_config` on Kafka Connect, `warehouse` in `server.sink.config` on embedded Debezium Server. With no `location.warehouse`, no bucket to derive one from and no override, `fluid validate` fails, and so does the run, before it creates anything:

```text
 1. iceberg sink (build 'stream_orders'): dynamodb catalog requires binding.location.warehouse (an object-store location), or a binding.location.bucket on platform aws or gcp to derive it from, or the sink's warehouse property in an override; the dynamodb catalog refuses to start without a warehouse
```

`jdbc` needs `location.uri` as well. A `location.warehouse` of only whitespace counts as unset.

**BigQuery.** A `catalog: bigquery` expose maps to the catalog's own properties:

| `binding.location` | Derived sink config |
|---|---|
| `project` | `gcp.bigquery.project-id`. Required: without it, or with only whitespace, `fluid validate` and the run refuse the build, unless an override sets that property |
| `region` | `gcp.bigquery.location`. The config sets no `client.region` for this catalog |
| a `gs://` `warehouse`, else `bucket` and `path` | `warehouse`: the `gs://` storage dbt-bigquery and the GCP module use, `gs://<bucket>` plus `path` when it is set |

The Kafka Connect runner passes them with the `iceberg.catalog.` prefix, and the embedded Debezium Server runner with `debezium.sink.iceberg.`. [Iceberg on BigQuery via dbt](../providers/gcp.md#iceberg-on-bigquery-via-dbt-since-0-14-0) shows the derived config for its example binding. Without `project`:

```text
 1. iceberg sink (build 'stream_events'): bigquery catalog requires binding.location.project (the sink's gcp.bigquery.project-id), or that property in an override; the bigquery catalog refuses to start without it
```

A `warehouse` with another scheme, or no `gs://` warehouse and no bucket, derives no warehouse: the config sets none, and `fluid validate` warns without refusing. On Kafka Connect, table auto-create then fails: with `iceberg.tables.auto-create-enabled` the sink calls `createNamespace` for each table it creates, which `BigQueryMetastoreCatalog` refuses without a warehouse, even in a dataset that exists. Tables that exist need no warehouse. Embedded Debezium Server does not boot without `debezium.sink.iceberg.warehouse`, which has no default. On `platform: gcp` the [Iceberg prerequisite checks](../cli/validate.md#iceberg-prerequisite-checks-since-0-14-0) already require a `bucket` or a `gs://` warehouse.

**A bucket written as a `{{ env.* }}` template.** `fluid validate` reads such a bucket as written. When a variable it names, such as `LAKE_ENV` in `acme-{{ env.LAKE_ENV }}-lake`, is unset or empty where validate runs, the warehouse cannot be derived there, and validate warns and names the variable instead of asking for a bucket:

```text
 1. iceberg sink (build 'stream_orders'): the dynamodb catalog's warehouse derives from binding.location.bucket 'acme-{{ env.LAKE_ENV }}-lake', and LAKE_ENV is unset or empty here, so it cannot be derived at validate time. Set it where the sink runs: the runner refuses the build when the bucket does not resolve there, because the dynamodb catalog refuses to start without a warehouse
```

The run preflight checks the variable again where the sink config is derived. When it is unset or empty there, the preflight refuses the build instead of pushing a warehouse in a bucket the contract does not name, such as `acme--lake`. That includes a run from a plan, whose embedded contract it reads as written:

```text
iceberg sink preflight failed: iceberg sink (build 'stream_orders'): the dynamodb catalog's warehouse derives from binding.location.bucket 'acme-{{ env.LAKE_ENV }}-lake', and LAKE_ENV is unset or empty in the runner's environment, so the bucket does not resolve: the sink would get a warehouse in a bucket the contract does not name, or none, and the dynamodb catalog refuses to start without a warehouse. Set it here, or set binding.location.warehouse
```

The preflight refuses a DynamoDB or JDBC sink, a BigQuery sink on embedded Debezium Server, and a BigQuery sink on Kafka Connect with auto-create on (`streamingSink.autoCreate: true`, or `iceberg.tables.auto-create-enabled` in an override). A Kafka Connect BigQuery sink reads the warehouse only to create tables, so without auto-create the run warns and pushes no warehouse. A warehouse an override sets is kept, and the bucket's variables are not checked then. They are not checked for a hand-written sink config forge-cli does not derive either.

### Which exposes a streaming sink writes

*([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* A Kafka Connect or embedded Debezium Server build whose Iceberg sink config forge-cli derives writes the Iceberg exposes its `outputs` name. An Iceberg expose here is one with an Iceberg format whose `binding.platform` is not `confluent`: a Tableflow expose is published by its own module. `fluid validate`, the run preflight and both runners resolve the exposes the same way, so they name the same tables. On 0.19.0 and earlier, and with #707 and #709 alone, a derived sink wrote the contract's first Iceberg expose, whatever the build's `outputs` named.

Two Kafka Connect builds, one per expose (each expose's `contract` and each build's `source` are left out):

```yaml
exposes:
  - exposeId: orders
    kind: table
    binding:
      platform: aws
      format: iceberg
      location: {bucket: acme-lake, database: sales, table: orders, region: eu-west-1}
  - exposeId: refunds
    kind: table
    binding:
      platform: aws
      format: iceberg
      location: {bucket: acme-lake, database: sales, table: refunds, region: eu-west-1}
builds:
  - id: stream_orders
    pattern: acquisition
    engine: kafka-connect
    outputs: [orders]
    properties:
      sink: {format: iceberg}
  - id: stream_refunds
    pattern: acquisition
    engine: kafka-connect
    outputs: [refunds]
    properties:
      sink: {format: iceberg}
```

`stream_orders` pushes `iceberg.tables=sales.orders` and `stream_refunds` pushes `iceberg.tables=sales.refunds`. With #707 and #709 alone, `stream_refunds` pushed `iceberg.tables=sales.orders` too, and `fluid validate`, the preflight and the run all passed.

- **Kafka Connect** writes one expose, because the derived config carries one `iceberg.tables` entry. The build's `outputs` must name exactly one Iceberg expose; a build with no `outputs` is accepted only when the contract has exactly one. Otherwise `fluid validate` and the run preflight refuse it. With `outputs: [orders, refunds]` on `stream_refunds`:

  ```text
   1. iceberg sink (build 'stream_refunds'): its outputs ['orders', 'refunds'] name 2 of the Iceberg sink exposes ['orders (sales.orders)', 'refunds (sales.refunds)']; a derived Kafka Connect sink writes one expose (one iceberg.tables entry). List exactly one of them in the build's outputs, split the build into one build per expose, or hand-write the sink config (properties.kafka-connect.sink_connector_config)
  ```

  Outputs that name no Iceberg expose are refused the same way. With #707 and #709 alone they drew only a warning that the join is implicit.
- **Embedded Debezium Server** writes every captured table under one `table-namespace`, through one catalog. It writes the Iceberg exposes its `outputs` name, or all of the contract's with no `outputs`, and is refused when:
  - its outputs name none of them;
  - they sit in more than one `binding.location.database`;
  - they resolve to different catalogs. The error names the settings that differ, such as `catalog`, `uri` or `warehouse`. A Glue warehouse is a per-table prefix, so it is not compared, and the sink takes the first expose's;
  - they are DynamoDB or JDBC exposes whose warehouses, derived from `location.bucket`, differ. Such a catalog creates every missing table under the one warehouse the sink is given, and each derived warehouse is that expose's own table prefix. Set one `location.warehouse` on those exposes, or split the build.

  One embedded Debezium Server build over both exposes above (its `source` left out), with `refunds` moved to `database: finance`:

  ```yaml
  - id: cdc_sales
    pattern: acquisition
    engine: debezium
    outputs: [orders, refunds]
    properties:
      sink: {format: iceberg}
      debezium:
        deployment: {mode: embedded}
  ```

  `fluid validate` refuses it:

  ```text
   1. iceberg sink (build 'cdc_sales'): a derived Debezium Server sink writes every captured table under one table-namespace, but the exposes its outputs ['orders', 'refunds'] name, ['orders (sales.orders)', 'refunds (finance.refunds)'], sit in the databases ['finance', 'sales']. Give them one binding.location.database, split the build into one build per database, or hand-write the sink config (properties.debezium.server.sink.config)
  ```

- **A config that names its own tables.** A hand-written `sink_connector_config` or `server.sink.config` that forge-cli does not derive from, and an override that sets `iceberg.tables` (Kafka Connect) or `table-namespace` (Debezium Server), behave as before: the config is checked against the first Iceberg expose, and outputs that name no Iceberg expose draw the warning that the join is implicit.

### Change events: `sink.changes`

*(since 0.60.0)* In a 0.8.0 contract, `sink.changes` stands in the build's
extension `io.github.agenticstiger.forge.streams`, as `changes`. See
[Forge's parts in a 0.8.0 contract](./forge-extensions.md).

*(since 0.51.0, [forge-cli #1370](https://github.com/Agenticstiger/forge-cli/pull/1370))* A change-data-capture build can keep the source's current rows in its Iceberg table, instead of one row per change event. `sink.changes` needs `fluidVersion: 0.7.7`.

| Value | The table |
| --- | --- |
| `apply` | Inserts, updates and deletes are applied by the table's key, so it holds the source's current rows; deleted rows are removed. |
| `append` | Every change event is a row. |

`apply` works on the embedded Debezium Server sink that forge-cli derives. Apache Iceberg's Kafka Connect sink appends every record, so `apply` is refused there, on a bring-your-own Debezium build and on every other engine. `streamingSink.upsertMode` on Kafka Connect is refused for the same reason.

This contract streams a Postgres table into an Iceberg table and keeps the two equal. It is valid as written: run it with `fluid validate contract.fluid.yaml --offline`.

```yaml
fluidVersion: "0.7.7"
kind: DataProduct
id: bronze.garden_plots
name: Garden plots
metadata:
  layer: Bronze
  owner:
    team: garden
exposes:
  - exposeId: plots
    kind: table
    binding:
      platform: aws
      format: iceberg
      location: {bucket: garden-lake, database: garden, table: plots, region: eu-west-1}
    contract:
      schema:
        - {name: plot_id, type: integer, semanticType: primary_key}
        - {name: crop, type: string}
        - {name: rows_planted, type: integer}
builds:
  - id: plots_cdc
    pattern: acquisition
    engine: debezium
    capabilities: [cdc, streaming]
    outputs: [plots]
    properties:
      source:
        kind: postgres
        mode: cdc
        connection: {host: garden-db, port: 5432, database: garden, user: cdc_reader}
        streams: [public.plots]
      sink:
        format: iceberg
        changes: apply
      debezium:
        deployment: {mode: embedded}
```

#### The key

The sink applies each change by the source table's primary key, which it reads from each change event. Mark the same columns in each expose the sink writes, with `semanticType: primary_key` or `identifier`, or `labels.constraint: primary_key`; a `unique` column is not the key. forge-cli cannot read the source's key before the run, so it does not check that the two match. If they differ, the sink still applies each change by the source's key. A source table without a primary key gives events with no key, and the sink appends them even under `apply`.

#### What `fluid validate` refuses on `sink.changes`

`fluid validate` refuses these on a 0.7.7 contract, and `fluid plan`, `apply`, `genie` and `generate flink` refuse them with `sink_changes_refused` before they read further (`fluid diff` does too, but only on a contract that has a managed Flink build):

- a derived embedded Debezium Server Iceberg sink that writes a table with a key column and declares no `sink.changes`, since appending changes to a keyed table duplicates every changed row without a word;
- `apply` when a table it writes has no key column;
- `apply` on an engine or deployment that would not read it;
- `sink.changes` beside a `debezium.server.sink.config` that forge-cli does not derive (set `iceberg_sink_enabled: true` to derive it);
- a key in that config that `sink.changes` decides: `upsert` and `upsert-keep-deletes`, and under `apply` also `create-identifier-fields`, `nested-as-variant`, `allow-field-addition` and `upsert-op-field`, each of which can leave the table without identifier fields, and the sink then appends without an error.

Without `sink.changes`, the example above is refused:

```text
build 'plots_cdc': the embedded Debezium Server Iceberg sink writes a table with a key (plot_id) and must say what it does with each change: declare sink.changes: apply (inserts, updates and deletes applied by the key; deleted rows are removed) or sink.changes: append (every change event a row). On 0.7.7 a key no longer turns on, by itself, the upsert that kept deleted rows as soft deletes
```

A contract older than 0.7.7 cannot declare `sink.changes` and keeps what it had.

#### Reading the table

The sink commits an equality delete for every key it writes. A reader of the table must support equality deletes: Spark, Trino, Flink and DuckDB do, PyIceberg does not yet. Compaction folds them into the data files. The local provider's Iceberg publish writes through PyIceberg, so it refuses a table that holds equality deletes before it writes anything: publish to another table, or compact this one first.

#### Replays

Debezium Server delivers at least once: after a crash it sends a batch again. With `apply` each change is applied by its key, so a replayed batch leaves the table as it was. With `append` a replay duplicates rows.

### Kafka Connect: `catalog-impl` or `type`, never both

Apache Iceberg refuses a catalog configured with both `type` and `catalog-impl`. On 0.19.0 and earlier the Kafka Connect sink config for a Glue table carried both, and the sink failed at startup with:

```text
java.lang.IllegalArgumentException: Cannot create catalog iceberg, both type and catalog-impl are set
```

The derived config now carries one selector, as the Debezium Server config already did. The table and catalog keys for a Glue expose (`bucket: acme-lake`, `path: bronze/orders`, `database: bronze`, `table: orders`, `region: eu-west-1`, no `location.catalog`):

```json
{
  "iceberg.tables": "bronze.orders",
  "iceberg.catalog.catalog-impl": "org.apache.iceberg.aws.glue.GlueCatalog",
  "iceberg.catalog.warehouse": "s3://acme-lake/bronze/orders",
  "iceberg.catalog.io-impl": "org.apache.iceberg.aws.s3.S3FileIO",
  "iceberg.catalog.client.region": "eu-west-1"
}
```

`iceberg_catalog_overrides` and a hand-written `sink_connector_config` are merged over the derived config, so an override that sets the other selector key would bring the failure back. `fluid validate` refuses it:

```text
 1. iceberg sink (build 'stream_orders'): the sink config would carry both iceberg.catalog.type (from iceberg_catalog_overrides) and iceberg.catalog.catalog-impl (from the derived glue catalog config); Iceberg's CatalogUtil refuses a catalog with both type and catalog-impl set, so the sink never starts. Keep one, and change catalogs with binding.location.catalog rather than an override
```

To move a sink to another catalog, change `binding.location.catalog`, not the selector keys.

### On AWS: a table in another catalog

An Iceberg expose on `platform: aws` whose `location.catalog` is anything other than `glue`:

- **Gets its S3 bucket and nothing in Glue.** The module creates no Glue database, Glue table or Lake Formation resource for it, and does not import a Glue table of the same name into state. `fluid policy compile` writes the bucket entry with no `glue.table` entry. An expose with no `location.catalog`, or `catalog: glue`, emits exactly what it did before.
- **Is not looked up in Glue.** `fluid diff` reports it `not_checked` (`table lives in Iceberg catalog lakekeeper; Glue is not inspected`), and `fluid test` reports `Table not checked` instead of failing on a Glue table that does not exist.
- **Cannot carry Lake Formation governance.** `governance.lakeFormation`, `policy.authz.columnRestrictions` and `policy.authz.rowFilters` are refused by catalog name at `fluid validate` and at apply (`unsupported_binding`, kinds `lake-formation-needs-glue-catalog`, `column-restriction-unenforceable`, `row-filter-unenforceable`), instead of being written against a Glue table that does not exist:

  ```text
   1. exposes[orders] declares governance.lakeFormation, but its Iceberg table lives in the 'lakekeeper' catalog (location.catalog), not in AWS Glue. Lake Formation governs only Glue Data Catalog tables, so its grants, LF-tags and filters would have no table to name and would not be applied. Govern access in the lakekeeper catalog itself and remove governance.lakeFormation from this binding. Remove location.catalog (or set it to 'glue') to keep the table in the Glue catalog under Lake Formation.
  ```

- **Has `accessPolicy.grants` reported as unenforced**, with a warning that points at the catalog rather than at Lake Formation grants:

  ```text
   1. accessPolicy.grants are not enforced on aws binding(s) orders (lakekeeper): their Iceberg tables live in a catalog other than Glue, and the AWS emitter writes access only as Lake Formation grants on a Glue table. Grant access in that catalog.
  ```

Grant access in the catalog itself; forge-cli writes no grant there. *(since 0.33.0, [forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993))* For a Lakekeeper table that changes: [`fluid policy apply`](../cli/policy-apply.md#lakekeeper-tables) applies the grants in Lakekeeper, from the bindings `fluid policy compile` writes.

### Upgrading an AWS contract that names another catalog

0.19.0 and earlier created a Glue database and table for every AWS Iceberg expose that names `location.database` and `location.table`, whatever its `location.catalog`. After the upgrade, the OpenTofu state of such a contract still holds them while the module no longer declares them, so the next `tofu plan` would destroy them, and destroying a Glue database deletes every table in it, including tables created outside FLUID. `fluid apply` stops before it plans (the `remediation` list, which repeats the commands, is abridged):

```text
❌ iceberg_catalog_move_blocked  [ERR_ICEBERG_CATALOG_MOVE_BLOCKED]
  kind: iceberg-catalog-move
  error: iceberg catalog move blocked — this contract's OpenTofu state holds 2 Glue catalog resource(s) for Iceberg table(s) that now live in another catalog:

  exposes[orders]: location.catalog lakekeeper

  aws_glue_catalog_database.bronze_orders_stream_streaming
  aws_glue_catalog_table.bronze_orders_stream_streaming_orders

forge-cli no longer creates a Glue table for an Iceberg table in a non-Glue catalog (it was a second claim on the table's name, without its metadata), so applying now would plan to DESTROY these resources, and destroying a Glue database deletes every table in it, including tables created outside FLUID.

Drop each from this contract's state, then re-run apply:

  tofu -chdir=.fluid/iac/aws/bronze_orders_stream state rm aws_glue_catalog_database.bronze_orders_stream_streaming
  tofu -chdir=.fluid/iac/aws/bronze_orders_stream state rm aws_glue_catalog_table.bronze_orders_stream_streaming_orders

`tofu state rm` touches ZERO bytes of infrastructure: the resources stay in AWS, and only this contract's claim on them is released. Delete a Glue table by hand once nothing reads it, and a Glue database only once it holds nothing else. If the table belongs in Glue, remove location.catalog (or set it to 'glue') instead.
  remediation: [...]
```

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* The `exposes[orders]` line keeps its expose id, and each printed `tofu state rm` command stays on one line, so a copied line runs with its address. On #707 alone the line printed as `exposes: location.catalog lakekeeper`, and a long command could wrap onto a second line.

1. Run the `tofu state rm` commands it prints, one per Glue resource, in the form `tofu -chdir=<module directory> state rm <address>` (each argument shell-quoted when it needs to be). For the example contract:

   ```bash
   tofu -chdir=.fluid/iac/aws/bronze_orders_stream state rm aws_glue_catalog_database.bronze_orders_stream_streaming
   tofu -chdir=.fluid/iac/aws/bronze_orders_stream state rm aws_glue_catalog_table.bronze_orders_stream_streaming_orders
   ```

   `tofu state rm` changes nothing in AWS. It releases this contract's claim on the resources, which stay where they are.
2. Run `fluid apply` again.
3. Delete the Glue table by hand once nothing reads it, and the Glue database only once it holds nothing else.

If the table belongs in Glue after all, remove `location.catalog` (or set it to `glue`) instead. There is no flag that skips the guard. Before it raises, the apply logs a structured `iceberg_catalog_move_blocked` event with the addresses, the exposes and the commands. On AWS the guard concerns an Iceberg expose that names a `location.database` and a catalog other than Glue. The same guard covers [Snowflake](#upgrading-a-snowflake-contract-that-names-another-catalog).

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* A moved expose's Glue resources are flagged when its own Glue table is in state, which shows that an earlier release created them for this expose. A Glue database that only a since-removed expose created, a parquet expose say, is not a catalog move: the plan's destroy of it is left to the [OpenTofu data-loss gate](../cli/apply.md#opentofu-data-loss-gate). On #707 alone the guard flagged such a database, and the apply could not get past it. An expose that names a `location.database` and no `location.table` has no Glue table to show this: an earlier release created only its Glue database, so that database is flagged when state holds it and the module no longer declares it.

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* When the guard cannot read the state, or its check fails, the apply continues without it and logs an `iceberg_catalog_move_probe_skipped` WARNING that names the reason and the exposes, for example:

```text
{"time": "...", "level": "WARNING", "name": "fluid.cli", "message": "iceberg_catalog_move_probe_skipped", "provider": "aws", "reason": "the state could not be read: `tofu state pull` failed: Error: Failed to load state: AccessDenied: Access Denied", "exposes": [{"expose": "orders", "catalog": "lakekeeper"}], "remedy": "if the plan below destroys resources an older forge-cli created for these exposes, do NOT pass --allow-data-loss: release them with `tofu state rm` and re-run apply"}
```

The [OpenTofu data-loss gate](../cli/apply.md#opentofu-data-loss-gate) still stops a plan that would destroy the resources. Release them with `tofu state rm` as above rather than passing `--allow-data-loss`. On #707 alone a failed check was logged at debug level, and a state that could not be read was not reported. The same pattern guards [packaging ownership transitions](../cli/generate-iac.md#ownership-transitions).

### Upgrading a Snowflake contract that names another catalog

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* 0.19.0 and earlier created a Snowflake EXTERNAL VOLUME for a `platform: snowflake` Iceberg expose whose `location.catalog` is `lakekeeper` or `bigquery`, or is spelled `iceberg-rest`, and dbt wrote the table onto it as a Snowflake-managed table. The module now creates no volume for those catalogs, since Snowflake does not manage them. The guard covers `hive`, `jdbc`, `hadoop` and `dynamodb` too, which also got a volume and which `fluid validate` now refuses. A volume the expose names itself, in `binding.icebergConfig.properties.external_volume`, is not concerned: no release created it. When the contract's state still holds the volume, `fluid apply` stops before it plans instead of dropping it (the `remediation` list is abridged):

```text
❌ iceberg_catalog_move_blocked  [ERR_ICEBERG_CATALOG_MOVE_BLOCKED]
  kind: iceberg-catalog-move
  error: iceberg catalog move blocked — this contract's OpenTofu state holds 1 Snowflake EXTERNAL VOLUME(s) that this contract's configuration no longer declares:

  snowflake_external_volume.sales_orders_lake_vol_FLUID_SALES_ORDERS_LAKE_VOL

The volume is named for the contract, not for an expose, so the state does not say which expose it was created for. Possible causes: this contract was applied by a forge-cli release that gave an Iceberg table in a catalog Snowflake does not manage an EXTERNAL VOLUME (this release gives it none, and dbt writes it as an externally cataloged table); or this change removed a Snowflake-managed Iceberg expose, or moved one to another catalog. Applying now would plan to DROP the volume, and any Snowflake-managed Iceberg table written onto it still uses it.

Iceberg exposes whose catalog earlier releases gave an EXTERNAL VOLUME:

  exposes[orders_iceberg]: location.catalog lakekeeper

Drop each from this contract's state, then re-run apply:

  tofu -chdir=.fluid/iac/snowflake/sales_orders_lake state rm snowflake_external_volume.sales_orders_lake_vol_FLUID_SALES_ORDERS_LAKE_VOL

`tofu state rm` touches ZERO bytes of infrastructure: the resources stay in Snowflake, and only this contract's claim on them is released. Drop a volume by hand (DROP EXTERNAL VOLUME) only once no Iceberg table uses it. If an Iceberg table belongs in Snowflake's own catalog, remove its location.catalog (or set it to 'snowflake') instead.
  remediation: [...]
```

*([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* The message names both possible causes because the state cannot tell them apart: an earlier release that gave the volume to an expose in a catalog Snowflake does not manage, or a Snowflake-managed Iceberg expose that this change removed or moved to another catalog. The guard blocks the same applies as before. With #707 and #709 alone the message said forge-cli no longer creates such a volume, and listed the moved exposes as the tables it was held for.

1. Run the printed command, `tofu -chdir=.fluid/iac/snowflake/<safe-id> state rm snowflake_external_volume.<name>`. It changes nothing in Snowflake.
2. Run `fluid apply` again.
3. Drop the volume by hand (`DROP EXTERNAL VOLUME`) only once no Iceberg table uses it. A Snowflake-managed table written onto it still does.

If the table belongs in Snowflake's own catalog, remove `location.catalog` (or set it to `snowflake`) instead. The volume is named per contract (`FLUID_<PRODUCT_ID>_VOL`), not per expose, so the Snowflake guard has no per-expose resource to check: the volume is flagged when it is in state, an expose moved, and the module no longer declares it. The guard finds the volume by the name derived from the contract id, not from the expose's `location`, so it also stops an upgrade whose edit changed `location.warehouse` to the catalog's warehouse name (`warehouse: analytics`) or removed `location.iam_role_arn`.

### Other commands

- **dbt-bigquery.** An expose that names a catalog other than `bigquery` is left out of `catalogs.yml`, with a warning, instead of becoming a BigLake table. On `platform: gcp`, `fluid validate` accepts such a catalog's warehouse name and refuses a warehouse in another object store (`s3://`, `abfss://`).
- **Confluent Tableflow.** A `platform: confluent` expose publishes only to AWS Glue. A `location.catalog` other than `glue` is a `fluid validate` error, and the module creates no catalog integration for it. *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* With no `location.catalog` the expose reads as `glue`, so dbt-snowflake's `catalogs.yml` writes `catalog_linked_database_type: glue` for it.
- **`fluid policy compile`.** A Snowflake-managed Iceberg table compiles to Snowflake grants. A table in another catalog gets no Glue grant, and a warning to enforce access in that catalog. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A Snowflake table cataloged in Glue compiles to the Snowflake grant, a grant on the Glue table and, when the binding names a bucket, a bucket grant: see [A Snowflake Iceberg table in Glue](../cli/policy-compile.md#a-snowflake-iceberg-table-in-glue). *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* A Confluent Tableflow expose compiles to its S3 bucket and the Glue table Tableflow publishes. The Tableflow module names that table for the topic (`location.topic`, else `location.table`, else the expose id) and publishes it into `location.database`, or, with none, into the database Tableflow names after the Kafka cluster id. For this binding, which sets no `database` (`fluid validate` warns about that):

  ```yaml
  binding:
    platform: confluent
    format: iceberg
    location:
      environment_id: env-abc123
      kafka_cluster_id: lkc-xyz789
      topic: orders
      bucket: acme-tableflow
      region: eu-west-1
      confluent_role_arn: arn:aws:iam::123456789012:role/tableflow
  ```

  a `read` grant compiles to an `s3.bucket` binding on `acme-tableflow` and this Glue binding:

  ```json
  {
    "provider": "aws",
    "resource_type": "glue.table",
    "resource_id": "lkc-xyz789.orders",
    "database": "lkc-xyz789",
    "table": "orders",
    "region": "eu-west-1",
    "principal": "group:analysts@acme.com",
    "actions": ["glue:GetTable", "glue:GetDatabase", "athena:StartQueryExecution", "athena:GetQueryResults"]
  }
  ```

  With neither `database` nor `kafka_cluster_id`, the database is unknown: the expose gets the bucket binding only, and a warning. [`fluid policy compile`](../cli/policy-compile.md#warnings) prints each warning.
- **`fluid validate`.** A crash inside the Iceberg sink, Confluent or Iceberg prerequisite check is an error ("the contract was NOT checked for ..."), not a note printed only with `--verbose`. Two `catalog: snowflake` exposes that derive one EXTERNAL VOLUME on different storage are refused at validate instead of failing `fluid apply` mid-emit. The full list is in [Iceberg catalog checks](../cli/validate.md#iceberg-catalog-checks).

### On 0.19.0 and earlier

Each emitter classified `location.catalog` by hand, and they disagreed:

- `catalog: lakekeeper` streamed over REST, while dbt's `catalogs.yml` wrote a Snowflake-managed (`built_in`) table and the AWS module created a Glue database and table of the same name.
- The streaming-sink check required `uri` and `warehouse` only for the literal `rest`.
- On Snowflake, `hive`, `jdbc`, `hadoop` and `dynamodb` became Snowflake-managed tables, and `fluid validate` asked a `lakekeeper` expose for an `s3://` or `gs://` warehouse.
- A Confluent binding published to Glue whatever catalog it named, and dbt-bigquery made a BigLake table for any catalog.
- A Kafka Connect sink on Glue failed at startup, as shown above.
- An unknown value fell back differently in each emitter, so a typo split one table across catalogs.
- `fluid policy compile` compiled every Iceberg expose off GCP to AWS S3 and Glue grants, whatever its platform.
- A Kafka Connect or Debezium Server sink config forge-cli derived wrote the contract's first Iceberg expose, whatever the build's `outputs` named.
- A derived DynamoDB, JDBC or BigQuery sink config carried no warehouse unless `location.warehouse` set one, and a BigQuery one no `gcp.bigquery.project-id`.
- A crash inside an Iceberg or Confluent check of `fluid validate` was printed only with `--verbose`, and the contract passed unchecked.
- Neither streaming runner checked its Iceberg sink before it created anything.

## How a file is read

This holds for a `filesystem` or `http` source of a `duckdb` or `dlt` build.

### The format of a file

*(since 0.59.0)* `source.reader.format` says the format. Without it, the ending of the file name
does:

| Ending | Read as |
| --- | --- |
| `.csv`, `.tsv`, `.txt` | CSV |
| `.json`, `.ndjson`, `.jsonl` | JSON |
| `.parquet`, `.pq` | Parquet |
| `.avro`, `.orc`, `.xlsx` | Refused before anything lands |
| none, or any other | CSV, with a warning |

Case does not matter, and a `.gz`, `.zst` or `.bz2` after the ending is skipped. The query of an
http(s) address does not count. Each stream is decided on its own; with `source.connection.uri`,
that address decides. Through 0.58.0 a file with no `reader.format` was read as a CSV.

`source.connection.format` is not read for a file source, and the run says so:

```text
duckdb.source.format source.connection.format is not read for a file source: name the format in source.reader.format.
```

A file with an unknown ending:

```text
duckdb.source.format The name of data/parcels.dat does not say its format, so it is read as CSV. Say the format in source.reader.format.
```

Where that source says `connection.format: json` and no `reader.format`, the build stops instead:

```text
data/parcels.dat: the name does not say the format, and source.connection.format, which says json, is not read for a file source. Write source.reader.format: json.
```

A file of which no row landed is warned of, where the file is not empty. The build still succeeds:

```text
duckdb.source.no_row_landed No row landed from data/parcels.json, which has 3 bytes. If it holds only a header, nothing is missing.
```

A `dlt` build reads a file that is JSON (by the ending `.json` or by `reader: {format: json}`) and
begins with `[` as a list of rows. One object stays one row. Its run record says how many rows it
loaded.

### Declared column types

*(since 0.59.0)* In a contract before FLUID 0.8, a `duckdb` build reads a column of a CSV file, a
JSON file or an SQLite table with the type `contract.schema` declares **where the guessed type would
stop the run**: a decimal amount, a postal code declared `string`, a `double` of whole numbers, an
`integer` under `schemaPolicy: strict`, and `int64`, `float64`, `uuid` and `json`. Every other
column is read with the guessed type. A contract of the 0.8.0 preview reads every declared column
as declared, in all three.

A value that the declared type would change stops the stream, such as a number too large for the
type, a word in a column of numbers, or a whole number that a `double` does not hold exactly. So
does `3.7` in a column of whole numbers in the 0.8.0 preview. In a contract before 0.8 such a column
lands as `DOUBLE`, with the fraction, unless `schemaPolicy` is `strict`. In 0.59.0, where the
fraction comes late in the file, it is rounded: see
[the known issues](../upgrading.md#known-issues-of-0-59-0) and
[What comes late in a file](#what-comes-late-in-a-file).
Nothing of a stopped stream is written, and the message shows no value:

```text
a value does not fit its declared type: data/parcels.csv, line 2, column 'pieces', declared integer. Nothing of stream 'data/parcels.csv' was written and its position did not move. Correct the value in the file, or declare a type that holds it.
```

A decimal with more places than declared is rounded, and the run says how many values were:

```text
duckdb.declared_types.rounded stream=data/parcels.csv: column 'weight', declared decimal(12,2), values rounded: 1. The other places are not kept.
```

Before 0.8, `schemaPolicy: evolve_all` lands the guessed types and warns which columns did not land
as declared:

```text
duckdb.declared_types.not_as_declared stream=data/parcels.csv: column 'postcode' lands as BIGINT, declared string. schemaPolicy evolve_all lands what the source is read as.
```

A JSON file and an SQLite table give a number with a fraction as a double. Where it has more digits
than a double holds, for a `decimal(38,2)` column from about 90 trillion on, the load stops: write
the number as text, in quotes, in a JSON file. A whole number above 2^53 can still change without a
word where DuckDB reads its column as a double: in a JSON file when another number of the column has
a fraction or is above 2^63, and in an SQLite column of the table type `NUMERIC`.

Before FLUID 0.8, an `incremental_append` to a Parquet file stops where an earlier run wrote a column
with a guessed type and it is now read with the declared one. Nothing is written. Move the file aside,
and with it the position of the stream, a file under `.fluid/runs` beside the contract, and load it
again. Or declare the type the file holds. One run with `mode: full_refresh` is not enough there: the
position stays, and the next run adds the newest rows a second time. From 0.8 on the column lands with
its declared type and keeps its values.

A Parquet file has its own types. Where they differ from the declared schema, the schema gate stops
the run. A column that a folder names, such as `year=2026/`, has limits:
see [the known issues](../upgrading.md#known-issues-of-0-59-0).

### What comes late in a file

*(since 0.60.0)* DuckDB takes the types of a file from its first 20,480 rows or
records, and the types of several JSON files from the first 32. The columns of several CSV files, and
the columns and types of several Parquet files, are those of the first one. In 0.59.0 what came after
that could be rounded, null or left out, and the run ended with success. Now a `duckdb` build looks at
all of the source. What it can take lands, in contracts of every version:

| What comes late | CSV | JSON | Parquet |
| --- | --- | --- | --- |
| A fraction after whole numbers | Lands, the column is `DOUBLE` | Lands, the column is `DOUBLE` | A later file: lands, the column is `DOUBLE` |
| `007` or `+41791234567` after plain numbers | Kept, the column is a text | | |
| A text in quotes, where none was before | Lands without its quotes | | |
| A new column or field | A column of a later file lands | A field of a later record, or of an object in it, lands | A column or a field of a later file lands |

An incremental load keeps the types of its table: see below. A new column is added to it from FLUID
0.8 on. Before 0.8 it adds only a column that the contract declares, and leaves any other out with the
warning below, because a later run or a later contract can bring another type for it. The same holds for
a column without a value in the first records, and for a field that only a later record adds to an
object that the contract does not declare. A column that lands this way has no mask unless the contract
names one for it. The run says so:

```text
duckdb.late_values.taken stream=visits columns 'locker': they come from later records or files.
```

**What a load cannot take** stops the stream from FLUID 0.8 on, and nothing of it is written. Before
0.8 it lands as in 0.59.0, and the run warns. This is:

- a column with a cursor, a mask, a partition or a check. Declare it, under a mask as `string`, and
  else with a type that holds all values;
- a value that needs any other type, such as a time in a CSV column of dates, also where the contract
  declares `date`. Declare the column with a type that holds all of them, such as `timestamp`;
- in an incremental load, what does not fit the table. The rows of earlier runs stay as they are;
- more than 200 new keys in a JSON record, or in an object of it. Declare the object as `json`;
- a source that DuckDB cannot read to its end, such as an address that fails twice in a row.

From 0.8 on:

```text
values that come late in the files are not read: column 'day' (its later values have another type than the first ones): declare it with a type that holds all of them, such as string. Nothing of stream 'visits' was written and its position did not move.
```

Before 0.8:

```text
duckdb.late_values.left_out stream=visits column 'day' (its later values have another type than the first ones): declare it with a type that holds all of them, such as string. What comes after the first 20,480 rows or records, the first 32 JSON files, or in later CSV or Parquet files, is rounded, null or left out there. From FLUID 0.8 on it lands, or the run stops.
```

A column that an incremental load does not add before 0.8 is named the same way:

```text
duckdb.late_values.left_out stream=visits column 'note' (only later records or files have it, and before FLUID 0.8 an incremental load adds no column that the contract does not declare, as a later contract can declare another type for it): declare it as string. What comes after the first 20,480 rows or records, the first 32 JSON files, or in later CSV or Parquet files, is rounded, null or left out there. From FLUID 0.8 on it lands, or the run stops.
```

Where the later part cannot be looked at, a run from 0.8 on stops too: run it again, and where it
stops again, correct the source. Before 0.8 it warns with
`duckdb.csv.later_values_not_checked` (or `json`, `parquet`), which means that values may be rounded,
null or left out. With DuckDB 1.5 a late field could also be lost without a word where the contract
declares a column of objects or lists as `string`, and in CSV files where only the declared type can read
a column. From 0.8 on such a load stops, and before that the same warning names the stream.

**What it costs.** A CSV source is read up to two more times, and a JSON source once more, and some
more times where something comes late. An http(s) source is fetched as often.

**Where it is not done.** A build with SQL, `fluid test`, `fluid mask` and the MCP server still read a
CSV or Parquet file with the types and columns of its start. In the SQL, name the type in the read:

```sql
SELECT * FROM read_csv('in/*.csv', types = {'amount': 'DOUBLE'})
```

From FLUID 0.8 on, a declared column also lands as declared in every stream of CSV, JSON and SQLite,
or the stream stops. In 0.59.0 only the first stream was held to it. In a CSV or JSON file a later text
that holds more than its declared `date`, `time` or `timestamp` keeps, such as a time of day or an
offset, stops the stream too. A JSON column that is declared `string` or `json` holds every kind of
value.

Where a Parquet file that a load appends to has a JSON column, or a field of an object that DuckDB wrote
as JSON because it held only empty lists or values of two kinds, or with DuckDB 1.5 only nulls, a later
text lands beside the values that are there. From 0.8 on such a column stays JSON, and a declared one that has no value yet
gets its declared type. Before 0.8 the column gets the type that it always got, and is written as JSON
only where the load ended so far.

#### Whole numbers of a JSON source

A Parquet file has no type for whole numbers of both signs, or of 2^63 and more. The same holds for
the numbers in a list or an object, and with DuckDB 2.0 for a CSV column with a number of 2^63 or more.
From FLUID 0.8 on such a column lands as `BIGINT`, so every number keeps its digits. A value that does
not fit stops the stream, also where a quality gate would put that row aside. The message names the
column, the record and the type to declare, with which the gate gets the row. Before 0.8 it lands as
`DOUBLE`, as in 0.59.0, and where a value loses digits the run warns:

```text
duckdb.whole_numbers.rounded stream=visits column 'id', rows with another value: 1: declare it as bigint. DuckDB has a type for whole numbers of both signs, or of 2**63 and more, that a Parquet file does not have. They land as DOUBLE, which does not hold every one above 2**53. From FLUID 0.8 on they land as BIGINT, and a value that does not fit stops the run.
```

DuckDB reads a JSON column with a whole number of 2^64 or more, or below -2^63, as `DOUBLE` in any
case. Declare such a column `decimal(38,0)` or `string`.

#### An append that would change a value

An `incremental_append` to a Parquet file writes the file anew. Where a column would change a value of
an earlier run, or the file would change a new value, a run from FLUID 0.8 on stops
before it writes, and an earlier one warns with `duckdb.append.changes_values`:

```text
duckdb.append.changes_values column 'n' of the new rows is BIGINT, and in the file it is DOUBLE, which changes 1 of its new values. From FLUID 0.8 on such a run stops. Declare the column as decimal(38,9), or as string where it is no cursor. Move the file aside, and with it the position of this stream, a file under .fluid/runs beside the contract, and load it again.
```

#### JSON records with many keys

DuckDB makes one map of a record with more than 200 keys, or with keys of which each is in few records,
and one column `json` lands. From FLUID 0.8 on, where the contract declares columns, each key is a column
instead. Where more than 200 keys are not declared, the stream stops:

```text
more than 200 keys of the records are not declared. Nothing of stream 'visits' was written and its position did not move. As columns they need gigabytes. Put the keys that are data into one object of the record, which the contract declares as json, and declare the others. Or, in a full refresh, declare one column json with the type json: each record then lands in it as a map.
```

With DuckDB 2.0 it also stops at a record with a key without a name (`""`) among so many. Before 0.8,
and where no column is declared, the load is as it was, and the run says so:

```text
duckdb.json.records_as_map stream=visits: a record lands in one column 'json', as a map of its keys. DuckDB does that with more than 200 keys, and where each of them is in few records. Put the keys that are data into one object of the record, or, in a full refresh, declare a column json with the type json. From FLUID 0.8 on, where the contract declares columns, each key is a column, or the run stops.
```

#### Keys that differ only in case

Where the contract masks or restricts a column, `mail` and `Mail` are one column, for contracts of every
version: see [Keys that differ only in case](../concepts/masking-distortions.md#keys-that-differ-only-in-case).

#### CSV files without a byte, and lines before the header

Where the contract declares the columns, a CSV file without a byte is a file without rows, also among
several. In 0.59.0 it stopped the load. An incremental load from empty files only needs its cursor among
the declared columns.

Each of several CSV files is read with its own lines before the header. Where the first file has such
lines, such as the name of a report, and a later one has none, DuckDB 2.0 leaves as many lines out of the
later one: its header and its first rows. From FLUID 0.8 on every row lands, or the stream stops where
the later file writes its dates otherwise. Before 0.8 the load is as it was, and the run warns:

```text
duckdb.csv.lines_left_out stream=visits file 'data/b.csv': 3 line(s) at the start are left out, as in the first file, which has them before its header. Here they are the header and rows. Take them out of the first file, or write as many in each file. From FLUID 0.8 on each file is read with its own.
```

#### Reader options that nothing reads

DuckDB is given `source.reader.options` of a CSV source only, and a `dlt` build is given none.
`fluid validate` warns of the others (`contract_reader_option_not_read`), and `--strict` fails:

```text
builds[0] (load): source.reader.options sample_size: not read. DuckDB is given the options of a CSV source only.
```

The run warns too, with `duckdb.reader.option_not_read` or `dlt.reader.option_not_read`:

```text
duckdb.reader.option_not_read option=sample_size: DuckDB is given the options of a CSV source only. Take them away. Declare the types of the columns in the expose's contract.schema.
```

The data that lands is the same. Take the option out.

### The cursor of an incremental load

Declare the `cursor_field` with the type it holds. As text, `10` comes before `9`. *(since 0.59.0)*
Where the contract declares the cursor as text and the source holds numbers, or dates that sort
another way as text, the load stops:

```text
the cursor_field 'scan_no' is declared string, but data/parcels.csv holds numbers: as text, 10 comes before 9. A later load would leave rows out. Nothing of stream 'data/parcels.csv' was written and its position did not move. Declare 'scan_no' as a number type, such as bigint.
```

Where the source itself holds the numbers as text, the load goes on and warns of the rows it leaves
out:

```text
duckdb.cursor.rows_left_out stream=data/scans.json rows=2: the cursor_field scan_no is text, and as text 10 comes before 9, so these rows with a greater number are not loaded. Read it as a number, or use another cursor_field.
```

In 0.59.0 the position belongs to the build, not to an environment or a place. A second
environment in the same folder, or a new place for the output, gets only the rows that came after
the last load, and the run ends with exit code `0`. See
[the way around](../upgrading.md#known-issues-of-0-59-0). 0.60.0 changes
this: see [One position for each place](#one-position-for-each-place).

#### One position for each place

*(since 0.60.0)* In a contract from FLUID 0.8 on, an incremental load of a
DuckDB build, and of a Meltano build with a Singer target, keeps a position for each place its rows
go to:

- A place that holds no rows yet gets the whole source.
- Environments that write to one place share its position. One place written in several ways is one
  place.
- Places that differ only in a date are one place, such as `loans/2027-01-31/` or
  `year=2027/month=01/day=31`: each run brings the next rows. A year alone, or a number for each
  run, makes another place each time.

Before 0.8 a build still has one position for every place, and the run warns when it goes on into
another place.

Take the contract of a library, with `cursor_field: loan_id` and an
[environment](../concepts/environments-and-overlays.md#the-environments-block) `prod` that moves the
output from `out/dev/loans.parquet` to `out/prod/loans.parquet`:

```bash
fluid apply contract.fluid.yaml --mode amend-and-build --build-id load_loans --yes
fluid apply contract.fluid.yaml --mode amend-and-build --build-id load_loans --yes --env prod
```

The second command says that it starts anew for the new place, and reads all rows:

```text
environment_applied
...
acquisition.position.starts_anew stream=loans: this is the first load into out/prod/loans.parquet, so the run reads the whole source. The position of the other place stays as it is.
...
✅ Executed: 1
❌ Failed: 0
```

#### What the folder `.fluid` holds

The positions are files beside the contract, and so are the records of the runs:

```text
.fluid/runs/library.loans/load_loans/cursors/loans.json
.fluid/runs/library.loans/load_loans/places/17d19b691ea5c3b1/cursors/loans.json
.fluid/runs/library.loans/load_loans/runs/<run-id>.json
```

The first file is the position of the build's first place, and each further place has a folder below
`places/`. A file says the place, the environment and the value:

```json
{
  "environment": "prod",
  "place": "out/prod/loans.parquet",
  "run": "0101MBA5C0AKSD5KZ7",
  "stream": "loans",
  "updated_at": "2027-01-02T02:58:56Z",
  "value": "4"
}
```

**Keep `.fluid` from one run to the next.** A fresh runner of a pipeline, or a container without a
volume, starts without it. Cache the folder in CI, or mount it into the container, together with the
contract's folder. Without it the run has to work out from the rows in the place where to go on, and
it cannot always do that.

#### When the place has rows and no position

That happens after a lost `.fluid`, and after a full refresh. From FLUID 0.8 on the run goes on after
the greatest value of the `cursor_field` in the place, as dbt does. For a BigQuery table it asks with
a query, and BigQuery charges the reading of that column. Before 0.8 the run reads the whole source
and adds it, and warns first.

#### Several builds that fill one output

Each build gets its own position, from the rows that it has landed itself. The run records say whose
rows are in the place, so keep them. The first load of a build into a place that others fill brings
all of its rows. Where rows can be its own and no position is kept, a run of a contract from 0.8 on
stops, and before 0.8 it warns. A release before 0.60.0 could take the position of one build from the
rows of another, and rows that it left out do not come back by themselves: the next run says how to
load them.

#### The messages and what to do

Every message names the stream, and most name the files to delete. "Empty the place" means to remove
the rows of the output: the file, the folder of partitions or the rows of the table.

| Message | What it means | What to do |
| --- | --- | --- |
| `acquisition.position.starts_anew` | First load into this place: the run reads the whole source | Nothing, if the place is new. If the path is another one in each run, put the date of the run in it, such as `{{ env.RUN_DATE }}` |
| `acquisition.position.from_the_place` | Rows are there and no position: the run goes on after the greatest value there | Rows with a lower value that are missing stay missing. To have every row once, empty the place, delete the file it names and run again |
| `acquisition.position.shared_value` | Several rows of the source have that greatest value, and some can be missing. None of them is loaded | To have each row once, do as above |
| `acquisition.position.none_kept` | Rows are there, or the place cannot be looked at, and no position: the whole source is added, so rows can be there twice | Keep `.fluid`, or empty the place before the run |
| `acquisition.position.other_place` | Before 0.8: the build goes on into another place with its one position, so only newer rows arrive there | Do what the message says, or move to 0.8. To load two environments before 0.8, give each its own folder, such as a second checkout |
| `acquisition.position.another_date` | The last run wrote to the place of another date, for another environment. The two count as one place | If they are two places, give one another name: then each gets every row |
| `acquisition.position.file_gone` | The file that an earlier run wrote is not there. Only newer rows are loaded | To have all of them, empty the place, delete the file it names and run again |
| `acquisition.position.refreshed_since` | A full refresh wrote the place after the position was reached. Rows can come twice or be left out | Do what the message says |
| `acquisition.position.replaced_since` | A full refresh of another build replaced the rows of this one, and the run does not bring them back | Do what the message says |
| `acquisition.position.first_beside` | The first load of this build into a place that others fill: it brings all of its rows | Nothing, unless the message says that rows can come twice: then check that this is not an old build under a new name |
| `acquisition.position.of_every_build` | A release before 0.60.0 kept a position that can be that of another build, so rows can be missing | Empty the place, delete the folders it names and run each of these builds again |
| `acquisition.position.not_proven` | Nothing shows how far the rows go: the run goes on from the last position of the build | To have each row once, do what the message says |
| `acquisition.position.unreadable` | A position file is damaged or too long. Before 0.8, where the file is no JSON, the run then reads the whole source and adds it | Put back a copy, or delete it as the message says |

A run that cannot know where to go on stops before it writes, with
`duckdb.refused position`. It says that the place holds rows that no position is kept for, and why
the greatest value there does not help, for example:

```text
duckdb.refused position: the place of stream 'loans' holds rows, and no position is kept for them. This run would add every row again, and the greatest lent_on there does not say where to go on: the rows there have no column 'lent_on'. Bring back the folder .fluid that the last run wrote, or empty the place: then this run loads every row once.
```

The same refusal is given when other builds fill the place, when a position file is damaged, and for
`of_every_build` in a contract from 0.8 on. Bring back `.fluid`, or do what the message says.

## Masking at landing

`exposes[].policy.privacy.masking` is applied by the DuckDB runner inside the same `COPY` that lands the data, after the quality gates have judged the source values. The local file, the S3 object, the file a BigQuery load job reads, and the dead-letter file all hold the treated values.

```yaml
exposes:
  - exposeId: orders_raw
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/orders.parquet
    policy:
      privacy:
        masking:
          - column: customer_email
            strategy: hash
          - column: amount
            strategy: mask
            params: { keepLast: 2 }
    contract:
      schema: []
```

Set the salt in the build's environment, never in the contract:

```bash
export FLUID_PII_HASH_SECRET="$(openssl rand -hex 32)"
fluid apply contract.fluid.yaml --mode amend-and-build --build-id ingest_orders --yes
```

```text
customer_email   6c70c366520af6f72a1bad762aa6ee64689255873a371818e8c858271d3548c8
amount           **.9
```

| Strategy | What lands | Parameters and secret |
|---|---|---|
| `hash` | Lowercase hex SHA-256 of the salt followed by the value. The same value hashes the same, so joins across products that share the salt still work. | Salt from the variable `params.saltEnv` names, default `FLUID_PII_HASH_SECRET`. At least 16 bytes. |
| `mask` | Every character replaced by `*` except the first `keepFirst` (default 0) and last `keepLast` (default 4). Length is kept. A value no longer than `keepFirst + keepLast` is masked entirely. | `keepFirst`, `keepLast`. No secret. |
| `tokenize` | 32 hex characters of an HMAC-SHA256 of the value. | Key from the variable `params.keyEnv` names, default `FLUID_PII_TOKENIZATION_KEY`. At least 32 bytes. |
| `encrypt` | `aesgcm:v1:` followed by AES-GCM output. Reversible with the key, not deterministic, so joins on it do not work. | Key from the variable `params.keyEnv` names, default `FLUID_PII_ENCRYPTION_SECRET_KEY`: base64 of 16, 24 or 32 bytes (`openssl rand -base64 32`). |

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* `params.saltEnv` and `params.keyEnv` must name a variable that matches `^FLUID_PII_[A-Z0-9_]{1,118}$` (for example `FLUID_PII_MEMBERS_SALT`), and a project `.env` cannot set any `FLUID_PII_*` variable: export it in the shell or CI environment. Through 0.48.0 a rule could name any upper-case variable.

The build refuses to land rather than land a column untreated. These are all refused:

- `k_anonymity`, which is a property of a whole table and not of one value
- a parameter the strategy does not take, and a literal `salt`, `key` or `secret` parameter
- a secret variable that is unset or too short, or a `saltEnv` or `keyEnv` outside the `FLUID_PII_` namespace
- a masked column that the expose declares with a type other than a string type, because a treated column always lands as a string

```text
duckdb.refused masking: masking hash on column 'customer_email' needs a salt in the environment
variable FLUID_PII_HASH_SECRET, which is unset or empty. Refusing to land the column untreated ...
```

If the expose declares its columns, write each masked column as `varchar`. The refusal message above offers `string`, but the schema-drift check compares the type names DuckDB reports for the source, so a column declared `string` fails the run with `source schema drift detected` (measured on 0.18.1, with and without `schemaPolicy` set). See [Schema evolution](#schema-evolution).

Masking is the DuckDB runner's. A build on another engine, or a Python `hybrid-reference` build, does not apply it. A build with inline SQL (`properties.sql`) whose expose declares masking is refused with `MaskingNotAppliedError` rather than landed in cleartext; see [Production troubleshooting](./production-troubleshooting.md#builds-and-masking). The strategies and the `policy.privacy.masking` schema are described in [Governance policy](../concepts/governance-policy.md#masking-policy-privacy-masking).

`fluid verify` checks the landed result whatever wrote it. It reads every non-null value of each masked column and fails the column if a value lacks its strategy's shape. It does this for local files, for S3 with Glue through Athena, and for BigQuery:

```text
🔍 Dimension 2: Masking
   ✅ PASS - every non-null value has its strategy's shape: customer_email (hash), amount (mask)
```

Platform-native dynamic masking, such as a BigQuery policy tag that masks at query time, is a different mechanism and is not emitted from this block. See [Governance](./governance.md).

*(since 0.56.0)* **Several outputs.** A `duckdb` build treats all its rows with the `policy.privacy.masking` rules of its first output. An output with a rule that the first one does not have in the same form is refused by `fluid validate`, `plan`, `apply` and `generate iac`, before anything is read, and so is a later output with a `scale`, `shift` or `permute` rule. Give each masked output a build of its own.

**Outputs of `dlt`, `meltano`, `airbyte`, `debezium` and `kafka-connect`.** These engines land the rows as the source has them. *(since 0.57.0)* A build of one of them is refused, on every target, when an output declares `policy.privacy.masking` and nothing in the build can treat the column. Earlier releases refused only a local output of the first three, printed a note elsewhere, and the column was stored in clear. The refusal names what works for that build: an acquisition build on `duckdb`, or the place where this engine takes a mask.

A build that may treat the columns itself gets a note: a dlt `source_module` or destination of your own, Singer `stream_maps`, on Kafka Connect a setting such as `column.mask...`, `column.truncate...`, a column list or `transforms`, or a connector class of your own, and dbt, Spark or a job that runs elsewhere. forge-cli does not check that the setting covers the declared columns: `fluid verify` checks the landed values.

On a target that `fluid` does not mask for (Kafka, Confluent, pgvector, Postgres, Azure, Kubernetes or `other`), `validate` and `plan` note that whatever delivers the rows has to treat the columns. `fluid verify` says when it cannot check the masking of a local output, and `--strict` fails then.

**What is there already.** `fluid verify --strict` checks a column under `mask`, `hash`, `tokenize` or `encrypt` in a local CSV or Parquet file. For anything else, such as a `.duckdb` file of a dlt or Meltano build, open it and read the column. A new run does not change rows that earlier `incremental_append` runs landed, nor files under `.fluid/dlq`: look at both, and land the output again from the start where they hold such rows.

## Delivery guarantees

```yaml
delivery:
  guarantee: at_least_once     # at_most_once | at_least_once | exactly_once
  dlq:
    enabled: true
    maxRecordsBeforeAbort: 1000
    alertOn: [quality_gate_failed, destination_write_failed]
```

`alertOn` accepts `pii_classification_failed`, `schema_violation`, `destination_write_failed` and `quality_gate_failed`.

The `duckdb` engine does not read `delivery.guarantee`: a build with `guarantee: exactly_once` runs, because capability negotiation reads `builds[].capabilities` (see [Asking for a capability](#asking-for-a-capability)). *(since 0.57.0)* It reads `delivery.dlq.enabled`, and no other key of `delivery.dlq` (see [Quality gates and the dead-letter queue](#quality-gates-and-the-dead-letter-queue)).

## Schema evolution

What happens when the source's columns change is decided by the **expose**, not by a key under the build:

```yaml
exposes:
  - exposeId: orders_raw
    kind: table
    binding: { ... }
    contract:
      schemaPolicy: strict      # strict | discover_and_freeze | evolve_safe | evolve_all
      schema:
        - { name: order_id, type: bigint }
        - { name: customer_email, type: varchar }
```

**Only a `duckdb` build compares the columns before it writes.** At the start of a run it compares the columns it reads with the declared `contract.schema` of the expose the build writes, the one its `outputs` name *(since 0.41.0)*. With an empty `schema: []` there is nothing to compare and the check does not run. When `schemaPolicy` is not set, the check runs as `evolve_safe`, which is not the schema's own default of `strict`.

The `dlt`, `airbyte`, `meltano`, `debezium` and `kafka-connect` engines name the columns of their source only while they load, so a new, missing or changed column does not stop their run. *(since 0.58.0)* Where the contract asks for a stop (`schemaPolicy: strict` or `discover_and_freeze`, or `fail` in `evolutionOverrides`), the run says so and goes on. Through 0.57.0 it said nothing:

```text
schema_policy_not_checked build=ingest engine=debezium: schemaPolicy: strict is not checked. This engine names the columns of its source only while it loads, so a new, missing or changed column does not stop the run. Only a DuckDB build compares them before it writes.
```

The table below is what a `duckdb` build does.

| Change in the source | `strict` | `discover_and_freeze` | `evolve_safe` | `evolve_all` |
|---|---|---|---|---|
| Column added | Fails | Fails | Included | Included |
| Column removed | Fails | Fails | Warns | Dropped |
| Numeric type widened | Fails | Fails | Accepted | Accepted |
| Numeric type narrowed | Fails | Fails | Fails | Cast |

With several files, such as `data/*.csv`, the columns of a CSV or Parquet source are those of the
first file. A new column that only a later file has is not seen, and `strict` does not stop the run:
see [the known issues](../upgrading.md#known-issues-of-0-59-0).

A failure raises `SchemaDriftError`, before anything is written:

```text
✗ source schema drift detected
why  baseline=sha256:ef7417...; current=sha256:c41252...; created_at/removed→fail
fix  Review contract.exposes[].contract.schemaPolicy; if policy=evolve_safe, this is expected.
If strict/discover_and_freeze, update the contract or fix the source.
```

Decisions are deterministic: the same two column sets always give the same outcome.

### A CSV file in the 0.8.0 preview

*(since 0.58.0)* A CSV file has no types. For a contract of the FLUID 0.8.0 preview, a `duckdb` build hands the types that `contract.schema` declares to the CSV reader, for a file and for a URL. *(since 0.59.0)* It does the same for a JSON file and an SQLite table. A contract of 0.7 reads declared types only where the guessed type would stop the run: see [Declared column types](#declared-column-types). For the `cursor_field` of an incremental load, see [The cursor of an incremental load](#the-cursor-of-an-incremental-load).

- Text keeps a leading zero.
- `integer` lands as `INTEGER`, not `BIGINT`. A value beyond it stops the load: declare `bigint`.
- A number with a fraction in an `integer` or `bigint` column stops the load, in every `schemaPolicy`, `evolve_all` too. `3.00` is whole and lands as `3`.
- A decimal with more places than declared is rounded: `5.005` lands as `5.01` in a `decimal(12,2)` column.
- A timestamp with an offset in a column declared `timestamp` lands with its time zone: `2026-11-02T10:00:00+01:00` lands as `2026-11-02 09:00:00+00`.
- A reader option that is a list or a mapping, such as `types`, reaches no read, and the run names it: `duckdb.reader.option_not_read option=types`. Declare the types in `contract.schema`.

A value that does not fit its declared type stops the stream. Nothing is written and the position does not move. The message names the file, the line, the column and the declared type, and on purpose holds no value of the row:

```text
a value does not fit its declared type: data/customers.csv, line 5, column 'amount', declared decimal(12,2). Nothing of stream 'data/customers.csv' was written and its position did not move. Correct the value in the file, or declare a type that holds it.
```

For a fraction in a column of whole numbers the message counts data rows, not lines of the file:

```text
a number with a fraction in a column of whole numbers: data/customers.csv, data row 4, column 'visits', declared integer. Nothing of stream 'data/customers.csv' was written and its position did not move. Correct the value in the file, or declare a type that holds it.
```

::: warning `properties.schemaEvolution` is not enforced
`properties.schemaEvolution.policy`, `onAddedColumn`, `onRemovedColumn` and `onTypeChange` validate, but as of 0.18.1 no runner reads them. A build with `schemaEvolution.policy: strict` and a source that gained a column runs and lands the new column. Set `schemaPolicy` on the expose instead.
:::

## Quality gates and the dead-letter queue

```yaml
quality:
  gates:
    - rule: not_null
      columns: [order_id]
      severity: error
    - rule: range
      column: amount
      min: 0
      max: 1000000
      severity: error
  onError: route_to_dlq
```

*(since 0.57.0)* On the `duckdb` engine the severity of a gate and `onError` decide what happens to a record that fails:

| Gate and setting | What happens to a failing record | The run |
| --- | --- | --- |
| `severity: info` or `warn` | It is stored in the table. The log and the run record count it. | succeeds |
| `error` with `onError: route_to_dlq` or `best_effort` | It goes to the dead-letter file, not to the table. | succeeds |
| `error` with no `onError`, in a contract of 0.7.7 or later | As `route_to_dlq`. | succeeds |
| `error` with no `onError`, in a contract of 0.7.1 to 0.7.6 | It goes to the dead-letter file, not to the table. The passing records are written. | fails, and says why |
| `error` with `onError: abort_run` | Nothing of the stream is written, the position does not move, no dead-letter file is made. | fails |
| `error` with `delivery.dlq.enabled: false` and `best_effort` | It is dropped. The run says how many were dropped. | succeeds |
| `error` with `delivery.dlq.enabled: false` and any other `onError` | As `abort_run`. | fails |

Name `onError` to have the same result in every version. A 0.7.6 contract without it ends like this:

```text
1 record(s) failed a quality gate of severity error and are in the dead-letter file; the records that passed are written. The contract names no quality.onError: route_to_dlq lets such a run go on.
```

A partitioned table and an object store are written without a temporary file. There, with `abort_run` or a queue that is off, a failing record that reaches the source after the gates were checked fails the run after the other records are written. The position does not move, so in `incremental_append` the next run adds them a second time: delete the files the failed run wrote before you run again.

With `onError: route_to_dlq`, an orders file with one blank `order_id` and a `warn` range gate on a negative `amount` logs:

```text
duckdb.quality stream=orders gate=gates[1] range on amount severity=warn failed_records=1
duckdb.dlq stream=orders bad_records=1 on_error=route_to_dlq
```

The dead-letter line holds the record and the reason:

```json
{"reason": "not_null gate failed on column 'order_id'", "record": {"amount": 5.0, "created_at": "2026-10-02", "customer_email": "grace@example.com", "order_id": null}, "run_id": "<run-id>", "stream": "orders", "timestamp": "2026-10-05T00:58:29Z", "hook_trace": []}
```

The file is `.fluid/dlq/<run-id>/<stream>.ndjson`. *(since 0.58.0)* A stream that is a path is written into the name with `/` as `%2F`, such as `.%2Fdata%2Fpeople.csv.ndjson`. Masked columns are masked in it too. A run takes at most 10,000 rejected records into the queue: more stop it before the table is written.

What the DuckDB runner evaluates:

- **Rules:** `not_null` (with `columns`), `range` (`column` and a `min` or `max`) and `regex` (`column`, `pattern`). A NULL passes `range` and `regex`: use `not_null` for a column that must have a value.
- **Other rules,** such as `unique`, `row_count_anomaly` and `freshness`, are not checked. `fluid validate` says so as a note and `fluid apply` as a warning:

  ```text
  builds[0] (ingest_orders): quality.gates[2] unique on order_id: a DuckDB build does not check this gate.
  ```

- **`onError`** takes `route_to_dlq`, `abort_run` or `best_effort`. The schema rejects `fail`.
- **`delivery.dlq`:** only `enabled` is read. `maxRecordsBeforeAbort` and `sink` are not.
- **`quality.anomalies`** (`record_count_drop` and the other signals) are accepted by the schema and are not read.

`fluid verify` prints three probes for each acquisition build after the run: `run_state_succeeded`, `records_landed` and `no_unexpected_dlq_overflow`.

### Pre-land hooks

`preLand` is a list of hook names: `dlp_scan`, `tokenize_pii`, `quality_gate` and `emit_lineage_input`.

```yaml
      preLand: [dlp_scan, quality_gate]
```

On the `duckdb` engine, `quality_gate` selects the gate logic above and needs no hook of its own. `dlp_scan` and `tokenize_pii` run after the file has landed, on a sample of up to 1000 rows. They report which columns look like PII (in the run record's `facets.pii_findings`) and do not change what was written: `tokenize_pii` does not replace values. To change landed values, use [masking at landing](#masking-at-landing).

*(since 0.56.0)*

- `fluid verify` shows what the scan found for a build that names `dlp_scan` or `tokenize_pii`: the landed columns that look like PII, the streams that could not be scanned, and whether the last run scanned at all. These are notes and change no exit code.
- `tokenize_pii` scans on its own. Through 0.55.0 a build that named only `tokenize_pii` named no column, so look once at what it landed.
- `emit_lineage_input` does nothing, and a build that names it gets a warning.
- The scan no longer names a date as a phone number, or a hash or token as a card number.

## Cost tracking and budget gates

```yaml
cost:
  budget:
    monthly: { rows: 1000000 }     # rows, bytes ("50GB") and computeMinutes
    onExceed: abort                # warn | abort
  chargeback:
    team: ingestion
```

As of 0.18.1, no engine enforces `cost.budget` while it runs. A build with `monthly.rows: 1`, `onExceed: abort` and a three-row source runs and lands all three rows. The only place the budget is read is the `cost_within_budget` probe of `fluid verify`, which compares the run's row count with `monthly.rows` and ignores `bytes` and `computeMinutes`:

```text
❌ cost_within_budget: records_used=3.0 row_cap=1
```

A failed probe counts as a mismatch. `fluid verify --strict` downgrades it to a warning, and `--fail-on-warning` makes it fail the command.

`BudgetExceededError` exists, and its message points to [Cost tracking](./cost-tracking.md). That page covers the per-run cost of the LLM-backed `fluid forge` commands, not the acquisition budget described here. `chargeback` is accepted and not read.

## Lineage emission

A DuckDB acquisition run emits an OpenLineage `RunEvent` pair, a start and a complete or fail, naming the source it read and the expose it wrote.

The emitter is chosen by environment, not by a key in the contract. With no endpoint configured the events are dropped:

```bash
export OPENLINEAGE_URL=https://marquez.example.com
```

Emitting needs the `lineage` extra: `pip install 'data-product-forge[lineage]'`. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))*

`FLUID_OPENLINEAGE_URL` takes precedence over `OPENLINEAGE_URL`. The endpoint path defaults to `api/v1/lineage` (change it with `FLUID_OPENLINEAGE_ENDPOINT`), and `OPENLINEAGE_API_KEY` or `FLUID_OPENLINEAGE_API_KEY` sets the bearer token. A private or loopback endpoint is allowed unless `FLUID_OPENLINEAGE_ALLOW_PRIVATE=false`; link-local addresses, such as cloud metadata endpoints, are blocked either way.

The schema's `lineage` block has one key, `emit`, and no runner reads it. A build with `lineage: { emit: false }` still emits when `OPENLINEAGE_URL` is set. Out-of-tree emitters subclass `LineageEmitter` from `fluid_build.api.lineage`.

## Image signatures

*(since 0.56.0)* A contract that declares `image_signature` in `properties.airbyte`, `properties.kafka-connect` or `properties.debezium` is refused: `fluid validate`, `fluid plan` and `fluid apply` report an error before anything is applied. forge does not check the signature, because it does not pick what runs. An Airbyte server, a Kafka Connect cluster or PyAirbyte does, and Debezium Server runs as it is installed on your machine. For an Airbyte build on a server:

```text
 1. builds[0] 'ingest_loans': properties.airbyte.image_signature asks for a signed connector image, and forge does not check it: the Airbyte server picks the image that runs. Signatures can be enforced where the images are pulled: in the registry, or by an admission policy of the cluster that runs them. Remove image_signature from the build once that is in place, or once you have decided that you do not need it.
```

Remove `image_signature` and enforce signatures where they can be checked:

- **Airbyte server:** in the registry, or by an admission policy of the cluster that runs its connectors. PyAirbyte offers neither, so run the build on a server.
- **Kafka Connect, also with Debezium:** the same for the image of the workers. It covers only the plugins built into that image; check any other plugin when you install it.
- **Debezium Server on your own machine:** check its signature when you install it.

`fluid diff --baseline` accepts a baseline that still has the block. Through 0.55.0 the block had no effect. `fluid verify-signature` checks a `fluid bundle` archive, not a connector image.

## Catalog registration

```yaml
catalog:
  register: [datahub, openmetadata]
  documentation: auto            # auto | manual | none
```

`register` accepts `datahub`, `openmetadata`, `datamesh_manager`, `unity`, `glue` and `snowflake_horizon`. The CLI registers each target when you run [`fluid publish`](../cli/publish.md), not at apply time. `fluid publish --dry-run` prints `acquisition publish (plan only) <product>/<build> → <target>` for each one. A target with no endpoint configured in the environment is reported as not configured, and the other targets still run.

Out-of-tree registrars implement the `CatalogRegistrar` protocol in `fluid_build.api.catalog`.

## Concurrency and state

```yaml
concurrency:
  lock:
    scope: product         # product | build
    onContended: abort     # abort | queue | replace
    timeout: PT10M
```

As of 0.18.1 the block validates and nothing acquires the lock: no runner calls the state store's `acquire_lock`, so two concurrent runs of one build both proceed. `LockHeldError` and its `queue` hint exist for when it is wired in.

Run records, cursors and the dead-letter queue live in `.fluid/` next to the contract. The default store is `FileStateStore`; an out-of-tree store implements the `StateStore` protocol in `fluid_build.api.state`.

## Top-level retention

The top-level `retention:` block declares how long run records, run logs, lineage events and dead-letter entries should be kept. Durations are ISO-8601, so `P90D`, not `90d`; a value like `90d` fails validation.

```yaml
retention:
  runState: P30D
  runLogs: P90D
  lineage: P365D
  dlq: P180D
```

These four values are also the defaults.

[`fluid retention sweep`](../cli/retention.md) deletes records older than a horizon.

```bash
fluid retention sweep --state-root .fluid contract.fluid.yaml --json
```

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* The command reads the `retention` block of each contract you pass, or, when you pass none and no `--state-root`, of `./contract.fluid.yaml`, and the policy file `policies/<product>/retention.json` under the state root. Each product is kept to its own horizons. A key you leave out gets its default, not "never sweep". A declaration the command cannot read leaves that product alone and makes the command exit `1`: see [Where retention is declared](../cli/retention.md#where-retention-is-declared). *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* Without `--state-root` the sweep stays inside `./.fluid` and does not follow a state folder that is a link; with it, the contract in the working folder is not read, so pass the contracts, as above. See [A bare command stays inside its state folder](../cli/retention.md#a-bare-command-stays-inside-its-state-folder).

Through 0.50.1 the command took only `--state-root` and `--json` and did not read the contract. It applied the four defaults above to every product under the state root. A product that declared `runState: P365D` still had its run records deleted after 30 days.

## Authoring an acquisition contract

You do not have to write the YAML by hand. `fluid init --discover` introspects a source and emits one Bronze contract per discovered stream:

```bash
fluid init demo --discover file:///data/csv-tree
fluid init demo --discover "postgres://user@host:5432/dbname"
```

```text
🔍 Discovering streams at file:///data/csv-tree…
  ✓ contract.orders.fluid.yaml  (4 cols)

✓ Emitted 1 contract(s). Next: `fluid validate <file>`.
```

Discovery reads the database's `information_schema` for Postgres and MySQL, and walks the directory for a file source. A password in a `postgres://` or `mysql://` URI is not written to the contract, which reads it from a `secretRef` instead (see [`fluid init --discover`](../cli/init.md#discover-—-introspect-a-source-into-a-bronze-contract)). The emitted contract uses the newest stable `fluidVersion`, `0.7.7`, and it validates as is.

A discovered contract that points at a file source outside its own directory is subject to the sandbox rules above. A `file://` URI that is outside the contract's directory fails with DuckDB's own `Permission Error ... file system operations are disabled by configuration`, without the `FLUID_DUCKDB_ALLOWED_DIRS` hint that a plain path gets. Move the contract next to the data, or write the source as a plain path and allow its directory.

*(since 0.56.0)*

- `fluid init --discover` connects to Postgres and MySQL again, and `sqlite:///library.db` works. A sqlite file is opened read-only and never created.
- It no longer writes over a file that holds something else: it stops and names the file, and `--force` replaces it. Two table names that give one file name get a number.
- A table or column whose name holds `{{ ... }}` is left out and named.
- `fluid init --dry-run` writes nothing.

To migrate existing tooling, [`fluid import`](../cli/import.md) converts Meltano projects, Airbyte workspaces, dlt pipelines and Singer tap configs into acquisition contracts.

## See also

- [Product Types: SDP, ADP, CDP](../data-products/product-type.md): the vocabulary that gates composition
- [Postgres → DuckDB walkthrough](../walkthrough/source-aligned-postgres-duckdb.md): an end-to-end example
- [DuckDB sandbox](./duckdb-sandbox.md): what contract SQL and acquisition builds can read and write
- [`fluid init --discover`](../cli/init.md): onboarding for source-aligned ingestion
- [`fluid runs`](../cli/runs.md), [`fluid retention`](../cli/retention.md), [`fluid secrets`](../cli/secrets.md): day-2 operations
- [API stability](./api-stability.md): the `fluid_build.api` surface for out-of-tree runners and registrars
- [Typed CLI errors](./typed-cli-errors.md): the error catalog, including `CapabilityMismatchError`, `SchemaDriftError` and `BudgetExceededError`
