# `fluid import`

Convert existing tooling into FLUID contracts. Two modes: scan an existing dbt / Terraform / SQL directory, or import a foreign tool project (Meltano, Airbyte, dlt, Singer, dbt). *(since 0.37.0)* The same command proposes products from PySpark jobs and Airflow DAGs. *(since 0.31.0, [forge-cli #939](https://github.com/Agenticstiger/forge-cli/pull/939))* A schema registry subject can seed a contract too.

## Syntax

```bash
fluid import [<engine> <source>] [options]
```

## Mode 1 — directory scan

```bash
fluid import
fluid import --dir ./legacy-dbt
fluid import --provider snowflake
fluid import --yes
```

| Option | Description |
| --- | --- |
| `--provider` | Provider for the generated contracts. The value must be a registered provider; `azure` is rejected as `Unknown provider 'azure'` in 0.18.1. `gcp` logs `Provider 'gcp' requires --project to be specified` unless the global `--project` or `FLUID_PROJECT` is set. |
| `--dir`, `-C` | Directory to scan |
| `--yes`, `-y` | Skip the confirmation prompt |
| `--force` | *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* Overwrite a contract file that holds something else (see [Writing files](#writing-files)). |

This is the promoted migration path for existing Terraform or SQL projects. A dbt project that has a `target/manifest.json` is routed to the [dbt manifest importer](#importing-a-dbt-project) automatically.

## Mode 2 — foreign tool importer

Convert an existing tool project into a FLUID contract. The ingestion importers (Meltano, Airbyte, dlt, Singer) write one Bronze acquisition contract each. The dbt importer writes one contract per dbt project by default.

```bash
fluid import meltano <project-dir>                        # Meltano project (meltano.yml)
fluid import airbyte <workspace-id> --server-url https://airbyte.example.com
fluid import dlt <pipeline-name-or-dir>                   # dlt pipeline (state.json)
fluid import singer <tap-config.json>[:<target-config.json>]
fluid import dbt <project-dir|manifest>                   # dbt project (target/manifest.json)
fluid import schema-registry <subject> --registry confluent --url https://sr.example.com
fluid import pyspark <jobs-dir> [--dags <dags-dir>]       # PySpark jobs (since 0.37.0)
fluid import airflow <dags-dir>                           # Airflow DAG files (since 0.37.0)
```

| Option | Description |
| --- | --- |
| `<engine> <source>` | Importer mode + source identifier |
| `--server-url URL` | Airbyte API base URL, for `fluid import airbyte`. There is no default. Falls back to `FLUID_IMPORT_AIRBYTE_URL`. |
| `--out PATH` | Output contract path (default: one `contract.<id>.fluid.yaml` in the current directory); with `--split-by` producing multiple products, `--out` is the output **directory**. *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* With a directory that exists, a single contract is written into it. |
| `--split-by {project\|folder\|group\|table\|job\|dag\|task}` | Product boundary. dbt: `project` (the default), `folder` or `group`, as described [below](#splitting-one-project-into-multiple-products-split-by-since-0-13-1). *(since `0.13.1`)* `pyspark` and `airflow`: see [the PySpark and Airflow section](#importing-pyspark-jobs-and-airflow-dags). There is no default in the parser: each importer picks its own. |
| `--dags DIR` | *(since 0.37.0)* `fluid import pyspark` only: the DAGs directory, so each task is joined to the script it submits. |
| `--conventions FILE` | *(since 0.37.0)* `fluid import pyspark` and `airflow`: your layout as data. See [the conventions file](../advanced/importing-existing-pipelines.md#the-conventions-file). |
| `--registry {confluent\|glue}`, `--url`, `--registry-name`, `--version` | `fluid import schema-registry`, and, *(since 0.37.0)* `fluid import pyspark` with `--registry`: read a written topic's columns from a registry (see [below](#importing-pyspark-jobs-and-airflow-dags)). |
| `--dry-run` | *(since 0.37.0)* For every importer: print the proposal and the report, and write nothing. |
| `--force` | Overwrite a file that already exists and differs from what the import writes. `pyspark` and `airflow` have needed it since 0.37.0. *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* Every importer needs it, plugins included (see [Writing files](#writing-files)). |
| `--provider NAME` | Infrastructure provider for generated contracts. Default `local`. Same rules as in Mode 1. |
| `--yes`, `-y` | Skip the confirmation prompt |

What each importer reads and writes:

| Importer | Reads | Emits |
|---|---|---|
| `meltano` | `plugins.extractors` in `meltano.yml`, and `plugins.loaders` for the report | One `engine: meltano` contract, from the first extractor only. Streams come from the extractor's `select` entries. |
| `airbyte` | The first source in a workspace, over the Airbyte REST API | One `engine: airbyte` contract, from the first source. `streams` is empty. |
| `dlt` | `state.json` in the pipeline directory | One `engine: dlt` contract. Streams are the schema names in `state.json`. A bare name resolves to `$DLT_DATA_DIR/pipelines/<name>` (default `~/.dlt/pipelines/<name>`); a path containing `/` is used as given. |
| `singer` | A tap config JSON, and optionally a target config after a colon | One `engine: meltano` contract (Meltano runs Singer taps). The tap kind comes from the file name (`tap-postgres.json` gives `postgres`). |
| `dbt` | `target/manifest.json` (+ optional `catalog.json`) | One contract per project by default; `--split-by folder`/`group` splits along product boundaries — see below |
| `pyspark` | *(since 0.37.0)* PySpark job files under `<jobs-dir>`, and DAG files under `--dags` | One product per output table or topic. See [below](#importing-pyspark-jobs-and-airflow-dags). |
| `airflow` | *(since 0.37.0)* DAG files under `<dags-dir>`, and the scripts they submit through `script_roots` | One product per output table or topic. |

The ingestion importers set `mode: full_refresh` and `fluidVersion: 0.7.7`, and use `owner.team: imported` as a placeholder. The dbt importer writes the same version and the same placeholder. *(since 0.58.0)* These are the versions of a new file. An import over a contract that is there [keeps its version](#the-version-of-a-contract-that-is-there).

*(since 0.56.0, [forge-cli #1559](https://github.com/Agenticstiger/forge-cli/pull/1559))* A dlt, Meltano or Airbyte build no longer reports success when its rows went to a local store instead of where its expose is bound: it fails before it reads a row, and says what to set. This applies to an expose that is not on this machine, for example one you import with `--provider` other than `local`. See the [upgrade notes](../upgrading.md) for the cases.

### Importing a schema registry subject

*(since 0.31.0, [forge-cli #939](https://github.com/Agenticstiger/forge-cli/pull/939))* `fluid import schema-registry` reads one subject from a schema registry and writes a consumer contract: a `0.7.7` contract with one build whose `properties.stream` (topic, format, schema and registry) comes from the subject. [Schema registry](../advanced/schema-registry.md) says what the contract does with it.

```bash
fluid import schema-registry <subject> --registry confluent --url https://sr.example.com [--version N]
fluid import schema-registry <subject> --registry glue [--registry-name NAME] [--version N]
```

| Option | Description |
| --- | --- |
| `<subject>` | The subject. On Glue, the schema's name. |
| `--registry {confluent\|glue}` | Required: the registry kind. |
| `--url URL` | The Confluent registry's https URL. Required with `--registry confluent`, and refused with `glue`. |
| `--registry-name NAME` | The Glue registry's name. Default: Glue's default registry. Refused with `confluent`. |
| `--version N` | The subject version to read. Default: the latest. |
| `--out PATH` | Output contract path. Default `contract.<id>.fluid.yaml` in the current directory. |
| `--yes`, `-y` | Skip the confirmation prompt |

The registry options are refused with any other tool, and with the directory scan.

**What it does.** It reads the subject and sends no credential: a registry that needs one has to be read another way. The egress rules run before any request: a link-local host is always refused, and a public host is read only when the operator lists it in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST` (see [Schema registry](../advanced/schema-registry.md#operator-settings)). A loopback registry needs no entry. The topic is the subject without a `-value` suffix. The contract's registry block names the version that was read, for a latest read too, so it records what it was seeded from. It writes the contract only when `fluid validate` and `fluid plan` would accept it: the contract is validated in process before anything is written, and the columns go through the same parse `fluid plan` uses.

Captured on 0.31.0 against a Confluent-compatible registry on loopback, for the subject `commerce.orders-value` (Avro, version 3):

```text
📥 Importing schema-registry configuration from commerce.orders-value…
✓ Wrote imported.fluid.yaml

  Mapped 1:1 (2):
    • topic commerce.orders
    • schema version 3 read (3 columns, format avro-confluent)

  Used defaults (1):
    • exposes[0] binds platform: other (no sink chosen); builds[0] sets no engine

  Notes:
    – Choose the engine and the sink, replace `properties.sql`, then run `fluid validate`.
```

The file it wrote has this build:

```yaml
builds:
- id: consume-commerce-orders
  pattern: embedded-logic
  outputs:
  - commerce_orders
  properties:
    sql: '-- TODO: transform the stream into the output'
    stream:
      kind: kafka
      topic: commerce.orders
      format: avro-confluent
      schema:
      - name: order_id
        type: string
        required: true
      - name: amount
        type: decimal(18,2)
        required: true
      - name: note
        type: string
        required: false
      registry:
        kind: confluent
        url: http://127.0.0.1:18081
        version: 3
```

The contract validates, with two warnings: its description and its `properties.sql` carry a `TODO`, so `fluid validate --strict` fails until you choose the engine and the sink and replace the placeholder. The expose binds `platform: other`.

**Refusals.** Each names the subject and the version, and nothing is written:

- a subject that gives no valid Kafka topic;
- field names that are not identifiers;
- a subject with no fields;
- a schema with no FLUID column type;
- a Protobuf subject, because `0.7.7` has no consumed Protobuf stream format.

Without `--registry`, `fluid import schema-registry` stops with `` `fluid import schema-registry` requires --registry ``, and `--registry confluent` without `--url` with `--registry confluent requires --url`. A subject that does not exist stops with `could not read subject '<subject>' (latest) from the confluent registry`, and `HTTP 404 (40401): Subject not found`.

**The Glue region.** A Glue read takes the environment's region in the AWS SDK's order: `AWS_REGION`, then `AWS_DEFAULT_REGION`, then the profile. boto3 1.x reads only `AWS_DEFAULT_REGION`, so forge applies the order itself. A not-found names the region it read in, which is the first thing to check.

### Airbyte needs a server URL

`fluid import airbyte` reads the workspace over the Airbyte REST API, and since 0.16.0 it has no default endpoint. Without `--server-url` or `FLUID_IMPORT_AIRBYTE_URL` it stops before opening a connection:

```bash
fluid import airbyte ws-123
```

```text
✗ `fluid import airbyte` has no Airbyte server URL
  why  Importing a workspace reads it over the Airbyte REST API, and no base URL was supplied on the command line, in the environment, or by the calling code. There is no default to fall back on.
  fix  Pass `--server-url https://airbyte.example.com`, or set FLUID_IMPORT_AIRBYTE_URL in the environment.
```

```bash
fluid import airbyte ws-123 --server-url https://airbyte.example.com
# or
export FLUID_IMPORT_AIRBYTE_URL=https://airbyte.example.com
fluid import airbyte ws-123
```

The option wins over the variable. The importer sends no `Authorization` header, and 0.18.1 has no flag or environment variable that sets one, so it can read only a server that answers unauthenticated requests. An unreachable server fails with the connection error, for example `[Errno 61] Connection refused`.

### Secrets stay out of the contract

*(since 0.59.0)* The `meltano`, `airbyte` and `singer` importers write a password as a `secretRef`:

```yaml
connection:
  host: db.internal
  user: reader
  secretRef: env://PASSWORD
```

For a host other than this machine, `fluid validate` then fails until you allow that secret to be sent to that host. The import prints the line to set:

```text
  Used defaults (2):
    • source.connection.password is kept out of the contract: source.connection.secretRef reads PASSWORD. Set PASSWORD, and allow it to be sent to the connection's host, where fluid validate and fluid apply run (add to the list if the variable is set already):
    • export FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="PASSWORD@db.internal"
```

Set both variables where `fluid validate` and `fluid apply` run. See [the upgrade notes](../upgrading.md#changes-in-0-59-0) for the message and for how to stay on 0.7.6.

The other connection keys whose name contains `token`, `password`, `secret`, `key` or `credential` become `{{ env.<KEY_UPPERCASED> }}`.

In a contract, `{{ env.NAME }}` is the form the loader substitutes; a literal `${NAME}` would stay a literal string. Export the variable before `fluid apply`. Review the file anyway: the match is on the key name, so a secret under a key named something else is copied as written. The `dlt` importer writes an empty `connection`, and the `dbt` importer carries no connection. [`fluid init --discover`](./init.md#discover-—-introspect-a-source-into-a-bronze-contract) does not write a password either: the contract references it with a `secretRef`.

*(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* `fluid import dbt` leaves out a table or column whose name holds a `{{ ... }}` placeholder, and names it, as `fluid init --discover` and `fluid forge data-model from-ddl` and `from-source` do. In the names and texts that any `fluid import <tool>` takes from a source, importer plugins included, the braces are written apart, so nothing fills them in. SQL, connection settings and task arguments keep theirs, but for a `{{ env.NAME }}` in the SQL of a dbt metric.

*(since 0.56.0)* Nested settings are replaced too: a setting in a block, an entry of a list and the password of a URL become `{{ env.NAME }}`, named after the setting's path (`tunnel.password` is `TUNNEL_PASSWORD`). The import says which variables to set, and where `fluid apply` fills no credential in, such as inside a URL: give that one a setting of its own. A value under a key that says nothing of a credential, in no known form, stays, so read the settings before you commit the contract. A first-level setting whose name holds `auth` becomes a variable too; put the value back if it is no secret. A key that can itself be a credential gets a neutral name such as `entry_1`. `fluid import airbyte` writes the server's URL without sign-in or parameters. Keys that name a column, such as `primary_key`, keep their value when it reads as a column name.

A contract imported before is not changed: look through its `source.connection` and replace a credential that was committed.

*(since 0.57.0)* `fluid import meltano`, `singer`, `airbyte` and `dlt` write a valid contract whatever the names in the source are. A space or a letter such as `ü` in a name becomes `_` in the contract's id, and a missing or numeric name no longer stops the import.

### Example — migrating from Meltano

```bash
fluid import meltano proj --provider local --yes
```

```text
📥 Importing meltano configuration from proj…
✓ Wrote contract.bronze.dev_postgres.fluid.yaml

  Mapped 1:1 (2):
    • extractor.tap-postgres
    • loader.target-jsonl
```

```bash
fluid validate contract.bronze.dev_postgres.fluid.yaml
```

```text
✅ Valid FLUID contract (schema v0.7.7)
```

The file name and id come from the project's `default_environment` and the tap (`dev` and `tap-postgres` give `bronze.dev_postgres`). Run [`fluid apply`](./apply.md) once the connection values resolve. See [Source-Aligned Acquisition](/forge_docs/advanced/source-aligned-acquisition.html) for engine-specific properties.

## Importing a dbt project

*(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* A contract that `fluid import dbt` writes from a Snowflake project keeps the project's semantics, which become a semantic view. *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* Semantics that say more than a Snowflake semantic view holds (a `nonAdditiveDimension`, a column the schema does not declare, a metric over an earlier period of another) leave the contract valid: that table gets no view, and `fluid validate` prints one note that names the table and the first field. See [Which tables get no semantic view](../providers/snowflake.md#which-tables-get-no-semantic-view).

*(since `0.12.0`)* `fluid import dbt` performs a **faithful brownfield conversion** of a real
dbt project by reading `target/manifest.json` — the artifact `dbt parse` produces without any
warehouse access. The parse is stdlib-only (no dbt-core dependency) and emits **one DataProduct
contract per dbt project** by default — see [`--split-by`](#splitting-one-project-into-multiple-products-split-by-since-0-13-1)
for multi-product splits.

```bash
cd my-dbt-project
dbt parse                                  # refresh target/manifest.json (no warehouse needed)
fluid import dbt . --provider snowflake    # or point at the manifest file directly
fluid validate contract.*.fluid.yaml
```

::: tip Run `dbt parse` first
*(from 0.55.0, [forge-cli #1521](https://github.com/Agenticstiger/forge-cli/pull/1521))* `fluid import --dir` on a dbt project with no `target/manifest.json` writes nothing and exits `1`; before, it wrote a contract that `fluid validate` refuses and exited `0`. Run `dbt parse` first. With `--provider databricks` on Terraform or SQL files it exits `1` too: a Databricks table needs a catalog, a schema and columns, which those files do not give.

The importer reads `target/manifest.json`, so make sure it is fresh — a stale manifest imports
the project as it was when last parsed. `dbt parse` needs no warehouse connection. If
`target/catalog.json` exists (from `dbt docs generate`), it is used as an overlay for
warehouse-accurate column types.
:::

What the importer recovers:

| dbt artifact | FLUID contract |
|---|---|
| Models / seeds / snapshots + `depends_on` | One expose each (no model cap); the `ref()`-derived DAG recorded per expose and as `builds[].transformations` |
| Generic tests (`not_null`, `unique`, `accepted_values`, …) | `dq.rules[]` via the same shared test mapping the dbt generators use; `relationships` / range tests become column `validationRules` (FK + bounds) |
| Sources (+ source freshness) | `consumes[]`, freshness mapped to `qosExpectations.freshnessMax` |
| `config.materialized` | Expose kind + build materialization hints; adapter-aware binding (snowflake / bigquery / redshift / databricks / duckdb) |
| Folder layout (`staging` / `intermediate` / `marts`) | `metadata.layer` + `metadata.productType` (staging→Bronze/SDP, marts→Gold/CDP) |
| `catalog.json` / schema.yml `data_type` | Column types (catalog overlay wins; schema.yml is the fallback) |

Primary keys are inferred with the same precedence dbt itself uses
(`ModelNode.infer_primary_key`); foreign keys are recovered from `relationships` tests.

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* Each version of a versioned model becomes its own expose, named `<name>_v<version>`: a model `customers` with versions 1 and 2 gives `customers_v1` and `customers_v2`. The versions share one name, so through 0.45.0 the importer wrote an expose `customers` twice, and the repeat is now an error at [`fluid validate`](./validate.md#a-repeated-build-or-expose-id).

*(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* When the manifest's adapter is `databricks`, the build the importer writes for each product that has exposes also sets `execution.runtime.platform: local`, and the import report says so under Notes (with `--split-by`, each line starts with the product's id in brackets):

```text
    • builds[0].execution.runtime.platform is local: dbt runs on this machine, with the project's own profile; set it to databricks to run the build as a Databricks job
```

A dbt build that writes a Databricks table has to set the field, or `fluid validate` refuses it (see [Setting where a dbt build runs](../providers/databricks.md#setting-where-a-dbt-build-runs)). To run the build as a Databricks job, set the field to `databricks` and set the build's `repository` to the dbt project, which the importer does not write. A manifest for any other adapter gets no `execution` block.

### Splitting one project into multiple products (`--split-by`, since `0.13.1`)

By default (`--split-by project`) the importer emits one contract for the whole project —
byte-stable with earlier releases. Two more boundaries split a monolithic dbt project along
data-product lines:

| Boundary | One DataProduct per… |
|---|---|
| `project` (default) | dbt project — the single-contract output above, unchanged |
| `folder` | top-level `models/` subfolder (models outside any subfolder land in a reported `root` product) |
| `group` | dbt group — the dbt-mesh-native boundary; ungrouped models land in a reported `ungrouped` product, and a fully groupless manifest fails loudly suggesting `folder` mode |

Cross-split `ref()`s are rewritten to cross-product `consumes[]` against the sibling product,
so the inter-product DAG survives the split. With multiple products, `--out` names the output
**directory**:

```bash
fluid import dbt . --split-by folder --out ./products/
```

**Requirements:** manifest schema **v9 or newer** (dbt-core 1.5, May 2023); the primary target
is v12 (dbt 1.8+). Older manifests are rejected with a clear error. dbt >= 1.10 manifests
(with `arguments:`-nested test params) are supported since `0.13.1` alongside the legacy
flat-kwargs shape.

Like all importers, the command prints an **import report** alongside the written contract —
what mapped 1:1, where defaults were used, and what is unsupported and must be re-authored.
After importing, [`fluid generate transformation`](./generate.md) can regenerate a dbt project
from the contract — test mappings are shared, so the round-trip stays symmetric.

*(from 0.55.0, [forge-cli #1505](https://github.com/Agenticstiger/forge-cli/pull/1505))* A partial dbt test, or one with severity `warn`, is no longer read as a rule that fails on every row, so a contract imported again can hold fewer required columns, keys and rules. The import report lists each partial test.

*(since 0.56.0, [forge-cli #1576](https://github.com/Agenticstiger/forge-cli/pull/1576))* The import leaves out a metric that has an `offset_window`, `offset_to_grain`, `filter` or alias on one of its inputs, which was dropped before and changed the meaning. The report names each such metric, the reason, and each metric that reads one of them. It also notes `join_to_timespine`, `fill_nulls_with` and `time_granularity`. Import the project again when its metrics use an offset, a filter or an alias on an input, and run [`fluid generate dbt-tests`](./generate.md) again for a contract with a primary key of several columns: it is now tested as one key.

## Importing PySpark jobs and Airflow DAGs

*(since 0.37.0)* `fluid import pyspark` and `fluid import airflow` propose contracts from code that already runs. The files are parsed and never run, and Airflow is never loaded. The [guide](../advanced/importing-existing-pipelines.md) says what is read, how products are proposed, and what the conventions file holds.

```bash
fluid import pyspark ./jobs --dags ./dags --dry-run
fluid import pyspark ./jobs --dags ./dags --conventions conventions.yaml --split-by job --out ./products/
fluid import airflow ./dags --conventions conventions.yaml
fluid import pyspark ./jobs --registry confluent --url https://sr.example.com --dry-run
```

| Option | Description |
| --- | --- |
| `<jobs-dir>` | `fluid import pyspark`: the directory of PySpark job files. |
| `<dags-dir>` | `fluid import airflow`: the directory of DAG files. `--dags` and `--version` are not accepted here. |
| `--dags DIR` | `fluid import pyspark`: join each DAG task to the script it submits. This adds the schedule, owner, tasks and dependencies to the build. Without it, the DAG facts are not read by `pyspark`. |
| `--conventions FILE` | Your layout as data: script and data prefixes, helper functions, environments, owners, layers, what to ignore, the product id rule. Read strictly, and no code in it runs. See [the conventions file](../advanced/importing-existing-pipelines.md#the-conventions-file). |
| `--split-by {table\|job\|dag\|task\|folder\|project}` | One product per output table or topic (`table`, the default), per job file (`job`), per Airflow DAG (`dag`), per DAG task (`task`: the outputs of every job one task runs, a driver's job list included, with the id `<domain>.<dag>.<task>`, and a job no task runs is a product of its own), per top-level folder (`folder`), or one for everything (`project`). `group` is a dbt boundary and is refused here. `task` *(since 0.37.0)*. |
| `--registry {confluent\|glue}` | `fluid import pyspark`: read the columns of a written topic through the schema-registry importer. Only when asked. `confluent` needs `--url`, and `glue` takes `--registry-name`. |
| `--out PATH` | The output file for one product, or the output directory for several. |
| `--dry-run` | Print the proposal and the report, and write nothing. |
| `--force` | Replace an existing file that differs from what the import would write. Refused with `--check`. |
| `--check` | *(since 0.39.0, [forge-cli #1067](https://github.com/Agenticstiger/forge-cli/pull/1067))* `fluid import airflow` and `fluid import pyspark` only. A drift gate: read the code again, compare it with the contracts written where this import would write them, and write nothing. Exit `0` they match, `1` drift, `2` it cannot decide. See [Checking for drift](#checking-for-drift-in-ci). |
| `--strict` | With `--check`: a job that is gone from the code, and a link to a DAG, a task or a read that the import no longer finds, are drift too. Otherwise they are warnings. |
| `--format {text\|json\|github}` | With `--check`: how the report is printed. Default `text`. `github` writes workflow annotations. |
| `--out-report PATH` | With `--check`: also write the report to `PATH`, the one file `--check` writes. |

Every proposal is checked against the schema before anything is written. A schema error stops the import. [`fluid validate`](./validate.md)'s contract rules also run on it: what they find that no code can give (the columns, a Databricks schema, a Snowflake warehouse) is listed in the report and the contract is still written.

After the import, run [`fluid validate`](./validate.md) on the files. Complete the entries under **Used defaults** in the report, then run again.

### Writing files

All importers follow these rules *(since 0.37.0)*:

- An output path is looked at without following links. A symbolic link, a directory or a device at an output path is refused with or without `--force`, and nothing is written. A write is all-or-nothing.
- A file is written whole to a temporary file next to it, then renamed over the target. A file it replaces keeps its permission bits. A new file gets what the umask allows.
- `--out` naming an existing file is refused when several products are written. With several products, `--out` is a directory.
- `--split-by table`, `job`, `dag` and `task` are refused for `dbt`, `meltano`, `airbyte`, `dlt`, `singer`, `schema-registry` and the legacy scan.

*(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* No import writes over a file that holds something else: `meltano`, `airbyte`, `dlt`, `singer`, `dbt`, `schema-registry`, `pyspark`, `airflow`, importer plugins and the directory scan stop, exit `1`, name the file and write nothing. `--force` overwrites and prints `Replaced`. A file that already holds what the import would write stops nothing and prints `Unchanged`. An existing file is compared only as far as it could equal the proposal, so a different line-ending style still counts as unchanged. A pipeline that imports into the same file again and again needs `--force`, or it stops as soon as the source has changed. Through 0.55.0 only `pyspark`, `airflow` and plugins that asked for it were guarded.

Seen on 0.56.0, on a second `fluid import meltano proj --provider local --yes` after the contract was edited:

```text
✗ refusing to overwrite 1 existing file(s)
  why  contract.bronze.dev_postgres.fluid.yaml: what is there is not what this command would write. Nothing was written.
  fix  Name another place with --out, or pass --force to overwrite. `--dry-run` shows what would be written.
  doc  https://agenticstiger.github.io/forge_docs/cli/import.html
```

`--dry-run` labels each file `new`, `unchanged`, `replaces the existing file (--force)` or `refused`, and counts them.

#### The version of a contract that is there

*(since 0.58.0)* Where the file an import writes already names a `fluidVersion`, the contract is proposed for that version, so the same import run again after an upgrade says what it said before. This holds for the importers forge-cli ships, `fluid odcs import` and the directory scan; an importer plugin is not told the version. `--force` keeps the version too, and says so:

```text
✓ Replaced contract.bronze.singer_postgres.fluid.yaml
Kept fluidVersion 0.7.5 of contract.bronze.singer_postgres.fluid.yaml. To change it, write that version in the contract and run the import again with --force.
```

A new file declares the default version. So does a file that names a version this release does not know, or 0.8.0 or later. *(since 0.59.0)* The import then says so:

```text
✓ Replaced contract.bronze.dev_postgres.fluid.yaml
contract.bronze.dev_postgres.fluid.yaml names 0.8.0-preview.1, which an import does not write yet: written for 0.7.7.
```

It says the same when the version a file names has no place for what the source says. An ODCS document that records a `fluidVersion`, as forge-cli's own export does, wins over the version of the file.

### Errors and troubleshooting

| Message | What to do |
| --- | --- |
| ``--split-by group does not apply to `fluid import pyspark` `` | Use `table`, `job`, `dag`, `task`, `folder` or `project`. |
| `refusing to overwrite N existing file(s)` | Review the differences, then run with `--force`, or choose another `--out`. For the directory scan, which has no `--out`, move the file away. |
| `refusing to write over N path(s) that are not regular files` | A link, directory or device is at an output path. Remove it or choose another `--out`. |
| `too much to propose from ...` | Point at a smaller directory, or add `ignore.files` to the conventions. `--split-by job` also lowers what one proposal holds. |
| ``... it has more than 50,000 '{' characters`` | A generated file. Add it to `ignore.files`. |
| `the scan has read 64 MB of source` | Point at a smaller directory. |
| `<path> leaves the directory of the conventions file and the directories named on the command line: keep what the scan reads inside one of them` | Keep `script_roots`, `config_modules` and `drivers` paths next to the conventions file, or inside the directories you name. See [where a path may point](../advanced/importing-existing-pipelines.md#where-a-path-may-point). |
| `the conventions file ... has a problem` | The message names the key and the line. A key that is not known, a key given twice, an environment value that is not text, and a platform or format the schema does not have are all refused. |
| `is not named under environments or airflow_variables` | `environment` must name an environment that one of the two blocks has. |
| `expected text: write "" for an empty value, put anything YAML would read as a number, a yes/no or a date in quotes, or leave the variable out` | An environment value was null, a list or a mapping. Quote it, or remove it. |
| `the proposal ... is not a valid contract` | A conventions value the schema refuses, or a bug. Check the value it names. |
| `... is not a constant` (report) | A name did not fold. Name a helper under `helpers`, or the variable under `environments` or `airflow_variables`. |
| `joined to a job file by file name only` (report) | Map the deployed prefix under `script_roots`. |
| A task that is not joined (report) | Map its prefix under `script_roots`, or run `pyspark` with `--dags`. For a driver, check the `drivers` entry: its script, `--job-list` as a constant, the list file, plain job names, and a directory inside the allowed ones. |
| `several job files match it equally` (report) | Two job files share a name. Map a prefix under `script_roots`. |

[The guide](../advanced/importing-existing-pipelines.md#the-report) lists the other report lines and says what to do about each. The [limits](../advanced/importing-existing-pipelines.md#limits) and the [credential masking rules](../advanced/importing-existing-pipelines.md#credential-masking) are there too.

### Checking for drift in CI

*(since 0.39.0, [forge-cli #1067](https://github.com/Agenticstiger/forge-cli/pull/1067))* `--check` reads the DAGs or job files again and compares what they say with the contracts that the import wrote. Pass the same `--out`, `--split-by`, `--conventions` and `--dags` as the import that wrote them, and it writes nothing. *(since 0.58.0)* Each contract is compared with a proposal for its own `fluidVersion`, so a newer default version alone is no drift:

```bash
fluid import pyspark ./jobs --dags ./dags --out ./contracts --check
fluid import airflow ./dags --conventions conventions.yaml --out ./contracts --check --format github
```

| Exit | Meaning |
|---|---|
| `0` | The contracts match the code. |
| `1` | Drift. A job or an output that no contract holds yet counts. |
| `2` | It cannot decide: an unreadable source, a source file it cannot read, no contract where the import writes one, `--force`, or an unexpected error. |

What it compares, the seven drift kinds (`job_added`, `job_removed`, `output_added`, `output_removed`, `schedule_changed`, `table_changed`, `coverage_regressed`), the reports and the limits are in [Checking for drift in CI](../advanced/importing-existing-pipelines.md#checking-for-drift-in-ci). [`fluid generate ci --add import-drift`](./generate.md) puts the check in a generated pipeline.

### Importer plugins

*(since 0.37.0)* A package can add `fluid import <tool>` through the `fluid_build.importers` entry-point group. The names come from a registry: the built-in importers first, then plugins. [`fluid plugins`](./plugins.md#importer-plugins) lists them under the role `importer`. See the [plugin guide](../advanced/importing-existing-pipelines.md#importer-plugins).

## Notes

- Mode 1 (`fluid import` with no engine arg) is the existing migration path for dbt / Terraform / SQL projects.
- Mode 2 (`fluid import <engine> <source>`) is the explicit tool importer — Meltano / Airbyte / dlt / Singer since `0.8.3`, dbt since `0.12.0`, PySpark and Airflow since `0.37.0`.
- Since `0.14.0` the Snowflake round-trip is verified end-to-end: `import dbt` → [`apply`](./apply.md) creates no duplicate lowercase shadow namespace and a second apply is a no-op (`+0 ~2 -0`); [`fluid verify`](./verify.md) reads the deployed objects.
- If you want a clean greenfield start instead, use [`fluid init`](./init.md) or [`fluid forge`](./forge.md).
- For source-aligned ingestion from scratch (no existing tool project), [`fluid init --discover`](./init.md#discover-—-introspect-a-source-into-a-bronze-contract) is the one-shot path.
