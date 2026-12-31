# `fluid diff`

Stage 5 of the 11-stage pipeline. Detect drift between the contract and what is deployed — or, with `--baseline`, run a semantic [version diff](#contract-version-diff) between two revisions of a contract.

## Syntax

```bash
fluid diff CONTRACT [--env ENV] [--exit-on-drift] [--last-applied PLAN] [--out PATH]
fluid diff CONTRACT --baseline OLD_CONTRACT [--fail-on-breaking] [--fail-on-id-change] [--format FORMAT]
fluid diff CONTRACT --baseline OLD_CONTRACT --impact [--plan PLAN_JSON] [--format FORMAT]
```

`CONTRACT` is a contract file or a bundle (`.tgz`) written by [`fluid bundle`](./bundle.md). The generated Jenkins pipeline's stage 5 diffs the bundle stage 1 wrote.

## Examples

### Drift gate: does the target still match the contract?

```bash
fluid diff contract.fluid.yaml --exit-on-drift
```

With no `--state`, `diff` reads each expose's live target and compares its columns with the contract. This is real output for a contract with one expose bound to a local Parquet file (the lines the provider prints while it plans are left out):

```text
Live drift check: 1 expose(s)
  orders [local] match  .../output/orders.parquet
State drift check: not run (the contract runs on the local engine, which keeps no OpenTofu state). Drift comes from the live checks alone.
```

The exit code is 0. If someone changes the file outside the contract (here the `amount` column was retyped and `status` dropped), the same command reports it and exits 1:

```text
Live drift check: 1 expose(s)
  orders [local] drift  .../output/orders.parquet
      - amount: type changed, contract=DECIMAL(10,2) target=VARCHAR
      - status: declared (VARCHAR) but not in the target (allowed by schemaPolicy: removed -> warn)
...
{"time": "...", "level": "WARNING", "name": "fluid.cli", "message": "diff_live_drift_detected", "exposes": ["orders"], "columns": 1, "out": ".../runtime/diff.json"}
```

Only `amount` counts as drift. A dropped column is a difference the expose's `schemaPolicy` lets a build make, so it is listed and not counted.

A target that does not exist yet is not drift, because `apply` will create it:

```text
Live drift check: 1 expose(s)
  orders [local] absent (to be created)  .../output/orders.parquet
```

A target `diff` could not read is an error, not a pass. Under `--exit-on-drift` it exits 2:

```text
Live drift check: 1 expose(s)
  orders [aws] error  glue:web_analytics.pageviews (eu-west-1)
      Exception: Error retrieving AWS Glue table: An error occurred (UnrecognizedClientException) when calling the GetTable operation: The security token included in the request is invalid.
State drift check: not run (no apply state for this contract at .fluid/iac/aws/analytics_web_pageviews: run from the directory `fluid apply` ran in (or pass --workspace-dir), or name the remote state with --state-backend / FLUID_STATE_BACKEND). Drift comes from the live checks alone.
❌ diff_live_inspection_failed  [ERR_DIFF_LIVE_INSPECTION_FAILED]
  exposes: ['pageviews']
  detail: --exit-on-drift could not read every live target, so it cannot say there is no drift; see the report's live.exposes
```

### Tell a pending change from drift

If you changed the contract and have not applied yet, the target no longer matches it, and that is not drift. Pass the plan the last successful apply ran as `--last-applied`:

```bash
fluid diff contract.fluid.yaml --last-applied runtime/plan.json --exit-on-drift
```

```text
Live drift check: 1 expose(s)
  orders [local] pending (apply will change it)  .../output/orders.parquet
      - currency: declared (VARCHAR) but not in the target (pending: the contract changed it since the last apply)
```

The comparison becomes three-way, the way `kubectl apply` uses its last-applied configuration: a column where the contract moved away from the last apply and the target did not is `pending`, and only a target that moved away from the last apply is `drift`. A `--last-applied` path that does not exist is ignored, so the first run needs no special case. A file that exists but holds no contract is an error (`diff_last_applied_invalid`, exit 2).

`fluid generate ci --system jenkins --diff-last-applied` writes a stage 5 that passes the last applied plan for the env as `--last-applied`.

### Compare two contract versions

```bash
fluid diff v2/contract.fluid.yaml --baseline v1/contract.fluid.yaml
fluid diff v2/contract.fluid.yaml --baseline v1/contract.fluid.yaml --fail-on-breaking
fluid diff v2/contract.fluid.yaml --baseline v1/contract.fluid.yaml --format markdown
```

See [Contract version diff](#contract-version-diff).

## Where drift is measured from

Drift mode compares the contract with one of three baselines.

| Baseline | Chosen when | What is compared |
| --- | --- | --- |
| Live targets, plus the apply's OpenTofu state | The default: no `--state`, or a `--state` file that does not exist. | Each expose's target as it exists now, and, for a cloud contract whose apply state is reachable, what changed outside the apply. |
| A saved report | `--state <file>` names a file that exists. | The plan's resource ids against that file's `results` list. The live targets are not read. |
| None | `--no-live` and no `--state`. | Nothing. `--exit-on-drift` is downgraded to a warning (`diff_exit_on_drift_skipped`) and the run exits 0. |

### Live targets

For each expose, `diff` reads the target the way `apply` writes it and compares the columns with the contract:

- local files and DuckDB tables;
- AWS Glue tables;
- BigQuery tables;
- *(since 0.45.0, [forge-cli #1171](https://github.com/Agenticstiger/forge-cli/pull/1171))* Databricks Unity Catalog tables.

An expose bound to anything else, such as Snowflake, is reported `not_checked` (through 0.44.0 that included Databricks), and so is an expose whose contract declares no schema. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* So is an AWS Iceberg expose whose `location.catalog` names a catalog other than Glue, with the detail `table lives in Iceberg catalog <kind>; Glue is not inspected`: `fluid apply` creates no Glue table for it, and a Glue table of the same name would belong to someone else. On 0.19.0 and earlier, `diff` looked such a table up in Glue. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* On AWS, a `location.catalog` value FLUID does not know is refused before anything is compared, because the AWS planner `diff` runs cannot tell whether the table is in Glue:

```text
❌ diff_failed  [ERR_DIFF_FAILED]
  error: exposes[orders] names Iceberg catalog 'lakekeper' (location.catalog), which FLUID does not know, so it cannot tell whether the table belongs in AWS Glue, and planning it would provision no Glue database or table. Use one of: bigquery, dynamodb, glue, hadoop, hive, jdbc, lakekeeper, nessie, polaris, rest, snowflake-managed, unity, iceberg-rest, snowflake. Or remove location.catalog to keep the table in the Glue catalog.
```

Each expose ends in exactly one status:

| Status | Meaning | Counts as drift |
| --- | --- | --- |
| `match` | The target exists with the declared columns and types. | No |
| `evolved` | It differs only in ways the expose's `schemaPolicy` lets a build make. | No |
| `pending` | The contract changed a column since the last apply, and the target is still as that apply left it. Needs `--last-applied`. | No |
| `drift` | The target exists and differs: a column added, removed or retyped outside the contract. | Yes |
| `absent` | The target does not exist yet. | No |
| `not_checked` | forge has no live reader for this binding, or the contract declares no schema. | No, and not a pass either |
| `error` | The reader ran and could not answer: credentials, network or a missing SDK. | Exit 2 under `--exit-on-drift` |

What counts as drift depends on who owns the columns:

- **Local files and DuckDB tables** are written by the build, with the columns the source had, as far as `schemaPolicy` allows. The default policy, `evolve_safe`, lets a new source column in and a removed one out. A difference is classified by the same decision the build makes, so only what the policy would refuse is drift. Files that carry no column types (`.csv`, `.tsv`, `.json`, `.jsonl`, `.ndjson`) are compared by column name only.
- **Databricks tables** *(since 0.45.0, [forge-cli #1171](https://github.com/Agenticstiger/forge-cli/pull/1171))* are read with GetTable, the table `fluid apply` provisions for the expose, using the credential `fluid apply` uses. Each HTTP attempt times out after 10 seconds, and no retry starts after that. This does not cap the whole call: a slow answer is still waited for, and the SDK's OAuth token requests have no timeout. Columns are compared with the emitter's type mapping on the contract side (`integer` is `int`, `float` is `double`) and Unity Catalog's `type_text` on the live side (`type_name` when there is none). A table that `fluid apply` creates and no build writes has its columns declared by the infrastructure code, so any column difference is drift. A table a dbt build or a Lakeflow pipeline writes is judged by the expose's `schemaPolicy`, as local files are.
- **Glue and BigQuery tables** have their columns declared by the infrastructure code from the contract, and a build loads rows into them without changing them. Any column difference is drift, whatever the policy says.

*(since 0.45.0, [forge-cli #1171](https://github.com/Agenticstiger/forge-cli/pull/1171))* A Databricks expose ends in `error` when its table cannot be read, and the detail holds the error class and the API error code only (for example `PermissionDenied PERMISSION_DENIED`), never the message, which can name the principal. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The code is repeated only when it is upper-case letters, digits and `_`, starting with a letter, up to 64 characters; any other code leaves the class alone, the same rule as in [`fluid doctor --live`](./doctor.md#the-databricks-identity). A credential that `fluid apply` refuses, such as an unset `DATABRICKS_HOST`, is also `error`; its detail is the class and the refusal's own text, for example `UnsupportedBindingError: DATABRICKS_HOST is not set. ...`. It is also `error`, pointing to `fluid validate` for the reason, when the plan `diff` made did not refuse the contract but `fluid apply` does (for example with `--provider` naming another provider), and when `databricks-sdk` is not installed (the detail gives the install hint, and the expose is not read as `absent`). An expose for which `fluid apply` manages no Unity Catalog table stays `not_checked`, and so does one whose contract declares no schema. A table that does not exist yet is `absent`. If `fluid apply` refuses the contract while `diff` plans it, the run fails before any table is read with `diff_failed` and exit 1; the message names only the kind of refusal, and the fix is to run `fluid validate`. Through 0.44.0 the message repeated the refusal text, which can hold values resolved from the environment. See [Databricks](../providers/databricks.md#fluid-diff).

Relative local paths are anchored at the directory of the source contract, which for a bundle is the contract the bundle's manifest records, not the bundle's own directory. A `{{ env.NAME }}` placeholder in a binding is resolved from the environment before the target is read, the way `fluid apply` and `fluid verify` resolve it.

::: warning Since 0.18.1; a variable that is not set
On 0.18.0 the live check read the placeholder text itself. A BigQuery binding whose project is `{{ env.FLUID_GCP_PROJECT }}` was refused as an invalid id, so `--exit-on-drift` failed the drift stage of that product's pipeline, while `fluid apply` and `fluid verify` read the real table. 0.18.1 resolves the contract first. *(since 0.41.0)* A variable that is unset or empty stops `fluid diff` with exit `1`. Export the variables the contract names before the drift step.
:::

### The apply's OpenTofu state

For a cloud contract applied through OpenTofu, `diff` also refreshes the state `fluid apply` keeps and reports what changed outside the apply (`drift`) apart from what the next apply will change (`pending`). It runs `tofu plan -detailed-exitcode` against the apply's own workdir and backend, so a resource changed by hand fails `--exit-on-drift`. It writes no state: the apply's `main.tf.json` is put back, the saved plan is deleted, and nothing is imported.

A change counts as drift when the refresh saw an attribute change outside OpenTofu and the plan would put that attribute back. A planned change with no such change behind it is `pending`: the contract moved. A change the module does not declare is listed as outside the contract and is not drift. *(since 0.56.0, [forge-cli #1537](https://github.com/Agenticstiger/forge-cli/pull/1537))* Snowflake column comments are an exception: `fluid apply` writes a changed [column description](../providers/snowflake.md#column-comments) with a statement of its own. `diff` shows a table whose comments differ from the descriptions as `pending`, also when nothing else about it changed, and names up to ten of the columns: `pending: apply will update it, column comment of FINE`. A comment edited by hand reads the same way, not as `drift`, so `--exit-on-drift` passes it. A table that already reads as `drift` stays `drift`, and its line names those columns after what changed outside the apply: `drift: changed outside the apply, comment; apply will update the column comment of FINE`. *(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476) and [forge-cli #1482](https://github.com/Agenticstiger/forge-cli/pull/1482))* A parameter that someone else set on a partitioned Glue table is kept by the apply, so it is not `pending` either. Where the contract declares no projection, that includes a projection set by hand, unless forge takes it for its own: see [Partitioned Glue tables](../providers/aws.md#partitioned-glue-tables). Where the contract declares the projection, a `projection.*` parameter edited by hand is `drift`, and the apply puts it back, with `--allow-data-loss` where that can hide rows.

*(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* The plan follows Lake Formation resources to their [new addresses](./apply.md#lake-formation-resources-with-a-new-address), as the apply does, and fails with `same_object_destroyed` where the apply would.

*(since 0.56.0, [forge-cli #1608](https://github.com/Agenticstiger/forge-cli/pull/1608))* On Snowflake, when the settings name another account than the contract, the pass says that the state was not compared, and `--exit-on-drift` exits `2`.

*(since 0.56.0, [forge-cli #1541](https://github.com/Agenticstiger/forge-cli/pull/1541))* A state file or data directory in the project that is a link leading outside it stops the run with `output_path_leads_outside`.

*(since 0.55.0, [forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))* When the state names only another contract whose id leads to the same location, or the local folder belongs to another spelling of the environment, the pass reports an error instead of drift: see [Two contracts, one state location](../concepts/state.md#two-contracts-one-state-location).

It needs the state the apply used:

- Run `diff` from the directory `fluid apply` ran in, or pass `--workspace-dir` for local state. The workdir is `.fluid/iac/<provider>/<safe-id>/` under it.
- For remote state, pass `--state-backend`, or export `FLUID_STATE_BACKEND`, exactly as for `apply`. `--state-backend ""` forces local state. See [Remote state](./apply.md#remote-state).
- `tofu` must be installed. `--ensure-opentofu` provisions the pinned, SHA-256-verified build `fluid apply --ensure-opentofu` uses.

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* With `--env`, `diff` reads [that environment's state](../concepts/state.md#one-state-per-environment), under `<env>/` in the workdir or in the key. While [state kept without an environment](../concepts/state.md#state-kept-without-an-environment) has no owner, the pass reports `FAILED` and names the command that answers it, and `--exit-on-drift` exits 2.

While the one-time move to the per-provider state key is pending after an upgrade, `diff` reads the old key and leaves it where it is. When there is no state to read, the pass reports `not_checked` with the reason, as in the output above, and the live checks are the only answer. `--no-state-drift` skips the pass. A pass that ran ends with a line about what a state read cannot see, such as what the build writes into the containers and the shared containers the contract only references; the live readers cover those where forge has one.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* With `FLUID_STATE_ENCRYPTION` set, the refresh reads the encrypted state with the same key as the apply, and a refusal (a plaintext state, a wrong key) is reported with its fix. See [State and plan encryption](./apply.md#state-and-plan-encryption).

### A saved report (`--state`)

`--state <file>` compares the plan's resource ids with the `results` list of that JSON file and, with `--exit-on-drift`, exits 1 when they differ.

::: warning As of 0.18.1, an apply report does not work as `--state`
`fluid apply --report runtime/apply-report.json` writes HTML unless you also pass `--report-format json`, because the format flag, not the file extension, decides. `diff --state` on that file fails with `diff_failed` (`Expecting value: line 1 column 1`) and exit 1. A JSON report from `--report-format json` has no `results` list, so every planned resource reads as `added` and `--exit-on-drift` exits 1 on a target that has not drifted. Use the live comparison, with `--last-applied runtime/plan.json` to tell pending changes from drift.
:::

## Exit codes with `--exit-on-drift`

Without `--exit-on-drift`, `diff` reports and exits 0.

*(since 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* A contract whose `sovereignty` policy refuses an expose of the compared cloud is the exception: `fluid diff` stops with exit 1 and `SovereigntyViolationError` before it compares. When the AWS exposes name several regions or none, a shell region that the policy blocks stops it too.

| Exit | When |
| --- | --- |
| `0` | No drift: every target is `match`, `evolved`, `pending`, `absent` or `not_checked`, and the state check found nothing outside the apply. |
| `1` | Drift against the baseline: a `drift` target, or a resource changed outside the apply. |
| `2` | A live target could not be inspected (`diff_live_inspection_failed`), the apply's state could not be refreshed (`diff_state_inspection_failed`), or `--last-applied` named a file that holds no contract. |

The codes follow `diff(1)`: 0 means no differences, 1 means some, 2 means trouble. A failure to inspect wins over drift, because a comparison that could not finish might have found drift too. Exit 2 is also what an argument error returns, so a gate script that treats 1 as "drifted" and anything else non-zero as "broken" reads all three correctly.

If no expose has a target `diff` answered for (each one is `not_checked`) and the state check did not run, nothing was compared and the gate is downgraded to a warning (`diff_exit_on_drift_skipped`).

## Provider resolution

In drift mode `fluid diff` needs a provider to enumerate the desired resources. It resolves the provider in order:

1. The global `--provider` flag, given before the command (`fluid --provider snowflake diff ...`), or the `FLUID_PROVIDER` environment variable.
2. `contract.binding.platform` — the auto-detected fallback, logged as `diff_provider_inferred platform=<name> source=contract.binding.platform`.

To diff against a non-default provider, export `FLUID_PROVIDER` before the run:

```bash
FLUID_PROVIDER=snowflake fluid diff contract.fluid.yaml
```

The binding's project and region are used as `fluid plan` uses them. *(since 0.56.0, [forge-cli #1543](https://github.com/Agenticstiger/forge-cli/pull/1543))* A Google Cloud project is never taken from your credentials: it comes from `--project`, the contract or the environment, and where none names one, `diff` stops and says what to set. `FLUID_PROJECT` is also the default of `--project`, which wins over the others. `--region` overrides the region for the provider plan and for where the live check reads each target; without it the order is the binding's, then the global `--region` or `FLUID_REGION`.

Version-diff mode (`--baseline`) needs no provider at all: it is a pure structural comparison between two contract files. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* The baseline may repeat a `builds[].id` or an `exposeId`, which `fluid validate` refuses (see [A repeated build or expose id](./validate.md#a-repeated-build-or-expose-id)), so that the change that removes the repeat can be diffed against the contract that has it. The contract you compare must not: it stops with `ERR_DIFF_CONTRACT_INVALID`.

## Options

| Option | Default | Description |
| --- | --- | --- |
| `--state` | none | A previous report to compare the plan's resources with. A path that does not exist falls back to the live comparison (`diff_state_not_found`). See [the warning above](#a-saved-report-state). |
| `--env` | none | Apply an environment overlay (drift mode only; with `--baseline` it is refused). A bundle built for another env is refused with `bundle_env_mismatch`. See [Environments and overlays](../concepts/environments-and-overlays.md). |
| `--out` | `runtime/diff.json` | Output file for the diff report. |
| `--exit-on-drift` | off | Exit 1 on drift against `--state` when given, else against the live targets; exit 2 when a live target could not be inspected. |
| `--region REGION` | the binding's | Override the region or location for the provider plan; the live check reads each target where `apply` puts it. |
| `--last-applied PLAN` | none | The `plan.json` the last successful apply ran, or that contract. A change the contract made since then, where the target still matches the last apply, is `pending`, not drift. A path that does not exist is ignored. |
| `--no-live` | live on | Do not read the live targets or the apply's state. Without `--state` there is then no baseline and `--exit-on-drift` is downgraded to a warning. |
| `--state-backend` | `$FLUID_STATE_BACKEND`, else local | The remote state `fluid apply` used (`s3://<bucket>/<key>` or `gcs://<bucket>/<prefix>`). `""` forces local. |
| `--workspace-dir DIR` | `.` | The directory `fluid apply` ran in, for its local state. |
| `--no-state-drift` | state check on | Compare the live targets only, not the apply's state. |
| `--ensure-opentofu` | off | If the apply's state is reachable and `tofu` is missing, provision the pinned, SHA-256-verified build. |
| `--baseline` | none | Compare against an older revision of the contract: switches `diff` into version-diff mode. |
| `--fail-on-breaking` | off | In version-diff mode, exit `1` when a breaking change is found. A changed product id is a breaking change, so it fails too. |
| `--fail-on-id-change` | off | *(since 0.37.0)* In version-diff mode, exit `1` with `ERR_PRODUCT_ID_CHANGED` when the product id differs from the baseline's, and on nothing else. See [A changed product id](#a-changed-product-id). |
| `--format` | `text` | Version-diff output format: `text`, `json` or `markdown`. |
| `--impact` | off | *(since 0.33.0, [forge-cli #981](https://github.com/Agenticstiger/forge-cli/pull/981))* With `--baseline`, add the [impact report](#impact-report-for-a-pull-request). Refused without `--baseline`. |
| `--plan PLAN_JSON` | none | *(since 0.33.0, [forge-cli #981](https://github.com/Agenticstiger/forge-cli/pull/981))* The OpenTofu plan the change would run: the `plan.json` of `fluid plan --tofu`, or the output of `tofu show -json`. Implies `--impact`. |

Every path argument (`CONTRACT`, `--baseline`, `--state`, `--last-applied`, `--out`) is checked before it is read or written: a relative path containing `..` is refused with `ERR_PATH_TRAVERSAL_DETECTED`.

## The report

`--out` receives the report in drift mode. This is the report for the drifted target above, trimmed to its first column:

```json
{
  "timestamp": 1791160791.078934,
  "contract": ".../contract.fluid.yaml",
  "env": null,
  "drift_source": "live",
  "summary": { "added": 1, "removed": 0, "unchanged": 0, "has_drift": true },
  "changes": { "added": ["file:orders"], "removed": [], "unchanged": [] },
  "desired_actions": [ "..." ],
  "live": {
    "has_drift": true,
    "compared": 1,
    "counts": { "match": 0, "evolved": 0, "pending": 0, "drift": 1, "absent": 0, "not_checked": 0, "error": 0 },
    "exposes": [
      {
        "expose_id": "orders",
        "platform": "local",
        "target": ".../output/orders.parquet",
        "status": "drift",
        "baseline": "contract",
        "schema_policy": "evolve_safe",
        "columns": [
          {
            "column": "amount",
            "reason": "type_mismatch",
            "contract_type": "DECIMAL(10,2)",
            "target_type": "VARCHAR",
            "classification": "drift",
            "event": "type_changed",
            "action": "fail",
            "in_last_applied": null,
            "last_applied_type": null
          }
        ],
        "detail": null
      }
    ]
  },
  "state_drift": {
    "status": "not_checked",
    "state": null,
    "detail": "the contract runs on the local engine, which keeps no OpenTofu state",
    "has_drift": false,
    "counts": { "drift": 0, "pending": 0, "match": 0 },
    "plan_exit_code": null,
    "resources": [],
    "referenced": []
  }
}
```

- `drift_source` is `live`, `state` (a `--state` file) or `none`.
- `summary.has_drift` is the verdict for whichever comparison ran. `summary.added`, `removed` and `unchanged` compare the plan's resource ids with the `--state` file, so in live mode they list every planned resource as added. Read `live` for the verdict.
- A column's `reason` is `missing_in_target`, `missing_in_contract` or `type_mismatch`, and its `classification` is `drift`, `allowed` (the policy permits it) or `pending`.
- `state_drift.status` is `checked`, `not_checked` or `error`. A checked pass lists each resource as `drift`, `pending` or `match`.

## Contract version diff

Passing `--baseline` switches `fluid diff` from drift detection to a **semantic version diff** between two revisions of the same contract. Each change is classified as breaking, non-breaking or info:

```bash
fluid diff v2/contract.fluid.yaml --baseline v1/contract.fluid.yaml
```

```text
BREAKING (1)
------------
  sovereignty_regions_narrowed     sovereignty.allowedRegions: the product's data may have to move: no longer allowed: europe-west4

NON-BREAKING (2)
----------------
  consume_added                    consumes: upstream product 'bronze.sales.raw_orders_v1' added to consumes[]
  expose_added                     exposes[1]: expose 'order_items' added

INFO (1)
--------
  metadata_description_changed     description: description updated

Summary: 1 breaking, 2 non-breaking, 1 info
```

This is contract-aware comparison, not generic schema differencing. The diff understands:

- **Expose changes** — an expose added (non-breaking) or removed (breaking).
- **Upstreams** — `consumes[]` entries added or removed.
- **AI access and sovereignty**: what `exposes[].policy.agentPolicy` lets in and what `sovereignty` enforces, before and after. See [AI access and sovereignty](#ai-access-and-sovereignty).
- **Columns** — a column removed or added, a column that becomes NOT NULL or nullable, a type change, and a change to a column's `sensitivity` or description. [Which column changes are breaking](#which-column-changes-are-breaking) lists each rule. *(since 0.27.0, [forge-cli #805](https://github.com/Agenticstiger/forge-cli/pull/805))* In a 0.7.x contract, a column whose `sensitivity` becomes or stops being `pii` or `phi` is `column_pii_added` or `column_pii_removed`, and any other change to it is `column_sensitivity_changed`, all info. A column that carries a key marker (a `primary-key` tag, a `semanticType` of `identifier` or `primary_key`, a `labels.constraint` of `primary_key` or `unique`, or a truthy `labels.unique`) and stops being `required` is `primary_key_nullable` (breaking).
- **Names declared twice** — an expose id, column or nested field that the new contract declares more than once. See [A name declared twice](#a-name-declared-twice).
- **Quality severity escalation** — a rule promoted to a stricter severity. *(since 0.27.0, [forge-cli #805](https://github.com/Agenticstiger/forge-cli/pull/805))* In a 0.7.x contract that is a rule in `contract.dq.rules`, `contract.quality` or a column's `quality` whose severity becomes `error` or `critical`. `critical` fails a run as `error` does, so `critical` to `error` is not an escalation.
- **An expose's version, service levels and quality rules.** *(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* A rising major `version` is flagged. A weaker `qos` level is breaking and a stronger one is not. A removed quality rule is breaking and an added one is not. Every other expose field that changed is reported as changed and not compared. See [An expose's own fields](#an-expose-s-own-fields).

The column rules for a 0.7.x contract, the stricter type rules and the repeated-name check are in 0.27.0 and later. Each section below names the forge-cli pull request that carries it.

::: warning Through 0.26.0, the columns of a 0.7.x contract are not compared
Through 0.26.0, `fluid diff --baseline` finds an expose's columns at `exposes[].schema` only. A contract that `fluid validate` accepts declares them at `exposes[].contract.schema`, and rejects `schema` directly under the expose. On such a contract those releases report `No changes detected.` and `--fail-on-breaking` exits 0 after a column is removed, retyped, added as NOT NULL or declared twice (measured on 0.26.0). An expose added or removed is still reported. On those releases do not use `--fail-on-breaking` as the only guard against a column change: [`fluid contract-tests`](./contract-tests.md#choosing-between-contract-tests-and-diff) is the column gate, and [Evolve a live product](../recipes/evolve-a-live-product.md#_2-check-the-change-against-the-baseline) shows it in a pipeline.
:::

`--fail-on-breaking` makes the command exit `1` on any breaking change, so it can serve as a contract-compatibility gate. *(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* A weakened service level and a removed quality rule are breaking, so `--fail-on-breaking` exits `1` for them, which it did not through 0.51.x. `--format json` or `markdown` print a structured report to stdout for PR comments or release notes, and the JSON envelope is also written to `--out`. `--baseline` cannot be combined with `--env` or `--state` (`diff_modes_mutually_exclusive`, exit 2): an overlay and a prior report belong to drift mode.

*(since 0.27.0, [forge-cli #805](https://github.com/Agenticstiger/forge-cli/pull/805))* Names from the contract are printed as data. In text, a control, bidi or invisible character in a name is spelled out (`\x1b`, `\u202e`), so a name cannot drive the terminal or forge a line, and each entry is one line. In Markdown, the path and the description are each one code span, so a name adds no link, image, HTML comment or heading and mentions no one. Credential-shaped values (`password=...`, `api key: ...`) are masked in every format and in `--out`. An entry reads:

```markdown
- **column_removed** `exposes[0].contract.schema.email` — `column 'email' removed from expose 'orders'`
```

Through 0.26.0, the text and JSON on stdout were wrapped at the terminal width, 80 columns in CI. A long entry, such as a removed column's description, put a line break inside a JSON string, so `--format json | jq` failed. Read the envelope from `--out` on those versions.

::: warning A gate that passed can start failing
*(since 0.27.0, [forge-cli #789](https://github.com/Agenticstiger/forge-cli/pull/789), [#802](https://github.com/Agenticstiger/forge-cli/pull/802))*

From 0.27.0, `fluid diff --baseline` reads the columns of a 0.7.x contract, applies the type rules below and reports a name declared twice. A pipeline that runs `fluid diff --baseline --fail-on-breaking` and passes on 0.26.0 can exit `1` after the upgrade, on a contract nobody changed. A contract that declares a column twice exits `1` even when it is compared with an identical copy of itself (measured). [Both contracts must be valid](#both-contracts-must-be-valid) describes another way a gate can start failing. Run the gate once on the contract you release from, and read what it reports, before it blocks a merge.
:::

### AI access and sovereignty

*(since 0.56.0, [forge-cli #1530](https://github.com/Agenticstiger/forge-cli/pull/1530))* Earlier releases read a root `agentPolicy`, which no contract can have, so AI access could be taken away unseen.

- **`exposes[].policy.agentPolicy`.** The diff compares whom the MCP gateway lets in, by model and by use case, the token limits, `canReason` and `canStore`. *(since 0.58.0)* A block that leaves `canReason` or `canStore` out [does not give the permission](../concepts/agent-policy.md#what-a-block-leaves-out), so adding such a block takes it away, and `--fail-on-breaking` stops. Something taken away is `agent_policy_narrowed` (breaking), something given is `agent_policy_widened` (non-breaking), and a change of another key is `agent_policy_changed` (info).
- **`sovereignty`.** Breaking are `sovereignty_regions_narrowed`, `sovereignty_residency_loosened` and `sovereignty_callers_narrowed`. A change that neither `fluid validate` nor the gateway enforces, such as an allowed region under `enforcementMode: audit`, is `sovereignty_changed` (info). A first `sovereignty` block without a mode is strict, so it is breaking.

The two contracts are compared as written, so a rule that only an environment's overlay sets is not seen. See [Upgrading](../upgrading.md).

### A changed product id

*(since 0.37.0)* The product id is the product's identity. A contract whose `id` differs from the baseline's describes another product, not a new version of it. Consumers (`consumes[].productId`), the catalog, `fluid apply` state and run cursors all name the product by its id.

The changelog gains a breaking `product_id_changed` change, first in the report. The comparison is exact, so a change of case counts. `--impact` lists the change once, from the changelog.

- Without a gate flag the diff only reports.
- `--fail-on-breaking` now also fails on an id change, with no typed message.
- `--fail-on-id-change` fails on an id change and looks at nothing else, so a migration can require the id to stay while every other change is free. It exits 1 with `ERR_PRODUCT_ID_CHANGED` after the report is printed and written to `--out`. With `--format json`, stdout holds the report, then the error text; `--out` holds the complete document.

```bash
fluid diff migrated/contract.fluid.yaml --baseline committed/contract.fluid.yaml --fail-on-id-change
```

If it fails, keep the baseline's id. A new id is a second product:

- the old catalog entry stays;
- `fluid apply` state and run cursors start over;
- `consumes[].productId` entries keep naming the old id.

### Which column changes are breaking

*(since 0.27.0, [forge-cli #789](https://github.com/Agenticstiger/forge-cli/pull/789))*

The diff reads an expose's columns from `exposes[].contract.schema`, where a 0.7.x contract keeps them. A column is NOT NULL when it has `required: true`. A finding is at `exposes[N].contract.schema.<column>`, and a nullability finding ends in `.required`. The rows for a key column and for `sensitivity` come from forge-cli [#805](https://github.com/Agenticstiger/forge-cli/pull/805); the **Columns** item above says what counts as a key.

| Change to a column | Severity | `kind` |
| --- | --- | --- |
| Removed | `breaking` | `column_removed` |
| Added, nullable | `non_breaking` | `column_added` |
| Added, NOT NULL | `breaking` | `column_added` |
| Becomes NOT NULL | `breaking` | `column_nullable_tightened` |
| Becomes nullable (not a key column) | `non_breaking` | `column_nullable_loosened` |
| A key column becomes nullable | `breaking` | `primary_key_nullable` |
| Type changes | see [Type changes](#type-changes) | `column_type_widened`, `column_type_changed`, `column_type_param_changed`, `column_type_normalized` |
| Description or `sensitivity` changes | `info` | `column_description_changed`, `column_pii_added`, `column_pii_removed`, `column_sensitivity_changed` |

Only a `breaking` finding makes `--fail-on-breaking` exit `1`. A `non_breaking` or `info` finding is listed and the run exits `0` (measured). Take the [`csv-basics` template](./init.md) as `v1`, and as `v2` the same contract without `days_since_last_purchase`, with `total_purchases` retyped from `INTEGER` to `VARCHAR`, and with a required `country` column added. This run exits `1` (measured):

```bash
fluid diff v2/contract.fluid.yaml --baseline v1/contract.fluid.yaml --fail-on-breaking
```

```text
BREAKING (4)
------------
  column_removed                   exposes[0].contract.schema.days_since_last_purchase: column 'days_since_last_purchase' removed from expose 'customers_clean'
  column_added                     exposes[0].contract.schema.country: NOT NULL column 'country' added to expose 'customers_clean' (breaks inserts that don't supply a value)
  column_type_changed              exposes[0].contract.schema.total_purchases.type: column 'total_purchases' type changed INTEGER -> VARCHAR (not a widening cast)
  version_not_bumped               exposes[0].version: expose 'customers_clean' has a breaking change, and its version stayed at 1.0.0: raise the major version

Summary: 4 breaking, 0 non-breaking, 0 info
```

### Type changes

*(since 0.27.0, [forge-cli #802](https://github.com/Agenticstiger/forge-cli/pull/802))*

When a column has a type on both sides, a change is `non_breaking` only when it is on one of the lists below, and `breaking` otherwise, except a change in formatting alone, which is `info`. A type name that is plain ASCII is upper-cased before it is compared, and the findings print it upper-cased. The lists follow the widening and length-and-precision tables in forge-cli's `changelog_rules.py`, and the example rows were run as single changed columns (measured).

**A different base type** widens only along these lines, and only into a type that declares no parameters of its own:

| From | Widens to |
| --- | --- |
| `smallint` | `int`, `int32`, `int64`, `integer`, `bigint`, `long` |
| `int` | `integer`, `bigint`, `long`, `decimal`, `numeric`, `double` |
| `integer` | `bigint`, `long`, `decimal`, `double` |
| `int32` | `int64`, `bigint`, `long`, `decimal`, `double` |
| `float` | `double` |
| `varchar` | `text`, `string` |
| `string` | `text` |
| `date` | `datetime`, `timestamp` |

A change of base type that is not in this table is `breaking` (`column_type_changed`). That covers a narrowing such as `bigint` to `int`, a synonym such as `integer` to `int`, and a move out of a family such as `int` to `float`, `float` to `decimal` or `numeric`, or `time` to `timestamp` or `datetime`. `int` to `decimal(5,0)` is `breaking` because the new type declares parameters, while `int` to a bare `decimal` widens.

**The same type with other parameters** is compared parameter by parameter:

- A bigger parameter is a widening only for a type whose parameter is a length or a precision: `varchar`, `varchar2`, `nvarchar`, `char`, `nchar`, `character`, `string`, `text`, `varbinary`, `float`, `time`, `timestamp` (also `timestamp_ntz`, `timestamp_ltz` and `timestamp_tz`), `datetime`, `datetime2` and the decimal family (`decimal`, `dec`, `numeric`, `number`, `bignumeric`). On any other type, such as `geometry` or `binary`, a bigger parameter is `breaking`.
- A decimal's precision and scale are compared as its integer digits (precision minus scale) and its scale. It widens only when neither falls.
- A narrowing is a change where no parameter grows and one shrinks (for a decimal: its integer digits and its scale): `breaking`, kind `column_type_changed`.
- Parameters that move in different directions, a parameter on one side only, or a different number of parameters are `breaking`, kind `column_type_param_changed`.

A widening is `non_breaking` with kind `column_type_widened`:

| Old | New | Why |
| --- | --- | --- |
| `varchar(50)` | `varchar(100)` | A bigger length |
| `timestamp(3)` | `timestamp(6)` | A bigger precision |
| `decimal(10,2)` | `decimal(12,2)` | Precision grew and scale held |
| `decimal(10,2)` | `decimal(12,4)` | Integer digits held (8) and scale grew (2 to 4) |

A narrowing is `breaking` with kind `column_type_changed`:

| Old | New | Why |
| --- | --- | --- |
| `varchar(100)` | `varchar(50)` | A smaller length |
| `decimal(10,2)` | `decimal(6,2)` | Integer digits fell from 8 to 4 |

A change that is neither is `breaking` with kind `column_type_param_changed`:

| Old | New | Why |
| --- | --- | --- |
| `varchar` | `varchar(10)` | Only the new type has a parameter |
| `decimal(10,2)` | `decimal` | Only the old type has parameters |
| `decimal(10,2)` | `decimal(12,1)` | Precision grew, scale fell |
| `decimal(10,2)` | `decimal(11,4)` | Scale grew, integer digits fell from 8 to 7 |
| `geometry(4326)` | `geometry(32633)` | The parameter is a spatial reference id, not a size |
| `binary(16)` | `binary(32)` | `binary` is not a length or precision type |

**Type text the diff cannot order:**

- A type name with a non-ASCII character is compared as written, so it matches no other type name, and the finding says why.
- Parameters that are not plain integers, such as `enum('a','b')` or `varchar(max)`, cannot be ordered. The type is a different type when its text differs after ASCII case folding, so `enum('a','b')` to `enum('a','b','c')` and `varchar(max)` to `varchar(200)` are `breaking` (`column_type_changed`). Case inside quotes is still folded: `enum('a')` and `enum('A')` compare equal and report nothing.
- Formatting alone is not a type change. Whitespace around integer parameters, or leading zeros in them, is `info` (`column_type_normalized`): `decimal(10, 2)` to `decimal(10,2)`. A change of ASCII case reports nothing: `varchar` to `VARCHAR`. Whitespace inside text the diff cannot order is a difference: `enum('a', 'b')` to `enum('a','b')` is `breaking` (`column_type_changed`).

### A name declared twice

*(since 0.27.0, [forge-cli #802](https://github.com/Agenticstiger/forge-cli/pull/802))*

The comparison matches exposes, columns and nested fields by name and keeps the last of a repeated name, so an earlier declaration is not compared with the baseline. A name that the **new** contract declares more than once is therefore `breaking` (an expose is matched by its `exposeId`, or its `id`):

| Repeated | `kind` |
| --- | --- |
| Expose id | `expose_duplicate_id` |
| Column | `column_duplicate_name` |
| Nested field | `nested_field_duplicate_name` |

A finding for an expose is at `exposes[N]`, the last declaration, and one for a column is at `exposes[N].contract.schema.<column>`. A nested field is a `fields[]` entry under a column, which `fluid validate` rejects on a 0.7.x column, so a contract the diff accepts does not show `nested_field_duplicate_name`. The diff reports a repeat in an expose both files have and in an expose that is new, and whatever the baseline holds (measured). So a contract that already declares a name twice is reported against itself until one declaration is removed. This is the `csv-basics` template with its `email` column declared twice, compared with itself (measured):

```bash
fluid diff customers.fluid.yaml --baseline customers.fluid.yaml --fail-on-breaking
```

```text
BREAKING (1)
------------
  column_duplicate_name            exposes[0].contract.schema.email: column 'email' is declared 2 times in expose 'customers_clean'; keep one (a later declaration hides an earlier one)

Summary: 1 breaking, 0 non-breaking, 0 info
```

The run exits `1`. Remove one `email` declaration from the new file, and the run exits `0` with `No changes detected.`, though the baseline still declares it twice (measured).

### An expose's own fields

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* Through 0.51.x the diff compared an expose's columns and nothing else of it: a contract whose `qos`, version or quality rules changed printed `No changes detected.` and passed `--fail-on-breaking`. It now compares three things, and reports each other changed field as changed.

**Version.** A change to the expose's `version` is `info`. When the major version rises, its kind is `expose_major_version_bumped`, and the entry says that a new major version tells consumers to expect a breaking change. Any other change is `expose_version_changed`, and a value that is not a semantic version is marked as not compared. The bump stays `info`: the version is a declaration, and the changes behind it are graded where the diff can see them.

**Service levels.** Each `qos` level is graded by the direction it moved, as a consumer sees it:

| Level | Reading | Stronger is |
| --- | --- | --- |
| `availability` | A percentage such as `99.5%` | Larger |
| `completenessTarget` | A number | Larger |
| `freshnessSLO` | An ISO 8601 duration such as `PT26H` | Shorter |
| `latencyP95` | An ISO 8601 duration | Shorter |
| `errorBudget` | A number | Smaller |
| `dataLossSLO` | Not read | Changed and not compared |

| Change | Severity | `kind` |
| --- | --- | --- |
| A weaker level | `breaking` | `qos_weakened` |
| A stronger level | `non_breaking` | `qos_strengthened` |
| A level removed | `breaking` | `qos_removed` |
| A level added | `non_breaking` | `qos_added` |
| A value the diff cannot read (`dataLossSLO`, a duration in weeks or months) | `info` | `qos_changed_not_compared` |

Two spellings of one duration are no change.

**Quality rules.** A removed rule is `breaking` (`quality_rule_removed`), because whoever relied on the check it ran loses it, and an added one is `non_breaking` (`quality_rule_added`). A rule is matched where it is declared and by its id: in `contract.dq.rules`, in `contract.quality` and in a column's `quality`. So a rule moved from `contract.dq.rules` to a column's `quality` is one rule removed and one added. A rule that is changed in what it checks, under the same id, is `info` (`quality_rule_changed`, not compared); its severity and its description are not part of what it checks. A rule with no id is matched by its type, selector and metric.

**Every other field.** A changed expose field that nothing compares (`title`, `description`, `kind`, `binding`, `policy` other than `agentPolicy`, `tags`, `labels`, `docs`, `lifecycle`, `semantics` and the rest of the expose's keys) is `info`, kind `expose_field_not_compared`. The entry names the field and says to review it in the contract; the old and new values are not printed. A change is never reported as `No changes detected.` while an expose field moved.

This run compares a contract with a changed expose against its baseline (measured on 0.56.0). It exits `1` with `--fail-on-breaking`:

```bash
fluid diff v2/contract.fluid.yaml --baseline v1/contract.fluid.yaml --fail-on-breaking
```

```text
BREAKING (2)
------------
  qos_weakened                     exposes[0].qos.availability: availability of expose 'loans_table' weakened from 99.5% to 99.0%
  quality_rule_removed             exposes[0].contract.dq.rules.branch_not_null: quality rule 'branch_not_null' removed from expose 'loans_table'; whoever relied on the check it ran loses it

NON-BREAKING (1)
----------------
  qos_strengthened                 exposes[0].qos.freshnessSLO: freshness objective of expose 'loans_table' strengthened from PT26H to PT12H

INFO (3)
--------
  expose_major_version_bumped      exposes[0].version: version of expose 'loans_table' changed from 1.2.0 to 2.0.0; a new major version tells consumers to expect a breaking change
  expose_field_not_compared        exposes[0].title: title of expose 'loans_table' changed; not compared (prose; a change is listed as documentation), so review it in the contract
  expose_field_not_compared        exposes[0].policy.authz: policy.authz of expose 'loans_table' changed; not compared (who may read is not graded here; access grants are, with --impact), so review it in the contract

Summary: 2 breaking, 1 non-breaking, 3 info
```

A pipeline that passes on 0.51.x can exit `1` after the upgrade, on a contract nobody changed, if its `qos` or quality rules changed since the baseline, and the counts of changes rise for contracts whose version or not-compared fields changed. Run the gate once on the contract you release from, and read what it reports, before it blocks a merge.

*(since 0.56.0, [forge-cli #1530](https://github.com/Agenticstiger/forge-cli/pull/1530))* **A breaking change that the version does not announce.** Beside the breaking changes of an expose, the diff adds `version_not_bumped` (breaking) when the expose's `version` did not rise by a major step. It does the same for the contract's own `version` after any breaking change, a `sovereignty` one too, when both contracts state a `version` and have the same id. Below `1.0.0` a higher minor version is enough. An expose with a breaking change and no `version` in either contract gets `version_not_stated` (info). The lines appear only where something else broke.

### What is not compared

**Column order.** Moving a column prints `No changes detected.` (measured). [`fluid contract-tests`](./contract-tests.md) fails on it.

**An expose's other fields.** A change to `title`, `binding`, `policy` (other than `agentPolicy`) and the other fields listed under [An expose's own fields](#an-expose-s-own-fields) is reported as changed and not compared. It is `info`, so it never fails `--fail-on-breaking`.

### Both contracts must be valid

*(since 0.27.0, [forge-cli #805](https://github.com/Agenticstiger/forge-cli/pull/805))* Version diff validates both files before it compares them, against the schema their `fluidVersion` names, as `fluid plan` does. The rules read only the shapes a schema allows, so through 0.26.0 a contract no schema accepts could hide a change: a column retyped from `decimal(18,2)` to the number `18` passed `--fail-on-breaking` with exit 0. An invalid file now stops the run with exit 2, and nothing is printed to stdout or written to `--out`:

```text
❌ diff_contract_invalid  [ERR_DIFF_CONTRACT_INVALID]
  invalid: ['new']
  errors: {'new': ['exposes[0].contract.schema[5].type: 18 is not valid under any of the given schemas']}
  message: ``fluid diff --baseline`` compares valid contracts only: the new contract new.fluid.yaml has 1 error(s). Run ``fluid validate new.fluid.yaml`` for the full report.
```

Each schema error is also logged as `diff_contract_schema_error`. A pre-0.7 contract is refused with the upgrade `fluid validate` asks for, so a pre-0.7 baseline cannot be diffed against its 0.7.x rewrite: compare two 0.7.x revisions.

With `--baseline`, the command exits `0` when no breaking change gates the run, `1` when `--fail-on-breaking` finds one, and `2` when a contract is not valid or an argument is wrong. Exit 2 is `diff(1)`'s "trouble", so an invalid contract never reads as either verdict. A file that cannot be loaded at all exits 1 with `diff_failed`, as in the `$ref` example below. *(since 0.56.0, [forge-cli #1568](https://github.com/Agenticstiger/forge-cli/pull/1568))* A baseline that still declares `image_signature`, which the other commands now refuse, is accepted, so you can compare the contract without it.

### Contracts split with `$ref`

Version diff resolves `$ref` on both files before it compares, so it compares resolved documents: moving content into fragments, or back out, is never reported as a change. A baseline needs its fragments next to it, which a copy of the root file alone does not have:

```bash
# Fails: the fragments are not next to the copy
git show main:contract.fluid.yaml > /tmp/old-root.yaml
fluid diff contract.fluid.yaml --baseline /tmp/old-root.yaml
```

```text
❌ diff_failed  [ERR_DIFF_FAILED]
  error: $ref target not found: parts/orders-contract.yaml (resolved to /tmp/parts/orders-contract.yaml)
```

Take the baseline from a checkout of the old tree instead, and pass its absolute path (a relative path containing `..` is refused):

```bash
git worktree add /tmp/base origin/main
fluid diff contract.fluid.yaml --baseline /tmp/base/contract.fluid.yaml --fail-on-breaking
```

`fluid bundle <contract> --out base.yaml`, run in the old checkout, gives a flat baseline file the same way. Each side's `$ref` targets must stay inside that side's own directory tree; see [Composing a contract with `$ref`](../concepts/contract-refs.md).

## Impact report for a pull request

*(since 0.33.0, [forge-cli #981](https://github.com/Agenticstiger/forge-cli/pull/981))*

The version diff says what changed in the contract. `--impact` adds what the change reaches, so a reviewer of the pull request sees it next to the changelog:

```bash
fluid diff contract.fluid.yaml --baseline /tmp/base/contract.fluid.yaml --impact --format markdown
fluid diff contract.fluid.yaml --baseline /tmp/base/contract.fluid.yaml --plan plan.tofu.json --format markdown
```

`--plan` implies `--impact`. Without `--baseline`, both are refused with `diff_modes_mutually_exclusive`. Without the flags, the version diff is unchanged. *(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))* The pipeline that `fluid generate ci --system gitlab` writes runs this report on each merge request, as the `fluid-impact` job ([GitLab CI: form, release packet and impact report](../advanced/operating-in-ci.md#gitlab-ci-form-release-packet-and-impact-report)).

The report has three parts. This is the markdown for a change that removes a required column from `orders`, adds a read grant for a whole domain, and moves the partition column, with a plan that replaces the table:

```text
## Impact

### Consumer interface

**Status:** breaking

- breaking: `exposes[0].contract.schema.amount`: `column 'amount' removed from expose 'orders'`
- Consumers (1; `readers outside the workspace, or in files not named contract.fluid.yaml, are not listed`):
  - `finance.revenue` (`workspace`, reads `orders`): breaks on `exposes[0].contract.schema.amount`

### Governance and target

**Status:** changed

- Grant added: `domain:finance` `read` **broad**: every account of a domain
- Partitioning of `orders`: `location.partitionBy` `["order_date"]` to `["order_id"]`; provider impact replacement: `the plan: replace google_bigquery_table.orders`

### Resource impact

**Status:** known (1 replace, 1 no-op)

- replace: `google_bigquery_table.orders` (`replace_because_cannot_update`); replaced for `time_partitioning.0.field`
```

**Consumer interface.** Each change a reader of the product sees, and the workspace products whose `consumes[]` read this one, with the changes that break them. The consumers come from a scan of the [workspace](./workspace.md): every `contract.fluid.yaml` or `contract.fluid.json` below the nearest `fluid.workspace.yaml`. A reader outside the workspace, or in a file of another name, is not seen, and the report says so in its `reason`. *(since 0.56.0, [forge-cli #1546](https://github.com/Agenticstiger/forge-cli/pull/1546))* A contract that cannot be read, such as one with a YAML error or an impossible date, is left out and named.

**Governance and target.** What decides who can read the data and where it lives:

- Access grants added or removed. A grant is marked **broad** when its principal is a domain or a public principal, when it grants admin or manage, or when it covers every expose rather than one.
- Each expose's platform, format and `location` changes, other than `partitionBy`.
- Partitioning: `location.partitionBy` and an Iceberg `partitionSpec`.
- The policy and input changes the changelog found: agent policy, sovereignty, PII and sensitivity, and `consumes`.

**Resource impact.** Read from `--plan`, resource by resource: create, update, replace, delete, read or no-op. A replacement carries its reason and the paths that force it. No value from the plan is copied into the report.

**What the report cannot see reads `unknown`, with the reason, and never "no impact".**

| Situation | The report says |
|---|---|
| No `fluid.workspace.yaml` above the contract | Consumers are `unknown`: products that read this one are not searched |
| A workspace, and no contract in it reads this product | `none_in_workspace`, with the reason |
| No `--plan` | Resource impact is `unknown`: pass `--plan` with the output of `fluid plan --tofu` |
| A plan that does not say what the provider replaces | `unknown`, with the reason |

A partition change counts as a replacement only when the plan replaces that expose's table. A plan that replaces nothing there reads "in place", and a plan that does not name the table leaves it unknown.

**Expose fields the diff does not compare.** *(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* The report places such a field by what it is: a changed `binding`, `policy`, `tags` or `labels` is governance (the `policy` list of the Governance and target part), a changed `title`, `description` or `docs` is documentation, and any other is the interface. A contract whose expose changed only in its `title`, `description` or `docs` is a documentation change: the markdown and text reports open with `Documentation only: no interface, grant, target or partition changed.`, and the JSON `impact` block has `"documentation_only": true`.

**Grant resources.** A grant added or removed lists its `resources`. A grant written with `resources: []` shows `"resources": []` in the JSON, and a resource written as the text `"[]"` is reported as written, `["[]"]` (measured on 0.52.0). The markdown report shows the principal and the permissions only.

**Formats.** `--format markdown` and `--format text` add an Impact section. `--format json`, and the file `--out` writes, add an `impact` block with `version: "1.0"` and the keys `consumer_interface`, `governance_and_target` and `resource_impact`:

```json
"impact": {
  "version": "1.0",
  "consumer_interface": {"status": "breaking", "changes": [...], "readers": {"status": "known", "items": [...]}},
  "governance_and_target": {"status": "changed", "grants": {"added": [...], "removed": []}, "partitioning": [...], ...},
  "resource_impact": {"status": "known", "plan": {"counts": {"replace": 1, "no-op": 1, ...}, "resources": [...]}}
}
```

`--fail-on-breaking` works as before: `--impact` does not change what gates the run.

*(since 0.56.0)* A change of an access grant's `conditions` is listed, as removed and as added. Access that a principal had only under conditions and has without them now is marked `broad`, so `broad_grant_added` is true. The report says that a grant has conditions, never what they are.

## Notes

- `changes` and `desired_actions` in the report are the plan's resources and actions, compared with a `--state` file when there is one. Read `live` and `state_drift` for what the targets and the apply's state say.
- `--exit-on-drift` composes with Jenkins and GitHub Actions: exit 1 blocks the deploy, and exit 2 tells you the check itself failed rather than the target.
- The live reader for local files and DuckDB opens only the file it is checking, inside the [DuckDB sandbox](../advanced/duckdb-sandbox.md). *(since 0.54.0)* A local output is read only inside the folders `fluid verify` reads: see [Local files](./verify.md#local-files).
