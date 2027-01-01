# `fluid generate`

Unified artifact generation from FLUID contracts.

## Syntax

```bash
fluid generate <transformation|speed-transformation|dbt|dbt-tests|schedule|ci|standard|artifacts|iac|vector|flink>
fluid generate flink <contract> --out <dir>
```

## Subcommands

### `fluid generate artifacts`

**Stage 3 of the 11-stage pipeline.** One call writes the catalog and execution artifacts for a contract:

- ODCS contract files under `odcs/`: v3.2.0, or v3.1.0 with `--odcs-version 3.1.0` *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))*
- ODPS-Bitol product files under `odps-bitol/`: v1.1.0, or v1.0.0 with `--odps-bitol-version v1.0.0` *(since 0.53.0)*
- Open Data Product Specification product file under `opds/`: 4.2, or 4.1 with `--odps-lf-version 4.1` *(since 0.53.0)*
- Airflow DAGs under `schedule/`, when the contract has an `orchestration.engine` or a scheduled build
- Policy bindings under `policy/bindings.json` (IAM / GRANT)
- A `MANIFEST.json` (SHA-256 per file and a merkle root) that stage 4 verifies

```bash
fluid generate artifacts runtime/bundle.tgz --out dist/artifacts/                  # the pipeline path
fluid generate artifacts contract.fluid.yaml --out dist/artifacts/                 # local shortcut
fluid generate artifacts contract.fluid.yaml --emit odcs,odps-bitol                # catalog only
fluid generate artifacts runtime/bundle.tgz --env aws \
  --contract-path contracts/orders/contract.fluid.yaml                             # DAGs that run `fluid apply --env aws`
```

Options: `CONTRACT`, `--out`, `--emit`, `--manifest`, `--env`, `--contract-path`, and *(since 0.53.0)* `--odps-lf-version`, `--odps-bitol-version` and `--odcs-version`. The output tree, the emit keys, the scheduled-build DAGs and the fragment-layout limitation are on the [`generate artifacts`](./generate-artifacts.md) page. Verify the emitted tree with [`fluid validate-artifacts`](./validate-artifacts.md) (stage 4).

### `fluid generate flink`

*(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* Compiles the managed Flink builds of a [0.7.7 contract](../advanced/managed-flink-iceberg.md) into what `fluid apply` would deploy, and writes it for review. Nothing contacts a cluster.

```bash
fluid generate flink contract.fluid.yaml --out runtime/flink
```

It takes the contract, `--out` (`-o`) for the directory (default `runtime/flink`), and `--env` for an environment overlay. It prints `Generated 1 managed Flink application(s) in <dir>`, and `<dir>` holds a `manifest.json` and, under a directory named for each build's deployment namespace (`data-products/` in the example), a `.sql` file (the Flink SQL) and a `.yaml` file (the ConfigMap and the `FlinkDeployment`) for each build. [Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md) covers the whole lane. *(since 0.56.0, [forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))* The command stops when two objects of the contract would share one OpenTofu address.

### `fluid generate transformation`

::: warning BigQuery: check the `alias` lines before you run dbt
With forge-cli 0.50.3 to 0.55.0, a dbt model could get the name of a table with access rules that another build fills, and a full dbt run could then replace that table. 0.56.0 repairs this, but a project generated earlier keeps the name until you generate it again. Read [who is affected and what to do](./apply.md#apply-mode).
:::

::: warning Write the SQL of a model before you run dbt
With forge-cli 0.55.0 and earlier, some of the models that `fluid generate transformation` writes for dbt are placeholders. Write their SQL before you run `dbt run`, or an apply that runs the dbt build. A placeholder is built under the name of its model and holds rows of `NULL`, no rows, or a plain copy of the model it reads. A run can replace a table or view of that name with it.

*(since 0.56.0)* A placeholder in a project that this release generates stops before it replaces a table that holds a row: see [A model that has no SQL yet](#a-model-that-has-no-sql-yet). A project generated earlier does not have this check.

Placeholders come with a `hybrid-reference` build, with a stage of a `multi-stage` build that has no `properties.sql`, and after a dimensional or data vault forge, except one from DDL.

After a flat `fluid forge data-model from-source` from a warehouse, the exposes are bound to the source tables themselves. The same is true of a contract that you wrote by hand for a table that exists. Until the SQL is written, run dbt only where no table that you need can be hit: check the target in the generated `profiles.yml`, and point it at an empty schema or database. If you change `binding.location` instead, generate the project again into an empty folder and check `profiles.yml` again.

After a flat forge this does not end when the SQL is written: each model writes into the table it reads from, so finished SQL replaces the source too. dbt then needs another schema or database for good.

Tried with a real dbt on DuckDB (dbt-duckdb 1.12.0): a `hybrid-reference` model that reads another product turned a table of 3 rows into 5 rows of `NULL`, one for each row of the source, and a data vault forge left the tables that share a model's name with no rows.

If a table was already replaced, act soon, because the time to get it back is limited:

- BigQuery keeps the version from before a `CREATE OR REPLACE TABLE`: query it with `FOR SYSTEM_TIME AS OF` ([access historical data](https://docs.cloud.google.com/bigquery/docs/access-historical-data)). Time travel covers the past seven days by default, and a dataset can set as few as two ([time travel](https://docs.cloud.google.com/bigquery/docs/time-travel)).
- Snowflake keeps a table that `CREATE OR REPLACE` replaced in Time Travel ([CREATE TABLE](https://docs.snowflake.com/en/sql-reference/sql/create-table)). Rename the new table, then restore the old one with `UNDROP TABLE` ([DROP TABLE](https://docs.snowflake.com/en/sql-reference/sql/drop-table)). The default retention period is one day ([Time Travel](https://docs.snowflake.com/en/user-guide/data-time-travel)).
:::

Generate transformation artifacts from the contract's builds. The engine is read from `builds[].engine`; `fluid generate transformation --list` prints the engines the CLI has:

```text
  dataflow     patterns: hybrid-reference, embedded-logic
  dataform     patterns: hybrid-reference, embedded-logic, multi-stage
  dbt          patterns: hybrid-reference, embedded-logic, multi-stage
  glue         patterns: hybrid-reference, embedded-logic
  spark        patterns: hybrid-reference, embedded-logic, multi-stage
  sql          patterns: embedded-logic, multi-stage
```

```bash
fluid generate transformation
fluid generate transformation contract.fluid.yaml -o ./dbt_project
fluid generate transformation contract.fluid.yaml -o ./dbt_project --dbt-validate
fluid generate transformation contract.fluid.yaml --all-builds -o ./out
```

Key options:

- `contract` (default: `contract.fluid.yaml` in the current directory)
- `--output`, `-o` — output directory (default: the build's `repository`, else `./<engine>_project`)
- `--build-index` — which build to generate for (default `0`)
- `--all-builds` — generate for every build in the contract
- `--concurrency N` — how many builds `--all-builds` generates in parallel (default `4`)
- `--model PATH` — a forged logical sidecar (`*.model.json`); see below for the automatic case
- `--overwrite`
- `--env`
- `--model-contracts` — emit enforced dbt model contracts on every expose model (`contract: {enforced: true}` plus per-column `data_type` and `constraints` derived from `exposes[].contract.schema[]`), so `dbt build` fails in producer CI when the model's output drifts from the contract. Opt-in; dbt-only (dbt-core ≥ 1.5).
- `--dbt-tests-key {auto,tests,data_tests}` — which YAML key generated dbt data tests attach under. The default `auto` (also `$FLUID_DBT_TESTS_KEY`) detects the dbt binary you would run: Fusion and dbt-core ≥ 1.8 emit `data_tests:`, dbt-core before 1.8 and "no dbt found" emit the legacy `tests:`. Pass an explicit value in CI generators that have no dbt binary. dbt-only.
- `--mesh-hub HUB_PROJECT_NAME` — declare a dbt Mesh hub: emits `dependencies.yml` with `projects: [{name: HUB_PROJECT_NAME}]` (dbt-core ≥ 1.6). dbt-only. See [Mesh hub](#mesh-hub).
- `--dbt-validate` — after generating a dbt project, run `dbt parse` against it. Skipped without a dbt binary, and for other engines.
- `--list`, `--verbose`, `--quiet` (`-q`)

When the contract was produced by `fluid forge data-model`, the generator loads the logical sidecar named by `labels.modelSidecar` and emits deterministic SQL from the forged logical model. For dbt output, zero generated `models/**/*.sql` files is a hard failure rather than a quiet success.

`fluid generate speed-transformation` and `fluid generate dbt` are aliases for this path.

*(since 0.56.0)* Names have to be writable as text. The names `fluid` gives to dbt (builds, stages and their outputs, exposes, consumed products, versions) may hold no double quote, backtick or white space other than a plain space. With `--model`, the names of entities, tables and columns are written as text for each engine, and a name that cannot be is refused with its field: one with a line break or another control character, a backslash, `${` or three apostrophes in a row; a column with a double quote at its start or end or two in a row; and a hub, link, satellite, dimension or fact name with a quote, a backtick, a semicolon, two hyphens in a row or white space other than a plain space. dbt-glue also refuses what it refuses in a contract, such as an apostrophe.

For dbt, a consumed product is refused when the database, schema or table of its `binding.location` is not a plain name, when its `cursor_field` is not a column name, or when a freshness `filter` is more than a plain condition. Where dbt writes names without quotes, a table whose name holds a space needs its quotes: `table: '"Order Items"'` on Snowflake, backticks on Spark and Glue. There a consumed product that names only a `path` of files gets the name of its expose in `sources.yml`, with a warning.

#### dbt engines

*(since 0.44.0, [forge-cli #1152](https://github.com/Agenticstiger/forge-cli/pull/1152))* A build whose `engine` is `dbt` or `dbt-<adapter>` generates through the dbt engine, for any adapter the contract schema accepts: `dbt-snowflake`, `dbt-databricks`, `dbt-glue` and the rest. `--list` shows one `dbt` row for all of them. Before this, `generate` built only `dbt-bigquery` and `dbt-duckdb` and refused every other adapter with `engine_not_found`, although the schema accepted it and [`fluid apply`](./apply.md) ran it.

The adapter the engine names is the `type:` of the generated `profiles.yml` target, and it sets the column types of the models' contracts. With the engine `dbt` or `dbt-core`, the build's platform picks the adapter, as before *(since 0.56.0, with no platform named, [the tables the build writes](../concepts/builds-exposes-bindings.md#dbt-warehouse-0-56-0))*. forge writes a target for `bigquery`, `snowflake`, `databricks`, `redshift` and `duckdb`.

Two cases generate the project and print a warning, so check the engine before you run dbt:

- **The engine is on another warehouse than every binding.** `dbt-snowflake` on a contract whose exposes all bind to Databricks:

  ```text
  Warning: [builds[].engine] warning: Engine 'dbt-snowflake' runs dbt on snowflake, but the contract's outputs land on databricks (exposes[].binding.platform), and the generated profiles.yml targets snowflake. Check builds[].engine: 'dbt-databricks' writes where the binding says.
  ```

  The check looks only at bindings on a warehouse (`bigquery`, `databricks`, `redshift`, `snowflake`), and stays quiet when one of them is the adapter's own. An output on S3, GCS or disk says nothing about the adapter.
- **forge writes no target for the adapter.** `dbt-glue`, `dbt-postgres` and the other adapters outside the list above get the target the build's platform picks (DuckDB for `local`, as here), and the warning names the target to put there instead:

  ```text
  Warning: [builds[].engine] warning: forge writes no profiles.yml target for 'dbt-glue': the generated profiles.yml targets duckdb. Replace its outputs with a 'glue' target before dbt runs.
  ```

#### A model that has no SQL yet

*(since 0.56.0, [forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))* A placeholder model asks the warehouse before it builds. In a project generated with 0.56.0 it stops when its table holds a row or is not a table, so it no longer replaces it. This is no proof that a table is empty: a row access policy can hide rows, so run dbt as a role that sees them. The command also refuses a model without SQL of its own that would build the table the contract was forged from, as after a `flat` `fluid forge data-model from-source`. A stage without SQL is built empty, with `dependsOn` too.

A project generated by an earlier release does not have this check. Do not run dbt in it while a model has no SQL of its own: write the SQL first, or generate the project again into an empty folder. After a `flat` forge from a warehouse, do not run that project at all. `--overwrite` deletes no file, and the command names the models it did not write this time.

#### What 0.56.0 changes in a dbt project

Generate a dbt project again after the upgrade, and keep your own changes first. `fluid apply` uses the `profiles.yml` that is in the project.

- *(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))* A build that names `outputs` gets a model, a `schema.yml` entry and tests only for those. `--overwrite` leaves the old files of other builds in place, and the command names them.
- *(since 0.56.0, [forge-cli #1610](https://github.com/Agenticstiger/forge-cli/pull/1610))* When only another build writes a table, the model does not get the name of that table. The command says which declared tables a model would replace.
- *(since 0.56.0, [forge-cli #1587](https://github.com/Agenticstiger/forge-cli/pull/1587) and [forge-cli #1591](https://github.com/Agenticstiger/forge-cli/pull/1591))* The BigQuery `profiles.yml` takes the project and the location from the build and the bindings first, no longer from `GCP_PROJECT` alone or a fixed `US`.
- *(since 0.56.0, [forge-cli #1593](https://github.com/Agenticstiger/forge-cli/pull/1593))* A BigQuery model named like its declared table keeps that table's partitions, clustering and required columns, except where the command warns that it cannot (some models, such as `dimensional` and `data_vault_2` ones, get no model contract). If an earlier project already rebuilt such a table, see the [BigQuery provider page](../providers/gcp.md) before you run dbt or apply.
- *(since 0.56.0, [forge-cli #1581](https://github.com/Agenticstiger/forge-cli/pull/1581))* A Databricks model takes the table name of `binding.location.table` as its `alias`, when the profile names that table's catalog and schema and nothing else in the project or another Databricks expose uses that table name. Otherwise a warning says why the model keeps its own name.
- *(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552) and [forge-cli #1576](https://github.com/Agenticstiger/forge-cli/pull/1576))* A primary key of several columns is tested as one combination, by `generate transformation` and `generate dbt-tests` (which warns when it finds no macro folder for the test). `--model-contracts` writes one `primary_key` constraint per model.

#### Column types in a dbt project

A hybrid-reference build writes each column of its exposes as `cast(null as <type>)` in the model, and `--model-contracts` writes each column's `data_type` (see above). The adapter's type table picks the type.

*(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* The 0.7.7 column types include dialect spellings such as `int64`, `float64`, `datetime2` and `uniqueidentifier`. Through 0.44.0, on Redshift, DuckDB and Databricks, a spelling the adapter's table did not list was written as the adapter's catch-all type (`varchar`, `string` on Databricks) without a word. For a contract with `int64`, `datetime2`, `float64` and `uniqueidentifier` columns on Databricks, 0.44.0 wrote:

```text
    cast(null as string) as bed_id,
    cast(null as string) as planted_at,
    cast(null as string) as yield_kg,
    cast(null as string) as bed_tag
```

Now each of these spellings maps to a type of the same family that is not narrower, so an `int64` column is not cut to `integer`:

```text
    cast(null as bigint) as bed_id,
    cast(null as timestamp_ntz) as planted_at,
    cast(null as double) as yield_kg,
    cast(null as string) as bed_tag
```

These are the types the dialect spellings get:

| Declared | Redshift | DuckDB | Databricks |
| --- | --- | --- | --- |
| `int16` | `integer` | `integer` | `smallint` |
| `year` | `integer` | `integer` | `smallint` |
| `int32`, `mediumint` | `integer` | `integer` | `int` |
| `int64`, `longint`, `bigserial` | `bigint` | `bigint` | `bigint` |
| `float32` | `double precision` | `float` | `double` |
| `float64` | `double precision` | `double` | `double` |
| `datetime2`, `smalldatetime`, `timestampntz` | `timestamp` | `timestamp` | `timestamp_ntz` |
| `varchar2`, `nchar`, `clob`, `enum` | `varchar` | `varchar` | `string` |
| `uniqueidentifier`, `guid` | `varchar` | `uuid` | `string` |
| `bytea`, `raw` | `varbyte` | `blob` | `binary` |
| `row`, `super` | `super` | `varchar` (as before) | `variant` |
| `geometry`, `geom`, `point` | `geometry` | refused | refused |
| `geography` | `geography` | refused | refused |
| `hll` | `hllsketch` | refused | refused |
| `interval` | refused | `interval` | refused |

A spelling with no native type on the adapter is refused instead of written as the catch-all. Of the 79 spellings the schema admits, these have none:

- Redshift: `bignumeric`, `bit`, `interval`.
- DuckDB: `bignumeric`, `bit`, `geography`, `geometry`, `geom`, `point`, `hll`.
- Databricks: `bignumeric`, `bit`, `interval`, `geography`, `geometry`, `geom`, `point`, `hll`.
- BigQuery, whose types are those of the tables `fluid apply` creates: `row`.

`fluid validate` refuses such a column, and so does `fluid generate transformation`, which exits 1 and writes nothing for the build. The message names the expose, the column, the type and what dbt would write instead. This is from `fluid validate` on a DuckDB build with a `bit` column:

```text
 1. exposes[plantings] column 'frost_risk' has type 'bit', which dbt on duckdb does not map: it would become 'varchar'. Declare a FLUID type with the same meaning (string, integer, float, decimal(p,s), boolean, date, timestamp) instead.
```

With `--format json` the finding's code is `ERR_CONTRACT_DBT_COLUMN_TYPE` (see [Finding codes and `issues`](./validate.md#finding-codes-and-issues)). What the check judges:

- **Which builds.** A build whose `engine` is `dbt` or `dbt-<adapter>` with an adapter forge writes a profile target for (`dbt-postgres` and `dbt-glue` are not judged). Snowflake keeps the mapping it had, so a Snowflake build is not judged. A BigQuery build is judged only for the types its table refuses.
- **Which exposes.** Those the build writes: the ones its `outputs` name, or every expose when it declares none. An expose bound to a table on another warehouse than the adapter's, a Databricks table in a Redshift build for example, is left out.
- **Which types.** `fluid validate` judges a hybrid-reference build, the one whose model casts its columns. An embedded-logic or multi-stage build is its own SQL, so `fluid validate` does not judge it. `fluid generate transformation --model-contracts` writes each column's `data_type` for such a build too, and refuses it with the same message. `fluid validate` cannot see that flag.

The Databricks tables `fluid apply` creates read the same type table: see [What validate refuses](../providers/databricks.md#what-validate-refuses).

#### Decimals the engine cannot hold

*(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))* `fluid generate transformation` refuses a `decimal(p,s)` that the dbt adapter's type cannot hold. It exits 1 and writes nothing for the build. The precision is at least 1 and the scale no larger than the precision, within these limits:

| Adapter | Type | Largest precision | Largest scale |
| --- | --- | --- | --- |
| Snowflake | `NUMBER` | 38 | 37 |
| Redshift | `DECIMAL` | 38 | 37 |
| Databricks | `DECIMAL` | 38 | 38 |
| DuckDB | `DECIMAL` | 38 | 38 |

The check applies where the command writes a column's type: the casts of a model skeleton, and the `data_type` of a model contract (`--model-contracts`). A build that writes no types is not held to it. BigQuery has its own rule, the one its tables follow: see [Decimal precision and scale](../providers/gcp.md#decimal-precision-and-scale).

#### What the `sql` engine emits

::: warning Behaviour change in 0.16.0
The `sql` engine used to emit one inert `SELECT` per stage. Each stage of a multi-stage build now runs `CREATE OR REPLACE VIEW`. Regenerate and re-run any scripts you committed from an earlier version.
:::

```bash
fluid generate transformation contract.fluid.yaml -o gen_sql
```

```text
consumes_not_wired: build customer_360_pipeline uses the 'sql' engine, which never reads consumes[], ...

Generated 5 files (sql engine):

  gen_sql/01_stage_1_customer_base.sql
  gen_sql/02_stage_2_purchase_summary.sql
  gen_sql/03_stage_3_engagement_summary.sql
  gen_sql/04_stage_4_rfm_calculation.sql
  gen_sql/05_stage_5_high_value_filter.sql
```

`gen_sql/01_stage_1_customer_base.sql`:

```sql
-- Generated by fluid generate — do not edit manually.
-- Regenerate with: fluid generate
-- Contract: gold.customer.analytics_360_v1
-- Stage: stage_1_customer_base (1/5)
-- Materialises: customer_base  (CREATE OR REPLACE VIEW)

CREATE OR REPLACE VIEW customer_base AS
SELECT
  customer_id,
  ...
```

- **Files** are `NN_<stage>.sql`, numbered by the stage's position in `stages[]`. A runner that executes them in filename order runs the stages in declaration order, so declare stages in dependency order; the generator warns (`sql_stage_order_not_topological`) when a stage precedes one it depends on. A later release numbers the files in dependency order, and `fluid validate` notes such a stage *(since 0.56.0, [forge-cli #1525](https://github.com/Agenticstiger/forge-cli/pull/1525))*.
- **The view is named after the stage's declared output**, the first entry of `stages[].outputs`, because a contract's SQL refers to stages by output name (`FROM customer_base`). A stage with no output of its own, or whose output name another stage also claims, gets `-- Not materialised: <reason>` in the header instead, and its SQL is emitted as a bare statement. SQL that already writes to a target of its own (`INSERT`, `CREATE`, `MERGE` and the other statements that name a sink) is also emitted as it is, with a `-- Not materialised:` header.
- **Declared inputs are bound.** `builds[].properties.parameters.inputs` entries (`name`, `path`, `format`) become `00_inputs.sql`, which sorts first:

  ```sql
  -- customers_raw <- data/customers.csv
  CREATE OR REPLACE VIEW customers_raw AS SELECT * FROM read_csv_auto('data/customers.csv', AUTO_DETECT:=true, DELIM:=',');
  ```

  This is the statement `fluid apply` runs for the local provider. Paths resolve relative to the directory the script runs in. The file is written only for a local (`local` / `duckdb`) build platform; for any other platform the generator warns `sql_inputs_not_bound_for_platform` and writes nothing.
- **A single-stage `embedded-logic` build** emits one bare `SELECT` named after the build id (`clean_customers.sql`), with no view around it.

A re-run of `CREATE OR REPLACE VIEW` is not harmless. It drops the grants on the view in Snowflake and Databricks and makes a Snowflake stream over the view stale, and it fails when a table of the same name already exists. Review the generated scripts before pointing them at a shared schema.

#### Contract text on dbt-glue

*(since 0.44.0, [forge-cli #1166](https://github.com/Agenticstiger/forge-cli/pull/1166))* dbt-glue hands each statement to its Glue session inside a Python string, where a backslash is an escape and a run of quotes ends the string. It also reads two words in a statement as its own controls: `custom_glue_code_for_dbt_adapter` sends the statement as Python, and `dbt_next_query` splits it in two. No escaping holds in both layers for every dbt-glue release, so forge refuses contract text that would reach a statement holding any of these, and never rewrites it.

A build targets glue when its `engine` is `dbt-glue`, or its `execution.runtime.platform` is `glue` or `aws-glue`. For such a build, these refuse text holding a single quote, a backslash, `${`, a control character or one of those two words (a double quote alone is allowed here):

- a column name, an accepted value, a relationship, a rule's column or values, a stage's name and each `dependsOn` entry;
- an upstream expose's location values (`database`, `schema`, `dataset`, `table`, `object`, `view` and `path`) and its cursor field, read when `sources.yml` is written, from the consumer's workspace or `FLUID_UPSTREAM_CONTRACTS`. This runs whenever any build of the contract targets glue. A cursor field is checked only when it would be written to `sources.yml`. A `${VAR}` or `$VAR` placeholder stays allowed, and so does the default of an `{{ env_var('X', 'default') }}`, which is checked.

`fluid generate transformation` exits 1 and writes nothing for the build it refuses (with `--all-builds`, a project for another build that has no such text is still written), and `fluid generate dbt-tests` refuses the same text when any build targets glue; a glue contract with clean text generates. The message names the field and the rule and never the value. This is the `generate transformation` log line; `generate dbt-tests` prints the same text in an error panel, with the `why` and `fix` on lines of their own:

```text
exposes[0].contract.schema[1] accepted values holds a quote, a backslash, '${', a control character or a dbt-glue control word, which dbt-glue cannot send: dbt-glue hands each statement to its Glue session inside a Python string. Remove them from it, or build with another dbt adapter.
```

For a project generated for another adapter whose profile points at glue, a generated `accepted_values` value that needs escaping is refused when dbt compiles. dbt compiles the same SQL for every other adapter, but the generated `schema.yml` text changes for a value that needs escaping, which now carries the glue branch; a contract whose values are all clean generates the same files.

The values a glue build's dbt profile carries get a stricter rule: dbt-glue writes a profile's `schema`, `dataset`, `glue_database` and `location` into `"..."` Python strings, so a double quote is refused there too, on top of the text above. They are checked on every route forge writes them:

- **`fluid generate transformation` and `fluid generate dbt-tests`** check the build's `execution.runtime.resources.schema`, `dataset`, `glue_database` and `location`, and each expose's `binding.location.schema` and `dataset`, because you replace the `profiles.yml` it writes (it has no glue target, see the warning under [dbt engines](#dbt-engines)) with a glue one, and these values would reach it. An environment placeholder (`${VAR}`, `$VAR`, `{{ env_var('X', 'default') }}`) is judged by its default. The message is the one above with the profile field named, and does not mention the double quote (`generate dbt-tests` prints it in the panel described above, with a `doc` line too):

  ```text
  builds[].execution.runtime.resources.schema holds a quote, a backslash, '${', a control character or a dbt-glue control word, which dbt-glue cannot send: dbt-glue hands each statement to its Glue session inside a Python string. Remove them from it, or build with another dbt adapter.
  ```

  ```text
  exposes[0].binding.location.schema holds a quote, a backslash, '${', a control character or a dbt-glue control word, which dbt-glue cannot send: dbt-glue hands each statement to its Glue session inside a Python string. Remove them from it, or build with another dbt adapter.
  ```

- **`fluid apply`**, when it writes the dbt profile itself, runs the check for every build that targets glue (engine `dbt-glue`, or a `glue` or `aws-glue` runtime), whatever its platform, before it builds the profile. It covers `schema`, `glue_database` and `location`, and the message names the double quote:

  ```text
  execution.runtime.resources.schema holds a quote, a backslash, '${', a control character or a dbt-glue control word or a double quote, which dbt-glue cannot send
  ```

A `profiles.yml` you supply (`DBT_PROFILES_DIR`, or a file in the project) is not checked.

Two limits. The SQL a contract writes itself (`builds[].properties.sql` and a stage's `properties.sql`) goes in as written, so this protects generated SQL and the values that feed it, not SQL you write. And the check was not run against a live Glue session: the wrapping and the two control words come from dbt-glue's source (`gluedbapi/cursor.py`).

#### How dbt models are named

*(since 0.54.0, [forge-cli #1428](https://github.com/Agenticstiger/forge-cli/pull/1428))* For a Snowflake table the generated model takes the declared database, schema and table as its config, and the project carries a `generate_schema_name` macro that builds it in that schema. See [A dbt model builds the table the module declares](../providers/snowflake.md#a-dbt-model-builds-the-table-the-module-declares).

*(since 0.16.0)* A multi-stage build emits one model per stage, and the model file is named after the stage's declared output, not the stage's name:

```bash
fluid generate transformation dbt.fluid.yaml -o gen_dbt
```

```text
Generated 10 files (dbt engine):

  gen_dbt/dbt_project.yml
  gen_dbt/packages.yml
  gen_dbt/profiles.yml
  gen_dbt/models/
    sources.yml
  gen_dbt/models/marts/
    customer_360_master.sql
    customer_base.sql
    engagement_summary.sql
    high_value_customers.sql
    purchase_summary.sql
    schema.yml
```

For the stage named `stage_4_rfm_calculation` with `outputs: [customer_360_master]`, the file is `customer_360_master.sql`.

- The first usable entry of `outputs` names the model. A stage with no output keeps its own name, and a name two stages both claim goes to neither (the generator logs `dbt_stage_model_name_collision`).
- `dependsOn` entries are rewritten to model names, so `ref()` calls resolve.
- The directory still comes from the stage name: a name containing `staging`, `stg_`, `extract` or `raw` goes to `models/staging/`; one containing `intermediate`, `int_` or `prep` goes to `models/intermediate/`; any other goes to `models/marts/`.

A project generated before 0.16.0 has different model and file names, and regenerating renames them. The contract's data tests now attach to models that exist, so a data-quality rule with no dbt equivalent appears as a fail-loud `fluid_*` sentinel test (for example `fluid_valid_values_email`), where before it attached to a model that was not there.

Two warnings cover a generated file that names a model the run did not emit:

| Warning | What happens |
| --- | --- |
| `dbt_schema_yml_model_missing` | A `schema.yml` entry whose model was not emitted is kept, and the warning says its tests and column docs attach to nothing. It is kept so that `fluid verify --reconcile-dbt`, which reconciles the contract's exposes against `schema.yml`, does not start failing with `model_missing_in_dbt`. |
| `semantic_models: dropping ...` | A semantic model or metric whose `ref` target was not emitted is dropped from `semantic_models.yml`. |

#### Engines and `consumes[]`

Only the `dbt` engine turns `consumes[]` into something: it emits `models/sources.yml`. The other engines (`sql`, `spark`, `glue`, `dataform`, `dataflow`) do not read `consumes[]`, and say so once per build, naming the upstreams, with exit code 0:

```text
consumes_not_wired: build customer_360_pipeline uses the 'sql' engine, which never reads consumes[], so nothing it generates is derived from the 3 declared upstream(s): bronze.customer.raw_customers_v1.raw_customer_data, bronze.sales.raw_orders_v1.raw_order_data, bronze.support.raw_interactions_v1.raw_interaction_data. Whether the emitted code happens to reference them depends entirely on what the build's own SQL names. Point the build at them by hand, or use the dbt engine, which emits them as sources.
```

The `customer-360` template triggers it. Wire the upstreams by hand in the build's SQL, or use the `dbt` engine.

For a `dbt` build, an upstream the generator cannot find in the workspace gets a source whose database and schema fall back through environment variables, so `dbt parse` does not fail on a missing variable:

```yaml
database: '{{ env_var(''FLUID_SOURCE_DATABASE'', target.database) }}'
schema: '{{ env_var(''FLUID_SOURCE_SCHEMA'', target.schema) }}'
```

For a Snowflake, BigQuery (`gcp`), Redshift or Athena (`aws`) binding, a platform variable sits between the two: `SNOWFLAKE_DATABASE` / `SNOWFLAKE_STAGE_SCHEMA`, `GCP_PROJECT` / `BIGQUERY_DATASET`, `REDSHIFT_DATABASE` / `REDSHIFT_SCHEMA`, `ATHENA_DATABASE` / `ATHENA_SCHEMA`. The generated project's output above is for a `local` binding, which has none.

#### Contract text in a generated dbt project

*(since 0.33.0, [forge-cli #1001](https://github.com/Agenticstiger/forge-cli/pull/1001))*

dbt renders the names, descriptions and test arguments of a properties file as Jinja, and it runs a test argument that looks like `env_var(...)`, `var(...)`, `ref(...)`, `source(...)` or `doc(...)` even without braces. Through 0.32.0 the dbt engine wrote a contract's text into `schema.yml`, `sources.yml` and `semantic_models.yml` as it was, so a description of `{{ exceptions.raise_compiler_error(env_var('HOME')) }}` ran when dbt parsed the project. The engine now writes each such string as a Jinja literal of itself, the way [`fluid generate dbt-tests`](#declared-rules-as-dbt-tests) does, and dbt reads it back as the same text:

```yaml
# contract: description: "{{ exceptions.raise_compiler_error(env_var('HOME')) }}"
- name: orders
  description: '{{ "{{ exceptions.raise_compiler_error(env_var(''HOME'')) }}" }}'
```

- **What is escaped.** A string that holds `{{`, `{%` or `{#`, or looks like one of those calls. Every other string is written as before, so the project of a contract with plain names is unchanged. A `ref('<model>')` that the engine writes itself for a relationship test stays as it is.
- **Source placeholders.** In `sources.yml`, a `{{ env.X }}`, `${X}` or dbt `env_var(...)` placeholder, with or without a default, still becomes an `env_var(...)` that dbt resolves at parse time. The text around a placeholder is escaped where it holds a brace.
- **Semantic models.** `semantic_models.yml` gets the same escaping. A metric's `filter` is written as it is, because dbt never renders it.
- **Refused names.** dbt runs a model's tests against `ref('<name>', version='<v>')` and a source table's against `source('<source>', '<id>')`, Jinja that it builds by pasting the name in, so no literal of the name helps. A model name, source name, table name or version that holds a quote, a backslash, a brace or a control character is refused when the project is generated. The command exits `1` and the error names the value:

  ```text
  exposeId "orders') }}{{ env_var('SECRET'" cannot name a dbt node: dbt writes it into Jinja it runs, so it must hold no quote, backslash, brace or control character
  ```

  An integer contract version stays an integer.
- **`accepted_values` with a quote or a backslash.** dbt pastes each value between single quotes, so a value such as `it's` or a backslash broke the test. A test with such a value is written with `quote: false`, and each value is written as the SQL string literal of each adapter, chosen by `target.type`. The values that need nothing are written as before, here `A`:

  ```yaml
  - accepted_values:
      values:
      - '''A'''
      - '{% if target.type in ["duckdb"] %}{{ "''it''''s''" }}{% elif target.type in ["bigquery"] %}{{ "''it\\''s''" }}{% else %}...{% endif %}'
      quote: false
  ```

This covers the three properties files. It does not cover the SQL of the models. *(since 0.33.0, [forge-cli #1011](https://github.com/Agenticstiger/forge-cli/pull/1011))* The SQL of a generated model, and a contract's own SQL, is dbt Jinja and still renders as dbt Jinja: `{{ ref('upstream') }}` and `{{ source('raw', 't') }}` in a stage's SQL run as dbt reads them. Only the `{{ env.X }}` and `${X}` placeholders in it are rewritten, to `env_var('X')`, as in 0.32.0. So a contract author is trusted for dbt: whoever can write the contract's SQL can run Jinja when dbt parses the project.

#### String literals per dialect

*(since 0.44.0, [forge-cli #1159](https://github.com/Agenticstiger/forge-cli/pull/1159))* forge writes a contract's text as a string literal of the dialect that runs it in three places: the dbt `accepted_values` values above, the quality engine's patterns and value lists, and data rules. On PostgreSQL, such a literal now reads back as its value whatever the server's `standard_conforming_strings` setting says. The setting is on by default, an operator may turn it off on a server up to PostgreSQL 18, and with it off a backslash in a plain `'...'` literal is an escape, so `'C:\temp\new'` comes back with a tab and a newline.

- **A value that holds a backslash** is written as an `E'...'` escape string, with its backslashes and quotes doubled. An escape string reads backslash escapes whatever the setting says, so it reads back the same on every setting.
- **A non-ASCII character in such a value** is written as `\uXXXX` (`\UXXXXXXXX` above U+FFFF), so the literal is pure ASCII and reads the same in every client encoding, a `psql -f` run in SJIS or GBK included.
- **Every other PostgreSQL value** keeps its plain literal, and the other dialects are unchanged. Spark SQL and Databricks write a backslash as `\\` and a quote as `\'`.

For the value `C:\temp\new`, the `accepted_values` test above renders per adapter as:

```text
postgres    E'C:\\temp\\new'
duckdb      'C:\temp\new'
databricks  'C:\\temp\\new'
snowflake   'C:\\temp\\new'
```

Three limits:

- **An older server.** PostgreSQL 13 and later convert a `\uXXXX` code point to the server's encoding. A server older than 13 whose encoding is not UTF8 takes no code point above U+007F, and a SQL_ASCII server takes none on any version. A value there that holds both a backslash and a non-ASCII character is an error, not a wrong value.
- **A surrogate code point.** A PostgreSQL value that holds a backslash and a surrogate code point (a UTF-16 half, `U+D800` to `U+DFFF`, which no text encodes) is refused with `Invalid SQL string literal: it holds a surrogate code point`. This does not depend on the server's version.
- **Spark with `spark.sql.parser.escapedStringLiterals` on.** Spark finds the end of a literal the same way with the setting on or off, so no value ends a literal early. With it on, Spark skips the unescaping afterwards, so a value that holds a backslash or a quote reads back with its escapes kept: `it's` comes back as `it\'s`. Leave the setting off, its default, for contract text that holds either.

##### Spark and Databricks: a value holding `${`

*(since 0.44.0, [forge-cli #1164](https://github.com/Agenticstiger/forge-cli/pull/1164))* Spark replaces forms such as `${var}`, `${env:X}`, `${system:x}` and `${spark:x}` anywhere in a statement, string literals included, before it parses the statement. This is `spark.sql.variable.substitute`, on by default. So a contract value holding `${` was not read as its text: `${env:PATH}` came back as the driver's `PATH`. A Databricks SQL warehouse is different: in a live run (8 December 2026) it returned a literal `'${spark.sql.ansi.enabled}'` as written. Classic and all-purpose clusters were not tested. On Spark and Databricks, forge now writes such a value across two adjacent literals, so the text holds no `${`:

```text
spark       ${env:PATH}     '$' '{env:PATH}'
databricks  cost: ${5}      'cost: $' '{5}'
databricks  $5 {x}          '$5 {x}'
bigquery    ${env:PATH}     '${env:PATH}'
duckdb      ${env:PATH}     '${env:PATH}'
postgres    ${env:PATH}     '${env:PATH}'
```

Spark's grammar reads adjacent literals in an expression as one constant, so the split does not depend on `spark.sql.parser.escapedStringLiterals` (whether a backslash or quote in the value reads back unescaped still follows the Spark bullet above), and the substitution, which matches only a `$` directly followed by `{`, finds nothing to replace. A value without `${` keeps its single literal, and every other dialect is unchanged. In a dbt `accepted_values` test the Spark branch covers `dbt-databricks` and `dbt-spark`:

```text
databricks  '$' '{env:PATH}'
spark       '$' '{env:PATH}'
duckdb      '${env:PATH}'
snowflake   '${env:PATH}'
```

It reaches the quality engine's patterns and value lists, data rules, FLUID SQL expressions and dbt's `accepted_values` on those two adapters. On Databricks it also reaches the principal tests in row filters and column masks, the dbt tests built from quality rules, the product-tag lookup, the `read_files` path of a load, and the alert's table names.

**Where the grammar takes exactly one literal**, the value is refused instead of split: a `DATE '...'` literal, the `COMMENT` of the results table `fluid test` writes, and a `TBLPROPERTIES` value (the metric view's included). The message names the fix:

```text
Invalid SQL string literal: it holds '${', which Spark replaces with a variable, setting or environment value before it reads the statement. Write it without '${' (for example '$ {').
```

Two places refuse a `${` in any text they write, before they quote it, with their own wording: a Lakeflow pipeline's SQL (`<what> '${env:PATH}' cannot be written into the pipeline's SQL (it contains '${').`, fix: remove the `${`, control characters or line breaks), and a table `COMMENT` (`<where> holds '${', which Spark may substitute with a variable, setting or environment value before the COMMENT is stored.`, fix: write it without `${`, for example `$ {`).

A dbt adapter that forge does not know keeps one plain literal, since such an engine may not join adjacent literals.

#### dbt compatibility

The generator reads `dbt --version` from `$DBT_EXECUTABLE` or `PATH`, and chooses the YAML shapes the detected dbt understands:

| Generated shape | Emitted when dbt-core is | Otherwise |
| --- | --- | --- |
| Generic-test inputs nested under `arguments:` | 1.10.8 or later, or dbt v2 (Fusion) | Flat inputs. |
| Source `freshness` and `loaded_at_field` under `config:` | 1.10.5 or later, or dbt v2 (Fusion) | At the top of the source table. |

Model `access` is written under `config:` whatever version is detected.

If no dbt is detectable, the generator emits the older shapes. dbt v2 rejects those, so a CI job that generates without dbt installed and then runs dbt v2 fails at parse. Install the dbt you will run in the job that runs `generate`, or pass `--dbt-tests-key` explicitly for the tests key. forge-cli's source records the floors above as measured on dbt-core 1.8.10, 1.9.11, 1.10.0, 1.10.5, 1.10.8, 1.12.5 and 2.0.4.

*(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))* `dbt --version` has 60 seconds to answer, where it had 10. A build stops when that is not enough: set `FLUID_DBT_PROBE_SECONDS` to a higher number.

Up to 0.33.0, when `fluid apply` runs a dbt build in a container, the fallback when the local dbt cannot run the build's adapter, the container installs `dbt-<adapter><2` and `dbt-core<2` into `python:3.12-slim`. Three variables change that: `DBT_BOOTSTRAP_IMAGE` replaces the base image, `DBT_ADAPTER_PACKAGE` replaces the install (and drops the `dbt-core<2` cap, which is how you opt into v2), and `DBT_DOCKER_IMAGE` runs a prebuilt image that already has dbt. *(since 0.34.0, [forge-cli #1009](https://github.com/Agenticstiger/forge-cli/pull/1009))* The fallback installs pinned packages into a pinned image, and the variables take pinned values only: see [Which dbt `fluid apply` runs](#which-dbt-fluid-apply-runs).

#### Which dbt `fluid apply` runs

*(since 0.34.0, [forge-cli #1009](https://github.com/Agenticstiger/forge-cli/pull/1009))* `fluid apply` runs a dbt build with the dbt that `$DBT_EXECUTABLE` names, as it is and whatever adapter it has. Without `$DBT_EXECUTABLE`, it uses `dbt` on `PATH`, or the `dbt` next to the Python that runs forge, when that dbt has the build's adapter. Otherwise, with Docker available, it runs the build in a container.

**The adapter.** The build's `engine` names it, as `dbt-snowflake` names `snowflake`. The engines `dbt` and `dbt-core` name none, so the build's `execution.runtime.platform` does: `snowflake`, `bigquery` (and `gcp`), `duckdb`, `redshift` (and `aws`), `postgres` (and `postgresql`), `spark`, `athena` (and `aws-athena`), `glue` (and `aws-glue`) and `databricks`. dbt lists an adapter under its plugin name, which can differ from its package's: `dbt-athena-community` installs the plugin `athena`. For dbt-core v1, forge matches the plugin name exactly against the names listed under `Plugins:` in `dbt --version`. A dbt Fusion (v2), which lists none, is used for any adapter. In 0.33.0 the engine `dbt-athena-community` was looked for as `athena-community`, so a dbt that had the Athena plugin, found without `$DBT_EXECUTABLE`, was never used, and the build went to a container. A build that names no adapter runs on the local dbt as it is.

**The container.** With no local dbt that has the adapter, forge runs `docker run` on an image pinned by digest, installs the packages in it from wheels only, and runs dbt. This is the command that `fluid apply` prints for an Athena build, with the project's path shortened:

```text
docker run --rm -v <project>:/workspace/project -w /workspace/project -v <project>:/workspace/profiles -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b sh -lc PIP_CONFIG_FILE=/dev/null python -I -m pip install --isolated --index-url https://pypi.org/simple --quiet --no-cache-dir --disable-pip-version-check --only-binary=:all: dbt-core==1.11.17 dbt-athena-community==1.11.1 && dbt build --no-partial-parse --project-dir /workspace/project --profiles-dir /workspace/project --profile lake
```

The environment goes in by name (`-e NAME`), so no value is on the command line. pip runs isolated: `-I` keeps the mounted project off its path, the index is PyPI and no pip configuration file loads, and no `PIP_*` setting is passed into the container, so a project `.env` cannot point pip at another index. A `PYTHON*` setting reaches the container only when forge sets it itself or `FLUID_DBT_FORWARD_ENV` names it. forge pins dbt-core and one package for each of these adapters. Their dependencies resolve within those packages' own ranges, and nothing is hash-locked.

| Adapter | Package pinned |
|---|---|
| `athena` | `dbt-athena-community==1.11.1` |
| `bigquery` | `dbt-bigquery==1.12.4` |
| `clickhouse` | `dbt-clickhouse==1.10.3` |
| `databricks` | `dbt-databricks==1.13.0` |
| `duckdb` | `dbt-duckdb==1.11.1` |
| `postgres` | `dbt-postgres==1.11.0` |
| `redshift` | `dbt-redshift==1.11.2` |
| `snowflake` | `dbt-snowflake==1.12.5` |
| `spark` | `dbt-spark==1.11.1` |
| `trino` | `dbt-trino==1.11.0` |

dbt-core is pinned at `dbt-core==1.11.17`. An adapter that is not in the table, `glue` for one, runs in a container only when `DBT_ADAPTER_PACKAGE` or `DBT_DOCKER_IMAGE` is set. Without either, and once the AWS checks below pass, the build is refused with `forge has no pinned package for the dbt adapter 'glue', so it will not install one in a container. Install the adapter next to your dbt, or set DBT_ADAPTER_PACKAGE to an exact pin (for example dbt-<name>==1.2.3)`. Without Docker, a local dbt that lacks the adapter refuses the build too:

```text
❌ Unable to prepare dbt build 'marts': dbt executable '/venv/bin/dbt' has no 'athena' plugin. Install the adapter next to it (pip install 'dbt-athena-community==1.11.1'), set DBT_EXECUTABLE to a dbt that has it, or make Docker available.
```

**The variables.** Each takes only a pinned value, and refuses the rest before `docker` starts:

- `DBT_BOOTSTRAP_IMAGE` is the base image that dbt is installed into, pinned by digest (`name[:tag]@sha256:<64 hex digits>`). A tag is refused: `DBT_BOOTSTRAP_IMAGE='python:3.12-slim' names a tag, and a tag can move: pin it by digest (python:3.12-slim@sha256:<digest>, from `docker buildx imagetools inspect python:3.12-slim`)`.
- `DBT_ADAPTER_PACKAGE` is one or more exact requirements (`name==version`), separated by spaces or commas. They replace the adapter's pin, and forge adds `dbt-core==1.11.17` unless the list names dbt-core, which is how a build runs another dbt-core, v2 included. A range is refused: `DBT_ADAPTER_PACKAGE must list exact pins (name==version), not 'dbt-glue>=1.0': the dbt container installs only pinned packages`.
- `DBT_DOCKER_IMAGE` is a prebuilt image that has dbt, pinned by digest. forge installs nothing in it. A tag is refused as for the base image.

**AWS adapters.** The adapters `athena`, `glue` and `redshift` authenticate to AWS, and a container has no access to the host's AWS profiles: forge mounts the project and the profiles directory and nothing of `~/.aws`, and it does not pass in `AWS_PROFILE`, `AWS_DEFAULT_PROFILE`, `AWS_CONFIG_FILE`, `AWS_SHARED_CREDENTIALS_FILE`, `AWS_CA_BUNDLE` or the two token-file paths (`AWS_WEB_IDENTITY_TOKEN_FILE`, `AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE`). Before `docker` starts, forge refuses a build that would find no credentials: when the dbt profile names an AWS profile (`aws_profile_name` or `iam_profile`), and when neither the environment (`AWS_ACCESS_KEY_ID` with `AWS_SECRET_ACCESS_KEY`, or the container credentials URI) nor the dbt profile holds keys. A Redshift build that does not use IAM needs none. The first message names the profile's field and never its value, and both give the two ways out:

```text
❌ Unable to prepare dbt build 'marts': the local dbt has no 'athena' plugin, so this build would run in a container, and the dbt profile names an AWS profile (aws_profile_name), which a container cannot read. Install the adapter next to dbt (pip install 'dbt-athena-community==1.11.1'), or export that profile's short-lived keys (eval "$(aws configure export-credentials --profile <that profile> --format env)") and run without naming a profile (unset AWS_PROFILE, or drop aws_profile_name from the dbt profile)
```

```text
❌ Unable to prepare dbt build 'marts': the local dbt has no 'athena' plugin, so this build would run in a container, and neither the environment nor the dbt profile holds AWS keys, and a container cannot read the host's AWS profiles. Install the adapter next to dbt (pip install 'dbt-athena-community==1.11.1'), or export short-lived keys (eval "$(aws configure export-credentials --format env)")
```

These outputs are from forge-cli's dbt runner, the code `fluid apply` calls for a dbt build, with a stand-in for the local dbt (its `--version` output) and for `docker`: no container ran and no AWS call was made. The project's path is `<project>`.

#### Where the dbt profile comes from

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* `fluid apply` takes the `profiles.yml` for a dbt build from the first of these that applies:

1. The `DBT_PROFILES_DIR` in your environment, if it is set, wherever it points. A project `.env` cannot set it; see [What a project's `.env` may set](../advanced/project-dotenv-trust.md).
2. A `profiles.yml` in the dbt project's `config/dbt/` directory, then one at the dbt project's root.
3. A profile forge writes, for the platforms it writes one for.
4. Otherwise dbt reads `profiles.yml` in its working directory, which is the contract's directory.

A `profiles.yml` the project supplies (steps 2 and 4) must resolve to a file inside the project, with symlinks followed. The project is the contract's directory. For a `hybrid-reference` or `shared-reference` build it is the outermost enclosing repository root, except that a root holding your home directory does not count: the nearest repository around the contract stands in when it does not hold your home directory, and the contract's directory otherwise. When step 4 applies and that file is not there, forge leaves it to dbt, which then reads `~/.dbt/profiles.yml`, your own. Anything else, such as a committed link to `~/.dbt/profiles.yml`, is refused before dbt starts and before a profile is written. This is the message for a `profiles.yml` that links out of the project:

```text
❌ build 'garden_beds' reads its dbt profile from outside the project (profiles.yml)
   why: A dbt profile chooses the host dbt connects to and the credentials it sends there, so a profile outside the project or bundle is not the project's to choose.
   fix: Keep profiles.yml inside the project as a file of its own, not a link to one elsewhere, or export DBT_PROFILES_DIR in the shell or CI environment that runs the build to use a profile kept outside it.
```

Through 0.44.0 a profile that linked out of the project was used.

#### Secrets in the profile forge writes

*(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* For Snowflake, Redshift, PostgreSQL and Databricks, the profile forge writes (step 3 above) holds no secret. It names each one with dbt's `env_var()`, and dbt reads the variable when it runs, in the environment the build runs in. That covers the Snowflake password, key passphrase and OAuth token, the Redshift and PostgreSQL passwords and the Databricks token. A dbt that runs in a container gets the `SNOWFLAKE_*`, `REDSHIFT_*` and `DATABRICKS_*` variables, and `PGPASSWORD`, by name, so each reference resolves there too. Through 0.50.1 the profile held the value itself, in a temporary file.

For Snowflake the profile signs in one way, chosen as the provider's own connection chooses. The first row whose variable is set in the environment applies, and a blank variable counts as unset:

| | Set in the environment | The profile holds |
| --- | --- | --- |
| 1 | `SNOWFLAKE_AUTHENTICATOR=WORKLOAD_IDENTITY` | `authenticator: workload_identity`, and `workload_identity_provider` when `SNOWFLAKE_WORKLOAD_IDENTITY_PROVIDER` is set. No secret. |
| 2 | `SNOWFLAKE_PRIVATE_KEY_PATH` | `private_key_path`, and `private_key_passphrase` as an `env_var()` when `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE` is set. |
| 3 | `SNOWFLAKE_OAUTH_TOKEN` | `authenticator: oauth`, and `token` as an `env_var()`. |
| 4 | `SNOWFLAKE_AUTHENTICATOR` set to another value than `snowflake` | That `authenticator`, and `password` as an `env_var()` when `SNOWFLAKE_PASSWORD` is set. |
| 5 | `SNOWFLAKE_PASSWORD` | `password` as an `env_var()`. |

With a password and no other sign-in set, and a dbt project that names no profile, the profile `fluid apply` builds is:

```yaml
default:
  target: dev
  outputs:
    dev:
      type: snowflake
      account: myorg-myaccount
      user: SVC_LOANS
      database: LIBRARY
      warehouse: LIBRARY_WH
      schema: LENDING
      threads: 4
      role: LIBRARY_LOADER
      password: '{{ env_var(''SNOWFLAKE_PASSWORD'') }}'
```

Through 0.50.1 the last line held the password itself. With a key file, `private_key_path` is the path, and the passphrase is `private_key_passphrase: '{{ env_var(''SNOWFLAKE_PRIVATE_KEY_PASSPHRASE'') }}'`. A key file is a path on this machine, so a dbt that runs in a container cannot read it. There the same key goes in by its text, as PEM or as base64 of the DER key: set `SNOWFLAKE_PRIVATE_KEY`, and the profile holds `private_key: '{{ env_var(''SNOWFLAKE_PRIVATE_KEY'') }}'` in place of the path. In a container, with a key file and no `SNOWFLAKE_PRIVATE_KEY`, the build is refused before dbt starts:

```text
❌ build 'loans_model' signs in to Snowflake with the key file SNOWFLAKE_PRIVATE_KEY_PATH names, and dbt runs in a container
   why: No dbt with the Snowflake adapter answered on this machine, so dbt runs in a container, which receives the environment by name but not the files of this machine: the key file is not there.
   fix: Set SNOWFLAKE_PRIVATE_KEY to the key's text (PEM, or base64 of the DER key); it reaches the container as a variable and the profile names it, never writes it. Or install dbt-snowflake here (pip install dbt-snowflake) so dbt runs on this machine.
```

*(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* The `profiles.yml` that `fluid generate transformation` writes takes the password and the key-pair variables of the table above, side by side, and none of the OAuth, authenticator or workload identity ones. Each is an `env_var()` with an empty default, so whichever of the two sign-ins the environment holds is the one dbt uses. dbt refuses a key file and a key text together, so `private_key` stays empty while `SNOWFLAKE_PRIVATE_KEY_PATH` is set. Through 0.50.1 the file held a password reference with no default and no key-pair field, so a key-pair user had to edit it:

```yaml
...
loans:
  target: dev
  outputs:
    dev:
      type: snowflake
      account: '{{ env_var(''SNOWFLAKE_ACCOUNT'') }}'
      user: '{{ env_var(''SNOWFLAKE_USER'') }}'
      password: '{{ env_var(''SNOWFLAKE_PASSWORD'', '''') }}'
      private_key_path: '{{ env_var(''SNOWFLAKE_PRIVATE_KEY_PATH'', '''') }}'
      private_key: '{{ '''' if env_var(''SNOWFLAKE_PRIVATE_KEY_PATH'', '''') else
        env_var(''SNOWFLAKE_PRIVATE_KEY'', '''') }}'
      private_key_passphrase: '{{ env_var(''SNOWFLAKE_PRIVATE_KEY_PASSPHRASE'', '''')
        }}'
      role: '{{ env_var(''SNOWFLAKE_ROLE'') }}'
      database: '{{ env_var(''SNOWFLAKE_DATABASE'') }}'
      warehouse: '{{ env_var(''SNOWFLAKE_WAREHOUSE'') }}'
      schema: LENDING
      threads: 4
```

#### The DuckDB database path

*(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* A `dbt-duckdb` build on the local platform names its database in `execution.runtime.resources.path`. With no path, the profile forge writes (step 3 above) uses `<dbt project>/target/dev.duckdb`, and forge makes that `target/` directory before dbt starts. A dry run makes nothing. A build that runs in a container keeps the relative `target/dev.duckdb`, because its working directory is the mounted project.

Through 0.45.0 the default was `target/dev.duckdb` under the contract's directory, where dbt runs. A dbt project in a folder of its own has its `target/` there. DuckDB creates the file but not the directories above it, so the first query failed. This build has a one-model project in `dbt/` and names no path:

```yaml
builds:
  - id: beds_dbt
    pattern: hybrid-reference
    engine: dbt-duckdb
    repository: ./dbt
    properties:
      model: beds
    execution:
      trigger:
        type: manual
      runtime:
        platform: local
    outputs: [beds]
```

```bash
fluid apply contract.fluid.yaml --mode amend-and-build --build-id beds_dbt --yes
```

On 0.45.0 the command exits 1, and dbt reports this, with the contract's directory shortened:

```text
IO Error: Cannot open file "<contract dir>/target/dev.duckdb": No such file or directory
```

On `main` it exits 0 with `Done. PASS=1 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=1`, and writes `<contract dir>/dbt/target/dev.duckdb`.

A path the contract names is a file that DuckDB creates or overwrites, so forge checks it before it makes any directory. It must resolve inside the project, as defined above, with `~` and symlinks followed, or inside a directory listed in `FLUID_DUCKDB_ALLOWED_DIRS`. Set that variable in the shell or the CI environment that runs the build: a project `.env` cannot set it (see [What a project's `.env` may set](../advanced/project-dotenv-trust.md)). What happens to each value:

| `path` | Result |
| --- | --- |
| Inside the project, such as `db/garden/beds.duckdb`, read from the contract's directory when relative | Used, and the directories above the file are made. |
| Inside a directory in `FLUID_DUCKDB_ALLOWED_DIRS` | Used. |
| `:memory:` | Used. No file is written. A named one, `:memory:name`, passes forge's check, but dbt-duckdb 1.11.1 then stops with `Catalog Error: ":memory:name" is not a catalog or schema`, on 0.45.0 as well. |
| `md:<name>` | A MotherDuck database. Export `motherduck_token` in the environment that runs the build. |
| Anywhere else on the machine | Refused, with the field named. |
| A URL, or a `name:` prefix that DuckDB reads as an extension, such as `s3://...` or `sqlite:x.db` | Refused. |
| `md:<name>` with options, such as `?motherduck_token=...` | Refused, because the connection string can carry the token. |
| A path with `{{`, `{%` or `{#` | Refused. dbt renders every profile value as Jinja after forge has checked the path, so `{{ '..' }}` would become `..`. A `{{ env.NAME }}` is filled in by forge first, and still works. |
| A `{{ env.NAME }}` for a variable named like a credential (`..._PASSWORD`, `..._TOKEN`, `..._KEY` and the other names forge treats as secrets), or a path that holds a credential's value | Refused. dbt prints the path in its errors and logs, and forge records it. |
| More than 1024 characters | Refused, before the environment is looked at. |

A refusal stops `fluid apply` with exit 1 before dbt starts, in a dry run too, and the log then carries `dbt_profile_refused build_id=beds_dbt code=DbtProfileError`. `fluid validate` does not read the field. The message names the field and the variable, never the value. These two came from the build above, with `path` set to `../outside.duckdb`, and to `"{{ env.GARDEN_DB_PASSWORD }}"` with that variable set:

```text
❌ build 'beds_dbt' names a DuckDB database outside its project (execution.runtime.resources.path)
   why: dbt creates that file, so a path the contract names would choose which file on this machine is created or overwritten (a leading ~ and symlinks count).
   fix: Keep the database file inside the project (leave the path out for target/dev.duckdb under the dbt project), list its directory in FLUID_DUCKDB_ALLOWED_DIRS in the shell or CI environment that runs the build, or export DBT_PROFILES_DIR there to use a profile kept outside it.
```

```text
❌ build 'beds_dbt' reads GARDEN_DB_PASSWORD, which looks like a credential (execution.runtime.resources.path)
   why: The database path is printed in dbt's errors and run logs and recorded in the apply log, and a MotherDuck name is sent to the service, so a credential in it would be disclosed.
   fix: Name the location with a variable outside the password/secret/token/key family, or leave the path out for target/dev.duckdb under the dbt project; for MotherDuck write md:<database> and export motherduck_token in the environment that runs the build.
```

A build that kept its file outside the project has three ways on: move the file into the project, list its directory in `FLUID_DUCKDB_ALLOWED_DIRS`, or export `DBT_PROFILES_DIR` to use a profile of your own (step 1 above). These outputs ran on forge-cli `main` with dbt-core 1.11.17 and dbt-duckdb 1.11.1, on a project that was not in a Git repository, so its project was the contract's directory. `md:<name>` was checked only as far as the profile forge writes, which names `md:garden`: no MotherDuck database was reached. That a container run keeps the relative default rests on forge-cli's own tests, since no container was run.

#### Mesh hub

```bash
fluid generate transformation dbt.fluid.yaml -o gen_mesh --mesh-hub central_hub
```

writes `dependencies.yml`:

```yaml
projects:
- name: central_hub
packages:
- package: dbt-labs/dbt_utils
  version:
  - '>=1.4.0'
  - <1.5.0
```

dbt does not allow `packages.yml` and `dependencies.yml` in one project, so the package pins that `packages.yml` would carry are folded into `dependencies.yml`, and no `packages.yml` is written. `--dbt-validate` runs `dbt deps` before `dbt parse` when either file exists and `dbt_packages/` does not.

#### Errors

Before it writes a file, the generator resolves each generated path and checks it against the output directory. A contract field that becomes a filename, such as `builds[].properties.stages[].name`, passes `fluid validate` with any string, so it can hold a path:

```text
generated_path_outside_output_dir: {'path': '01_../../../../ESCAPED.sql', 'output_dir': 'gen_evil', 'hint': "A generated file path escapes the output directory. This normally means a contract field that becomes a filename (e.g. builds[].properties.stages[].name) contains path separators or '..'."}
```

The command exits 1 and writes nothing. `generated_path_collision` is the same refusal for two keys that resolve to one file (`02_z/../01_a.sql` normalises onto `01_a.sql`), which would otherwise leave one stage's SQL silently replaced. Both checks run before any engine writes a file. Stage names become filenames: keep path separators and `..` out of them.

### `fluid generate dbt-tests`

Read the contract's `exposes[].contract.dq.rules[]` and emit a dbt `schema.yml` so your data-quality rules run as native dbt tests.

```bash
fluid generate dbt-tests
fluid generate dbt-tests contract.fluid.yaml -o dbt/models/schema.yml
fluid generate dbt-tests --env prod
```

Key options:

| Option | Description |
| --- | --- |
| `contract` | Contract path. Defaults to `contract.fluid.yaml` in the current directory. |
| `--out`, `-o` | Output path for the dbt `schema.yml` (default `./schema.yml`). Drop it into your dbt project's `models/<schema>/` directory. |
| `--env` | Environment overlay (`dev` / `test` / `prod`). |
| `--dbt-tests-key {auto,tests,data_tests}` | Which YAML key the tests attach under; same rule as [`generate transformation`](#fluid-generate-transformation). Default `auto`, also `$FLUID_DBT_TESTS_KEY`. |
| `--macros-dir DIR` | *(since 0.33.0, [forge-cli #991](https://github.com/Agenticstiger/forge-cli/pull/991))* Where the `fluid_rule` macro goes, as `DIR/fluid/fluid_rule.sql`. Default: the first `macro-paths` entry of the nearest `dbt_project.yml` above `--out`, or `macros` when it names none. A relative `DIR` is relative to the current directory. Only a contract that declares rules uses it. See [Declared rules as dbt tests](#declared-rules-as-dbt-tests). *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* It is also where `fluid_unique_combination.sql` goes, for a uniqueness rule over several columns: see [A uniqueness rule over several columns](#a-uniqueness-rule-over-several-columns). *(since 0.57.0)* And `fluid_accepted_share.sql`, for a `valid_values` rule with a threshold. |
| `--coverage` | *(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))* Prints which declared rules each engine can run, and why not where one cannot. See [Which engines run each rule](#which-engines-run-each-rule). |
| `--coverage-out PATH` | *(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))* Writes the same report as JSON to `PATH`. Missing parent directories are created. |
| `--require-rule ID` | *(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))* Repeatable. Fails, and writes no tests, when a selected adapter cannot run that rule, or nothing tests it (a placeholder declaration with no bound). |
| `--require-all-rules` | *(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))* The same check for every declared rule that has something to test. |
| `--adapter TYPE` | *(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))* Repeatable. An adapter the required rules must run on: `duckdb`, `snowflake`, `bigquery`, `databricks`, `spark`, `postgres`, `athena` or `trino`. Default: the adapter of each platform the exposes bind to (never `spark` or `trino`: name those with `--adapter`), or all eight when none maps to one. It changes nothing without a requirement. |

- *(since 0.58.0)* **Allowed values.** A `valid_values` rule that names no values takes them from its column: its `enum` validationRule, where `|` or a comma separates the values, or the levels of its `enum(...)` type. When the column declares a pattern, a range or a reference, no list says it: the rule is left out with a warning, and `fluid test` still checks it. For a contract of FLUID 0.7, a rule with no values anywhere keeps a failing `fluid_valid_values_<column>` test. For a contract of 0.8.0 the tests say a rule as [`fluid test` measures it](./test.md#quality-rules-of-0-8-0), or leave it out and say so.
- **Column-level rules** map to dbt's built-in tests — `not_null`, `unique`, `accepted_values` — with `dbt-utils` placeholders emitted for rules that have no native dbt equivalent.
- **Model-level rules** map to `dbt-utils`: `anomaly_detection` / `drift_detection` rules become `dbt-utils` expressions, and a `freshness` rule becomes `dbt_utils.recency`.
- *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A `type: condition` rule becomes one `fluid_rule` test named `fluid_<rule id>`, as an invariant does, and a Databricks dbt job writes it as one test too. See [Condition rules](./test.md#condition-rules). 
- The generated `dbt-utils`-based tests require the `dbt-utils` package to be installed in your dbt project.
- A generated file starts with `# managed-by: fluid`. Re-running the command regenerates a file that has the header, so edits to it are lost. A file without the header is not overwritten: the command fails with `dbt_tests_refusing_overwrite` and tells you to delete the file or pick another `--out`.

#### A uniqueness rule over several columns

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `uniqueness` rule whose `selector` lists several columns becomes one model-level test, `fluid_unique_combination`, whose `key_columns` are those columns. The command writes the macro the test calls to `<macro folder>/fluid/fluid_unique_combination.sql`, beside the `schema.yml`, and no `dbt_utils` is needed. For a rule with `selector: "site_id,changed_at"` on an expose `sites`, in a project with a `dbt_project.yml` above `--out`:

```bash
fluid generate dbt-tests contract.fluid.yaml -o dbtproj/models/schema.yml
```

The `schema.yml`, without its two header comment lines:

```yaml
version: 2
models:
- name: sites
  description: ''
  data_tests:
  - fluid_unique_combination:
      key_columns:
      - site_id
      - changed_at
  columns:
  - name: site_id
  - name: changed_at
  - name: name
```

```sql
-- managed-by: fluid
-- Written by fluid from a contract's uniqueness rule over several columns: the combination of
-- the key columns must be unique. A row with a NULL in any key column is not counted, as
-- fluid test and SodaCL's duplicate_count leave it out. A row returned is a failure.
-- The names are written as they are, as dbt's own unique test and dbt_utils write them: a quoted
-- lower-case name does not find the upper-case column Snowflake folds an unquoted one to.
{% test fluid_unique_combination(model, key_columns) %}
select
  {%- for column in key_columns %} {{ column }},{% endfor %} count(*) as n
from {{ model }}
where
  {%- for column in key_columns %} {{ column }} is not null
  {%- if not loop.last %} and{% endif %}{% endfor %}
group by
  {%- for column in key_columns %} {{ column }}{% if not loop.last %},{% endif %}{% endfor %}
having count(*) > 1
{% endtest %}
```

The macro file starts with `-- managed-by: fluid`, and a run replaces it, or refuses to overwrite a file of that name that lacks the line, as for the `fluid_rule` macro. A row with a NULL in any key column is not counted. On dbt-core 1.11.17 with dbt-duckdb 1.11.1, on a model of four rows with `S1,2026-01-01` twice and `S3` with no date, the test failed with `Got 1 result, configured to fail if != 0`. With the repeated key made unique, and two rows of `S3` with no date, it passed. The macro writes the column names bare, as dbt's own `unique` test does. It was not run on Snowflake. Through 0.45.0 the command wrote a column named `site_id,changed_at` with the `unique` test, which names no column.

With no `dbt_project.yml` above `--out` and no `--macros-dir`, the command stops before it writes anything:

```text
❌ dbt_tests_no_macro_dir  [ERR_DBT_TESTS_NO_MACRO_DIR]
  path: dbtout/schema.yml
  detail: the contract declares a uniqueness rule over several columns, which runs as the fluid_unique_combination dbt test, and no dbt_project.yml was found above dbtout/schema.yml to put its macro in. Pass --macros-dir <your project's macro folder>, or write --out inside the project.
```

#### An accuracy rule over several columns

*(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* An `accuracy` rule whose `selector` lists several columns becomes one test on each column. Through 0.46.0 the command wrote one test on a column named after the whole list, which names no column of the model. For a rule with `selector: "run_hours,weight_kg"`, `operator: ">="` and `threshold: 0`, on an expose `readings`, 0.46.0 wrote this entry among the model's columns:

```yaml
  columns:
  - name: run_hours,weight_kg
    data_tests:
    - dbt_utils.expression_is_true:
        expression: '>= 0'
```

and now each column the rule lists gets its own test:

```yaml
  columns:
  - name: run_hours
    data_tests:
    - dbt_utils.expression_is_true:
        expression: '>= 0'
  - name: weight_kg
    data_tests:
    - dbt_utils.expression_is_true:
        expression: '>= 0'
```

*(since 0.54.0, [forge-cli #1485](https://github.com/Agenticstiger/forge-cli/pull/1485))* Two different tests of one generated `schema.yml` never share a name. dbt names a test after its model and arguments and writes each run of characters other than letters, digits and `_` as one `_`, so `>= -90` and `<= 90` on one column get one name, and with `store_failures` on, `dbt parse` refuses the project. In that case `fluid generate dbt-tests`, and the dbt project `fluid` generates, give the second test a `name:` of its own, which ends in a short hash. The first test, and every test whose name no other test has, keep the name dbt gives them. The two tests above are on different columns, so neither gets a `name:`.

A name an `accuracy` list holds passes the same identifier rule a uniqueness key does, or the whole rule gets the failing test below. A rule that cannot run as a bound gets a test on the model that fails, so it never reads green: `fluid_accuracy_columns_<rule id>` for an `accuracy` rule over a column the schema declares as text, date, time, timestamp, boolean or binary, or with an empty element in its list, and `fluid_anomaly_detection_columns_<rule id>` for an `anomaly_detection` rule over several columns, or over one column of those types ([Rules that are not executed](./test.md#rules-that-are-not-executed)). *(since 0.50.0, [forge-cli #1291](https://github.com/Agenticstiger/forge-cli/pull/1291))* An `anomaly_detection` rule that names a `window` gets `fluid_anomaly_detection_window_<rule id>`, which fails in the same way ([A rule that names a window](./test.md#a-rule-that-names-a-window)). For an `accuracy` rule `class_weight_bound` over `class,weight_kg`, where `class` is text, and an `anomaly_detection` rule `readings_monotonic` over several columns:

```yaml
  data_tests:
  - fluid_accuracy_columns_class_weight_bound
  - fluid_anomaly_detection_columns_readings_monotonic
```

The command writes no macro for these two. `dbt parse` accepts them, and `dbt test` stops each one on purpose, as it does for a test that calls a macro nobody wrote:

```text
Compilation Error in test fluid_accuracy_columns_class_weight_bound_readings_ (models/schema.yml)
  'test_fluid_accuracy_columns_class_weight_bound' is undefined. This can happen when calling a macro that does not exist. Check for typos and/or install package dependencies with "dbt deps".
```

On dbt-core 1.11.17 with dbt-duckdb 1.11.1 and dbt-utils 1.4.2, on a model of four rows, `dbt test` passed the tests on `run_hours` and `weight_kg`, and ended in an error for each of the two tests on the model. With `weight_kg` below zero in one row, the test on `weight_kg` failed with `Got 1 result, configured to fail if != 0` and the test on `run_hours` passed, so each split test checks its own column. `dbt parse` on the same project exited `0`, so a gate that only parses the project passes the two tests. It was not run on another adapter.

*(since 0.47.0, [forge-cli #1247](https://github.com/Agenticstiger/forge-cli/pull/1247))* Some `fluid_*` tests on a model have no macro: each stands for a rule dbt cannot test, so it fails when it runs. The two above are such tests, and so is the older `fluid_uniqueness_key`. Each now ends in its rule's id, `fluid_<kind>_<rule id>`, with the id cleaned to letters, digits and `_`, and numbered `_2`, `_3` when two ids give one name, so no two of them share a name. Through 0.46.0 two older ones of one kind, two `fluid_uniqueness_key` for example, did share one: `dbt parse` stopped with `dbt found two data_tests with the name ...`, and no test in the project ran. Tests that have a macro, such as `fluid_unique_combination` and `fluid_rule`, keep their names, and so do tests on a column.

#### Declared rules as dbt tests

*(since 0.33.0, [forge-cli #991](https://github.com/Agenticstiger/forge-cli/pull/991))*

On a `fluidVersion: 0.7.7` contract, the command also writes the rules the contract declares in [Rules about valid data](../concepts/data-rules.md). Each invariant, identifier format, bounded placeholder declaration, shared column and shared attribute becomes one model-level `fluid_rule` test on the model of the expose that declares it. A placeholder declaration with no operator is not bounded, and gets no test. The test is named `fluid_` plus the rule's id, with each character outside letters, digits and `_` turned into `_` and a repeated name given `_2`, `_3`: `fluid_gross_from_net` for an invariant, `fluid_product_code_identifierFormat` and `fluid_product_code_placeholders` for a column, `fluid_account_status` for a shared column of the `account` relationship, and `fluid_customer_segment_orders_segment` for the `segment` column of `orders` in the shared attribute `customer_segment`. A dependency with `bothWays` writes a second test with `_reverse` added. A contract of an earlier version gets no `fluid_rule` test and no macro.

The tests need the `fluid_rule` macro, which the command writes to `<macro folder>/fluid/fluid_rule.sql` in the same run. For a project whose `dbt_project.yml` names no `macro-paths`:

```text
dbt/
├── dbt_project.yml
├── macros/fluid/fluid_rule.sql
└── models/schema.yml          # fluid generate dbt-tests -o dbt/models/schema.yml
```

```bash
fluid generate dbt-tests contract.fluid.yaml -o dbt/models/schema.yml
fluid generate dbt-tests contract.fluid.yaml -o schema.yml --macros-dir dbt/macros   # --out is outside the project
```

The macro file starts with `-- managed-by: fluid`. A run replaces a macro file that starts with it and never one that does not: it fails with `dbt_tests_refusing_overwrite` and `refusing to overwrite <path>: it is not managed by fluid (missing the '-- managed-by: fluid' first line). Delete it or pass another --macros-dir.`, before it writes `schema.yml`. Three more refusals are `dbt_tests_no_macro_dir`: no `dbt_project.yml` above `--out`, a `dbt_project.yml` that cannot be read, and a first `macro-paths` entry that is absolute or has `..` in it. The first and the last name `--macros-dir` as the way out. None of them writes a file. *(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* The macro folder `dbt_project.yml` names is checked as the file system resolves it, and one that resolves outside the project is a fourth `dbt_tests_no_macro_dir` refusal that names `--macros-dir`. A `--macros-dir` is used as given.

**One project, every adapter.** Each test carries the SQL of the rule for each adapter forge writes, and the macro picks the one for `target.type`: `duckdb`, `snowflake`, `bigquery`, `databricks`, `spark`, `postgres`, `athena` and `trino`. A project that tests on DuckDB locally runs the same tests on Athena in production. On an adapter the rule has no SQL for, the test fails when it runs, with an error that names the rule and the adapter, and `dbt parse` still succeeds. The command warns at generation which adapters those are. A rule that no adapter can run is logged as a warning with its reason, gets no test, and is not approximated. `fluid validate` says what to change.

**The band is compared exactly.** With `unit: rows` the test compares the violating rows with the bound. With `unit: percent` it compares `100 * violating` with `value * covered`, so a boundary row is never lost to a division. `severity: error` fails the test, and `warning` and `info` warn.

**Placeholders.** A column's placeholder values and prefixes are exempt from the column's own `accepted_values` and range tests, through a `where` config with one branch for each SQL dialect (`spark` shares the branch of `databricks`, and `trino` that of `athena`). An adapter with no branch keeps every row. A column name, placeholder value or prefix that holds a backslash gets no `where`, so its placeholders are not exempt.

**Contract text is data.** dbt renders a test's arguments as Jinja, and it evaluates one that looks like `env_var(...)` even without braces. Every piece of contract text in a `fluid_rule` test is written as a Jinja string literal of itself, so an invariant id of `{{ exceptions.raise_compiler_error(env_var('HOME')) }}` stays the text. The rest of `schema.yml` follows the same rule: a column name, description, enum value or test argument that holds `{{`, `{%` or `{#`, or looks like a call to `env_var`, `var`, `source` or `doc`, or to `ref` with anything but a plain model name, is written as a literal, and any other string is written as before. `ref('orders')` is left as it is.

#### Which engines run each rule

*(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))*

`--coverage` prints one row for each declared rule and one column for each engine forge writes SQL for, before it generates anything else, and the command then carries on and writes its files:

```text
rule                     expose    duckdb  snowflake  bigquery  databricks  postgres  athena
-----------------------  --------  ------  ---------  --------  ----------  --------  ------
gross_from_net           invoices  yes     yes        yes       yes         yes       yes   
bad                      invoices  no      no         no        no          no        no    
group_name.placeholders  invoices  -       -          -         -           -         -     

yes: runs exactly; no: not run (reason below); -: declared, nothing to test

Why not:
  bad (invoices) on every engine: the validator refuses it (... FLUID SQL/1 has no pattern matching ...)
  group_name.placeholders (invoices) on every engine: declared, and no operator bounds it
```

`yes` is a rule the engine runs exactly. `no` is a rule it cannot run, with the reason below the table: the validator refuses the rule, or a construct has no exact SQL on that engine. `-` is a placeholder declaration that no operator bounds, so there is nothing to test. `spark` uses the SQL of `databricks`, and `trino` that of `athena`, so they have no column. A contract that declares no rules, or declares them below `fluidVersion` 0.7.7, prints `No declared rules about valid data (exposes[].contract.invariants[] and friends).`

`--coverage-out PATH` writes the same report as JSON: `engines`, the list of engines, and `rules`, one object for each rule with `id`, `expose`, `kind`, `column` and `engines`. Each engine entry has a `status` (`executable`, `unsupported` or `skipped`) and, where there is one, a `reason`.

**Rules that must run.** `--require-rule ID` (repeatable) and `--require-all-rules` turn the report into a gate. The `ID` is the first column of the table. The command stops before it writes `schema.yml` or the macro, with `exit 1` and one of these errors:

| Error | Raised when |
| --- | --- |
| `dbt_tests_required_rule_unsupported` | A selected adapter cannot run a required rule, or a rule named by `--require-rule` has nothing to test (a placeholder declaration with no bound). The message lists each one as `<rule> on <adapter>: <reason>`. `--require-all-rules` passes over declarations with nothing to test |
| `dbt_tests_unknown_required_rule` | `--require-rule` names an id the contract does not declare. The message lists the declared ids |
| `dbt_tests_unknown_adapter` | `--adapter` names a type forge writes no SQL for. The message lists the eight |
| `dbt_tests_rules_need_preview` | The contract declares rules about valid data below `fluidVersion` 0.7.7, where none of them runs, so no requirement can be met |

```bash
fluid generate dbt-tests contract.fluid.yaml -o dbt/models/schema.yml \
  --require-rule gross_from_net --adapter snowflake --adapter athena
fluid generate dbt-tests contract.fluid.yaml -o dbt/models/schema.yml --require-all-rules
```

A coverage file asked for with `--coverage-out` is written before the requirement is checked, so a refused run still leaves it.

No dbt was available to run `dbt test` on a generated project. The generated YAML and its quoting come from the CLI's output, read back with a YAML and a Jinja parser.

After generating, run `dbt test` in your dbt project to execute the rules.

### `fluid generate schedule`

Generate orchestration artifacts: Airflow DAGs, Dagster pipelines or Prefect flows. The scheduler is read from `orchestration.engine`, or set with `--scheduler`.

*(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* A task with `accessControl.approvalRequired: true` is [not scheduled](../advanced/airflow.md#a-task-that-asks-for-an-approval).

*(since 0.58.0)* A column of a Snowflake `create_table` task has to name one data type. A type with more behind it, such as `NUMBER(10,2) default 0`, exits `1` and names the task and the column. Put a default or another clause into the statement of an `execute_sql` task.

*(from 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* Dagster and Prefect files hold only what these engines can run. The command exits `1` and names each task it cannot run: a `bash`, `python` or `sensor` entry, any other action than those below, a query without `params.query` (on BigQuery and Snowflake `params.sql` works too), a dataset without `params.dataset_id`, a dbt build, and builds beside an `orchestration` section that names no tasks. `providerActions` are not scheduled: with nothing else to schedule the command exits `1`.

*(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554) and [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* The `provider_action` tasks these engines run (0.55.0 ran BigQuery `create_dataset`, `query` and `run_query` only). Both check the result of each task, and each writes the same code as [`fluid export`](./export.md) with that engine for the same settings. File names differ, and so can the account and region that each command reads.

- **GCP:** `bigquery.create_dataset`, `query` and `run_query`, `gcs` or `storage` `create_bucket` and `ensure_bucket`, and `pubsub.create_topic`.
- **AWS:** `s3.create_bucket` and `ensure_bucket`, `glue.create_database` and `ensure_database`, `athena.query`, `run_query` and `execute_query`, and `lambda.invoke`. Prefect also runs `redshift.execute_sql`.
- **Snowflake:** `query`, `run_query`, `execute_sql`, `execute` and `run` of `sql`, `query` or `snowflake`, with their SQL.

A Prefect file is a Prefect 3 flow (3.2 or later). Make every Prefect file from an earlier release again.

*(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))* For `orchestration.tasks`, the cloud, project and region come from `exposes[].binding`. A top-level `provider`, where one is written, wins, and the environment then comes before the bindings. Without one, exposes bound to two clouds are refused, and so are two projects or regions that nothing overrides. For Dagster and Prefect the command asks for a GCP project, an AWS region, or a Snowflake account, database or warehouse that nothing names, and for a GCP region when a task makes a dataset or a bucket without `params.location`. There the Snowflake account is only your `SNOWFLAKE_ACCOUNT`. An Airflow DAG of these tasks, without a written `provider`, also stops when no AWS region is named, or no GCP region for a task that makes a dataset or a bucket without `params.location`. The GCP project of your credentials is not used.

*(since 0.56.0, [forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560))* A schedule or timezone that cannot be read stops the command, and no file is written. `fluid validate` only warns about it unless you pass `--strict`. For the tasks of the `orchestration` section, `schedule: manual` or `none` means no schedule, and tasks with no schedule still run nightly at 02:00, which the command says. `orchestration.dagConfig.schedule` counts for Airflow too.

*(since 0.56.0, [forge-cli #1565](https://github.com/Agenticstiger/forge-cli/pull/1565))* An id that starts with a digit keeps it in the file name and DAG id, with `task_` in front. Delete the old file, or Airflow runs the tasks twice. A contract with scheduled builds refuses such an id. `--overwrite` no longer replaces the schedule of another contract: the command exits `1` and names both.

```bash
fluid generate schedule contract.fluid.yaml --scheduler airflow -o dags
fluid generate schedule contracts/orders/contract.fluid.yaml --env aws
fluid generate schedule --list
```

Key options:

- `contract`
- `--output`, `-o` — output directory (default `./dags`, `./pipelines` or `./flows`, by scheduler)
- `--scheduler` — `airflow`, `dagster` or `prefect`
- `--overwrite` — overwrite an existing output directory. *(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* For a `fluid apply` DAG it also removes stale DAG files, as the build-graph list below says.
- `--env` — environment overlay. For a `fluid apply` DAG it is also the `--env` each scheduled run passes to `fluid apply`.
- `--contract-path PATH` — the contract's path relative to `$FLUID_PROJECT_DIR` on the Airflow worker, for a `fluid apply` DAG. Default: the `contract` argument relative to the current directory.
- `--dag-id ID`, `--schedule SCHEDULE` — *(since 0.31.0, [forge-cli #923](https://github.com/Agenticstiger/forge-cli/pull/923))* Override the DAG id and the schedule (a cron expression or an Airflow keyword) of the one DAG rendered from an `orchestration` section. The contract id stays in the DAG's header and tags. A DAG that comes from a scheduled build takes both from its trigger, so these options are refused there, with `generate_schedule_override_not_supported` and exit 2.
- *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* `--task-release DIR` applies a sealed release in the task. 
- `--task-kind`, `--task-image`, `--task-project-dir`, `--task-env`, `--task-namespace`, `--task-secret`, `--task-service-account`, `--task-run-as-user`, `--task-verify-release`: *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* run each scheduled build in a container or a pod; see [Running each build in a container or a pod](#running-each-build-in-a-container-or-a-pod).
- `--list`, `--verbose`

Builds that declare `execution.trigger.schedule` (or `cron`) and no explicit `orchestration.tasks` get Airflow DAGs, with Airflow as the default engine. Each DAG task runs its build through `fluid apply --mode amend-and-build`:

```bash
fluid generate schedule sched.fluid.yaml --env aws -o dags_out
```

```text
Generated 1 files (airflow scheduler):

  dags_out/customer_360_pipeline_dag.py
```

The DAG's contents, its worker requirements and the environment it passes to fluid are on the [`generate artifacts`](./generate-artifacts.md#scheduled-builds) page. The DAG id carries the env: `<product>__<env>__<build>`.

*(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))* `generate schedule` also renders the build graph:

- Builds that `builds[].dependencies` link run in one DAG, one `fluid apply --build-id` task per build, each after the builds it names. A dependency's `condition` (`success`, `completion`, `always`) becomes the task's trigger rule (`all_success`, `all_done`, `always`).
- A build with `trigger.type: dataset` gets a DAG that runs when the datasets in `trigger.datasets` are updated (all of them, or any one with `datasetsOperator: any`). `schedule_and_dataset` runs on its cron and on those updates. A dataset is an Airflow asset URI, or `{productId, exposeId}` of an expose of the contract. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* `{productId, exposeId}` can name an expose of another product too.
- Each task declares the exposes its build writes as `outlets`, so another DAG's dataset trigger can start on them. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* Each expose also has a logical asset, `x-fluid://<productId>/<exposeId>`, with `/<env>` last for DAGs generated with `--env`, that every task writing the expose declares whatever its binding. Generate a producer and its consumers with the same `--env`.
- A cycle, a dependency on the build itself or on no build, and the other graph errors stop generation with `generate_schedule_invalid_schedule` and exit 2.
- A contract whose only builds are streams that `fluid apply` keeps running prints `No build needs a DAG` and writes no files. In 0.32.0 and earlier it printed `No scheduler engine specified` when the contract set no engine. *(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* A stream that declares `execution.retries` is the exception on Airflow: `generate schedule` writes it a keepalive DAG, whose one task runs `fluid apply --mode reconcile --build-id <stream> --yes` every 5 minutes. Prefect, Dagster and `fluid scaffold-composer` write nothing for it. See [Keeping a stream running](../advanced/airflow.md#keeping-a-stream-running).
- With `--overwrite`, DAG files an earlier run wrote into `-o` for the same product and env that the contract no longer makes are removed.
- *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* A build whose `execution.trigger.type` is `manual`, `event` or `timetable` gets no task, because nothing in a DAG could start it. When every build is of that kind, or runs outside a scheduler, the command writes no file and exits `0`, with `--scheduler` omitted too and with an `orchestration` block that names only an engine. This is the output for the `customer-360` template, whose one build is `manual`:

  ```text
  No build needs a DAG, so there is nothing to schedule: customer_360_pipeline has trigger.type: manual, so nothing schedules it. No files written. To get a DAG, give a build trigger.type: schedule with
  a cron, or declare orchestration.tasks.
  ```

  Through 0.50.1 such a build got a synthesized nightly task when it was the only kind of build in the contract. With a scheduled build beside it, 0.50.1 already left the manual build out of the DAG, without a note. On that template `--scheduler airflow` stopped with exit `1` (`1 task(s) name an action 'no provider' cannot render`), and with no engine or `--scheduler` the command printed `Set orchestration.engine in your contract, or use --scheduler.` and exited `1`.
- *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* When other builds do get a DAG, the command says which build is not in it, then writes the DAG and exits `0`:

  ```text
  Note: cleanup_by_hand is not in the DAG: its trigger.type is manual, so nothing schedules it.
  ```
- *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* The Airflow renderer makes operators of `provider_action` tasks only. A contract whose `orchestration.tasks` holds any other type, such as `bash` or `python`, is refused with exit `1` and no file. Each message names the task id and its type:

  ```text
  {"time": "...", "level": "ERROR", "name": "fluid.cli", "message": "[orchestration.tasks[say_hello].type] error: Task 'say_hello' has type 'bash', which the Airflow scheduler cannot render: it makes operators of provider_action tasks only, so the DAG would leave this task out and still run green"}
  {"time": "...", "level": "ERROR", "name": "fluid.cli", "message": "[orchestration.tasks[score].type] error: Task 'score' has type 'python', which the Airflow scheduler cannot render: it makes operators of provider_action tasks only, so the DAG would leave this task out and still run green"}
  ```

  Through 0.50.1 the renderer dropped a task of another type when the section also had a `provider_action` task, and wrote a DAG with no operator for it. *(since 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* `--scheduler dagster` and `--scheduler prefect` refuse these types too. `fluid validate` warns about such a task for the engine the contract names, so `--strict` fails. Render a `bash` or `python` task outside the DAG, or remove it.

The [Airflow integration](../advanced/airflow.md#build-graphs-and-dataset-triggers) has a worked example, the asset URI of each platform and the errors.

`generate schedule` writes the DAG file straight into `-o`, with no per-product directory. [`fluid schedule-sync`](./schedule-sync.md) with its default `--delete-scope product` refuses a directory that is not one directory per product, so write to `-o <dags-dir>/<product-id>/`; see [What gets deleted](./schedule-sync.md#what-gets-deleted). A DAG id that changed in 0.17.0 needs the one-time retirement of the old DAG described under [Upgrading from 0.16.7 and earlier](./schedule-sync.md#upgrading-from-0-16-7-and-earlier).

This is the promoted path for orchestration generation.

*(since 0.31.0, [forge-cli #923](https://github.com/Agenticstiger/forge-cli/pull/923))* One renderer writes every Airflow DAG a contract's `orchestration` section describes: `fluid generate schedule`, [`fluid generate-airflow`](./generate-airflow.md) and `fluid export --engine airflow` all call `fluid_build.schedulers.airflow.render_dag`, for AWS, GCP and Snowflake. See [`fluid generate-airflow`](./generate-airflow.md#what-it-writes) for what that changed, and the [Airflow integration](../advanced/airflow.md#scheduled-spark-builds) for a scheduled Spark build, which gets the standard `fluid apply` DAG.

`generate schedule` must run from the project directory when the contract has scheduled builds: a contract path outside the current directory stops with `generate_schedule_contract_outside_project` and exit 2. It resolves the settings a DAG needs the way the provider does, and never writes a placeholder: see [`fluid generate-airflow`](./generate-airflow.md#what-it-writes).


#### Running each build in a container or a pod

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* By default each scheduled `fluid apply` runs as a `BashOperator` on the Airflow worker, which then needs the checkout and `fluid`. `--task-kind container` or `--task-kind kubernetes` runs it in an image instead, through a `DockerOperator` or a `KubernetesPodOperator`. The worker needs neither. Apply, keepalive, maintenance and multi-build DAGs keep their tasks, order, trigger rules, outlets, pools and retries. With `--task-kind bash` (the default) the DAG is unchanged byte for byte.

```bash
fluid generate schedule contract.fluid.yaml -o dags/gym.members \
  --task-kind kubernetes \
  --task-image ghcr.io/example/runner@sha256:<64 hex> \
  --task-namespace data-jobs --task-secret fluid-runner \
  --task-env FLUID_STATE_BACKEND --task-env FLUID_OBJECT_STORE_ALLOWLIST \
  --task-run-as-user 10001
```

```text
Note: each kubernetes task passes only these variables, by name:
FLUID_OBJECT_STORE_ALLOWLIST, FLUID_STATE_BACKEND. Unlike the bash task, it
passes no FLUID_*, AWS_* or GOOGLE_* variable you did not name: add each one the
apply needs (FLUID_STATE_BACKEND, cloud credentials) with --task-env.

Generated 1 files (airflow scheduler):

  dags/gym.members/load_members_dag.py
```

The settings are flags given when the DAG is generated, like `--env`, because the namespace, the Secret and the service account differ per environment. *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* The runner's `kind`, its `image` and an optional sealed `release` can also be written in the contract or an overlay, in `builds[].execution.orchestration.airflow.taskRunner`; a flag beats the field. An image named there must be on the operator's `FLUID_SCHEDULE_IMAGE_ALLOWLIST`. See [Naming the runner in the contract](../advanced/airflow.md#naming-the-runner-in-the-contract).

| Flag | Description |
| --- | --- |
| `--task-kind {bash,container,kubernetes}` | `bash` (default): a `BashOperator` on the worker. `container`: a `DockerOperator`. `kubernetes`: a `KubernetesPodOperator`. |
| `--task-image NAME@sha256:DIGEST` | The image that holds the checkout and `fluid`. Required for `container` and `kubernetes`. A tag alone is refused, and nothing turns that off: resolve a tag to its digest with `docker buildx imagetools inspect <image:tag>`. |
| `--task-project-dir DIR` | Where the image holds the checkout. Default `/workspace`. A Docker task sets its working directory to it. A pod has no working-directory setting and starts in the image's own `WORKDIR`, so that folder must be this one. |
| `--task-env NAME` | A variable name to pass to the task, besides the ones the contract reads. Repeatable, names only. A name that starts `AIRFLOW` is refused. |
| `--task-namespace NAME` | `kubernetes` only, and required there: the pod's namespace. |
| `--task-secret NAME` | `kubernetes` only: the Secret that holds each passed variable under its own name. |
| `--task-service-account NAME` | `kubernetes` only: the pod's service account. Without it the pod mounts no service-account token. |
| `--task-run-as-user UID` | Run the container as this numeric user (not `0`). On a pod it also sets `runAsNonRoot`. Without it a pod does not claim non-root, because the kubelet refuses `runAsNonRoot` for an image whose `USER` is a name, as the published image's (`fluid`) is. So a pod needs this flag or an image with a numeric `USER`. |
| `--task-release DIR` | *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Apply the sealed release at this absolute path inside the image, not a checkout, for `container` and `kubernetes`. Beats `taskRunner.release`. A verify task runs first. Seal the release with `fluid ship --apply-mode amend-and-build`: the task applies with that mode, and a release sealed with `amend` is refused with `apply_plan_mode_mismatch`. See [Applying a sealed release in the task](../advanced/airflow.md#applying-a-sealed-release-in-the-task).  |
| `--task-verify-release DIR` | Adds a task that runs `fluid runs verify-release DIR` (a path inside the image) before the build tasks. A release that is not intact fails the run. |

What the tasks do:

- **Only variable names are written into the DAG file.** A Docker task gets their values from the worker's environment when it runs: the variables the contract reads, `--task-env` and `FLUID_DAG_ENV_PASSTHROUGH`, and never a name that starts `AIRFLOW`. A pod reads each from the Secret `--task-secret` names, so no value reaches Airflow.
- **Nothing passes that was not named.** Unlike the bash task, a container or pod task gets no `FLUID_*`, `AWS_*`, `GOOGLE_*` or other variable by prefix. Name each one the apply needs with `--task-env`, `FLUID_STATE_BACKEND` and cloud credentials included, or the task starts without it. The command prints the names it passes. This holds for the object-store allow list too: pass `FLUID_OBJECT_STORE_ALLOWLIST` with `--task-env` to keep it in force in the task.
- **A pod is locked down.** It mounts no service-account token unless `--task-service-account` names one, drops every capability and allows no privilege escalation.
- **Apply tasks pass `--ensure-opentofu`.** The published image has no `tofu`, so the pinned, checksum-verified build is downloaded when none is on the path.
- **The task runs the checkout baked into the image.** Through 0.48.0 no command applied from a sealed release alone. *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* `--task-release` and `taskRunner.release` make the task apply a release instead. 
- **Airflow 2.9 or later, and a provider package.** Install `apache-airflow-providers-docker` or `apache-airflow-providers-cncf-kubernetes` where Airflow parses the file and where it runs the tasks. A missing one is an import error that names the package, and `fluid schedule-sync --airflow-url` reports it.
- **A flag that cannot apply exits `2`.** A missing or tag-only `--task-image`, a `--task-image` or other `--task-*` flag without `--task-kind container` or `kubernetes`, a `kubernetes` task without `--task-namespace`, and a `--task-namespace`, `--task-secret` or `--task-service-account` on a `container` task stop with `generate_schedule_invalid_task_runner`. A contract whose schedule is not an Airflow `fluid apply` DAG (another scheduler, or `orchestration.tasks`) stops with `generate_schedule_task_kind_not_supported`.

[`fluid generate artifacts --emit schedule`](./generate-artifacts.md#running-each-build-in-a-container-or-a-pod) takes the same flags. [`fluid ship`](./ship.md) passes none of them: its stage 3 writes the default `bash` task, so run `fluid generate schedule` with these flags as a separate step when you want a container or pod task.

### `fluid generate ci`

Generate CI/CD pipeline configuration for Jenkins, GitHub Actions, GitLab CI, Azure DevOps, Bitbucket, CircleCI or Tekton.

*(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Every system gets a thin wrapper: GitHub Actions and Jenkins run each stage as a step, `fluid ship [<contract>] --stage <N>`, and the other systems run `fluid ship --stage 1-6` and `fluid ship --stage 7-11`. So the 11 stages have one implementation, [`fluid ship`](./ship.md), and the file holds the triggers, the gates and the install. A pull or merge request runs stages 1 to 6 and keeps `runtime/` as an artifact. A push to the default branch also runs stages 7 to 11 in a second job, behind the system's own gate (an `environment:` on GitHub Actions, a manual job on GitLab CI, an `input` approval on Jenkins, and so on). [What a generated pipeline runs](../advanced/operating-in-ci.md#what-a-generated-pipeline-runs) has the gate of each system. `--complexity` is gone: see `--add` below.

```bash
fluid generate ci --system github
fluid generate ci contracts/orders/contract.fluid.yaml --system jenkins --out Jenkinsfile
```

Jenkins example for a product chained behind another and applied in `aws`:

```bash
fluid generate ci contracts/orders/contract.fluid.yaml \
  --system jenkins \
  --fluid-env-default aws \
  --apply-mode-default amend-and-build \
  --default-publish-target fluid-command-center \
  --out Jenkinsfile
```

Jenkins example for an Entropy Data / Data Mesh Manager first run:

```bash
fluid generate ci contract.fluid.yaml \
  --system jenkins \
  --install-mode pypi \
  --default-publish-target datamesh-manager \
  --no-verify-strict-default \
  --publish-stage-default \
  --out Jenkinsfile
```

Options:

| Option | Description |
| --- | --- |
| `contract` | Contract path. Defaults to `contract.fluid.yaml` when omitted. The path as given becomes the pipeline's `CONTRACT` default, so `contracts/orders/contract.fluid.yaml` generates a pipeline that builds that file. |
| `--system` | Target CI system: `jenkins`, `github`, `gitlab`, `azure`, `bitbucket`, `circleci`, or `tekton`. Default `gitlab`. Hyphen/underscore variants (`github-actions`, `azure-devops`, `gitlab-ci`, `circle-ci`, …) are also accepted. |
| `--complexity {basic,standard,advanced,enterprise}` | 0.30.1: pipeline complexity. Default `standard`. `basic` is validate + apply, `standard` adds testing, `advanced` multi-env and approvals, `enterprise` governance and compliance steps. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Removed: the flag exits 2 with a pointer to `--add`. |
| `--add {security,compliance,sbom,import-drift}` | *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Repeatable. Add a job beside the pipeline: `security` is a daily OSV-Scanner scan plus `fluid policy-check --strict`, `compliance` a weekly policy report and lineage check, `sbom` an SBOM (GitHub Actions: anchore SPDX with an attestation; elsewhere `syft` when the runner has it, advisory). *(since 0.39.0, [forge-cli #1067](https://github.com/Agenticstiger/forge-cli/pull/1067))* `import-drift` runs `fluid import <tool> <source> --check` on every pull or merge request and push to the default branch, and fails when imported contracts have drifted from the code. *(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* On GitHub Actions the `security` workflow uploads with CodeQL Action v4, so GitHub Enterprise Server needs 3.19 or newer. See [Add-ons](../advanced/operating-in-ci.md#add-ons). |
| `--import-tool {airflow,pyspark}`, `--import-source DIR` | *(since 0.39.0, [forge-cli #1067](https://github.com/Agenticstiger/forge-cli/pull/1067))* With `--add import-drift`, both required: the importer whose contracts are checked and the directory it reads. |
| `--import-out PATH`, `--import-split-by {table,job,dag,task,folder,project}`, `--import-conventions FILE`, `--import-dags DIR` | *(since 0.39.0, [forge-cli #1067](https://github.com/Agenticstiger/forge-cli/pull/1067))* With `--add import-drift`: the `--out`, `--split-by`, `--conventions` and `--dags` of the import that wrote the contracts. `--import-dags` is for `pyspark`. |
| `--default-branch BRANCH` | *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* The branch whose pushes run stages 7 to 11; a pull or merge request against it, or a manual run on another branch, runs stages 1 to 6. Default: the remote's default branch (`origin/HEAD`), else `main`. GitLab CI reads its own `$CI_DEFAULT_BRANCH`. |
| `--out PATH` | Override the primary output path. Multi-file systems still write their supporting files to canonical locations. |
| `--no-generate-artifacts` | Skip the transformation and schedule stages, for reference-only contracts. Through 0.32.0 it was also set automatically when any build's `pattern` was `hybrid-reference`, `reference` or `external-reference`. It sets stage 3's default to off on every system. *(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))* Nothing sets it automatically. A contract with reference builds, or only reference builds, still runs stage 3. |
| `--install-mode {pypi,dev-source}` | 0.30.1: Jenkins and Tekton. `pypi` (default): the install step installs the package spec (Jenkins: `FLUID_PACKAGE_SPEC` into a virtual environment in the workspace). `dev-source` installs from a `/forge-cli-src` bind mount for contributor labs and fails if the mount is missing; on Tekton it also drops the `fluid-package-spec` and pip index parameters from `pipeline.yaml`. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Every system reads it. *(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))* `dev-source` runs `pip install -e /forge-cli-src`, which puts `fluid` on `PATH`, instead of exporting `PYTHONPATH`. On the six other systems it stops with a `FATAL` line when `/forge-cli-src/pyproject.toml` is missing, and when the install fails. The runner needs a package index, or `setuptools` and `setuptools-scm` installed with `PIP_NO_BUILD_ISOLATION=0` (pip reads it inverted). Jenkins keeps the agent's installed `fluid` with `PYTHONPATH=/forge-cli-src`. In 0.32.0 every other system exported `PYTHONPATH=/forge-cli-src` in the install step, which ended with the step and provided no `fluid` command, so the install step failed at `fluid --version`. |
| `--image IMAGE` | *(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))* Tekton only: the image the Task steps run. Default `python:3.12-slim`, pinned by digest. It takes `[registry[:port]/]name[:tag][@sha256:<digest>]`, and a value that is not an image reference is refused with `generate_ci_invalid_option`. Pin yours by digest too (`name:tag@sha256:<digest>`): a tag can move. Another system refuses the flag with `generate_ci_image_unsupported`. |
| `--fluid-package-spec SPEC` | Default of the `FLUID_PACKAGE_SPEC` parameter. Default: the version that generated the file, with the extras the contract's bindings need across its base and every overlay, such as `data-product-forge[local]==0.59.0` or `data-product-forge[aws,local]==0.59.0`. |
| `--fluid-env-default ENV` | Default of `FLUID_ENV`, the overlay the stages pass to `--env`, and the fallback the stages read, so a build with no parameters runs in `ENV`. Letters, digits, `.`, `_` and `-`, starting with a letter. Default `dev`. |
| `--apply-mode-default MODE` | Default of `APPLY_MODE`, the mode stage 6 plans and stage 7 applies: `dry-run`, `create-only`, `amend`, `amend-and-build`, `replace` or `replace-and-build`. Default `dry-run` for Jenkins, `amend` for Tekton. |
| `--default-publish-target TARGET` | Default of `PUBLISH_TARGETS`, and the fallback stage 10 reads when a build has no parameters. Default `datamesh-manager`. Pick the catalog your team publishes to, for example `fluid-command-center`, `horizon`, `datahub` or `collibra`. |
| `--[no-]verify-strict-default` | Jenkins only. Default of `VERIFY_STRICT`. Default `true`. With `false`, stage 9 does not fail a run that verified nothing: see [Stage 9 on a fresh deploy](./ship.md#stage-9-on-a-fresh-deploy). |
| `--[no-]publish-stage-default` | Default of `RUN_STAGE_10_PUBLISH`. Default `false`. |
| `--[no-]publish-include-env` | 0.30.1, Jenkins only. Whether stage 10 appends `--env "${FLUID_ENV:-dev}"` to `fluid publish`. Default `true` since 0.16.3. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Removed: `fluid ship` always passes `--env` to `fluid publish`. |
| `--[no-]schedule-sync-default` | Default of `RUN_STAGE_11_SCHEDULE_SYNC`. Default `false`. |
| `--scheduler-default {airflow,mwaa,composer,astronomer,prefect,dagster}` | Default of `SCHEDULER`, the scheduler stage 11 syncs to. Default blank, which makes stage 11 a no-op. |
| `--scheduler-destination-default URL` | Default of `SCHEDULER_DESTINATION`: a shared DAG root (`s3://`, `gs://`, `az://`, `ssh://`, `scp://`, `git+ssh://`, `file://` or an absolute path). Stage 11 writes this product into `<root>/<contract id>/` and deletes only there, so several products' pipelines can share one root. |
| `--[no-]diff-last-applied` | Jenkins only. Give stage 5 the plan the last successful build applied (`fluid diff --last-applied`), copied from that build's artifacts, so a schema change the contract makes shows as pending and not as drift. Needs the `copyartifact` plugin. Default off. |
| `--runner-host-override HOST` | The loopback host to use when the pipeline's fluid process runs in a container and the contract says `host: localhost`: `host.docker.internal` (Docker Desktop), the bridge IP (Linux Docker), `host.containers.internal` (Podman) or a Service name (Kubernetes). Written as `FLUID_RUNNER_HOST_OVERRIDE` in the pipeline's environment. |
| `--list-engines` | Print the acquisition and transformation engines the generator recognises, with the pip extras each needs, and exit. |

```bash
fluid generate ci contract.fluid.yaml --system tekton \
  --image registry.example.com/team/python:3.12@sha256:<digest>
```

*(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))* With `--system gitlab`, the file starts with a Run pipeline form, publishes a release packet from `fluid-plan`, and runs [`fluid diff --impact`](./diff.md#impact-report-for-a-pull-request) on each merge request. [GitLab CI: form, release packet and impact report](../advanced/operating-in-ci.md#gitlab-ci-form-release-packet-and-impact-report) describes it, and [Container images](../advanced/operating-in-ci.md#container-images) lists the images each system pins.

*(since 0.56.0, [forge-cli #1584](https://github.com/Agenticstiger/forge-cli/pull/1584))* `fluid generate ci` stops on a `$ref` that does not resolve, in the contract or in an overlay, and writes no pipeline file. *(since 0.56.0, [forge-cli #1562](https://github.com/Agenticstiger/forge-cli/pull/1562))* `--fluid-env-default` refuses an environment named `pr-<number>`, which is reserved for [previews](./preview.md).

#### Which systems read which option

*(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Every system reads the options that set a default, `--install-mode` and `--runner-host-override` included (measured by generating each of the 7 systems with and without each option and comparing the files). Two are Jenkins only: `--[no-]verify-strict-default` and `--diff-last-applied`. On the other systems `VERIFY_STRICT` and `DIFF_LAST_APPLIED` are variables you set. Where a default is a variable, the file writes it as the fallback: `--fluid-env-default prod` makes `FLUID_ENV` fall back to `prod` when no input or repository variable sets it.

Below is the 0.30.1 measurement. As measured on 0.18.1 by generating each system with and without the option and comparing the files:

- **Jenkins and Tekton** render the 11-stage pipeline with parameters. Both read `--fluid-package-spec`, `--fluid-env-default`, `--apply-mode-default`, `--default-publish-target`, `--publish-stage-default`, `--schedule-sync-default`, `--scheduler-default`, `--scheduler-destination-default` and `--no-generate-artifacts`. Both also read `--install-mode` and `--runner-host-override`. Jenkins alone reads `--verify-strict-default`, `--publish-include-env` and `--diff-last-applied` (each left Tekton's files byte-identical when measured on 0.18.1). Tekton with `--complexity basic` renders a three-task pipeline instead; Jenkins rendered the same file for `--complexity basic` and `--complexity enterprise` (the other levels were not compared; measured on 0.18.1).
- **GitLab CI, GitHub Actions, Azure DevOps, Bitbucket and CircleCI** render a single pipeline whose shape follows `--complexity`. The options above that set a parameter default do not change those files, with three exceptions: `--no-generate-artifacts` sets stage 3's default to off in them too, `--runner-host-override` sets `FLUID_RUNNER_HOST_OVERRIDE` (Jenkins and Tekton set it too), and `--fluid-env-default` sets the fallback of `FLUID_ENV` in some of their commands (not CircleCI's).

#### Keyless cloud login

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* `fluid generate ci` reads the contract and its overlays and wires one OIDC login per platform it binds, in the GitHub Actions and GitLab CI output. Jenkins stays on credentials binding. See [Keyless cloud login](../advanced/operating-in-ci.md#keyless-cloud-login) for what each system gets and the trust to create on the cloud side.

#### The generated Jenkinsfile

*(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Every stage runs `fluid ship "$CONTRACT" --stage N`, and the header of the file says: "A change request (pull request build) stops after stage 6. A branch build applies after a person approves (APPLY_APPROVAL, an input step), one build per environment at a time (lockable-resources)." Stages 7 to 11 sit behind an `Approve apply` stage with an `input` step and a `milestone`, and then run under a `lock` named `fluid-apply-<FLUID_ENV>`. They run on the default branch only (`main`, or `--default-branch`), or in a job that builds no branch. `APPLY_APPROVAL` defaults to `true`: set it to `false` for an unattended job. A change request build has no applied-plan baseline for stage 5, because its own job never applies. The sections below describe the 0.30.1 file.

*(since 0.46.0, [forge-cli #1237](https://github.com/Agenticstiger/forge-cli/pull/1237))* The `Approve apply` stage runs `milestone(ordinal: 1, label: 'approval requested')`, then the `input`, then `milestone(ordinal: 2, label: 'apply approved')`: the order in the pipeline-milestone-step plugin's own example. Each release from 0.31.0 to 0.45.0 writes one milestone, `milestone(label: 'apply approved')`, with no ordinal. In a declarative pipeline the `milestone` step takes an `ordinal`: Jenkins 2.580.3 with pipeline-milestone-step 152.v6e22b_8cfc66c, the versions the stable update center served on 7 December 2026, rejects that line, and its declarative linter reports `Missing required parameter: "ordinal"`. forge-cli's changelog records that the first build of such a pipeline then failed before any stage ran. No Jenkins was run for this page: the linter run is forge-cli's own CI. Generate the Jenkinsfile again and commit the result. The file sets `disableConcurrentBuilds()`, so the builds of a job queue one after another and the milestones order nothing. If you allow the job to run builds at once, a build that reaches the first milestone after a newer build has passed it is aborted, and the build that passes the second milestone aborts every older build still waiting at the approval. The header of the file lists the plugins and names those that `workflow-aggregator` and `git` do not bring: `lockable-resources`, `junit`, and `copyartifact` with `--diff-last-applied`. A bare `jenkins/jenkins` image has no plugins at all, so install each plugin your Jenkins lacks before the first build.

- **Install.** Stage 0 creates `$WORKSPACE/.fluid-venv` and installs `FLUID_PACKAGE_SPEC` into it, because an agent whose system Python is externally managed (PEP 668) refuses a bare `pip install`. The spec defaults to the version that generated the file, so a Jenkinsfile generated by 0.59.0 installs `data-product-forge[local]==0.59.0` and does not move when a new release ships. Override it per build with the `FLUID_PACKAGE_SPEC` parameter, `FLUID_PIP_INDEX_URL` and `FLUID_PIP_EXTRA_INDEX_URL` (TestPyPI), or `FLUID_ALLOW_PRERELEASE`. pip takes the highest version across every index it is given, so do not pair a test or private index with PyPI; see [Operating in CI](../advanced/operating-in-ci.md#install).
- **Python.** *(since 0.56.0, [forge-cli #1614](https://github.com/Agenticstiger/forge-cli/pull/1614))* The agent's Python must be 3.11 or later.
- **Plugins.** `workflow-aggregator` and `git`, plus `copyartifact` with `--diff-last-applied`. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* Also `lockable-resources` and `junit`. The workspace is removed with the core `deleteDir()` step, so the `ws-cleanup` plugin is not needed.
- **The first build.** Jenkins learns a Pipeline's parameters from its first build, so a `buildWithParameters` request to a job that has never run is refused (observed on a Jenkins controller on 4 Oct 2026). Start the job once from the UI with no parameters. The generated file is written for that run: every parameter default is also the fallback each stage reads, so a first build, or the first build after a restart that re-seeds jobs from job-dsl or JCasC, runs what the declarations say. `--fluid-env-default` and `--apply-mode-default` set what that run does.
- **Stage 10.** `fluid publish` receives `--env "${FLUID_ENV:-dev}"` by default, so the catalog gets the contract with the overlay stages 5 to 9 used. Before 0.16.3 `fluid publish` had no `--env`, and the default was off. Pass `--no-publish-include-env` only when the pipeline installs a CLI older than `fluid publish --env`. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* The flag is removed, and ship always passes `--env`. GitLab CI, GitHub Actions, Azure DevOps and Bitbucket pass `--env "${FLUID_ENV:-dev}"` to `fluid publish` in their default output; the default CircleCI output has no `fluid publish` step.
- **Parameters** include `PUBLISH_TARGETS` (default `datamesh-manager`, or `--default-publish-target`) and `APPLY_MODE` (default `dry-run`, so the first build applies nothing).
- **Regenerate after upgrading.** A committed Jenkinsfile keeps the install, defaults and fallbacks of the version that generated it. Run `fluid generate ci` again and review the diff to pick up changes.

A Command Center holds one record per contract id, and `fluid publish` upserts it, so publishing one contract from two envs leaves the record of whichever published last (measured on 4 Oct 2026, with a contract published from `aws` and from `gcp`). Stage 10 is off by default; `--[no-]publish-stage-default` changes that default per pipeline.

### `fluid generate standard`

Export to data product standards.

```bash
fluid generate standard contract.fluid.yaml --format odps --out ./product.odps.yaml
fluid generate standard --list
```

Key options:

- `contract`
- `--format`, `-f`: **required**. Without it the command prints `Error: --format is required. Use --list to see available formats.` and exits 1. The flag has no default.
- `--out`, `-o`: output file. Without it the file is written under `runtime/exports/`. Write a relative path with a directory part (`./product.odps.yaml`): as of 0.18.1, `--out product.odps.yaml` for the `odps` and `odps-bitol` formats fails with `[Errno 2] No such file or directory: ''`.
- *(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The ODCS and ODPS files are written where `--out` names them: a symbolic link at a file's name is replaced unless it leads to a file in the same folder or below, a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).
- `--env`
- `--odcs-version 3.1.0|3.2.0` *(since 0.37.0)*: the ODCS version to write. The default is `3.1.0`. With any format other than `odcs` it is an error. See [ODCS versions](./odcs.md#odcs-versions).
- `--list`

Two standards share the initials ODPS: Bitol's Open Data Product Standard v1.0.0 and the Open Data Product Specification v4.1 (Linux Foundation). Each has its own `--format` value.

Supported formats:

| `--format` | What it is | Use it when |
| --- | --- | --- |
| `odps` | Bitol's Open Data Product Standard v1.0.0. A short name for `odps-bitol`: the output is the same. | Publishing to Entropy Data / Data Mesh Manager. Rich product metadata, lineage, SLA, governance. Preserves FLUID-specific fields under an `x-fluid` namespace. Default file: `runtime/exports/product.odps.yaml`. |
| `odps-bitol` | Bitol's Open Data Product Standard v1.0.0. | The same output as `odps`, byte for byte, with no warning. Use it to say "Bitol" in a CI log. |
| `odcs` | Open Data Contract Standard (ODCS) v3.1.0 — the Bitol.io standard | Publishing **contract-level** specs (schema, quality, SLA) to Bitol-aligned tooling. Where ODPS describes a whole data product, ODCS focuses on the consumer-facing contract. |
| `odps-v4.1` | The Open Data Product Specification v4.1 (Linux Foundation), as JSON. | Catalogs that consume the Linux Foundation's Open Data Product Specification. Default file: `runtime/exports/product.odps-v4.1.json`. |
| `opds` | A deprecated alias of `odps-v4.1`. | Writes the same JSON and prints a deprecation warning. Use `odps-v4.1`. |

### Examples of each format

```bash
fluid generate standard contract.fluid.yaml --format odps        # FLUID -> Bitol's Open Data Product Standard v1.0.0
fluid generate standard contract.fluid.yaml --format odps-bitol  # the same output as odps
fluid generate standard contract.fluid.yaml --format odcs        # FLUID -> ODCS v3.1.0
fluid generate standard contract.fluid.yaml --format odcs --odcs-version 3.2.0   # FLUID -> ODCS v3.2.0
fluid generate standard contract.fluid.yaml --format odps-v4.1   # FLUID -> Open Data Product Specification v4.1
```

`fluid generate standard --list` prints the same formats with one line each.

### What the export carries

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))*

- **A document keeps only what a published document may hold.** A build keeps its allow-listed fields (`id`, `description`, `pattern`, `engine`, `outputs`, `dependencies`, the `kind`, `mode` and `streams` of its source, and the `type`, `schedule` and `timezone` of its trigger) and nothing else: its connection, SQL, credentials and runtime settings stay in the bundle. Another block carried verbatim loses a key that names a secret, where one lives or a connection, and a string that holds a credential. The export warns how many values it left out, never which. The rules and the known limits are in [What an export carries](./odcs.md#what-an-export-carries). If an export from an earlier version went to a catalog or another shared place, rotate the credentials the contract's bindings use.
- **`--format odcs`** writes a value that ODCS has a field for into that field (`classification`, `examples`, `relationships`, `synonyms` at 3.2.0, `logicalTypeOptions.pattern`, `roles`, `support`, `context.instructions` at 3.2.0): see [Native fields](./odcs.md#native-fields).
- **`--format odps-v4.1`** states the contract's own `productVersion`, `categories`, schema URL and freshness objective: see [What the ODPS v4.1 export carries](./odps.md#what-the-odps-v4-1-export-carries).

*(since 0.56.0, [forge-cli #1553](https://github.com/Agenticstiger/forge-cli/pull/1553))* The ODPS 4.1 and 4.2 export states only what the contract says, so a document written again can lose values: see [`fluid export-odps`](./export-odps.md).

### Does the document conform?

*(since 0.50.1, [forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297))*

For `--format odps-v4.1` the command checks the document it wrote against the specification's own JSON Schema, with format checking on. The checked schema is the file the specification publishes, so a document that passes follows the specification's shapes (for example `dataAccess`, `dataQuality.declarative` and `SLA.declarative` are objects keyed by name, and `dataHolder` has one entry per language).

- A document that conforms ends with `✓ Wrote 1 Open Data Product Specification v4.1 doc to PATH` and exit code 0.
- A document that does not conform is still written. The command prints one `✗` line on stderr that names the first error (with the number of further errors), and exits 1. A CI step that runs the command fails on it.
- `fluid export-opds` and `fluid odps export --spec odps-4.1` use the same exporter and write the same document. They write the file and exit 0 for a document that does not conform; only `fluid generate standard` exits 1.
- `ODPS_VALIDATE_OUTPUT=false` turns the check off, and the command then exits 0.

The `odps` and `odps-bitol` formats are checked by their own exporter and are not part of this behavior.

### ODPS environment tuning

The Open Data Product Specification v4.1 exporter (`--format odps-v4.1`) reads these environment variables for output shape:

| Env var | Default | Purpose |
| --- | --- | --- |
| `ODPS_INCLUDE_BUILD_INFO` | `true` | Include build information (engine, pattern) |
| `ODPS_INCLUDE_EXECUTION_DETAILS` | `false` | Include execution details (triggers, runtime) |
| `ODPS_TARGET_PLATFORM` | `generic` | Platform-specific tuning (`collibra`, etc.) |
| `ODPS_VALIDATE_OUTPUT` | `true` | Check the written document against the specification's schema |
| `ODPS_VERSION` | `4.1` | *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The version of the specification the exporter writes when nothing asks for another one: `4.1` or `4.2`. `--format odps-v4.1` and `fluid odps export --spec odps-4.1` write 4.1 whatever it says. `fluid generate artifacts` and `fluid ship` read it as a pin over their default of 4.2, and refuse a value no exporter writes with `odps_lf_version_unsupported` (exit 2): see [Standard versions](./generate-artifacts.md#standard-versions) |

Each of these still accepts its older `OPDS_*` spelling (for example `OPDS_VALIDATE_OUTPUT`) and logs a deprecation warning when only that one is set.

The Bitol exporter (`--format odps`, `odps-bitol`) reads this one:

| Env var | Default | Purpose |
| --- | --- | --- |
| `ODPS_API_VERSION` | `v1.0.0` | Bitol ODPS `apiVersion` to emit. `v1.1.0` (released by Bitol on 2026-09-08) opts into the RFC 0029 top-level `type` field (see [`fluid odps-bitol`](./odps-bitol.md)); `v1.0.0` stays the default because the emitted `apiVersion` is what every existing consumer parses, so the default moves with a schema bump rather than silently. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* Stage 3 (`fluid generate artifacts` and `fluid ship`) writes `v1.1.0` unless `--odps-bitol-version` or this variable says another, and refuses a value no exporter writes with `odps_bitol_version_unsupported` (exit 2). |

Formats are deterministic: identical input yields byte-identical output, so the result can be checked into version control.

#### Shortcut — `fluid export-opds` (deprecated alias)

For a one-shot file write of the Open Data Product Specification v4.1 JSON:

```bash
fluid export-opds CONTRACT [--env ENV] [--out PATH]
```

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to `contract.fluid.yaml` (positional, required) |
| `--env ENV` | Apply an environment overlay |
| `--out PATH` | Output file path (default: `runtime/exports/product.odps-v4.1.json`) |

Produces the same output as `fluid generate standard --format odps-v4.1`. The command is a deprecated alias and prints a deprecation warning; prefer `fluid generate standard --format odps-v4.1` in new scripts. (`--format odps` writes Bitol's Open Data Product Standard v1.0.0 to `runtime/exports/product.odps.yaml` instead.)

## Examples

```bash
fluid generate transformation
fluid generate transformation contract.fluid.yaml -o ./dbt_project
fluid generate transformation contract.fluid.yaml -o ./dbt_project --dbt-validate
fluid generate schedule contract.fluid.yaml --scheduler airflow -o dags
fluid generate ci --system github
fluid generate standard contract.fluid.yaml --format odps
fluid generate standard contract.fluid.yaml --format odps-v4.1
```

## Compatibility note

[`fluid generate-airflow`](./generate-airflow.md) still works for Airflow generation, but current docs lead with `fluid generate schedule --scheduler airflow`.
