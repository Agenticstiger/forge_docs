# `fluid test`

Check a contract against the resources it declares: the binding, the schema, the row count, and the `dq.rules` on each expose. Optionally publish the results.

## Syntax

```bash
fluid test CONTRACT [--env ENV] [--no-data] [--strict] [--output {text,json,junit}] [--output-file PATH]
```

## Example

Against the local provider, with an expose bound to `./out/orders.parquet` and two rules (`id_required`, a completeness rule at severity `error`, and `amount_not_negative`, an accuracy rule at severity `warn`):

```bash
fluid test contract.fluid.yaml
```

```text
╭───────────────────────────────── fluid test ─────────────────────────────────╮
│ ✅ Data Contract Test: bronze.shop.orders_v1                                 │
│ Version 0.0.0  |  Provider: local (DuckDB)                                   │
│ Duration: 0.23s  |  2026-10-05 03:19:59                                      │
╰──────────────────────────────────────────────────────────────────────────────╯
┏━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ #    ┃ Result ┃ Check                  ┃ Details                             ┃
┡━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1    │ ✅     │ Schema syntax          │ Valid                               │
│ 2    │ ✅     │ Provider connection    │ OK                                  │
│ 3    │ ✅     │ Binding configuration  │ OK                                  │
│ 4    │ ✅     │ Resource exists        │ 1 exposed resource(s) found         │
│ 5    │ ✅     │ Schema fields          │ All fields match                    │
│ 6    │ ✅     │ Row count / SLA        │ OK                                  │
│ 7    │ ⚠️     │ Quality tests          │ amount_not_negative — min value of  │
│      │        │                        │ 'amount' is -45.25                  │
│ 8    │ ⚠️     │ Metadata / governance  │ 1 info/warning(s)                   │
└──────┴────────┴────────────────────────┴─────────────────────────────────────┘

✅ 6 passed  |  2 warned  |  0 error(s)  |  1 warning(s)  |  0.23s
Data-quality rules: 1/2 passed
```

The exit code is `0`: the one failing rule has severity `warn`. Change that rule's severity to `error` and the same run exits `1`. [Add quality rules](./tasks/add-quality-rules.md) walks through how each severity and rule type behaves.

**Required columns of a local file.** *(since 0.56.0, [forge-cli #1531](https://github.com/Agenticstiger/forge-cli/pull/1531))* `fluid test` judges a required column of a local expose by its data. A column without a null is no finding. A column with nulls is an error that names the column and how many. A CSV or JSON file cannot say that a column holds no null, and forge reads no such rule from a Parquet file, so up to 0.55.0 every required column of a local expose drew a warning that it "has incorrect mode", and a null in one drew nothing more. Fill the column in the build, or declare it with `required: false`.

The local provider reads the data with DuckDB. If the `duckdb` package is missing (`pip install 'data-product-forge[local]'` installs it), check 3 fails with `duckdb package is required for local validation`.

## Key options

| Option | Description |
| --- | --- |
| `--env` | Apply an environment overlay. |
| `--provider` | Override the provider (`gcp`, `snowflake`, `aws`, `local`). Like every provider name, it must be registered in your install. |
| `--project`, `--region` | Override the project / account ID or region from the contract. *(since 0.58.0)* On AWS the region is `--region`, else the one the bindings name, else `AWS_REGION` or `AWS_DEFAULT_REGION`, else `us-east-1`. Through 0.57.0 it was `us-east-1` unless you passed `--region`. |
| `--server` | Provider connection string or identifier, such as a Snowflake account locator. |
| `--strict` | Exit `1` on any warning. In the example above `--strict` exits `1`. *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* With `--env`, an overlay patch that lands on another entry is such a warning, shown as an "Environment overlay" row; see [`fluid validate`](./validate.md#env-and-environment-overlays). `--engine soda` does not read `--strict`. *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* With `--env`, an environment that is none of the contract's environments is such a warning too, when the contract has overlay files or an `environments` block. `dev` and the name of a platform the base contract binds to pass. |
| `--no-data` | Skip live data validation: structure-only checks. Checks 4 to 7 print `not checked (--no-data)`. |
| `--output` | `text` (default), `json`, or `junit`. |
| `--output-file` | Write the report to a file instead of stdout. |
| `--cache` | *(since 0.50.3, [forge-cli #1339](https://github.com/Agenticstiger/forge-cli/pull/1339))* Reuse a schema read in the last `--cache-ttl` seconds instead of reading each table live. The report says which checks a cached schema answered. |
| `--no-cache` | Read every resource schema live. This is the default, and the flag is still accepted. |
| `--cache-ttl SECONDS` | With `--cache`, how old a cached schema may be. Default `3600`. |
| `--cache-clear` | Clear the schema cache before running. It empties the cache whether or not the run uses it. |
| `--check-drift` | Compare against historical results. |
| `--publish URL` | Publish the results to a Data Mesh Manager / Entropy Data test-results endpoint, for example `https://api.entropy-data.com/api/test-results`. |
| `--results-table CATALOG.SCHEMA.TABLE` | Append the run's results to a Unity Catalog table. Databricks only, native engine only. *(since 0.30.0, [forge-cli #867](https://github.com/Agenticstiger/forge-cli/pull/867))* See [Results table and dashboard on Databricks](#results-table-and-dashboard-on-databricks). |
| `--results-dashboard WORKSPACE_PATH` | With `--results-table`: keep an AI/BI dashboard over that table. *(since 0.30.0, [forge-cli #867](https://github.com/Agenticstiger/forge-cli/pull/867))* |
| `--results-alert FOLDER` | With `--results-table`: keep one SQL alert per product in that workspace folder, which emails `metadata.owner.email` when the product's latest run has failed checks. *(since 0.44.0, [forge-cli #1168](https://github.com/Agenticstiger/forge-cli/pull/1168))* See [Emailing the owner when checks fail](#emailing-the-owner-when-checks-fail). |
| `--engine` | Quality engine: `native` (default) runs forge's built-in checks; `soda` runs the same rules through Soda. |
| `--datasource` | Soda data source to run against. Required with `--engine soda`. |
| `--soda-config` | Path to Soda `configuration.yml`. Defaults to Soda's auto-discovery. |

## The schema cache

Through 0.50.2, `fluid test` reused a cached copy of the resource's schema for up to `--cache-ttl` seconds (3600 by default), so a column you dropped from the data could stay in the cache. In a measured run on 0.18.1, a product was rebuilt without its `order_date` column, and `fluid test` reported no problem until `--cache-clear` (or `--no-cache`) made it read the file again and fail with `Field 'order_date' is missing from actual schema`.

*(since 0.50.3, [forge-cli #1339](https://github.com/Agenticstiger/forge-cli/pull/1339))* `fluid test` reads each table's schema live, so a column dropped after a passing run fails the next run. `--no-cache` is the default and is still accepted. Add `--cache` to reuse a schema read in the last `--cache-ttl` seconds. The checks a cached schema answered (`Resource exists`, `Schema fields`, `Row count / SLA` and a `schema` data-quality rule) then say so, with the cache's age. The JSON report carries it as a `cache` info issue, and the JUnit report as a passing `cache` case that prints it. `--cache-clear` empties the cache whether or not the run uses it. A Databricks table was already read live.

*(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))* A local file is keyed by the file it resolves to, with its size, inode and times, so two projects on one machine that bind the same relative file name no longer read each other's cached columns, and a file that was rewritten no longer keeps its old schema for the hour. A binding that no single file answers (a pattern, a folder, a file that is not there) is read each time. An expired entry is removed when the next one is written. The keys of warehouse, cloud and streaming resources are unchanged.

*(since 0.59.0)* When what a `{{ env.NAME }}` holds does not fit the schema, or is no known platform, layer or column type, the message quotes `{{ env.NAME }}` as the contract writes it, not the value:

```text
exposes[0].contract.schema[0].type: '{{ env.READER_TYPE }}' is not valid under any of the given schemas
```

## Quality rules the native engine runs

The native engine evaluates each expose's `contract.dq.rules[]` against the data. The table is how a
contract of FLUID 0.7 is read; for the preview, see [Quality rules of 0.8.0](#quality-rules-of-0-8-0).

*(since 0.58.0)* On Snowflake the engine finds a column that the contract writes in lower case, such
as `loan_id` for the `LOAN_ID` that `fluid apply` creates. Through 0.57.0 such a rule was reported as
not executed.

| Rule `type` | What it computes |
| --- | --- |
| `completeness` | Share of non-null values in the `selector` column, compared with `threshold` using `operator`. |
| `uniqueness` | Share of distinct values in the column. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `selector` that lists several columns is one composite key: see [Uniqueness over several columns](#uniqueness-over-several-columns). |
| `accuracy` | Compares the column's values with `threshold` using `operator`. *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* It is a numeric bound: a column that is not a number makes the rule not executed, see [Rules that are not executed](#rules-that-are-not-executed). |
| `valid_values` (alias `validity`) | Every non-null value must be allowed. The schema has no field for the list, so the rule's `description` holds it, as `status valid values: paid, refunded.`; a list there wins. Without one, every declaration the column makes must hold: its `enum`, `regex` and `range` validationRules, and its `labels.references` *(since 0.57.0, a column with none of these gives the levels of its type, such as `enum('bike','car')`)* (resolved on Databricks, *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* and on the local provider, see [Reference rules on the local provider](#reference-rules-on-the-local-provider); *(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* a product outside the contract's scope is not read; elsewhere the rule fails and says nothing was checked). A rule that finds no list and no column declaration fails at its severity and says nothing was checked. See [what a `valid_values` rule allows](../providers/databricks.md#what-a-valid-values-rule-allows). |
| `freshness` | Age of the newest timestamp in the `selector` column, compared with `window`. |
| `anomaly_detection` | Row-count check: `selector: '*'` means `COUNT(*)`, compared with `threshold`. One numeric column gives the bound `accuracy` computes. *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* A `selector` that lists several columns is not executed: see [Rules that are not executed](#rules-that-are-not-executed). *(since 0.50.0, [forge-cli #1291](https://github.com/Agenticstiger/forge-cli/pull/1291))* A rule that names a `window` is not executed either: see [A rule that names a window](#a-rule-that-names-a-window). |
| `condition` | *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A FLUID SQL/1 `check` that each covered row satisfies, with `when`, `group` and a share: see [Condition rules](#condition-rules). Needs `fluidVersion: 0.7.7`.  |

`schema` and `drift_detection` are valid in the contract and are not implemented. The engine reports them as failures at the rule's own severity, with the message `this gate is NOT being enforced`, so a gate nobody runs cannot read as green. `--engine soda` does not map them either.

<a id="valid-values-thresholds"></a>

*(since 0.57.0)* **A `valid_values` threshold is used.** With `>=` or `>` and a number from 0 to below 1, the rule passes when that share of the rows with a value holds an allowed value. Without such a threshold every value has to be allowed. A threshold of `0` with `>=` is not read as a share: every value has to be allowed. For a rentals file with `bike`, `car`, `bike`, `boat` and one empty value in `kind`, 3 of 4 values are allowed:

```yaml
dq:
  rules:
    - id: kind_known
      type: valid_values
      selector: kind
      description: "kind valid values: bike, car."
      operator: ">="
      threshold: 0.7
      severity: error
```

With `threshold: 0.7` it passes. With `0.9` it fails:

```text
kind valid values: bike, car: 1 of 4 values in 'kind' are not allowed (75% allowed, at least 90% asked)
```

A column of type `enum(...)` is compared as a string in the schema check. *(since 0.58.0)* It no longer warns `Non-standard column type`, so `--strict` passes it. A CSV or TSV file with a header and no rows has no types, so only its column names are compared.

**An empty table.** *(since 0.49.0, [forge-cli #1278](https://github.com/Agenticstiger/forge-cli/pull/1278))* The rules answer an empty file or table as follows, measured on a CSV with a header and no rows: `completeness` fails at `0.00%`, an `anomaly_detection` rule with `selector: '*'` reports the row count `0` against its `threshold`, and `uniqueness` passes as "not measured", because no key can repeat there. A `uniqueness` rule over a key that no row completes (a NULL in a key column) is also not measured. A key with a complete, repeated combination fails as before. To catch missing data, write a `completeness` rule on the key's columns, or an `anomaly_detection` rule with `selector: '*'` for the row count; do not rely on `uniqueness`.

**Time is judged in UTC.** *(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))* On a local file, `fluid test` and `fluid contract-validation` set the DuckDB connection's zone to UTC, whatever the machine's zone is. A timestamp without a zone is read as UTC, so data written in the machine's own local time with no zone ages by that zone's offset: write it with its zone. `DATE(x)`, `CURRENT_DATE`, the hour, `date_trunc`, `strftime`, a freshness rule and the cast of a timestamp with a zone are taken in UTC too, so a rule such as `order_date <= CURRENT_DATE` can read differently for the hours of a day in which the machine's date is not the UTC date. Nothing changes on a machine in UTC.

A rule's severity decides the result: `info` failures are recorded and count as passed, `warn` shows as a warning and exits `0`, and `error` and `critical` fail the run with exit `1`.

*(from 0.55.0, [forge-cli #1505](https://github.com/Agenticstiger/forge-cli/pull/1505))* The dbt tests of `fluid generate dbt-tests` and `fluid generate transformation` follow the rules too:

- A `warn` or `info` rule gives a test with `config: {severity: warn}`, so `dbt test` reports a violation and does not fail. Where a column's own constraint (`required`, a key, a value list) asks for the same check, the constraint still fails the run.
- A completeness rule with a `threshold` below 1 gives `dbt_utils.not_null_proportion` with that share. A comparison that test cannot make (`>`, `<`, `!=`) and a threshold outside 0 to 1 give a test that fails.
- A completeness or `valid_values` rule over several columns gives each column its test.
- *(since 0.57.0)* A `valid_values` rule with a threshold below 1 gives `fluid_accepted_share`, a test with its own macro, in place of `accepted_values`. When `fluid generate dbt-tests` finds no macro folder, the rule keeps `accepted_values`, which allows no other value, and a warning says so: pass `--macros-dir`. [`fluid import`](./import.md) reads the test back from a dbt project.
- *(since 0.57.0)* The SodaCL export bounds `invalid_percent` for such a rule. Soda counts over all rows and rounds to two decimals, so the check is never stricter than the rule. It is looser when values are missing, and otherwise by less than 0.01 percentage points.
- On an empty table the dbt test passes, while `fluid test` reads the share of no rows as 0. Add a row-count rule where a table must not be empty.

### Reference rules on the local provider

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `valid_values` rule on a column that declares `labels.references: <product id>.<column>` is checked against that product's file by `fluid test` and by [`fluid contract-validation`](./contract-validation.md): every non-null value must exist in the referenced column, as dbt's `relationships` test and Soda's reference check read it. A NULL child passes. Through 0.45.0 the local provider could not look up another product's table, so the rule always failed with `but this platform cannot look up another product's table, so nothing was checked`.


*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A reference may name the expose: `<product id>.<expose id>.<column>`. With the short form `<product id>.<column>`, a topic or a warehouse table added beside a table no longer switches off every consumer's reference check: without an expose named, only the exposes a local check can open (judged on the binding alone) are candidates. Two it can open, or none, are refused with every candidate named and the three-part form as the fix, and a head that two products could own is refused instead of guessed. `fluid validate` warns (`contract_reference_unresolved`) about a reference `fluid test` cannot resolve in the workspace, and stays quiet without a workspace. Unity Catalog foreign keys still find the parent by the product's id, so the three-part form is not read there.

```yaml
# loans/contract.fluid.yaml, an expose of the product library.loans_v1
contract:
  schema:
    - name: book_id
      type: INTEGER
      labels:
        references: library.books_v1.book_id
  dq:
    rules:
      - id: loan_book_exists
        type: valid_values
        selector: book_id
        severity: error
```

With loans `10,1`, `11,2`, `12,9` and `13,` (no book), and a `books` file that has books 1, 2 and 3, the run fails on the loan of book 9 and ignores the loan with no book. The `Quality tests` row names the rule and reads:

```text
1 value(s) of 'book_id' are not in library.books_v1.book_id
```

Without the loan `12,9` the rule passes (`1 rule(s) passed`). How the product's file is found:

- **The product.** The one contract that declares the id, searched as an embedded-SQL build searches for a `consumes[]` upstream: the workspace (`fluid.workspace.yaml`) and the roots in `FLUID_UPSTREAM_CONTRACTS`, loaded with the run's `--env` overlay, with the same `{ env.* }` refusals. See [Workspaces](../concepts/workspaces.md#how-a-build-finds-the-products-it-consumes).
- **The expose.** The product's one expose that has the column. None, or several, is refused, naming them.
- **The file.** The expose's `location.path`, read as parquet, CSV or JSON. A glob or a folder works. A binding on another platform, or a DuckDB database file, is refused.
- **The grant.** The file is granted to the check's SQL before the connection locks, and only inside the contract's directory, its workspace, the roots in `FLUID_UPSTREAM_CONTRACTS` and the directories in `FLUID_DUCKDB_ALLOWED_DIRS` (see [the DuckDB sandbox](../advanced/duckdb-sandbox.md#what-each-kind-of-sql-can-reach)).

*(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* A reference reads only a product in the contract's scope: the contract's own product, a product its `consumes[]` lists, or a product the operator names in `FLUID_QUALITY_REFERENCE_ALLOWLIST` (comma-separated product ids). Here `loans` lists no `consumes[]` entry for `library.books_v1`, so the rule reads no file and the run fails:

```text
Rule 'loan_book_exists' checks 'book_id' against library.books_v1.book_id, but library.books_v1 is not this product and consumes[] does not list it (list it in consumes[], or, as the operator, in FLUID_QUALITY_REFERENCE_ALLOWLIST), so nothing was checked
```

The answer does not depend on the data: good loans fail the same way. A rule of severity `error` or `critical` exits `1`; a `warn` rule shows as a warning and exits `0`. [`fluid validate`](./validate.md#contract-rules) warns about it beforehand (`contract_reference_outside_scope`). To bring the product into scope, pick one:

- List the product in `consumes[]`: `- productId: library.books_v1` with `exposeId: books`.
- For a product that consumes nothing, such as a source-aligned one, the operator sets `FLUID_QUALITY_REFERENCE_ALLOWLIST=library.books_v1` in the shell or CI environment that runs `fluid test`. A project's `.env` file cannot set it: a value there is ignored, and the rule is refused as above.

The product id must match whole: `library.books` does not bring in `library.books_v1`, and `library.books_v1_extra` does not either. Through 0.50.1 the local provider read the product's file whatever `consumes[]` said, as long as the workspace held the product.

A reference that cannot be read is never reported as passed. The rule fails at its own severity and says why, ending in `so nothing was checked`, naming the path or the id:

```text
Rule 'loan_book_exists' checks 'book_id' against library.books_v1.book_id, but /work/books/data/books.csv does not exist, so library.books_v1 has not been built here (expose books), so nothing was checked
```

```text
Rule 'loan_book_exists' checks 'book_id' against library.books_v1.book_id, but no contract in the workspace declares id 'library.books_v1'. Looked in /work (the workspace root), four directories deep, in files named contract.fluid.yaml or contract.fluid.json, so nothing was checked
```

```text
Rule 'loan_book_exists' checks 'book_id' against library.books_v1.book_id, but The contract declares '/work/outside/books.csv' (/work/outside/books.csv), outside the directories it may read and write (/work/loans, /work/elsewhere). The operator can allow a directory with FLUID_DUCKDB_ALLOWED_DIRS., so nothing was checked
```

The last one is the upstream file sitting outside every granted directory. List its directory in `FLUID_DUCKDB_ALLOWED_DIRS` in the shell or CI environment that runs the check, and the rule runs. Run `fluid test` after the upstream product has been built, since the check reads the file the upstream wrote. These outputs came from forge-cli `main`, on two products `library.books_v1` and `library.loans_v1`, with long paths shortened to `/work`.

### Uniqueness over several columns

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `uniqueness` rule whose `selector` lists several columns checks their combination. A row with a NULL in any key column leaves both counts, as Soda and datacontract-cli leave it out, so the share is the distinct combinations over the rows whose key columns all hold a value. Through 0.45.0 `fluid test` reported such a rule as not executed (`Rule 'site_change_unique' is a uniqueness rule over 2 columns; a uniqueness rule takes one column, so nothing was checked. Write one rule per column.`), and the other surfaces refused it or wrote a column named `site_id,changed_at`.

```yaml
rules:
  - id: site_change_unique
    type: uniqueness
    selector: "site_id,changed_at"
    severity: error
```

For the rows `S1,2026-01-01`, `S1,2026-01-01`, `S2,2026-01-02` and `S3` with no `changed_at`, the last row is left out and two of the three combinations are distinct, so the rule fails the default threshold of 1.0:

```text
site_change_unique: uniqueness for 'site_id, changed_at' (the combination) is 66.67%
```

A column named twice, an empty column name (`site_id,`) and a column the expose's schema does not declare are refused. `fluid test` reports the rule as not executed, at its own severity, with the fix, and [`fluid validate`](./validate.md#finding-codes-and-issues) warns before any data is read (`ERR_CONTRACT_DQ_RULE_NOT_EXECUTED`). The messages of `fluid validate`:

```text
 1. exposes[0].contract.dq.rules[0]: rule 'site_change_unique' lists column 'site_id' twice in its key, so fluid test reports it as not executed and nothing is checked. List each column of the key once.
 1. exposes[0].contract.dq.rules[0]: rule 'site_change_unique' lists 'missing_col' in its key, which the expose's schema does not declare, so fluid test reports it as not executed and nothing is checked. Name columns of exposes[].contract.schema, or declare the column there.
 1. exposes[0].contract.dq.rules[0]: rule 'site_change_unique' has an empty column name in its key, so fluid test reports it as not executed and nothing is checked. Write each column once, comma-separated, with none missing: 'site_id,changed_at'.
```

The same warning covers a `freshness` rule that lists several columns: `rule 'site_fresh' is a freshness rule over 2 columns, and takes one, so fluid test reports it as not executed and nothing is checked. Write one freshness rule per column.` The other surfaces read the key the same way, with a NULL in any key column left out:

| Surface | The composite rule |
| --- | --- |
| `fluid test --engine soda` | SodaCL `duplicate_count(site_id, changed_at) = 0`, under `checks for sites:`. The SodaCL came from the exporter, and no Soda install ran it. |
| [`fluid odcs export`](./odcs.md#quality-rules-in-the-export) | One object-level `duplicateValues` check that names the columns. |
| [`fluid generate dbt-tests`](./generate.md#a-uniqueness-rule-over-several-columns) | The `fluid_unique_combination` test, with a macro forge writes next to the schema. |
| [A Databricks dbt job and a Lakeflow pipeline](../providers/databricks.md#what-each-rule-runs) | A singular test, or a check view, over the same key. |

The outputs above came from forge-cli `main`, on a local product `garden.sites_v1` with a CSV file of those four rows.

### Rules from `contract.quality[]` and `contract.invariants[]`

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `fluid test` runs every `exposes[].contract.quality[]` expression and judges every `contract.invariants[]` rule. Through 0.47.0 these were validated and never run, so a rule that every row fails read as passed and was missing from `checks[]`. Each entry is now one rule, counted in `checks[]`, the JUnit file and the data-quality total.

```yaml
contract:
  quality:
    - {rule: yield_positive, expression: "yield_kg > 0", severity: error}
    - {rule: area_known, expression: "area IS NOT NULL", severity: warning}
  invariants:
    - id: area_positive
      check: "area > 0"
      mustBeLessOrEqualTo: 0
      unit: rows
```

On a table of three rows where one has a negative `yield_kg` and one has an area of 0, the quality row of the report reads:

```text
Rule 'yield_positive': 1 of 3 row(s) do not satisfy the expression (a NULL result counts as a failure); Invariant 'area_positive' on 'plots': 1 of 3 row(s) violate it, outside its band
```

**Quality expressions.**

- An expression is one condition over the expose's own columns that calls only built-in functions: no aggregate, window, subquery, comment, qualified name, or user, system or remote function.
- A row fails when `(<expression>) IS NOT TRUE`, so a NULL fails.
- The expression is parsed in the engine's dialect, and the SQL that runs is printed from the parsed tree.
- Local DuckDB runs it in the existing [sandbox](../advanced/duckdb-sandbox.md) with a memory limit and a 60 second stop. BigQuery runs it with a 100 GiB byte cap and a 120 second job timeout. Databricks runs it with a 120 second statement timeout.
- An expression that uses `~`, `!~` or `SIMILAR TO` is refused: the engines read those as a full or a partial match, so write `regexp_matches(...)`, `REGEXP_CONTAINS(...)` or `RLIKE`. On Databricks an expression holding `${...}` is refused too (the warehouse replaces it before parsing), and every column name is printed quoted, so a column called `user` is never read as a function.
- Casts name only plain types (whole-number sizes), units come from a closed list, an interval is a number with a unit, and DuckDB's positional `#n` column is refused.

**Invariants.** The rules written beside them (identifier formats, shared columns and attributes) are judged too. Each is one check, reported by its id with the rows it covers and the rows that violate it. On local DuckDB every expose that is a file gets one view, and a file outside the contract's directory or its workspace has no view, so its rules read "not executed". On BigQuery and Databricks each expose is the table its binding names. Numeric invariants on BigQuery use an exact-number cast with no type parameter, and a floating-point value is rounded to the scale first, as the other engines cast it.

Where a rule cannot run, `fluid test` lists it as not executed, a failed check at the rule's own severity with `actual: "not executed"`, and never as passed. The quality row reads "N rule(s) not passed or not executed" instead of "passed" when a rule did not run.

| Where | Reads "not executed" |
|---|---|
| Snowflake | every `quality[]` expression, invariant and condition rule, while Snowflake is on hold for those. The other `dq.rules[]` run. *(since 0.58.0)* In a contract of 0.8.0 a `quality[]` expression reads "not checked" instead, which fails no run |
| AWS | for a contract of 0.7, every data quality rule, `dq.rules[]`, `quality[]` and invariants, one by one at its own severity (it used to be one info line). *(since 0.58.0)* For a contract of 0.8.0 each rule reads "not checked" instead, which fails no run |
| `--engine soda` | every `quality[]` expression and every invariant, with an exit code other than 0, as for a `dq` rule with no SodaCL form |
| Any platform with no live check | every rule, by id |
| Any engine | a refused expression, or an engine error |

A rule declared with no band is never counted as passed. An engine's own error text is never printed: the message names the rule, the engine and the error's class, with a hint made from the rule (the functions and columns it uses), in the report, the JUnit file and the log. The same holds for the provider-level failure line and the Databricks reference lookup. `fluid test --help` says which engine reads which rules.

`fluid validate` adds one note per `contract.quality[]` rule (event `contract_quality_expression`) saying where `fluid test` runs it, and a warning, not a note, when an error-severity rule can never run on its platform. `fluid validate --strict` therefore fails for a Snowflake, AWS or other contract with an error-severity `quality[]` rule, and for a reference `fluid test` cannot resolve in the workspace. *(since 0.58.0)* For a 0.8.0 contract on AWS or Snowflake it is a note that says the rule is not checked, so `--strict` passes it.

A product whose rules fail, or cannot run, now exits `1` at `error` or `critical`. Through 0.47.0 such a rule was read as passed and left out of the checks, so a contract whose `quality[]` rules all failed still exited `0`.

*(since 0.56.0)* A rule is judged on the declared file when that file is there, also when its name holds `*`, `?` or `[`, which DuckDB reads as a pattern. DuckDB reads such a file through a link with a plain name in a private temporary folder. Such a name can still fail the check of the binding, and `fluid test` then ends with exit 1: give the file a plain name. Where no link can be made, or the name also holds a backslash, the rules of a check that reads other files too are not executed.

### Condition rules

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A `dq` rule of `type: condition` (schema 0.7.7) says that a share of the rows it covers must satisfy a FLUID SQL/1 `check`. It covers what no per-row rule can say: that the bookings of one reading room never overlap, or that a document has at most one approved current version. It needs `fluidVersion: "0.7.7"`; a 0.7.6 contract that uses it fails `fluid validate`.

```yaml
contract:
  dq:
    rules:
      - id: bookings_do_not_overlap
        type: condition
        severity: error
        group:
          by: [room_id]
          orderBy: [booked_from, booked_to]
          summaries:
            earlier_end: {function: max, column: booked_to, rows: before}
        check: "earlier_end IS NULL OR booked_from >= earlier_end"
      - id: one_current_approved_edition
        type: condition
        severity: error
        group:
          by: [catalogue_key]
          summaries:
            approved_current: {function: count, filter: "status = 'APPROVED' AND is_current"}
        when: "status = 'APPROVED' AND is_current"
        check: "approved_current <= 1"
```

| Field | Meaning |
|---|---|
| `check` | Required. A FLUID SQL/1 predicate over the row, and over the summaries of `group` by name. A covered row satisfies the rule when it is TRUE. FALSE and NULL violate it. |
| `when` | A FLUID SQL/1 predicate over the row (no summary name) that says which rows are covered. Without it every row is covered. A row on which a compared value is NULL is covered and violates the rule, so write `when` to leave such rows out. |
| `group` | Optional. `by` names one to six columns that make the group, `orderBy` names up to six columns that order it (ascending, number, date and timestamp columns), and `summaries` holds up to eight named values. |
| a summary | `function` is `count`, `sum`, `min` or `max`, `column` is the column summarized (none for `count`), `filter` is a predicate over the group row, and `rows` is `all` (the whole group, the row included) or `before` (the rows that sort earlier, the row excluded; it needs `orderBy`). `sum`, `min` and `max` of no row are NULL. |
| `threshold`, `operator` | The share of covered rows that must satisfy `check`, from 0 to 1 (default `1.0`, every covered row), with `>=`, `>`, `<=`, `<` or `==` (`!=` is refused). `threshold: 0.995` lets half a percent of the covered rows violate the rule. |

A group is the rows whose `by` and `orderBy` columns are all non-NULL; any other row is in no group and is not judged. **Rows that tie on every `orderBy` column come in either order**, so each may or may not count as before the other. List enough `orderBy` columns to make the order total when the verdict depends on it: `fluid validate` prints a note about it for every group with a `rows: before` summary.

`fluid validate` type-checks every text. It refuses an unknown or non-scalar column, a string `orderBy` column, `rows: before` without `orderBy`, `sum` over a column that is not a number, a path through a relationship inside a group rule, a summary name that clashes with a column, and `!=`, and reports each under `ERR_CONTRACT_DQ_CONDITION`.

On local DuckDB, BigQuery and Databricks, `fluid test` judges the rule and reports one check row per rule, with `rule_type: condition` and the covered and satisfied counts. On a small `bookings` table in which room A has three bookings and the third starts before the second ends, the run exits `1` and the report reads:

```text
Condition rule 'bookings_do_not_overlap' on 'bookings': 4 of 5 covered row(s) satisfy it, outside its band
```

```json
{
  "name": "bookings.bookings_do_not_overlap",
  "category": "quality",
  "passed": false,
  "severity": "error",
  "expected": "the share of covered rows that satisfy it must be at least 100%",
  "actual": "4 of 5 covered row(s) satisfy it",
  "rule_id": "bookings_do_not_overlap",
  "rule_type": "condition",
  "expose_id": "bookings"
}
```

Where it runs:

| Where | What happens |
|---|---|
| Local DuckDB, BigQuery, Databricks | Judged. The three engines give the same covered and satisfied counts, ties included. |
| Snowflake (condition rules are on hold there), AWS, `--engine soda` | Listed as not executed, at the rule's own severity (see [Rules that are not executed](#rules-that-are-not-executed)). The SodaCL export lists it as not mapped. |
| A Lakeflow pipeline | Refused by name. |
| The typed dq engine | Skips it. |

Other consumers read the same rule. `fluid generate dbt-tests` and a Databricks dbt job write it as one test (a `fluid_rule` test named `fluid_<rule id>` whose SQL counts the covered and the violating rows), and the [ODCS export](./odcs.md) writes a `sql` rule whose query returns the percentage of violating rows against `mustBeLessOrEqualTo`. A rule that covers no row holds, in the exported ODCS rule and in the masking check too. The SQL is printed from the parsed trees, with quoted, validated names, over the declared columns the rule reads and never `*`.

### Rules that are not checked

*(since 0.57.0)* A rule that asks nothing is reported as **not checked**, not as passed:

- a `freshness` rule with no `window`;
- an `anomaly_detection` rule on `*` with no `threshold`, while the table has rows (an empty table still fails);
- a `schema` rule on an expose that declares no columns.

```text
Data-quality rules: 1 passed, 3 not checked
```

The exit code does not change, also with `--strict`. In `--output json`, the summary has `checks_not_checked`, and the rule has `"not_checked": true` and `"passed": false`. A script that reads `passed` should read `not_checked` too. `--output junit` marks the case as `skipped`, `--results-table` writes no row for it, and [`fluid validate`](./validate.md#validation-notes) names each such rule in a note. To have the rule checked, state the `window`, the `threshold` or the columns.

### Rules that are not executed

*(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* A rule that cannot be read as the check it names is reported as not executed, at its own severity. Through 0.46.0 such a rule was compared anyway: an `anomaly_detection` rule over several columns and an `accuracy` rule over a column that is not a number were read as a bound on each column's smallest value (the largest for `<` and `<=`, a count of violating rows for `==` and `!=`), so it failed, or passed, on a comparison that never made sense. A rule such as this one failed on a table whose `run_hours` only ever rises:

```yaml
- id: readings_monotonic
  type: anomaly_detection
  selector: machine_id,reading_ts,run_hours
  threshold: 1.0
  operator: ">="
  severity: warn
  description: run_hours must not fall between consecutive readings of the same machine_id.
```

Through 0.46.0, `fluid test --output json` gave the rule `"expected": ">= 1.0"` and `"actual": null`. Its message ended with values of the data, the smallest text and the smallest timestamp compared with 1.0:

```text
min value is outside the bound for 'machine_id' (M-001), 'reading_ts' (2026-06-01 00:00:00)
```

Now the issue reads:

```json
{
  "severity": "warn",
  "category": "quality",
  "message": "Rule 'readings_monotonic' (anomaly_detection over 'machine_id,reading_ts,run_hours') is an anomaly_detection rule over a column list, and a column list has no meaning for it: a sequence check per key needs an order column the contract cannot declare, so nothing was checked. Use selector '*' for a row count or one numeric column for a bound, and check a sequence in your own engine.",
  "path": "exposes[0].contract.dq.rules.readings_monotonic",
  "expected": "a bound over numeric columns",
  "actual": "not executed",
  "suggestion": null
}
```

It is neither a pass nor a failure on the data. The rule's `passed` is false, `actual` is `not executed`, and the issue carries the rule's own severity, so a rule nobody enforces never reads green: a `warn` rule leaves the exit code at `0`, and an `error` or `critical` rule exits `1`, as it did when it failed. The message names columns and types, never values of the data. The `summary` of the JSON counts the rule under `checks_failed`.

What is not executed:

- an `anomaly_detection` rule whose `selector` lists several columns (`a,` too), even when every column is a number: a check per key needs an order column, and the contract cannot declare one. `'*'` (the row count) and one numeric column (a bound) are the forms that run;
- an `accuracy` rule whose list has an empty element (`n_int,`);
- an `accuracy` rule whose list holds a part that is not a plain column name (letters, digits and underscores, starting with a letter or an underscore), such as `weight kg`;
- an `accuracy` rule, or an `anomaly_detection` rule over one column, over a column the schema declares as text, date, time, timestamp, boolean or binary. This is decided from the contract, before any data is read;
- the same two rules, with `>=`, `>`, `<=` or `<`, over a column whose smallest or largest value is not a number when the rule runs: text, a date, a timestamp or a boolean, in a column the schema does not declare or declares as another type. Numeric-looking text is not a number here, since its smallest value is the alphabetical one (`'10'` sorts before `'9'`);
- an `==` or `!=` bound over a column the schema does not declare, when the warehouse refuses the comparison. When the warehouse accepts it, the rule runs: on DuckDB, `!= 5` over an undeclared boolean column passed.

One column that is not a number makes the whole rule not executed, so a verdict over the numeric columns never hides the others. A rule over numeric columns or over `*` reads as before, and so does a column with no values: it still fails with `No data to check accuracy for 'empty'`. A check of a sequence, such as a value that never falls between consecutive readings of one key, needs an order column and a group that no rule field can state: run it in your own engine.

Some rules that passed through 0.46.0 are now not executed, so an `error` or `critical` one now exits `1`: an `accuracy` rule, or a one-column `anomaly_detection` rule, over numeric-looking text or a boolean column, which passed when the one value compared (the smallest or largest, in text order for text) converted to a number that met the bound; and an `anomaly_detection` rule over several numeric columns, which passed when each column met the bound.

#### A rule that names a window

*(since 0.50.0, [forge-cli #1291](https://github.com/Agenticstiger/forge-cli/pull/1291))*

A `window` (an ISO 8601 duration such as `P30D`) asks for this load to be judged against earlier loads, such as a row count against its 30-day average. forge-cli keeps no record of earlier loads, so nothing applies the window. An `anomaly_detection` rule that names one is reported as not executed, at its own severity, whatever its `threshold` and `operator` say. Through 0.49.0 `fluid test` read the rule without its window: over `*` as a row count above 0 or against a fixed `threshold`, and over a column as a bound, so it passed on any non-empty table whose count met the threshold (or that had none) and said "Anomaly detection OK".

```yaml
- id: loans_volume
  type: anomaly_detection
  selector: "*"
  threshold: 100
  operator: ">="
  severity: error
  window: P30D
```

The rule's `passed` is false and its `actual` is `not executed`. An `error` or `critical` rule exits `1`, and a `warn` or `info` rule leaves the exit code at `0` (`--strict` makes a `warn` rule exit `1`). Each engine and command reports it as follows:

- `fluid validate` says that the window is not applied: a warning for an `error` or `critical` rule, so `--strict` and `fluid ship` stop, and a note for `warn` and `info` ([Validation notes](./validate.md#validation-notes)). On an expose that [Databricks data quality monitoring](../providers/databricks.md#data-quality-monitoring) watches, it leaves the rule to the monitor, which judges the table against its own history.
- `fluid test --engine soda` lists the rule as having no SodaCL equivalent, instead of rendering `row_count > 0`, and exits `1` whatever its severity.
- The tests that [`fluid generate dbt-tests`](./generate.md) writes carry a test named `fluid_anomaly_detection_window_<rule id>` that fails, in place of a row-count or bound test. A Databricks dbt job writes no test for the rule: the monitor judges it, or, with monitoring turned off, the job is refused (`databricks-job-dq-rule`).

To check the row count, or a column, against `threshold` and `operator` alone, remove `window`. A rule without a window reads as before.

`fluid validate` reports the same rule before any data is read, when the contract alone shows it, by the rule's severity: a warning for `error` and `critical`, a note for `warn` and `info` ([Validation notes](./validate.md#validation-notes)). With `class` declared as a string, an `error` rule and a `warn` rule over it give:

```text
✅ Valid FLUID contract (schema v0.7.6)
⚠️  1 warning(s)
Validation completed in 0.018s
Validation Warnings:
====================
 1. exposes[0].contract.dq.rules[1]: rule 'class_is_numeric' bounds 'class' (text), which is not numeric (a bound compares numbers), so fluid test reports it as not executed and nothing is checked. Select numeric columns only.
Validation Notes:
=================
 1. exposes[0].contract.dq.rules[0]: rule 'class_weight_covered' bounds 'class' (text), which is not numeric (a bound compares numbers), so fluid test reports it as not executed and nothing is checked. Select numeric columns only.
```

`fluid validate --strict` exits `1` on the warning and `0` on the note. A column the schema does not declare is seen only when the rule runs, so only `fluid test` reports it. *(since 0.47.0, [forge-cli #1247](https://github.com/Agenticstiger/forge-cli/pull/1247))* `fluid validate` on a bundle, and so stage 2 of [`fluid ship`](./ship.md#what-stage-2-stops-on), reports the same findings. The outputs above came from forge-cli `main`, on a local product of machine readings with a CSV file of four rows.

## Quality rules of 0.8.0

*(since 0.58.0)* A contract of the [0.8.0 preview](../try-fluid-0.8.0.md) has these readings. A
contract of 0.7 is read as before.

- `completeness`, `uniqueness`, `valid_values` and `accuracy` are shares of rows from 0 to 1.
  Without a `threshold` the share has to be 1, and without an `operator` it is `>=`.
- `accuracy` is the share of rows that are right, as the rule's `description` says, so it is
  reported as **not checked**. To have values checked, write what a right value is in the column's
  `validationRules` and add a `valid_values` rule.
- `freshness` compares the age of the newest value with `window` by the `operator`, `<=` when none
  is named.
- A rule with a `window` that cannot be applied, and a `valid_values` rule with no list of allowed
  values anywhere, are reported as not checked.
- An output without rows, or a column without any value, gives most rules **nothing to measure**.
  That is no pass and no failure:

  ```text
  Data-quality rules: 3 passed, 1 nothing to measure
  ```

  In `--output json` the rule has `"nothing_to_measure": true` and `"passed": false`, and the
  summary has `checks_nothing_to_measure`. `--output junit` marks the case as `skipped`, and
  `--results-table` writes no row. A script that reads `passed` should read `not_checked` and
  `nothing_to_measure` too.

The dbt tests, the SodaCL and ODCS exports, the Databricks checks and the Snowflake data metric
functions have no "nothing to measure". What they report on an empty table is their own answer, so
ask `fluid test` there.

## How the declared column types are compared

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* `fluid test` compares a declared column type that carries arguments with what each side states, not by name. Through 0.48.0 a declared `decimal(12,2)` failed against anything but the identical text: a CSV column that DuckDB reads as DOUBLE, a BigQuery `NUMERIC` column, a Snowflake `NUMBER`, or the same decimal spelled `numeric(12,2)` or `number(12,2)`.

- **A decimal's precision and scale are compared where both sides state them** (a missing scale is 0). A declaration that states none matches any, and `decimal`, `numeric` and `number` are one type. A different precision or scale is an error.
- **A string's length is compared the same way.** A declared `varchar(255)` or `char(10)` matches an engine's plain VARCHAR, STRING or TEXT. A shorter string column is an error.
- **Where the engine states less than the contract, the run passes and says so.** A CSV, TSV or JSON file has no decimal type, so a DOUBLE or an integer stands in for a declared decimal, with an info note that precision and scale are not checked. An engine that reports no string length, or a longer one, gives an info note that the length is not enforced. A BigQuery `NUMERIC` column with no precision is a warning, since the column enforces no declared range.
- **A type of another family** (text, a date, or a float in a typed file such as Parquet) is still an error.

BigQuery now reads each column's precision, scale and maximum length. Snowflake's query reports none, so it says nothing about them. The "Non-standard column type" warning reads a type's name and not its arguments, so `decimal(12,2)` and `varchar(255)` no longer fail `fluid test --strict`. The Schema fields row of the text report names the columns that carry a type note instead of counting them as extra columns.

For a CSV file with `amount` declared `decimal(12,2)` and `member_name` declared `varchar(255)`, the run exits `0` (and `--strict` too), and the report carries two info notes:

```text
Field 'amount' is declared decimal(12,2) and read as DOUBLE: a csv file has no decimal type, so its precision and scale are not checked
Field 'member_name' is declared varchar(255) but the table reports no length, so the declared length is not enforced
```

The same `amount` column in a Parquet file that holds `DECIMAL(10,2)` exits `1`:

```text
Field 'amount' has incorrect precision or scale
  expected: decimal(12,2)   actual: DECIMAL(10,2)
  suggestion: Change the column to decimal(12,2), or declare the type the table holds (DECIMAL(10,2))
```

A contract that declares a decimal over a CSV or JSON file, or a string length, therefore passes now where it exited `1`. A BigQuery `NUMERIC` column with no precision against a declared `decimal(p,s)` is a warning, so `--strict` fails on it until the column or the contract states the same precision.

## When no live table was reached

*(since 0.50.2, [forge-cli #1318](https://github.com/Agenticstiger/forge-cli/pull/1318))* When a run reaches no live table, the `Resource exists`, `Schema fields` and `Row count / SLA` rows read `not checked (no live table was reached)` and count as skipped. That happens on any platform, for an incomplete location, a failed connection, or a platform with no live check. This run is on a BigQuery contract whose location names a project and a dataset but no table, on a machine without the BigQuery client package:

```text
╭───────────────────────────────────────────────────── fluid test ─────────────────────────────────────────────────────╮
│ ❌ Data Contract Test: library.books_v1                                                                              │
│ Version 0.0.0  |  Provider: gcp (BigQuery)                                                                           │
│ Duration: ...  |  ...                                                                                                │
╰──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
┏━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ #    ┃ Result ┃ Check                  ┃ Details                                                                     ┃
┡━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1    │ ✅     │ Schema syntax          │ Valid                                                                       │
│ 2    │ ✅     │ Provider connection    │ OK                                                                          │
│ 3    │ ❌     │ Binding configuration  │ google-cloud-bigquery package is required for GCP validation; Missing       │
│      │        │                        │ required property 'table' for GCP binding                                   │
│ 4    │ -      │ Resource exists        │ not checked (no live table was reached)                                     │
│ 5    │ -      │ Schema fields          │ not checked (no live table was reached)                                     │
│ 6    │ -      │ Row count / SLA        │ not checked (no live table was reached)                                     │
│ 7    │ -      │ Quality tests          │ No data-quality rules declared on any expose                                │
│ 8    │ ⚠️     │ Metadata / governance  │ 1 info/warning(s)                                                           │
└──────┴────────┴────────────────────────┴─────────────────────────────────────────────────────────────────────────────┘

❌ 2 passed  |  1 warned  |  1 failed  |  4 skipped  |  2 error(s)  |  1 warning(s)  |...
```

Through 0.50.1 the same run printed `1 exposed resource(s) found`, `All fields match` and `OK` for rows 4 to 6, and counted them as passed (`5 passed`), although no table had been read. The exit code is unchanged: this run exits `1` because of row 3. A `--no-data` run still prints `not checked (--no-data)` on these rows.

## Soda quality engine

`--engine soda` runs the contract's quality rules through [Soda](https://www.soda.io/) instead of the built-in checker:

```bash
fluid test contract.fluid.yaml --engine soda --datasource warehouse
fluid test contract.fluid.yaml --engine soda --datasource warehouse --output junit --output-file results.xml
```

- Forge renders the contract's quality rules to **SodaCL**, then shells out to the `soda` binary.
- The binary is resolved from `$SODA_EXECUTABLE`, then `PATH` — if neither resolves, the command fails with an install hint instead of a stack trace.
- `--datasource` names the Soda data source and is required in this mode. Without it the command exits with `--datasource is required when --engine soda is set`.
- `--output junit` writes JUnit XML that drops straight into a CI test report. *(since 0.56.0, [forge-cli #1561](https://github.com/Agenticstiger/forge-cli/pull/1561))* A character in a contract, an error or Soda's output that XML does not allow is spelled out, so a CI server can read the file. A failing rule becomes a `<failure>` with `type="DataQualityFailure[warn]"` (or the rule's own severity), and the `expected` and `actual` values in its body.
- Soda's `stderr` is secret-redacted before it is printed or embedded in a JUnit failure body.
- A rule with no SodaCL equivalent is listed and not checked, and the command exits `1`. *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* More rules have none: an `anomaly_detection` rule over several columns, which 0.46.0 lowered to `min(<column>) >= <threshold>` for each column, text and timestamp columns included, and an `accuracy` rule, or an `anomaly_detection` rule over one column, over a column the schema declares as text, date, time, timestamp, boolean or binary. An `accuracy` list over numeric columns is still lowered, one check per column. With every rule unmapped, no scan runs:

```text
❌ 1 declared data-quality rule(s) have no SodaCL equivalent and were NOT checked:
❌    - readings.readings_monotonic (type=anomaly_detection): the rule is an anomaly_detection rule over a column list, and a column list has no meaning for it: a sequence check per key needs an order column the contract cannot declare. Use selector '*' for a row count or one numeric column for a bound, and check a sequence in your own engine
```

A last line says that no Soda scan ran and nothing was checked. The output came from forge-cli `main`, with a stand-in for the `soda` binary that checks nothing.

## Results table and dashboard on Databricks

*(since 0.30.0, [forge-cli #867](https://github.com/Agenticstiger/forge-cli/pull/867))*

`--results-table` appends each run to a Unity Catalog table, so pass rates can be tracked over time. `--results-dashboard` keeps an AI/BI dashboard over that table.

```bash
fluid test contract.fluid.yaml \
  --results-table ops.dq.fluid_test_results \
  --results-dashboard "/Workspace/Shared/fluid/Data quality"
```

**What is written.** One row per check: each data-quality rule that ran, then each structural check of `fluid test` itself (`rule_type` is `structure` for those). They are the same cases as `--output junit`, which still works beside the flag. All rows of a run share a `run_id` and are appended in one statement, all or none. The columns are `run_id`, `run_time`, `product_id`, `product_version`, `layer`, `expose_id`, `table_name`, `rule_id`, `rule_type`, `severity`, `passed`, `observed_value`, `threshold`, `message` and `fluid_version`.

**The table.** It is created with `CREATE TABLE IF NOT EXISTS`, owned by the identity that first runs it. Forge never creates the catalog or the schema: create the schema first, and give the identity `USE CATALOG` on the catalog, `USE SCHEMA` and `CREATE TABLE` on the schema, and `MODIFY` on the table. The table is shared by every product, so it must not be in a product's own schema, which `fluid apply` owns. An existing table that lacks one of the columns above is not written to. The write runs on the warehouse `DATABRICKS_WAREHOUSE_ID` names, and signs in like [`fluid apply`](./apply.md) (`DATABRICKS_HOST` and a token or an OAuth client). It needs the `[databricks]` extra.

**The dashboard.** `--results-dashboard` takes a workspace path whose last part is the dashboard's name. It shows three counters (rules passed, products tested and failing rules, each over every product's latest run), each product's pass rate in its latest run, the daily pass rate per product, and a table of the failing checks of each product's latest run. A product's latest run is the latest one that tested data-quality rules, and the pass rates count those rules, not the structural checks. It is found by its path, so every run on any machine finds the same one:

- Missing: it is created and published.
- Present with the same definition and the same warehouse: left alone. It is published again only when the published copy is missing or older than the draft.
- Present with another definition or another warehouse: replaced and published again. An edit made in the dashboard editor is replaced then.

It is published without embedded credentials, so each viewer needs `SELECT` on the results table and access to the warehouse. A run prints `Dashboard created`, `Dashboard updated` or `Dashboard unchanged` with the path on stderr.

**When it is written.** After the report is printed, and before the exit code is decided, so a run that fails its rules is still recorded, and a `--output junit` file exists even when the write fails. A write that fails exits `1` with `test_results_write_failed` and the reason, and leaves the report as it was. A table that exists without one of the columns exits `1` with `test_results_table_mismatch`. A dashboard that cannot be made or published exits `1` with `test_results_dashboard_failed`; the rows are already written by then.

### Emailing the owner when checks fail

*(since 0.44.0, [forge-cli #1168](https://github.com/Agenticstiger/forge-cli/pull/1168))* `--results-alert FOLDER` works only with `--results-table`. It keeps one Databricks SQL alert per product, named `fluid <product id>: failed checks`, in that workspace folder. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* It keeps one per product and results table, named `fluid <product id>: failed checks (<results table>)`, and renames one an earlier release made under the product's name in the same folder, in place, on its next run: see [Object names and two deployments](../providers/databricks.md#object-names-and-two-deployments).

```bash
fluid test contract.fluid.yaml \
  --results-table ops.dq.results \
  --results-alert "/Workspace/Users/<ci identity>/fluid alerts"
```

- **What it watches.** Every hour it counts the failed checks of the product's latest run in the results table, and emails `metadata.owner.email` when there are any. It emails again once a day while checks keep failing, and once more on recovery. Every failed rule counts, whatever its severity: `warn` and `info` rules too. A structural check counts when it has an error; one that only has a warning or an info note is written as passed, so it does not count. The query selects a count only, so no value leaves the table in an email:

  ```text
  SELECT count(*) AS failed FROM `ops`.`dq`.`results` WHERE product_id = 'library.catalog_v1' AND NOT passed AND run_time = (SELECT MAX(run_time) FROM `ops`.`dq`.`results` WHERE product_id = 'library.catalog_v1')
  ```

  The alert runs on the warehouse `DATABRICKS_WAREHOUSE_ID` names, hourly (UTC), with `empty_result_state: ERROR` since the query always returns one row. Its summary is `library.catalog_v1: the latest fluid test run has failed checks (see ops.dq.results)`.
- **It is found by its name, in the folder,** so every run on any machine finds the same one. A trashed alert is skipped.
  - **Missing:** it is created, with the folder, once the folder's permissions pass the check below.
  - **Present with the same definition:** left alone.
  - **Present with another query, recipient, warehouse, evaluation, schedule or summary:** updated, and the status line names what it replaced. An edit made in the workspace is replaced then.
  - **Paused:** it keeps its pause, and its definition is still kept current. Resume it in the workspace to be emailed.
  - **Several of that name in the folder, or more alerts in the workspace than forge reads** (50 pages of 100, so 5,000): the run refuses and changes nothing.
- **The owner must be a user of the workspace.** `metadata.owner.email` has to be one address, and Databricks refuses the alert otherwise.

A run prints one status line on stderr:

```text
Alert created: /Workspace/Users/ci@example.org/fluid alerts/fluid library.catalog_v1: failed checks
Alert unchanged: /Workspace/Users/ci@example.org/fluid alerts/fluid library.catalog_v1: failed checks
Alert updated: /Workspace/Users/ci@example.org/fluid alerts/fluid library.catalog_v1: failed checks (replaced: recipients; edits made in the workspace are replaced)
Alert updated: /Workspace/Users/ci@example.org/fluid alerts/fluid library.catalog_v1: failed checks (replaced: query; edits made in the workspace are replaced) (paused: resume it in the workspace to be emailed)
```

**Choose the folder with care.** The alert runs as the identity that runs `fluid test`, and it takes its folder's permissions: whoever may edit the folder may change what the alert's query reads and whom it emails. So forge refuses a folder every workspace user can change, and the advice is a folder only the identity that runs `fluid test` can edit, such as `/Workspace/Users/<ci identity>/fluid alerts`.

- `/Workspace/Shared` (or `/Shared`) and anything under it is refused before any test runs, with exit `2`, since every workspace user holds `CAN_MANAGE` there. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* Through 0.44.0 the suggestions printed under every refusal of this kind also said to take `CAN_EDIT` and `CAN_MANAGE` away from the `users` groups, which cannot be done on `/Workspace/Shared`. They now point only at a folder the identity that runs `fluid test` alone can edit. A refusal for any other folder still gives that advice in its `fix:` line.
- Any other folder on which the `users` or `account users` group holds `CAN_EDIT` or `CAN_MANAGE`, set on the folder or inherited from a folder above it, is refused after the results are written, with exit `1`. So is a folder whose permissions cannot be read (reading them takes `CAN_MANAGE` on it). No alert is created, changed or kept in it, and a refusal that finds an alert already there says to move it to the trash, since it still runs as this identity. The same refusal covers a path that is not a folder, and permissions that name no user or an access level forge does not know. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* A folder that does not exist yet is checked before it is made. forge reads the permissions of the nearest folder that exists, which the new folder would inherit, and applies the same rule to them. When they let every workspace user edit or manage it, nothing is made, and the refusal names the folder you asked for and the parent whose permissions it would inherit (see the third example below). When that parent is not a folder, or its permissions cannot be read or do not say plainly whether every workspace user can edit it, the check passes: an identity that may make a folder need not manage its parent. The folder is then made, and its own permissions are checked before any alert is created. Through 0.44.0 the folder was made first and checked after, so a refused run left an empty folder behind. A folder that exists is checked as before.
- `CAN_READ` or `CAN_RUN` for all users is a note only: they can see the alert, not change it.

```text
❌ test_results_alert_unsafe_folder  [ERR_TEST_RESULTS_ALERT_UNSAFE_FOLDER]
  results_alert: /Workspace/Shared/alerts
  why: every workspace user holds CAN_MANAGE on /Workspace/Shared and every folder in it, and the alert runs as the identity that runs fluid test: any of them could change what its query reads and whom it emails
  fix: use a folder only the identity that runs fluid test can edit, such as /Workspace/Users/<ci identity>/fluid alerts
```

```text
❌ test_results_alert_unsafe_folder  [ERR_TEST_RESULTS_ALERT_UNSAFE_FOLDER]
  results_alert: /Workspace/Users/team@example.org/open alerts
  why: every workspace user holds CAN_EDIT on /Workspace/Users/team@example.org/open alerts (the users group), and the alert runs as the identity that runs fluid test: any of them could change what its query reads and whom it emails
  fix: take CAN_EDIT and CAN_MANAGE on the folder away from users, or use a folder only the identity that runs fluid test can edit, such as /Workspace/Users/<ci identity>/fluid alerts
  group: users
  level: CAN_EDIT
```

```text
❌ test_results_alert_unsafe_folder  [ERR_TEST_RESULTS_ALERT_UNSAFE_FOLDER]
  results_alert: /Workspace/Users/ci@example.org/fluid alerts
  why: every workspace user holds CAN_EDIT on /Workspace/Users/ci@example.org (the users group), which /Workspace/Users/ci@example.org/fluid alerts would inherit, and the alert runs as the identity that runs fluid test: any of them could change what its query reads and whom it emails
  fix: take CAN_EDIT and CAN_MANAGE on /Workspace/Users/ci@example.org away from users, or use a folder only the identity that runs fluid test can edit, such as /Workspace/Users/<ci identity>/fluid alerts
  group: users
  level: CAN_EDIT
```

```text
Note: every workspace user holds CAN_READ on /Workspace/Users/team@example.org/read alerts (the users group): they can see the alert, not change it
```

*Known limit:* only the `users` and `account users` groups are checked. A folder that is open to everyone through another group, or to a large group you manage yourself, is not refused.

The alert step runs after the rows are written, and after the dashboard, so a failure there leaves the results in place. A failed dashboard does not stop the alert: the first failure is the error, and a later one is printed as `Also failed: <event>`.

| Alert error | Exit | When |
| --- | --- | --- |
| `test_results_alert_needs_table` | `2` | `--results-alert` without `--results-table`: `fix: add --results-table CATALOG.SCHEMA.TABLE`. |
| `test_results_alert_invalid` | `2` | The folder does not start with `/`, or has an empty, blank, `.` or `..` part, or holds a backslash or a control character. |
| `test_results_alert_unsafe_folder` | `2` before any test (`/Workspace/Shared`), `1` after the results (any other folder) | See above. |
| `test_results_alert_needs_owner` | `2` before any test, `1` after the results | `metadata.owner.email` is missing, or is not one address: `fix: set metadata.owner.email to an address that is a user of this workspace, or drop --results-alert`. The message never shows an address. |
| `test_results_alert_product_id` | `2` before any test, `1` after the results | The contract's `id` is missing or is not letters, digits, `.`, `_` and `-` (and does not start or end with `.` or `-`), since the alert is named after it. It also fails when the results rows carry another product id than the contract's. |
| `test_results_alert_duplicate` | `1` | More than one alert of that name sits in the folder: `fix: move all but one of them to the trash in the workspace, then rerun`. |
| `test_results_alert_list_too_long` | `1` | The workspace holds more alerts than forge reads, so it cannot tell whether this one exists, and it created nothing. |
| `test_results_alert_failed` | `1` | Any step of the alert failed (reading the alerts, creating the folder, creating or updating the alert, or finding `DATABRICKS_WAREHOUSE_ID`). The message holds the error and never the owner's address. The usual causes are an owner who is not a user of the workspace, and an identity without `CAN USE` on the warehouse. |

The owner address and the product id are checked before any test runs, on the contract with the `--env` overlay applied, and again after the results on the contract the run used.

These are refused before any check runs, with exit `2`:

| Flags | Error |
| --- | --- |
| `--results-dashboard` without `--results-table` | `test_results_dashboard_needs_table` |
| `--results-table` with `--engine soda` | `test_results_table_needs_native_engine` |
| `--results-table` with `--no-data` | `test_results_table_needs_live_checks` |
| A table that is not three parts, or a dashboard path that does not start with `/`, has no folder and name, or has an empty, `.` or `..` part | `test_results_table_invalid`, `test_results_dashboard_invalid` |
| A table in a schema that one of the contract's exposes uses | `test_results_table_in_product_schema`, with `fix: name a schema of its own, e.g. lib.dq.results` |

Without `DATABRICKS_HOST` set, the write fails after the report:

```text
❌ test_results_write_failed  [ERR_TEST_RESULTS_WRITE_FAILED]
  results_table: lib.dq.results
  error: UnsupportedBindingError: DATABRICKS_HOST is not set. The workspace comes from the environment only; without it the provider would use the DEFAULT profile of ~/.databrickscfg, whatever workspace that names.
```

*Not run for this page:* a write to a live workspace. The refusals and the failed write above were run on 0.43.1. How the table and the dashboard are created and updated is read from the code.

## Notes

- Use `test` when you want live-resource checks and `dq.rules` evaluated.
- Use [`fluid verify`](./verify.md) when you only need contract-to-deployed-state verification. Against the local provider, `verify` checks that the declared columns exist and, for an acquisition build, that the run landed rows; it did not evaluate `dq.rules` in a measured run where `fluid test` failed one at `error`.
- *(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* For an Iceberg expose that the local provider published, `fluid test` reads the landed Parquet file, not the table, and fails the `Resource exists` check when the last publish failed or the file was written again after it. See [`fluid verify` and `fluid test`](../providers/local.md#fluid-verify-and-fluid-test).
