# `fluid verify`

Stage 9 of the 11-stage pipeline. `fluid verify` reads what the build produced and compares it with the contract: a local file, a BigQuery table, an S3 prefix behind a Glue table, a Snowflake table, or a Databricks Unity Catalog table. Which checks run depends on that target.

## Syntax

```bash
fluid verify CONTRACT
```

`CONTRACT` is a contract YAML or a stage-1 bundle (`.tgz`). A relative `binding.location.path` resolves against the directory of the source contract, not the working directory, so the file the build wrote is the file verify reads wherever you run it from. A bundle records its source contract's directory.

## Examples

```bash
fluid verify contract.fluid.yaml
fluid verify contract.fluid.yaml --strict
fluid verify contract.fluid.yaml --require-every-port     # fail if any expose was skipped
fluid verify contract.fluid.yaml --expose orders
fluid verify contract.fluid.yaml --show-diffs
fluid verify runtime/bundle.tgz --env aws --strict --out runtime/verify-report.json
fluid verify contract.fluid.yaml --env aws --strict --state-drift
fluid verify contract.fluid.yaml --reconcile-dbt --strict          # contract <-> dbt schema drift
fluid verify contract.fluid.yaml --reconcile-lineage --strict      # contract <-> observed/published lineage
fluid verify contract.fluid.yaml --reconcile-dbt --reconcile-lineage --warn-only   # report, never fail
```

### What a failure looks like

A local CSV whose file has a column the contract does not declare:

```bash
fluid verify contract.fluid.yaml --strict
echo $?
```

```text
📋 Verifying: orders
   Format: csv
   Target: /.../output/orders.csv

   🔴 Severity: CRITICAL (Impact: HIGH)
   ...
   📊 Rows: 1

   🔍 Dimension 1: Schema Structure
      ❌ FAIL - Schema structure mismatch
         ✅ Matching: 3/3
         ⚠️  Not declared in the contract: note

   ⚪ Data types, constraints, location: not checked for local files (column names, row count and
masked-value shapes only)
...
1
```

Without `--strict` the same run reports the drift and exits `0`. Remove the extra column, or declare it in the contract, and the run exits `0` with `Match: 1`.

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* An output a local contract declares is read only where the local provider may write it: the contract's directory (unless that is a home or temp directory or `/`), its workspace with the roots `FLUID_UPSTREAM_CONTRACTS` names, and `FLUID_DUCKDB_ALLOWED_DIRS`. A declared path outside them is an error, and it reads the same whether the file exists or not. For an output on an object store the line about what is not checked reads `Data types, constraints: not checked (column names, row count and masked-value shapes of the object read through the store only)`, and for a local Iceberg expose the `Target:` line names the table. See [What `fluid verify` checks on a local file](../providers/local.md#what-fluid-verify-checks-on-a-local-file).

### When nothing was checked

*(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* A `--strict` run that checked nothing fails. When every expose was skipped, because no verifier covers its binding or because it is a [reference-only](#reference-only-contracts) table that its external pipeline has not built yet, the summary reads `Match: 0`, `Mismatch: 0` and `Error: 0`. An exit `0` there would tell a CI gate that something was checked when nothing was. So `fluid verify` exits `1`, names the exposes it skipped (five at most, then a count) and why, and says how to relax the gate.

A contract whose only expose is a Pub/Sub topic (`platform: gcp`, `format: pubsub_topic`), which no verifier covers:

```bash
fluid verify contract.fluid.yaml --strict
echo $?
```

```text
📋 Verifying: events_stream
   Format: pubsub_topic
...
   ⏭️  Skipped: No verifier for this GCP binding (format: pubsub_topic); `fluid apply` provisions it, stage 9 does not reconcile it

================================================================================
📊 Verification Summary
================================================================================
Total exposes: 1
✅ Match: 0
⚠️  Mismatch: 0
❌ Error: 0
⏭️  Skipped (no verifier for the format): 1
================================================================================
❌ --strict: nothing was verified: all 1 expose(s) were skipped (1 with no verifier for the binding: events_stream). forge-cli has no verifier for these bindings yet; pass --warn-only (in a generated
Jenkins pipeline, set VERIFY_STRICT=false) if the skip is expected.
1
```

A reference-only contract whose table does not exist yet fails the same way. Its last line asks for a re-run once the external pipeline has built the table:

```text
❌ --strict: nothing was verified: all 1 expose(s) were skipped (1 reference-only, not built yet: orders). Re-run once the external pipeline has built orders (the INFO line above each gives its
error), or pass --warn-only (in a generated Jenkins pipeline, set VERIFY_STRICT=false) if the skip is expected.
```

What a run that did check something does:

- **One verified expose is enough.** A contract with a local CSV that verifies beside the Pub/Sub topic exits `0` and lists the topic as skipped. A build's post-apply probe that read a run record counts as a check too. To fail on every skipped expose, use [`--require-every-port`](#requiring-every-port). It runs first, so a run that fails both prints only its message.
- **`--fail-on-warning` fails the same way.** The line starts with `--fail-on-warning:` in place of `--strict:`.
- **Without `--strict` or `--fail-on-warning`, nothing changes.** The skipped exposes are listed and the run exits `0`.

When the skip is expected, there are two ways to relax the gate:

| Switch | What happens |
| --- | --- |
| `--warn-only` | The failure becomes a warning and the run exits `0`: `⚠️  --warn-only: nothing was verified: all 1 expose(s) were skipped (1 with no verifier for the binding: events_stream). Not failing the build.` The switch also relaxes the other failures listed under it in [Key options](#key-options). |
| `VERIFY_STRICT=false` | In a generated pipeline, or in `fluid ship`, stage 9 runs `fluid verify` without `--strict`, so this failure and CRITICAL drift no longer fail it. See [Stage 9 on a fresh deploy](./ship.md#stage-9-on-a-fresh-deploy). |

A gate that skips every expose checks nothing. Relax it only while the skip is expected, for example until an external pipeline has built its first table.

## Key options

| Option | Description |
| --- | --- |
| `--expose`, `--expose-id` | Verify only a specific expose |
| `--streaming-timeout SECONDS` | *(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* For a [managed Flink](../advanced/managed-flink-iceberg.md) contract: how long to wait for a fresh Iceberg snapshot and a recent checkpoint before the run fails. Default `120`. `0` checks once and does not wait; a negative or non-finite value is refused. It has no effect on any other contract. |
| `--strict` | Exit non-zero on CRITICAL drift (see [Severity](#severity)). Non-critical drift (nullable-vs-required constraints, extra columns in a warehouse table) is reported and downgraded to a warning. Verification errors fail with or without `--strict`. *(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* It also fails a run that verified nothing: see [When nothing was checked](#when-nothing-was-checked). *(since 0.46.0)* It also fails an expose that carries a `scale`, `shift` or `permute` masking rule, which the data cannot show was applied; see [Masking rules that cannot be checked](#masking-rules-that-cannot-be-checked). *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* It passes one that a run record written on this machine vouches for. |
| `--fail-on-warning` | Exit non-zero on any mismatch, including the non-critical drift `--strict` downgrades. Use it for a CI gate that must not let a required-to-nullable change through. Works with or without `--strict`. *(since 0.46.0)* It fails an expose with a `scale`, `shift` or `permute` rule the same way. |
| `--out` | Write the JSON verification report to this path. No default: omit it and no report file is written. |
| `--release SRC` | *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))* The sealed release this run checks: a release directory or its `s3://` prefix. It is verified first and must be a release of the contract's product. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))* It must also be the release this run checks: verify rebuilds the contract's bundle digest the way `fluid bundle --format tgz` builds it, under `--env`, and refuses before any check (exit `2`, `verify_release_refused`) when `--env` is not the release's environment (no `--env` against a release that has one included) or the digest is not the one the release sealed (a contract edited since the seal, or another overlay). A stage-1 bundle given as the contract is compared by its own MANIFEST digest, and a bundle built for another `--env` is refused the same way (exit `2`, `verify_release_refused`), not with the loader's `bundle_env_mismatch` (exit `1`). The `--out` report (required with it) gains `release: {source, product, environment, identity_digest, code_digest, contract_digest, expose}`, where `environment` and `contract_digest` are what this run used, which [`fluid runs receipt record`](./runs.md#fluid-runs-receipt-record) requires. Not for a managed Flink contract. *(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* It compares `fluid.compute.yaml` too: see [Bundles and saved plans](./compute.md#bundles-and-saved-plans). |
| `--show-diffs` | Show field-by-field differences |
| `--reconcile-dbt` | Cross-check the contract schema against the build's dbt project (`models/**/schema.yml`) and flag drift. Static, warehouse-free. |
| `--reconcile-lineage` | Cross-check declared lineage against local run evidence and the catalog publish payload. Local-only, no network. |
| `--state-drift` | Also refresh the OpenTofu state that `fluid apply` keeps for a cloud contract, and fail on resources changed outside the apply, as [`fluid diff`](./diff.md) does. Skipped, with a note, when no state is reachable. |
| `--state-backend` | With `--state-drift`: the remote state `fluid apply` used. Defaults to `$FLUID_STATE_BACKEND`, else local; `""` forces local. |
| `--workspace-dir DIR` | With `--state-drift`: the directory `fluid apply` ran in. Default `.`. |
| `--warn-only` | Downgrade `--reconcile-dbt`, `--reconcile-lineage` and `--state-drift` drift to a warning (exit `0`). *(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* It also downgrades the nothing-verified failure to a warning. *(since 0.46.0)* It also downgrades the failure for a masking rule the data cannot show, and a missed freshness objective. |
| `--require-every-port` | *(since 0.33.0, [forge-cli #986](https://github.com/Agenticstiger/forge-cli/pull/986))* Exit `1` unless every expose was verified: each one that was skipped fails the run and is named. `--warn-only` does not downgrade it, and `--expose` beside it exits `2`. See [Requiring every port](#requiring-every-port). |
| `--athena-output-location S3_URI` | Where Athena writes the row-count query result. Env `FLUID_ATHENA_OUTPUT_LOCATION`. See [S3 and Glue](#s3-and-glue-athena). |
| `--athena-workgroup NAME` | Athena workgroup for the row-count query. Env `FLUID_ATHENA_WORKGROUP`, default `primary`. |
| `--athena-timeout SECONDS` | Stop the Athena row-count query and fail after this long. Env `FLUID_ATHENA_TIMEOUT_SECONDS`, default `300`. |
| `--env` | Apply an environment overlay. See [Per-environment overlays](../recipes/per-environment-overlays.md). An environment with no overlay logs `overlay_not_found` and runs on the base contract; [`--env` and environment overlays](./validate.md#env-and-environment-overlays) says when it fails instead. A stage-1 bundle built for another env is refused with `bundle_env_mismatch`. See [Environments and overlays](../concepts/environments-and-overlays.md#when-no-overlay-matches). |

For the Athena options the flag wins over the environment variable.

**Managed Flink.** *(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* A contract with a [managed Flink](../advanced/managed-flink-iceberg.md) build is verified as a whole: `--expose` is refused. `fluid verify` checks delivery from the catalog and the operator, not the rows. It reads the operator's reconciled spec, a recent checkpoint and the catalog's schema and latest committed snapshot, and waits up to `--streaming-timeout` for them. It prints one line per build and says what it did not check:

```text
Flink <build>: <status>; snapshot <snapshot id>; checkpoint <checkpoint id>; row-level read-back not checked
```

`--out` writes the evidence as JSON. The line comes from the CLI's source; no managed Flink cluster was available to capture it.

## What gets checked

*(from 0.55.0, [forge-cli #1517](https://github.com/Agenticstiger/forge-cli/pull/1517))*

- `--strict` exits `1` when the last run of an acquisition build failed or was cancelled, passed its dead-letter limit or row budget, or when the probes did not run. `--warn-only` downgrades it to a warning.
- Each expose is judged on its own. One that no build writes, or that reference builds alone write, is reference-only: a missing table is an INFO line. An empty BigQuery or Glue one is not gated only where the reference pattern is written down. Every other expose is held to its table.
- A check that could not look (a failed login, a BigQuery table that cannot be read, an unset variable, a missing path, a failed Iceberg publish) is an error on a reference-only expose too.
- A Databricks table that `fluid apply` refuses is an error, with or without `--strict`.

`fluid verify` picks a verifier from each expose's binding. Each expose gets one status in the summary and the JSON report: a match, a mismatch, an error (the target could not be checked), or `unsupported` (no verifier for it).

| Binding | Verifier |
| --- | --- |
| `format: csv`, `parquet`, `pq` or `local`, or no format, with no cloud binding. *(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* Also `platform: local` with `format: iceberg` | [Local file](#local-files) |
| `format: bigquery_table`, or a `gcp` binding that provisions a BigQuery table or view | [BigQuery](#bigquery) |
| `platform: aws`, `format: parquet` (or no format), or `format: iceberg` cataloged in Glue *(since 0.37.0)*, with `location.database`, `table` and `bucket` | [S3 and Glue](#s3-and-glue-athena) |
| `format: snowflake_table` or `snowflake_view` | [Snowflake](#snowflake) |
| `platform: databricks` | [Databricks](#databricks) |
| Another `gcp` binding (a GCS bucket, a Pub/Sub topic, an Iceberg warehouse) | `unsupported` |
| Another `aws` or `azure` binding that names a bucket | `unsupported` |
| Any other format | `unsupported` |

### What verify checks per platform

| Platform | Checked |
| --- | --- |
| Local file | Columns (`schema_structure`); masked columns hold treated values. The row count is reported, not compared. |
| BigQuery | Structure, types, constraints and location; `row_count`; masking; retention, encryption and `columnRestrictions` (policy tags) when the expose declares them. |
| S3 and Glue (Athena) | Table, columns, prefix and an Athena read; row count; masking; retention, encryption and Lake Formation column restrictions when the expose declares them. An Iceberg table also gets [`freshness`](#freshness-of-an-iceberg-table) when the expose declares `qos.freshnessSLO`. |
| Snowflake | Structure, types and constraints. *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* Also `grants`, `masking_policies` and `row_access_policy`, each when the expose declares what it checks, and `tags`, on an expose that declares a grant, a masking rule or a row filter: see [Snowflake](#snowflake). |
| Databricks | Structure, types and constraints; `USE CATALOG` for every reader; each dbt job exists exactly once. Since 0.27.0: the workspace's region against `binding.location.region`, the governance tags, and the bound column masks and row filter; with [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), the Delta history against `lifecycle.expire`. |

Dataset and table access grants (`accessPolicy.grants`) are not checked on any platform as of 0.18.1, except *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* a Snowflake table's, which `fluid verify` reads: see [Snowflake](#snowflake). [Governance parity](../concepts/governance-parity.md) sets what each cloud emits beside what verify reads back.

An `unsupported` expose prints `Skipped`, is counted separately in the summary and does not fail the run by itself. The exceptions are [`--require-every-port`](#requiring-every-port), and `--strict` or `--fail-on-warning` when no other expose was checked: see [When nothing was checked](#when-nothing-was-checked). It means `fluid verify` did not check it, not that the check passed:

```text
📋 Verifying: events
   Format: pubsub_topic
...
   ⏭️  Skipped: No verifier for this GCP binding (format: pubsub_topic); `fluid apply` provisions
it, stage 9 does not reconcile it
```

This table lists the dimensions each verifier reports. A blank cell means the dimension is not checked for that target.

| Dimension | Local file | BigQuery | S3 and Glue | Snowflake |
| --- | --- | --- | --- | --- |
| Schema structure (column names) | yes | yes | yes | yes |
| Data types | | yes | yes | yes |
| Constraints (`nullable` vs `required`) | | yes | | yes |
| Location | | region | S3 location | `region`, when declared *(since 0.52.0, [forge-cli #1400](https://github.com/Agenticstiger/forge-cli/pull/1400))* |
| `row_count` against the build's run records | | yes | yes | |
| `masking` | yes | yes | yes | |
| `retention` | | yes | yes | |
| `encryption` | | yes | yes | |
| `columnRestrictions` | | yes | yes | |
| `freshness` (Iceberg on AWS, with `qos.freshnessSLO`) | | | yes | |
| `grants`, `masking_policies`, `row_access_policy`, `tags` *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* | | | | when declared |
| `data_metric_functions` *(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* | | | | when a rule is measured by one |
| `time_travel` *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* | | | | when declared |
| `semantic_view` *(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* | | | | when the `semantics` build one |
| `storage_lifecycle` *(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* | | | | when `lifecycle.expire: true` |

`retention`, `encryption` and `columnRestrictions` run only when the expose declares the matching field. Each one reads the live platform, so a check that cannot run is an error: it fails `fluid verify` with or without `--strict`. *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* The Snowflake dimensions follow the same rule, except `tags` and `data_metric_functions`: a tag read that cannot run leaves that row not checked and fails nothing, and *(since 0.54.0)* a data metric function read that cannot run is a warning.

### Severity

Each mismatch is scored:

| Severity | When it fires | Remediation |
| --- | --- | --- |
| CRITICAL | A missing column, a type mismatch, a region or location mismatch, an empty table, a row count that breaks the build's rule, a cleartext value in a masked column, a retention, encryption or column-restriction mismatch. *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* On Snowflake, also a declared grant, masking policy or row access policy that is missing, and, on an expose that declares one of those, a missing or different attribution tag. *(since 0.54.0)* Also a data metric function that is missing, suspended or changed, a Time Travel retention other than the declared one, and a failed `semantic_view` row. For a local file, any column mismatch, extra columns included. | Manual intervention (table recreation, migration, or a rebuild of the output). |
| WARNING | `nullable` vs `required` mismatch (BigQuery and Snowflake). | Manual recommended; non-breaking but worth addressing. |
| INFO | A column in a warehouse or Glue table that the contract does not declare. An empty table with no run of its own, where the contract writes down a reference pattern. | Update the contract if the column is intentional. |
| SUCCESS | Everything matches. | No action. |

`--strict` fails on CRITICAL. `--fail-on-warning` also fails on WARNING and INFO. The JSON report carries the severity under `results.<expose>.severity.level`, so CI dashboards can key off it for red, amber and green.

*(since 0.53.0, [forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405))* On Snowflake, a declared column type is compared as the Snowflake type forge writes for it, here and in the column drift report of `fluid apply`. Through 0.52.x a table that forge made from `int64`, `uuid`, `struct` or another alias spelling was reported as a type mismatch. A column that an earlier release wrote as `VARCHAR`, where the contract declares `mediumint`, `datetime2`, `bytea`, `super` or another dialect spelling that now maps to its own type, still reports a type mismatch, and `fluid verify --strict` fails on it: forge does not convert an existing column. See [Snowflake columns the apply refuses](./apply.md#snowflake-columns-the-apply-refuses).

### Masking rules that cannot be checked

*(since 0.46.0)* `fluid verify` checks every non-null value of a column masked by `mask`, `hash`, `tokenize` or `encrypt` for its strategy's shape, and the values of a `permute` column against its declared levels. It cannot check a `scale` or a `shift` column from the data, so it reports it as not checkable instead of a pass, and counts a masking dimension of only such columns apart from a match. The run record of the landing says whether the rule was applied.

*(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* The console names every rule it cannot check. Through 0.46.0, with a `permute` rule beside a `scale` or a `shift` rule, it printed the pass line for the `permute` column and nothing for the other two, while `--format json` already marked them not checkable from the data. It now prints a line for each of them. This is `fluid verify --expose visits` on the masked file of [the masking example](../concepts/masking-distortions.md#a-small-example):

```text
   🔍 Dimension 2: Masking
      ✅ PASS - every non-null value has its strategy's shape: plan (permute); permute is not
checkable from the data (a file that was never masked holds the same levels), so --strict does not
count it as applied
         ⚪ fee (scale): not checkable from the data: scale keeps the column's type and leaves no
value shape, so a distorted file reads like an untouched one; the run record of the landing says
whether it was applied
         ⚪ visit_date (shift): not checkable from the data: shift keeps the column's type and
leaves no value shape, so a distorted file reads like an untouched one; the run record of the
landing says whether it was applied
```

Through 0.47.0, and in 0.48.0 wherever no run record vouches for the file (see below), `--strict` and `--fail-on-warning` fail the run for such an expose, because a file that was never masked would pass the same check (a `permute` column that passes its level check is reported the same way). `fluid ship` stage 9 and every generated pipeline run `--strict`: set `VERIFY_STRICT=false` in the pipeline, or pass `--warn-only` on a direct call. Each also relaxes other checks. [Checking with verify](../concepts/masking-distortions.md#checking-with-verify) shows the refusal and what each switch relaxes.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* **`--strict` passes a `scale`, `shift` or `permute` rule when a run record that this machine wrote vouches for the file.** The DuckDB runner records the SHA-256 and size of each local file it landed under such a rule, in the run record under `facets.landed.files`, and signs the record with this machine's own key. `verify` counts the rule as applied when all of these hold:

- the run succeeded and replaced the file (`full_refresh`);
- the record lists the file with its current digest and size, names the expose, and lists the rule's column with its strategy;
- this machine's key signed the record.

The record is evidence that forge wrote that file, not proof against someone who can edit both the record and the file. It names a rule's strategy and column, not its parameters or its secret, so a file landed under other settings of the same rule is not told apart.

This is `fluid verify contract.fluid.yaml --strict` (exit `0`) after a `fluid apply --mode amend-and-build` that landed a file under a `scale` rule:

```text
   🔍 Dimension 2: Masking
      ✅ PASS - applied at landing, as the run record of the landing says for this file: fee (scale)
```

In the report, a rule vouched for by the record has `status: pass` and an `evidence` object (`source`, `run_id`), where it read `info` before. The expose counts under `match` instead of `not_checkable`. A mixed expose whose scale or shift rule stays unchecked says so in `severity.reason`: "The other checks passed; a scale or shift rule is not checkable from the data".

```json
{
  "column": "fee",
  "strategy": "scale",
  "status": "pass",
  "message": "applied at landing: run 0101M9J7NAN6Y9X95V lists this scale and holds this file's digest; the data itself cannot show it",
  "evidence": {"source": "run record", "run_id": "0101M9J7NAN6Y9X95V"}
}
```

What still fails `--strict` and `--fail-on-warning`, as before:

- no run record, or a record that another machine or an earlier release wrote, or one that was edited or copied in;
- a file changed after landing, or an unmasked copy;
- an `append` run's record;
- a table that is not a local file (an object store, BigQuery, Athena).

When `verify` finds a record it cannot use, it says so once per run: `A run record (<file>) was found that this machine did not write; it is not used as evidence that a masking rule was applied.` A record from an earlier release, or one that carries no check, gets `A run record (<file>) was found that carries no check from this machine; it is not used as evidence ... Apply again on this machine to write one.` Drift, freshness and the nothing-verified failure are unchanged.

**Rebuild once on the machine that runs `verify`,** so the record carries the check; a record kept from an earlier build is not used. When the build and `verify` run in separate jobs, containers or pods, both need the same persisted `FLUID_USER_HOME`, or the check never holds (the key lives there). The generated GitHub, GitLab and Tekton pipelines run their stages in one job and are not affected. After the rebuild, `--warn-only` and `VERIFY_STRICT=false` are no longer needed for these rules.

### Exit codes

| Result | Exit code |
| --- | --- |
| An expose could not be verified: authentication failure, unreachable target, missing object, a failed Athena or BigQuery query, or a governance check that could not run | `1`, always |
| CRITICAL drift | `1` with `--strict`, otherwise `0` |
| A Snowflake `tags` read that could not run. *(since 0.50.2, [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* | Adds nothing: the row is not checked, and the exit code is the one the other checks give |
| Any non-critical mismatch | `1` with `--fail-on-warning`, otherwise `0` |
| Every expose was skipped and nothing else was checked, with `--strict` or `--fail-on-warning`. *(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* | `1`, unless `--warn-only` |
| An expose with a `scale`, `shift` or `permute` masking rule, with `--strict` or `--fail-on-warning`. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Unless a run record this machine wrote vouches for the file | `1`, unless `--warn-only` |
| `--reconcile-dbt` drift | `1`, unless `--warn-only` |
| `--reconcile-lineage` critical drift | `1` with `--strict`, unless `--warn-only` |
| `--state-drift`: resources changed outside the apply | `1`, unless `--warn-only` |
| `--state-drift`: the state could not be refreshed | `1`; `--warn-only` does not downgrade it |
| `--require-every-port`: an expose was skipped, or the contract declares none | `1`; `--warn-only` does not downgrade it |
| `--require-every-port` with `--expose` | `2`, `verify_require_every_port_with_expose` |
| `unsupported` exposes | Not counted, except under `--require-every-port` |

A contract file that cannot be read, or an unknown `--expose`, exits `1` before any target is checked.

::: tip Upgrading: a stage 9 that passed before can fail now
- An S3 and Glue binding was `unsupported` before 0.16.3, so it was never checked. It now is, including an Athena query, and 0.16.5 added the masking, lifecycle and key checks.
- A BigQuery table gets the row count and masking checks from 0.17.0, and that query needs `bigquery.jobs.create`.
- A local file whose columns differ from the contract, an extra column or the one-column placeholder an `amend` apply lands, is CRITICAL since 0.16.3, so `--strict` fails on it.
- A relative local output path resolves against the contract's directory since 0.16.3, and `{{ env.NAME }}` in a local path resolves as the build writes it since 0.16.4. Verify no longer reads from the working directory.
- `--strict` fails a run that verified nothing since 0.31.0. A stage 9 that passed because every expose was skipped, a fresh reference-only deploy among them, now exits `1`. See [When nothing was checked](#when-nothing-was-checked).
:::

### Local files

A local CSV or Parquet output has two checked dimensions: `schema_structure` and, when the expose declares `policy.privacy.masking`, `masking`. The row count is reported, not compared. The file is read with DuckDB, which needs the `local` extra.

- Any structure mismatch is CRITICAL, extra columns included. The file is the product, so a column the contract does not declare is a broken output.
- `{{ env.NAME }}` in a local path resolves as the build writer resolves it. *(since 0.41.0)* A variable that is unset or empty is an error.
- Verify reads the output file under the DuckDB sandbox's read rules. See the [DuckDB sandbox](../advanced/duckdb-sandbox.md).
- *(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* **An Iceberg expose the local provider published** reads as the Parquet file that was published, not the table, and verify says so. It fails when no publish is recorded beside the contract, when the last publish failed, and when the file was written again after it. See [`fluid verify` and `fluid test`](../providers/local.md#fluid-verify-and-fluid-test).
- *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* **An `s3://` output** of a local-platform contract, such as `location.path: s3://bucket/key.parquet` or a `.csv.gz` key, which the engine lands through DuckDB into an S3-compatible store, is read from the store. Through 0.46.0 verify wrapped the location in a file path, looked for it on disk and reported `Output file not found: s3:/bucket/key.parquet`. It now reads the object through the object-store set-up the landing uses (the same DuckDB extensions, the ambient AWS credential chain and the `AWS_ENDPOINT_URL_S3` or `AWS_ENDPOINT_URL` override, scoped to the object's bucket) and runs the same checks as on a file: the row count, the columns, `schema_structure` and the masking checks. The URI is shown as written. A failed read names the URI, never a credential or the endpoint, and says nothing about whether the object exists. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `fluid verify` scopes the credential it uses for the object to the object's own prefix, and it refuses any bucket that `FLUID_OBJECT_STORE_ALLOWLIST` does not list, by name, before an extension is loaded, a secret is created or a request is sent. With the list unset, the first object store a run opens prints one warning saying so. See [the allow list](../advanced/duckdb-sandbox.md). The read is granted as the landing grants its write, to the object's directory or to the part of a glob before its first wildcard, so a key under a directory, a glob and a `.csv.gz` all read.

### BigQuery

The retention, encryption and column-restriction checks are explained, with the resources they read back, in [Governance parity](../concepts/governance-parity.md).

A BigQuery table is checked for the warehouse dimensions: structure, types, constraints and the dataset's region. `{{ env.X }}` in the binding resolves as `fluid apply` resolves it. A binding with no `project` uses the project from `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT` or `CLOUDSDK_CORE_PROJECT`, then the one Application Default Credentials carry. With none of them, the expose is an error that names the table.

Column types are compared after BigQuery's legacy names are folded into the standard ones (`INTEGER` and `INT64`, `FLOAT` and `FLOAT64`, `BOOLEAN` and `BOOL`, `RECORD` and `STRUCT`), so a correct `BOOL` column is not drift.

One GoogleSQL query then adds two dimensions:

| Dimension | What it checks | Fails as |
| --- | --- | --- |
| `row_count` | `COUNT(*)` held to the run records of the build that loads the expose (see [Row counts](#row-counts-and-run-records)). | An empty table is CRITICAL, except with a written reference pattern and no run of its own, where it is INFO. A count that breaks the build's rule is CRITICAL. |
| `masking` | For each `policy.privacy.masking` rule, the non-null values that do not have the strategy's shape. Only counts leave the query. | One such value is CRITICAL. |

The query needs `bigquery.jobs.create` on the project (`roles/bigquery.jobUser`) as well as read access to the table. A query that cannot run is an error. With `BIGQUERY_EMULATOR_HOST` set, the client talks to that host with anonymous credentials.

When the expose declares them, three governance dimensions read the live dataset and table:

| Dimension | Declared by | What it checks |
| --- | --- | --- |
| `retention` | `exposes[].lifecycle {retention, expire: true}` | The table is partitioned by day (on `binding.location.partitionBy` when it names a column, else ingestion time), its partitions expire after exactly the retention period, and the table itself has no expiration time. |
| `encryption` | `exposes[].binding.encryption.kms` | `kmsKeyName` of the table, and of the dataset's default when the product owns the dataset, is the declared key. |
| `columnRestrictions` | `exposes[].policy.authz.columnRestrictions` | Each restricted column carries a policy tag, the fine-grained readers on the tag are exactly the readers the contract derives, and the tag's taxonomy enforces fine-grained access control. |

A mismatch is CRITICAL. `retention` and `encryption` come from `lifecycle.expire` and `binding.encryption.kms`, which need contract schema 0.7.6 (`fluidVersion: "0.7.6"`, stable since 0.26.0). `columnRestrictions` is in 0.7.5. The `columnRestrictions` check calls the Data Catalog API with Application Default Credentials and reads the taxonomy (Data Catalog `GET`) and each policy tag's IAM policy (`getIamPolicy`), so the credentials need the matching Data Catalog read permissions. No emulator serves Data Catalog, so under `BIGQUERY_EMULATOR_HOST` the readers of the tagged columns are not checked and the dimension reports `unsupported`.

On 4 October 2026, on 0.18.0, the FLUID team ran `fluid verify` against real Google Cloud for 11 products deployed from the same base contracts through a `gcp` overlay. Each passed its retention (DAY partitions with `expiration_ms`), encryption (a Cloud KMS key per dataset) and column-restriction (Data Catalog policy tags) checks. That is one run on one estate. In the same run, a principal outside the allowed readers who selected a restricted column was refused by BigQuery in this form:

```text
User has neither fine-grained reader nor masked get permission to get data protected by policy tag "<taxonomy> : <tag>" on column <project>.<dataset>.<table>.<column>.
```

### S3 and Glue (Athena)

A `platform: aws` binding with a `bucket`, `path`, `database` and `table` is provisioned by `fluid apply` as an S3 prefix plus a Glue table. Verify reads it in the binding's region. The retention, encryption and Lake Formation rows below are described with their emitted resources in [Governance parity](../concepts/governance-parity.md). The checks:

| Check | How | Fails as |
| --- | --- | --- |
| The table exists | `glue:GetTable` | Error. In a reference-only contract, INFO. |
| Columns match the contract | Glue columns and partition keys against `contract.schema`, types folded through the Hive type map `fluid apply` declares them with | A missing column or changed type is CRITICAL; an extra column is INFO. |
| The table reads the binding's prefix | The Glue storage location against `s3://<bucket>/<path>` | CRITICAL. |
| Athena can read it | `SELECT COUNT(*)` through Athena, polled until it finishes or `--athena-timeout` passes | A failed, cancelled or timed-out query is an error. |
| It serves what the build landed | The count against the build's run records (see [Row counts](#row-counts-and-run-records)) | CRITICAL. An empty table is CRITICAL, except with a written reference pattern and no run of its own. |
| Masked columns landed treated | The same query counts non-null values of each masked column that lack the strategy's shape | One such value is CRITICAL. A masked column the Glue table lacks, or `k_anonymity`, fails too. |
| Retention (with `lifecycle {retention, expire: true}`) | `s3:GetLifecycleConfiguration`: the earliest `Expiration.Days` among the enabled prefix rules covering the binding's prefix must equal the retention in days. A rule that expires some of the objects sooner also fails. | CRITICAL. A configuration that cannot be read is an error. |
| Encryption (with `binding.encryption.kms` other than `none`) | `kms:DescribeKey` must answer `Enabled`, then `s3:HeadObject` on up to 1000 objects under the prefix must show `aws:kms` with that key | A disabled key or a wrong object is CRITICAL. No object yet is INFO. A call that fails is an error. |
| Column restrictions (with `policy.authz.columnRestrictions`) | `lakeformation:ListPermissions`: no principal's `SELECT` may reach a column the contract restricts from it | CRITICAL. |

Glue declares no nullability, so the constraints dimension has nothing to compare. The Lake Formation check lists the table permissions the caller can see, so it must run as a Lake Formation administrator. When the contract's own grants are not in the listing, it reports an error rather than a pass.

The result location, first match wins:

1. A workgroup with managed query results, or one that enforces its own output location: the workgroup's.
2. `--athena-output-location` or `FLUID_ATHENA_OUTPUT_LOCATION`.
3. The workgroup's configured output location.
4. `s3://<binding bucket>/.fluid/athena-results/`.

A result location inside the table's own prefix is refused or replaced, so that Athena's result files never land among the table's data. The JSON report records the location used and why under `results.<expose>.athena.output_location_source`.

The identity running `fluid verify` needs:

- Glue: `glue:GetTable` and `glue:GetDatabase`, plus `glue:GetPartitions` for a partitioned table.
- Athena: `athena:StartQueryExecution`, `GetQueryExecution`, `GetQueryResults` and `StopQueryExecution` on the workgroup, and `athena:GetWorkGroup` to read the workgroup's configuration.
- S3: `s3:GetObject` on the data prefix, read and write on the results prefix, and `s3:ListBucket`, `s3:GetBucketLocation` and `s3:ListBucketMultipartUploads` on the bucket.
- `s3:GetLifecycleConfiguration` for a declared retention; `kms:DescribeKey` for a declared key, and `kms:GenerateDataKey` and `kms:Decrypt` when the result is encrypted with it.
- For a prefix registered with Lake Formation, `lakeformation:GetDataAccess` and a Lake Formation `SELECT` grant on the table.

boto3 comes from the `aws` extra. Without it, the check is an error that names the extra.

**Troubleshooting.** `Athena could not read the snapshots of db.table` is the freshness query failing:

- `TABLE_NOT_FOUND` on `$snapshots` means the table is not an Iceberg table, or is not cataloged in Glue.
- `AccessDenied` means Lake Formation row or cell filters, a principal that cannot see every column, or missing Glue or S3 access.

*(since 0.56.0, [forge-cli #1570](https://github.com/Agenticstiger/forge-cli/pull/1570))* `fluid verify` also warns about partition folders that a projected table never reads, and about projection parameters on a table with no partition keys.

### Freshness of an Iceberg table

*(since 0.37.0)* An AWS binding with `format: iceberg` cataloged in Glue (the default on AWS) goes through the Glue and Athena checks above: columns, location, row count, masking and storage policies. Before 0.37.0 it was skipped. Parquet tables are unchanged. An Iceberg table that was skipped before is checked now, so it can fail where Glue or Athena access is not set up.

When the expose declares `exposes[].qos.freshnessSLO`, a second Athena query reads the table's `$snapshots` metadata table. A `freshness` dimension in the `--out` report holds the age of the newest write to that objective.

```yaml
exposes:
  - exposeId: orders
    qos:
      freshnessSLO: PT6H
```

**The objective.** `freshnessSLO` is an ISO 8601 duration of weeks, days, hours, minutes and seconds. A month or a year has no fixed length, so `P1M` and `P1Y` are reported as not checked.

**What counts as a write.** A snapshot with the `replace` operation (compaction, `OPTIMIZE`, `rewrite_data_files`) is not a write, so rewriting files never makes a stale table look fresh. Every other operation, and a snapshot with no operation, is a write.

**The age.** Athena's `current_timestamp` minus the newest counted `committed_at`, so this machine's clock is not in it. It is the writer's clock that stamped the commit. A commit dated in the future counts as age zero.

**The report.** `dimensions.freshness` carries:

| Key | Meaning |
| --- | --- |
| `status` | `pass`, `fail`, `skip` or `error` |
| `objective`, `objective_seconds` | The declared duration and its length in seconds |
| `age_seconds` | The age of the newest counted write |
| `last_commit` | Its commit time |
| `snapshot_id`, `operation` | The snapshot it came from |
| `snapshots_counted` | How many snapshots counted as writes |
| `message`, `fix` | What was found, and what to do (`fix` on a `fail`) |
| `query` | The facts of the Athena query that read the snapshots |

`age_seconds`, `last_commit`, `snapshot_id` and `operation` are absent when no snapshot counts as a write, and for a `skip` or `error`.

**Verdicts.**

| Case | Result |
| --- | --- |
| The age is within the objective, the limit included | `pass` |
| The age is over the objective | `fail`, CRITICAL: `--strict` fails; `--warn-only` grades it WARNING; `--fail-on-warning` still fails on it |
| No snapshot counts as a write | `fail`, with the reason. With a written reference pattern the check is skipped. |
| An objective with no fixed length (`P1M`, `P1Y`), or one that is not a duration | `skip`, reported as not checked |
| The expose declares `freshnessSLO` and the table is Parquet | Not read: no `freshness` dimension |
| The Glue table is not an Iceberg table (its `table_type` is not `ICEBERG`) | `error` for the expose, before any freshness query |
| The Iceberg table is in a catalog other than Glue | `unsupported`: no freshness dimension, no other check |
| The query cannot run | `error`, as for a storage policy: it fails the run with or without `--strict` |

**Limits.**

- Snapshot expiry (`VACUUM`) can leave no counted snapshot, and the table then fails with that reason.
- Branches and rolled-back snapshots are not separated. That is the limit of reading `$snapshots` alone.

**IAM and Lake Formation.** Athena does not evaluate Lake Formation for an Iceberg table's metadata tables. It refuses the `$snapshots` table when the base table has row or cell filters, or when the principal cannot see every column. Run verify as a principal that can read the whole table. The error says so. The metadata files are under the table location, which the data grant already covers, so no further grant is needed for them.

### Row counts and run records

The count is compared with the run records the build wrote under `.fluid/runs/<contract id>/<build id>/runs/` next to the contract. A CI pipeline that runs verify in a separate stage has to carry that directory over, or no comparison happens. A run counts as this table's when its record says it landed rows in it: `facets.landed` for an S3 prefix, `facets.bigquery_load` for a BigQuery table. A run that landed somewhere else, such as a local run from the same contract directory, is passed over. The newest run that is this table's sets the rule, by the mode it recorded:

| Recorded mode | Rule |
| --- | --- |
| `full_refresh` | `equal`: the count equals that run's `records_total`. |
| `incremental_append` | `at_least_cumulative`: the count is at least the sum of `records_total` over the runs back to the last `full_refresh`. |
| Anything else | `reported`: a merge, dedup, CDC or streaming load can update or delete rows, so the count bounds nothing. |

The count is reported, and only an empty table fails, in cases such as: there is no run record, no run that landed in this table, a failed newest run, more than one build writes the expose (there is no single run to compare), or the newest run did not record its row count from the write. S3 also needs a build with `pattern: acquisition`; BigQuery also reads the run records of embedded-SQL builds.

### Snowflake

A Snowflake table is checked for structure, types and constraints. The count of rows is reported in the metadata and is not compared with the build. *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* When the contract declares grants, masking rules or row filters, those are checked too, with the attribution tags: see [Grants, policies and tags](#grants-policies-and-tags). *(since 0.52.0, [forge-cli #1397](https://github.com/Agenticstiger/forge-cli/pull/1397), [forge-cli #1400](https://github.com/Agenticstiger/forge-cli/pull/1400))* An expose that declares `binding.location.region` also gets a `region` dimension, and the tags row reads column tags: see [The `region` row](#the-region-row) and [The `tags` row](#the-tags-row). *(since 0.53.0, [forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404))* An expose whose masks or row filters name a role also gets a `covered_roles` row, a notice that never fails the run: see [The `covered_roles` row](#the-covered-roles-row). *(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* A plain table whose quality rules `fluid apply` attaches as Snowflake data metric functions also gets a `data_metric_functions` row: see [The `data_metric_functions` row](#the-data-metric-functions-row). *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* An expose that declares `binding.properties.data_retention_time_in_days` also gets a `time_travel` row: see [The `time_travel` row](#the-time-travel-row).

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* `fluid verify` does not choose a warehouse from `fluid.compute.yaml`, so it may run on another warehouse than the build did.

#### Grants, policies and tags

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* A contract can say who may read a table, which columns are masked and which rows a reader sees. `fluid verify` reads the live table's grants, policies and tags and adds one dimension for each thing the expose declares. An expose that declares none of them gets none of these dimensions.

| Dimension | Declared by | What it checks |
| --- | --- | --- |
| `grants` | `accessPolicy.grants` | Each role a grant names holds each privilege that [`fluid policy compile`](./policy-compile.md#snowflake-grants) compiles for it, on the table, or on the view for a `snowflake_view` expose. |
| `masking_policies` | `policy.authz.columnRestrictions` | Each restricted column carries an active masking policy, set on the column or through a tag. A `deny` or `allow` column may carry a projection policy instead. A `mask` column needs a masking policy, which shows the masked value. |
| `row_access_policy` | `policy.authz.rowFilters` | The table carries an active row access policy. |
| `tags` | An expose that declares one of the three above, or a tag (a label, a classification and the like) | Every tag `fluid apply` sets on the table, or on the view, is there with the value the contract gives: the [attribution tags](../providers/cost-attribution-keys.md#what-forge-stamps-on-each-provider) and, since 0.51.0, the tags the contract's labels and classification become, and since 0.52.0 the tags of each column that declares a `sensitivity`, `labels` or `tags`, on a table. A tag the table inherits from its schema counts. See [The `tags` row](#the-tags-row). |
| `region` | `binding.location.region` | *(since 0.52.0)* The account's `CURRENT_REGION()` is the declared region. See [The `region` row](#the-region-row). |
| `covered_roles` | An expose whose `policy.authz.columnRestrictions` or `rowFilters` name a role | *(since 0.53.0)* A notice: whether the session verify runs as holds a role that a mask or row filter covers. It warns and never fails the run. See [The `covered_roles` row](#the-covered-roles-row). |
| `data_metric_functions` | A plain Snowflake table whose `contract.dq.rules` include a rule that a data metric function measures | *(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* Each data metric function the rules ask for is attached to the table and not suspended, with the values and the expectation conditions the contract gives. It fails on a missing or suspended association or one with other values or conditions, and warns on an expectation the data violates now. See [The `data_metric_functions` row](#the-data-metric-functions-row). |
| `time_travel` | `binding.properties.data_retention_time_in_days` | *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* The `retention_time` that `SHOW TABLES` gives the table is the declared number of days. It fails when the table keeps another number, and says why when the table is transient. See [The `time_travel` row](#the-time-travel-row). |
| `semantic_view` | A Snowflake table whose `semantics` build a semantic view | *(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* The view exists, matches the contract, answers, and the readers of every table it names, and no one else, can query it. See [The `semantic_view` row](#the-semantic-view-row). |
| `storage_lifecycle` | A Snowflake table whose expose says `lifecycle.expire: true` | *(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* The table carries the storage lifecycle policy the contract declares, with its column and body, and the policy is active. See [Row expiry](../providers/snowflake.md#what-fluid-verify-reports). |

*(since 0.54.0, [forge-cli #1425](https://github.com/Agenticstiger/forge-cli/pull/1425))* A `columnRestrictions` entry with a `tag` is checked on the columns it selects, and a tag that no column of the expose carries fails `masking_policies`. An entry with both `columns` and `tag`, which `fluid apply` refuses, is checked on the columns of both (see [Columns selected by tag](../providers/snowflake.md#columns-selected-by-tag)).

The contract says that a column is masked or a table is filtered, and does not name the policy. So policies are matched by kind and state (`INFORMATION_SCHEMA.POLICY_REFERENCES`), not by name. A masking or projection policy whose status is not `ACTIVE` is reported as not in force, and a row access policy that is not `ACTIVE` does not count. Grants come from `SHOW GRANTS ON TABLE` and tags from `INFORMATION_SCHEMA.TAG_REFERENCES`. Verify only reads: it changes nothing in the account.

An excerpt of a contract that declares all three. Its `contract.schema` lists the columns `loan_id`, `email`, `card_number` and `branch`:

```yaml
accessPolicy:
  grants:
    - principal: group:readers@library.example
      permissions: [read]
exposes:
  - exposeId: loans
    kind: table
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        database: LIBRARY
        schema: LENDING
        table: LOANS
      principals:
        group:readers@library.example: LIBRARY_READER
    policy:
      authz:
        columnRestrictions:
          - principal: group:readers@library.example
            columns: [email]
            access: mask
            mask: last_four
          - principal: group:readers@library.example
            columns: [card_number]
            access: deny
        rowFilters:
          - principal: group:readers@library.example
            where: "branch = 'north'"
```

A grant names a principal, and verify needs the Snowflake role behind it. When the binding has `binding.principals`, the principal of every grant that covers the expose must be a key of it, as above (`LIBRARY_READER`), and a principal that is missing makes the `grants` dimension an error. A binding with no `binding.principals` reads a principal written `role:<NAME>` as that role. A role that owns the table holds every privilege. With no map, a principal that is not written `role:<NAME>` makes the `grants` dimension an error that says how to fix it:

```text
   🔍 Grants (Snowflake accessPolicy)
      ❌ NOT CHECKED - grants: principal 'group:readers@library.example' names no Snowflake role: map it in binding.principals ({'group:readers@library.example': 'ANALYST'}) or write it as role:<NAME>
```

A grant on the table that the contract does not declare is not drift. The contract says who must have access, and a role the platform team grants is not a fault in it. Such grants are counted and never named, because the report goes to CI logs: `every role the contract grants holds its privileges (1); 2 other grant(s) on the table are not in the contract`.

A missing grant, policy or tag is CRITICAL, so `--strict` fails, and each finding carries the statement that restores it. This is a table that has none of the grants, the masking policy on `email`, the row access policy or the tags that the contract above declares. The output is the CLI's own, over a stand-in for the Snowflake connection that answers each read from fixed rows, so no account was used:

```bash
fluid verify contract.fluid.yaml --strict
echo $?
```

```text
📋 Verifying: loans
   Format: snowflake_table
   Target: LIBRARY.LENDING.LOANS

   🔴 Severity: CRITICAL (Impact: HIGH)
   📊 Table Rows: 3
...
   🔍 Grants (Snowflake accessPolicy)
      ❌ FAIL - 1 grant(s) the contract declares are not on the table
         Fix: As the table's owner, run each GRANT below
         ❌ role LIBRARY_READER does not hold SELECT (granted to group:readers@library.example)
            Fix: GRANT SELECT ON TABLE "LIBRARY"."LENDING"."LOANS" TO ROLE "LIBRARY_READER"

   🔍 Masking policies (Snowflake columnRestrictions)
      ❌ FAIL - 1 restricted column(s) are readable as written
         Fix: As the table's owner, attach a masking policy to each column below (a projection policy where it is allowed)
         ❌ column email carries no masking policy (columnRestrictions: mask)
            Fix: ALTER TABLE "LIBRARY"."LENDING"."LOANS" MODIFY COLUMN "EMAIL" SET MASKING POLICY <policy>

   🔍 Row access policy (Snowflake rowFilters)
      ❌ FAIL - the table has no row access policy in force
         Fix: As the table's owner, add a row access policy (ALTER TABLE ... ADD ROW ACCESS POLICY <policy> ON (<columns>))
         ❌ policy.authz.rowFilters declares 1 filter(s), and every reader reads every row

   🔍 Attribution tags (Snowflake)
      ❌ FAIL - 4 attribution tag(s) are missing or differ
         Fix: Run fluid apply after the last build (its default mode runs none), or have the build replace the table with COPY TAGS: a CREATE OR REPLACE (a dbt table) drops the tags apply set
         ❌ tag FLUID_CONTRACT_ID is not on the table (expected 'library.loans')
         ❌ tag FLUID_DOMAIN is not on the table (expected 'library')
         ❌ tag FLUID_PRODUCT_HASH is not on the table (expected '332ca116404e')
         ❌ tag FLUID_PRODUCT_ID is not on the table (expected 'library.loans')
...
1
```

The card number column is not in the findings: it carries a projection policy, which a `deny` column may carry instead of a masking policy.

In the JSON report (`--out`), each dimension sits under `results.<expose>.dimensions`, with a `status` (`pass`, `fail`, `error` or `skip`), a `message`, the `findings` and a `fix`. The `grants` dimension of the run above:

```json
{
  "expected": [
    "LIBRARY_READER SELECT"
  ],
  "not_in_contract": 0,
  "status": "fail",
  "message": "1 grant(s) the contract declares are not on the table",
  "findings": [
    {
      "message": "role LIBRARY_READER does not hold SELECT (granted to group:readers@library.example)",
      "action": "GRANT SELECT ON TABLE \"LIBRARY\".\"LENDING\".\"LOANS\" TO ROLE \"LIBRARY_READER\""
    }
  ],
  "fix": "As the table's owner, run each GRANT below"
}
```

#### What `fluid apply` sets

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* Verify reads what is on the table and does not say who put it there. Through 0.50.x `fluid apply` created the attribution tags and applied none of the contract's `accessPolicy.grants`, `columnRestrictions` or `rowFilters`, so a contract that declared them failed the `grants`, `masking_policies` and `row_access_policy` dimensions until you, or your own tooling, had set them up on the table, and each finding carried the statement that does it.

*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` creates the grants, a masking policy for each `deny` or `mask` column and the row access policy that the contract declares (an `allow` restriction, and a restriction or row filter on a view or an Iceberg table, are refused), so a fresh apply passes these dimensions and a row fails when something removed what apply set. *(since 0.52.0, [forge-cli #1378](https://github.com/Agenticstiger/forge-cli/pull/1378), [forge-cli #1397](https://github.com/Agenticstiger/forge-cli/pull/1397))* `policy.authz.readers` and `writers` are granted too, and the `grants` dimension checks them, and apply sets the tags of each column that declares a `sensitivity`, `labels` or `tags`, on a table, which the `tags` row checks. See [Snowflake-Native Security](../providers/snowflake.md#snowflake-native-security).

A dbt table build replaces the table (`CREATE OR REPLACE`), which drops the grants, the masking policies, the row access policy and the tags the old table carried; `COPY GRANTS` and `COPY TAGS` keep only the grants and tags. *(since 0.52.0, [forge-cli #1391](https://github.com/Agenticstiger/forge-cli/pull/1391))* `fluid apply --mode amend-and-build` and `replace-and-build` apply the module again after a build that ran on Snowflake, to put back what the build dropped. The data-loss gate applies to that step: if it refuses, the run exits `1` and the table the build recreated stays ungoverned. A build that `fluid apply` did not run (a dbt job your scheduler runs, say) still needs a `fluid apply` after it, and `fluid verify --strict` reports the lapse until then. See [Governance after a build](../providers/snowflake.md#governance-after-a-build).

#### The `tags` row

*(since 0.50.2, [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* The attribution tags are cost keys, not access control, so this row is narrower than the other three:

- **It runs only on an expose that declares a grant, a masking rule, a row filter or a tag.** A contract that declares none of them gets no `tags` row, and the result and exit code it had before these dimensions existed, whatever tags the table carries. A grant whose principal cannot be mapped to a role still counts as declared. *(since 0.51.0, [forge-cli #1351](https://github.com/Agenticstiger/forge-cli/pull/1351))* A label or a classification counts as a tag, and the row checks every tag `fluid apply` sets, not only the attribution tags.
- **A declared expose that lacks a tag fails.** The finding says which tag is missing or differs, and `--strict` exits `1`. The fix is `fluid apply` after the last build (its default mode runs none), or a build that replaces the table with `COPY TAGS`.
- **A tag read that cannot run is not checked.** If Snowflake refuses the read, or it fails for any other reason, the row prints `SKIPPED` with the reason and fails nothing, with or without `--strict`:

  ```text
     🔍 Attribution tags (Snowflake)
        ⚪ SKIPPED - not checked: could not read the table's tags (Snowflake error 2003)
  ```
- **Column tags are read once, and only when the expose declares them.** *(since 0.52.0, [forge-cli #1397](https://github.com/Agenticstiger/forge-cli/pull/1397))* The row also reads `INFORMATION_SCHEMA.TAG_REFERENCES_ALL_COLUMNS` and names each column whose tag is missing or has another value: `column LOAN_ID: tag FLUID_SENSITIVITY is not on the column (expected 'internal')`, or `column LOAN_ID: tag FLUID_SENSITIVITY is 'public', the contract gives 'internal'`. A column carries only what it declares, and a tag it inherits from its table, schema or database does not count, because apply sets each tag on the column itself. *(since 0.53.0, [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* A column whose name is a plain identifier with a lower-case letter (`loan_id`, `Title`) is tagged by apply under its upper-case name, and the row reads it under that name (see [Column tags](../providers/snowflake.md#column-tags)). Through 0.52.x such a column was not tagged by apply, so it was not checked. A product that declares column tags fails the row until the next `fluid apply` has set them. When the columns' tags cannot be read, the table's findings stay and the row says so (`the columns' tags were not read`); with nothing else to report, the row is `SKIPPED` as not checked. A passing row reads `the table carries every tag (4) and its columns carry every column tag (3)`.
- **Where `fluid apply` sets no tag, there is nothing to check.** A product that owns no schema, because it shares one, gets no `tags` row ([Cost attribution keys](../providers/cost-attribution-keys.md#what-forge-stamps-on-each-provider)). A `snowflake_view` expose whose binding carries no view body is created by its build, which apply leaves alone, so its row reads `SKIPPED - fluid apply does not create this view (its build does), so it sets no tag on it`. *(since 0.51.0, [forge-cli #1368](https://github.com/Agenticstiger/forge-cli/pull/1368))* The same holds for an Iceberg table in a Glue or REST catalog, whose build creates it through the catalog-linked database: `SKIPPED - fluid apply does not create this Iceberg table (its build creates it through the catalog-linked database), so it sets no tag on it`.

#### The `region` row

*(since 0.52.0, [forge-cli #1400](https://github.com/Agenticstiger/forge-cli/pull/1400))* A Snowflake account is in one region, and the contract's sovereignty policy is evaluated on the region `binding.location.region` names. `fluid apply` stops the plan when the account is in another region (see [The region is checked against the account](../providers/snowflake.md#the-region-is-checked-against-the-account)); `fluid verify` reports a product whose account is not, or no longer, in the region its contract declares. An expose that declares no region, or a blank one, gets no `region` row and no read.

- **It reads `SELECT CURRENT_REGION()` and compares it as the plan does.** The declared region may be Snowflake's region id (`AWS_EU_CENTRAL_1`, with or without its region group) or the cloud's code (`eu-central-1`); the comparison uses the part of `CURRENT_REGION()` after the last dot, in any case, and a qualified deployment of the declared region passes (`us-gov-west-1` accepts `AWS_US_GOV_WEST_1_FHPLUS`); write the qualifier to require it. A `{{ env.NAME }}` placeholder in the region is filled in from the environment, as for the database, schema and table, but never from a variable whose name reads as a secret's. *(since 0.53.0, [forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415))* The row shows the region as the contract writes it, and a value filled in from the environment only as a region the region tables know (see [The region is checked against the account](../providers/snowflake.md#the-region-is-checked-against-the-account)).
- **Another region fails, and the expose is a CRITICAL mismatch.** The message is `the account is in AWS_EU_CENTRAL_2, the contract declares binding.location.region eu-west-1`, and its fix is `Point the Snowflake settings at an account in eu-west-1, or correct binding.location.region`. A mismatch exits `1` with `--strict` or `--fail-on-warning`, and `0` without either. The console has no `region` block: the message is the reason line under `Remediation: MANUAL_INTERVENTION_REQUIRED`, after the `CRITICAL` severity line, and the fix is listed there as a bullet with `--show-diffs`. The JSON report carries both under `dimensions.region`, with the `expected` and `actual` region:

  ```json
  {
    "expected": "eu-west-1",
    "actual": "AWS_EU_CENTRAL_2",
    "status": "fail",
    "message": "the account is in AWS_EU_CENTRAL_2, the contract declares binding.location.region eu-west-1",
    "fix": "Point the Snowflake settings at an account in eu-west-1, or correct binding.location.region"
  }
  ```
- **A region it cannot read or compare is an error, never a silent skip.** An unset variable, a variable whose name reads as a secret's, a value that is no region once its variables are filled in (the value is not shown, because it comes from the environment), a region the plan would refuse, or a read that fails (`could not read the account's region (Snowflake error 3001)`, never the server's message) makes the expose an error, and the run exits `1` with or without `--strict`.

#### The `covered_roles` row

*(since 0.53.0, [forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404))* A column restriction or row filter covers only the roles it names, and a role that holds a covered role is covered too. A session in such a role reads the masked values and only the rows a filter lets through, and a build or a table owner that runs as it writes them downstream that way. The row asks `IS_ROLE_IN_SESSION` for each role the expose's masks and row filters cover, as the session `fluid verify` signs in as, and so counts a role the session holds directly, through the role hierarchy or as a secondary role. An expose whose masks and row filters name no role gets no `covered_roles` row.

- **A session that holds a covered role gets a warning, and the run goes on.** The notice names each role the session holds with the `policy.authz` keys that cover it, and a fix. It changes neither the result nor the exit code, with or without `--strict`:

  ```text
     🔍 Roles the masks and row filters cover (Snowflake session)
        ⚠️  WARN - this session holds LIBRARY_READER (columnRestrictions, rowFilters), which the masks or row filters cover: it reads masked values and filtered rows, and a build or table owner that runs as this identity writes them downstream that way
           Fix: Run builds and own tables as a role that no column restriction or row filter covers, and grant the covered roles only to the readers the policies are for
  ```

  The JSON report carries it under `dimensions.covered_roles`, as `"status": "warn"` with the same message, and the fix in `warnings`.
- **A session that holds none passes.** The row reads `this session holds none of the 1 role(s) the masks and row filters cover`.
- **A read that cannot run leaves the row not checked, and fails nothing.** A read of the session's roles that Snowflake refuses (`not checked: could not read the session's roles (Snowflake error 2003)`, never the server's message), or a principal that the binding does not map to a role, makes the row `SKIPPED`.
- **It covers the session `fluid verify` runs as.** To learn whether the role of a build is covered, run `fluid verify` as that role. `fluid apply` checks the role of each build before it runs it: see [A build that runs as a covered role](../providers/snowflake.md#a-build-that-runs-as-a-covered-role).

#### The `data_metric_functions` row

*(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* `fluid apply` attaches each quality rule that a Snowflake data metric function measures as a `snowflake_execute` step, and OpenTofu never reads such a step back, so `fluid verify` is the check that they are still on the table (see [Quality rules as data metric functions](../providers/snowflake.md#quality-rules-as-data-metric-functions)). A table that gets none, such as one whose rules no data metric function measures, a view, an Iceberg table, or an expose with `contract.dq.monitoring.enabled: false`, has no row.

- **It reads two things.** `INFORMATION_SCHEMA.DATA_METRIC_FUNCTION_REFERENCES` lists the associations on the table and their schedule status, and `SYSTEM$EVALUATE_DATA_QUALITY_EXPECTATIONS` evaluates their expectations when it is called. It expects what apply attaches: the exposes filled in from `{{ env.NAME }}` as apply fills them, and the rules of every expose of the table together.
- **A missing or suspended association fails, and so does a changed one.** The row fails, and the expose is a CRITICAL mismatch, when an association the rules ask for is not on the table, when it is attached and its status begins with `SUSPENDED`, or when it holds another value list, an expectation with another condition (a threshold that was changed and not applied) or no such expectation. The missing and changed messages name what the contract asks, and the suspended one adds Snowflake's status. For example `1 of 2 data metric function(s) the quality rules ask for are not attached: DUPLICATE_PERCENT on LOAN_ID`, or `1 data metric function check(s) differ from the contract: NULL_COUNT on MEMBER_ID holds expectation MEMBER_KNOWN with another condition than VALUE = 0`. A mismatch exits `1` with `--strict` or `--fail-on-warning`, and `0` without either. The fix is `Run fluid apply: a changed rule replaces its data metric function` for a changed association, and for a missing one it says that a build that creates the table again drops them, that `fluid apply` after the build puts them back, and that one dropped by hand comes back when the table is next created or with `tofu apply -replace` on its step. For a suspended one it says to grant the table's owner role `EXECUTE DATA METRIC FUNCTION ON ACCOUNT` and to check that the table exists and its owner can read it.
- **An expectation the data violates now is a warning.** The row reads `the table violates 1 expectation(s) now: MEMBER_KNOWN (NULL_COUNT)`, with the fix `fluid test names the rule and what it measured`, and the run goes on.
- **A passing row** reads `2 data metric function(s) attached as the contract asks, no expectation violated`.
- **A rule that names a variable not set where verify runs is not checked.** The other rules are still judged. Each such rule adds one fix line that names the rule and the variable (never a value), `rule member_known was not checked: {{ env.JOIN_COLUMN }} is not filled in here`, and a row that would pass becomes a warning that ends `; 1 rule(s) not checked`. An association that apply attached for such a rule fails nothing. Each rule keeps its expectation name whether or not it is skipped, so a skipped rule moves no other rule's name, and when a value list is skipped the other lists of that table are checked for presence only.
- **A read that fails is a warning, not an error.** The row reads `could not read the data metric functions on LOANS (Snowflake error 2003), so they are not checked`, with the fix to run `fluid verify` as a role that owns the table, on an edition with data metric functions. The error would hide what verify found of the table's columns, so it is not one.

#### The `time_travel` row

*(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* `fluid apply` writes `binding.properties.data_retention_time_in_days` on the table (see [Time Travel retention](../providers/snowflake.md#time-travel-retention)), and a build that creates the table again, or an account setting, can change what Snowflake keeps. `fluid verify` reads it back: one `SHOW TABLES LIKE ... IN SCHEMA` of the table's own schema, read by column name through `RESULT_SCAN`, and the `retention_time` of the table's row is compared with the declared days. An expose that declares none gets no row and no read.

- **A table that keeps the declared days passes.** The row reads `LOANS keeps 7 days of Time Travel history`, or `1 day` for one.
- **Another number fails, and the expose is a CRITICAL mismatch.** The message gives both numbers, `LOANS keeps 1 day of Time Travel history, the contract declares 7 days (binding.properties.data_retention_time_in_days)`, and the fix is `Run fluid apply, which sets the declared retention again`. A mismatch exits `1` with `--strict` or `--fail-on-warning`, and `0` without either.
- **A transient table that declares more than 1 day says why.** The message adds `; it is a transient table, which keeps 1 day at most, so 7 days cannot hold`, and the fix is to add `+transient: false` to the dbt model that builds the table and then run `fluid apply --mode amend-and-build`, or to declare 1 or less. The console shows:

  ```text
     🔍 Time Travel retention (Snowflake)
        ❌ FAIL - LOANS keeps 1 day of Time Travel history, the contract declares 7 days (binding.properties.data_retention_time_in_days); it is a transient table, which keeps 1 day at most, so 7 days cannot hold
           Fix: Add +transient: false to the dbt model that builds it (a project fluid generate transformation writes from now on has it), then run fluid apply --mode amend-and-build; or declare 1 or less
  ```

  The JSON report carries it under `dimensions.time_travel`, with the declared days as `expected`, what Snowflake keeps as `actual` and the table's `kind`:

  ```json
  {
    "expected": 7,
    "actual": 1,
    "kind": "TRANSIENT",
    "status": "fail",
    "message": "LOANS keeps 1 day of Time Travel history, the contract declares 7 days (binding.properties.data_retention_time_in_days); it is a transient table, which keeps 1 day at most, so 7 days cannot hold",
    "fix": "Add +transient: false to the dbt model that builds it (a project fluid generate transformation writes from now on has it), then run fluid apply --mode amend-and-build; or declare 1 or less"
  }
  ```
- **A table that keeps more than declared names the account minimum.** When Snowflake keeps more days than the contract declares, the message adds `; an account minimum (MIN_DATA_RETENTION_TIME_IN_DAYS) above the declared value also raises it`.
- **A read that cannot run is an error, never a pass.** `could not read the Time Travel retention of LOANS (Snowflake error 2003)` (the number only, never the server's message), `SHOW TABLES does not list LOANS` or `SHOW TABLES gives no retention time for LOANS` makes the row `NOT CHECKED`. The expose is an error, and the run exits `1` with or without `--strict`.
- **A name that verify cannot quote is an error for the whole expose.** `fluid verify` checks the database, schema and table names before it connects, and a name that is not a letter or an underscore followed by letters, digits and underscores (`LOAN-S`, or `2024_LOANS`) ends the expose with `Invalid SQL identifier: 'LOAN-S'`. No row is printed, and the run exits `1` with or without `--strict`.
- **A declaration `fluid validate` refuses is an error too.** The row repeats the refusal, for example `exposes[loans].binding.properties.data_retention_time_in_days must be a whole number of days from 0 to 90, and it is text (a number in quotes, or a placeholder, is text here).`

#### The `semantic_view` row

*(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* A table whose `semantics` build a semantic view gets a `semantic_view` row. It fails when the view is missing, when its tables, primary keys, dimensions or metrics differ from the contract (a change made outside `fluid apply`, which the provider cannot see), when it no longer answers (`SELECT * FROM SEMANTIC_VIEW(...) LIMIT 0` over each table's dimensions with the metrics, so a join with a dimension on the joined table is compiled too), when a role that should read it lacks `SELECT`, or when a role, or anything else, can query it without being a reader of every table it names. A message names the first five differences and how many more there are, and the `--out` report lists every one under `differences`. Names and expressions read back from Snowflake are quoted on one line, with `?` for a character that is not printable, and Snowflake's error text is never shown, only its number.

*(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A table whose semantics do not fit a view expects none, so it gets no `semantic_view` row. `fluid plan --tofu` says why. See [Which tables get no semantic view](../providers/snowflake.md#which-tables-get-no-semantic-view).

#### When a read fails

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* The grants and the policies are the access control, so a read of them that cannot run is not a pass:

- **A read Snowflake refuses** makes the dimension an error. The row reads `NOT CHECKED`, the expose is an error, and the run exits `1` with or without `--strict`. The row names Snowflake's error number and never its message. The dimensions that could be read are still printed:

  ```text
     🔍 Grants (Snowflake accessPolicy)
        ❌ NOT CHECKED - grants: could not read the grants on the table (Snowflake error 3001)
  ```
- **An empty answer from the wrong role** is an error too. Snowflake shows a table's policy references only to a role with enough privileges on the table and on its policies, for example a role that holds the global `APPLY MASKING POLICY` and `APPLY ROW ACCESS POLICY` privileges; the rules are on Snowflake's [POLICY_REFERENCES](https://docs.snowflake.com/en/sql-reference/functions/policy_references) page. An empty answer to a session that does not hold the role that owns the table proves nothing, so it does not read as "no policy":

  ```text
     🔍 Masking policies (Snowflake columnRestrictions)
        ❌ NOT CHECKED - masking_policies: could not read the table's policies as a role that owns it: Snowflake shows them only to the owner or a role with APPLY MASKING POLICY and APPLY ROW ACCESS
  POLICY
  ```

  Run `fluid verify` as the role that owns the table and holds the `APPLY MASKING POLICY` and `APPLY ROW ACCESS POLICY` privileges. A role that holds the privileges and does not own the table sees the policies the table has, but its empty answer proves nothing, so a table with no policy is reported as not checked.
- **Only direct grants are read.** `SHOW GRANTS ON TABLE` lists the grants made on the table to roles. A privilege a role holds only through another role it inherits, or through a database role, reads as missing.

### Databricks

*Since 0.26.0 ([forge-cli #769](https://github.com/Agenticstiger/forge-cli/pull/769), [#774](https://github.com/Agenticstiger/forge-cli/pull/774), [#775](https://github.com/Agenticstiger/forge-cli/pull/775)).* Needs the extra: `pip install 'data-product-forge[databricks]'`. The workspace and credential come from `DATABRICKS_HOST` and the credential rules in [Databricks](../providers/databricks.md#credentials).

A Databricks table is checked for three things, and for more where the contract declares what they read:

- **Columns** against the contract, as for the other warehouses.
- **`USE CATALOG`** for every reader. forge-cli never grants it, so a reader without it is `CRITICAL` and the finding carries the `GRANT` statement the catalog's owner runs.
- **Jobs**: each dbt build that writes the expose has exactly one job of its name. None, or several, is `CRITICAL`. A job that is `PAUSED` while its table's masks or row filter are not in place is `CRITICAL` too (forge-cli #801, since 0.27.0).

The four that depend on the contract are new in 0.27.0, and each is skipped when the contract declares nothing for it:

- **Residency** (`residency`): the workspace's metastore region against `binding.location.region`. A mismatch is `CRITICAL`, with the fix. See [Residency](../providers/databricks.md#residency) ([forge-cli #778](https://github.com/Agenticstiger/forge-cli/pull/778)).
- **Governance tags** (`governance_tags`): every tag the contract's labels imply is on the table and its schema with its value. A missing or changed tag is `CRITICAL`, fixed by `fluid apply`; a tag someone else set is ignored. See [Governance tags](../providers/databricks.md#governance-tags) ([#779](https://github.com/Agenticstiger/forge-cli/pull/779)).
- **Column masks and row filter** (`row_filter_masks`): the table's live row filter and column masks against the expected functions, each bound function read back for its owner, body, parameters and return type. A missing or different binding is `CRITICAL`, fixed by `fluid apply`. See [Column masks and row filters](../providers/databricks.md#column-masks-and-row-filters) ([#785](https://github.com/Agenticstiger/forge-cli/pull/785)).
- **Retention** (`retention`, [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), since 0.27.0): the table's live `delta.logRetentionDuration` and `delta.deletedFileRetentionDuration` against `lifecycle.retention`. A history longer than the retention is `CRITICAL`, fixed by the `ALTER TABLE … SET TBLPROPERTIES` the finding carries; predictive optimization off is a warning. See [Retention](../providers/databricks.md#retention).

*(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* One more check reads the owner alert (`owner_alerts`): the alert that emails `metadata.owner.email` when Databricks judges the table unhealthy. A missing, duplicated or paused alert, one that emails anyone but the owner, and one that cannot evaluate are `CRITICAL`, with the fix named; an alert in breach, or running another query than the contract's, is a warning that `--strict` does not fail on. Skipped when the expose asks for no monitoring or the contract has no owner email. See [Emailing the owner](../providers/databricks.md#emailing-the-owner).

`USE CATALOG` is checked per table, so a grant scoped to one expose is checked only on that table.

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* Verify reads the workspace with a 10 second timeout on each HTTP attempt, except for the SDK's OAuth token requests, which have none. When the contract is one `fluid apply` refuses, the table's result is an error that names the refusal kind and points to `fluid validate` for the reason. See [`fluid verify`](../providers/databricks.md#fluid-verify).

A table a dbt build writes is rebuilt by dbt, which drops a contract's `NOT NULL`. Verify reports the column unless the dbt model declares the constraint; see [the limitation](../providers/databricks.md#tables-a-dbt-build-writes).

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* For such a table, a `required: true` column that the live table holds nullable now comes with a fix. The finding says that dbt rebuilds the table from the model's SELECT, names the dbt model, and prints the model properties that keep the constraint: an enforced model contract that lists every column with its `data_type`, with `not_null` on the required ones. The grade does not change. The text report prints the fix under the constraints dimension. With `--show-diffs` it also lists each entry of `severity.actions`, and prints it as plain text, since an action can quote a model name from the contract. In the JSON report (`--out`) the fix is added in three places:

| Key | Holds |
| --- | --- |
| `dimensions.constraints.hint` | The sentence above, with the NOT NULL columns and the model name |
| `dimensions.constraints.dbt_model_yaml` | The model properties, as YAML text |
| `severity.actions` | The hint as its first entry, with its first letter in upper case |

```json
"constraints": {
  "status": "fail",
  "mismatches": [{"field": "order_id", "expected": "required", "actual": "nullable"}],
  "hint": "a dbt build writes this table, and dbt rebuilds the table from the model's SELECT, so the NOT NULL on order_id holds only when dbt model 'orders' declares it under an enforced contract (https://docs.getdbt.com/reference/resource-properties/constraints)",
  "dbt_model_yaml": "models:\n  - name: orders\n    config:\n      contract:\n        enforced: true\n    columns:\n      - name: order_id\n        data_type: string\n        constraints:\n          - type: not_null\n      - name: amount\n        data_type: decimal(18,2)\n      - name: ordered_at\n        data_type: timestamp"
}
```

The two keys are only added: no key is renamed or removed, and a table with no hint has the report it had before. There is no hint for a table no dbt build writes (one only `fluid apply` creates, or one a Lakeflow pipeline or another engine writes), for a dbt-written table whose only nullability mismatch is a column the table holds NOT NULL and the contract leaves nullable, or for a type mismatch alone. See [Tables a dbt build writes](../providers/databricks.md#tables-a-dbt-build-writes) for what the hint names and its limits.

## Requiring every port

*(since 0.33.0, [forge-cli #986](https://github.com/Agenticstiger/forge-cli/pull/986))*

A run that verified one expose passes `--strict` even when the others were skipped. `--strict` fails a run on a skipped expose only when every expose was skipped and nothing else was checked. `--require-every-port` closes that gap. It fails the run on each expose that was skipped, whatever else was verified, and names it with the reason:

```bash
fluid verify contract.fluid.yaml --strict --require-every-port
echo $?
```

For a contract with a local CSV that verifies (`ids`) and an `aws` Parquet binding that names a bucket but no Glue table (`orders`), the run ends with:

```text
❌ --require-every-port: 1 expose(s) were not verified: orders (no verifier for the binding). Every expose has to be verified for this run to pass.
1
```

The exposes it fails on, and the reason it prints for each:

| Reason | What it means |
| --- | --- |
| `no verifier for the binding` | The expose is `unsupported`, see [What gets checked](#what-gets-checked). |
| `reference-only, not built yet` | A [reference-only contract](#reference-only-contracts) whose table the external pipeline has not built yet. |
| `no exposeId, so it is never checked` | An `exposes` entry with neither `exposeId` nor `id`. It is named by its position, as `exposes[1]`. |
| `declared 3 times: only exposes[2] is checked` | An id used by more than one entry. It is named once, with the position of the entry that was checked, the last one. |

A contract with no `exposes` fails too: `--require-every-port: the contract declares no expose, so no port was verified.`

The flag is a gate you asked for by name, so it works on its own:

- It needs no `--strict`. It does not turn `--strict` on either: drift in a port that was verified is judged by `--strict` and `--fail-on-warning` as before.
- `--warn-only` does not downgrade it.
- It checks every expose, so `--expose` beside it is refused with exit `2` and `verify_require_every_port_with_expose`: `--require-every-port checks every expose; --expose verifies one. Drop one of them.`
- It runs before the `--strict` check for a run that verified nothing, so a run that fails on both prints this message and not that one. The message names every unverified expose, not the first five.
- An expose that errored, or drift that `--reconcile-dbt`, a critical `--reconcile-lineage` or `--state-drift` reports, fails the run first, with its own message. The unverified exposes are then not named.

`--out` adds the unverified exposes to the JSON report, in the same words as the message:

```json
"require_every_port": {
  "unverified": ["orders (no verifier for the binding)"]
}
```

The key is there under the flag: an empty list when no expose was left unverified, which includes a contract that declares none and fails the run anyway. It is absent without the flag, and for a managed Flink contract, whose `--out` holds the checkpoint evidence.

A contract with a [managed Flink](../advanced/managed-flink-iceberg.md) build is verified as a whole, from each build's checkpoint evidence, and has no per-expose result to gate. With the flag, the run keeps that check and prints `--require-every-port: a managed streaming contract is verified as a whole from checkpoint evidence, not port by port`. No managed Flink cluster was available to capture that line; it comes from the CLI's source.

[`fluid ship --release-dir`](./ship.md#publishing-a-release) passes the flag to its verify stage, so a release never stands for a port nobody verified.

## Reference-only contracts

For contracts where `builds[].pattern` is `hybrid-reference`, `reference`, or `external-reference`, the target tables are materialised by an externally-owned dbt or Airflow project, not by `fluid apply`. On the first pipeline run the external DAG has not run yet, so a missing table is expected state, not a verification failure.

`fluid verify` detects this mode from `builds[].pattern` and downgrades a missing target to `INFO`. *(since 0.56.0, [forge-cli #1558](https://github.com/Agenticstiger/forge-cli/pull/1558))* A build with no `pattern` counts as `hybrid-reference`, the schema's default, unless its `engine` is `sql`. So a table that only such a build writes no longer fails verify while it is missing. If forge-cli runs that build, write its pattern, or use `--require-every-port`.

That holds for a missing table only. A BigQuery or Glue table that is there and empty, and an Iceberg table on Glue whose `qos.freshnessSLO` cannot be shown because no write is recorded, are excused only when the build has a reference pattern written down, since forge-cli may have run it. If a pipeline outside forge-cli fills such a table later, write `pattern: hybrid-reference`.

```text
(contract is reference-only — missing tables will be reported as INFO,
not treated as verification failures)

📋 Verifying: subscriber360_core
   Format: snowflake_table
   Target: TELCO_LAB.TELCO_FLUID_DEMO.SUBSCRIBER360_CORE_V1
   🔵 INFO: Table not found: ... (reference-only — external pipeline owns creation)
```

The downgrade is narrow:

- Only a target that does not exist (`result["exists"] is False`) is downgraded. So is an empty table that has no run of its own to compare with, where a reference pattern is written down.
- Authentication, configuration and connection errors still fail the run, whether or not `--strict` is set.
- *(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* Under `--strict` or `--fail-on-warning`, a run whose every expose is such a missing table fails, because nothing was checked. A missing table beside an expose that was checked still passes. See [When nothing was checked](#when-nothing-was-checked).
- Contracts with another pattern (imperative, declarative) keep the original behaviour: a missing table is an error.

## Reconcile: contract and dbt schema (`--reconcile-dbt`)

A **static, warehouse-free** cross-check that the contract's promised columns (`exposes[].contract.schema`) agree with what the build's dbt project declares (`models/**/schema.yml`). It never connects to a warehouse and never runs dbt. It surfaces:

- a column the contract promises that dbt doesn't model,
- a dbt column the contract never exposes,
- a declared type that disagrees (compared conservatively through coarse type families, so `NUMBER(38,0)` vs `integer` is not flagged across adapters).

Drift exits non-zero unless `--warn-only` is set, independent of `--strict`: you asked for the check, so its drift gates on its own. *(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))* A dbt build is asked only for the models of what it writes. The JSON report (`--out`) carries the detail under `report["reconcile"]`.

## Reconcile: contract and published lineage (`--reconcile-lineage`)

A **local-only** cross-check (no network) that the contract's declared lineage, `consumes[]` upstream refs and `exposes[]` output ports, agrees with:

1. **Observed run evidence**: the run records and cursor state the build runners persist under `.fluid/` (which source streams were actually read).
2. **The publish payload**: the lineage edges the catalog registrar would push, rebuilt locally from the contract.

| Drift class | Severity | Meaning |
| --- | --- | --- |
| `declared_but_never_read` | soft | A `consumes[]` entry with no run or cursor evidence. Never fails: the product may not have run yet. With no run evidence at all, the check degrades to a note. |
| `read_but_undeclared` | **critical** | A stream a runner read that is neither a `consumes[]` ref nor a declared acquisition source stream. Data flowed in that the contract never admits to. |
| `publish_payload_mismatch` | **critical** | The lineage edges or assets the registrar would publish disagree with the contract. |

Critical drift fails the run under `--strict` unless `--warn-only` is set; soft drift never fails. dbt run records are handled separately: their streams are executed nodes, not upstream reads, so they are excluded from the undeclared-read check with a note. The JSON report carries the detail under `report["reconcile_lineage"]`.

## Apply state drift (`--state-drift`)

`--state-drift` runs the pass [`fluid diff`](./diff.md) runs over the state `fluid apply` keeps ([which key, which backend](../concepts/state.md#which-commands-read-the-state)): it refreshes the OpenTofu state and reports resources changed outside the apply. *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* It follows Lake Formation resources to their [new addresses](./apply.md#lake-formation-resources-with-a-new-address) as the apply does. *(since 0.55.0, [forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))* For state that is [another contract's](../concepts/state.md#two-contracts-one-state-location) it reports an error instead of drift. Run it from the directory `fluid apply` ran in, or pass `--workspace-dir`; for remote state, name the backend with `--state-backend` or `FLUID_STATE_BACKEND`. *(since 0.56.0, [forge-cli #1608](https://github.com/Agenticstiger/forge-cli/pull/1608))* On Snowflake, when the settings name another account than the contract, the pass says that the state was not compared. *(since 0.56.0, [forge-cli #1541](https://github.com/Agenticstiger/forge-cli/pull/1541))* A state file or data directory in the project that is a link leading outside it stops the run with `output_path_leads_outside`. With no state in reach, the section prints a note and the run's drift comes from the live checks alone:

```text
================================================================================
🧭 Apply State Drift
================================================================================
State drift check: not run (no apply state for this contract at .fluid/iac/gcp/gold_events_v1: run from the directory `fluid apply` ran in (or pass --workspace-dir), or name the remote state with --state-backend / FLUID_STATE_BACKEND). Drift comes from the live checks alone.
```

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* With `--env` the pass reads [that environment's state](../concepts/state.md#one-state-per-environment). While [state kept without an environment](../concepts/state.md#state-kept-without-an-environment) has no owner, it reports `FAILED` with the command that answers the question, and `verify` exits 1.

## dbt test results (transformation checks)

When the product's build ran via dbt (`fluid apply --mode amend-and-build`), the runner parses `target/run_results.json` into run records, and `fluid verify` adds transformation-side checks next to the acquisition probes: **`dbt_tests_passed`** and **`no_error_severity_failures`**. Both are critical, so a failing contract-derived dbt test gates the exit code under `--strict`. See [`fluid runs status`](./runs.md) for the run-record view of the same data.

## PII scan results

*(since 0.56.0, [forge-cli #1583](https://github.com/Agenticstiger/forge-cli/pull/1583))* For an acquisition build that names `dlp_scan` or `tokenize_pii` in `preLand`, `fluid verify` lists the landed columns that look like PII, the streams that could not be scanned, and whether the last run scanned at all. These are notes. The scan reads a sample and goes by patterns, so they change no exit code and no report. The scan changes no value: to land a column masked, declare `policy.privacy.masking`.

## Notes

- Use `verify` after apply, or in CI, when you need contract-to-runtime confidence.
- Use [`fluid test`](./test.md) when you want broader live-resource validation.
- The JSON report contains per-expose severity, the dimensional breakdown and remediation actions.
