# `fluid apply`

Stage 7 of the 11-stage pipeline. Execute a FLUID contract (or a saved plan) end-to-end: provision infrastructure, run transformations, apply governance, and publish to configured destinations.

`0.8.0` adds a 6-mode apply matrix (`--mode`) with explicit destruction gating (`--allow-data-loss`) and plan binding (`bundleDigest` / `planDigest` verification).

> **Why it matters**
> A saved plan is applied only if its digests and its mode still match what was reviewed, and a plan that destroys data-bearing resources is refused unless you pass `--allow-data-loss`.
> `fluid apply` re-verifies the `bundleDigest` + `planDigest` before any DDL and refuses a plan that was changed or is stale. The digests are unkeyed SHA-256: they catch an accidental edit, not a deliberate one, and do not show who made the plan.

## Syntax

```bash
fluid apply [CONTRACT] [--env ENV] [--mode MODE] [--yes] [options]
```

`CONTRACT` can be:

- A FLUID contract file (e.g. `contract.fluid.yaml`) — plans and applies in one shot. When omitted, `apply` uses `contract.fluid.yaml` in the current directory. The file may be the root of a [fragment layout](../concepts/fragments.md): its `$ref` pointers are resolved first, within the root contract's directory tree ([rules](../concepts/contract-refs.md)), before the contract is planned.
- A saved plan JSON file (e.g. `runtime/plan.json`) — applies the already-planned actions, with digest verification. See [Plan binding](#plan-binding).
- A bundle (`.tgz`) written by [`fluid bundle`](./bundle.md). A bundle carries its overlay already applied, so it is never re-overlaid: an `--env` that disagrees with the env the bundle was built for is refused with `bundle_env_mismatch`.
- *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A sealed release directory, the folder `fluid ship --release-dir` writes, with `--env`. See [Applying from a sealed release](#applying-from-a-sealed-release). 

## Examples

### Preview, then apply

```bash
# Default --mode amend: additive, no destructive action
fluid apply contract.fluid.yaml --dry-run
fluid apply contract.fluid.yaml --yes
```

`--dry-run` is the same as `--mode dry-run`. On the OpenTofu engine (see [Which engine runs](#which-engine-runs)) it stops after `tofu plan`.

### Plan, review, apply the plan

```bash
# Stage 6 writes the plan with bundleDigest + planDigest
fluid plan contract.fluid.yaml --env prod --out runtime/plan.json

# Stage 7 verifies both digests before executing anything
fluid apply runtime/plan.json --yes
```

The plan records the `--env` it was made for and, when you pass `--mode`, the mode. Apply the plan with the same mode: a mismatch is refused before anything runs (see [Plan binding](#plan-binding)).

### Build-augmented apply

Plan and apply with the same `--mode`:

```bash
fluid plan contract.fluid.yaml --env dev --mode amend-and-build --out runtime/plan.json
fluid apply runtime/plan.json --mode amend-and-build --yes
```

```text
Loading pre-generated execution plan
Loading contract from execution plan: ./runtime/plan.json
...
🔷 Build 'customer_360_pipeline' (embedded-SQL / local DuckDB)
...
📈 Overall Summary
Total builds: 1
✅ Executed: 1
❌ Failed: 0
⏭️  Skipped: 0
```

A build that reads another product's expose through `consumes[]` is covered in [Consume one contract from another](../recipes/consumes-contract-to-contract.md). To land the result of an embedded-SQL build in BigQuery, see [Loading data](../providers/gcp.md#loading-data). This run was against the `customer-360` project from `fluid init --quickstart` on the `local` provider. If you plan without `--mode` and apply with `--mode amend-and-build`, apply stops before any build:

```text
❌ apply_plan_mode_mismatch  [ERR_APPLY_PLAN_MODE_MISMATCH]
  plan_mode: None
  requested_mode: amend-and-build
  hint: the plan was generated for mode=None but apply requested mode='amend-and-build'. Re-run
``fluid plan <contract> --mode amend-and-build`` to produce a mode-aware plan, or change ``--mode``
on apply to match.
```

### Destructive modes

```bash
# Replace: plan with the same mode, then apply with --allow-data-loss
fluid plan contract.fluid.yaml --env prod --mode replace --out runtime/plan.json
fluid apply runtime/plan.json --mode replace --yes --allow-data-loss

# Full rebuild (build runner with a full refresh + destructive provisioning)
fluid plan contract.fluid.yaml --env prod --mode replace-and-build --out runtime/plan.json
fluid apply runtime/plan.json --mode replace-and-build --yes --allow-data-loss
```

`replace` and `replace-and-build` need `--allow-data-loss` in every environment, `--env dev` included (see [Safety gates](#safety-gates)).

### Emergency escape hatches (audit-logged)

```bash
# Only in documented DR procedures. Emits a WARNING to the audit log.
fluid apply runtime/plan.json --no-verify-plan-binding --yes

# Skip only the federated-consumes upstream-digest check
fluid apply contract.fluid.yaml --no-verify-federation --yes
```

### Builds that wait for other builds

*(since 0.59.0)* A build runs when the builds in its `dependencies` have ended and their files are
written. It ran in the order of the contract before.

| `condition` | The build |
| --- | --- |
| `success`, or none | is skipped when a build it names failed or was not run. It writes nothing, and an older table stays as it is. |
| `completion` | runs when the other build has ended. |
| `always` | does not wait. |

```yaml
builds:
  - id: count_loans
    pattern: embedded-logic
    engine: sql
    dependencies:
      - buildId: clean_loans
    # ...
  - id: clean_loans
    # ...
```

Here `clean_loans` runs first. When it fails, `fluid apply` says:

```text
⏭️  Build 'count_loans' skipped: it waits for build 'clean_loans', which did not succeed.
```

**A build that was not run** (`--mode amend-and-build`). A build whose script or dbt project is
missing is not run, and a build that waits for it (`success`, or none) is skipped too. The apply
then exits `1`, also when other builds ran:

```text
⏭️  Build 'count_loans' skipped: it waits for build 'fetch_loans', which did not succeed.
...
❌ 1 build(s) were not run, because a build they wait for was not run. Fix the missing build artifact(s) reported above, write condition: completion where a build should run all the same, or pass --allow-skipped-builds if the skip is expected.
```

Way out: add the missing script or project, write `condition: completion`, or pass
`--allow-skipped-builds`. With that option a build that was not run holds no other one up: the
waiting build runs, and the run says:

```text
⚠️  Build 'count_loans' waits for build 'fetch_loans', which was not run here: it reads what is there from an earlier run.
```

A skip that no build waits for still exits `0` when other builds ran.

This holds for a plain local apply and for `--mode amend-and-build`. With `--build-id` only that
build runs and nothing is waited for. A plain local apply runs SQL builds only. Where the contract
has an output for a Python build, it stops before anything runs and asks for
`--mode amend-and-build`. Where it has none, a SQL build that waits for the other one runs and warns:

```text
Build count_loans waits for fetch_loans, which this apply does not run: it reads what is there from an earlier run. --mode amend-and-build runs both.
```

A `buildId` that names no build, and dependencies that form a cycle, are passed over;
[`fluid validate`](./validate.md#validation-notes) notes them.

### Variables in build SQL

*(since 0.59.0)* A plain local `fluid apply` fills in `{{ env.NAME }}` in the SQL of a build, as
`--mode amend-and-build` does. A saved plan keeps the placeholder, and the value is filled in when
the plan is applied. The value goes into the SQL as it is, so write an apostrophe in it twice, as
in SQL. An error shows `{{ env.NAME }}` and not the value:

```text
Conversion Error: Could not convert string '{{ env.MAX_DAYS }}' to INT32
```

A plain local apply does not fill in `{{ env.NAME }}` in `properties.parameters.inputs[].path`:
it stops with `Input file not found`. Use `--mode amend-and-build`, which fills it in.

## Which engine runs

`fluid apply` picks its engine from the contract's provider.

| Engine | Providers | What happens |
| --- | --- | --- |
| OpenTofu | `aws`, `gcp`, `snowflake`, `confluent` | forge compiles the contract to a `.tf.json` module under `.fluid/iac/<provider>/<safe-id>/` (dots and dashes in the id become `_`), then runs `tofu init`, `tofu plan` and `tofu apply`. Needs the `tofu` binary on `PATH`, or `--ensure-opentofu`. *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* A run with an environment compiles into its `<env>/` subdirectory: see [One state per environment](../concepts/state.md#one-state-per-environment). |
| Native | `local`, and a provider outside the set above | The provider plans actions and runs them itself. |

*(since 0.54.0, [forge-cli #1483](https://github.com/Agenticstiger/forge-cli/pull/1483))* On AWS, when the planner cannot plan the contract, `fluid apply` stops before `tofu init`, as [`fluid generate iac`](./generate-iac.md#refusals-before-a-module-is-written) does.

A cloud provider registered out of tree through the `fluid_build.iac_providers` entry point also applies through OpenTofu. The OpenTofu engine prints which module, state and credentials it is using before it plans. This is real output from a dry run against an AWS contract (the credentials were test values, and the plan itself then failed against AWS, which is why no `tofu plan` summary follows):

```text
OpenTofu engine — provider: aws
  module:      .fluid/iac/aws/analytics_web_pageviews/main.tf.json
  state:       local
  credentials: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION
```

*(since 0.46.0, [forge-cli #1241](https://github.com/Agenticstiger/forge-cli/pull/1241))* The last line is `auth vars:` instead of `credentials:`, because the console read `credentials: <word>` as an assignment and masked the word. See [Passwords in a URL](../advanced/production-troubleshooting.md#passwords-in-a-url).

Two things differ between the engines, and the rest of this page says which one a statement is about:

- **Modes.** `--mode dry-run` stops after `tofu plan` on the OpenTofu engine. Beyond that the OpenTofu engine does not branch on `--mode`: `amend`, `create-only` and `replace` run the same `tofu apply` of the emitted module. What stays mode-specific is the [data-loss gate](#safety-gates) and the build phase of the `*-and-build` modes.
- **Options.** Some options are read only by the native engine. They are marked in the [options tables](#options).

*([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)* The contract check does not differ: both engines validate the contract before they plan, in every mode. See [Contract validation](#contract-validation).

### A platform that no provider serves

*(since 0.26.0, [forge-cli #766](https://github.com/Agenticstiger/forge-cli/pull/766))* When apply runs natively in `dry-run`, `create-only`, `amend` or `replace` mode, and `--provider` names none, it takes the provider from the contract's platforms: each expose's `binding.platform`, then each build's `execution.runtime.platform`. A platform that no provider serves is not handed to another provider. The run stops with exit `2`:

```text
❌ apply_platform_unsupported  [ERR_APPLY_PLATFORM_UNSUPPORTED]
  error: no forge-cli provider applies exposes[0].binding.platform: kubernetes, and fluid apply hands a platform to no other provider
  providers: aws, databricks, gcp, local, snowflake
```

A build that runs outside forge-cli and an expose such a build writes are passed over, as is *(since 0.49.0)*, on a 0.7.7 contract, a `topic` or `stream` expose with `producer: {kind: external}`. A build's platform is checked only when the provider is `local`. `--provider` names the provider and skips this check.

The modes `amend-and-build` and `replace-and-build` skip it on the native engine too: the build runs, and can write a local file for such an expose. *(since 0.55.0, [forge-cli #1494](https://github.com/Agenticstiger/forge-cli/pull/1494))* An embedded-SQL build on the local DuckDB engine no longer does: it refuses the first expose it would write when `binding.platform` is `kafka`, `confluent`, `kubernetes`, `postgres`, `other` or a platform forge-cli does not know, unless `location.path` is an `s3://` URI. The refusal comes before the SQL runs, with `--dry-run` too, and names the expose, its platform and what to do. A dbt project writes as before.

*(since 0.56.0, [forge-cli #1583](https://github.com/Agenticstiger/forge-cli/pull/1583))* In `--mode amend-and-build` and `replace-and-build`, an embedded-SQL build also refuses an `aws` expose with a `location.bucket`, `database` or `table` and no `location.path`, and a `location.path` from a variable that gives a `gs://` value. It refuses a further output of the build that it cannot write, as it does the first one. A further output on `pgvector`, `kafka` or `confluent` stays a warning. A variable that gives an `s3://` path lands in the bucket.

*(since 0.56.0, [forge-cli #1559](https://github.com/Agenticstiger/forge-cli/pull/1559), [forge-cli #1586](https://github.com/Agenticstiger/forge-cli/pull/1586))* In those modes, an acquisition build no longer reports success for rows that stayed on this machine while its expose is bound elsewhere. A DuckDB build refuses such a binding before anything connects. A dlt, Meltano or Airbyte build that has no destination it can use for the binding fails before it reads a row. So does one whose outputs are on different platforms, except a dlt build with a destination and an Airbyte build with a `destination_definition_id`. `fluid validate`, `fluid plan` and `fluid apply --dry-run` do not report these dlt, Meltano and Airbyte builds yet. A dlt build with `destination: duckdb` still writes a local file and warns that the bound table is not filled. See [Upgrading](../upgrading.md).

### More contracts that apply refuses

Since 0.56.0 `fluid apply` also refuses:

- A contract with a cloud expose beside a local one (`apply_mixed_providers`), which `fluid plan` refuses too. `--mode amend-and-build` and `replace-and-build` are unchanged and do not refuse it, in `apply` or in `plan`. Elsewhere one apply uses one provider. Apply the cloud exposes with `--provider <cloud>` and move the local ones to a contract of their own. A `data_profile` expose can stay, and so can a cloud expose that something outside forge-cli writes. *(since 0.56.0, [forge-cli #1579](https://github.com/Agenticstiger/forge-cli/pull/1579))*
- Two objects of one contract that would share an OpenTofu address, such as the Snowflake tables `LENDING.RAW_LOANS` and `LENDING_RAW.LOANS` in one database. *(since 0.56.0, [forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))*
- A bucket written as an address, such as `s3://name`, where its name belongs. *(since 0.56.0, [forge-cli #1566](https://github.com/Agenticstiger/forge-cli/pull/1566))*
- Two `kafka-connect` or `debezium` builds that lead to one connector name, or two Debezium builds with one `server_name`, on one Kafka Connect cluster. *(since 0.56.0, [forge-cli #1535](https://github.com/Agenticstiger/forge-cli/pull/1535))*
- *(since 0.58.0)* Two builds of one contract that would read one replication slot of one database. A change-data-capture build also stops in the build phase when another connector on the same Kafka Connect reads its slot: see [One slot for each connector](../advanced/source-aligned-acquisition.md#one-slot-for-each-connector).
- Two BigQuery tables whose restricted columns would share one policy tag. *(since 0.56.0, [forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529))*
- `image_signature` on a connector image, which forge does not check. *(since 0.56.0, [forge-cli #1568](https://github.com/Agenticstiger/forge-cli/pull/1568))*
- When the builds run (`amend-and-build`, `replace-and-build`): two DuckDB acquisition builds without an `id`; an acquisition build with neither an `id` nor `outputs` beside other builds in a contract with several exposes; and a DuckDB acquisition build with more outputs than streams. Two names of one place count as one output, and an extra output on `pgvector`, `kafka` or `confluent` is a warning. *(since 0.56.0, [forge-cli #1603](https://github.com/Agenticstiger/forge-cli/pull/1603))*
- A build whose `properties.language` is `python`, `pyspark`, `scala` or `r` and that this apply would run as SQL. `fluid plan` refuses it only when the build writes a local expose. *(since 0.56.0, [forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522))*

## Apply mode

::: warning BigQuery: do not remove a column from a table that holds data
Copy its values first. With forge-cli 0.55.0 and earlier, `fluid apply` deletes a top-level column that the contract does not name, with its data, and does not ask. See [What `fluid apply` creates on GCP](../providers/gcp.md#what-fluid-apply-creates) for what to do and how to get data back.

*(since 0.56.0)* Where the contract names the columns of the table, the apply stops first and needs `--allow-data-loss`: see [the data-loss gate](#opentofu-data-loss-gate).
:::

::: warning forge-cli 0.55.0 and earlier: three ways a build could lose rows
0.56.0 repairs all three. Rows that are already lost do not come back by themselves: if you used an earlier release, check your tables.

**An `incremental_append` load into BigQuery that failed or was stopped.** This is an acquisition build with `engine: duckdb`. The next run skipped the rows of that load and ended with success, so the table never got them, also when later runs ended with success. To bring them back while the source still has all rows:

1. Empty the table.
2. Move the folder `.fluid/runs/<product>/<build>/` beside the contract away.
3. If the build declares `allowedLateness`, take that out for this one run, or older rows go to the late rows.
4. Run the build. It starts anew and loads everything.

One run with `mode: full_refresh` is not enough: it does not move the position of the build, so the next `incremental_append` run loads the newest rows a second time.

**`incremental_append` into one object in a bucket.** This is an acquisition build with `engine: duckdb` and the same `location.path` in each run. Each run replaced the object with only its own new rows, and exited 0. 0.56.0 refuses such a run before it reads anything, and the object holds only the rows of the last run. For the ways to go on and to write all rows again, see [Incremental builds](../upgrading.md#incremental-append-0-56-0).

**A dbt model that got the name of another build's table** (0.50.3 to 0.55.0, BigQuery). This needs a table with a row filter or a column restriction that another build of the contract fills, and a dbt build that does not name that expose in its `outputs` but has a model with its name. `fluid generate transformation` wrote the name of the table as the `alias` of that model, without a warning, and the next full dbt run could then replace the table. A project generated by an earlier release keeps that line. Before you run dbt, look in `models/marts/schema.yml` for an `alias` that is the name of a table another build fills. If you find one, do not run that dbt project until you have installed 0.56.0 and generated the project again with `fluid generate transformation --overwrite`, after you save your own changes.

In any release and on any warehouse, a dbt model whose own name is the name of a table that another build fills can replace that table too. Give it another name and delete the file of the old name in `models/`. 0.56.0 reports this case but does not stop it.

If dbt has already replaced a table, see [how to get it back](./generate.md#fluid-generate-transformation).
:::

::: warning forge-cli 0.56.0 and earlier: builds that keep only the rows of the last run
*(since 0.57.0)* Both cases are repaired. Rows that are already lost do not come back by themselves: see [Get lost rows back](../upgrading.md#lost-rows-0-57-0).

**`incremental_dedup` or `incremental_merge` with `engine: duckdb`.** Each run replaced the file or the object with only the rows that were new, and a run with no new row left it empty. 0.57.0 refuses these two modes, in `fluid validate` and before `fluid apply` reads anything. Use `incremental_append` or `full_refresh`.

**`incremental_append` or `incremental_dedup` with `engine: meltano` into a local DuckDB file.** Each run replaced the table with only the new rows. 0.57.0 reads the whole source on each run there, and says so.
:::

| `--mode` | What it does |
| --- | --- |
| `dry-run` | Render the plan without applying it. Nothing is changed. |
| `create-only` | Intended to provision only what does not exist yet. What each engine does with it is below. |
| `amend` *(default)* | The everyday mode, with no mode gate of its own. |
| `amend-and-build` | Same as `amend`, then run the contract's `builds[]` (the build runner). |
| `replace` | Destructive. Requires `--allow-data-loss`. |
| `replace-and-build` | Same as `replace`, then the builds with a full refresh. Destructive. |
| `maintain` | *(since 0.38.0, [forge-cli #1057](https://github.com/Agenticstiger/forge-cli/pull/1057)) Deploys nothing: runs the maintenance an Iceberg table declares, once. See [Maintain mode](#maintain-mode). |
| `reconcile` | *(since 0.34.0, [forge-cli #1013](https://github.com/Agenticstiger/forge-cli/pull/1013))* Deploys nothing: keeps the contract's always-on Spark streams running. See [Reconcile mode](#reconcile-mode). |

What each engine does with the mode:

- **OpenTofu engine.** `dry-run` plans only. `create-only`, `amend` and `replace` run the same `tofu apply`. The `replace` modes are gated by `--allow-data-loss`, and the `*-and-build` modes run the builds after `tofu apply` succeeds. In every mode, a plan that destroys a resource is refused without `--allow-data-loss` (see [Safety gates](#safety-gates)).
- **Native engine.** The provider's planner decides what the mode means. On `local`, `replace` and `replace-and-build` pre-truncate each SQL build's output table before it runs, and `amend`, the default, and `amend-and-build` append. *(since 0.56.0, [forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522))* `create-only` on `local` refuses an existing CSV or Parquet file with `local_target_exists`, names every such file and writes nothing. Before 0.56.0 it wrote over the file. *(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* For an Iceberg expose published to a REST catalogue, `create-only` does refuse an existing table, and `amend` and `amend-and-build` replace its rows with one `overwrite` snapshot: see [Iceberg through a REST catalogue](../providers/local.md#iceberg-through-a-rest-catalogue).

*(since 0.50.2, [forge-cli #1323](https://github.com/Agenticstiger/forge-cli/pull/1323))* On the OpenTofu engine, a dbt build into a governed BigQuery table is followed by a second `tofu` apply that declares the table's row access policies and policy tags again. See [Governance after a dbt build](../providers/gcp.md#governance-after-a-dbt-build). *(since 0.56.0, [forge-cli #1593](https://github.com/Agenticstiger/forge-cli/pull/1593))* A dbt build into a BigQuery table whose partitions expire is followed by that second apply too, to set the expiry back, also when the table is not governed. It comes back only on a table that dbt built with its partitions, so generate a dbt project of an earlier release again.

The build-augmented modes (`amend-and-build`, `replace-and-build`) run the configured build runner. Pass `--build-id <id>` to filter execution to a single build job from the contract's `builds[]`; when unset, every build runs. `--build-id` with a mode that runs no build (`amend`, `create-only`, `replace`, `dry-run`) is refused:

```text
❌ apply_build_id_requires_build_mode  [ERR_APPLY_BUILD_ID_REQUIRES_BUILD_MODE]
  build_id: x
  mode: amend
  hint: --build-id selects which build runs, and --mode amend runs no build. Pass --mode
amend-and-build (or replace-and-build) to run that build, or drop --build-id.
```

Before 0.16.3 the flag was accepted and dropped, so a DDL-only apply exited 0. *(since 0.34.0, [forge-cli #1013](https://github.com/Agenticstiger/forge-cli/pull/1013))* `--build-id` is accepted with `--mode reconcile` too, where it names the stream to keep running, and the hint of this refusal adds `--mode reconcile to keep that stream running`.

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* With a `fluid.compute.yaml`, these modes run each Snowflake build on the warehouse its compute class names, and `--warehouse NAME` runs them on `NAME`, except a dbt build whose own profile writes another warehouse as plain text. A warehouse that cannot be told is refused before anything is applied (`apply_compute_refused`). See [Which warehouse a build runs on](./compute.md#which-warehouse-a-build-runs-on).

Also since 0.56.0, in these modes:

- A DuckDB or inline SQL build into BigQuery, a dlt build into BigQuery and a dbt build on BigQuery stop when nothing names the project. The project of your credentials is not used. For a dbt build and an inline SQL build, `--dry-run` stops too. *(since 0.56.0, [forge-cli #1578](https://github.com/Agenticstiger/forge-cli/pull/1578), [forge-cli #1563](https://github.com/Agenticstiger/forge-cli/pull/1563))*
- A dbt build on BigQuery takes its project and location from the build's `execution.runtime.resources`, else from its tables. A dbt project generated by an earlier release keeps its own `profiles.yml`, which apply uses, so generate it again: see [`fluid generate transformation`](./generate.md). *(since 0.56.0, [forge-cli #1587](https://github.com/Agenticstiger/forge-cli/pull/1587), [forge-cli #1591](https://github.com/Agenticstiger/forge-cli/pull/1591))*
- A placeholder model that `fluid generate transformation` of 0.56.0 writes stops when its table holds a row or is a view. A dbt project generated by an earlier release has no such check, so generate it again before you run it: see [Upgrading](../upgrading.md). *(since 0.56.0, [forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))*
- A dbt build fails when the local `dbt --version` does not answer within 60 seconds. Set `FLUID_DBT_PROBE_SECONDS` to wait longer. *(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))*
- Each dlt, Meltano or Airbyte build reads its own `properties`, not those of the first build. *(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))*
- A DuckDB build into a Glue table without partition projection registers its partitions: see [Partitioned Glue tables](../providers/aws.md#partitioned-glue-tables). *(since 0.56.0, [forge-cli #1570](https://github.com/Agenticstiger/forge-cli/pull/1570))*

*(since 0.34.0, [forge-cli #1009](https://github.com/Agenticstiger/forge-cli/pull/1009))* A dbt or Python build runs once under `--mode amend-and-build` whatever its `execution.trigger.type`, `manual` and `continuous` aside: see [What the DAG does](../advanced/airflow.md#what-the-dag-does). Which dbt a dbt build runs on, and what the container fallback installs, are in [Which dbt `fluid apply` runs](./generate.md#which-dbt-fluid-apply-runs).

*(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* On Databricks, a dbt build with `execution.runtime.platform: databricks` runs as the job the apply provisions. The build phase starts a run of the job and waits for it to end, and a failed run fails the apply. See [Running the job from `fluid apply`](../providers/databricks.md#running-the-job-from-fluid-apply).

*(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* A build with `engine: lakeflow` runs as the Lakeflow pipeline the apply provisions. The build phase starts an update of the pipeline and waits for it to end, and a failed update fails the apply. A continuous pipeline is not started: only its table's tags are set. See [Running it from `fluid apply`](../providers/databricks.md#running-it-from-fluid-apply).

### Maintain mode

*(since 0.38.0, [forge-cli #1057](https://github.com/Agenticstiger/forge-cli/pull/1057))* `--mode maintain --expose-id <expose>` runs the maintenance that an Iceberg table declares in `exposes[].iceberg.maintenance` (`backend: spark`), once, and deploys nothing. It runs no `tofu`, no DDL and no build, and it takes no plan. It starts one run of forge's Spark runner on the runtime of the build that writes the table (*(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* or, for a table no forge build writes, on the `runtime` its maintenance names), with the job config the last `fluid apply` deployed, refused unless that is the config the contract compiles to now, and waits for it. The exit code follows the run. A scheduler task runs it on the table's schedule: see [Iceberg table maintenance](../advanced/spark-iceberg-aws.md#iceberg-table-maintenance).

```bash
fluid apply contract.fluid.yaml --mode maintain --expose-id orders --yes
```

- **`--expose-id` names the table.** Without it, the maintenance of every table that declares it runs. With another mode it is refused with `apply_expose_id_requires_maintain_mode`, and an expose that declares no maintenance with `apply_maintain_not_declared`. A `plan.json` is refused with `apply_maintain_needs_contract`.
- **`--dry-run`** lists each step and what it would delete, and starts nothing. *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* Its first line says where the run would go and as whom: the build and its runtime, or for a table with a `runtime` block the runtime, its target and the role. See [A table forge does not write](../advanced/spark-iceberg-aws.md#a-table-forge-does-not-write).
- **The operator's lists** *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* apply to a `runtime` block as to a build: a role, a target or a `sparkConf` key that `FLUID_SPARK_EXECUTION_ROLE_ALLOWLIST`, `FLUID_SPARK_TARGET_ALLOWLIST` or `FLUID_SPARK_CONF_ALLOWLIST` does not list is refused with `apply_spark_refused`, and a `local` runtime's namespace by `FLUID_SPARK_LOCAL_NAMESPACE_ALLOWLIST`.
- **A table with `backend: glue`** has nothing to start: Glue's optimizers run it, and the run says so.

### Reconcile mode

*(since 0.34.0, [forge-cli #1013](https://github.com/Agenticstiger/forge-cli/pull/1013))* `--mode reconcile` keeps the contract's always-on Spark streams running, and deploys nothing: it runs no `tofu`, no DDL and no build, and it takes no plan. A stream that died is started again on its checkpoint, within its [restart budget](../advanced/spark-iceberg-aws.md#the-restart-budget), when what the last `fluid apply` deployed is what the contract compiles to. A scheduler task that runs it every few minutes, a keepalive, keeps a stream going between applies:

```bash
fluid apply contract.fluid.yaml --env prod --mode reconcile --build-id ingest-orders --yes
```

*(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* `fluid generate schedule` writes that task, as an Airflow DAG, for a stream that declares `execution.retries`: see [Keeping a stream running](../advanced/airflow.md#keeping-a-stream-running).

- **What it reads.** The contract, which goes through the same schema gate, `--build-id` check and apply-time hooks as any apply. A `plan.json` is refused with `apply_reconcile_needs_contract`. On AWS it also reads the job config that the last apply uploaded, from S3, on every run, so a missing `s3:GetObject` shows while the stream is healthy. It reads the runs from the runtime's own history, and keeps no state of its own.
- **Which streams.** With `--build-id`, that one stream. A build that is not a forge Spark build, a batch, or a stream triggered `availableNow` is refused with `apply_reconcile_not_a_stream`: its scheduler runs it with `--mode amend-and-build --build-id <id>`. Without `--build-id`, every always-on Spark stream of the contract. A contract with none prints `No always-on Spark stream in the contract: nothing to reconcile.` and exits `0`.
- **What it never does.** It does not replace a config, and it does not stop a build the contract no longer holds: a full `fluid apply` does both. It cancels only a younger second copy of the running config.
- **`--dry-run`** reads the same state and starts nothing. On a terminal, without `--yes`, it asks before it starts or cancels a run. An empty or a closed answer is a no: it starts or cancels nothing, says so (`declined`), and exits `0`.
- **The settings of the apply** reach it too: the operator's lists (`FLUID_SPARK_TARGET_ALLOWLIST`, which also lists a dead-letter topic, `FLUID_SPARK_CONTRACT_SQL_ALLOWLIST`, `FLUID_SPARK_LOCAL_NAMESPACE_ALLOWLIST` for a `runtime: local` stream, and the host allowlists) gate every reconcile, and a refused build is an error, `apply_spark_refused`. A keepalive's environment needs the ones the CI apply has. [`FLUID_SPARK_WAIT_SECONDS`](../advanced/environment-variables.md#spark-on-aws-preview), 900 seconds by default, bounds how long it waits for a started run to leave its pending states and for a cancelled one to stop.

For each stream it finds one of these, and exits `1` when any stream is an error:

| It finds | It does | Shown as | Exit |
|---|---|---|---|
| A run of the deployed config going | Nothing. | `unchanged` | `0` |
| The last run died: it ended `FAILED` or `INTERRUPTED`, was lost with its machine, node or cluster, was stopped by a signal from outside forge, or the stream stopped by itself | Starts it again on the same checkpoint, within the budget. | `restarted` | `0`, or `1` when the new run ends at once |
| The budget is spent | Starts nothing. It names the budget, the restarts and when the next one is allowed. | `failed` | `1` |
| The last run was cancelled through the runtime, or is being stopped | Leaves it stopped. A plain `fluid apply` starts a cancelled stream again. | `left-stopped` | `0` |
| What is deployed is not the contract: the uploaded job config differs, the last run ran another config, another config is running, nothing is deployed, or no run is recorded | Starts nothing, and says to run `fluid apply`. | `refused` | `1` |
| A younger second copy of the running config | Cancels it, and keeps the older run. | `unchanged` | `0` |
| The last run ended `FAILED` on EMR Serverless or EMR on EKS | Starts nothing: the service's own retries are spent. | `failed` | `1` |
| An EMR on EC2 cluster that ended | Starts nothing, and names the cluster's state and reason. | `failed` | `1` |
| A topic or a cluster other than the one that the stream's checkpoint was written for | Starts nothing: a checkpoint holds the offsets of one topic on one cluster. See [Starting and reconciling runs](../advanced/spark-iceberg-aws.md#starting-and-reconciling-runs). | `refused` | `1` |
| An AWS error while it reads the runs or starts one | Says what failed, and what it had done before it. | `failed` | `1` |

A stream of a local build on this machine, killed from outside, then reconciled, from a real run (the paths are shortened to `<project>`):

```text
Spark ingest-orders (local): unchanged run 20261119T075039Z-181dd129 RUNNING on this machine (.fluid/commerce.orders-stream/runtime/spark/ingest-orders)
```

```text
Spark ingest-orders (local): restarted run 20261119T075054Z-157881b9 RUNNING on this machine (.fluid/commerce.orders-stream/runtime/spark/ingest-orders). run 20261119T075039Z-181dd129 ended FAILED (exit -9): log <project>/.fluid/commerce.orders-stream/runtime/spark/ingest-orders/runs/20261119T075039Z-181dd129/driver.log: stand-in spark-submit; started again on the same checkpoint (restart 1 of 5 allowed per rolling hour)
```

With the contract changed since the last apply, it starts nothing and exits `1`:

```text
Spark ingest-orders (local): refused on this machine (.fluid/commerce.orders-stream/runtime/spark/ingest-orders). the last run 20261119T075106Z-5dd7554c ran config b2daa0daab82, and the contract compiles to f79cf67ae81e. --mode reconcile changes no config: run fluid apply to start the new config
```

`--dry-run` on a stream that died:

```text
Spark ingest-orders (local): planned on this machine (.fluid/commerce.orders-stream/runtime/spark/ingest-orders). would start it again on the same checkpoint: run 20261119T075129Z-cc92dd21 ended FAILED (exit -9): log <project>/.fluid/commerce.orders-stream/runtime/spark/ingest-orders/runs/20261119T075129Z-cc92dd21/driver.log: stand-in spark-submit (restart 1 of 5 allowed per rolling hour)
```

A plan is not a contract:

```text
❌ apply_reconcile_needs_contract  [ERR_APPLY_RECONCILE_NEEDS_CONTRACT]
  path: <project>/plan.json
  hint: --mode reconcile applies no plan: it reads the contract, what the last fluid apply deployed and how the runs are doing. Pass the contract (contract.fluid.yaml).
```

These outputs are from the real `fluid apply` on `main`, on a stream of `runtime: local` with a stand-in `spark-submit` that sleeps, killed with `kill -9`: no Spark, no cloud and no AWS call. The runs on AWS go through the same code with the runtime's own history: [the restart budget](../advanced/spark-iceberg-aws.md#the-restart-budget) shows them with AWS answered by botocore's test stubs.

## Contract validation

*([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)* `fluid apply` checks the contract against its schema before it plans anything, on both engines and in every mode, `--dry-run` and the build modes included. A GCP contract that still carries the deprecated `metadata.policies` mapping stops before `tofu` runs:

```bash
fluid apply contract.fluid.yaml --dry-run --yes
```

```text
❌ apply_contract_invalid  [ERR_APPLY_CONTRACT_INVALID]
  command: apply
  error_count: 1
  errors: ["metadata: Additional properties are not allowed ('policies' was unexpected)"]
  message: Contract validation failed with 1 error(s); ``fluid apply`` will not proceed on a schema-invalid contract. Run ``fluid validate`` for the full report.
```

It is the check `fluid validate` and `fluid plan` run: a `fluidVersion` below 0.7 is refused, then the contract is validated against the schema its `fluidVersion` names.

| The input | Event | Exit |
|---|---|---|
| A contract whose `fluidVersion` is below 0.7 | `contract_version_unsupported` | 1 |
| A contract that is not valid against its schema | `apply_contract_invalid` | 1 |
| A `plan.json` that embeds no contract | `apply_plan_missing_contract` | 1 |

Before this change only the native engine ran the check, and not in the build modes. On the OpenTofu engine (`aws`, `gcp`, `snowflake`, `confluent` and IaC plugin clouds), and under `--mode amend-and-build` or `replace-and-build` on either engine, a contract `fluid validate` rejects reached `tofu` or the build runner and could apply with exit 0.

What is checked:

- **A contract file or a bundle.** The contract with its `--env` overlay, as `fluid validate <contract> --env <env>` sees it: `{{ env.* }}` placeholders are still literal.
- **A `plan.json`.** The contract embedded in the plan, the copy its `planDigest` covers. Every plan `fluid plan` writes embeds it (see [What `plan.json` records](./plan.md#what-plan-json-records)).

A plan whose `contract` is missing, empty or not an object is refused, with or without `--no-verify-plan-binding`. There is nothing to check, and the `planDigest` is an unkeyed hash: it proves the file has not changed since it was written, not who wrote it. Before this change such a plan fell back to the native engine and ran its actions unchecked.

```text
❌ apply_plan_missing_contract  [ERR_APPLY_PLAN_MISSING_CONTRACT]
  path: .../runtime/plan.json
  hint: plan.json embeds no contract, so there is nothing to validate before applying it. Re-run ``fluid plan <contract> --out <plan>.json`` with a current forge-cli.
```

The check runs after the [plan binding](#plan-binding) checks and the [mode gate](#the-mode-gate), and before the [apply hooks](#extension-point-apply-hooks), `tofu`, the native provider and any build, so a hook never sees a refused contract. `fluid apply` reads its input once, and the engine choice, the hooks, `tofu`, the build runner and the native provider all take that copy: the contract that is applied is the contract that was checked, even if the file changes while the apply runs.

There is no flag to skip the check. Run `fluid validate <contract> --env <env>` to see every error, fix them, and apply again.

### Build ids

*(since 0.27.0, [forge-cli #803](https://github.com/Agenticstiger/forge-cli/pull/803))* Under `--mode amend-and-build` or `replace-and-build`, `fluid apply` also checks `id` and every `builds[].id` right after the schema check. This happens on both engines, before the apply hooks, `tofu` and any build.

The build phase keeps each build's run records, cursors and watermarks under `.fluid/runs/<id>/<build id>/`, so its rule is narrower than the schema's. An id must start with a letter or `_`, use only letters, digits, `_`, `.` and `-`, and be at most 128 characters. The schema also accepts a leading digit and any length. So `fluid validate` and `fluid plan` pass an id such as `1orders`, though from 0.27.0 both [warn about it](./validate.md#an-id-the-build-phase-refuses) ([forge-cli #813](https://github.com/Agenticstiger/forge-cli/pull/813)), and `fluid apply` refuses it:

```bash
fluid apply contract.fluid.yaml --mode amend-and-build --yes
```

```text
❌ apply_build_identifier_invalid  [ERR_APPLY_BUILD_IDENTIFIER_INVALID]
  field: contract.id
  value: '1orders'
  hint: The build phase keeps each build's run records, cursors and watermarks under .fluid/runs/<contract.id>/<build.id>/, so both ids must start with a letter or underscore, use only letters, digits, '_', '.' and '-', and be at most 128 characters. The contract schema allows more, so fluid validate and fluid plan only warn about it. Nothing was applied.

💡 Suggestions:
  • Rename the id to fit, for example orders_v1 instead of 1orders, and apply again
  • A renamed id starts over: its builds get new cursors and watermarks under .fluid/runs/, and a renamed contract.id gets a new OpenTofu workdir under .fluid/iac/<provider>/
```

Before this change only the build runner checked these ids. On the OpenTofu engine the runner starts after `tofu apply`, so the product was provisioned first, and the run then stopped with "Unexpected error". A mode without a build phase is not checked, and neither is a contract without `builds`.

*(since 0.27.0, [forge-cli #808](https://github.com/Agenticstiger/forge-cli/pull/808))* Right after that check, `fluid apply` makes sure a `--build-id` names one of the contract's builds. Ids match exactly, case and spaces included, as they do in the build runner. A `--build-id` that matches no `builds[].id` is refused on both engines, before the apply hooks, `tofu` and any build, and the refusal lists the ids the contract has:

```bash
fluid apply contract.fluid.yaml --mode amend-and-build --build-id make_row --yes
```

```text
❌ apply_build_id_not_found  [ERR_APPLY_BUILD_ID_NOT_FOUND]
  build_id: 'make_row'
  available: ['make_rows']
  hint: --build-id selects the build whose id equals it exactly, case and spaces included, and no build of the contract has that id. Pass one of the available ids, or drop --build-id to run every build. Nothing was applied.

💡 Suggestions:
  • Pass one of the available build ids as --build-id: ids match exactly, case included
  • Run 'fluid apply <contract> --mode amend-and-build' without --build-id to run every build
```

Before this change the build runner was the only check. On the OpenTofu engine it starts after `tofu apply`, so a mistyped `--build-id` provisioned the product, and the run then stopped with `Build not found` and exit 1. An empty `--build-id` still runs every build, and a contract without `builds` is still not checked.

### Governance a target does not apply, and AWS schedules

*(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* Before it plans, `fluid apply` prints the notes [`fluid validate`](./validate.md#governance-a-target-does-not-apply) gives for governance a target does not apply, each on a line that starts `Note: `: a local expose that declares `accessPolicy.grants`, `policy.authz` or `lifecycle.expire: true`, and an AWS or GCP expose that declares `policy.authz.readers` or `writers` that no grant is written from. For an AWS binding with `accessPolicy.grants` and no `governance.lakeFormation.grants` it prints the existing finding as a warning, on a line that starts `Warning: `. The apply goes on, and nothing of this is written to `plan.json`, so no plan digest moves. `policy.privacy.rowLevelPolicy` on an AWS or GCP expose is refused (kinds `aws-governance-unmapped` and `gcp-governance-unmapped`) before anything is applied.

*(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* An AWS contract with `orchestration.schedule` and `orchestration.engine: none`, or with `orchestration.triggers`, is refused with `AwsScheduleRunsNoBuildError` before the account is looked up, as `fluid plan`, `fluid generate iac` and `fluid diff` refuse it. Through 0.51.x the apply created a Lambda function that only logged each task and an EventBridge Scheduler schedule, and reported success. See [Scheduling without Airflow](../providers/aws.md#scheduling-without-airflow).

### Snowflake columns the apply refuses

*([forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405), [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414), since 0.53.0)* Before it plans, in every mode and in `--dry-run`, `fluid apply` refuses the column declarations of a Snowflake expose that [`fluid validate`](./validate.md#snowflake-checks) reports. It exits `1` and creates nothing on:

- a column type that Snowflake has no type for (`bignumeric`, `bit`, `interval`, `hll`), and a length or a number of fractional-second digits that its type cannot take (`varchar(0)`, `varchar(200000000)`, `time(12)`, `varchar(abc)`). `nvarchar2`, which the schema does not admit, is refused too. Through 0.52.x each was written as `VARCHAR`, or dropped without a word;
- two columns of one expose that differ only by case (`loan_id` and `LOAN_ID`), which are one column in Snowflake.

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: column-type
  error: expose 'loans': Snowflake cannot hold its columns as declared: 'issue_flag' is declared 'bit', which Snowflake has no column type for; 'title' is declared 'varchar(0)', whose length a Snowflake VARCHAR cannot hold.
  remediation: ["Column 'issue_flag': Declare boolean for a true or false value, or binary for a string of bits.", "Column 'title': Declare a length from 1 to 134217728 in digits, for example varchar(255)."]
```

The kind of the second refusal is `snowflake-column-names-collide`. The dialect spellings the schema admits (`mediumint`, `datetime2`, `bytea`, `super` and the others) are typed as the Snowflake type they name, in the module and in a dbt project generated for Snowflake alike.

**forge does not convert an existing column.** A table made before 0.53.0 holds a `VARCHAR` column where the contract declares one of those spellings. `fluid apply` plans no change for it, because the module leaves a table's columns to what builds into it, and names the column as drift. `fluid verify` reports a type mismatch, and `fluid verify --strict` fails on it. To give the column its new type, recreate it as a data migration you run: add a column of the new type, copy the values, drop the old column and rename the new one, or recreate the table. See [Column types](../providers/snowflake.md#column-types).

### Snowflake names and tasks the apply refuses

*(since 0.54.0, [forge-cli #1422](https://github.com/Agenticstiger/forge-cli/pull/1422), [forge-cli #1424](https://github.com/Agenticstiger/forge-cli/pull/1424))* Before it plans, `fluid apply` also refuses a Snowflake name that cannot be quoted (`snowflake-identifier-invalid`), and an `orchestration.tasks` entry that no Snowflake task can be made of as written, or that has no database to be created in (`snowflake-task`). It exits `1` and creates nothing. See [Names Snowflake cannot take](../providers/snowflake.md#names-snowflake-cannot-take) and [Tasks from `orchestration.tasks`](../providers/snowflake.md#tasks-from-orchestration-tasks).

### Snowflake plan checks

*(since 0.53.0)* On the OpenTofu engine, `fluid apply` stops the plan, before any change, when a role the contract names is not in `SHOW ROLES` (`snowflake-role-missing`), when the account is in another region than the binding's (`snowflake-region`), or when a table the module created earlier holds lower case columns that the module now writes in upper case (`snowflake-column-guard`, with the `ALTER TABLE ... RENAME COLUMN` statements to run once). The event is `opentofu_plan_failed`, and a Snowflake plan note names a region the region tables do not know. See [Snowflake: what the plan reads from the account](./plan.md#snowflake-what-the-plan-reads-from-the-account).

*(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* It also stops when the account is not the one a binding names (`snowflake-account`): an organization and account name before `tofu` starts, a locator at the plan. See [The binding's account](../providers/snowflake.md#the-binding-s-account).

*(since 0.56.0, [forge-cli #1537](https://github.com/Agenticstiger/forge-cli/pull/1537))* A changed column description now reaches a table that exists: the apply writes the column comments that differ from the contract, also over a comment edited by hand in Snowflake. A column without a description keeps its comment. It needs `OWNERSHIP` of the table; without it the apply warns and goes on.

### A Snowflake build that runs as a covered role

*([forge-cli #1413](https://github.com/Agenticstiger/forge-cli/pull/1413), [forge-cli #1417](https://github.com/Agenticstiger/forge-cli/pull/1417), since 0.53.0)* A column restriction or row filter covers the roles it names, and a role that holds a covered role (directly, as a secondary role, or through the role hierarchy, as `SYSADMIN` holds the custom roles granted to it) is covered too. A build that runs as such a role reads masked values and only the rows the filters let through, and writes them that way into what it builds. Before the build phase of `--mode amend-and-build` or `--mode replace-and-build`, `--dry-run` included, the apply opens the session each selected build would run as, asks `IS_ROLE_IN_SESSION` for each covered role, and warns. The apply goes on:

```text
Warning: build refresh_loans runs on Snowflake as LOAN_BUILDER, which holds ANALYST, a role the contract's column restrictions or row filters cover:
  - exposes[loans] column MEMBER_EMAIL (covers ANALYST)
  The build reads those values masked and only the rows the filters let through, and writes them that way into what it builds.
  Fix: run the build as a role no column restriction or row filter covers, or leave LOAN_BUILDER out of the grants of ANALYST (it may hold it through another role).
```

- **Which builds.** Inline SQL on Snowflake, and a dbt build on Snowflake with the profile forge generates (the role is `resources.role`, else `SNOWFLAKE_ROLE`). A script, an acquisition, a job, and a dbt project's own `profiles.yml` sign in on their own and are not checked. A build that reads another product's governed table is not checked either, and neither are the native engine's build modes.
- **The sign-in asks no one for anything.** The check opens a session only with a key pair (`SNOWFLAKE_PRIVATE_KEY_PATH`), an OAuth token (`SNOWFLAKE_OAUTH_TOKEN`) or workload identity (`SNOWFLAKE_AUTHENTICATOR=WORKLOAD_IDENTITY`). Any other setting signs in with a password, as the Snowflake connection does, and Snowflake can send an enrolled user an MFA approval for a password sign-in, which the check would ask for again on every build-mode apply. So a browser, MFA or password sign-in is not started: the apply prints `Note: whether build refresh_loans reads masked values on Snowflake was not checked: ...` with the sign-in named, and goes on. A session that cannot be read is reported the same way.
- **What it prints.** `CURRENT_ROLE()` and the contract's own build, expose, column and role names, and never an account, user, warehouse, credential or server message. The Snowflake connection still logs the account and role it signs in with at INFO, as it does for every session forge opens.

[A build that runs as a covered role](../providers/snowflake.md#a-build-that-runs-as-a-covered-role) on the provider page has the limits and the structured event. [`fluid plan`](./plan.md#snowflake-what-the-plan-reads-from-the-account) prints a note for the same case, with no session.

*(since 0.54.0, [forge-cli #1430](https://github.com/Agenticstiger/forge-cli/pull/1430))* The warning and the note spell out each character in a contract or role name that a terminal would not show as written.

## Plan binding

When you pass a saved plan (`runtime/plan.json`) instead of a contract, `apply` runs three gates on it before it builds or provisions anything, on both engines.

| Gate | Refusal | What it compares |
| --- | --- | --- |
| Digests | `apply_plan_digest_plan_tamper` | `planDigest` in `plan.json` against a re-computed digest of the plan body. *(since 0.56.0, [forge-cli #1589](https://github.com/Agenticstiger/forge-cli/pull/1589))* Also `contentDigest`, where the plan has one. |
| | `apply_plan_digest_bundle_mismatch` | `bundleDigest` in `plan.json` against the MANIFEST SHA-256 of the tgz bundle the plan was built from. *(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))* It also names the dbt files that differ between the checkout and the bundle's copy; see [The dbt project](#the-dbt-project). |
| | `apply_plan_digest_packet_mismatch` | *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* `packetDigest` in `plan.json` against the sha256 of the bundle file: the same contract in other bytes (rebuilt with another `--env`, or another `SOURCE_DATE_EPOCH`). |
| | `apply_plan_digest_packet_missing` | *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* A plan bound to a bundle that records no `packetDigest`, because `fluid plan` 0.32.0 or earlier made it. Run `fluid plan` on the bundle again. |
| | `apply_plan_digest_plan_text_unbound` | *(since 0.54.0)* A plan that an older release made and that holds text not in Unicode NFC. Run `fluid plan` again and approve the new digest. |
| | `apply_plan_digest_bundle_missing` | A plan that carries a `bundleDigest` but has no locatable bundle. It fails closed instead of skipping the check. |
| | `apply_plan_digest_maintenance_actions_changed` | *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* A package's maintenance action in a `spark.maintain` action renders other statements than the plan bound, or only one side lists it. Its plan-binding kind is `maintenance-actions-changed`. The message names the action and the package and version on each side, never the SQL. A package that changed under the same statements only warns. See [A package's maintenance action](../advanced/spark-iceberg-aws.md#a-package-s-maintenance-action). |
| dbt project of a plan made from a contract file | `apply_plan_digest_dbt_project_changed`, `_dbt_project_missing`, `_dbt_project_unbound` | *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The files of each dbt build's project against the `dbtProjects` the plan recorded: a changed, added or removed file, a project not where the build runs it, and a build the plan could not bind, or an older plan for a contract with a dbt build. See [The dbt project](#the-dbt-project). |
| Mode | `apply_plan_mode_mismatch` | The `mode` recorded in `plan.json` against `--mode`. A plan made without `--mode` and `amend` count as the same. |
| Saved OpenTofu plan | `apply_plan_digest_tofu_plan_invalid`, `_missing`, `_mismatch`, `_target`, `_stale` | *(since 0.31.0, [forge-cli #898](https://github.com/Agenticstiger/forge-cli/pull/898))* The `opentofuPlan` record of a plan made with `fluid plan --tofu`. *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* It also covers `_target_mismatch`, `_target_unverified`, `_target_missing`, `_toolchain`, `_lock_missing`, `_lock_mismatch` and `_state_missing`. See [Applying a saved OpenTofu plan](#applying-a-saved-opentofu-plan). |
| Environment | `apply_env_differs_from_plan` | *(since 0.45.0)* The `contract_metadata.env` recorded in `plan.json` against `--env`, in every mode. The plan digest covers the environment, so another one would write keys the approved plan never held. See [The plan's environment](#the-plan-s-environment). |

This is the Terraform-style "apply consumes exact plan" check. The digests are unkeyed SHA-256, so they guard against an accidental edit or a stale plan, not against someone who can write `plan.json` and recompute them. What runs is the copy those gates checked: `apply` does not read `plan.json` again, in a plain apply on the [native engine](#which-engine-runs) *(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* and, for the whole run, on the OpenTofu engine *(since 0.54.0)*. An edited plan stops here:

```text
❌ apply_plan_digest_plan_tamper  [ERR_APPLY_PLAN_DIGEST_PLAN_TAMPER]
  kind: plan-tamper
  error: plan.json has been modified since it was generated: stored planDigest='sha256:c9b3...', recomputed='sha256:666e...'. Re-run ``fluid plan`` to produce a fresh binding, ...
```

Pass the bundle with `--bundle <path-to.tgz>`: the tgz this `plan.json` was generated against. When omitted, `apply` auto-discovers a single sibling `.tgz` / `.tar.gz` next to the `plan.json`. If several are present it logs a warning and leaves the bundle unresolved, so pass `--bundle` to disambiguate. A `plan.json` made from a raw contract has an empty `bundleDigest`, so only `planDigest` is verified; see [`fluid plan`](./plan.md#plan-binding).

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* Plan and bundle digests are integrity checks: they show that a plan and a bundle match each other and the release, not who made them. To know who sealed a release, sign it with `fluid ship --release-dir DIR --sign` and apply it with `fluid apply DIR --require-signed`: a signature proves who signed `release.json`, not that the release is sound. See [Requiring a signed release](#requiring-a-signed-release).

### The packet

*(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))*
`fluid plan <bundle>` records `packetDigest` in `plan.json`: the sha256 of the bundle file, not the merkle digest in `bundleDigest`. It is part of the plan body, so editing it is a `plan-tamper`. `fluid apply` hashes the bundle file it is given and refuses other bytes. A bundle rebuilt from the same checkout with another `SOURCE_DATE_EPOCH` still has the `bundleDigest` the plan holds, and the packet check is what refuses it:

```console
$ SOURCE_DATE_EPOCH=1700000000 fluid bundle contract.fluid.yaml --format tgz --out runtime/epoch.tgz
...
$ fluid apply runtime/plan.json --bundle runtime/epoch.tgz --dry-run --yes
Loading pre-generated execution plan
CLI command error
❌ apply_plan_digest_packet_mismatch  [ERR_APPLY_PLAN_DIGEST_PACKET_MISMATCH]
  kind: packet-mismatch
  error: plan.json was made from the packet sha256:b92783ba770db2b65e7934cb7a56330c7760fb2fb203afe877bf9026c491543f but /work/orders/runtime/epoch.tgz is sha256:5f27836b44eb2046e8d4ceb7142d0beb841e4df4ac6c7e6c6dbbe42c45a55055. It holds the same contract (bundleDigest matches) in other bytes, e.g. rebuilt with another --env or SOURCE_DATE_EPOCH. Apply the packet the plan was made from, or re-run ``fluid plan`` on this one.
```

Apply the bundle the plan was made from, or run `fluid plan` on the one you mean to apply. A plan made by `fluid plan` 0.32.0 or earlier carries no `packetDigest` and is refused with `apply_plan_digest_packet_missing`. A plan edited by hand, `packetDigest` included, is refused as `plan-tamper`. A plan made from a contract file has no bundle, so it has no packet check. See [The packet digest](./bundle.md#the-packet-digest).

### The dbt project

*(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))*
A dbt build reads its models from the checkout when it runs, so a model edited after `fluid plan` would run unreviewed. A bundle now packs the dbt project of each dbt build (see [The dbt project of a dbt build](./bundle.md#the-dbt-project-of-a-dbt-build)), `fluid plan <bundle>` lists each project's files in `plan.json` as `dbtProjects`, and the checks run in this order:

1. Before anything runs, `fluid apply` refuses a dbt build the bundle packs no project for, with `apply_plan_digest_bundle_mismatch`. A bundle made by 0.32.0 or earlier packs none, so a contract with a dbt build needs `fluid bundle` and `fluid plan` run again.
2. Then it reads each project the way the dbt runner will and compares it with the bundle's copy. A changed, added or removed file fails with the same error, and the message names the files.
3. The dbt runner compares the directory again, just before dbt starts, and refuses with the same event if a file changed while the apply was provisioning.

```console
$ fluid apply runtime/plan.json --dry-run --yes
...
❌ apply_plan_digest_bundle_mismatch  [ERR_APPLY_PLAN_DIGEST_BUNDLE_MISMATCH]
  kind: bundle-mismatch
  error: the dbt project of build 'transform' at /work/orders/dbt differs from the copy /work/orders/runtime/bundle.tgz packs: changed models/orders.sql; added models/extra.sql. Re-run ``fluid bundle`` and ``fluid plan`` to bind the files as they are now, or restore them.
```

`--dry-run` does not skip the check. `fluid apply <bundle.tgz>`, without a plan, runs the same comparison. In 0.32.0 and earlier none of this ran, and a changed model applied as it was in the checkout.

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* **A plan made from a contract file.** `fluid plan contract.fluid.yaml` records each dbt build's project files as `dbtProjects` (see [The dbt project of a plan made from a contract file](./plan.md#the-dbt-project-of-a-plan-made-from-a-contract-file)), and `fluid apply plan.json` compares them with the checkout before anything runs, in every apply mode. Each refusal names paths, never file contents:

| Event | Refused when |
| --- | --- |
| `apply_plan_digest_dbt_project_changed` | A file of the project changed, was added or was removed since `fluid plan`. It also refuses a record for a build that is not a dbt build of the plan's contract |
| `apply_plan_digest_dbt_project_missing` | The project is not where the build runs it, or the checkout to compare with cannot be found: the contract file the plan recorded is gone |
| `apply_plan_digest_dbt_project_unbound` | `fluid plan` could not bind the build's project (its reason is in the message), the plan records no project for a dbt build because an older fluid made it, or a dbt build has no `id`. Run `fluid plan` again |

```console
$ fluid apply plan.json --yes --mode amend-and-build
Loading pre-generated execution plan
CLI command error
❌ apply_plan_digest_dbt_project_changed  [ERR_APPLY_PLAN_DIGEST_DBT_PROJECT_CHANGED]
  kind: dbt-project-changed
  error: the dbt project of build 'transform' at /work/garden/dbt changed since fluid plan: changed models/plots.sql; added models/extra.sql. Re-run ``fluid plan`` to bind the files as they are now, or restore them.
```

Apply in the checkout you planned in: the plan records the path of its contract file (`contract_metadata.source_path`), and the project is read beside that file when it still exists. When it is gone, the apply is refused as `apply_plan_digest_dbt_project_missing`. `--no-verify-plan-binding` skips the check with the usual `WARNING`. With `--dry-run`, a plan made from a contract file gets one warning instead of these three refusals (`dry run: a real apply of this plan refuses its dbt project`), since a dry run runs no dbt and uploads nothing; a real apply refuses. The dbt runner compares the directory again just before dbt starts, and a Databricks job upload re-checks the bytes it reads (`databricks-job-project-changed`, and `databricks-job-project-unbound` for a project nothing bound).

What the check does not cover:

- `--no-verify-plan-binding` skips it and logs a `WARNING`, as it skips the digests.
- Installed packages are not bound. dbt reads whatever `packages-install-path` holds, and `fluid apply` neither installs nor checks it. Run `dbt deps` from `package-lock.yml` in the job that applies.
- Through 0.44.0, a plan made from a contract file bound no dbt project. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* It binds the project now (see below). A build whose `repository` is a Git URL is neither packed nor bound, because its ref pins it.
- Through 0.34.0, plan and apply had to run in the same checkout path: a plan records the planning checkout's absolute paths. The plan records the absolute path of the source contract, and `fluid apply` compares the project at that path, whatever checkout you run it from. If the path is gone, it refused with the same event and said the checkout cannot be found. *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* A bundle copied without its [provenance file](./bundle.md#the-provenance-file) is refused the same way. Since 0.35.0, when those paths are gone, apply finds the contract through the provenance file beside the bundle it has just verified against the plan *(since 0.35.0, [forge-cli #1022](https://github.com/Agenticstiger/forge-cli/pull/1022))*. The recorded paths, which `planDigest` covers, still come first. The provenance file is outside every digest, so the contract it names must declare the bundled contract's id. The dbt files there must match the copy the bundle packs, and an edited file is refused by name. With `--no-verify-plan-binding` nothing is verified, so there is no fallback.

*([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)* After these gates the contract the plan embeds is validated against its schema, and a plan that embeds none is refused with `apply_plan_missing_contract`. See [Contract validation](#contract-validation).

### The plan's mode

`fluid plan --mode X` records `X` in `plan.json`. `fluid apply plan.json --mode Y` with a different `Y` is refused with `apply_plan_mode_mismatch` and exit 1, before any build runs. This is why every non-default example above plans with the same `--mode`. See [`fluid plan --mode`](./plan.md#key-options).

### The plan's environment

`fluid plan --env X` records `contract_metadata.env: X` in `plan.json`. What `apply` does with it:

- **Every mode.** *(since 0.45.0)* Without `--env`, `apply` runs in `X`. A different `--env` is refused before anything runs, because the plan digest covers the environment and the keys that `apply` writes on each resource name it. The refusal names both environments and gives the next step: apply with the planned `--env`, or plan again with the one meant.

  ```text
  ❌ apply_env_differs_from_plan  [ERR_APPLY_ENV_DIFFERS_FROM_PLAN]
    error: the plan was made for environment 'dev' and this apply names 'prod'; the plan's digest covers its environment, so another one would write keys the approved plan never held
    planned: dev
    applied: prod
    plan: ./runtime/plan-dev.json
    💡 Suggestions
    • Run fluid apply with --env dev, or run fluid plan again with --env prod
  ```

- **A plan that names no environment.** `--env` still selects the overlay, but `apply` writes no `fluid_env` key and prints one line saying so, so the keys match the reviewed plan.
- **Before 0.45.0.** Only the build modes (`amend-and-build`, `replace-and-build`) checked the environment, with `plan_env_mismatch`. In the other modes `fluid apply plan.json --env prod` on a plan made with `--env dev` applied without error, and the plan's own contract, with its `dev` overlay, is what ran.
- *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* **The environment keys the state.** Without `--env`, the plan's environment, or the bundle's, chooses the state: see [One state per environment](../concepts/state.md#one-state-per-environment).

When the plan records no env but was made from a bundle, the bundle's own env is used. A bundle is never re-overlaid, so an `--env` that disagrees with the env a bundle was built for is refused with `bundle_env_mismatch`, at `plan` and `apply` alike:

```text
❌ bundle_env_mismatch  [ERR_BUNDLE_ENV_MISMATCH]
  bundle: ./runtime/dev.tgz
  bundle_env: dev
  requested_env: prod
  hint: the bundle was built for env 'dev' but this stage was asked for env 'prod'. A bundle is never re-overlaid; rebuild it with `fluid bundle <contract> --env prod --format tgz`, or pass the env it was built for.
```

Relative local paths in a contract (`binding.location.path` on the `local` provider, for example) resolve against the directory of the source contract, not the directory you run `fluid` from. For a plan or a bundle, that is the source contract the plan or bundle was made from.

### Applying from a sealed release

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* `fluid apply RELEASE_DIR --env ENV` applies from a folder that holds `release.json`, the release `fluid ship --release-dir` writes, in a working folder that holds no checkout. The release carries the plan that was approved and the bundle it is bound to, so the run applies exactly what was reviewed, not a plan made again from a contract.

```bash
fluid apply releases/gym-1 --env dev --mode amend-and-build --yes
```

What `apply` does, in this order, each step refusing before the next writes anything:

1. **The release must verify as intact** (the check `fluid runs verify-release` makes) before anything is read from it, and its sealed environment must be `--env`. A release sealed by another forge-cli version is a warning.
2. **`release.json`, `plan.json` and `bundle.tgz` are each read once.** They are the bytes the verification hashed, under the identity digest recomputed from the identity, and the run uses those bytes and never opens the release again.
3. **Every build must be of a kind that may run from a release.** The list is an allow list, so a kind added later is refused until it is listed. A refusal names the build id and the kind (or engine) and happens before any DDL.
4. **The plan must have been made for the mode you ask for.** Otherwise `apply_plan_mode_mismatch`, as for any saved plan. A release shipped with the default `amend` mode cannot be applied with `--mode amend-and-build`; ship it with `--apply-mode amend-and-build`.
5. **The plan binding and the bundle's environment are checked,** then the bundle is unpacked into `.fluid/release/<manifest digest>/` of the working folder and checked against its MANIFEST. A dbt project is checked in the working folder before it is renamed.

| A build of this kind | From a release |
|---|---|
| Inline SQL (`properties.sql`) on the local engine | Runs, sandboxed |
| A dbt build whose project the bundle packs under `sources/dbt/<build id>/` | Runs, **not** sandboxed |
| A Python script, a Meltano, dlt, Airbyte or DuckDB acquisition build, a Debezium or Kafka Connect connector, a Spark job, a Databricks job or pipeline, a Flink job, SQL for a warehouse, or any kind not known | Refused |

A bundle with SQL or OpenAPI fragments under `sources/sql/` or `sources/openapi/` is refused. `--bundle` and `--no-verify-plan-binding` are refused next to a release.

`--dry-run` verifies the release, checks the kinds, the members, the plan's mode, its digests and the bundle's environment, and unpacks and writes nothing:

```text
Dry run of release
sha256:e9146b7de4e1b482b5e4be5fd403e2fa4dd8e14cad2f5be1385ed2324004e892 from
releases/gym-1: it is intact, sealed for dev, its builds may run from a release and its plan
binding holds. Nothing was unpacked or applied.
```

**Limits.** The bundle is unpacked as untrusted bytes, with the standard library's `tarfile` `data` filter (Python 3.10.12, 3.11.4, 3.12 or later; there is no fallback). Every member must be a regular file or a folder with an allowed name, with no duplicate or lookalike names, at most as many members as `fluid bundle` writes, 64 MiB for a file and 256 MiB in all. `.fluid`, `.fluid/release` and a reused folder must be your own, must not be links and must not be writable by their group or by others. A stop signal removes the partial folder (exit `143`), and the next run removes a partial folder left by a run that was killed *(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))*: when its process does not run on that machine and nothing was written there for 15 minutes, or whatever its process id says once nothing was written there for a day, since an id means nothing across containers (every run in one is process 1). Two first runs that make `.fluid` or `.fluid/release` at the same moment, as the parallel tasks of one scheduled run on a new volume do, share the folder the first one made, after the checks any folder gets. On Windows there are no owners or mode bits to read, so a folder is checked by its kind and a link is refused, no process is looked for, and only the day rule removes a partial folder: keep the working folder closed to other local accounts through its access list. A folder that is already there is reused only when it holds the same files, and one that holds a file with a second name elsewhere is refused. A refusal leaves nothing applied and no folder under `.fluid/release/`.

**What stays in the working folder.** `runtime/`, `.fluid/` and what the builds write, so a container that applies a release must mount it.

::: warning A release's dbt project code runs unsandboxed
A model hook can write anywhere you can. Inline SQL is sandboxed, a dbt project is not. `fluid runs verify-release` proves that a release is self-consistent, not who made it: a release can be sealed again as intact without any key. Apply releases only from a source you trust, or require a signature: see [Requiring a signed release](#requiring-a-signed-release).
:::

#### Requiring a signed release

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* A plan digest and a bundle digest are integrity checks: they show that the release's files match `release.json`. They do not show who sealed it. `--require-signed` checks the signature that [`fluid ship --release-dir DIR --sign`](./ship.md#signing-a-release) wrote, `release.json.sigstore.json`, for the signer you name, and a good signature proves who signed this `release.json`. It does not prove that the release is sound, or that it is the release you meant to apply: the signature of an older release from the same signer verifies too. Name the release you mean, as below; 0.52.0 and 0.53.0 cannot, so there pin it by its path or digest in your pipeline. The signature covers only the files `release.json` pins.

*(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* `--require-signed` needs [`--expect-release-digest`](#naming-the-release-to-apply), which names the release you mean.

```bash
fluid apply releases/gym-1 --env prod --yes --require-signed --verify-key cosign.pub \
  --expect-release-digest "$RELEASE_DIGEST"
```

The signature is checked first, before any other part of the release is read, and before the verification above. `release.json` and its signature are each read once, and cosign checks a private copy of those bytes. The plan, the bundle and every other file are then checked against the signed `release.json` as before, so a digest that does not match after a good signature is still a refusal, and `release.json` replaced between the two reads is refused (`apply_release_signature_changed`). Both flags are off by default: a release applied without `--require-signed` is applied as before, signed or not. There is no exemption by environment: with `--require-signed`, an unsigned release is refused for every `--env`.

| Option | Meaning |
|---|---|
| `--require-signed` | Apply only when the signature of `release.json` verifies for the signer named by the flags below. Needs cosign on `PATH`. |
| `--verify-key REF` | The signer is a cosign key: a path or a KMS URI. |
| `--certificate-identity ID`, `--identity-regexp RE` | Keyless: the signer's identity, exactly or as an expression. Give one. |
| `--certificate-oidc-issuer URL`, `--oidc-issuer-regexp RE` | Keyless: the signer's OIDC issuer, exactly or as an expression. Give one. |
| `--trusted-root FILE` | The trusted root of a Sigstore of your own (cosign 3), in place of the public one. |

A keyless signer is named by its identity and its issuer together, because anyone can get a Sigstore certificate for an identity of their own. Anchor an expression with `^` and `$`. For a workflow of a GitHub Actions repository, the identity is the workflow's address and ref, and the issuer is the one GitHub Actions uses:

```bash
fluid apply releases/gym-1 --env prod --yes --require-signed \
  --certificate-identity 'https://github.com/<org>/<repo>/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  --expect-release-digest "$RELEASE_DIGEST"
```

The same signer as expressions:

```bash
fluid apply releases/gym-1 --env prod --yes --require-signed \
  --identity-regexp '^https://github\.com/<org>/<repo>/\.github/workflows/release\.yml@refs/heads/main$' \
  --oidc-issuer-regexp '^https://token\.actions\.githubusercontent\.com$' \
  --expect-release-digest "$RELEASE_DIGEST"
```

An identity without an issuer is refused, and so is an issuer without an identity. So are an empty value (an unset variable names no signer), a key together with a keyless flag, an identity or an issuer given both exactly and as an expression, and a signer flag without `--require-signed`. An expression that matches a sample identity or issuer that names nobody, such as `.*`, is refused, as is one that Python and Go do not both read. A `--trusted-root` that is not a file is refused. These exit `2` with `apply_require_signed_signer`. A refusal never prints a key path or any other value you gave.

`--require-signed` and the flags that name its signer are for a release folder. On a contract, a plan or a bundle, there is no signature to check, so the run exits `2` with `apply_require_signed_input` before it starts.

| Exit | Event | Meaning |
|---|---|---|
| `1` | `apply_release_unsigned` | `release.json.sigstore.json` is missing, is not a regular file or is too large to be a signature. |
| `1` | `apply_release_signature_invalid` | The signature does not verify for the signer named: the file changed, another signer signed it, or another cosign major version wrote the bundle. |
| `1` | `apply_release_signature_changed` | `release.json` changed between the check of its signature and the verification of the release. |
| `2` | `apply_release_signature_undecided` | The check could not run or did not answer: cosign is missing, timed out, cannot find the key (a path that does not exist, or a key reference cosign is not run for), or cannot reach the Sigstore trust material (keyless, no `--trusted-root`). |
| `2` | `apply_require_signed_signer` | The flags do not name one signer, as above. |
| `2` | `apply_require_signed_input` | The input is not a release folder. |

Nothing is unpacked or applied after any of these. A key is checked with `--insecure-ignore-tlog`, so it asks no Sigstore service; a keyless check reads the public Sigstore's trusted root unless `--trusted-root` is given. Sign and verify with the same cosign major version. `--no-verify-plan-binding` is refused next to a release, with or without `--require-signed`, so the digest checks cannot be waived for a signed release.

#### Naming the release to apply

*(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* A signature proves who sealed a release, not which release you meant: an older release of the same signer verifies too. `--expect-release-digest sha256:<64 hex digits>` names the release by its `identity_digest`. `FLUID_EXPECT_RELEASE_DIGEST` does the same, and the flag wins.

`fluid apply` compares the value with the digest it recomputes from the release, after the signature and the intact check, and before the environment check and any unpacking. A dry run compares it too. It is compared with or without `--require-signed`. The digest names the plan, the bundle and the environment; only `--require-signed` checks who sealed them.

Take the digest from the run that sealed the release, which prints it and writes it as `release.identity_digest` in the [run report](./ship.md), or from the approval. Do not take it from the folder you apply: a folder always matches its own digest.

```bash
fluid apply releases/gym-1 --env prod --yes --require-signed --verify-key cosign.pub \
  --expect-release-digest "$RELEASE_DIGEST"
```

Set the variable only for the step that applies the release. While it is set, a `fluid apply` of a contract, a plan or a bundle is refused, and so is the apply stage of `fluid ship`. Set it in the environment of the step: a value that is only in the file `FLUID_SECRETS_FILE` names is read after the comparison. A project `.env` cannot set it.

| Exit | Event | Meaning |
|---|---|---|
| `2` | `apply_expect_release_digest` | On a release folder: `--require-signed` without a digest, an empty value, or a value that is not `sha256:` and 64 lowercase hex digits. |
| `2` | `apply_expect_release_digest_input` | The input is not a release folder and the flag or the variable is given, even empty or malformed. With `--require-signed`, the run exits with `apply_require_signed_input` instead. |
| `1` | `apply_release_unexpected` | The release has another digest. The message does not print the one it found. |

Nothing is unpacked or applied after any of these.

**The dbt state sentence.** A dbt build whose DuckDB file is not named in the contract keeps it in the release folder, and `apply` says so in one line. Name a path in the contract to keep the database across releases. dbt always runs with `--no-partial-parse` from a release, and before it starts its parse cache, manifests and compiled and run folders are removed from `target/` (never following a link), so a cache left in a reused folder cannot replace the release's models. The rest of `target/`, the default database included, is kept. That database is your own state: what it holds, persisted macros included, can change what the models compute. A project that moves `target-path` or `log-path` says that it may not be covered.

An inline SQL release applied from an empty working folder runs the build and writes its output beside the working folder's `.fluid/` and `runtime/`: the build reports `1 action(s) executed` and the file lands at the path the contract names.

Not applied from a release: `s3://` releases as a source, Python and other file reading builds, mounting a release into a pod by forge-cli. A scheduled task can apply a release from inside its image: see [Applying a sealed release in the task](../advanced/airflow.md#applying-a-sealed-release-in-the-task).

### Applying a saved OpenTofu plan

*(since 0.31.0, [forge-cli #898](https://github.com/Agenticstiger/forge-cli/pull/898))* A `plan.json` made with [`fluid plan --tofu`](./plan.md#saving-the-opentofu-plan-tofu) binds a saved OpenTofu plan, `plan.tfplan`, in its `opentofuPlan` record. `fluid apply plan.json` then runs exactly that plan. It does not plan again:

1. It reads `plan.tfplan` from the directory of `plan.json`, once, and checks its sha256 against the record. The bytes that matched are the bytes applied.
2. Before `tofu init`, it refuses a plan made for another provider or another state than this apply resolves.
3. It writes the verified bytes to the work directory.
4. Before any step that acts outside OpenTofu (a Databricks `prepare_destroys` drop, say), it compares the state lineage and serial the plan recorded with the state now, and refuses a stale plan.
5. The [data-loss gate](#opentofu-data-loss-gate) reads the saved plan. `--allow-data-loss` on this apply decides, as for any apply.
6. It runs `tofu apply` of the saved plan, with no plan of its own. It never resumes destroys that the gate blocked, because that would need a second plan nobody reviewed.

OpenTofu's own check stays as the backstop: it refuses a saved plan whose state serial moved ("Saved plan is stale") or whose lineage differs. A `plan.json` with no `opentofuPlan` record takes the earlier path, which plans and applies in one step. `--dry-run` applies nothing from a saved plan.

*(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The apply also checks the plan's target and carries its provider lock:

- **The lock.** When the plan has a lock (`lockFile`), the apply reads `<stem>.terraform.lock.hcl` from the directory of `plan.json`, checks its sha256 against `lockSha256`, and writes it to the work directory before `tofu init`. This runner then installs the providers the plan was reviewed with, not a newer release.
- **The target.** After `tofu init`, and before the state-key migration, any hook or `tofu apply`, it reads the target again and compares it with the plan's [`target`](./plan.md#the-target-a-plan-is-bound-to). It refuses, in this order: another `tofu` or provider version, another state backend configuration, another target (account, project, region or host), and a recorded field this run cannot read. A field the plan's runner could not read is not compared. The apply prints it again, for example `target account not bound by the plan, not compared: boto3 is not installed (pip install 'data-product-forge[aws]')`, and does the same for a field that only this run can read. `--dry-run` makes the same check.

*(since 0.33.0, [forge-cli #1002](https://github.com/Agenticstiger/forge-cli/pull/1002))* Each such field is also logged at WARNING (not under `--no-verify-plan-binding`) as `apply_tofu_plan_target_field_unbound`, with the `provider`, the `field` and the `reason`, for CI logs and audit trails. A plan for a provider that forge reads no target for, such as `confluent`, prints `target: forge reads no account, project or host for <provider>, so the saved plan is not bound to one` and logs `apply_tofu_plan_target_provider_unbound`, because nothing then stops it being applied to another account, project or host.

| Error | Meaning | What to do |
| --- | --- | --- |
| `apply_plan_digest_tofu_plan_invalid` | The `opentofuPlan` record is malformed: no `sha256:` digest, or a `planFile` (or, since 0.33.0, a `lockFile`) that is not a bare file name | Re-run `fluid plan --tofu` |
| `apply_plan_digest_tofu_plan_missing` | `plan.tfplan` is not next to `plan.json` | Keep the plan's files together: in CI, pass every file `fluid plan --tofu` wrote as artifacts |
| `apply_plan_digest_tofu_plan_mismatch` | The saved plan's sha256 differs from the bound one: it is not the plan that was reviewed | Re-run `fluid plan --tofu` and approve the new plan |
| `apply_plan_digest_tofu_plan_target` | The plan was made for another provider or state. *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* Also for another state backend configuration. *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* A saved plan made for an environment before the upgrade names the state without the environment, so it is refused here | Apply with the `--state-backend` (or `FLUID_STATE_BACKEND`) and the work directory the plan was made with, or re-run `fluid plan --tofu` |
| `apply_plan_digest_tofu_plan_stale` | The state changed after the plan was made, for example another apply ran in between. Nothing was applied | Re-run `fluid plan --tofu`, review the new plan, apply that one |
| `apply_plan_digest_tofu_plan_target_mismatch` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The target the plan was made for is not the one this apply reaches. The message names both, as `aws account 111111111111, region eu-west-1` against the other, and lists the fields that differ. Nothing was applied | Apply with the credentials and region the plan was made for, or re-run `fluid plan --tofu` for this target and review that plan |
| `apply_plan_digest_tofu_plan_target_unverified` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The plan is bound to a field this run cannot read, such as the AWS account without `boto3` or credentials. The message gives the reason | Give this run what the plan's runner had (credentials, the SDK the message names), or pass `--no-verify-plan-binding` for an emergency apply |
| `apply_plan_digest_tofu_plan_target_missing` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The plan records no target, or an identity that is not an object. A plan made by `fluid plan --tofu` 0.32.0 or earlier records none | Re-run `fluid plan --tofu` and apply that plan |
| `apply_plan_digest_tofu_plan_toolchain` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* Another `tofu` or provider version than the plan's. The message lists each, as `tofu 1.13.1 -> 1.13.2` | Apply with the versions the plan was made with (its lock and `tofu`), or re-run `fluid plan --tofu` here |
| `apply_plan_digest_tofu_plan_lock_missing` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The plan's `<stem>.terraform.lock.hcl` is not next to `plan.json` | Hand it over with `plan.json` and the saved plan, or re-run `fluid plan --tofu` |
| `apply_plan_digest_tofu_plan_lock_mismatch` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The lock's sha256 is not the `lockSha256` the plan binds | Hand over the lock written with the plan, or re-run `fluid plan --tofu` |
| `apply_plan_digest_tofu_plan_state_missing` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The plan was made against existing state, and this run finds none there. Local state stays in the workspace that holds it. Nothing was applied | Apply in the workspace the plan was made in, or keep state in a backend both runners reach (`--state-backend s3://...` or `gcs://...`). With a remote backend, check its credentials and key |
| `apply_tofu_plan_unreadable` | `tofu show -json` could not read the saved plan | Apply where the plan was made: the plan needs the OpenTofu version and providers it was made with. A plan made with `FLUID_STATE_ENCRYPTION` set is read only with the same setting, and one made without it only without it |

Each of the first five carries a stable `kind` tag in the error (`tofu-plan-invalid`, `tofu-plan-missing`, `tofu-plan-mismatch`, `tofu-plan-target`, `tofu-plan-stale`), and the event is the code. `--no-verify-plan-binding` skips the digest comparison and logs at WARNING, but the saved plan still has to be there: without it there is nothing reviewed to run. *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* It also skips the comparison of the plan's target, which it logs at WARNING as `apply_tofu_plan_target_unverified_by_flag`, and the comparison of the lock's digest. It does not skip the lock file: without it there is no reviewed provider set to install. The new codes carry the kinds `tofu-plan-target-mismatch`, `tofu-plan-target-unverified`, `tofu-plan-target-missing`, `tofu-plan-toolchain`, `tofu-plan-lock-missing`, `tofu-plan-lock-mismatch` and `tofu-plan-state-missing`.

## Safety gates

| Option | Description |
| --- | --- |
| `--allow-data-loss` | Required to run `replace` / `replace-and-build`, and to apply an OpenTofu plan that destroys data-bearing resources. |
| `--allow-policy-removal` | *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* On Snowflake, required when the plan takes a row access or masking policy off a table. See [Snowflake policy removal gate](#snowflake-policy-removal-gate). |
| `--no-verify-plan-binding` | **Emergency escape hatch.** Skip the `bundleDigest` / `planDigest` verification that stage 7 normally enforces on a saved plan. Logged at `WARNING` so audit trails catch it. *(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972), [#985](https://github.com/Agenticstiger/forge-cli/pull/985))* It also skips the packet check and the check of the bundle's [dbt projects](#the-dbt-project). Use only during documented DR procedures. *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* For a saved OpenTofu plan it also skips the comparison of the plan's target and the lock's digest. |
| `--no-verify-federation` | Skip the federated-`consumes[]` upstream-digest check. Logged at `WARNING`. Unlike plan binding, this check only warns (`apply_consumes_drift`, exit code unchanged), so the flag silences a warning and does not remove a refusal. The digest a downstream product pins comes from [`fluid contract digest`](./contract.md#fluid-contract-digest), which *(since 0.41.0)* covers the composed contract, `$ref` fragments included. `upstreamWorkspace` and `upstreamDigest` exist from schema 0.7.6 on; see [fields that need 0.7.6](../reference/preview-fields.md#federated-upstreams). See [Federated upstream check](#federated-upstream-check), [Federated upstreams](../concepts/federation.md) and [Consume one contract from another](../recipes/consumes-contract-to-contract.md). |
| `--adopt-shared-container` | *(since 0.13.0)* Confirm taking **ownership** of a container this contract previously referenced as a shared pool (`packaging` `shared` → `isolated`). Emits a structured `packaging_adoption_override` audit event; the data-loss gate still applies. See [Packaging modes](#packaging-modes). |

Since `0.13.1`, the structured override events these gates emit — `opentofu_destructive_gate_override` (`--allow-data-loss`) and `packaging_adoption_override` (`--adopt-shared-container`) — log at `WARNING`, so audit pipelines filtering at WARNING-and-above catch them. On `0.13.0` and earlier they logged at `INFO`; event names and payloads are unchanged.

### The mode gate

`replace` and `replace-and-build` are refused unless `--allow-data-loss` is set:

```text
❌ apply_mode_data_loss_blocked  [ERR_APPLY_MODE_DATA_LOSS_BLOCKED]
  mode: replace
  env: dev
  reason: --mode replace is destructive (env='dev'; target row count unknown (treating as populated)). Pass --allow-data-loss to confirm the drop. ...
```

As of 0.18.1 the gate never learns a row count, so it treats every target as populated and the flag is needed in every environment, `--env dev` included. It does not read `FLUID_ENV`. The refusal comes before any build or DDL, on both engines.

*(since 0.56.0, [forge-cli #1583](https://github.com/Agenticstiger/forge-cli/pull/1583))* The message says on both engines that no snapshot is taken: no apply makes one. Back the target up yourself before you proceed, since [`fluid rollback`](./rollback.md) has no restore point for it. Through 0.55.0 the native engine's message promised a snapshot.

### OpenTofu data-loss gate

A second gate runs on the OpenTofu engine, after `tofu plan`, in every mode including `amend`. It refuses a plan that destroys a resource unless `--allow-data-loss` is set:

```text
❌ opentofu_data_loss_gate  [ERR_OPENTOFU_DATA_LOSS_GATE]
  error: plan destroys <n> resource(s); `tofu` does not snapshot data — re-run with --allow-data-loss to proceed
```

*(since 0.55.0, [forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))* One OpenTofu state can hold resources of two contracts whose ids lead to the same state location, such as `orders-v1` and `orders_v1`. A plan that would delete or replace a resource that names the other contract, or neither of the two, stops with `state_removes_another_contract`, before this gate. `--allow-data-loss` lets it go on, and it covers the whole plan. See [Two contracts, one state location](../concepts/state.md#two-contracts-one-state-location).

Removing a resource that only grants access is a revocation, not a loss, and passes without the flag. Since 0.17.0 these resource types are exempt, and `apply` lists them (`<n> access grant(s) or policy tag(s) removed (access revoked, no data lost; not gated)`). *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* The line ends `the data-loss gate does not count them`:

- `google_bigquery_dataset_iam_member`, `google_bigquery_table_iam_member`, `google_storage_bucket_iam_member`
- `google_data_catalog_policy_tag_iam_member`, `google_data_catalog_policy_tag`, `google_data_catalog_taxonomy`
- `aws_lakeformation_permissions`

*(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* A semantic view that the plan replaces or removes holds no data, so the gate does not count it. The replacement drops readers' access until the apply has finished: see [Semantic views](../providers/snowflake.md#when-the-definition-changes).

*(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* Nor does it count the removal of a Snowflake storage lifecycle policy or its attachment, which deletes no row.

*(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A Snowflake table whose `semantics` do not fit a view gets none, and the apply goes on. It stops only when it would drop a view that an earlier apply created, because the semantics no longer fit one or because the table, or a table it joins, now has column restrictions or row filters. Nothing is changed, and `--allow-data-loss` does not pass it. See [When the apply stops](../providers/snowflake.md#when-the-apply-stops).

A Cloud KMS key's IAM grant is not exempt: without it BigQuery cannot decrypt the table. Any removal of a type not in the list counts, so removing a bucket's lifecycle or server-side-encryption configuration, or a product's KMS key, needs `--allow-data-loss` even though no object is deleted. See [AWS](../providers/aws.md). If the plan's per-resource events do not account for every removal in its summary (an older `tofu`, a truncated stream), the gate counts every removal.

*(since 0.34.0, [forge-cli #1007](https://github.com/Agenticstiger/forge-cli/pull/1007))* On AWS the list is by type and, for what a forge Spark build ran with, by the end of the resource's name too. Its artifacts, role, log group and the key that encrypts the log groups, jobs and the product's own EMR Serverless application hold no data, so removing a Spark build is not a data loss. `apply` lists them (`<n> resource(s) a removed build ran with (its artifacts, role, log group and job; no table data lost; not gated; its logs go with them)`) and passes without the flag. An output table, a bucket and a bucket's own key still count, and so does a stream's dead-letter table (`sink: table`), which goes with the build: removing that build needs the flag. See [When a build leaves the contract](../advanced/spark-iceberg-aws.md#when-a-build-leaves-the-contract).

Some governance changes cannot be made to a live BigQuery table in place and plan its replacement, which this gate refuses without the flag: adding retention (`expire: true`) to a table that exists, adding or changing its Cloud KMS key, and removing `expire`. Roll these out as: plan, review the replacement, apply with `--allow-data-loss`, then run the build again to land the data. See [GCP](../providers/gcp.md).

*(since 0.27.0, [forge-cli #793](https://github.com/Agenticstiger/forge-cli/pull/793))* The gate also holds a plan that destroys nothing but changes existing data in place. On AWS, a Glue table whose column types change plans as a plain update, yet the Parquet files written under the old type may stop reading until they are rewritten. `fluid apply`, its `--dry-run` included, refuses until `--allow-data-loss` is set, and names each table and each `column: old -> new`:

```text
❌ opentofu_data_loss_gate  [ERR_OPENTOFU_DATA_LOSS_GATE]
  error: plan changes existing data in place (Glue table <database>.<table>: column types change in place (<column>: string -> smallint); files written under the old type may stop reading until they are rewritten, and reverting the column type restores reads); `tofu` does not snapshot data — re-run with --allow-data-loss to proceed
```

Reverting the column type in the contract restores reads. A difference in spacing alone, such as `decimal(10, 2)` and `decimal(10,2)`, is no change and never trips the gate. When an AWS plan has in-place updates and its change list cannot be read back, the gate fails closed and needs the flag as well. Why a table gets new column types after an upgrade is in [AWS column types](../providers/aws.md#column-types).

*(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476))* The gate also holds a change of the Athena partition projection of a Glue table that can hide rows, and names the table and what changes:

```text
❌ opentofu_data_loss_gate  [ERR_OPENTOFU_DATA_LOSS_GATE]
  error: plan changes existing data in place (Glue table shop.events: the projection of country drops IT; the files of these partitions stay in S3, but Athena no longer reads them until the value is declared again); `tofu` does not snapshot data — re-run with --allow-data-loss to proceed
```

A new `enum` value and a wider integer range pass without the flag. See [Partitioned Glue tables](../providers/aws.md#partitioned-glue-tables).

*(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* The gate also holds a Snowflake storage lifecycle policy that starts deleting rows, or deletes more: a first attachment, a shorter `lifecycle.retention` or another column, even in a plan that only adds. See [Row expiry](../providers/snowflake.md#row-expiry).

*(since 0.56.0, [forge-cli #1600](https://github.com/Agenticstiger/forge-cli/pull/1600))* The gate also holds a BigQuery update that deletes a column. Where the live table has a column that the contract does not name, the apply stops and names the table and the columns, and `--allow-data-loss` lets the drop through. Through 0.55.0 the apply ran `ALTER TABLE ... DROP COLUMN` without the flag, which deletes the column's data. To look first, run `fluid apply --mode dry-run`; `fluid plan --tofu` says that the apply will stop, without the names. A contract that names no columns is not stopped. The second apply after a dbt build is not stopped by a column that was added since the run's first apply: it drops that column with its values and warns. Name the column in the contract to keep it.

*(since 0.56.0, [forge-cli #1600](https://github.com/Agenticstiger/forge-cli/pull/1600), [forge-cli #1588](https://github.com/Agenticstiger/forge-cli/pull/1588))* After the OpenTofu state was lost, `fluid apply` keeps a Glue table that is partitioned, or a BigQuery table that is partitioned or has a decimal with a precision, when it is this product's and matches the contract, instead of planning to replace it. When such a table would be replaced, the gate says why and what keeps it. See [GCP](../providers/gcp.md) and [AWS](../providers/aws.md).

*(since 0.56.0, [forge-cli #1579](https://github.com/Agenticstiger/forge-cli/pull/1579))* The Google Cloud module no longer holds resources for an expose on another platform. If an earlier apply made one, the next plan removes it, and the apply stops without `--allow-data-loss`. To keep the resource, take it out of the state with `tofu state rm` first, a table together with its dataset, or the dataset is still planned for removal: see [Upgrading](../upgrading.md).

### Snowflake policy removal gate

*(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* On the OpenTofu engine, `fluid apply` checks the OpenTofu plan and stops before `tofu apply` when it would take a row access or masking policy off a Snowflake table, unless the run passes `--allow-policy-removal`. It stops a plan that:

- unsets a table's row access policy that the contract does not declare, one set outside forge or one the contract no longer declares;
- replaces such a policy with the one the contract declares. A row access policy of the contract's own that the plan replaces with its new one, as a filter over other columns does, does not stop;
- leaves a column without the masking policy it holds, on a table that stays;
- replaces a table whose columns hold a masking policy that no new mask puts on the same column.

A policy that goes with a table or a view the plan destroys is not part of this gate: the [data-loss gate](#opentofu-data-loss-gate) holds that plan.

```text
❌ opentofu_policy_removal_gate  [ERR_OPENTOFU_POLICY_REMOVAL_GATE]
  error: the apply stops before tofu apply, as --allow-policy-removal is not given: <one line for each policy>
```

Each line names the table and the policy, and the column for a mask, with its way on. For a policy set outside forge: declare its rule in the contract (`policy.authz.rowFilters`, `policy.authz.columnRestrictions`) to keep it, or pass `--allow-policy-removal`. For a policy the contract no longer declares: pass the flag if that is intended. Where the plan would put the contract's policy in place of one set outside forge, the flag allows it. A removal the flag allows is logged at WARNING.

- `--allow-data-loss` does not cover this stop. When both gates refuse, one error under the data-loss event carries both texts.
- `fluid plan --tofu` says ahead that the apply will stop. `fluid ship --allow-policy-removal` passes the flag to its apply stage.
- The check covers every `tofu apply` that `fluid apply` runs. The second apply after a build (see [Governance after a build](../providers/snowflake.md#governance-after-a-build)) is not given the flag. When it stops, it says that the build ran. To keep a policy, declare its rule in the contract. To drop one, take it out of the build, then run `fluid apply` with the flag. Until an apply after the build succeeds, what the build took off the table (its grants, masks and tags) stays off.
- Known limits: with the state lost, a row access policy that forge made for a filter over other columns is not in the state, so the change stops as it would for a policy set outside forge. A plan that replaces a table (which needs `--allow-data-loss`) loses the tags set outside the contract with the old table, and the stop names the masking policies only.

### Snowflake new-column stop

*(from 0.55.0, [forge-cli #1496](https://github.com/Agenticstiger/forge-cli/pull/1496))* On the OpenTofu engine, `fluid apply` also stops before `tofu apply` (`opentofu_new_column_gate`) when the plan creates a semantic view or a quality rule over a column that its Snowflake table does not have yet. No flag passes it, and two applies name the column and go on. See [A new column and what reads it](../providers/snowflake.md#a-new-column-and-what-reads-it).

*(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* So does the age column of a [row expiry](../providers/snowflake.md#row-expiry) that the table lacks, or has with another type.

### A trashed Databricks alert

*(since 0.45.0, [forge-cli #1175](https://github.com/Agenticstiger/forge-cli/pull/1175))* An owner alert that someone deleted in the workspace goes to the trash, where Databricks keeps it 30 days and still returns it. The Databricks provider read it as present, so an apply never created it again, and an apply that changed or removed it failed (`failed to delete alert_v2`: `Alert <id> is already trashed`). Before each plan, `fluid apply` reads each owner alert in the state as the apply's identity and removes a trashed one from the OpenTofu state, with a line naming its address. The plan then creates the alert again, or leaves it in the trash when the contract no longer asks for it; the trashed copy stays in the trash. `--mode dry-run` says what the apply will remove and writes no state.

A state that refuses the write stops the run before anything is planned, with `opentofu_trashed_not_dropped`: run again with a role that may write the state, or run the printed `tofu state rm` command. Without `databricks-sdk`, or when the read fails, the alert is left as it was, with a note, and the apply fails as in 0.44.0; install `databricks-sdk` and run again, or delete the alert permanently (see the [upgrade notes](../upgrading.md#changes-in-0-45-0)). An apply of a saved plan made before the alert was trashed meets the trashed alert and says to run the apply again. `fluid plan --tofu` does the same before it saves its plan: see [`fluid plan`](./plan.md).

### Lake Formation resources with a new address

*(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* The addresses of Lake Formation grants, LF-tag associations and data cells filters [name the database and the table](../providers/aws.md#one-grant-for-each-principal), so a state that 0.54.0 or earlier wrote holds them under other addresses. The module carries a `moved` block for each earlier address that stood for one resource. A block goes by the place in `grants[]`, so `fluid apply`, its `--dry-run`, `fluid plan --tofu`, [`fluid diff`](./diff.md) and `fluid verify --state-drift` also compare what the state holds with what the module declares. Where another address declares the same grant, tags or filter, they plan again with a `moved` block for it, or with a `removed` block that destroys nothing when that address already holds it.

`fluid apply` and `fluid plan --tofu` list what moves, each old and new address under a line such as `moved:       3 resource(s) have a new address in the state`. A move changes nothing in the cloud by itself. An address that the state forgets is named on a `state:` line.

Where the plan does not settle which address an object belongs to, the run stops with `same_object_destroyed`, names both addresses and applies nothing. `fluid apply plan.json` makes no plan of its own, so it only refuses: make the plan again with `fluid plan --tofu`. Otherwise:

1. Look at both in Lake Formation. A grant stays live when its address leaves the state, and nothing revokes it later, so first revoke there each permission and column that the contract does not give its principal on that table.
2. Take the address that the contract no longer declares out of the state with `tofu state rm`, which revokes nothing.
3. Run the command again.

One case that stops this way: a masked view's definer is replaced, and a `grants[]` entry still limits the old definer's columns. Revoke that principal's grant on the whole table in Lake Formation, then follow the steps above.

### BigQuery tables with one name

*(since 0.56.0, [forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529))* Two BigQuery tables of one name in two datasets, or names in one dataset that differ only in `-` and `_`, now get one resource each. `fluid apply` moves the existing one to its new address in the state. See [Upgrading](../upgrading.md) before you apply the module of `fluid generate iac` yourself, or share a state between runners.

### Region-move guard

Before it plans, an OpenTofu apply reads the regions recorded in the contract's existing state. If they differ from the region the contract's bindings pin, it stops:

```text
❌ opentofu_region_moved  [ERR_OPENTOFU_REGION_MOVED]
  error: state holds this contract's resources in <old-region>, but its bindings name <new-region>. Applying would create them again in <new-region> and leave the originals unmanaged
  state: .fluid/iac/aws/<safe-id>
```

Without the guard `tofu` would find nothing in the new region, create the resources again there and leave the originals behind with no destroy planned, so the data-loss gate could not fire. To keep the resources, set `location.region` back to the old region. To move them, run `tofu destroy` in the state directory with `AWS_REGION=<old-region>` set, then apply again.

### Iceberg catalog-move guard

*([forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* An AWS Iceberg expose whose `location.catalog` names a catalog other than Glue no longer gets a Glue database and table. When the contract's state still holds the ones an earlier release created, an OpenTofu apply stops before it plans, because the plan would destroy them, and destroying a Glue database deletes every table in it:

```text
❌ iceberg_catalog_move_blocked  [ERR_ICEBERG_CATALOG_MOVE_BLOCKED]
  kind: iceberg-catalog-move
  error: iceberg catalog move blocked — this contract's OpenTofu state holds 2 Glue catalog resource(s) for Iceberg table(s) that now live in another catalog:

  exposes[orders]: location.catalog lakekeeper

  aws_glue_catalog_database.bronze_orders_stream_streaming
  aws_glue_catalog_table.bronze_orders_stream_streaming_orders
...
```

The message lists the addresses and a `tofu -chdir=.fluid/iac/aws/<safe-id> state rm <address>` command for each. Run them, which changes nothing in AWS, then apply again. No flag skips the guard. The steps, and what to delete by hand afterwards, are in [Upgrading an AWS contract that names another catalog](../advanced/source-aligned-acquisition.md#upgrading-an-aws-contract-that-names-another-catalog). *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* The expose's resources are flagged when its own Glue table is in state, so a Glue database that a since-removed expose created is left to the [data-loss gate](#opentofu-data-loss-gate) instead of blocking the apply. An expose that names a `location.database` and no `location.table` has no Glue table: an earlier release created only its Glue database, so that database is flagged when state holds it and the module no longer declares it.

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* The guard covers Snowflake too. 0.19.0 and earlier created a Snowflake EXTERNAL VOLUME for a `platform: snowflake` Iceberg expose whose `location.catalog` is `lakekeeper` or `bigquery`, or is spelled `iceberg-rest` (and for `hive`, `jdbc`, `hadoop` and `dynamodb`, which `fluid validate` now refuses). The module no longer creates one for those catalogs, so when state still holds the volume, the apply stops instead of dropping it:

```text
❌ iceberg_catalog_move_blocked  [ERR_ICEBERG_CATALOG_MOVE_BLOCKED]
  kind: iceberg-catalog-move
  error: iceberg catalog move blocked — this contract's OpenTofu state holds 1 Snowflake EXTERNAL VOLUME(s) that this contract's configuration no longer declares:

  snowflake_external_volume.sales_orders_lake_vol_FLUID_SALES_ORDERS_LAKE_VOL

The volume is named for the contract, not for an expose, so the state does not say which expose it was created for. Possible causes: this contract was applied by a forge-cli release that gave an Iceberg table in a catalog Snowflake does not manage an EXTERNAL VOLUME (this release gives it none, and dbt writes it as an externally cataloged table); or this change removed a Snowflake-managed Iceberg expose, or moved one to another catalog. ...

Iceberg exposes whose catalog earlier releases gave an EXTERNAL VOLUME:

  exposes[orders_iceberg]: location.catalog lakekeeper

Drop each from this contract's state, then re-run apply:

  tofu -chdir=.fluid/iac/snowflake/sales_orders_lake state rm snowflake_external_volume.sales_orders_lake_vol_FLUID_SALES_ORDERS_LAKE_VOL
...
```

*([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* The volume is named per contract, so state cannot say which expose it was created for, and the message names both possible causes: an upgrade from a release that gave a volume to an expose in a catalog Snowflake does not manage, or a Snowflake-managed Iceberg expose this change removed or moved to another catalog. It blocks the same applies as before; with #707 and #709 alone it said forge-cli no longer creates the volume and listed the moved exposes as holding it. The guard finds the volume by the name derived from the contract id, so it also stops an upgrade whose edit changed `location.warehouse` to the catalog's warehouse name or removed `location.iam_role_arn`. Run the printed `tofu -chdir=.fluid/iac/snowflake/<safe-id> state rm snowflake_external_volume.<name>`, which changes nothing in Snowflake, then apply again. Drop the volume by hand (`DROP EXTERNAL VOLUME`) only once no Iceberg table uses it: a Snowflake-managed table written onto it still does. See [Upgrading a Snowflake contract that names another catalog](../advanced/source-aligned-acquisition.md#upgrading-a-snowflake-contract-that-names-another-catalog).

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* When the guard cannot read the state, or its check fails, the apply goes on to plan, and logs an `iceberg_catalog_move_probe_skipped` WARNING with the reason and the exposes. The data-loss gate still stops a plan that destroys the resources; release them with `tofu state rm` rather than passing `--allow-data-loss`. On #707 alone a failed check was logged at debug level.

## Remote state

[OpenTofu state](../concepts/state.md) explains the state key, the backends and which commands read state.

On the OpenTofu engine, state is local by default: `.fluid/iac/<provider>/<safe-id>/terraform.tfstate` under `--workspace-dir`. A CI runner that wipes its workspace loses it, and the next run plans every resource as new, so a pipeline keeps state in a bucket.

```bash
# One variable serves every product a CI job applies
export FLUID_STATE_BACKEND=s3://<your-state-bucket>
fluid apply contract.fluid.yaml --yes
```

Bucket names are global: use a bucket you own. The bucket name `acme-fluid-state` in the captured output below is illustrative.

```text
  state:       remote: s3://acme-fluid-state/fluid/analytics.web.pageviews/aws/terraform.tfstate (from FLUID_STATE_BACKEND)
```

`--state-backend` takes `s3://<bucket>/<key>` or `gcs://<bucket>/<prefix>`. Its default is `$FLUID_STATE_BACKEND`, else local state. `--state-backend ""` forces local state when the environment sets the variable. *(since 0.31.0, [forge-cli #901](https://github.com/Agenticstiger/forge-cli/pull/901))* An S3 spec can end in `?region=<region>`, as in `s3://<bucket>/<key>?region=eu-west-1`. That names the region of the state bucket, which may differ from the region the resources live in, and forge writes it as the backend's `region`. Without it, `tofu` reads `AWS_REGION`. Only that exact tail is read as a region: any other `?` stays part of the key, so an existing key does not change. The `state:` line names the object the run uses and where the spec came from. When an apply or a drift check fails on state or region, [State and region errors](../advanced/production-troubleshooting.md#state-and-region-errors) lists the causes.

### Which key a bucket-only spec gets

A spec with a key (or prefix) is used as written. A bucket-only spec gets a default key, and the default depends on where the spec came from. Measured on 0.18.1 with an `aws` contract (id `analytics.web.pageviews`); the bucket name `acme-fluid-state` is illustrative:

| Spec | `state:` line |
| --- | --- |
| `FLUID_STATE_BACKEND=s3://acme-fluid-state` | `s3://acme-fluid-state/fluid/analytics.web.pageviews/aws/terraform.tfstate` |
| `FLUID_STATE_BACKEND=gcs://acme-fluid-state` | `gcs://acme-fluid-state/fluid/analytics.web.pageviews/aws` |
| `--state-backend s3://acme-fluid-state` | `s3://acme-fluid-state/fluid/terraform.tfstate` |
| `--state-backend s3://acme-fluid-state/shared/state.tfstate` | `s3://acme-fluid-state/shared/state.tfstate` |

- **From the environment variable**, every contract gets its own key `fluid/<id>/<provider>/terraform.tfstate` (the GCS prefix is `fluid/<id>/<provider>`), with the contract id exactly as written. One CI variable therefore serves every product without them sharing a state. An id outside the identifier grammar cannot name a state and is refused with `apply_state_backend_invalid`.
- **From the flag**, a contract with a `packaging` block gets `fluid/<safe-id>/<provider>/terraform.tfstate`, where `<safe-id>` folds `.` and `-` into `_`. A contract without one gets the shared legacy key `fluid/terraform.tfstate`, which is how two contracts pointed at one bucket-only flag share a state. Use the environment variable, or give the flag a key per contract, when that is not what you want. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* A run with `--env` does not use the shared key: a contract without a `packaging` block gets the key the environment variable gives, `fluid/<id>/<provider>/<env>/terraform.tfstate` with the id as written. An id that is not a FLUID identifier is refused with `apply_state_backend_invalid`.
- The `<provider>` segment keeps one contract deployed to two clouds through `--env` overlays in two states. With one shared state, each cloud's plan read the other's resources as orphans to destroy.
- *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* **The environment** (`--env`, else the bundle's or the plan's) follows the provider in every per-contract key, and adds a directory under the local working directory, so `dev` and `prod` keep two states. A key you write never takes it. State written before this has no environment, so the first run for one asks once which environment owns it, with `--state-owner-env`: see [State kept without an environment](../concepts/state.md#state-kept-without-an-environment). *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* The shared legacy key is one of those old locations. It can hold another contract's resources, so a copy from it goes ahead only when a plan of this contract against it would delete or replace nothing: see [The shared key](../concepts/state.md#the-shared-key).

*(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* A store that speaks the S3 API but is not AWS (MinIO, Ceph, SeaweedFS) takes `--state-backend s3://...` when `AWS_ENDPOINT_URL_S3` or `AWS_ENDPOINT_URL` names it in your environment: see [State on an S3-compatible store](../concepts/state.md#state-on-an-s3-compatible-store).

### Moving existing state to the provider key (since 0.17.0)

State that an earlier release wrote at `fluid/<id>/terraform.tfstate` has to follow the key change, or the first apply after upgrading plans every resource as new. `apply` moves it:

- It copies the old object to the new key with OpenTofu's own `tofu init -force-copy` (the migration path `tofu init -migrate-state` uses). It leaves the old object where it was, reads the copy back to check the resources match, and prints a `state move:` line naming both keys and the number of resources it moved.
- It copies only when the new key holds no state and the old key holds this provider's resources. A state that holds another provider's resources is left alone (`state move: ... not this provider's; left in place`): the first `gcp` apply of a contract whose old key holds the `aws` state starts a new `gcp` state and does not touch the `aws` one.
- *(since 0.31.0, [forge-cli #901](https://github.com/Agenticstiger/forge-cli/pull/901))* After a move, the summary ends with the commands that remove the old object, for you to run once you have checked the new state: `aws s3 rm <old s3 uri>` and `aws s3 rm <old s3 uri>.tflock` (the second clears a stale lock object), each with `--region <region>` when the spec names one, or `gcloud storage rm <gs uri of default.tfstate>` for GCS. The URIs are shell-quoted where they need it, and carry no wildcard and no `--recursive`. forge never deletes state: the old object is the only way back until you have checked the new key.
- `--dry-run` never moves state. While a move is pending it plans against the old key, and so do [`fluid diff`](./diff.md) and `fluid verify --state-drift`, which only read.

| Error | Meaning | What to do |
| --- | --- | --- |
| `state_migration_ambiguous` | The old key holds resources of two clouds, or of a provider this version does not recognise, and the new key is empty. Nothing was moved. | Move the state yourself with `tofu init -migrate-state` from a directory configured with the old key, or name the key to use in `--state-backend`. |
| `state_migration_raced` | The new key received a different state while the move was about to run. Nothing was moved. | Re-run once the other job has finished. |
| `state_migration_failed` | The scratch `tofu init` on the old or the new key failed. | Read the error text, which carries the tail of `tofu`'s output. |
| `state_migration_unverified` | After the copy the new key does not hold the resources that were copied. The old object is untouched. | Check the new key by hand before you re-run. |
| `state_migration_probe_failed` | The state at a key could not be read. | Check the bucket, the key and the credentials. |
| `state_shared_with_another_provider` | A remote key that does not name the provider holds another cloud's resources, and this apply would plan them as orphans to destroy. | Give each provider its own state: a key that names the provider in `--state-backend`, or a bucket-only `FLUID_STATE_BACKEND`. |

## State and plan encryption

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))*

The OpenTofu state of an apply holds what the resources hold: connection strings, generated passwords, ids. Encrypting it is opt-in. Set `FLUID_STATE_ENCRYPTION` in the environment of the job to name one OpenTofu key provider, and forge writes a `terraform.encryption` block into the module with `enforced = true` for both the state and the saved plan. `tofu` then refuses to write either one unencrypted.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* The variable names a key by reference. There are four forms, and each reaches its key with credentials you already have:

| `FLUID_STATE_ENCRYPTION` | Key provider | Where the key's credentials come from |
| --- | --- | --- |
| `aws-kms://<key id, key ARN or alias/name>` | `aws_kms` | The AWS credentials of the run. The region comes from a key ARN, else from `AWS_REGION` or `AWS_DEFAULT_REGION`; a bare key id or alias with neither is refused. |
| `gcp-kms://projects/<p>/locations/<l>/keyRings/<r>/cryptoKeys/<k>` | `gcp_kms` | The Google credentials of the run (application default credentials, impersonation, a workload identity). |
| `openbao://<transit mount path>/<key name>` | `openbao` | The transit engine of your OpenBao, for example `openbao://transit/fluid`. forge gives `tofu` the store's address (`BAO_ADDR` or `VAULT_ADDR`) and a token: the one forge's vault resolver finds in the environment or the token helper file, a response-wrapped token, or a CI JWT login. A token forge minted is revoked when the run ends. `BAO_NAMESPACE` and the CA bundle go along when set. |
| `pbkdf2+<secret reference>` | `pbkdf2` | A passphrase the reference names, for example `pbkdf2+env://FLUID_STATE_PASSPHRASE` or `pbkdf2+vault://kv/lab/state#passphrase`. It resolves under your [secret policy](./secrets.md), and OpenTofu needs at least 16 characters. |

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* The setting applies to every command that runs `tofu` against the state: `fluid apply`, `fluid plan --tofu`, `fluid diff` and `fluid verify --state-drift`. A saved plan from `fluid plan --tofu` is encrypted too, so `fluid apply` of that plan needs the same `FLUID_STATE_ENCRYPTION`. The `encryption:` line of an apply names the provider and the key, never a value:

```text
  encryption:  pbkdf2, passphrase from env://FLUID_STATE_PASSPHRASE
```

### Where the key material goes

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* The key itself is never written down. `main.tf.json` holds the key's name and no passphrase, and neither the plan nor the state carries it. forge never sets `TF_ENCRYPTION`, and an `TF_ENCRYPTION` in your environment never reaches `tofu`, because OpenTofu would let it override the module. A pbkdf2 passphrase reaches `tofu` as an ephemeral variable, `TF_VAR_fluid_state_passphrase`, in the environment of that one process: OpenTofu keeps only the variable's name in a saved plan and never puts it in the state.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* `FLUID_STATE_ENCRYPTION` is a protected name. A `.env` file in a project cannot set it, because whoever chooses the key chooses who can read the state. Set it in the job's own environment. See [project `.env` trust](../advanced/project-dotenv-trust.md).

### OpenTofu 1.13 or newer

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* With the setting on, forge refuses a `tofu` older than 1.13. Before 1.13, `tofu init -backend=false`, which forge runs for local state, read an encrypted local state without the encryption configuration and failed. `--ensure-opentofu` installs a pinned build only when no `tofu` is on `PATH`, so upgrade a `tofu` you already have.

### Errors and fixes

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))*

| Error | Meaning | What to do |
| --- | --- | --- |
| `opentofu_state_encryption_invalid` | `FLUID_STATE_ENCRYPTION` names no provider, a provider forge does not support, or a key that does not match its form (an `aws-kms` key id with no region, a malformed GCP key path, an unparsable passphrase reference). | Set it to one of the four forms above. The message says which part is wrong. |
| `opentofu_state_encryption_unsupported` | The `tofu` on this machine is older than 1.13. | Upgrade OpenTofu to 1.13 or newer. |
| `opentofu_state_encryption_unavailable` | The key could not be reached or used: the passphrase reference does not resolve, the passphrase is shorter than 16 characters, the OpenBao address or token is missing, or `tofu` could not use the KMS key. | Fix the reference or the store, or give the run an identity that may use the key. `--debug` shows `tofu`'s full diagnostic. |
| `opentofu_state_not_encrypted` | The state is plaintext and `FLUID_STATE_ENCRYPTION` asks for encrypted state. | Migrate it once (below), or unset the variable to keep this state unencrypted. |
| `opentofu_state_encrypted_without_key` | The state is encrypted and `FLUID_STATE_ENCRYPTION` is not set. | Set it to the key that encrypted the state. |
| `opentofu_state_decrypt_failed` | The state or the plan could not be decrypted with the key the variable names. | Set it to the key that encrypted them. forge does not change keys yet, which needs the old key as a fallback. |

### Encrypting a state that already exists

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* Plaintext state is refused once encryption is on, and the `opentofu_state_not_encrypted` error names the fix: run `fluid apply` once with the hidden flag `--migrate-state-encryption`. That run reads the plaintext state through OpenTofu's `unencrypted` fallback and writes it back encrypted. It needs `FLUID_STATE_ENCRYPTION` set and refuses without it. The flag is not in `--help`.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* OpenTofu forbids a fallback under `enforced`, so the state of that one run is not enforced and a warning (`opentofu_state_encryption_migration`) says so. The plan is still enforced. Later runs need no flag.

## What `tofu` gets from the environment

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* Every `tofu` call of a run, from `init` to `apply`, gets an allowlist of your environment, not a copy of it. A model API key, a GitHub token or a Command Center secret in the job's environment never reaches `tofu` or the provider processes it starts.

What passes:

- The process basics: `PATH`, `HOME`, the user and locale variables, the temporary directory, the XDG directories, and the Windows system and profile directories.
- Proxies (`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, in both cases) and CA bundles (`SSL_CERT_FILE`, `SSL_CERT_DIR`).
- OpenTofu's own settings by name, such as `TF_LOG`, `TF_DATA_DIR`, `TF_WORKSPACE`, `TF_CLI_CONFIG_FILE` and `TF_PLUGIN_CACHE_DIR`, and `TF_TOKEN_*` for a private registry.
- `TOFU_CLI_PATH` and `GITHUB_OUTPUT`, which the default wrapper of `opentofu/setup-opentofu` needs. They hold paths, no credential.
- Each plugin's credential families: `AWS_` for AWS; `GOOGLE_`, `GCLOUD_`, `CLOUDSDK_` and `GCE_METADATA_` for GCP; `SNOWFLAKE_` for Snowflake; `DATABRICKS_`, `ARM_`, `AZURE_` and `GOOGLE_` for Databricks; `CONFLUENT_` and `TABLEFLOW_` for Confluent. A whole family keeps every way a provider can sign in working: a profile with a `credential_process`, a web identity token file, container credentials, application default credentials and impersonation.
- The cloud of the state backend (`s3://` is AWS, `gcs://` is GCP) and of the encryption key, whatever the plugin is. Snowflake resources with state in S3 get `AWS_`.

What never passes:

- `TF_CLI_ARGS` and `TF_CLI_ARGS_<command>`, which would add flags such as `-auto-approve`, `-target` or `-lock=false` to every command forge runs.
- `TF_VAR_*` from your environment, which would set the module's variables. forge sets the ones it needs itself.
- `TF_ENCRYPTION`, which would override the module's state encryption. Use `FLUID_STATE_ENCRYPTION`.
- `TF_INPUT` and `TF_REATTACH_PROVIDERS`.
- Model keys that sit inside a cloud's family: `GOOGLE_API_KEY`, `GOOGLE_GENERATIVE_AI_API_KEY`, `AWS_BEARER_TOKEN_BEDROCK`, `AZURE_API_KEY`, and the `AZURE_OPENAI_` and `AZURE_AI_` families.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* When a `TF_` variable is dropped, forge logs a `tofu_env_dropped` warning that names the variables and never their values. `fluid generate iac --validate` uses the same allowlist.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* An IaC plugin that lives outside forge declares what its provider reads: exact names in `credential_env_vars` and whole families in `credential_env_prefixes` (for example `("MYCLOUD_",)`). A plugin that declares no prefixes is warned about once, with `tofu_env_plugin_undeclared`, and gets only its `credential_env_vars` and the basics. A job that relied on a variable the allowlist now drops needs it declared there, or set another way.

*(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))* The `tofu --version` check, which runs before a cloud apply and before `fluid diff`, gets a shorter list still: `PATH`, `HOME`, `SYSTEMROOT`, `USERPROFILE` and `PATHEXT` for Windows, and `TOFU_CLI_PATH` and `GITHUB_OUTPUT`. A version check needs no credential, proxy or OpenTofu setting. Through 0.36.0 that one call ran with the whole environment of the job.

## Reporting to the Command Center (since 0.17.0)

The [Command Center page](../concepts/command-center.md#what-fluid-apply-reports) covers what the report holds and how to configure it.

Each `fluid apply` registers itself with a Command Center when one is configured, and closes the run when it ends. It is best effort: a Command Center that is down, slow or misconfigured costs at most a warning line and the request timeout, and did not change the exit code when measured. This is what the apply prints when the Command Center answers, and when it does not (measured against a local stand-in server on 5 Oct 2026):

```text
  command center: run cf9d4172-9ce2-43f6-b5b7-8c1b33c3d02f reported
```

```text
  command center: run 484fdc25-699b-4a74-8983-5be633dd9599 not fully reported (0 of 2 requests accepted); the apply's result is unaffected
```

**When it reports.** `apply` uses the Command Center configuration that `fluid publish` already uses: the `fluid-command-center` catalog in `fluid.config.yaml`, or `FLUID_CC_ENDPOINT` with `FLUID_API_KEY` or `FLUID_BEARER_TOKEN`. A pipeline that publishes therefore reports its applies with no new setting. With that configuration an organization is required: `FLUID_CC_ORG_ID`, `organization_id` or the `organization` slug in the config, or the only organization the credential belongs to. Without one the apply prints `command center: run not reported (...)` and carries on. `FLUID_COMMAND_CENTER_URL` with `FLUID_COMMAND_CENTER_API_KEY` is the fallback when no publish configuration names a Command Center; that path sends `X-Organization-Id` only when `FLUID_CC_ORG_ID` is set.

**What it sends.** `POST /api/v1/executions` when the run starts and `PATCH /api/v1/executions/<id>` when it ends:

- the product id and name and the contract's `fluidVersion`;
- the contract path as you typed it, the `--env`, the apply mode, and the CLI and Python versions;
- on the OpenTofu engine, also the provider, the contract version, the hash of the compiled contract, the state location, the number of resources planned and applied (`add`, `change`, `remove`), and the address of every resource the module declares. On the native engine the run is registered when it ends and carries the first two bullets only (measured with the `local` provider);
- for a build-augmented apply, each build's id and outcome, plus the run id, the table loaded and the rows landed when the build wrote a run record;
- the status, the exit code, the phase (`plan`, `apply` or `build`), the typed error event when the run failed, and the timings.

It sends no secret: no request header from your environment, no environment value and no `tofu` output, whose text can carry attribute values. The runner is reported as `jenkins` when `JENKINS_URL` is set, else `cli`.

*(from 0.27.0)* The reporter follows a redirect only within the endpoint's origin; a redirect to another origin is not followed and the event is reported as not sent. If `REQUESTS_CA_BUNDLE` (or, when that is unset, `CURL_CA_BUNDLE`) names a file or directory that cannot be loaded, the reporter is switched off for the run with a warning, `Command Center reporter disabled: <variable> is set to '<path>', which cannot be loaded as a CA bundle (<reason>).` The apply itself carries on, and TLS verification is never relaxed.

The Command Center's host check refuses private and cloud-metadata addresses unless `FLUID_COMMAND_CENTER_HOST_ALLOWLIST` names the host; loopback is allowed.

**Switch it off** with `FLUID_COMMAND_CENTER_ENABLED=false`; the apply then prints `command center: run not reported (FLUID_COMMAND_CENTER_ENABLED is off)` when a Command Center is configured. The [environment variables](../advanced/environment-variables.md#command-center) page lists the other settings.

## Federated upstream check

[Federated upstreams](../concepts/federation.md) covers the manifest, the pin and the digest cache.

A `consumes[]` entry that names an `upstreamWorkspace` and an `upstreamDigest` pins a product in another mesh. Both keys need schema 0.7.6 or later, so the contract declares `fluidVersion: "0.7.6"`; under `0.7.5` they are rejected. Before it runs the native apply, `fluid apply` fetches each upstream's live digest and compares it with the pin.

Since 0.16.0 this check **warns and does not abort**. The apply goes on and exits as it would have. This is real output for an entry whose workspace is not declared in `federation/upstreams.yaml`:

```text
apply_consumes_drift: 1 federated consumes[] entry could not be confirmed in sync (1 unknown-workspace). Applying anyway. Details: {"counts_by_kind": {"unknown-workspace": 1}, ...}
  consumes[0] partner-mesh/bronze.sales.raw_orders_v1 [unknown-workspace]: Federated workspace 'partner-mesh' not declared in federation/upstreams.yaml. Add it to the manifest before referencing in consumes[].
```

The `violation_kind` is `drift`, `unreachable`, `unpinned`, `unknown-workspace` or `not-wired`. A pipeline that wants a hard stop greps the log for `apply_consumes_drift`. If the check itself fails, the log carries `federation_gate_error` and the pins were not verified for that apply. Each `git` operation the fetch runs is bounded by `FLUID_FEDERATION_TIMEOUT_SECONDS` (default 30). `--no-verify-federation` skips the check and logs one warning that it was skipped. A pipeline that wants the warning counted reads [the federation check warns](../advanced/operating-in-ci.md#the-federation-check-warns).

The check warns on every engine and in the build modes.

## Packaging modes

::: tip Opt-in, new in `0.13.0`
Only relevant to contracts that declare `fluidVersion: "0.7.6"` or later **and** carry a `packaging` block. A contract without one resolves to the LEGACY sentinel, can never transition, and passes no ownership guard. Changes made since `0.13.0` elsewhere on this page, such as the per-provider state key and the GCP dataset grants in [Notes](#notes), apply to it too.
:::

A `packaging` block declares whether this product **owns** each infrastructure container (`isolated`) or writes into a pre-existing, platform-owned **pool** (`shared`). Full reference: [`fluid generate iac` — Packaging modes](./generate-iac.md#packaging-modes).

Changing a container's mode changes *who owns it*, but OpenTofu only sees a resource that left the configuration and plans a **destroy** — on a shared pool that reaches every other tenant's data. So `apply` diffs the resolved ownership model against `tofu state list` **before** `tofu plan`:

| Transition | Behaviour |
| --- | --- |
| `isolated` → `shared` (owned → referenced) | **Always blocked** — there is no flag. `apply` fails closed and prints copy-pasteable `tofu -chdir=<workdir> state rm <address>` commands. State surgery touches zero bytes of infrastructure; re-run `apply` afterwards. |
| `shared` → `isolated` (referenced → owned) | Requires `--adopt-shared-container`. Without the gate, brownfield adoption would `tofu import` the platform's pool into this product's state with `force_destroy` restored, the exact blast radius the feature exists to close. *(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472))* On Snowflake it also needs `--adopt-tables`. |

```bash
# Blocked — drop the resource from state first, then re-run.
fluid apply runtime/plan.json --yes
# → packaging_transition_blocked: aws_s3_bucket.data (owned → referenced)
# →   tofu -chdir=.fluid/iac/aws/<safe-id> state rm aws_s3_bucket.data

# Taking ownership of a previously-shared container (audited)
fluid apply runtime/plan.json --yes --adopt-shared-container
```

The printed `tofu state rm` commands include `-chdir` pointing at the per-contract working directory (`.fluid/iac/<provider>/<safe-id>/`), so they run against the right state without you having to find it.

Structured `packaging_transition_blocked` / `packaging_adoption_override` events are emitted for CI log scrapers. This guard runs **earlier** than, and is independent of, the data-loss gate — that gate remains the unconditional last line.

## Adopting existing Glue tables (since 0.37.0)

*(since 0.37.0)* On AWS, a Glue table that the contract names, that already exists and that the OpenTofu state does not hold is not taken over unless you ask. Without `--adopt-tables`, `fluid apply` refuses before the plan, names each table, and writes nothing (`table_adoption_requires_flag`). Before 0.37.0 such a table was imported and rewritten to the contract on every apply.

A table forge made for the same product is re-attached as before when its state was lost or is kept nowhere, so an apply that starts from an empty state on every run keeps working. forge's module marks every Glue table it creates with the parameter `managed_by: fluid` and the product id in the parameter `fluid_product_id`, whatever the contract's size. A table made before that is matched by the id in the contract it records (`fluid_contract`, which is dropped for a contract over 50 KB). A table with neither, or with another product's id, needs the flag. S3 buckets, Glue databases, Kinesis streams and the other brownfield resources are adopted as before.

*(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* Snowflake has its own rule for an existing database, schema, table, Iceberg table, task or row access policy, and `--adopt-tables` applies to it: see [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object).

### Take over a table

Plan with the flag, review the plan, then apply it:

```bash
fluid plan contract.fluid.yaml --tofu --adopt-tables --out runtime/plan.json
fluid apply runtime/plan.json --yes
```

Or in one step:

```bash
fluid apply contract.fluid.yaml --adopt-tables --yes
```

`fluid ship --adopt-tables` passes the flag to its apply stage.

What the flag does:

- It finds the tables the contract names that already exist and that the state does not hold, and plans each through an OpenTofu `import` block. The plan shows the import and writes no state before the apply.
- It reads the saved plan back with `tofu show -json` before the data-loss gate. A table that matches is imported unreplaced, and its Lake Formation permissions are kept.
- It prints what the table holds of its own that the contract does not declare: a description, an owner, column comments, a column name's case, the columns of older Iceberg schemas Glue lists. An Iceberg table keeps it, because adoption never updates an Iceberg table in place. The plan is made again with that left alone and must import the table with no change. A Hive table is updated in place.
- It checks the match when the plan is made. A saved plan applies what it planned.
- The run that applies the take-over logs `table_adoption_accepted` at WARNING for the audit trail. A dry run or a refusal does not.
- The saved plan records the adopted tables in `opentofuPlan.adoptedTables`, under `planDigest`, and `fluid apply plan.json` names them.

### What a mismatch looks like

A table that differs from the contract refuses the run with `table_adoption_mismatch`. Nothing is imported or applied. The message names each difference:

- A column that is missing, added, of another type (spacing aside, as the data-loss gate reads types) or in another order.
- A property that differs: location, Iceberg or not, input and output format, SerDe and storage parameters, partition keys, table type or any other storage setting.
- A replace that OpenTofu would plan for the table.

Change the contract to match the table, or change the table, then plan again.

### Limits and errors

| Code | Meaning and fix |
| --- | --- |
| `table_adoption_requires_flag` | An existing table is not managed by forge for this product. Add `--adopt-tables` after checking the table is yours. |
| `table_adoption_mismatch` | The table differs from the contract. See above. |
| `table_adoption_unavailable` | With the flag, a table could not be looked for because there is no AWS account id. Set the account (for example through your AWS credentials) and run again. |
| `plan_adopt_tables_needs_tofu` | `fluid plan --adopt-tables` without `--tofu`. Add `--tofu`. |
| `table_adoption_accepted` | An audit event at WARNING, not an error: the run took the tables over. |

- With the flag, a look-up that fails for any reason except "no such object" stops the run.
- A partitioned Hive table cannot be adopted yet. Its partition trigger is new to the state, so OpenTofu plans its replacement, and the run is refused saying so.

### A table made from a contract over 50 KB

A table made by an earlier release from a contract over 50 KB has no `fluid_contract` parameter and no `fluid_product_id`, so `fluid apply` refuses it with `table_adoption_requires_flag`. If the table is that product's, add the table parameter `fluid_product_id=<product id>` once. Pause the table's writers first. Use `aws glue update-table` with `--version-id` from a fresh `aws glue get-table`, so a concurrent commit fails the update instead of being reverted.

Where the run can pass flags and keeps its state, `--adopt-tables` once also works. Adopting does not write the id, so a run that keeps no state needs the parameter.

## Tables forge only maintains

*(since 0.56.0, [forge-cli #1557](https://github.com/Agenticstiger/forge-cli/pull/1557))* On AWS, a table whose expose names a `runtime` other than `local` in `iceberg.maintenance`, and that no build of the contract writes (a build whose `outputs` name no expose of the contract, none at all or a dbt model, counts as writing it), is looked up and not managed. Its bucket, Glue database and Glue table must exist: a missing table or bucket stops the run with `maintained-table-missing`. A bucket or database that another expose uses stays managed. The first apply after the upgrade takes an existing one out of the state without destroying it. Apply once with the contract unchanged before you remove, rename or move such an expose, and do not go back to an earlier release on that state. Writing Lake Formation settings or a bucket policy for a table that does not carry this product's marker needs `--adopt-tables` (`maintained_table_not_owned`). See [Upgrading](../upgrading.md).

## Live Iceberg tables are not updated in place

A contract change, or drift, that would update a live Iceberg Glue table in place leaves the table as it is. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*

The AWS provider updates a Glue table with a call that carries no version id, after it re-reads the table's metadata location. A commit an Iceberg writer made during the apply could be reverted, and its data dropped from the table. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*

What the run does:

- It makes the plan again with the table's description, owner, retention and storage descriptor left alone. The plan must leave the table with no change. This holds whatever brought the table into the plan: a table the state holds, one a fresh state re-attaches, or one `--adopt-tables` adopts. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- It prints what the contract wanted and how to apply it, and logs `iceberg_table_update_held` at WARNING. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- Hive tables keep their in-place updates. A replace stays with the [data-loss gate](#opentofu-data-loss-gate). *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*

To apply the change, choose one:

- Change the table through its Iceberg catalog, for example `ALTER TABLE ... SET TBLPROPERTIES ('comment' = '...')` or `ALTER TABLE ... ALTER COLUMN ... COMMENT '...'` in Spark. Its commit writes Glue with the version it read. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- Pause the table's writers and run `fluid apply` with `--allow-iceberg-update` once. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*

`--allow-iceberg-update` is accepted on `fluid apply`, `fluid plan --tofu` and `fluid ship`. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*

- The update is audited at WARNING as `iceberg_table_update_accepted`. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- `fluid plan --tofu` records those tables in `opentofuPlan.icebergUpdates`, under `planDigest`, and `fluid apply plan.json` updates only them. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- Under `--no-verify-plan-binding` nothing binds that record to the reviewed plan, so it is ignored and logged at WARNING as `iceberg_table_update_record_ignored`. Only the apply's own `--allow-iceberg-update` lets such an update through. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- Any other in-place update of a live Iceberg table left in a plan is refused with `iceberg_table_update_in_place`. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- `fluid plan --allow-iceberg-update` without `--tofu` is refused with `plan_allow_iceberg_update_needs_tofu`. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- A table whose Iceberg schema changed outside the contract (a column a writer added, or a dropped one Iceberg keeps listing) gets the note on every apply while the two differ. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- A saved plan made before this change that updates a live Iceberg table in place is refused by `fluid apply plan.json`. Make the plan again. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- On AWS, a plan that `tofu show -json` cannot read back is refused when it changes anything in place, even with `--allow-data-loss`. Make the plan again. *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*

## Options

Options marked *native* are read only by the native engine. As of 0.18.1 the OpenTofu engine does not read them: `--project`, `--region`, `--provider-config`, `--config-override` and `--state-file`, the reporting options, and the options that shape a native orchestration plan. For example, `--region us-east-1` on an apply whose binding names `eu-west-1` still emitted a module pinned to `eu-west-1`. The region comes from the contract's bindings.

*(since 0.56.0, [forge-cli #1543](https://github.com/Agenticstiger/forge-cli/pull/1543))* On Google Cloud the project comes from the contract or the environment, no longer from your credentials. Set `GOOGLE_CLOUD_PROJECT` or `binding.location.project` if you relied on them. Where nothing names a project, the OpenTofu module leaves out what a trigger adds, such as a Cloud Scheduler job, and warns.

### General

| Option | Default | Description |
| --- | --- | --- |
| `--env` | none | Apply an environment overlay (dev / staging / prod / …); see [Environments and overlays](../concepts/environments-and-overlays.md) and [per-environment overlays](../recipes/per-environment-overlays.md). A name with no matching overlay warns and uses the base. For a `plan.json` or a bundle the env is recorded in it; see [Plan binding](#plan-binding). |
| `--provider` | from the contract binding | Disambiguate the target when the contract spans several clouds or declares none. A value that contradicts the cloud the contract declares is rejected with `generate_iac_provider_mismatch` (exit 1) before anything is written. It cannot retarget a contract: change the `binding` instead, as in [Switch clouds](../recipes/switch-clouds.md). |
| `--project` *(native)* | from the contract | Override the project / account. |
| `--region` *(native)* | from the contract | Override the region / location. |

### Execution control

| Option | Default | Description |
| --- | --- | --- |
| `--mode` | `amend` | One of `dry-run`, `create-only`, `amend`, `amend-and-build`, `replace`, `replace-and-build`. *(since 0.34.0, [forge-cli #1013](https://github.com/Agenticstiger/forge-cli/pull/1013))* Also `reconcile`: see [Reconcile mode](#reconcile-mode). *(since 0.38.0, [forge-cli #1057](https://github.com/Agenticstiger/forge-cli/pull/1057))* Also `maintain`: see [Maintain mode](#maintain-mode). |
| `--yes` | off | Skip confirmation. |
| `--dry-run` | off | Alias for `--mode dry-run`. |
| `--ensure-opentofu` | off | *(since 0.8.8)* If the `tofu` binary is missing, provision a **pinned, SHA-256-verified** OpenTofu build before a cloud apply, with **no root, gpg, cosign, curl, or unzip needed** (Python stdlib only). Idempotent (a `tofu` already on `PATH` is used as it is). *(since 0.56.0, [forge-cli #1547](https://github.com/Agenticstiger/forge-cli/pull/1547))* The verified archive is kept in `~/.cache/fluid/opentofu/archives` and checked again before each use, so it is downloaded once. It is a no-op for native / `local` applies. Pin via `FLUID_OPENTOFU_VERSION`. `fluid generate ci` bakes this into the generated apply stage so cloud applies work on locked-down / non-root runners. |
| `--timeout TIMEOUT` *(native)* | `120` | Global timeout in minutes. Read when the contract is orchestrated (it carries top-level sections such as `infrastructure` or `terraform`). |
| `--parallel-phases` *(native)* | off | Execute independent phases in parallel. Orchestrated contracts only. |
| `--max-workers MAX_WORKERS` | `4` | Accepted. Nothing in 0.18.1 reads it. |

### Safety and rollback

| Option | Default | Description |
| --- | --- | --- |
| `--rollback-strategy` *(native)* | `phase_complete` | `none`, `immediate`, `phase_complete`, or `full_rollback`. Orchestrated contracts only. |
| `--require-approval` | off | Accepted. Nothing in 0.18.1 reads it. |
| `--backup-state` | off | Accepted. Nothing in 0.18.1 reads it. |
| `--validate-dependencies` | off | Accepted. Nothing in 0.18.1 reads it. |
| `--force-pattern-drift` | off | Override apply-time plugin hooks that detect drift (for example a scaffold-bundle digest mismatch). Use with care: drift normally means the inputs have changed and a fresh generate is needed. |
| `--allow-skipped-builds` | off | Exit 0 from a build-augmented mode even when every build was skipped (missing dbt project or driver script). Without this the apply exits 1, because DDL-only success on an empty table is a broken deployment reported green. *(since 0.58.0)* In a contract of the FLUID 0.8.0 preview one build that names nothing to run, and that no other tool runs, is enough for exit 1, also when other builds ran; this option passes it. *(since 0.59.0)* A build that waits for one that was not run also makes the apply exit 1, even when other builds ran; with this option it runs instead. See [Builds that wait for other builds](#builds-that-wait-for-other-builds). |
| `--warehouse NAME` | none | *(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* Run the Snowflake builds of a build-augmented mode on `NAME`. See [The `--warehouse` flag](./compute.md#the-warehouse-flag). |
| `--adopt-tables` | off | *(since 0.37.0)* Take over existing Glue tables that match the contract. Without it, an existing table forge did not make for this product is refused. See [Adopting existing Glue tables](#adopting-existing-glue-tables-since-0-37-0). *(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* On Snowflake it takes over existing objects the contract names that are not marked for the product: see [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object). |

### Reporting

These write the native engine's execution report. The OpenTofu engine does not write one: its record is the `tofu` output in your log and the [Command Center run](#reporting-to-the-command-center-since-0-17-0).

| Option | Default | Description |
| --- | --- | --- |
| `--report` *(native)* | `runtime/apply_report.html` | Output path for the execution report. |
| `--report-format` *(native)* | `html` | `html`, `json` or `markdown`. It decides the format whatever the file extension is: `--report runtime/apply-report.json` alone still writes HTML. |
| `--metrics-export` *(native)* | `none` | `none`, `prometheus`, `datadog` or `cloudwatch`. Orchestrated contracts only. |
| `--notify` *(native)* | none | Notification destinations, such as `slack:<channel>` or `email:<address>`. Orchestrated contracts only. |

### Build execution

| Option | Default | Description |
| --- | --- | --- |
| `--build-id BUILD_ID` | none | Filter build execution to a specific build by ID from the contract's `builds[]`. Needs `--mode amend-and-build` or `--mode replace-and-build`; any other mode is refused with `apply_build_id_requires_build_mode`. When unset and the mode requires builds, every build runs. *(since 0.27.0, [forge-cli #808](https://github.com/Agenticstiger/forge-cli/pull/808))* An id that matches none of the contract's builds is refused with `apply_build_id_not_found` before anything is applied; see [Build ids](#build-ids). |
| `--delay DELAY` | `2` | Seconds between build iterations. |
| `--fail-fast` | off | Stop on first failure. |
| `--no-output` | off | Suppress build script output. |

`--build` was retired when the mode matrix replaced it. Passing it prints the migration instruction (`--mode amend-and-build`, with `--build-id` to pick one build) and exits with a usage error.

### Debugging and advanced

| Option | Default | Description |
| --- | --- | --- |
| `--verbose` | off | Detailed progress output. |
| `--debug` | off | Full logging, and the traceback of an unexpected error. |
| `--profile` | off | Performance profiling. |
| `--keep-temp-files` | off | Accepted. Nothing in 0.18.1 reads it. |
| `--workspace-dir` | `.` | Workspace directory. On the OpenTofu engine it is the parent of `.fluid/iac/`, so it decides where local state lives. |
| `--state-file STATE_FILE` *(native)* | `runtime/apply_state.json` | Custom state file location for orchestrated applies. |
| `--config-override` *(native)* | none | Override contract config with JSON. |
| `--provider-config` *(native)* | none | Path to provider-specific configuration. |
| `--state-backend` | `$FLUID_STATE_BACKEND`, else local | OpenTofu remote state, `s3://<bucket>/<key>` or `gcs://<bucket>/<prefix>`. `""` forces local state. See [Remote state](#remote-state). |

## Errors you can hit

Each failure prints the typed event name and an `[ERR_<EVENT>]` slug, and exits 1 unless noted. *(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* An apply that Ctrl-C stops exits `130`.

| Event | Raised when |
| --- | --- |
| `apply_plan_digest_plan_tamper`, `apply_plan_digest_bundle_mismatch`, `apply_plan_digest_bundle_missing` | A saved plan fails its digest checks. See [Plan binding](#plan-binding). |
| `apply_plan_digest_packet_mismatch`, `apply_plan_digest_packet_missing` | *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* The bundle file has other bytes than the plan was made from, or the plan records none. See [The packet](#the-packet). |
| `apply_plan_mode_mismatch` | `--mode` differs from the mode the plan was made for. |
| `apply_contract_invalid` | *(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714))* The contract, or the contract a `plan.json` embeds, is not valid against its schema. Raised on both engines and in every mode. See [Contract validation](#contract-validation). |
| `contract_version_unsupported` | *(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714))* The contract's `fluidVersion` is below 0.7. Raised on both engines and in every mode. |
| `apply_plan_missing_contract` | *(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714))* A `plan.json` embeds no contract. Re-run `fluid plan` and apply the new plan. |
| `apply_env_differs_from_plan` | *(since 0.45.0)* `--env` differs from the environment the plan names. Apply with the planned `--env`, or plan again with the one meant. |
| `bundle_env_mismatch` | `--env` differs from the env a bundle was built for. |
| `apply_build_id_requires_build_mode` | `--build-id` with a mode that runs no build. |
| `apply_build_identifier_invalid` | *(since 0.27.0, [forge-cli #803](https://github.com/Agenticstiger/forge-cli/pull/803))* A build mode, and an `id` or `builds[].id` the build phase cannot use. Nothing is applied. See [Build ids](#build-ids). |
| `apply_build_id_not_found` | *(since 0.27.0, [forge-cli #808](https://github.com/Agenticstiger/forge-cli/pull/808))* A build mode, and a `--build-id` that matches no `builds[].id`. The error lists the ids the contract has. Nothing is applied. See [Build ids](#build-ids). |
| `apply_databricks_sdk_missing` | *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* A build mode without `--dry-run`, a selected dbt build that runs as a Databricks job and is not continuous, and no `databricks-sdk`. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* Or a selected build with `engine: lakeflow`, continuous or not. Nothing is applied. Install `data-product-forge[databricks]`, or apply with `--mode amend`. See [Running the job from `fluid apply`](../providers/databricks.md#running-the-job-from-fluid-apply). |
| `apply_mode_data_loss_blocked` | `replace` or `replace-and-build` without `--allow-data-loss`. |
| `opentofu_policy_removal_gate` | *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* A Snowflake plan takes a row access or masking policy off a table and `--allow-policy-removal` is not set. See [Snowflake policy removal gate](#snowflake-policy-removal-gate). |
| `opentofu_data_loss_gate` | An OpenTofu plan destroys a resource and `--allow-data-loss` is not set. *(since 0.27.0, [forge-cli #793](https://github.com/Agenticstiger/forge-cli/pull/793))* Also a plan that changes the column types of a Glue table in place. *(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476))* Also a change of a Glue table's Athena partition projection that can hide rows. |
| `table_parameters_not_kept` | *(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476))* The plan would remove parameters of a partitioned Glue table that the contract does not write, and the plan made again would remove them too, or could not be read back. Nothing is applied. Run the command again. See [Partitioned Glue tables](../providers/aws.md#partitioned-glue-tables). |
| `apply_governance_after_build_refused` | *(since 0.50.2, [forge-cli #1323](https://github.com/Agenticstiger/forge-cli/pull/1323))* The second apply after a dbt build into a governed BigQuery table would replace the table, so the data-loss gate refused it and the table stays without its policies. `--allow-data-loss` does not apply. Make the dbt model build the contract's schema. See [Governance after a dbt build](../providers/gcp.md#governance-after-a-dbt-build). |
| `opentofu_plan_failed` | `tofu plan` failed. *(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))* A plan that failed on a held state lock suggests `tofu force-unlock <id>`. *(since 0.53.0)* On Snowflake, a `kind` of `snowflake-role-missing`, `snowflake-region` or `snowflake-column-guard` says which check stopped the plan: see [Snowflake plan checks](#snowflake-plan-checks). |
| `opentofu_apply_failed` | `tofu apply` failed. See [A failed OpenTofu apply](#a-failed-opentofu-apply). |
| `table_adoption_requires_flag`, `table_adoption_mismatch`, `table_adoption_unavailable` | *(since 0.37.0)* An existing Glue table is not taken over without `--adopt-tables`, differs from the contract, or cannot be looked for. *(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* On Snowflake, the first is raised for an existing object that is not marked for the product, and the second when the plan would replace one that the run asked to take over: see [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object). See [Adopting existing Glue tables](#adopting-existing-glue-tables-since-0-37-0). |
| `iceberg_table_update_in_place` | A live Iceberg table would be updated in place. See [Live Iceberg tables are not updated in place](#live-iceberg-tables-are-not-updated-in-place). *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))* |
| `opentofu_trashed_not_dropped` | *(since 0.45.0)* A trashed Databricks owner alert could not be removed from the state. Run again with a role that may write the state, or run the printed `tofu state rm` command. See [A trashed Databricks alert](#a-trashed-databricks-alert). |
| `opentofu_region_moved` | State holds the contract's resources in another region than its bindings name. |
| `same_object_destroyed` | *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* The plan can destroy a Lake Formation grant, tag association or filter at one address while another declares it, or does not show which address it belongs to. Nothing is applied. See [Lake Formation resources with a new address](#lake-formation-resources-with-a-new-address). |
| `packaging_transition_blocked` | A container's ownership flips under existing state. See [Packaging modes](#packaging-modes). |
| `iceberg_catalog_move_blocked` | *(since 0.20.0, [forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707))* State holds Glue resources an earlier release created for an AWS Iceberg table that now lives in another catalog. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* Or it holds the Snowflake EXTERNAL VOLUME an earlier release created for a Snowflake Iceberg table in an external catalog. See [Iceberg catalog-move guard](#iceberg-catalog-move-guard). |
| `opentofu_dataset_access_unreconciled` | State holds a BigQuery dataset an older forge-cli applied with an authoritative access list that holds no owner entry. Give the dataset an owner entry (`bq update` or the console), or keep one of those grantees in `accessPolicy` for one apply. *(since 0.50.0, [forge-cli #1299](https://github.com/Agenticstiger/forge-cli/pull/1299))* An OWNER entry is never revoked, so a dataset that has one no longer stops here: the apply revokes its reader and writer entries and names the stale owner entries it kept. See [First apply after upgrading from 0.16.x or earlier](../providers/gcp.md#first-apply-after-upgrading-from-0-16-x-or-earlier). |
| `apply_state_backend_invalid`, `state_shared_with_another_provider`, `state_migration_*` | See [Remote state](#remote-state). |
| `apply_state_env_invalid`, `apply_state_env_unreadable`, `state_env_owner_unknown`, `state_env_owner_taken`, `state_env_workspace_unmoved`, `apply_state_owner_without_env`, `apply_state_owner_with_saved_plan` | *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* See [One state per environment](../concepts/state.md#one-state-per-environment) and [State kept without an environment](../concepts/state.md#state-kept-without-an-environment). |
| `state_env_shared_undeclared`, `state_env_shared_unchecked` | *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* The shared state at `fluid/terraform.tfstate` (a GCS bucket's root) holds resources this contract does not declare for the environment, or a plan of this contract against it could not be run, so nothing was copied. See [The shared key](../concepts/state.md#the-shared-key). |
| `state_of_another_contract`, `state_removes_another_contract`, `state_of_another_environment` | *(since 0.55.0, [forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))* The state, or the local folder, is used by another contract or by another spelling of the environment. See [Two contracts, one state location](../concepts/state.md#two-contracts-one-state-location). |
| `generate_iac_provider_mismatch` | `--provider` contradicts the contract's binding. |
| `local_masking_unapplied` | *(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* On the local provider, a masked column whose written values do not have its strategy's shape, an expose with masking that writes a column its schema does not declare, or a `scale`, `shift`, `permute` or `k_anonymity` rule. Nothing is put in place and every target stays as it was. See [Masked columns the local apply writes](../providers/local.md#masked-columns-the-local-apply-writes). |
| `apply_mixed_providers` | *(since 0.56.0)* A cloud expose beside a local one, in a mode that runs no build. See [More contracts that apply refuses](#more-contracts-that-apply-refuses). |
| `apply_compute_refused` | *(since 0.56.0)* The warehouse of a Snowflake build cannot be told. See [Which warehouse a build runs on](./compute.md#which-warehouse-a-build-runs-on). |
| `local_target_exists` | *(since 0.56.0)* `--mode create-only` on `local`, and a target file exists. |
| `maintained_table_not_owned` | *(since 0.56.0)* Governance on a maintained table of another owner without `--adopt-tables`. See [Tables forge only maintains](#tables-forge-only-maintains). |
| `table_layout_not_kept` | *(since 0.56.0)* After a lost state, the plan does not show that a partitioned Glue table is kept. |
| `output_path_leads_outside` | *(since 0.56.0)* A state file or data directory in the project is a link that leads outside it. |
| `unsupported_binding` | The OpenTofu module cannot provision part of the contract as declared, and refuses it rather than drop it; the `kind:` line says which part. *(since 0.20.0, [forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715))* Kind `mwaa-environment-not-emitted`: an `aws` contract with `orchestration.engine: airflow` and an `orchestration.schedule` asks for an MWAA environment, which the module cannot create. See [Scheduling on AWS](../providers/aws.md#scheduling-on-aws). *(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* Kinds `aws-governance-unmapped` and `gcp-governance-unmapped`: an expose declares `policy.privacy.rowLevelPolicy`, which no AWS or GCP emitter reads; write the rule as `policy.authz.rowFilters`. *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* Kind `aws-op-missing-fields`: a planned AWS operation lacks a field it needs, and the error names the operation and the fields. |
| `opentofu_engine_no_tofu` | The OpenTofu engine needs `tofu` and it is not on `PATH`. Install it, or pass `--ensure-opentofu`. |

### A failed OpenTofu apply

*(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))*

The runner calls `tofu` with `-json`, so every diagnostic arrives as one JSON line. Through 0.26.0 a failed apply printed the last 800 characters of that stream, a run of `{"@level": ...}` objects and no way forward. It now reads the first error diagnostic and prints what failed and where:

```text
❌ opentofu_apply_failed  [ERR_OPENTOFU_APPLY_FAILED]
  error: <summary> (<resource address>)
  resource: <resource address>
  detail: <the provider's explanation>

💡 Suggestions:
  • OpenTofu records state as it goes, so resources created before the failure are normally tracked
  • Fix the cause named above, then re-run 'fluid apply' to continue
  • Re-run with --debug to see the raw tofu output
  • To see what exists, run 'tofu state list' in <the contract's OpenTofu workdir>
```

- `detail` is the provider's own text, cut at 800 characters. `more_errors: <n>` follows when the run printed further error diagnostics.
- Output with no diagnostic (a crash, a timeout) falls back to the text from its first `Error:` on, cut at 800 characters, or to `tofu apply exited <exit code>` when there is none.
- Fixing the cause and re-running `fluid apply` normally continues where it stopped, because the resources created before the failure are already in state. `tofu state list` in the workdir (`.fluid/iac/<provider>/<safe-id>/`, or its `<env>/` subdirectory for an [environment's state](../concepts/state.md#one-state-per-environment)) shows which.
- A state-lock error adds a suggestion to wait for the other run or run `tofu force-unlock <id>`; see [Locking](../concepts/state.md#locking). A plan that fails on a held lock gets the same suggestion.
- *(since 0.54.0, [forge-cli #1452](https://github.com/Agenticstiger/forge-cli/pull/1452))* A Snowflake object that already exists, of a type forge does not adopt (a stream, masking policy, procedure, function, warehouse, external volume, AWS Glue catalog integration or column masking policy application), adds a suggestion that names the object (or its resource address when the provider's text does not name it), says why forge leaves its type alone and gives the way on. It comes ahead of the `tofu state list` suggestion, and forge changes nothing itself. See [When an object already exists](../providers/snowflake.md#when-an-object-already-exists).
- *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* A Snowflake failure on several objects gets a suggestion for each of them, in the order of the errors, and an exact duplicate is given once. The failure itself shows what it showed: the first error, with its detail cut at 800 characters, and `more_errors` for the others. Besides an object forge does not adopt, a suggestion can answer a Time Travel retention that Snowflake refused (`001008`, with the way to a permanent table), an object that exists but that the role `fluid apply` runs as cannot see (`003041`, and for a table how to find the role that owns it) and a data metric function step that failed. An error that none of them knows gets none. See [Transient tables](../providers/snowflake.md#transient-tables) and [When a step fails](../providers/snowflake.md#when-a-step-fails).
- *(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))* A policy that a table or a view still uses and that the plan would replace (`003531`) adds one that says to declare the existing signature in the contract. A task or a row access policy that already exists, in a database and a schema the product creates, is imported before the apply and does not fail it. *(since 0.54.0, [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* One that is not marked for the product is refused unless the run passes `--adopt-tables`. See [A task or a row access policy that already exists](../providers/snowflake.md#a-task-or-a-row-access-policy-that-already-exists) and [When an object already exists](../providers/snowflake.md#when-an-object-already-exists).
- The raw output tail goes to the log under `--debug`.

Everything a CLI error prints, its context values and its suggestions, now goes through the redactor the logs use. A provider message that carries an access key id, a bearer token or a URL password is masked, and control characters are spelled out.

### Stopping a run

*(since 0.56.0, [forge-cli #1547](https://github.com/Agenticstiger/forge-cli/pull/1547))* On a timeout, on Ctrl-C, and on SIGTERM or SIGHUP, forge interrupts OpenTofu, waits up to 30 seconds for it to release its state lock, and then ends what is left of it and of its providers. Give a container or a pod at least that long between SIGTERM and SIGKILL. OpenTofu runs without the terminal, so sign in before the command. On Windows this is as before.

## Notes

- The recommended sequence is `bundle → validate → plan → apply`.
- For local-first onboarding, `fluid apply contract.fluid.yaml --yes` is the shortest path after a quickstart scaffold — default `--mode amend` is safe.
- *(since 0.56.0, [forge-cli #1531](https://github.com/Agenticstiger/forge-cli/pull/1531))* `fluid rollback` restores a snapshot that an earlier release recorded in `.fluid/rollback-state.json`. No apply takes a snapshot today.
- For Iceberg exposes, `apply` provisions the prerequisites dbt refuses to create — the Snowflake `EXTERNAL VOLUME` and AWS Glue `CATALOG INTEGRATION` *(since 0.13.1)*, and the GCS warehouse bucket on GCP *(since 0.14.0)*. Names are derived by the same deterministic helper that `fluid generate` uses for dbt's `catalogs.yml`, so the objects apply creates are exactly the ones dbt references. See the [Snowflake](../providers/snowflake.md) and [GCP](../providers/gcp.md) provider pages.
- *(since 0.14.0)* [Apply hooks](#extension-point-apply-hooks) run on the OpenTofu path too, so `--env` plumbing reaches Snowflake / AWS / GCP cloud applies. Previously hooks ran only on the native apply path.
- *(since 0.17.0)* On GCP, dataset grants are separate `google_bigquery_dataset_iam_member` resources. The first apply on a dataset an older forge-cli created sets the dataset's access list once, to the list less the entries no grant of the contract covers, and prints what it revoked. `fluid diff` shows the same change first. See [GCP](../providers/gcp.md).

## Extension point: apply hooks

As of `0.8.3`, `fluid apply` runs any **apply hook** plugins registered via Python entry-points before invoking the providers. Use apply hooks to enforce runtime invariants that can't be checked at validate time — required env vars, image signatures, bundle-digest drift, business-hours gating, anything that depends on the deploy environment rather than the contract content.

A hook that appends an error aborts the apply with exit code 1. Pass `--force-pattern-drift` to downgrade all hook errors to WARNINGs (audit-logged) and let the apply proceed.

- Author a hook: [SDK & Plugins → Apply hook journey](/forge_docs/sdk-and-plugins/journeys/apply-hook.html)
- Reference: [Entry points → `fluid_build.apply_hooks`](/forge_docs/sdk-and-plugins/reference/entry-points.html)
- Example: [`prod-key-guard`](/forge_docs/sdk-and-plugins/examples/apply-hook-prod-key-guard.html)
