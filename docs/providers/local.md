# Local Provider

**Status:** ✅ Production Ready  
**Docs Baseline:** CLI `0.54.0`, released on 23 December 2026. A part marked *(since …)* names the release that added it, and a part marked *on forge-cli `main`* is not in a release yet.<br>  <!-- cli-version: historical -->
**Engine:** DuckDB (1.5.0 or later)

> **Why it matters**
> Build and test a real data product on your laptop, with no cloud account and no credentials, then ship the same contract to a cloud.
> `binding.platform: local` runs the build's SQL on an embedded DuckDB and writes each output to a file. Moving to BigQuery, Snowflake or AWS later means editing that expose's `binding`, not the rest of the contract.

---

## Quick start

### Install

```bash
pip install "data-product-forge[local]"
```

The `local` extra brings DuckDB (`duckdb>=1.5.0`) and pandas. Without it, a build fails with `duckdb not installed. Install it with: pip install 'duckdb>=1.5,<3'`.

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* The extra asks for `pytz`, which DuckDB 1.5 uses to return a timezone-aware value (`now()`, a `TIMESTAMPTZ` column) and which pandas 3 no longer installs. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* The extra asks for `duckdb>=1.5.0,<3`: DuckDB 1.5.x and 2.x are both supported (2.x needs Python 3.11 or newer; Python 3.10 stays on 1.5.x). See [Installing next to the FLUX engine](../getting-started/README.md#installing-next-to-the-flux-engine).

### A minimal contract

Put the contract and its data in one directory:

```text
my-product/
├── contract.fluid.yaml
└── data/
    └── customers.csv      # customer_id,name,amount
```

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: example.local_analytics_v1
name: Local Analytics
domain: example

metadata:
  layer: Bronze
  owner:
    team: data-analytics
    email: team@company.example.com

builds:
  - id: build_customers
    pattern: embedded-logic
    engine: sql
    properties:
      sql: |
        SELECT customer_id, name, amount
        FROM customers_raw
        WHERE amount >= 100
      parameters:
        inputs:
          - name: customers_raw
            path: data/customers.csv
            format: csv
    outputs:
      - customers

exposes:
  - exposeId: customers
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: runtime/out/customers.parquet
    contract:
      schema:
        - name: customer_id
          type: STRING
          required: true
        - name: name
          type: STRING
        - name: amount
          type: INTEGER
```

Run it from the contract's directory:

```bash
cd my-product
fluid apply contract.fluid.yaml --yes
fluid verify contract.fluid.yaml
```

```text
...
✅ Data product deployed successfully
 Actions Applied  3
...
📋 Verifying: customers
   Format: parquet
...
   📊 Rows: 2

   🔍 Dimension 1: Schema Structure
      ✅ PASS - All 3 declared columns present
```

On the local provider a plain `fluid apply` runs the build's SQL; no `--mode amend-and-build` is needed. The result lands at `runtime/out/customers.parquet`. `--provider local` is optional: the provider comes from `binding.platform`.

*(since 0.56.0)* `fluid apply --mode create-only` fails when the target file exists, with `local_target_exists`, and names every existing file before anything is written. Files that build runners land are not checked. Through 0.55.0 it wrote over a CSV or Parquet file and exited 0. Use `--mode amend` to write the files again.

*(since 0.56.0)* A build with `properties.sql` whose `properties.language` is `python`, `pyspark`, `scala` or `r` is no longer run as SQL. Builds that run on the Spark, Flink or Lakeflow runner are not concerned. A `fluid apply` that would run it exits 1, names the build and the language and says how to declare the job, and `fluid plan` does the same for a build that writes a local expose.

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* The session time zone of the connections that land a build's output and of the local provider's connection is UTC. `fluid verify` reads a landed file with a connection that is not pinned. A `TIMESTAMPTZ` column reaches a CSV as text with a `+00` offset on every machine: `2026-06-01 09:30:00+00`. `CURRENT_DATE` and a cast of a `TIMESTAMPTZ` to a `DATE` or a `TIMESTAMP` give UTC values too: `TIMESTAMPTZ '2026-12-15 23:30:00+00'` cast to a `DATE` is `2026-12-15` on every machine, where it was `2026-12-16` on a machine in UTC+14. Through 0.50.1 the offset followed the machine's zone, so the same build wrote `2026-06-01 05:30:00-04` under `TZ=America/New_York`.

---

## Inputs: `parameters.inputs`

`builds[].properties.parameters.inputs` declares which file backs which name the SQL reads:

| Key | Meaning |
|---|---|
| `name` | The view name the SQL uses (`customers_raw` above) |
| `path` | The file; a glob such as `data/sales_*.csv` works |
| `format` | `csv`, `parquet` or `json`. A plain `fluid apply` reads an input with no `format` as CSV, whatever its suffix, so declare it for Parquet and JSON; `--mode amend-and-build` picks the reader from the file extension and ignores it |
| `schema` | Accepted and not applied: the types come from the file. Cast in the SQL |

*(since 0.59.0)* A plain `fluid apply` fills in `{{ env.NAME }}` in the SQL of a build, but not in an input's `path`: there it stops with `Input file not found`, and `--mode amend-and-build` fills it in. See [Variables in build SQL](../cli/apply.md#variables-in-build-sql).

*(since 0.59.0)* Builds run after the builds they name in `dependencies`, and a build that reads the file of another one gets the new file. See [Builds that wait for other builds](../cli/apply.md#builds-that-wait-for-other-builds).

`fluid apply` registers each entry as a DuckDB view before the SQL runs. `fluid generate transformation` writes view statements to `00_inputs.sql` next to the build's SQL, so the generated script runs on its own. For an entry with no `format` it picks the reader from the file suffix, which a plain `fluid apply` does not:

```sql
-- customers_raw <- data/customers.csv
CREATE OR REPLACE VIEW customers_raw AS SELECT * FROM read_csv_auto('data/customers.csv', AUTO_DETECT:=true, DELIM:=',');
```

Reading a file directly in the SQL (`SELECT * FROM read_csv_auto('data/customers.csv')`) also works, inside the limits below. A declared input is also bound by the script `fluid generate transformation` writes.

An expose can have the name of an input table, a copy of that table under the same name. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Its plan action then has its own id, `<expose>__expose`, so every run gives the same result. Before, the copy made the plan cycle and the order of a set decided the outcome. A dependency cycle left in a plan is refused with a named error (`plan_dependency_cycle`), and so is a contract whose own names would take the new id as well (`plan_resource_id_collides`); the error names both and the fix. A plan made for such a copy carries the new action id, and `fluid diff` still reports the expose by its own id.

### Reading another product

With `--mode amend-and-build` or `replace-and-build`, on a build with inline `properties.sql`, a `consumes[]` entry the SQL names by its `exposeId` is bound to the upstream product's output; a plain `fluid apply` does not resolve `consumes[]`, so declare the file under `parameters.inputs` there. A `local` upstream is read at its `location.path`, relative to the upstream contract's directory; the upstream contract is found under the nearest `fluid.workspace.yaml` or in `FLUID_UPSTREAM_CONTRACTS`. A `parameters.inputs` entry with the same `name` wins over that lookup. [Consume one contract from another](../recipes/consumes-contract-to-contract.md#how-a-consumes-entry-is-read) lists the discovery rules. An entry the SQL reads that cannot be resolved fails the build; one the SQL does not read is not resolved, and the build output lists it as lineage only.

---

## Where paths resolve

| Path | Resolved against |
|---|---|
| An expose's `binding.location.path` (the output) | the contract's directory (since 0.16.3) |
| A `parameters.inputs[].path` and a path inside the SQL | the working directory |
| `runtime/out/local_apply_log.jsonl`, `runtime/apply_report.html` | the working directory |

Through 0.47.0, run `fluid apply` from the contract's directory: from anywhere else the output still landed next to the contract, but the inputs were looked up in the working directory and the build failed, with `Input file not found: data/customers.csv` for a declared input, or a sandbox refusal for a path in the SQL.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `fluid apply` of a contract that is not under the working directory (an absolute path from another folder, or from `/`) runs in the contract's folder. `runtime/`, `.fluid/` and the contract's relative files are read and written beside the contract, and nothing is created in the working directory. A contract below the working directory keeps it as the project root, as `fluid ship` does. A `--report`, `--bundle`, `--state-file` or `FLUID_SECRETS_FILE` you type is still relative to where you typed it, and your own `.env` is still the one read. Only a contract file on the main thread moves the run, so `fluid_build.engine` callers keep their working directory. This is `fluid apply /work/my-product/contract.fluid.yaml --yes` run from an empty folder: the output and `.fluid/` land in `/work/my-product`, and the empty folder stays empty.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A contract that routes through OpenTofu (a cloud provider) keeps its local state beside the contract in the same way: `fluid apply /path/contract.fluid.yaml` from another folder used to keep it under the folder the command was typed in, and `fluid diff` and `fluid verify` now look beside the contract too. A state an earlier release left under the start folder is not planned past. The run stops with `apply_state_in_start_folder`, which names both folders and the `mv` that moves it, because a plan from the contract's folder would create every resource again. `fluid apply plan.json` refuses a state left in the start folder the same way. A remote backend and a given `--workspace-dir` are unchanged.

When the build's SQL fails, `fluid apply` exits 1 and writes no placeholder file. A file an earlier run left at the output path stays as it was.

*(since 0.55.0, [forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))* A local SQL build runs its SQL once when it keeps the rows as a table: the table, the output or preview file and the row count come from that one run. SQL of several statements, such as `CREATE TEMP TABLE s AS ...; SELECT * FROM s`, lands its rows. A transient DuckDB error while those statements run fails the apply, so that no statement is applied twice. Reading the rows of a last `SELECT` is still retried. A single `PIVOT` counts as several statements on DuckDB 1.5. Run `fluid apply` again after such a failure.

A `{{ env.NAME }}` placeholder in an output path resolves the same way in `fluid apply`, `fluid verify` and `fluid diff`, so chained products can share a data directory:

```yaml
binding:
  platform: local
  format: parquet
  location:
    path: "{{ env.DATA_DIR }}/customers.parquet"
```

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* An upper-case `S3://` location is read like `s3://` by every classifier (the local provider, the DuckDB sandbox allow list and the runner), so it lands in the object store instead of a folder named `S3:`. Through 0.54.0 a plain `fluid apply` did not check the scheme: an `ftp://` output was written into a local folder named `ftp:` and the apply reported success. An embedded-SQL build run by `--mode amend-and-build` refuses it: `the embedded-SQL path cannot land in a ftp:// location`.

*(since 0.55.0, [forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))* A URL location that the local provider cannot write is refused:

- In a mode that runs no build, the default included, `fluid apply` exits 1 with `local_object_store_unsupported` before anything is written, for `s3://`, `S3://`, `gs://` and any other URL.
- In such a mode, `fluid plan` and `fluid apply --dry-run` warn of the location and go on. `fluid plan` warns only if the contract writes the location out, not if it comes from an environment variable.
- In a mode that runs the builds, a SQL output whose location comes from an environment variable and is no S3 object (`gs://bucket/x.csv`, `s3://bucket/dir/`) fails the same way.

An expose the local provider writes needs a local `binding.location.path`, also under `--provider local`. A build with `properties.sql` and one expose can write its rows to an `s3://` object with `fluid apply --mode amend-and-build`. With that mode, a Parquet expose whose `s3://` location comes from an environment variable is written to that object, also when the location has no `.parquet` or `.pq` suffix.

A relative contract path that climbs out of the working directory (`fluid apply ../other/contract.fluid.yaml`) is refused with `ERR_PATH_TRAVERSAL_DETECTED`.

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* A path the contract declares, an input, an output or a landing, must resolve inside the allowed directories both with `..` collapsed in its text and as the file system resolves it. A path with `..` after a wildcard is refused from the declared text alone, and a text that cannot be read as a path (an unknown `~user`, a NUL character, a name too long for the file system) is refused with the same sandbox error. The local `copy` action checks its source and its destination the same way, before it makes anything. See [Declared locations stay inside the allowed directories](../advanced/duckdb-sandbox.md#declared-locations-stay-inside-the-allowed-directories).

---

## What build SQL can read (since 0.18.0)

Contract SQL runs in a DuckDB sandbox. It can read and write the contract's directory, the FLUID workspace around it, `./runtime`, the run's scratch directory, the declared inputs and outputs inside those directories, declared files under the roots that `FLUID_UPSTREAM_CONTRACTS` names, the object-store locations the contract declares, and the directories an operator lists in `FLUID_DUCKDB_ALLOWED_DIRS`. On a DuckDB 2.0 release, see [The path check on DuckDB 2.0](../advanced/duckdb-sandbox.md#the-path-check-on-duckdb-2-0). Refused, with the build failing:

| SQL | What you see |
|---|---|
| A path outside the allowed directories, an absolute path elsewhere, `../` escapes | `Permission Error: Cannot access file ... DuckDB refused it: contract SQL may only read and write the locations the contract declares and its own directory (...)` |
| A URL: `read_csv('https://...')` | On DuckDB 2.x: `Permission Error: Cannot access file "https://..." - file system operations are disabled by configuration`. On DuckDB 1.5: `requires the extension httpfs to be loaded` |
| `SET` that changes a setting | `The SQL holds a statement of kind SET, which a build's SQL may not hold` |
| Functions DuckDB used to autoload: `read_xlsx`, `sqlite_scan`, `delta_scan`, `iceberg_scan` | not in the catalog |

Move remote data into the contract's directory with an acquisition build first, or declare it. See [DuckDB sandbox](../advanced/duckdb-sandbox.md) and the [0.18.0 release notes](../RELEASE_NOTES_0.18.0.md).

---

## S3 credentials for the DuckDB landing

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* forge resolves S3 credentials and holds them in a DuckDB secret. A connection that reads or lands an S3 object loads the `httpfs` extension alone. The `aws` extension is not loaded on any connection that runs contract SQL, and a set-up that loads it is refused.

- **Keys.** They come from `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` (and `AWS_SESSION_TOKEN`), else from botocore's chain: a profile, SSO, `credential_process`, web identity, container and instance credentials. They go into a `TYPE s3` secret before the configuration is locked, scoped to the bucket where the build names one. A key without its secret in the environment is skipped and the profile is read. With no credentials found the secret is made without keys and a read goes out unsigned.
- **Profile.** `AWS_PROFILE` names it. With only `AWS_DEFAULT_PROFILE` set (DuckDB's own chain ignored it), that one names it, so such a host now signs as that profile.
- **Region.** The binding's `location.region`, else `AWS_REGION`, `AWS_DEFAULT_REGION` or, with no keys in the environment, the profile's.
- **Endpoint.** The secret names `s3.amazonaws.com` with TLS unless `AWS_ENDPOINT_URL[_S3]` says otherwise, so `DUCKDB_S3_ENDPOINT` and `DUCKDB_S3_USE_SSL` no longer move it.
- **A source with no `connection.s3` block** that names an `s3://` object is signed with the same secret, scoped to its bucket, unless the build writes to S3: the destination's secret, with the binding's region, then signs the source's reads as before.
- **A project `.env` cannot set** `AWS_DATA_PATH`, `AWS_CSM_ENABLED`, `AWS_CSM_HOST`, `AWS_CSM_PORT`, `AWS_CSM_CLIENT_ID`, `AWS_CREDENTIAL_FILE`, `AWS_LOGIN_CACHE_DIRECTORY` or any `DUCKDB_S3_*` name. botocore reads its endpoint rules, its monitoring host and its credential stand-ins from the first group.
- **botocore** joins the `local` extra and is imported only when a secret is made, so `fluid --help` does not load it. Its own log lines are held back while it resolves, and the resolved secret and token are masked in later log lines.
- **Credentials are resolved once, when the connection opens.** A build that runs past the lifetime of a session token reads with an expired one and fails as it does with a token set by hand. There is no refresh and no flag for one.

A contract's `connection.s3` block is checked before the secret is made:

- `endpoint` must be a plain host (and port) and passes the same host check as `AWS_ENDPOINT_URL[_S3]`. A loopback, private or named endpoint (MinIO, LocalStack, a compose service) is unchanged.
- The region, from `connection.s3.region` or `binding.location.region`, must be a region name (letters, digits and hyphens), because DuckDB builds the host from it.
- A custom endpoint is addressed by path: `url_style: path` is set for you when the contract gives none. `url_style: vhost` is refused unless the endpoint is an AWS host (`*.amazonaws.com`, `*.amazonaws.com.cn`), because DuckDB would connect to `<bucket>.<endpoint>`, a host the check cannot see. `url_style` is read in any letter case and passed to DuckDB in lower case.
- An Azure `account_name` must be a storage account name: 3 to 24 lower-case letters and digits.

An object-store bucket a contract names must also be in `FLUID_OBJECT_STORE_ALLOWLIST`, when the operator sets it: see [DuckDB sandbox](../advanced/duckdb-sandbox.md).

---

## Iceberg through a REST catalogue

*(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* An expose bound to `platform: local` with `format: iceberg` (or `iceberg-table`) is published to an Iceberg REST catalogue. The engine lands the rows as a Parquet file, as it does for any local expose, and a publish step then replaces the table's rows with that file in one commit. Through 0.46.0 every such binding was refused, and a binding the publish cannot handle still is: see [What is refused](#what-is-refused).

Only an expose that a build the local provider runs writes is published this way. A Spark build on `runtime: local`, a streaming sink's runner and a job that runs outside forge-cli write their own Iceberg output, as before, and `fluid apply --mode reconcile` and `--mode maintain`, which write no file, are not stopped.

### Install the extra

```bash
pip install "data-product-forge[local,iceberg]"
```

The `iceberg` extra adds PyIceberg (0.12), PyArrow and `requests`. `fluid --help` loads neither PyIceberg nor PyArrow. Without the extra, `fluid validate`, `fluid plan` and `fluid apply` refuse the binding and print the install line.

### A contract

```yaml
fluidVersion: "0.7.6"
kind: DataProduct
id: example.library_loans_v1
name: Library loans
domain: library

metadata:
  layer: Bronze
  owner:
    team: library-data

builds:
  - id: load_loans
    pattern: embedded-logic
    engine: sql
    properties:
      sql: |
        SELECT loan_id, member_id, title, borrowed_on, due_on, fee
        FROM loans_raw
      parameters:
        inputs:
          - name: loans_raw
            path: data/loans.csv
            format: csv

exposes:
  - exposeId: loans
    kind: table
    version: 1.0.0
    binding:
      platform: local
      format: iceberg
      location:
        catalog: rest
        uri: http://127.0.0.1:8281
        warehouse: library
        database: iceberg
        schema: library
        table: loans
    contract:
      schema:
        - name: loan_id
          type: integer
          required: true
        - name: member_id
          type: string
          required: true
        - name: title
          type: string
        - name: borrowed_on
          type: date
        - name: due_on
          type: date
        - name: fee
          type: double
```

The binding needs `location.uri`, `warehouse`, `database` and `table`. `location.catalog` names the kind of catalogue: `rest` (`iceberg-rest` is read as `rest`), `lakekeeper`, `polaris` or `unity`. For Nessie, use `catalog: rest` with Nessie's Iceberg REST URL. The table's columns come from `contract.schema` alone: names, types and `required`. Declare a type such as `string`, `integer`, `bigint`, `decimal(12,2)`, `double`, `boolean`, `date`, `timestamp` or `timestamptz`; a type with no safe Iceberg type is refused.

The table is `<location.database>.<location.table>`. `location.schema` is no part of its name, so this binding writes `iceberg.loans`, not `library.loans`.

### What `fluid apply` does

The catalogue is asked before any action runs, so a refusal at that point writes no file and no rows. Then:

1. The engine runs the build and lands the rows as Parquet, at `location.path` or, with no path, at `runtime/out/<exposeId>.parquet`. A path with another suffix, such as `out/loans.csv`, lands as `out/loans.parquet`.
2. The first run creates the namespace and the table from `contract.schema` and writes one `append` snapshot. Each later run writes one `overwrite` snapshot that replaces every row. Rows are placed by column name.
3. The run prints a notice, once, and a line for the table:

```text
Iceberg: interim write path through PyIceberg. fluid moves to DuckDB's native Iceberg writer once a released DuckDB can replace a table in one commit.
Published Iceberg table iceberg.loans (warehouse library): 3 rows, snapshot 7461214043516456569.
```

The notice names the writer: the publish runs through PyIceberg until a released DuckDB can replace a table in one commit, and fluid then moves to DuckDB's own Iceberg writer.

`fluid apply --dry-run` lists `iceberg_publish` as the last of the four actions and makes no call to the catalogue. `--mode create-only` refuses a table that already exists, and `--mode amend-and-build` publishes as well.

Read back with PyIceberg after two runs, the catalogue holds:

| Run | Snapshot | Rows added | Rows deleted |
| --- | --- | --- | --- |
| 1 | `append` | 3 | none |
| 2 | `overwrite` | 3 | 3 |

The table's properties and each snapshot's summary carry the run's identity, under the names the Spark runner uses:

| Key | Value |
| --- | --- |
| `fluid.product` | The contract's `id` |
| `fluid.build` | The build's `id` |
| `fluid.product-version` | The expose's `version` |
| `fluid.contract-digest` | The contract's digest, `sha256:` and 64 hex digits |
| `fluid.run-id` | The run id |

A run record under `.fluid/runs/<product id>/<build id>/runs/` names the snapshot, in `facets.iceberg_publish`:

```json
{
  "catalog_uri": "http://127.0.0.1:8281",
  "expose_id": "loans",
  "operation": "overwrite",
  "rows": 3,
  "snapshot_id": 7349388170078397449,
  "source_sha256": "d463bc7d5bff22106a7efb3d607cb31e15512a9541f7d2c23d1afa4c96ebcaff",
  "table": "iceberg.loans",
  "warehouse": "library"
}
```

### Builds that land a file through a runner

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Through 0.48.0 only the file of a SQL build reached the catalogue. A DuckDB acquisition build, a dbt build and a script build landed the Parquet file and knew nothing of the catalogue, so `fluid validate --strict`, `fluid ship` and `fluid verify --strict` passed and the table was never written. These builds now publish too, through the same writer as a SQL build: the same refusals at `validate`, `plan` and `apply`, the same pairing rule for the catalogue host, the same identity stamp on the table and the same run record.

- **Apply with `--mode amend-and-build`.** The publish follows a build that ran, so a mode that runs no build publishes nothing. After the build succeeds, `fluid apply` publishes the file the runner landed.
- **The binding must name the file.** `binding.location.path` must end in `.parquet` or `.pq`, the file the build writes. A path such as `out/loans.csv` is refused for these builds (a SQL build still rewrites its suffix).
- **A runner that lands no single file is refused by name.** A dlt, Airbyte or Meltano build writes its tables through its own destination, so a local Iceberg expose that one of them writes is refused where it used to pass unpublished. Land the table with a DuckDB acquisition build, a dbt build, a script or a SQL build instead.
- **The catalogue is asked before the build runs.** A refusal there stops the build before it writes anything.
- **The file must have changed during the run.** A build that names its `outputs` and did not write the file during that run fails instead of publishing an earlier file. An incremental DuckDB run that landed no rows leaves the table as it is, when the last publish sent that same file.
- **The file is read only from where a SQL build's output may go:** inside the contract's folder, its workspace or a folder `FLUID_DUCKDB_ALLOWED_DIRS` lists, links followed, checked before the build runs and again before the file is read.
- **The record is kept as `<build id>.publish`.** It sits beside the build's own run record, under a name that the dbt and acquisition checks, which read the newest record of a build, never read. `fluid verify` fails an expose with no recorded publish and names `--mode amend-and-build`.

A DuckDB acquisition build lands one stream, in a Parquet sink, at the binding's path. A build that reads several streams, or whose sink writes another format, is refused with the fix. For a dlt build and a path that is not Parquet, `fluid validate` says:

```text
exposes[0].binding.location.path: build 'land_loans' cannot land the file for the Iceberg table of expose 'loans'. binding.location.path does not end in .parquet or .pq, and a build runner writes the file at the path as given. Set binding.location.path to the Parquet file the build writes, ending in .parquet.
```

::: warning Known limits
A DuckDB acquisition build masks at landing, yet its local Iceberg expose is refused while a masking policy is declared. When a publish fails after the runner succeeded, the apply report attaches the runner's record, not the failed publish's. A dbt or script build reports no row count for the publish. `fluid verify` uses only a publish record that this machine signed, so a publish made on another machine does not count.
:::

### What is refused

A refusal names the expose and says what is wrong and what to change. Each of these stops `fluid validate` (exit 1), and `fluid plan` and `fluid apply` stop with `ERR_LOCAL_ICEBERG_UNSUPPORTED`, before any connection is opened. This is the error of `fluid validate` for a binding with no `location.uri`:

```text
 1. exposes[0].binding.format: the local provider cannot write format iceberg (expose 'loans'). The binding (platform local, format iceberg, catalog rest, table iceberg.loans) asks for an Iceberg table, which lives in a catalog. The local Iceberg publish writes it there only from a complete binding, and this one is not. Here the local Iceberg publish lacks what it needs: The binding has no location.uri. Set binding.location.uri to the catalogue's base URL. Or set binding.format: parquet to write a file, or land the table with a Spark build whose properties.parameters.spark.runtime is local, which writes it through the catalog.
```

Every refusal has that opening and that ending. The part after `Here the local Iceberg publish lacks what it needs:` is the reason and the fix:

| What is wrong | Reason, and fix where one is printed |
| --- | --- |
| The `iceberg` extra is not installed | `Publishing an Iceberg table needs pyiceberg and pyarrow, which is not installed.` Fix: `Install the Iceberg extra: pip install "data-product-forge[iceberg]"` |
| The catalogue kind is not a REST one | `The local writer publishes through an Iceberg REST catalogue, and catalog 'hive' is not one.` For `nessie`, the fix is ``Use `catalog: rest` with Nessie's Iceberg REST URL.`` |
| A setting is missing | `The binding has no location.uri.` The same for `location.warehouse`, `location.database` and `location.table`. |
| The expose declares no columns | `The expose declares no contract.schema columns, and the table's schema comes from them alone.` |
| A column type has no safe Iceberg type | `Column 'fee' has type 'geometry', which has no safe Iceberg type here.` |
| The table would be partitioned (`location.partitionBy` or `icebergConfig.partitionSpec`) | `binding.location.partitionBy asks for a partitioned table, and the local writer writes unpartitioned tables only.` |
| The expose declares `policy.privacy.masking` | `An expose with a masking policy is refused by the Iceberg publish. This expose declares policy.privacy.masking on member_id.` Fix: `Keep policy.privacy.masking on the expose: a build that masks at landing reads it, and without it the rows are published as they are. The Iceberg publish of a masked expose is supported only for a SQL build that writes the masking into its SQL, so declare the columns as they then land. A build that is not a SQL build cannot publish this expose.`  |
| `location.path` is a URI | `binding.location.path is a URI, and the local writer publishes a file this machine writes.` |
| A namespace or table name is not plain | `binding.location.table is not a name the writer accepts.` Fix: `Use only letters, digits and _ in binding.location.table.` |
| Two exposes name one table | `Exposes 'loans', 'loans_copy' name the same table, and each publish replaces its rows, so only the last one's would be left.` |
| A setting names a variable that looks like a credential | `binding.location.uri names CATALOG_TOKEN, which looks like a credential. The value would be sent to the catalogue and printed, and the local writer sends no credentials.` |
| The URL holds a user name or password | `The catalogue URL carries a user name or password, and the local writer sends no credentials.` What stands before the `@` is never printed. |
| The URL is not `http` or `https` | `The catalogue URL is not an http or https URL.` A URL with a query or a fragment, or one holding `${`, is refused with a reason of its own. |
| The host is a name nobody listed | `Host 'catalog.example.com' is a name the operator has not listed.` The fix prints the `export` line. |
| The host is a public address nobody listed | `Host '8.8.8.8' is public, and the operator has not listed it.` |
| The host is a link-local, unspecified or cloud metadata address | `Host '169.254.169.254' is a link-local, unspecified or cloud metadata address, where no catalogue is.` This is refused even when listed. |

These stop `fluid apply` before anything is written. Most come from the catalogue's answer, and the last one is judged before the catalogue is contacted. The error is titled `expose 'loans': Iceberg table iceberg.loans cannot be published; nothing was written`, and carries a `why`, a `fix` and a `doc` link:

| What is wrong | `why`, and `fix` where one is printed |
| --- | --- |
| The catalogue cannot be reached | `the catalogue at http://127.0.0.1:8999 cannot be reached: ConnectionError` Fix: `Check binding.location.uri and that the catalogue is running, then check the table and run apply again.` |
| The catalogue answers with a redirect | `the catalogue at http://127.0.0.1:8286 cannot be reached: it answered with a redirect, which is not followed` |
| The catalogue asks for credentials (HTTP 401 or 403) | `this catalogue needs credentials, and the local writer sends none yet` Fix: `The local writer sends no catalogue credentials. Point binding.location.uri at a catalogue that accepts requests without credentials from this machine, or land the table with a Spark build whose properties.parameters.spark.runtime is local.` |
| The table's storage is not S3 | `The table location is not s3, s3a or s3n, and the local writer writes S3 storage only.` Fix: `Use a warehouse on S3 or an S3-compatible store.` |
| The storage endpoint is not AWS or on this machine, and the catalogue sent no storage keys | `The catalogue names storage endpoint host 'storage.example.com' and sent no storage keys. This machine's AWS keys go to AWS or to a loopback endpoint only.` Fix: `Have the warehouse send vended credentials (enable STS on its storage).` |
| The table exists with another schema | `The table iceberg.loans does not match contract.schema: fee is double in the table and decimal(10, 2) in the contract.` Fix: `The local writer does not change a table's schema: change contract.schema to match, or publish to a new table.` |
| The table holds equality deletes | `The table iceberg.loans holds equality deletes, which a change-data-capture sink that applies changes writes, and the local writer cannot read or replace a table that holds them.` Fix: `Publish to another table, or compact this one (rewrite its data files) with an engine that reads equality deletes first.` |
| The existing table is partitioned | `The table iceberg.loans is partitioned, and the local writer writes unpartitioned tables only.` Fix: publish to another table, or write this one with an engine that partitions it. |
| `--mode create-only`, and the table exists | `The table iceberg.loans already exists, and the apply mode is create-only.` Fix: `Apply with a mode that may replace the table's rows.` |
| A variable would go to a host the operator has not paired it with | `DATA_DIR would go with the publish to 'catalog.example.com', which is not this machine, and the operator has not paired it with that host.` The fix prints the `export` line: see [A variable that leaves this machine](#a-variable-that-leaves-this-machine). |

These stop `fluid apply` while it publishes. The Parquet file has landed. Every case but the last commits nothing from this run, so the table keeps the snapshots it had:

| What is wrong | Message |
| --- | --- |
| The data and `contract.schema` name different columns | `The data in <file> does not match contract.schema: missing ['fee'], not declared []. Make the build's columns and contract.schema agree, name for name.` |
| A conversion would change a value | `Column 'loan_id' cannot be converted from int64 to boolean without losing data. Cast 'loan_id' in the build's SQL, or declare the type it holds.` An integer read as a timestamp or a boolean, bytes read as text and a double beyond a float's range are refused the same way, and the message names the column. |
| A required column holds nulls | `Column 'fee' is required but has 3 null values. Remove the nulls, or declare 'fee' as not required.` |
| Another writer committed first | `another writer changed the table; run apply again` |
| The catalogue does not say whether the commit landed | `the catalogue at http://127.0.0.1:8283 did not say whether the commit landed. Read the table before running apply again.` The table may or may not have changed: read it before you apply again. |

A publish that fails is recorded as failed in the run record, and `fluid apply` exits 1.

### Where the catalogue may be

The binding names the catalogue, so forge treats the address as something to check, not to trust:

- **A loopback or private address needs no host entry.** `localhost`, `127.0.0.1` and private addresses such as `10.0.0.5` pass without one. A variable is another matter: only a loopback catalogue is exempt from the pairing in [A variable that leaves this machine](#a-variable-that-leaves-this-machine).
- **Any other host name needs the operator's entry.** List it in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`, without the port, or list a parent domain. A public address needs an entry too. A link-local, unspecified or cloud metadata address never passes.
- **Set the list in the operator's environment,** a shell or CI variable, not a project `.env`.
- **A redirect is not followed,** and proxy variables such as `HTTP_PROXY` are ignored: the writer connects to the address in the binding.
- **No credential is sent to the catalogue.** A catalogue that asks for one is refused, as in the table above.
- **Of what a catalogue server sends, forge takes only storage settings.**

The files themselves go to the table's S3 location. The writer uses the storage keys the catalogue vends with the table. When it sends none, the writer uses this machine's AWS credentials, for AWS or a loopback endpoint only; any other endpoint without vended keys is refused, as in the table above.

### A variable that leaves this machine

A `{{ env.NAME }}` in the binding, or in any build of the contract, is rendered on this machine. When the catalogue is not on this machine, each such variable needs a `NAME@host` entry in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, because one build can stage a value in a file that the publishing build reads. The exception is a catalogue whose host itself comes from a variable you set in your shell, not from a project `.env`. This is the refusal for a contract whose build reads `{{ env.DATA_DIR }}/loans.csv` and whose catalogue is `http://catalog.example.com:8181`, with the host listed and `DATA_DIR` not paired:

```text
╭───── ✗ expose 'loans': Iceberg table iceberg.loans cannot be published; nothing was written ─────╮
│ why  DATA_DIR would go with the publish to 'catalog.example.com', which is not this machine, and │
│ the operator has not paired it with that host.                                                   │
│ fix  If that is meant, name it in the operator environment (a shell or CI variable, not a        │
│ project .env): export FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="DATA_DIR@catalog.example.com".     │
│ Otherwise write the value into the contract, or use a catalogue on this machine.                 │
│ doc  https://agenticstiger.github.io/forge_docs/advanced/production-troubleshooting.html         │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

### `fluid verify` and `fluid test`

Both read the landed Parquet file, not the table. `fluid verify` says so:

```text
   ℹ️  an Iceberg expose: this is the Parquet file published into the table, and the Iceberg table itself is not read
```

Each fails when the file says nothing about the table:

| State | Message |
| --- | --- |
| No publish is recorded beside the contract | `no publish of iceberg.loans is recorded beside this contract. Run fluid apply, then verify again.` (`fluid verify` only) |
| The last publish failed | `the last publish of iceberg.loans failed, so the file is not the table. Run fluid apply, then verify again.` |
| A publish record of the table that this machine did not sign for its build, newer than the last one it did sign, or with none it signed | `a publish record of iceberg.loans ... was found that this machine did not sign for its build, so it is not used; the table is not checkable from it` |
| The file's content changed after the last publish (touching it does not count) | `the file was written again after the last publish of iceberg.loans. Run fluid apply, then verify again.` |

`fluid test` reports every state but the first as a failed `Resource exists` check, with the same reason. On its `Target:` line `fluid verify` names the table, `iceberg.loans` after a failed publish, and `no table` for a binding that names none; that expose is skipped, with the refusal text above.

### What it does not do

- It sends no credential to the catalogue, so a catalogue that needs a login cannot be published to.
- It does not write to storage other than S3 or an S3-compatible store, and it does not use remote request signing.
- It does not partition a table, merge or upsert rows (each run replaces every row), or change an existing table's schema.
- It does not apply `policy.privacy.masking`, and so refuses an expose that declares it.
- A failed later build does not take back a table that an earlier build already published: with two builds, the first one's snapshot stays when the second fails.

### History

Through 0.45.0, a local binding with `format: iceberg` passed `fluid validate` and `fluid plan`, and `fluid apply` wrote a Parquet file at `location.path`, printed `Data product deployed successfully` and created no table. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* All three refused it, with `ERR_CONTRACT_ICEBERG_BINDING` from `fluid validate` and `ERR_LOCAL_ICEBERG_UNSUPPORTED` from `fluid plan` and `fluid apply`. The two ways out then were `binding.format: parquet`, which writes the file, or a Spark build on `runtime: local`, which writes the table through a catalogue: see [Running a build on this machine](../advanced/spark-iceberg-aws.md#running-a-build-on-this-machine). Both still work. The outputs on this page came from forge-cli `main`, on a one-build product named as above, against a local REST catalogue and an S3-compatible server.

---

## Masked columns the local apply writes

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* The local provider writes an expose as its data holds it: a SQL build's output (`pattern: embedded-logic` with `engine: sql` or `duckdb`, or a multi-stage build) as the SQL returns it, and an input table copied to an expose that has its name as the table has it. A `policy.privacy.masking` rule on such an expose is met only when the data already has the shape the strategy produces. The default `fluid apply` does not apply the masking itself. It checks the shape of each masked column, and cannot tell how a value was made.

For each expose with masking, the default `fluid apply`:

- writes the file, at the path the plan writes it, to the sibling file DuckDB's own overwrite uses;
- checks every masked column against the shape its strategy produces: `hash` and `tokenize` hexadecimal, `encrypt` the `aesgcm:v1:` form, `mask` the starred form (the shape `fluid verify` checks);
- puts the masked files in place only when every non-null value of every one of them has its shape. Otherwise it puts none of them in place, writes no preview, leaves every target as it was, and refuses with `local_masking_unapplied`, naming the expose, the column, the strategy and a count, never a value;
- takes a preview from the checked file;
- writes only the columns the expose's schema declares (see the second refusal below).

`LocalProvider.apply`, called with a contract as the plan or with planned actions, checks the same files.

A treated column passes. With a `mask` rule on `email`, this SQL in the build:

```sql
SELECT member_id, repeat('*', length(email) - 4) || right(email, 4) AS email FROM members_raw
```

writes a file whose emails the check accepts, and the apply exits `0`:

```text
member_id,email
1,*************.org
2,**********.org
3,**********.org
```

For a `hash` rule, `sha256(CAST(email AS VARCHAR)) AS email` passes and the plain column is refused with `3 of 3 non-null value(s) of column email (hash) do not have its shape`. The check reads only that each value has the shape of a hash (64 lowercase hexadecimal characters); for the form the strategy documents, see [Masking](../concepts/governance-policy.md).

### Three refusals

A masked column whose written values do not have the shape (exit `1`, nothing put in place):

```text
╭─── ✗ expose 'members': 3 of 3 non-null value(s) of column email (mask) do not have its shape ────╮
│ why  The default local apply does not apply policy.privacy.masking to what it writes: it checks  │
│ each masked column against the shape its strategy produces (email: '*' in place of every         │
│ character but the last 4) before any masked file is put in place, and puts none of them in place │
│ when a value does not have it.                                                                   │
│ fix  Treat the column in the build's SQL so that its values have that shape, or land the expose  │
│ with an acquisition build on DuckDB, which masks at landing (fluid apply --mode                  │
│ amend-and-build).                                                                                │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
CLI typed user error
```

The text output prints the first line as the title of the panel and does not print the code `local_masking_unapplied`. No value of a record is printed. Replaying the plan with `fluid apply plan.json --yes` gives the same refusal. A target that an earlier run left stays as it was, byte for byte. The refused apply may leave an empty `runtime/out/` folder; no file is in it.

An expose with masking that writes a column its schema does not declare (`SELECT ..., *`, or `email AS contact`), since the apply checks each masked column by its name and a column the schema does not declare could hold the values the rule is meant to treat:

```text
╭─ ✗ local_masking_unapplied ─╮
│ expose 'members' writes column(s) contact its schema does not declare; an expose with masking writes only its declared columns.
│ why  The default local apply checks each masked column by its name, so a column the schema does not declare could hold the values the rule is meant to treat. It puts no masked file in place when one is written.
│ fix  Select only the declared columns in the build's SQL, or declare the column.
```

A `scale`, `shift`, `permute` or `k_anonymity` rule leaves no value shape to check, so `fluid validate` (an error), `fluid plan` and `fluid apply` refuse it on such an expose, with no output file written:

```text
❌ local_masking_unapplied  [ERR_LOCAL_MASKING_UNAPPLIED]
  error: expose 'members': the local apply cannot check policy.privacy.masking (email (scale)). The local provider writes the expose as its data holds it, ... cannot show it was applied.
  hint: Land the expose with an acquisition build on DuckDB, which masks at landing (fluid apply --mode amend-and-build), or remove the rule.
```

Any other strategy is a note in `fluid validate` (which `--strict` does not count) and `fluid plan`, saying what the apply will check: see [Masking that nothing applies](../cli/validate.md#masking-that-nothing-applies).

### What does not change

An acquisition build on DuckDB, which masks at landing, `--mode amend-and-build` and exposes on another platform behave as before. A SQL landing path that refuses masking (`MaskingNotAppliedError`) keeps its code, and its fix now names an acquisition build on DuckDB, the default `fluid apply`, which checks the masked columns of what it writes, or removing the rule.

---

## What a run leaves behind

```text
my-product/
├── contract.fluid.yaml
├── data/customers.csv
├── .fluid/run-id.txt
└── runtime/
    ├── apply_report.html          # the execution report
    └── out/
        ├── customers.parquet      # the expose's output
        ├── local_apply_log.jsonl  # one line per action
        └── preview_<n>.csv        # a preview of the build's result
```

`runtime/out/local_apply_log.jsonl` records each action's status, the files it wrote and its row count:

```json
{"i": 0, "status": "ok", "op": "load_data", "table": "customers_raw", "path": "data/customers.csv", "rows": 3, "format": "csv"}
{"i": 1, "status": "ok", "op": "sql", "written": ["runtime/out/preview_1.csv"], "rows": 2, "inputs": [{"table": "customers_raw", "path": "data/customers.csv", "format": "csv", "options": {}}]}
{"i": 2, "status": "ok", "op": "materialize", "dst": ".../runtime/out/customers.parquet", "source_table": "result_build_customers", "format": "parquet"}
```

A resolved `consumes[]` upstream is logged there with its `productId`, `exposeId` and `uri`. Error text in the log, the build output and retry log lines has the value of every credential-named `{{ env.X }}` the build uses redacted.

Each apply runs in a temporary DuckDB session, so no database file outlives the run. The durable result is the file at each expose's `location.path`. Add `runtime/` and `.fluid/` to `.gitignore`.

### Querying the output

```python
import duckdb

duckdb.sql("SELECT * FROM 'runtime/out/customers.parquet' WHERE amount > 100").show()
```

```bash
duckdb -c "SELECT * FROM 'runtime/out/customers.parquet' LIMIT 10"
```

---

## What `fluid verify` checks on a local file

For a local output, `fluid verify` checks column names and the shape of masked columns, and reports the row count without judging it. Data types, constraints and location are not checked. A missing or unreadable file is an error and fails the run.

*(since 0.56.0)* `fluid test` judges a `required` column of a local file by its data. A required column without a null is no finding, and one with nulls is an error that names the column and how many. Fill the column in the build, or declare it with `required: false`.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* The quickstart (`fluid init --quickstart`) passes `fluid verify --strict` as generated: its `high_value_customers` expose declares the four columns (`country`, `industry`, `rfm_score`, `engagement_level`) that the stage filling it already wrote. A test runs `validate`, `apply` and `verify --strict` on every bundled template and on the quickstart.

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* The shape of a masked column is the one the default `fluid apply` checks before it puts the file in place, so a file the apply wrote passes this check. It is a shape: `fluid verify` cannot tell how a value was made. See [Masked columns the local apply writes](#masked-columns-the-local-apply-writes).

*(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* For an expose published to an Iceberg REST catalogue it reads the Parquet file that was published, not the table, and fails when the last publish failed or sent another file: see [`fluid verify` and `fluid test`](#fluid-verify-and-fluid-test).

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* *(since 0.54.0)* `fluid test`, `fluid contract-validation` and `fluid diff` hold to the same folders as `fluid verify`. An output the contract declares is read only where the local provider may write it: the contract's directory (unless that is a home or temp directory or `/`), its workspace with the roots `FLUID_UPSTREAM_CONTRACTS` names, and `FLUID_DUCKDB_ALLOWED_DIRS`. A path that is not inside those folders is an error, and it reads the same whether the file exists or not:

```text
   ❌ Error: The contract declares '/work/exports/loans.parquet', which resolves outside the directories it may read and write (/work/library-loans). The operator can allow a directory with FLUID_DUCKDB_ALLOWED_DIRS.
```

An `s3://` output is read from the store: see [Local files](../cli/verify.md#local-files). For an output on an object store (an `s3://` path), the line about what is not checked says so: `Data types, constraints: not checked (column names, row count and masked-value shapes of the object read through the store only)`. For a local file it still reads `Data types, constraints, location: not checked for local files (column names, row count and masked-value shapes only)`.

::: warning Masking on a local embedded-SQL build
*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* The default `fluid apply` does not apply `policy.privacy.masking` to what an embedded-SQL build writes. It checks the shape of each masked column and refuses, before any masked file is put in place, when a value does not have the shape of its strategy: see [Masked columns the local apply writes](#masked-columns-the-local-apply-writes). `fluid verify` checks the shape of the file that landed and reports a column that does not have it as CRITICAL (`masked column(s) did not land treated`), and only `fluid verify --strict` exits 1. An acquisition build on DuckDB applies the masking at landing; see [source-aligned acquisition](../advanced/source-aligned-acquisition.md).
:::

---

## Use in CI

```yaml
# .github/workflows/test.yml
- name: Build and check the product
  working-directory: my-product
  run: |
    pip install "data-product-forge[local]"
    fluid validate contract.fluid.yaml
    fluid apply contract.fluid.yaml --yes
    fluid verify contract.fluid.yaml --strict
```

---

## Cloud Migration

To move an expose to a cloud, change its `binding`: the `platform`, and the `format` and `location` that go with it. The rest of the contract stays.

```yaml
exposes:
  - exposeId: customers
    kind: table
    binding:
      platform: gcp                 # was: local
      format: bigquery_table        # was: parquet
      location:                     # was: path
        project: my-project-id
        dataset: analytics
        table: customers
        region: europe-west3
```

Changing only `platform` is not enough. `fluid validate` then warns: `platform=gcp resolves to no GCP resource ... fluid generate iac and fluid apply would emit nothing for this port`. Rows reach BigQuery when the build runs with `--mode amend-and-build`; see [Loading data](./gcp.md#loading-data). The [switch-clouds recipe](../recipes/switch-clouds.md) shows the full diff, and [per-environment overlays](../recipes/per-environment-overlays.md) keep `local` and cloud bindings side by side.

::: warning `--provider` does not retarget a contract *(since 0.15.0)*
`fluid apply contract.yaml --provider gcp` on a `platform: local` contract is rejected before anything is written, on both `fluid apply` and `fluid generate iac`. The flag disambiguates a contract that spans clouds or declares none; retargeting is done by editing `binding`.
:::

*(since 0.56.0)* One contract cannot have a cloud expose beside a `local` one: outside the two build modes (`amend-and-build`, `replace-and-build`), `fluid plan` and `fluid apply` refuse it with `apply_mixed_providers`, name the exposes on each side and say how to apply each part. Through 0.55.0 the local provider could write a BigQuery, Glue or Snowflake table as a file on your machine and exit 0. Apply the cloud part with `--provider <cloud>` and move the local exposes to a contract of their own. A `data_profile` expose can stay.

---

## Next Steps

- [Local Walkthrough](../walkthrough/local.md): a complete tutorial
- [GCP Provider](./gcp.md): the same contract on BigQuery
- [`fluid apply`](../cli/apply.md): modes and what a build reads
- [DuckDB sandbox](../advanced/duckdb-sandbox.md)
