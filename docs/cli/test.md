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
│ 5    │ ⚠️     │ Schema fields          │ 1 warning(s)                        │
│ 6    │ ✅     │ Row count / SLA        │ OK                                  │
│ 7    │ ⚠️     │ Quality tests          │ amount_not_negative — min value of  │
│      │        │                        │ 'amount' is -45.25                  │
│ 8    │ ⚠️     │ Metadata / governance  │ 1 info/warning(s)                   │
└──────┴────────┴────────────────────────┴─────────────────────────────────────┘

✅ 5 passed  |  3 warned  |  0 error(s)  |  2 warning(s)  |  0.23s
Data-quality rules: 1/2 passed
```

The exit code is `0`: the one failing rule has severity `warn`. Change that rule's severity to `error` and the same run exits `1`. [Add quality rules](./tasks/add-quality-rules.md) walks through how each severity and rule type behaves.

The local provider reads the data with DuckDB. If the `duckdb` package is missing (`pip install 'data-product-forge[local]'` installs it), check 3 fails with `duckdb package is required for local validation`.

## Key options

| Option | Description |
| --- | --- |
| `--env` | Apply an environment overlay. |
| `--provider` | Override the provider (`gcp`, `snowflake`, `aws`, `local`). Like every provider name, it must be registered in your install. |
| `--project`, `--region` | Override the project / account ID or region from the contract. |
| `--server` | Provider connection string or identifier, such as a Snowflake account locator. |
| `--strict` | Exit `1` on any warning. In the example above `--strict` exits `1`. *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* With `--env`, an overlay patch that lands on another entry is such a warning, shown as an "Environment overlay" row; see [`fluid validate`](./validate.md#env-and-environment-overlays). `--engine soda` does not read `--strict`. |
| `--no-data` | Skip live data validation: structure-only checks. Checks 4 to 7 print `not checked (--no-data)`. |
| `--output` | `text` (default), `json`, or `junit`. |
| `--output-file` | Write the report to a file instead of stdout. |
| `--no-cache` | Read the resource schema live instead of from the cache. |
| `--cache-ttl SECONDS` | Schema cache lifetime. Default `3600`. |
| `--cache-clear` | Clear the schema cache before running. |
| `--check-drift` | Compare against historical results. |
| `--publish URL` | Publish the results to a Data Mesh Manager / Entropy Data test-results endpoint, for example `https://api.entropy-data.com/api/test-results`. |
| `--results-table CATALOG.SCHEMA.TABLE` | Append the run's results to a Unity Catalog table. Databricks only, native engine only. *(since 0.30.0, [forge-cli #867](https://github.com/Agenticstiger/forge-cli/pull/867))* See [Results table and dashboard on Databricks](#results-table-and-dashboard-on-databricks). |
| `--results-dashboard WORKSPACE_PATH` | With `--results-table`: keep an AI/BI dashboard over that table. *(since 0.30.0, [forge-cli #867](https://github.com/Agenticstiger/forge-cli/pull/867))* |
| `--engine` | Quality engine: `native` (default) runs forge's built-in checks; `soda` runs the same rules through Soda. |
| `--datasource` | Soda data source to run against. Required with `--engine soda`. |
| `--soda-config` | Path to Soda `configuration.yml`. Defaults to Soda's auto-discovery. |

## The schema cache

`fluid test` reuses a cached copy of the resource's schema for up to `--cache-ttl` seconds (3600 by default). As of 0.18.1, a column you drop from the data can stay in the cache. In a measured run, a product was rebuilt without its `order_date` column, and `fluid test` reported no problem until `--cache-clear` (or `--no-cache`) made it read the file again and fail with `Field 'order_date' is missing from actual schema`. After you change the data or the contract's schema, run `fluid test ... --no-cache`.

## Quality rules the native engine runs

The native engine evaluates each expose's `contract.dq.rules[]` against the data:

| Rule `type` | What it computes |
| --- | --- |
| `completeness` | Share of non-null values in the `selector` column, compared with `threshold` using `operator`. |
| `uniqueness` | Share of distinct values in the column. |
| `accuracy` | Compares the column's values with `threshold` using `operator`. |
| `valid_values` (alias `validity`) | Every non-null value must be allowed. The schema has no field for the list, so the rule's `description` holds it, as `status valid values: paid, refunded.`; a list there wins. Without one, every declaration the column makes must hold: its `enum`, `regex` and `range` validationRules, and its `labels.references` (resolved on Databricks only; elsewhere the rule fails and says nothing was checked). A rule that finds no list and no column declaration fails at its severity and says nothing was checked. See [what a `valid_values` rule allows](../providers/databricks.md#what-a-valid-values-rule-allows). |
| `freshness` | Age of the newest timestamp in the `selector` column, compared with `window`. |
| `anomaly_detection` | Row-count check: `selector: '*'` means `COUNT(*)`, compared with `threshold`. |

`schema` and `drift_detection` are valid in the contract and are not implemented. The engine reports them as failures at the rule's own severity, with the message `this gate is NOT being enforced`, so a gate nobody runs cannot read as green. `--engine soda` does not map them either.

A rule's severity decides the result: `info` failures are recorded and count as passed, `warn` shows as a warning and exits `0`, and `error` and `critical` fail the run with exit `1`.

## Soda quality engine

`--engine soda` runs the contract's quality rules through [Soda](https://www.soda.io/) instead of the built-in checker:

```bash
fluid test contract.fluid.yaml --engine soda --datasource warehouse
fluid test contract.fluid.yaml --engine soda --datasource warehouse --output junit --output-file results.xml
```

- Forge renders the contract's quality rules to **SodaCL**, then shells out to the `soda` binary.
- The binary is resolved from `$SODA_EXECUTABLE`, then `PATH` — if neither resolves, the command fails with an install hint instead of a stack trace.
- `--datasource` names the Soda data source and is required in this mode. Without it the command exits with `--datasource is required when --engine soda is set`.
- `--output junit` writes JUnit XML that drops straight into a CI test report. A failing rule becomes a `<failure>` with `type="DataQualityFailure[warn]"` (or the rule's own severity), and the `expected` and `actual` values in its body.
- Soda's `stderr` is secret-redacted before it is printed or embedded in a JUnit failure body.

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
