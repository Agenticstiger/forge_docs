---
title: Upgrading
description: How to upgrade and pin data-product-forge, the checklist for each step from 0.15.x to 0.60.0, and what moving the local engine from DuckDB 1.x to 2.x changes, including what breaks, what to do, and how to check it.
---

# Upgrading

This page is the checklist for moving a project to a newer CLI. Each release's notes say why
something changed; this page says what you do about it, in order.

## Upgrade and pin the CLI

```bash
pip install --upgrade "data-product-forge[local]"
fluid version
```

```console
$ fluid version
╭─────────────────────────── 📦 Version Information ───────────────────────────╮
│ FLUID CLI                                                                    │
│ Version: 0.60.0                                                              │
│ API: v1                                                                      │
│                                                                              │
│ Supported Specifications:                                                    │
│ • FLUID 0.7.1, 0.7.2, 0.7.3, 0.7.4, 0.7.5, 0.7.6, 0.7.7, 0.8.0-preview.1     │
│ (preview)                                                                    │
│ • Default: 0.7.7                                                             │
│ • Latest (stable): 0.7.7                                                     │
╰──────────────────────────────────────────────────────────────────────────────╯
...
```

Install the extras your targets need: `local` (DuckDB and pandas), `aws`, `gcp`, `snowflake` and
`databricks` (`fluid apply` on Databricks needs it for metric views and dbt job runs since
`0.30.0`). For AI forge, MCP and lineage (`litellm`, `mcp`, `lineage`, `standard`) see
[Changes in 0.28.0](#changes-in-0-28-0).
Since `0.18.0` the `local` extra requires `duckdb>=1.5.0`, and the engine refuses an older
DuckDB.

**Pin an exact version in CI and production:**

```bash
pip install "data-product-forge[local]==0.60.0"
```

A range such as `>=0.16,<0.17` is not safe for CLI behaviour. Patch releases have changed
results on purpose: `0.16.3` moved relative outputs and made `verify --strict` fail where it
had passed. The SemVer promise covers the `fluid_build.api` Python package only (see
[API Stability](./advanced/api-stability.md)). Upgrade by changing the pin and working
through the checklist below.

**A generated pipeline pins its own version.** A Jenkinsfile written by
`fluid generate ci` installs the version that generated it, through its
`FLUID_PACKAGE_SPEC` parameter:

```console
$ fluid generate ci contract.fluid.yaml --system jenkins
...
  |- FLUID_PACKAGE_SPEC default: data-product-forge[local]==0.60.0
```

Upgrading the CLI on your machine does not upgrade that pipeline. Regenerate it, or set
`FLUID_PACKAGE_SPEC` when you start a build.

## Contracts do not need a new `fluidVersion`

Upgrading the CLI does not change the schema your contracts declare. `0.60.0` reads
`fluidVersion` `0.7.1` to `0.7.7`, and `0.8.0-preview.1` as a preview (the list `fluid version`
prints). `0.7.7` is stable and the default since `0.59.0`: the contracts forge-cli
writes declare it. `0.7.6` was the default from `0.26.0` to `0.58.0`. A contract that declares
`0.7.5` or `0.7.6` still validates as that version.

Some fields need `0.7.6` or later: `lifecycle.expire`, `binding.encryption`,
`binding.principals`, `binding.governance.lakeFormation.bucketPolicy`, and
`consumes[].upstreamWorkspace` / `upstreamDigest` among them; the
[0.7.7 field reference](./reference/contract-0.7.7.md) lists every field, and
[Federated upstreams](./concepts/federation.md) covers the last two. Before you move a
contract to `0.7.6` or later, give each entry of an overlay's `builds`, `exposes` and `consumes` an
`id` (see [Changes in 0.25.0 and 0.26.0](#changes-in-0-25-0-and-0-26-0)).

*(since 0.57.0)* A `fluidVersion` of 0.7 or later that your CLI does not know stops every command
that would act on the contract. See [Changes in 0.57.0](#changes-in-0-57-0).

*(since 0.58.0)* The CLI also reads the preview `fluidVersion: "0.8.0-preview.1"`. It can still
change, so it is not for production: see [Try FLUID 0.8.0](./try-fluid-0.8.0.md).

## A safe order for any upgrade

1. Upgrade the CLI in a branch, and run `fluid version`.
2. Validate every contract, once per overlay you deploy:

   ```bash
   fluid validate contract.fluid.yaml --env aws
   ```

3. Preview each cloud apply without applying. A dry run runs the pre-plan checks this page
   refers to (state key, shared state, region, GCP grants), then plans:

   ```bash
   fluid apply contract.fluid.yaml --env aws --dry-run
   ```

   It ends with `dry-run: plan only — not applying.` and writes no state.
4. Regenerate committed pipelines, and review the diff:

   ```bash
   fluid generate ci contract.fluid.yaml --system jenkins
   ```

5. Work through the section for each version you cross. The table below says which ones.

Find the row for the version you run now, and read it and every row after it, up to the version
you move to. The last two rows are topic sections that cut across versions: read them as well
when they apply.

| You run | Read |
|---|---|
| `0.15.x` | [From 0.15.x to 0.16](#from-0-15-x-to-0-16) |
| `0.16.x` | [From 0.16 to 0.17](#from-0-16-to-0-17) |
| `0.17.x` | [From 0.17 to 0.18.2](#from-0-17-to-0-18-2) |
| `0.18.x` | [Changes in 0.19.0](#changes-in-0-19-0). On `0.18.0` or `0.18.1`, also the `fluid diff` row of [From 0.17 to 0.18.2](#from-0-17-to-0-18-2) |
| `0.19.x` | [Changes in 0.20.0](#changes-in-0-20-0), which fixes six security advisories |
| `0.20.x` | [Changes in 0.21.0](#changes-in-0-21-0) |
| `0.21.x` | [Changes in 0.22.0](#changes-in-0-22-0) |
| `0.22.x` | [Changes in 0.23.0](#changes-in-0-23-0) |
| `0.23.x` | [Changes in 0.24.0](#changes-in-0-24-0) |
| `0.24.x`, `0.25.x` | [Changes in 0.25.0 and 0.26.0](#changes-in-0-25-0-and-0-26-0) |
| `0.26.x` | [Changes in 0.27.0](#changes-in-0-27-0) and [Extras in 0.27.0](#extras-in-0-27-0) |
| `0.27.x` | [Changes in 0.28.0](#changes-in-0-28-0) |
| `0.28.x` | [Changes in 0.29.0](#changes-in-0-29-0) |
| `0.29.x` | [Changes in 0.30.0](#changes-in-0-30-0) |
| `0.30.0` | [Changes in 0.30.1](#changes-in-0-30-1) and [Changes in 0.31.0](#changes-in-0-31-0) |
| `0.30.1` | [Changes in 0.31.0](#changes-in-0-31-0) |
| `0.31.x` | [Changes in 0.32.0](#changes-in-0-32-0) |
| `0.32.x` | [Changes in 0.33.0](#changes-in-0-33-0) |
| `0.33.x` | [Changes in 0.34.0](#changes-in-0-34-0) |
| `0.34.x` | [Changes in 0.35.0](#changes-in-0-35-0) |
| `0.35.x` | [Changes in 0.36.0](#changes-in-0-36-0) |
| `0.36.x` | [Changes in 0.37.0](#changes-in-0-37-0) |
| `0.37.x` | [Changes in 0.38.0](#changes-in-0-38-0) |
| `0.38.x` | [Changes in 0.39.0](#changes-in-0-39-0) |
| `0.39.x` | [Changes in 0.40.0](#changes-in-0-40-0) |
| `0.40.0` | [Changes in 0.40.1](#changes-in-0-40-1) and [Changes in 0.41.0](#changes-in-0-41-0) |
| `0.40.1` | [Changes in 0.41.0](#changes-in-0-41-0) |
| `0.41.0` | [Changes in 0.42.0](#changes-in-0-42-0) |
| `0.42.0` | [Changes in 0.43.0](#changes-in-0-43-0) |
| `0.43.0` | [Changes in 0.43.1](#changes-in-0-43-1), which fixes a security advisory, and [Changes in 0.44.0](#changes-in-0-44-0) |
| `0.43.1` | [Changes in 0.44.0](#changes-in-0-44-0) |
| `0.44.x` | [Changes in 0.45.0](#changes-in-0-45-0) |
| `0.45.x` | [Changes in 0.46.0](#changes-in-0-46-0) |
| `0.46.x` | [Changes in 0.47.0](#changes-in-0-47-0) |
| `0.47.x` | [Changes in 0.48.0](#changes-in-0-48-0) |
| `0.48.x` | [Changes in 0.49.0](#changes-in-0-49-0) |
| `0.49.x` | [Changes in 0.50.0](#changes-in-0-50-0) and [Changes in 0.50.1](#changes-in-0-50-1) |
| `0.50.0` | [Changes in 0.50.1](#changes-in-0-50-1) |
| `0.50.1` | [Changes in 0.50.2](#changes-in-0-50-2) |
| `0.50.2` | [Changes in 0.50.3](#changes-in-0-50-3) |
| `0.50.3` | [Changes in 0.51.0](#changes-in-0-51-0) |
| `0.51.x` | [Changes in 0.52.0](#changes-in-0-52-0) |
| `0.52.x` | [Changes in 0.53.0](#changes-in-0-53-0) |
| `0.53.x` | [Changes in 0.54.0](#changes-in-0-54-0) |
| `0.54.x` | [Changes in 0.55.0](#changes-in-0-55-0) |
| `0.55.x` | [Changes in 0.56.0](#changes-in-0-56-0) |
| `0.56.x` | [Changes in 0.57.0](#changes-in-0-57-0) |
| `0.57.x` | [Changes in 0.58.0](#changes-in-0-58-0) |
| `0.58.x` | [Changes in 0.59.0](#changes-in-0-59-0) |
| `0.59.x` | [Changes in 0.60.0](#changes-in-0-60-0) |
| Anything before `0.24.0`, if you read forge's ODCS or ODPS output | [Read this first if you consume the exported artifacts](#read-this-first-if-you-consume-the-exported-artifacts) (`0.23.0` and `0.24.0`) |
| Anything before `0.23.0`, and any DuckDB upgrade | [DuckDB 1.x to 2.x](#duckdb-1-x-to-2-x) (`0.22.0` and `0.23.0`) |

## Read this first if you consume the exported artifacts

::: warning New in `0.23.0` and `0.24.0`
Exported ODCS and ODPS documents change shape. Every change below corrects output that was
wrong, but the old values may be baked into whatever reads them, so this is the section to read
before you upgrade rather than after. The work is
[forge-cli #753](https://github.com/Agenticstiger/forge-cli/pull/753) (`0.23.0`) and
[forge-cli #756](https://github.com/Agenticstiger/forge-cli/pull/756) (`0.24.0`).

Nothing here changes a FLUID contract. If you do not consume `fluid generate standard`,
`fluid odcs export`, `fluid odps export` or `fluid generate artifacts` output, skip it.
:::

| Change | What to do | How to check |
|---|---|---|
| A Kafka column's ODCS `physicalType` is an Avro type name. **`bigint` now exports as `long`, where it exported `integer`** | Re-derive and re-register any Avro schema built from a forge ODCS export of a Kafka topic with a 64-bit column | Export the contract and read `physicalType` on that column |
| A **per-port** ODCS contract's `name` is the port's, not the product's; the product name moves to a `fluidProductName` custom property | Re-key anything that keys files, registry subjects or display names on the contract `name`; read the product from `fluidProductName` | Export a product with more than one expose: the two documents no longer share a `name` |
| ODPS `inputPorts[].contractId` is `<productId>.<exposeId>`, not the bare upstream product id | Point any resolver that looks an input port up by that id at the port-scoped form | Export a contract with a `consumes[]` entry and read `inputPorts[].contractId` |
| A Kafka server's ODCS `format` becomes a message format **once the contract declares `binding.serialization`** | Nothing, until you adopt that field | A contract without it exports the same bytes as before |
| Derived quality rules carry an `id`, and rules declared in `dq.rules` are exported as ODCS quality | Nothing. A DQ engine that labels results by rule id stops refusing the document | `quality[].id` is present on every rule the exporter mints |
| `fluid odps import` refuses to write a contract that does not validate, and its pass-through bucket moved from `metadata.odps_passthrough` to the root `extensions.odps` | Read the bucket at its new address. Pass `--lenient` if you need the old write-anyway behaviour | An import that used to print a success tick and write an invalid file now fails and writes nothing |
| **Breaking.** Two exposes resolving to one contract id fail `fluid validate` and every export | Give each expose its own `exposes[].contract.id`, or rename the expose whose id is derived | `fluid validate` names both exposes and the shared id |
| `0.24.0`: an ODPS export of a contract with `consumes[]` gains `outputPorts[].inputContracts`, and an input port's `version` may differ from `1.0.0` where the contract states a version range ([forge-cli #756](https://github.com/Agenticstiger/forge-cli/pull/756)) | Update a consumer that compares exported documents byte for byte, or one that expects `1.0.0` on every input port | Export a contract with a `consumes[]` entry that has a `versionConstraint`: the input port's `version` is the lowest version the range accepts, and `outputPorts[].inputContracts` lists the upstream |
| `0.24.0`: an ODCS `sql` quality rule derived from `exposes[].contract.quality[].expression` is a counting query (`SELECT COUNT(*) FROM ${table} WHERE (<expression>) IS NOT TRUE`) with `mustBe: 0`, not the bare expression with `mustBe: true`; its `description` changes with it ([forge-cli #756](https://github.com/Agenticstiger/forge-cli/pull/756)) | Update a DQ configuration or test that pins the old `query` string or the boolean `mustBe`. An expression already written as a `SELECT` or `WITH` query is unchanged | Export the contract and read `query` and `mustBe` on the rule |

### The Kafka `physicalType` change is the urgent one

This was silent data corruption, not a cosmetic fix. Kafka had no physical-type table, so
`fluid_to_physical` fell back to the ODCS *logicalType* — and ODCS's own schema defaults an
unqualified `integer` to `i32`. A tool deriving an Avro schema from the exported contract
therefore read 32 bits for a column a producer such as Flink `BIGINT` writes as 64. The
registered schema and the data disagreed, and nothing signalled it.

The physical type is now the Avro type name, from a table measured against the Avro 1.12
specification and against datacontract-cli's own ODCS→Avro exporter. The integer family is
split by width, because Avro has no 8- or 16-bit integer: `int`, `integer`, `int2`, `int4` and
`serial` are `int`, while `bigint`, `long`, `int8`, `int64`, `longint` and `bigserial` are
`long`. `decimal` carries its precision and scale in `customProperties`.

If you build Avro schemas from these exports, treat every 64-bit column as having been wrong
and re-register.

### The per-port ODCS name

A per-port export — `fluid generate standard --format odcs`, and the per-expose documents
`fluid generate artifacts` writes — used to name every document after the **product**, so a
product with two exposes published two contracts both called "Orders Product". The `id` was
already per-port; the `name` was not, so a tool that keys files, registry subjects or display
names on the name could not tell them apart.

The name is now the port's `title`, falling back to its `exposeId`, and the product's name is
in a `fluidProductName` custom property.

There is deliberately **no** special case for a single-port product: making the exported name
depend on how many siblings a port has would change that name the day a second port is added.
So a single-expose product's exported name changes too, whenever its port's title (or
`exposeId`) differs from the product's name. The ODCS `id` is unchanged in every case, and a
whole-contract export is untouched.

### Input ports, and the version constraint that used to be dropped

`inputPorts[].contractId` carried the bare upstream *product* id, which is not the id anything
publishes: an output port is published under `<productId>.<exposeId>`. It is now that
port-scoped form — or the upstream's own id when the contract names one in the new
`consumes[].contractId`.

A `consumes[].versionConstraint` was dropped outright, because ODCS's input-port object has no
field for it. It now rides in a `fluidVersionConstraint` custom property.

### The Kafka server `format`

A Kafka binding declares `format: kafka_topic`, which says nothing about whether the values on
the topic are Avro or JSON — the one thing a consumer has to know to read it at all. With the
new `binding.serialization.value`, the exported ODCS server `format` is the message format ODCS
means by that field: `avro`, `json`, `protobuf` or `xml`, with `avro-confluent` and
`json-confluent` collapsing onto the wire format they carry. Whether a schema registry is
involved is not lost — `binding.serialization` rides along verbatim in the `fluidExtras`
custom property, unless `ODCS_FLUID_EXTRAS=false` opts out of that blob.

**A contract that has not adopted the field exports exactly as before.** The exporter will not
guess a wire format from a contract that never stated one: `binding.format` passes through as
it always has, and where a contract sets neither, the pre-existing `json` default still
applies. So this changes a Kafka export only once the contract says what its messages are.

### Quality rules

Rules the exporter derives from `required`, the primary-key tag and `validationRules` now carry
an `id`. The ids are derived rather than counted, so two renders of one contract produce the
same ids and an export is not a spurious diff. That matters twice: a DQ engine that labels its
results by rule id refuses a whole contract whose rules have none, and DataHub's ODCS ingestion
seeds its assertion URNs from `quality.id`, so a stable id is what keeps an assertion's
identity across a rename or a reorder.

Rules an author declared in `dq.rules` used to be parked in the `fluidExtras` custom property
and nowhere else, so a consumer running the published contract's quality saw only the checks
forge had synthesised. They are now exported as ODCS quality for the four types ODCS can
express:

| `dq.rules` type | Exported as |
|---|---|
| `completeness` | library metric `nullValues`, dimension `completeness` |
| `uniqueness` | library metric `duplicateValues`, dimension `uniqueness` |
| `valid_values` | library metric `invalidValues`, dimension `conformity` |
| `freshness` | a `text` rule — ODCS has no library metric for it |

The other four — `accuracy`, `schema`, `anomaly_detection` and `drift_detection` — have no
executable ODCS form, so each is **logged by name with the reason** and still carried in
`fluidExtras`. Silence was the bug; a rule with no ODCS form is now reported rather than
dropped without a word.

### `fluid odps import`

The command's own help said it "always emits one validated FLUID contract" while never running
the validator, so importing its own export printed a success tick and wrote a file
`fluid validate` then rejected with ten errors. It now validates before writing:

```bash
fluid odps import product.odps.yaml -o contract.fluid.yaml
```

A document that does not produce a valid contract fails, names the problem and **writes
nothing**. `--lenient` writes it anyway — note that this widens a flag that already existed:
it used to mean only "downgrade output-port resolution failures to warnings", and it now also
means "write the contract even when it does not validate".

The pass-through bucket the importer writes for everything ODPS carries that FLUID has no field
for moved from `metadata.odps_passthrough` to the root `extensions.odps`. `metadata` is
`additionalProperties: false`, so the old address could never validate; root `extensions` is
the one object the FLUID schema declares open. Root `extensions` arrived in FLUID 0.7.3, so an
import whose source document records an older `fluidVersion` warns and declares the default
instead, because the older schema cannot hold the bucket.

### The breaking one: two ports under one contract id

A contract whose `exposes[].contract.id` collides with a sibling's **resolved** id — pinned or
derived — now fails `fluid validate` and every export door. The check compares the ids the
exporters will actually mint, so a pin equal to a sibling's derived `<productId>.<exposeId>`
is caught too:

```bash
fluid validate contract.fluid.yaml
```

The message names both exposes and the shared id, and the advice fits which side pinned it:
change the `contract.id` where one is pinned, rename the expose where the id is derived.

That export used to succeed. It wrote one per-port ODCS document for two output ports, so the
losing port's schema was absent from the bundle and both ports resolved to the survivor — and
`fluid generate artifacts` sealed it under a MANIFEST merkle root. The failure is the fix.

## From 0.15.x to 0.16

Release notes: [`0.16.0`](./RELEASE_NOTES_0.16.0.md) (covers `0.15.1` to `0.16.2`).

| Change | What to do | How to check |
|---|---|---|
| Generated SQL scripts create views (`CREATE OR REPLACE VIEW`); on Snowflake and Databricks that drops grants on an existing view | Re-grant after the script runs, or rename an output that collides with an existing table | Each generated file's header says `-- Materialises: <name>  (CREATE OR REPLACE VIEW)` or `-- Not materialised: <reason>` |
| dbt multi-stage models are named after `stages[].outputs`, and `fluid_*` sentinel tests now fire | Update references to the old `stage_*` model names | Regenerate the dbt project and diff `models/` |
| The federation digest gate warns and applies | If CI must block on a drifted pin, fail on the log line | Search the apply log for `apply_consumes_drift` |
| The AWS region comes from the binding | Set `location.region` to where the resources are, or move them | The dry run refuses with `opentofu_region_moved`, naming both regions |
| Athena could not read Glue Parquet tables FLUID created before `0.16.2` | New tables declare the Hive input format and SerDe. Whether a re-apply updates an old table was not checked here: run `fluid apply --dry-run` and look for an in-place change to the table's storage descriptor | `SELECT COUNT(*)` in Athena does not fail with `HIVE_UNSUPPORTED_FORMAT` |
| `fluid import airbyte` needs a server | Pass `--server-url` or set `FLUID_IMPORT_AIRBYTE_URL` | The import refuses by name when neither is set |

The container image has no `0.16.0` tag; `0.16.1` is the first image after `0.15.3`.

## From 0.16 to 0.17

Release notes: [`0.17.0`](./RELEASE_NOTES_0.17.0.md) (covers `0.16.3` to `0.17.0`).

### Results that change on purpose

| Change | What to do | How to check |
|---|---|---|
| Relative local outputs land under the contract's directory (`0.16.3`) | Move readers of the old location | Run a local apply and look under the contract's directory |
| `fluid verify --strict` fails a local output whose columns differ from the schema (`0.16.3`) | Fix the schema or the build | Run `fluid verify --strict` before the upgrade lands in CI |
| `--build-id` with a mode that runs no build, and a plan applied in another mode, are refused (`0.16.3`) | Plan in the mode you apply | The apply fails before any build |
| The drift gate compares the live target (`0.16.3`), and reads the apply's OpenTofu state (`0.16.5`) | Use `--last-applied` to separate a contract change from drift | `fluid diff --exit-on-drift` exits non-zero on real drift |
| Command Center products are private unless the contract is classified `public` (`0.16.3`) | Classify public products as `public` | `fluid publish --dry-run` shows the body it would send |
| Lake Formation bucket policies omit same-account grantees (`0.16.3`) | Set `bucketPolicy: all-grantees` (fluid-schema `0.7.6`) only if you need the old output | The dry run's plan changes the bucket policy |
| A `consumes[]` entry the SQL reads must resolve (`0.16.5`) | Put the upstream under the same `fluid.workspace.yaml`, list its root in `FLUID_UPSTREAM_CONTRACTS`, or bind an explicit input of the same name | The build fails with `ConsumesResolutionError` naming the entry |
| A plan records its env (`0.16.5`) | Apply with the same `--env` you planned with | A different `--env` fails with `plan_env_mismatch` (since `0.45.0` it is `apply_env_differs_from_plan`, in every mode) |
| A failed DuckDB S3 secret stops the run when `AWS_ENDPOINT_URL` is set (`0.16.5`) | Fix the endpoint or credentials | The run fails with `ObjectStoreEndpointError` |
| Masked columns land treated (`0.16.5`) | Set `FLUID_PII_HASH_SECRET` (16 bytes or more) for `hash`, the key variables for `tokenize` and `encrypt`, and declare treated columns as strings | An unset secret refuses the build; `fluid verify` fails a column that landed in cleartext |

The plan-env check, in practice:

```bash
fluid plan contract.fluid.yaml --env aws --out plan.json
fluid apply plan.json --env aws
```

### Retire the old Airflow DAGs

`0.17.0` puts the env into the DAG directory and id: `<product-id>__<env>/` with dag id
`<product>__<env>__<build>`, where `0.16.7` and earlier wrote `<product-id>/` with
`<product>__<build>`. The first sync after the upgrade must retire the old DAGs, or Airflow
runs both, and both apply the same product against the same state.

```bash
fluid schedule-sync --scheduler airflow \
  --dags-dir dist/artifacts/schedule/ \
  --destination /opt/airflow/dags/ \
  --env prod --report sync-report.json
```

- With `--delete-scope product` (the default) and a local or `git+ssh` destination, the sync
  deletes, from `<product-id>/`, only the DAGs rendered for the same product and env under
  the old id. Other files stay.
- For any other destination (S3, GCS, MWAA, Composer, Astronomer and the rest) it cannot read
  the destination, so it prints a note instead:
  `[schedule-sync] note: <product>__<env>/ now holds <product>'s DAGs for env <env>. …`
  Delete the old DAG files for that env at the destination once.
- `--delete-scope destination` removes the old directory along with everything else the sync
  does not ship. Use it only for a destination this product owns alone.

**Check:** each entry of `superseded_scopes` in `sync-report.json` names the new `scope`, the
product it `replaces`, the `env`, and `old_dags_retired`. `false` means the deletion is still
yours to do.

### Remote state moves to a per-provider key

How state keys, backends and the commands that read state fit together is in
[OpenTofu state](./concepts/state.md); deploying one contract to two clouds is in
[One contract, two clouds](./recipes/one-contract-two-clouds.md).

The default per-contract state key gains the provider:
`fluid/<id>/<provider>/terraform.tfstate` (for GCS, the prefix `fluid/<id>/<provider>`). This
applies to contracts that use a per-contract key: one with a `packaging` block, or any
contract whose backend comes from a bucket-only `FLUID_STATE_BACKEND`. An explicit key in
`--state-backend`, and the shared legacy key `fluid/terraform.tfstate`, do not move.

The first real apply copies the state with OpenTofu's own migration
(`tofu init -force-copy`), checks the copy, and prints:

```text
state move:  moved <n> resource(s) from <old> to <new> with `tofu init -migrate-state`; the old object is left in place
```

A dry run never moves state. While the move is pending, it plans against the old key and
prints ``state move:  read from <old>: `fluid apply` moves it to <new>``.

When the apply for one cloud finds the other cloud's state at the old key, it leaves it alone.
On a live run on 4 October 2026, the first `--env gcp` apply printed that the old key
`holds the aws provider's state (hashicorp/aws), not this provider's; left in place`, and
wrote the gcp state to `fluid/<id>/gcp/terraform.tfstate`.

**Two refusals to expect:**

- `state_shared_with_another_provider`: the key does not name the provider and already holds
  another cloud's resources, so this plan would destroy them. Give each provider its own key,
  for example `--state-backend s3://<bucket>/fluid/<id>/<provider>/terraform.tfstate`, or use
  a bucket-only `FLUID_STATE_BACKEND`.
- A state that mixes providers is not moved; the apply stops with an error naming both keys,
  so you decide.

The apply does not delete the old object. Once the apply for each provider has moved its
state, nothing reads the old key, and you can remove it.

### GCP dataset grants become member resources

The policy table for AWS and GCP, and what `fluid verify` checks on each, is in
[Governance parity](./concepts/governance-parity.md).

Dataset grants are `google_bigquery_dataset_iam_member` resources, which add to a dataset's
access instead of replacing it. On the first apply to a dataset whose state holds the old
authoritative access list, the apply revokes, once, the entries no grant of the contract
covers, and prints them:

```text
dataset <dataset>: its access list was written by an older forge-cli; this apply revokes the entries no grant of the contract covers: <entries>
```

For that one apply the old list is still authoritative, so an entry added by hand since the
last apply is revoked too. Special groups, views and routines are kept.

**Check before applying:** `fluid diff` makes the same change, so its plan shows the
revocation, and the dry run prints the line above.

```bash
fluid diff contract.fluid.yaml --env gcp
```

If every entry of a dataset's list would be revoked, the apply is refused with
`opentofu_dataset_access_unreconciled`. Revoke those entries yourself (`bq update` or the
console), or keep one of them in the contract for this apply, then re-run.

### Overlays a workspace expects

`--env <name>` with no overlay is refused when the workspace's `fluid.workspace.yaml` lists
that env for the product under `expected-environments`. Before `0.17.0` the base contract
was used as if it were that env. See [Environments and overlays](./concepts/environments-and-overlays.md#when-no-overlay-matches)
and [Workspaces](./concepts/workspaces.md#expected-environments).

```yaml
# fluid.workspace.yaml
expected-environments:
  orders: [gcp]
```

The refusal is skipped for `dev` and for an env the base contract already binds to. The
CLI wraps the message at the terminal width; this was run at 100 columns:

```console
$ fluid validate orders/contract.fluid.yaml --env gcp
❌ Validation error: contract_load_failed
   error: --env 'gcp' has no overlay, but fluid.workspace.yaml expected-environments (orders)
declares 'gcp' an environment of this product, so the base contract (bound to local) would be used
as if it were 'gcp'. Add overlays/gcp.yaml, or remove 'gcp' from fluid.workspace.yaml
expected-environments (orders)
   [ERR_CONTRACT_LOAD_FAILED]
...
```

Without that workspace entry, the same command only warns (`overlay_not_found`) and uses
the base contract. A contract's own `environments` block warns but does not refuse.

### Also check

- **A GCP binding with no region is refused**, instead of landing in `US`.
- **Regenerate committed pipelines.** Stage 6 now runs `fluid plan --check-sovereignty`, and
  the DAG ids changed.
- **Command Center run reports.** If the publish configuration is set, each `fluid apply`
  reports its run to the Command Center ([what it sends](./concepts/command-center.md#what-fluid-apply-reports)). Set `FLUID_COMMAND_CENTER_ENABLED=false` to turn it
  off.

## From 0.17 to 0.18.2

Release notes: [`0.18.0` to `0.18.2`](./RELEASE_NOTES_0.18.0.md). That page has a "Do I need
to change anything?" table; the short version:

| Change | What to do | How to check |
|---|---|---|
| `$ref` is confined to the root contract's directory tree; URL, `file://` and absolute refs are refused | Widen with `FLUID_REF_ROOT` per command, or copy the fragment in | `fluid validate` fails with a message that the ref `escapes the ref root` |
| Contract SQL runs in DuckDB's sandbox: no URLs other than declared `s3://`, no `SET` or `PRAGMA` that change a setting, no autoloaded extensions | Allow a directory with `FLUID_DUCKDB_ALLOWED_DIRS`, land remote data first, remove `SET` / `PRAGMA` | Run each local build once: `fluid apply contract.fluid.yaml --mode amend-and-build --yes` |
| OpenAPI documents in a bundle may not `$ref` another file or URL | Inline the schemas under `components` | `fluid validate` on the bundle reports `OAS-REF-EXTERNAL` |
| The `local` extra needs `duckdb>=1.5.0` | `pip install -U "data-product-forge[local]"` | The engine refuses an older DuckDB by version |
| `fluid diff` resolves `{{ env.* }}` in a binding. `0.18.1` fixed only the live check ([forge-cli #692](https://github.com/Agenticstiger/forge-cli/pull/692)): `fluid diff` still failed with `diff_failed` for every silver and gold whose gcp binding names its project through `{{ env.* }}`, until `0.18.2` ([forge-cli #696](https://github.com/Agenticstiger/forge-cli/pull/696)) | Upgrade to `0.18.2`, not `0.18.1`; no contract change | Stage 5 (`fluid diff --exit-on-drift`) passes on a silver or gold whose gcp binding names its project through an env placeholder |

Check a bundle the way CI builds it:

```bash
fluid bundle contract.fluid.yaml --format tgz --out runtime/bundle.tgz
fluid validate runtime/bundle.tgz
```

Background: [Composing a contract with `$ref`](./concepts/contract-refs.md),
[DuckDB sandbox for contract SQL](./advanced/duckdb-sandbox.md),
[Contract loading API](./advanced/contract-loading-api.md) (new in `fluid_build.api` `1.1`).

## Changes in 0.19.0

`0.19.0` moves the AWS provider to terraform-provider-aws 6, and adds column masking and row
filters ([forge-cli #700](https://github.com/Agenticstiger/forge-cli/pull/700)). The first row can stop an AWS apply that worked before.

| Change | What to do | How to check |
|---|---|---|
| terraform-provider-aws is pinned to `~> 6.0`. Provider 6.23 and later read a bucket's tags through S3 Control, which needs `s3:ListTagsForResource` | Grant `s3:ListTagsForResource` to the identity that applies AWS products | Run `fluid apply contract.fluid.yaml --env aws --dry-run` as that identity on an already applied product: the plan shows no change. With the pin moved and nothing else, eleven applied AWS products planned no change on provider 6.67 |
| A full-refresh BigQuery load uses `WRITE_TRUNCATE_DATA`, where it used `WRITE_TRUNCATE` | Nothing. `WRITE_TRUNCATE` removed every row access policy of the table it wrote, so each build undid the row filters the apply had made. `WRITE_TRUNCATE_DATA` replaces the rows and keeps the table's policies, policy tags and partitioning. An emulator keeps `WRITE_TRUNCATE` | After a full-refresh build, the table still has its row access policies |

A contract that sets neither `columnRestrictions` with `access: mask` nor `policy.authz.rowFilters`
is not affected by the rest of the release. A contract that sets them is refused where its binding
cannot enforce them, with an `unsupported_binding` kind that names the fix:

- `column-mask-unenforceable`: an AWS binding masks a column and declares no
  `governance.lakeFormation.maskedViews` (`definer` and `validationConnection`). Lake Formation
  cannot mask, so a protected Glue view returns the masked columns. Declare the field, or deny the
  columns instead of masking them.
- `row-filter-unenforceable`: an AWS binding filters rows with no Lake Formation grant that lets the
  filtered principal read the table. Grant `SELECT`, or remove the filter.
- `row-filter-view`: a row filter on a BigQuery view. Row access policies attach to tables, so
  filter the table the view reads.

## Changes in 0.20.0

These changes shipped in forge-cli `0.20.0`, after the `0.19.0` the section above covers. It fixes
six security advisories: they come after the first table. Each row of the first table names the
pull request that made it.

| Change | What to do | How to check |
|---|---|---|
| `fluid apply` validates the contract against its schema on both engines and in every mode ([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714)). A cloud apply (`aws`, `gcp`, `snowflake`, `confluent`) or a build mode skipped the check, so a contract `fluid validate` rejects could apply with exit 0. It now stops before planning with `apply_contract_invalid`, or `contract_version_unsupported` below `fluidVersion` 0.7 | Run `fluid validate <contract> --env <env>` for each overlay you apply, and fix what it reports. No flag skips the check | `fluid apply <contract> --env <env> --dry-run` stops before `tofu plan` with the event |
| A `plan.json` that embeds no contract is refused with `apply_plan_missing_contract` ([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714)). It used to run its actions unchecked on the native engine | Re-run `fluid plan` and apply the new plan | The apply fails before anything runs |
| An `aws` contract with `orchestration.engine: airflow` or `mwaa` and an `orchestration.schedule` fails `fluid apply` and `fluid generate iac` with `unsupported_binding`, kind `mwaa-environment-not-emitted` ([forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715)). The apply reported success and created no MWAA environment | Set `orchestration.engine: none` to schedule through EventBridge Scheduler, or run the DAGs on an MWAA environment you own and drop `orchestration.schedule`. See [Scheduling on AWS](./providers/aws.md#scheduling-on-aws) | `fluid generate iac contract.fluid.yaml` refuses with the kind and writes no module |
| An AWS Iceberg expose with a `location.catalog` other than `glue` (`rest`, `iceberg_rest`, `polaris`, `unity`, `nessie`, `lakekeeper`) holds a Glue database and table that earlier releases created for it. A Snowflake Iceberg expose with `catalog: lakekeeper`, `bigquery`, `iceberg-rest`, `hive`, `jdbc`, `hadoop` or `dynamodb` holds an EXTERNAL VOLUME `0.19.0` and earlier created. `fluid apply` stops before planning with `iceberg_catalog_move_blocked` ([forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707)), where it planned to destroy them. Destroying a Glue database deletes every table in it | Run the `tofu state rm` commands the refusal prints, then apply again. The resources stay where they are | `fluid apply <contract> --env <env> --dry-run` stops with the event and prints the commands |
| A Kafka Connect or embedded Debezium build whose Iceberg sink config forge-cli derives is refused when its expose names no table namespace (`location.database`, or `location.dataset` on GCP). A Kafka Connect build is also refused when its expose names no `location.table` ([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710)). The derived config used to name the table `None.<table>`, or leave Debezium Server on its default namespace | Set the field on the expose. An override that sets `iceberg.tables` or `table-namespace` itself is not affected | The build is refused before it runs, with a message that the expose's binding names no table namespace, or no table |

A key the schema does not have is one way a contract fails the first row. With
`fluid apply --dry-run`, a GCP contract that still uses the deprecated `metadata.policies`
went on to `tofu plan` before `0.20.0`, and now stops:

```text
❌ apply_contract_invalid  [ERR_APPLY_CONTRACT_INVALID]
  command: apply
  error_count: 1
  errors: ["metadata: Additional properties are not allowed ('policies' was unexpected)"]
  message: Contract validation failed with 1 error(s); ``fluid apply`` will not proceed on a schema-invalid contract. Run ``fluid validate`` for the full report.
```

Background: [Contract validation](./cli/apply.md#contract-validation).

### Security advisories

`0.20.0` fixes six security advisories. Each changes what a project file, an MCP client or a proxy
may do, so a setup that relied on the old behaviour stops working until you move the setting. The
full upgrade notes are in the
[forge-cli CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md).

| Change | What to do | How to check |
|---|---|---|
| **Project-config catalog endpoints are no longer trusted** ([GHSA-vw85-xrwh-3p3x](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-vw85-xrwh-3p3x)). A catalog endpoint set by `.fluidrc.yaml`, `.fluidrc`, `fluid.config.yaml` or `.fluid/config.yaml` in the checkout (Command Center, Data Mesh Manager, DataHub, OpenMetadata) gets only a key that the same file carries. It no longer gets `FLUID_API_KEY`, `DMM_API_KEY` or any other key from the environment, `/etc/fluid` or `~/.fluid`. `${VAR}` placeholders in it are kept as written. The `fluid apply` Command Center report needs `https://` for every host that is not loopback or on `FLUID_COMMAND_CENTER_HOST_ALLOWLIST` | Set the endpoint yourself: `FLUID_CC_ENDPOINT`, `DMM_API_URL`, `DATAHUB_GMS_URL` or `OPENMETADATA_SERVER_URL`, the endpoint in `~/.fluid/config.yaml`, or `fluid publish --target <name>:<endpoint>`. Move `${VAR}` placeholders out of project configs, and quote credentials | `fluid publish` fails, or `fluid apply` prints `run not reported (...)`. The message names what was withheld, never its value |
| **A workspace root above the project no longer widens the DuckDB sandbox** ([GHSA-58px-v64p-6ppm](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-58px-v64p-6ppm)). A `fluid.workspace.yaml` at `$HOME`, above it, in a home-holding directory (`/home`, `/Users`), in a temp directory, at `/`, or above the contract's repository (`.git`, `.hg`) is found but not granted to contract SQL | Move the workspace file into the directory that holds the products. For products cloned side by side, list their common directory in `FLUID_DUCKDB_ALLOWED_DIRS` and declare the file. Move a contract saved straight in `$HOME` or `/tmp` into a directory of its own | The build runs with the contract's own directory and logs `local_workspace_not_granted`, naming the directory and the fix |
| **A project `.env` can no longer set operator-only variables** (same advisory). `FLUID_COMMAND_CENTER_URL`, `DMM_API_URL`, `HTTPS_PROXY`, `FLUID_STATE_BACKEND`, `FLUID_DUCKDB_ALLOWED_DIRS`, `FLUID_SECRETS_FILE`, `PGHOSTADDR`, `PATH` and git transport variables are among them. If CI or your shell exports a credential while a committed `.env` names the matching endpoint (`OPENAI_BASE_URL`, `PGHOST`, `SNOWFLAKE_ACCOUNT`), that endpoint is ignored | Export the variable in the shell or the CI job, or put it in a `FLUID_SECRETS_FILE` you export. See [What a project's `.env` may set](./advanced/project-dotenv-trust.md) | `fluid` prints `Ignored ... from project dotenv files` and runs without the variable |
| **An MCP client can no longer use the host's cloud identity** ([GHSA-m7j5-jcrq-cmxm](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-m7j5-jcrq-cmxm)). The source-catalog tools honour a client's `allow_metadata_service: true` only when the server runs with `--allow-metadata-service` (or `FLUID_ALLOW_METADATA_SERVICE=1`). A catalog read that relied on a bare `AWS_REGION`, `GOOGLE_CLOUD_PROJECT` or similar variable now needs the same opt-in, `fluid forge data-model from-source` included | Add `--allow-metadata-service` to the server's `args` in your MCP client config if you rely on instance-role, workload-identity or ADC auth. See [Credential resolver](./advanced/credential-resolver.md) | The tool call fails with an error that names the flag, or a catalog read fails with "No credentials resolved" |
| **Federation credentials need an operator allowlist** ([GHSA-m288-j7hc-rhrj](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-m288-j7hc-rhrj)). A federated upstream whose `auth.secret_ref` attaches a credential is refused unless the operator lists it in `FLUID_FEDERATION_SECRET_REF_ALLOWLIST`, except `GITHUB_TOKEN` or `GH_TOKEN` sent to a GitHub host. An `http://` or `git://` endpoint that carries one is refused | Set `FLUID_FEDERATION_SECRET_REF_ALLOWLIST` (for example `CATALOG_TOKEN@catalog.acme.com`, and `GITHUB_TOKEN@<your host>` for GitHub Enterprise Server) in the shell, the CI environment or a `FLUID_SECRETS_FILE` outside the project, with hosts written without a port. Move the endpoint to `https://` (`ssh://` for git) | The upstream is reported as `unreachable`. The federation gate warns and does not stop `fluid apply` |
| **The MCP output port reads a client certificate only from a trusted proxy** ([GHSA-x4fj-f8p7-p9f3](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-x4fj-f8p7-p9f3)). `X-Client-CN` and `X-Client-Fingerprint` are read only after `shared-token` or `jwt` auth, from a peer listed in `FLUID_MCP_TRUSTED_PROXIES`. `fluid mcp output-port serve` exits 2 over stdio for an expose whose row filter reads `${caller.client_cn}` or `${caller.client_fingerprint}`, and over HTTP without gateway auth | Set `FLUID_MCP_TRUSTED_PROXIES` to the proxy's address if you run behind an mTLS proxy: `127.0.0.1` for the shipped nginx and Caddy templates. List only the proxy, or the narrowest CIDR that covers its replicas. Serve such an expose over HTTP with gateway auth | Calls a certificate filter applies to fail with `RowFilterIdentityMissing`, and the WARNING names the address to add |
| **`fluid init --discover` keeps passwords out of contracts** ([GHSA-25mh-f2f4-9vxp](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-25mh-f2f4-9vxp)). A contract from a Postgres or MySQL/MariaDB URI that holds a password carries `secretRef: env://PGPASSWORD` or `env://MYSQL_PWD`, not `password:`. A URL contract keeps no query string, fragment or `user:password@` part | Export `PGPASSWORD` or `MYSQL_PWD` before `fluid apply`. Add back by hand any query parameter the source needs that is not a credential. Against a remote host the `env://` reference also needs an allowlist since `0.23.0`: see [Changes in 0.23.0](#changes-in-0-23-0) | The contract has no `password:` line, and the closing line of `--discover` lists the URL parameters it dropped |

## Changes in 0.21.0

`0.21.0` caps how far a YAML file may expand, merges overlay lists by id from `fluidVersion`
`0.7.6`, and stops running Flink SQL as SQL of forge-cli's own.

| Change | What to do | How to check |
|---|---|---|
| The YAML guard refuses a file, FLUID contracts included, that nests more than 128 levels, or whose aliases add more than 100,000 nodes or 5,242,880 characters of text, or that grows more than 100-fold past 1,000 nodes ([forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725)). The 5 MiB size cap counts UTF-8 bytes. ODCS and ODPS files now go through the guard too, so `fluid odps import` and `validate`, `fluid odcs validate` and `import`, `fluid odps-bitol validate` and `fluid forge --seed-from` refuse a file over 5 MiB or with more than 50 aliases | Write the repeated blocks out instead of reusing them through anchors | The error names the sizes. A bundle directory whose ODPS document the guard refuses, or that does not parse, fails instead of importing as ODCS-only |
| A file the resolver probes for a port's `contractId` must declare that `contractId` as its `id` ([forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725)) | Make the port's `contractId` and the ODCS `id` agree | A strict import fails, or skips the port under `--lenient` (an input port is always skipped) |
| In a contract whose `fluidVersion` is `0.7.6` or later, an overlay patches `builds`, `exposes` and `consumes` by id, not by position ([forge-cli #732](https://github.com/Agenticstiger/forge-cli/pull/732)). An overlay entry with no id, or two naming the same id, fails the load where the base's entries carry unique ids | Give each overlay entry the id of the entry it patches. See [Changes in 0.25.0 and 0.26.0](#changes-in-0-25-0-and-0-26-0) for the rule, since `0.7.6` became stable in `0.26.0`. A `0.7.5` contract still merges by position | `fluid validate contract.fluid.yaml --env <env>` fails with `contract_load_failed` for an id-less entry. An entry whose id the base lacks is appended and logged as `overlay_entry_added` |
| A build with `properties.language: flink_sql` is no longer run as SQL ([forge-cli #731](https://github.com/Agenticstiger/forge-cli/pull/731)). `fluid apply --mode amend-and-build` ran its Flink SQL on DuckDB or refused it, and the local, AWS, GCP and Snowflake planners planned it as a DuckDB, Athena, BigQuery or Snowflake statement. It is now reported as run outside forge-cli, planned without SQL, and left out of generated schedules | Run the job on the platform that runs Flink. Declare `engine: flink` with `fluidVersion: "0.7.6"` to name the engine too | `fluid apply --mode amend-and-build` counts the build on its own summary line as run outside forge-cli |

## Changes in 0.22.0

`0.22.0` makes `--strict` fail on a retargeted overlay patch, changes the operators in generated
Airflow DAGs, and lets the local engine run on DuckDB 2.x. The DuckDB changes are in
[DuckDB 1.x to 2.x](#duckdb-1-x-to-2-x), which follows this section.

| Change | What to do | How to check |
|---|---|---|
| `fluid validate --env <env> --strict` (one contract or a whole workspace), `fluid contract-validation --env <env> --strict` and `fluid test --env <env> --strict` fail when an overlay patch lands on an entry that names another id (`overlay_patch_retargeted`), which an overlay merged by position can do ([forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734)). `fluid validate <bundle>.tgz --strict` fails on one the bundle recorded ([forge-cli #735](https://github.com/Agenticstiger/forge-cli/pull/735)), and stage 2 of the generated pipelines runs `--strict` | Put the overlay's entries in the base's order, or set `fluidVersion: "0.7.6"` with a unique id on every base entry, so overlays patch by id. Rebuild a bundle made before `0.22.0`: it records no such warning and passes as before. `fluid contract-validation` and `fluid test` do not read the bundle's record, so run them on the contract file with `--env` | `fluid validate contract.fluid.yaml --env <env> --strict` fails. Without `--strict` the finding is a warning |
| Generated Airflow DAGs run Snowflake SQL through `SQLExecuteQueryOperator` with `conn_id`, because apache-airflow-providers-snowflake 6.0 removed `SnowflakeOperator`. A GCP `create_table` task uses `BigQueryCreateTableOperator` where the google provider has it (13 and later), and `BigQueryCreateEmptyTableOperator` before that ([forge-cli #736](https://github.com/Agenticstiger/forge-cli/pull/736)) | Regenerate each committed DAG: a DAG generated before does not load on providers-snowflake 6.0 | Generate the schedule again and diff the DAG: the operator names change |
| The new operators render more of their arguments as Jinja: `SQLExecuteQueryOperator` renders `conn_id` and `hook_params` (the warehouse and database), and `BigQueryCreateTableOperator` renders `table_resource` (the schema). A literal `{{`, `{%` or `{#` in a warehouse or database name, or in a schema field such as a description, now fails the task when it runs ([forge-cli #736](https://github.com/Agenticstiger/forge-cli/pull/736)) | Escape it as `{{ '{{' }}`, `{{ '{%' }}` or `{{ '{#' }}`, or wrap the value in `{% raw %}` ... `{% endraw %}` | The task fails at run time, not at generation |
| `fluid scaffold-composer` writes no DAG for a contract whose every build runs outside forge-cli (`engine: flink`, `properties.language: flink_sql`) or continuously and that declares no `orchestration.tasks`, where it used to write one. It takes the DAG's cron from the first build a scheduler starts ([forge-cli #737](https://github.com/Agenticstiger/forge-cli/pull/737)) | Delete a DAG it wrote for such a contract before, from `--out-dir` and from Cloud Composer if you deployed it. The command names the file when it finds it under the name it writes now | `fluid scaffold-composer` writes no file for such a contract |
| A product whose every build becomes `continuous` (or runs outside forge-cli) gets no `schedule/` artifacts, so pipeline stage 11 skips `fluid schedule-sync` ([forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734)) | Remove by hand a DAG deployed for it earlier: it stays in the scheduler | `fluid generate schedule` writes no files for the contract |
| An environment overlay cannot turn a scheduled build `continuous` (`trigger.type: continuous`, a `0.7.6` preview): overlays cannot delete the base's `cron` or `schedule`, which a continuous trigger refuses ([forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734)) | Declare the trigger in each environment's overlay instead of in the base | The schema error names the field and the trigger type that takes it |

## DuckDB 1.x to 2.x

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* This section describes `0.22.0` through `0.46.0`. The range has an upper bound again, `duckdb>=1.5.0,<2`, and DuckDB 2.x was not supported: see [Changes in 0.47.0](#changes-in-0-47-0). *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* DuckDB 2.x is supported again, with `duckdb>=1.5.0,<3`: see [Changes in 0.48.0](#changes-in-0-48-0).

`0.22.0` raised the local engine's DuckDB range to `duckdb>=1.5.0` with no upper bound, so
`pip install -U "data-product-forge[local]"` can now resolve DuckDB 2.x. DuckDB 2.0 needs
Python 3.11, so a Python 3.10 install stays on 1.5.x and nothing below changes for it.

Nothing here asks you to upgrade DuckDB. Read it before you do, and before anything else in
your stack does it for you — `pip install -U` on a fresh environment, a rebuilt CI image, or
another tool in the same environment pulling DuckDB 2.x in.

```bash
python -c "import duckdb; print(duckdb.__version__)"
```

| Change | What to do | How to check |
|---|---|---|
| A DuckDB **database file** another 2.x tool wrote cannot be opened on 1.5. That covers dbt-duckdb, dlt, and forge-cli `0.21.0` or older running on DuckDB 2.0 | Convert it, or keep every reader of that file on 2.x. The conversion is below | `fluid apply` on 1.5.x fails to open the file |
| **Contract SQL runs on the DuckDB that is installed**, and 2.0 changed some SQL: `x -> x + 1` is an error, and integer `//` and `%` by zero raise instead of returning NULL | Write `lambda x: x + 1`; wrap a division that can divide by zero in `TRY(...)` | Run each local build once: `fluid apply contract.fluid.yaml --mode amend-and-build --yes` |
| A **DuckDB acquisition build now resolves a Postgres source's `connection.secretRef`** (`0.22.0`). It used to ignore it, and libpq's `PGPASSWORD` or `~/.pgpass` supplied the password | In `0.22.0`, remove the `secretRef` to keep using `PGPASSWORD`. From `0.23.0` an acquisition build no longer sees `PGPASSWORD` from the environment (see [Changes in 0.23.0](#changes-in-0-23-0)): declare the credential on the connection. An inline `password` still wins over a `secretRef` | The build fails, naming the reference, where the `secretRef` does not resolve on the host that runs `fluid apply` |
| An **incremental timestamp cursor** written on 1.5 and read on 2.0 could silently drop or duplicate rows | Nothing: no state file needs rewriting. Upgrade to the release below before you move an incremental build across DuckDB versions | A run that lands fewer rows than are due, at exit code 0, with the stream recorded `succeeded` |
| A pipeline **discovered on 1.5 failed `SchemaDriftError` on 2.0** on a false positive | Nothing, in the release below | `fluid apply` fails the drift gate after a DuckDB upgrade, with no contract edit and no new data |

A file forge-cli itself creates on 2.x — `fluid demo`'s `.fluid/db.duckdb`, the local
provider's session and `persist` databases, a Meltano acquisition's DuckDB destination — is
written in the format DuckDB 1.5 writes, which DuckDB 1.0 and later open. A column type that
needs a newer format, such as `VARIANT`, is refused in it on 2.x exactly as it is on 1.5. A
file that already exists keeps the format it has.

To convert a file that only opens on 2.x, run this on 2.x:

```sql
ATTACH 'old.duckdb' AS src (READ_ONLY);
ATTACH 'new.duckdb' AS dst (STORAGE_VERSION 'v1.0.0');
COPY FROM DATABASE src TO dst;
```

DuckDB's own [2.0 migration notes](https://duckdb.org/docs/2.0/operations_manual/migration.html)
cover the SQL changes in full.

### The two drift defects, and what fixes them

::: tip Fixed in `0.23.0`
Both fixes shipped in `0.23.0`, in
[forge-cli #749](https://github.com/Agenticstiger/forge-cli/pull/749).
:::

**An incremental cursor written on 1.5 and read on 2.0 silently dropped or duplicated rows.**
A cursor is stored as text and pasted into `WHERE <field> > '<text>'` as an untyped literal,
so DuckDB coerces it to the column's type — and the two versions disagree about that type.
`read_json_auto` over a timestamp carrying `Z` gives `TIMESTAMP` on 1.5 and
`TIMESTAMP WITH TIME ZONE` on 2.0, where a naive literal is read in the session time zone,
which is the host's. On a host at a non-zero UTC offset the `>` boundary therefore moved. An
end-to-end run that wrote its cursor on 1.5 and continued on 2.0 landed 5 of 6 rows and
advanced the cursor past the row it skipped — exit code 0, stream recorded `succeeded`. Both
versions satisfy `duckdb>=1.5.0`, so one install can write state another reads. CSV sources
were never affected: `read_csv_auto` already sniffed `TIMESTAMPTZ` on 1.5.

A timestamp cursor now compares **instants** (`epoch_us`), which no session time zone can
shift, and the stored text is normalised to a naive UTC instant.

- **No state file needs rewriting.** A cursor a shipped 2.0 install already wrote carries an
  explicit offset, and is normalised when it is read.
- The instant comparison is used only for a column whose type `epoch_us` accepts
  (`TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, `TIMESTAMPTZ`, `TIMESTAMP_S`, `TIMESTAMP_MS`,
  `TIMESTAMP_NS`, `TIMESTAMPTZ_NS`, `DATE`, `TIME`). Integer, date-as-integer and opaque
  string cursors keep the plain comparison, because `epoch_us` raises `BinderException` on
  them. The choice is made from the **column's** type, never from the cursor text's shape: a
  `VARCHAR` column of timestamp-looking strings yields a cursor indistinguishable from a real
  timestamp's.
- Pinning the session time zone to UTC would also have worked, and is deliberately not used.
  `TimeZone` is an ICU-backed setting, the [DuckDB sandbox](./advanced/duckdb-sandbox.md)
  forbids autoloading extensions, and where ICU is absent DuckDB does not recognise the option
  at all — so a pin would fail the connection in exactly the hardened environments the sandbox
  exists for.
- The accepted cost: wrapping the column in a function can stop the predicate being pushed
  into the Parquet or JSON reader, so a large source scans more than it would have.

**A pipeline discovered on 1.5 failed `SchemaDriftError` on 2.0.** The drift gate compared
type *names*, and 2.0 infers `HUGEINT` where 1.5 infers `DOUBLE` for the same integer literal,
and `TIMESTAMP WITH TIME ZONE` where 1.5 infers `TIMESTAMP` for the same JSON timestamp.
Upgrading DuckDB — no contract edit, no new data — broke a working pipeline on a false
positive: the inferrer drifted, the data did not. Those pairs are now treated as one physical
type under two names.

- The widening and narrowing classification is unchanged. The family check runs *after* it, so
  `type_widened` and `type_narrowed` still fire for every ordered numeric pair.
- `DOUBLE` and `HUGEINT` are **not** value-identical: for the same literal 1.5 landed a lossy
  17-significant-digit float where 2.0 lands the exact 128-bit integer. So the non-failing path
  says the physical type moved rather than passing silently, with a line that ends "the same
  physical type under two names ... The stored width does change, so a value's precision may
  differ between the two."

**`fluid init --discover` emitted contracts its own `fluid validate` rejected.** The emitter
wrote the source's type name straight through, so a discover on DuckDB 2.0 produced
`type: hugeint` and `type: '"null"'`, and `fluid validate` then exited 1 on the file the tool
had just written. Validating every name in DuckDB's own `duckdb_types()` against the bundled
schema showed **35 rejected names**, not the two reported: `uinteger` and `integer[]` were
rejected on 1.5 as well, so this was never only a 2.0 problem. Discovered types are now
canonicalised at the emitter, each rejected name mapping to the nearest one the schema accepts
and every already-valid name left untouched. An unsigned or 128-bit type maps to a width that
holds its range (`uinteger` → `bigint`, `hugeint` → `numeric`) rather than to the
similar-sounding name. A contract already emitted with an invalid type stays invalid — the fix
is at emit time — but such a contract already failed validation, so nothing working changes.

Background: [DuckDB sandbox for contract SQL](./advanced/duckdb-sandbox.md),
[Source-aligned acquisition](./advanced/source-aligned-acquisition.md).

## Changes in 0.23.0

`0.23.0` changes what forge exports, fixes three DuckDB 2.0 defects, and stops a contract from
choosing where an environment variable is sent.

| Change | What to do | How to check |
|---|---|---|
| Exported ODCS and ODPS documents change shape ([forge-cli #753](https://github.com/Agenticstiger/forge-cli/pull/753)) | Read [Read this first if you consume the exported artifacts](#read-this-first-if-you-consume-the-exported-artifacts) before you upgrade | See that section's table |
| Three DuckDB 2.0 defects are fixed: an incremental cursor written on 1.5 and read on 2.0 dropped or duplicated rows, a pipeline discovered on 1.5 failed `SchemaDriftError` on 2.0, and `fluid init --discover` wrote types `fluid validate` rejected ([forge-cli #749](https://github.com/Agenticstiger/forge-cli/pull/749)) | Upgrade to `0.23.0` before you move an incremental build across DuckDB versions. See [The two drift defects, and what fixes them](#the-two-drift-defects-and-what-fixes-them) | See that section |
| **A contract that uses `env://` in `connection.secretRef` against a remote host fails until the operator allows it** ([forge-cli #751](https://github.com/Agenticstiger/forge-cli/pull/751)). All six acquisition runners (airbyte, debezium, dlt, duckdb, kafka_connect, meltano) refuse to resolve the reference unless every destination the connection block carries is loopback | Set `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` to the variable's own name: `PG_PASSWORD@db.example.com` for that host only, or `PG_PASSWORD` for any host. Write the host without a port. Set it in the shell, in CI or in a `FLUID_SECRETS_FILE` outside the project, not in a project `.env`, where it is ignored. `localhost`, `127.0.0.0/8` and `::1` need nothing. For a production credential, use `vault://`, `aws://`, `gcp://`, `azure://` or `file://`, which are not policed. See [Environment variables](./advanced/environment-variables.md) | The build fails before the secret is read, with a refusal that names the variable and the host, never the value |
| `fluid init --discover` against a remote host writes a contract with `env://` | Set the same allowlist before `fluid apply`. The discover hint does not print it yet: the refusal from `apply` does | `fluid apply` refuses the contract until the variable is allowlisted |
| An acquisition source no longer receives this host's ambient database credentials: `PGPASSWORD`, `PGPASSFILE`, `PGSERVICE`, `MYSQL_PWD` and ten more variables are hidden while a postgres or mysql source is attached ([forge-cli #750](https://github.com/Agenticstiger/forge-cli/pull/750)). A source whose declared connection carries its own credentials is unaffected | Put the credential on the connection (`secretRef` or an inline `password`) | A build that took its password from `PGPASSWORD` or `MYSQL_PWD` alone now fails to authenticate |

## Changes in 0.24.0

`0.24.0` fixes three more exports: lineage, versions and quality SQL ([forge-cli #756](https://github.com/Agenticstiger/forge-cli/pull/756)). Exported
documents change shape again, so read the `0.24.0` rows of
[Read this first if you consume the exported artifacts](#read-this-first-if-you-consume-the-exported-artifacts)
before you upgrade:

- An ODPS export of a contract with `consumes[]` gains `outputPorts[].inputContracts`, and an input
  port's `version` may differ from `1.0.0`.
- An ODCS `sql` quality rule becomes a counting query with `mustBe: 0`.

Nothing else in this release asks you to act. `consumes[].contractVersion` is new and optional
(`0.7.6`): the exact upstream version a product was built against, within `versionConstraint`. It
wins over the lowest version of the range as the version an exported input port claims.

## Changes in 0.25.0 and 0.26.0

`0.25.0` added [contract fragments](https://github.com/Agenticstiger/forge-cli/pull/760)
(`$ref`). `0.26.0` made schema `0.7.6` stable and added the [Databricks](./providers/databricks.md)
provider. Each item names the pull request that made the change; the
[forge-cli CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md)
carries the full upgrade notes of both releases.

### 0.25.0

- **A `$ref` that 0.24.0 left in the contract now composes or fails**
  ([forge-cli #760](https://github.com/Agenticstiger/forge-cli/pull/760)). A ref with keys
  beside it, a same-file `#/` pointer, or a ref inside an overlay used to stay a literal key. It
  now resolves, and one that cannot be resolved fails every command, naming the file and the
  place. A contract that embeds a document with its own `$ref` keys (a JSON Schema or OpenAPI
  fragment inside `parameters` or an extension) now fails too: keep such a payload as a string.
- **Contracts that use the new forms need 0.25.0 or later.** Text refs, list-root fragments,
  keys beside a `$ref`, pointers, refs inside overlays and a workspace `ref_root` fail on
  0.24.0, or load differently there. Pin `data-product-forge>=0.25.0` wherever such contracts are
  validated or planned.
- **Overlays are held to the ref root, and `--env` names an environment.** An `overlays/`
  directory or overlay file that links outside the contract's tree is refused: widen the root
  with `ref_root` in `fluid.workspace.yaml`, or `FLUID_REF_ROOT`, to share one. `--env ../x` and
  `--env /abs/x` are refused by every command.
- **A root contract must be a regular file of at most 5 MiB**, and a composed contract nests at
  most 128 levels. A contract read through a pipe (`fluid validate <(git show HEAD:contract.fluid.yaml)`)
  is refused: write it to a file, or move its large parts into fragments.
- **`fluid split` keeps the root's text and comments** instead of re-dumping it, and writes no
  file through a symlink. The fragments are the same as before.
- **A contract whose orchestrator is on a public host fails until the operator allows it**
  ([forge-cli #758](https://github.com/Agenticstiger/forge-cli/pull/758)). Set
  `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST` to the host or its parent domain, without a port,
  in the shell, in CI, or in a `FLUID_SECRETS_FILE` outside the project. A project `.env` cannot
  set it. Deployments on `localhost`, loopback or a private network need nothing.

### 0.26.0

- **Schema 0.7.6 is stable, and 0.7.7 is the preview**
  ([forge-cli #768](https://github.com/Agenticstiger/forge-cli/pull/768)). What forge-cli writes
  now declares `0.7.6`: the importers, `fluid product-new`, `fluid init --discover` and the
  `fluid forge --scaffold` templates. Running `fluid import` again over a contract it wrote changes
  its `fluidVersion` from `0.7.3` to `0.7.6`. A `0.7.6` contract merges an overlay's `builds`,
  `exposes` and `consumes` by id, so an overlay entry that names no id fails to load where the base
  list has more than one entry, or where another overlay entry names an id.
- **`fluid bundle` no longer writes `contract.bundled.fluid.yaml` on its own**
  ([forge-cli #763](https://github.com/Agenticstiger/forge-cli/pull/763)). Without `--out`, `yaml`
  and `json` go to stdout and a `tgz` to `<contract id>.fluid.bundle.tgz`. A script that read that
  file must pass `--out contract.bundled.fluid.yaml`. Delete a `contract.bundled.fluid.yaml` an
  earlier run left beside a contract: from `fluid ship` it is a tarball, from `fluid bundle` a
  copy that may be stale.
- **`fluid apply` checks every platform the contract declares**
  ([forge-cli #766](https://github.com/Agenticstiger/forge-cli/pull/766)). It stops with
  `apply_platform_unsupported` (exit 2) where a platform has no provider; `provider_unknown` now
  means a `--provider` value no provider has. A contract with an expose on such a platform beside
  the exposes that chose the provider used to apply with exit 0, and now stops: pass `--provider`
  to apply it as before. With the `local` provider, a later build declared for a platform no
  provider serves (`composer`, `kubernetes`, ...) now stops the run: declare it as the job it is,
  or drop the platform.
- **A contract can no longer name the host a dbt build's credential goes to**
  ([forge-cli #773](https://github.com/Agenticstiger/forge-cli/pull/773)). A dbt build on
  Databricks, Redshift or Postgres that sets `builds[].execution.runtime.resources.host` now fails
  before dbt starts, with `DbtProfileError` naming the field. Remove it and set `DATABRICKS_HOST`,
  `REDSHIFT_HOST` or `PGHOST`. A Databricks catalog or schema must be a plain identifier, or come
  from a variable whose name ends in `_CATALOG` or `_SCHEMA`; or leave the field out and set
  `DATABRICKS_CATALOG` / `DATABRICKS_SCHEMA`.
- **A dbt build with no `execution.runtime.platform` takes its platform from the first expose's
  binding**, for the generated `profiles.yml` and the model-contract column types. It used to get a
  DuckDB profile whatever the binding said.
- **A dbt build on Databricks runs in the workspace**
  ([forge-cli #774](https://github.com/Agenticstiger/forge-cli/pull/774)). With
  `execution.runtime.platform: databricks`, `fluid apply` provisions it as a job through OpenTofu,
  and `--mode amend-and-build` no longer runs dbt on this machine. See
  [Databricks](./providers/databricks.md).
- **`fluid auth logout databricks` removes only the profile you name**
  ([forge-cli #772](https://github.com/Agenticstiger/forge-cli/pull/772)):
  `fluid auth logout databricks <profile>`. It never deletes `~/.databrickscfg`. With no profile
  named, it leaves the file alone, lists the profiles and exits 1.
- **ODCS and ODPS round trips:** an ODCS export records `fluidVersion` in `fluidExtras`
  whatever the version, and `fluid odcs import` / `fluid odps import` of a document that records
  no version declare `0.7.6`. Re-importing such a document writes a different file.

## Changes in 0.27.0

These changes shipped in 0.27.0. Most fail closed where a contract used to apply without them, so read them before upgrading from 0.26.0 or earlier. The Databricks ones come first; see [Databricks](./providers/databricks.md). The OpenTofu, AWS and GCP ones follow, then `fluid diff --baseline`.

- **A Databricks contract with a `sovereignty` block and no `binding.location.region` is now a finding**
  ([forge-cli #778](https://github.com/Agenticstiger/forge-cli/pull/778)): an error under
  `enforcementMode: strict`, a warning under `advisory`. `fluid apply` and `fluid generate iac` now
  hold the policy, and refuse a forbidden placement with `SovereigntyViolationError`. Set
  `binding.location.region` to the region of the workspace `DATABRICKS_HOST` names. It was refused as
  a field the module would drop; it is read now. Write it as a plain lower-case name
  (`databricks-region-invalid` otherwise), and declare one region per contract
  (`databricks-region-conflict`). `tofu plan` fails when the workspace's metastore is in another
  region.
- **A contract's labels become Unity Catalog tags**
  ([#779](https://github.com/Agenticstiger/forge-cli/pull/779)). They were dropped silently. A key's
  `-` becomes `_`. A contract whose labels collide once `-` is read as `_`
  (`databricks-tag-collision`), or that puts more than 50 tags on one schema or table
  (`databricks-tags-too-many`), is now refused. `fluid verify` checks the tags.
- **`fluid publish` sends `metadata.workspace_host`** for a Databricks product
  ([#780](https://github.com/Agenticstiger/forge-cli/pull/780)), from `DATABRICKS_HOST`. Nothing to do.
- **Column restrictions and row filters are accepted on Databricks**
  ([#785](https://github.com/Agenticstiger/forge-cli/pull/785)). `policy.authz.columnRestrictions`
  and `rowFilters` were refused (`databricks-governance-unmapped`). `fluid apply` now binds them on
  the table in Unity Catalog, after creating `fluid_`-prefixed SQL functions, and needs the
  `[databricks]` extra and `DATABRICKS_WAREHOUSE_ID` to do it. A denied column reads `NULL`. New
  refusals: `access: allow`, a text mask on a non-string column, a principal with no `group:`,
  `user:` or `serviceAccount:` prefix, and a predicate outside the allowlist. `fluid generate iac`
  now refuses such a contract (`databricks-enforcement-outside-module`): use `fluid apply`. A dbt job
  that writes a table not yet protected is created paused, and the next `fluid apply` unpauses it.
- **Databricks retention, bronze landing and scoped grants**
  ([forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), since 0.27.0). `lifecycle.expire` was
  refused (`databricks-retention-unmapped`). It is accepted now for a table rebuilt in full on every
  run, when `lifecycle.retention` covers the Delta history (30 days by default); `fluid verify` checks
  it. A DuckDB acquisition that writes a Databricks expose now uploads Parquet to the volume
  `DATABRICKS_STAGING_VOLUME` names and loads the table, where it wrote a local file; it needs
  `DATABRICKS_WAREHOUSE_ID` too, and refuses a source mode other than `full_refresh`
  (`databricks-landing-unsupported`). `policy.privacy.masking` is accepted for such an expose.
  An `accessPolicy` grant with `resources` was refused whatever it named
  (`databricks-grant-scope-unmapped`). The three shapes forge-cli can evaluate are placed now, only on
  the tables they name; any other path is still refused. A superseded `fluid_` function is dropped after a successful apply.
  See [Retention](./providers/databricks.md#retention) and
  [Landing a DuckDB acquisition](./providers/databricks.md#landing-a-duckdb-acquisition).
- **S3 state is locked** ([forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787)),
  when the installed OpenTofu is 1.10 or newer. Before you upgrade, give every role that runs
  `fluid apply` (a `--dry-run` included), `fluid diff` or `fluid verify --state-drift` against S3
  state `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on `<key>.tflock`, or set
  `FLUID_TOFU_S3_LOCKFILE=0` in the job's environment (a project `.env` cannot set it). A plan-only
  CI role fails without one of the two. A run killed
  hard can leave the lock behind: `tofu force-unlock <ID>` in the contract's workdir clears it. An
  older OpenTofu logs `s3_state_unlocked` and keeps working, unlocked. See [Locking](./concepts/state.md#locking).
- **A column type Glue or BigQuery cannot hold is refused**
  ([#793](https://github.com/Agenticstiger/forge-cli/pull/793)). A column typed `array`, `struct`,
  `map`, `object`, `record` or `row` fails `fluid validate`, `fluid generate iac` and `fluid apply`
  with `column-type`; declare it `json` or `string`, or, on AWS with a 0.7.7 contract, declare the column's `fields`, `element`, or `key` and `value` (see [Nested columns](./providers/aws.md#nested-columns)). On Glue, `geography`, `geometry`, `geom`,
  `point`, `hll`, a decimal Hive rejects and `bit(n)` over one bit are refused too. Some types are
  still written with a fallback and now warn, so `fluid validate --strict` fails until you declare
  the type you mean: on Glue `json`, `jsonb`, `variant`, `super`, `time`, `interval` and
  `bignumeric` (written as `string`), on BigQuery `geometry`, `geom` and a decimal wider than a
  `NUMERIC` holds. The first apply on a Glue table an earlier release created changes the types of columns
  that were `string` (`smallint`, `timestamptz` and the rest now get their Hive type), and
  `fluid apply` refuses until `--allow-data-loss`: Parquet written under the old schema may stop
  reading until it is rewritten, and reverting the column type restores reads. Until that apply,
  `fluid verify` and `fluid diff` report the mismatch. See [AWS column types](./providers/aws.md#column-types)
  and [BigQuery column types](./providers/gcp.md#exact-warned-and-refused-types).
- **An AWS schedule is no longer dropped silently**
  ([#794](https://github.com/Agenticstiger/forge-cli/pull/794)). A dotted or long contract id gets a
  valid name, with a hash when it had to change. Any AWS plan the plan validator refuses now fails
  `fluid generate iac` and `fluid apply` even for a contract with no schedule, where it used to emit
  the module and exit `0`; `fluid plan` already refused these, so run it before you upgrade. A plan
  that emits the scheduled Lambda warns `schedule_placeholder_lambda`: the function only logs its
  tasks, and the roles `fluid-workflow-execution` and `EventBridgeSchedulerRole` must already exist.
  See [Schedule names and refusals](./providers/aws.md#schedule-names-and-refusals).
- **A build mode refuses an id the build phase cannot use, before anything is applied**
  ([#803](https://github.com/Agenticstiger/forge-cli/pull/803)). `fluid apply --mode
  amend-and-build` and `replace-and-build` check `id` and every `builds[].id` before the apply
  hooks, `tofu` and any build. Each id must start with a letter or `_`, use only letters, digits,
  `_`, `.` and `-`, and be at most 128 characters. Such an id (`1orders`, or a longer one) passes
  `fluid validate`. On the OpenTofu engine the product used to be provisioned and the run then
  stopped with "Unexpected error". Now the run stops first with `apply_build_identifier_invalid`.
  Rename the id. A renamed `id` gets a new `.fluid/iac/<provider>/<id>` workdir, and its builds
  start without their cursors and watermarks. See [Build ids](./cli/apply.md#build-ids).
- **A build mode refuses a `--build-id` that names no build, before anything is applied**
  ([#808](https://github.com/Agenticstiger/forge-cli/pull/808)). `fluid apply --mode
  amend-and-build --build-id <id>` (and `replace-and-build`) checks the id against the
  contract's `builds[].id` before the apply hooks, `tofu` and any build. Ids match exactly,
  case and spaces included. On the OpenTofu engine a mistyped id used to provision the
  product, and the run then stopped with `Build not found`. Now it stops first with
  `apply_build_id_not_found`, which lists the contract's build ids. The exit code is still
  `1`. A Command Center run records the event `apply_build_id_not_found` where it recorded
  `build_not_found:<id>`. See [Build ids](./cli/apply.md#build-ids).
- **`fluid validate` and `fluid plan` warn about an id the build phase refuses**
  ([#813](https://github.com/Agenticstiger/forge-cli/pull/813)). For a contract with
  `builds`, an `id` or `builds[].id` that starts with a digit or is longer than 128 characters is
  a validate warning, so `fluid validate --strict` fails on it. `fluid plan` prints it and still
  writes the plan. Rename the id: `fluid apply` in a build mode refuses it anyway. See
  [An id the build phase refuses](./cli/validate.md#an-id-the-build-phase-refuses).
- **`fluid doctor --strict` and a readable failed apply**
  ([#786](https://github.com/Agenticstiger/forge-cli/pull/786)). `fluid doctor --strict` exits `1`
  when the summary says "Action needed", copilot readiness included; the default exit code does not
  change. A failed OpenTofu apply names the first error, its resource and the provider's detail,
  where it used to print the raw tail of `tofu`'s `-json` stream; a script that matched that text
  needs the new one. See [`fluid doctor`](./cli/doctor.md#strict) and
  [A failed OpenTofu apply](./cli/apply.md#a-failed-opentofu-apply).
- **`fluid diff --baseline` compares a 0.7.x contract's columns**
  ([forge-cli #789](https://github.com/Agenticstiger/forge-cli/pull/789)). It read only `exposes[].schema`, so a removed column, a type
  change that is not a widening and an added `required: true` column passed
  `--fail-on-breaking`. A pipeline that runs it can start exiting 1. See
  [Contract version diff](./cli/diff.md#contract-version-diff).
- **`fluid diff --baseline` refuses a contract its schema does not accept**
  ([forge-cli #805](https://github.com/Agenticstiger/forge-cli/pull/805)): exit 2, `diff_contract_invalid`. Run `fluid validate` on
  both files first. A pre-0.7 baseline is refused too. It also reports more breaking changes
  in a 0.7.x contract: a quality rule whose severity becomes `error` or `critical`, and a key
  column (a `primary-key` tag, `semanticType: identifier`, ...) that stops being `required`.
  A `sensitivity` change is an info
  finding. A bot that parses `--format markdown` now finds the path and the description each
  in a code span. See [Both contracts must be valid](./cli/diff.md#both-contracts-must-be-valid).
- **A provider plugin that replaces a built-in provider now needs the operator's grant**
  ([forge-cli #812](https://github.com/Agenticstiger/forge-cli/pull/812)). A `fluid_build.providers`
  entry point that claims `aws`, `gcp`, `snowflake`, `databricks` or `local` is skipped without
  being imported unless `FLUID_PLUGINS_ALLOWLIST` grants it, for example `acme-fluid-gcp:gcp`.
  `fluid providers` now lists providers without importing them, and `azure` is no longer accepted
  as a provider name anywhere.
- **An IaC plugin that replaces a built-in platform now needs the operator's grant**
  ([forge-cli #807](https://github.com/Agenticstiger/forge-cli/pull/807)). A package on the
  `fluid_build.iac_providers` entry point is imported only when a contract's `binding.platform` needs
  it. An entry point that claims `aws`, `gcp`, `snowflake`, `confluent`, `databricks`, an alias such as
  `glue` or `bigquery`, or `local` is skipped without being imported, with a WARNING. To keep an
  override you rely on, add a distribution-qualified entry to `FLUID_PLUGINS_ALLOWLIST`, for example
  `acme-fluid-aws:aws`; it restricts no other plugin. `redshift` and `datamesh-manager` can never be
  granted, and two distributions that ship the same platform name are both refused. Allow and block
  names now match case-insensitively with `-` equal to `_`. The global `--provider` flag accepts
  built-in providers only; a plugin platform is reached through `binding.platform`. See
  [Shipping an IaC plugin](./sdk-and-plugins/reference/entry-points.md#shipping-an-iac-plugin).
- **Redirects and CA bundles**
  ([forge-cli #804](https://github.com/Agenticstiger/forge-cli/pull/804)). The Data Mesh Manager
  client refuses a redirect to another origin instead of forwarding its API key; the error names the
  new origin and says to update `DMM_API_URL`. A `REQUESTS_CA_BUNDLE` or `CURL_CA_BUNDLE` that names a
  path that cannot be loaded switches the Command Center reporter off for the run with a warning;
  TLS is never relaxed. See [`fluid datamesh-manager`](./cli/datamesh-manager.md#configuration) and
  [Command Center reporting](./cli/apply.md).
- **`redshift` and `datamesh-manager` are no longer providers.** `--provider` or `FLUID_PROVIDER` naming
  either one now exits 2. For `redshift` the message points to `--provider aws`; for Data Mesh Manager,
  to `fluid publish --target datamesh-manager`. A contract's `runtime.platform: redshift` is served by
  `aws`, so it needs no change. A plugin cannot claim either name. See
  [Retired provider names](./cli/providers.md#retired-provider-names).
- **A Kafka Connect or embedded Debezium Iceberg sink's `catalogAuth` needs the operator's say**
  ([forge-cli #818](https://github.com/Agenticstiger/forge-cli/pull/818)). A sink whose
  `catalogAuth` reaches a non-loopback host fails its run until the operator pairs the variable with
  the host as `NAME@host` in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` and, for a hostname, lists it
  in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`. A catalog or token endpoint on `http://`, a
  loopback host included, fails `fluid validate`; move it to `https://`. `fluid validate` warns, with
  the `export` line the run needs, when only an entry is missing. A derived sink whose
  `binding.location` holds text that starts with `env:`, or holds `${` or a control character, or a
  `region` that is not one label, now fails `fluid validate` and the run, `catalogAuth` or not;
  write the value itself. See [Operator allowlists](./advanced/source-aligned-acquisition.md#operator-allowlists).
- **A value that ends in a line break is refused**
  ([forge-cli #797](https://github.com/Agenticstiger/forge-cli/pull/797),
  [#799](https://github.com/Agenticstiger/forge-cli/pull/799),
  [#811](https://github.com/Agenticstiger/forge-cli/pull/811)). Whole-string validators and
  schema `pattern`s no longer let a trailing newline through, which an `id: |` block scalar, a
  `.env` value or a `%0A` in a URL produces. `fluid validate` refuses `id: "orders\n"` under every
  bundled schema version, with the hint `(it ends in a line break, which a YAML | or > block keeps
  and |- or >- drops)`; write the value with `|-` or `>-`, or plainly. Strip the value where an
  environment variable or file sets it. An AWS binding region with whitespace around it is refused
  (`aws-region-whitespace`). See [A value that ends in a line break](./cli/validate.md#a-value-that-ends-in-a-line-break).
- **Cloud-metadata addresses are refused even when listed**
  ([forge-cli #823](https://github.com/Agenticstiger/forge-cli/pull/823)). The acquisition
  orchestrator guard (kafka_connect, debezium, airbyte) and the OpenLineage emitter now refuse
  `fd00:ec2::254`, `fd00:ec2::23`, `fd20:ce::254`, `fd00:c1::a9fe:a9fe` and `100.100.100.200`, and
  any IPv4-mapped or NAT64 address that carries a link-local or metadata address, where they allowed
  them like any private host. A Tailscale tailnet or an IPv6 cluster on ULA addresses needs no
  change. See [Network safety](./advanced/network-safety.md).
- **The orchestrator guard judges the address the connection is pinned to**
  ([forge-cli #814](https://github.com/Agenticstiger/forge-cli/pull/814)). For kafka_connect,
  debezium and airbyte, the check on a contract-named `deployment.server_url` no longer resolves the
  hostname a second time. The name still decides the allowlist and the pinned address decides public
  or private; a link-local address is refused even for a listed name, and the refusal names both, as
  in `host 'connect.example.com', connecting to '93.184.216.34', is public`. A URL it cannot parse is
  refused with "it has no host".

## Extras in 0.27.0

*(since 0.27.0)* Four extras were added next to the base install, so you could switch before 0.28.0 took their packages out of it. [Changes in 0.28.0](#changes-in-0-28-0) says what that change does.

| Extra | Installs | For |
| --- | --- | --- |
| `litellm`, alias `ai` | `litellm` | The AI backend of `fluid forge`, `fluid forge data-model` with an API-key provider (`--llm-provider openai|anthropic|gemini|ollama`), `fluid ai setup` and the copilot |
| `mcp` | `mcp` | The MCP server SDK: `fluid mcp serve`, MCP output ports, `fluid scaffold-ide` and the keyless `mcp-sampling` provider |
| `lineage` | `openlineage-python` | Lineage events when `OPENLINEAGE_URL` is set |
| `standard` | `litellm` and `mcp` | The AI and MCP behaviour a base install had through 0.27.0 |

The extras that already existed are `all`, `aws`, `catalogs`, `copilot`, `databricks`, `datahub`, `dev`, `docs`, `gcp`, `local`, `odcs-strict`, `odps`, `opds`, `postgres`, `sdk`, `snowflake`, `test-emulators`, `test-emulators-heavy`, `tui`, `vector` and `viz`. Since 0.28.0 `viz`, `tui` and `odps` are empty aliases: nothing imports `graphviz`, `textual` or `ruamel.yaml`, and `pip install 'data-product-forge[viz]'` still works.

*(since 0.27.0)* When an optional package is missing, the CLI prints a message naming the feature, the package and the extra, then exits 1 with no traceback; see [Production troubleshooting](./advanced/production-troubleshooting.md#an-optional-package-is-not-installed). `fluid doctor` reads the litellm version from package metadata instead of importing it.

## Changes in 0.28.0

These changes shipped in 0.28.0. The first is a breaking change to the install, not to any contract or command: read it before you move a pipeline, a Docker image or a CI install line. After it come the pins that changed with it, the dependency list, the Debezium `.env` names, the Iceberg `catalogAuth` checks, Databricks and the smaller changes.

### The base install

*(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* litellm, mcp and openlineage-python are no longer in the base install; with litellm went boto3, aiohttp, openai, tokenizers and about fifty more packages. Counted with `uv pip compile` for a base install with no extras, the number of packages goes from 88 to 41 (Linux, Python 3.12), from 86 to 45 (Linux, Python 3.10) and from 89 to 40 (Windows, Python 3.12); litellm alone was 30 of them. `packaging` is now a declared base dependency, since it used to arrive through litellm.

The base install keeps the core pipeline: `validate`, `plan`, `apply`, `verify`, `publish`, `generate iac`, `bundle`, `diff`, `doctor`, and template or blank `forge`. If that is all you run, you need nothing.

If you use AI forge, MCP or lineage, name the extra. These install lines also work on 0.27.0, where they change nothing.

```bash
pip install "data-product-forge[litellm]"   # AI forge; [ai] is the same extra
pip install "data-product-forge[mcp]"
pip install "data-product-forge[lineage]"
pip install "data-product-forge[standard]"  # litellm and mcp: the pre-0.28.0 AI and MCP behaviour
```

| You run | You need |
| --- | --- |
| `fluid forge` with an API-key provider (`--llm-provider openai`, `anthropic`, `gemini`, `ollama`), `fluid forge data-model` with an API-key provider (`--llm-provider openai|anthropic|gemini|ollama`), the `fluid ai setup` provider wizard (not `--clear` or `--source`), the `fluid init` hand-off to AI, `--agent-loop` | `litellm` (alias `ai`) |
| `fluid mcp serve`, `fluid mcp output-port serve`, `fluid scaffold-ide` | `mcp` |
| `OPENLINEAGE_URL` set on `fluid apply` through the OpenTofu engine, or on an acquisition build | `lineage` |
| A native AWS plan that must resolve the account id (a contract that declares orchestration), live AWS reads, the Glue catalog import blocks of `apply` | `aws` |
| `litellm` and `mcp` together, the AI and MCP packages a 0.27.0 base install had | `standard` |

`[dev]` and `[all]` include all three. The Docker image profiles already install `[standard]` and `[lineage]`.

**The CLI stops before it does any work.** An explicit `--llm-provider` naming an API-key provider (`fluid forge`, `fluid forge data-model`, `--agent-loop`), the `fluid ai setup` wizard and the MCP commands (`mcp serve`, `mcp output-port serve`, `scaffold-ide`) print the exact `pip install` line and exit 1, with no traceback. `--llm-model` alone resolves to the provider saved with `fluid ai setup`, and to `ollama` when none is saved. For AI forge the check runs before the interview reads any context or memory, and before the `fluid ai setup` wizard reads the OS keyring or asks for a key. The forge message names `--llm-provider claude-code` (your Claude Code login) and `--template starter`; the `--agent-loop` message names only `--template starter`; `ai setup` and `init` name `claude-code`, `codex`, `cursor`, `kiro`, `mcp-sampling` and `--template starter`. Only Claude Code needs no setup of its own: `codex`, `cursor` and `kiro` reuse their own CLI login or key, and `mcp-sampling` runs inside `fluid mcp serve`, which needs `[mcp]`. `fluid forge data-model` with no provider flags runs offline. `fluid init` does not exit 1 for a missing extra: its AI hand-off prints the line and the options, then continues in template mode (it picks Claude Code if `claude` is on `PATH`). Since 0.30.0 it does exit 1 in one case: with litellm installed and keys for two or more providers set, with no provider named, the AI path stops instead of writing a template ([forge-cli #857](https://github.com/Agenticstiger/forge-cli/pull/857); see [Changes in 0.30.0](#changes-in-0-30-0)). Bare interactive `fluid forge` with no provider uses Claude Code when it is installed, and otherwise prints the hint and offers guided mode. Template and blank forge are unchanged. `fluid scaffold-ide` writes nothing without `mcp`, because every entry it writes launches `fluid mcp serve`.

```text
❌ The MCP server needs mcp, which is not installed.

    pip install 'data-product-forge[mcp]'
[ERR_MCP_SDK_UNAVAILABLE]
```

**Lineage is the one that does not stop.** Lineage is emitted only by `fluid apply` through the OpenTofu engine and by acquisition builds; a native local apply never emits it. Without `lineage`, those print one warning naming the extra on the console (and log it) and carry on without sending events.

**AWS needs `aws`.** boto3 used to arrive through litellm. Without it, a native AWS plan that cannot resolve the account id fails with `The AWS account id could not be resolved: boto3 is not installed, so sts:GetCallerIdentity cannot be called`, followed by the install line, instead of the misleading bucket-name error it used to give. Only a contract that declares orchestration (`orchestration.schedule`, `triggers` or `tasks`) reaches that plan; other contracts skip it. `fluid apply` without boto3 instead warns that the Glue catalog import blocks are omitted. Setting `AWS_ACCOUNT_ID` avoids the lookup.

`fluid doctor` no longer reports a configured provider as ready when litellm is missing; its Next steps panel names the extra.

**Before you move,** put the extra in `FLUID_PACKAGE_SPEC` in CI, or in your own install step.

### Pins that changed with it

*(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* The `mcp` extra now needs `mcp>=1.30,!=2.0.*,!=2.1.*,<3.0` (it was `mcp>=1.22`), because earlier releases have published advisories, among them an SSE session that was not bound to the principal that opened it; `fluid mcp output-port serve` uses that transport. The `litellm` extra excludes litellm 1.107.0, a malicious release since removed from PyPI (MAL-2026-2144).

### The dependency list now matches the imports

*(since 0.28.0, [forge-cli #829](https://github.com/Agenticstiger/forge-cli/pull/829))* `typing-extensions` and the Windows-only `colorama` leave the base install, because nothing imports them (`pydantic` and `click` still bring them where needed). `anyio` is named in it. The `[gcp]` extra drops `google-auth-oauthlib` and `google-cloud-iam`. The GCP project-access probe, which is the one user of `google-api-python-client` (still not in `[gcp]`), reports "not checked" when that package is absent, where it used to report "no access". `fluid odcs validate --roundtrip` needs `deepdiff`, which now belongs to the `[odcs-strict]` extra; a missing one says so.

### A project `.env` can no longer configure the embedded Debezium Server

*(since 0.28.0, [forge-cli #833](https://github.com/Agenticstiger/forge-cli/pull/833))* If you set any of these in a project `.env`, `.env.<environment>` or `.env.local`, move it to the shell or the CI job: it is ignored now, with the usual warning. The names are `DEBEZIUM_*`, `QUARKUS_*`, `SMALLRYE_*` and `MP_CONFIG_*` in the forms SmallRye Config matches, `JDK_JAVA_OPTIONS`, `JAVA_OPTS`, `JAVA_HOME`, and the launcher's `EXTRA_CONNECTOR`, `JMX_HOST`, `JMX_PORT`, `JMX_EXPORTER_PORT`, `JMX_EXPORTER_CONFIG` and `OTEL_JAVAAGENT_*`. See [Project dotenv trust](./advanced/project-dotenv-trust.md).

### Iceberg sink `catalogAuth` checks are stricter

*(since 0.28.0, [forge-cli #828](https://github.com/Agenticstiger/forge-cli/pull/828) and [#830](https://github.com/Agenticstiger/forge-cli/pull/830))* On a Kafka Connect or embedded Debezium build with `sink.catalogAuth`, `fluid validate` and the run's preflight now refuse a catalog or token endpoint at a cloud metadata address (AWS, GCP, Oracle and Alibaba, IPv6 and NAT64 forms included) even when you list it, and a catalog URL that holds `${`, starts with `env:` or holds a control character, wherever it is set (`binding.location.uri`, `iceberg_catalog_overrides`, the `iceberg.*` keys of `sink_connector_config` except `iceberg.kafka.*`, `server.sink.config`). A build without `catalogAuth` is unchanged. See [Operator allowlists](./advanced/source-aligned-acquisition.md#operator-allowlists) and [Network safety](./advanced/network-safety.md).

### Databricks tables get tags and comments

*(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* `fluid apply` writes the table comment and column comments from the contract (on a table a dbt build writes, the comments stay dbt's), and every Databricks table gets the product's identity tags (`fluid_product_id`, `fluid_layer`, `fluid_owner_team` and others), which count toward Unity Catalog's 50 tags per securable together with your labels. A contract that used to apply may now be refused: a label that becomes one of those keys (`databricks-tag-collision`), a tag value over 256 characters (`databricks-tag-value-too-long`), more than 1,000 column tags on a table (`databricks-tags-too-many`), and a description holding a backslash or `${` (`databricks-comment-unsafe`). A table is certified through Unity Catalog's `system.certification_status`: `certified` when the label `certification: certified` is set, `deprecated` when `lifecycle.state` is `deprecated`; any other value of the label is refused (`databricks-certification-invalid`). Setting it needs the ASSIGN permission on that governed tag for the deploy identity (from Databricks' documentation; not verified on a live workspace), and the plan names the tables. After a load, *(since 0.28.0, [forge-cli #835](https://github.com/Agenticstiger/forge-cli/pull/835))* the bronze landing deletes the local masked Parquet copy under `.fluid/staging/<build>/` and fails the run if it cannot. See [Databricks](./providers/databricks.md).

### Other changes

- *(since 0.28.0, [forge-cli #840](https://github.com/Agenticstiger/forge-cli/pull/840))* For a local-provider deployment, `fluid publish` reports a relative `location.path` anchored at the contract's directory, so the Command Center gets the file the engine writes. The contract itself is unchanged.
- *(since 0.28.0, [forge-cli #835](https://github.com/Agenticstiger/forge-cli/pull/835))* `fluid generate iac` prints the reason, fix and doc of a sovereignty refusal, as `fluid apply` does.
- *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* The CLI prints install hints as written, and masks GitHub, Anthropic and OpenAI keys, JWTs and `password=...` pairs in the error text it prints.
- *(since 0.28.0, [forge-cli #836](https://github.com/Agenticstiger/forge-cli/pull/836))* `fluid --help` and each command import only the module of the command being run: about 300 modules on a bare install instead of about 857. The command list and every help line are unchanged.
- *(since 0.28.0, [forge-cli #832](https://github.com/Agenticstiger/forge-cli/pull/832))* Nine internal modules that nothing imported are removed: `fluid_build.logging_utils`, `fluid_build.cli.init_samples`, `fluid_build.copilot.schemas.table_metadata`, `fluid_build.providers.local.ducksql`, `.mocks` and `.samples`, and `fluid_build.runtimes.dataform_gcp`, `.dbt_bigquery` and `.dbt_duckdb`. No command or contract behaves differently. It matters only to code that imported one of them directly.


## Changes in 0.29.0

These changes to AI authoring can change what a script, a CI job or an IDE agent sees.

### Which provider and which key

- *(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* **A run with nothing configured and no terminal picks an LLM.** It uses a running local Ollama, else the first coding-agent CLI on `PATH`, where it used to fall back to `gemini`. Name the provider to keep a job from picking one. See [When nothing is configured](./advanced/llm-providers.md#when-nothing-is-configured).
- *(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* **No `gemini` fallback.** When nothing selects a provider, forge stops with `copilot_no_llm_provider` and says why. It used to fall back to `gemini`, and sent `FLUID_LLM_API_KEY` there whatever key it was. Pass `--llm-provider`, set `FLUID_LLM_PROVIDER` or the key of exactly one provider, or save a provider with `fluid ai setup`. See [No LLM provider is selected](./advanced/production-troubleshooting.md#no-llm-provider-is-selected).
- *(since 0.29.0, [forge-cli #854](https://github.com/Agenticstiger/forge-cli/pull/854))* **Runs without a terminal use the provider `fluid ai setup` saved**, with its model and Ollama host, and `fluid doctor` walks the same ladder. A saved coding agent is passed over when a run states an endpoint or a model, or runs the agent loop. See [Which provider a run uses](./advanced/llm-providers.md#which-provider-a-run-uses).
- *(since 0.29.0, [forge-cli #853](https://github.com/Agenticstiger/forge-cli/pull/853))* **`FLUID_LLM_API_KEY` goes only to a provider you name.** A job that used it with a provider forge picked, such as a running Ollama or the provider of the one key variable set, now sends that provider's own key, or none, and forge warns. Name the provider: `--llm-provider <name>` or `FLUID_LLM_PROVIDER=<name>`. See [Which key a provider gets](./advanced/llm-providers.md#which-key-a-provider-gets).
- *(since 0.29.0, [forge-cli #853](https://github.com/Agenticstiger/forge-cli/pull/853))* **A project `.env` endpoint for OpenAI, Anthropic, Gemini or GitHub Models needs the provider's own key beside it.** `FLUID_LLM_API_KEY` no longer pairs it, and interactive setup no longer copies your saved key over the project's key. See [LLM endpoints in a project file](./advanced/project-dotenv-trust.md#llm-endpoints-in-a-project-file).
- *(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* **`claude -p` no longer reads your Claude Code settings.** Authentication kept there (an `apiKeyHelper`, or Bedrock or Vertex variables in `settings.json`) must come from the shell environment. See [Claude Code](./advanced/llm-providers.md#claude-code).

### Ollama

- *(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* **Ollama calls reach the daemon.** They go to `--llm-endpoint`, else `OLLAMA_HOST`, else `localhost:11434`, and a remote `OLLAMA_HOST` is honoured. See [The Ollama endpoint](./advanced/llm-providers.md#the-ollama-endpoint).
- *(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* **`OLLAMA_HOST` may name any machine everywhere.** The probe for a running Ollama, the default-model pick and `fluid ai setup` no longer swap a non-local host for `localhost`, and `fluid ai test --endpoint` takes an Ollama address on any host.
- *(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* **Forge looks for Ollama models where it sends the call.** With `--llm-endpoint` or `FLUID_LLM_ENDPOINT`, the default-model pick and the model check ask that daemon, and each `--tiered` stage calls it. A `user:password@` in the address goes as basic auth to the call and to the model lookups. See [One address for every Ollama read](./advanced/llm-providers.md#one-address-for-every-ollama-read).

### `fluid forge --agent`, `fluid ai test` and provider code

- *(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* **`fluid forge --agent` honours the AI flags.** With `--llm-provider`, `--llm-model`, `--llm-endpoint` or `--context`, it authors with forge's AI instead of writing the blank TODO contract, and a failed generation exits non-zero. See [Headless agent mode](./cli/forge.md#headless-agent-mode).
- *(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* **In AI mode, `fluid forge --agent` reports the contract for any `--target-dir`.** See [Headless agent mode](./cli/forge.md#headless-agent-mode).
- *(since 0.29.0, [forge-cli #854](https://github.com/Agenticstiger/forge-cli/pull/854))* **`fluid forge --agent` stdout is JSON Lines only.** Panels, other output and the missing-extra message go to stderr.
- *(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* **`fluid ai test` probes the real call.** A rejected key exits `3`, a model the provider does not have exits `4`, and other failed calls exit `5`. See [`ai test`](./cli/ai.md#ai-test).
- *(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* **`LlmProvider.list_available_models` takes an `endpoint` keyword**, the address the call will go to. Forge passes it only when an endpoint is stated, so code that subclasses `LlmProvider` and overrides the method with two arguments keeps working until then. With an endpoint stated and the model check on (`--require-llm`, `--tiered` or `FLUID_LLM_MODEL_PREFLIGHT`), the check fails with `copilot_llm_model_preflight_failed`; add the keyword to avoid it.

## Changes in 0.30.0

These changes shipped in 0.30.0. The first can stop a plan that used to pass: read it before you upgrade a pipeline.

### `fluid plan` checks sovereignty by default

*([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* `fluid plan` now refuses a contract that `fluid validate` refuses for its sovereignty policy. It exits 1 with `ERR_SOVEREIGNTY_VIOLATION` and writes no plan. Up to 0.29.0 plain `fluid plan` wrote a plan for such a contract and exited 0; only `--check-sovereignty` checked. Under `enforcementMode: strict`, the schema default, the refused contracts include one with a binding outside `allowedRegions`, in another jurisdiction, or on AWS, GCP, Azure or Databricks with no region declared. In every mode they include one with a binding in a region listed in `deniedRegions`.

- **A plan step can now fail.** Before you upgrade, run `fluid validate` on each contract: the sovereignty errors it reports are the ones `plan` now refuses. To write the plan anyway, pass `--no-check-sovereignty`. It prints a warning and logs a WARNING (`sovereignty_check_skipped`), and `fluid apply` keeps its own checks.
- **A failing plan stage writes no plan file.** The pipelines `fluid generate ci` writes already pass `--check-sovereignty`. On 0.29.0 a failing stage still wrote `plan.json`; now it writes none, and a file an earlier run left at `--out` stays as it was. A provider hook that reports nothing no longer passes a contract `fluid validate` refuses, because the same check runs first.

See [Sovereignty gate](./cli/plan.md#sovereignty-gate-since-0-15-0).

### Databricks

- *([forge-cli #865](https://github.com/Agenticstiger/forge-cli/pull/865), since 0.30.0)* **A Databricks expose with `semantics` now gets a metric view, and the apply needs `databricks-sdk`.** `fluid apply` creates `<table>_semantic_model` beside the table. Without `pip install 'data-product-forge[databricks]'`, the apply is refused before anything is applied. A `semantics` block the view cannot hold (a derived metric, say) now fails `fluid validate` for a Databricks binding: express it as a ratio, or remove it. See [Metric views](./providers/databricks.md#metric-views).
- *([forge-cli #873](https://github.com/Agenticstiger/forge-cli/pull/873), since 0.30.0)* **A schema the contract stops using is now destroyed, not left failing the apply.** When a table moves to another schema or a schema's last expose is removed, `fluid apply` drops the metric views and the mask and row filter functions this product made there, when the deploy identity owns them, so OpenTofu can destroy the schema. Anything else the schema holds is named and left. `--mode dry-run` lists the drops and runs none. See [A schema the contract stops using](./providers/databricks.md#a-schema-the-contract-stops-using).
- *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* **Unity Catalog tag values are written as the contract states them.** A tag value is now the contract's text less surrounding whitespace. Up to 0.29.0 it was the GCP label slug: lower-cased, with each character other than a letter, a digit, `_` or `-` turned into `-`, and cut at 63 characters. So `fluid_jurisdiction` is `US` where it was `us`, and `fluid_regulation` is `GDPR, CCPA` where it was `gdpr_ccpa`. Tag keys are unchanged, and so are GCP labels and AWS tags. See [Governance tags](./providers/databricks.md#governance-tags).
  - **The next `fluid apply` updates the tags in place.** The plan shows each changed tag as `~`. Nothing is replaced or destroyed, and no `--allow-data-loss` is needed. Until that apply, `fluid verify` reports each old value as a changed tag (`CRITICAL`). On Databricks Free Edition, a product carrying the old values planned `+0 ~17 -0`.
  - **A value over 256 characters is refused** as `databricks-tag-value-too-long` by `fluid validate`, `fluid generate iac` and `fluid apply`. Up to 0.29.0 it was cut to 63 characters. Shorten the value before you upgrade.
  - **Anything that reads a tag value sees the new text**, for example a query on `information_schema.table_tags` that matches `'us'`.
- *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* **`fluid apply --mode amend-and-build` on Databricks runs each dbt job build now, and waits for it.** Up to 0.29.0 it only provisioned the job, so a manual job never ran. A pipeline that applies with `amend-and-build` or `replace-and-build` now waits for each run, up to `FLUID_DATABRICKS_RUN_TIMEOUT_SECONDS` (by default an hour, or the job's own limits plus 15 minutes), and fails when a run fails. It needs `databricks-sdk`: without `pip install 'data-product-forge[databricks]'`, the apply is refused before anything is applied. To provision a job without running it, apply with `--mode amend`. See [Running the job from `fluid apply`](./providers/databricks.md#running-the-job-from-fluid-apply).
- *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* **A Databricks expose with a freshness or completeness SLO turns on data quality monitoring at the next `fluid apply`.** A contract that already states `qos.freshnessSLO`, `qos.completenessTarget`, an `observability.defaultSLIs` freshness or completeness block, or a `contract.dq.rules` entry of type `freshness`, `completeness` or `anomaly_detection` gets a `databricks_data_quality_monitor` on the schema it owns. Its scans run on serverless compute, billed as `DATA_QUALITY_MONITORING`. On Databricks Free Edition, expect them to count toward the daily compute quota (not measured), and a workspace over it stops all compute for the rest of the day. If Databricks refuses the monitor (it documents that monitoring needs serverless compute and `MANAGE` on the schema or its catalog), the apply now fails after the tables are created. To keep an expose unwatched, set `contract.dq.monitoring.enabled: false` on it. See [Data quality monitoring](./providers/databricks.md#data-quality-monitoring).
- *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* **A Databricks dbt job runs the contract's `dq.rules` as dbt tests at the next `fluid apply`, and a rule that cannot run is refused.** Up to 0.29.0 the job ignored these rules, and `fluid validate` accepted them whatever they said. The upload now gains the generated test files, one or more per rule, in a `fluid_dq/` folder under the first of the project's `test-paths`, and `dbt build` runs each test right after its model. A rule of severity `critical` or `error` that fails now fails the run, skips the models below it, and fails the `--mode amend-and-build` apply that started it. A `warn` or `info` rule is reported and does not. Before you upgrade, run `fluid validate` on each contract. On an expose a Databricks dbt job writes, it now refuses a `drift_detection` rule, an `anomaly_detection` rule on an expose with monitoring turned off, a `valid_values` rule with no allowed values, a rule that names a column the schema does not declare, a build whose `repository` is a Git URL while an expose it writes has rules, and a project that already holds a test with a rule's name, or a file at the path of a generated test (`<test path>/fluid_dq/<model>/<name>.sql`). To keep a rule from failing runs, set its `severity` to `warn`. See [Contract rules as dbt tests](./providers/databricks.md#contract-rules-as-dbt-tests).

### Other changes

- *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* Logs and printed errors no longer mask a fully qualified name such as `catalog.schema.table`: `fluid apply` printed `databricks.load table=***REDACTED***`, and now prints the table's name. A JWT or JWE is still masked, recognised by its JOSE header (a first part that decodes to a JSON object). `redact_secret_text()` no longer takes the `keep_dotted_names` keyword, so code that passes it gets a `TypeError`.
- *([forge-cli #857](https://github.com/Agenticstiger/forge-cli/pull/857), since 0.30.0)* **Keys for two or more providers stop the run, even with Ollama running.** With `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` both set (or one provider's key and `OLLAMA_HOST`) and nothing naming a provider, a run without a terminal used a running local Ollama, and interactive setup used the first key it found. Forge now stops with `copilot_no_llm_provider` and names the keys, without asking Ollama. `fluid ai test` and `fluid doctor` say the same, and `fluid init`'s AI path exits 1 where it used to write a template. A `fluid ai setup` choice and a single keyring key still come first, and `GEMINI_API_KEY` with `GOOGLE_API_KEY` is one provider. Pick one with `--llm-provider` or `FLUID_LLM_PROVIDER`. See [No LLM provider is selected](./advanced/production-troubleshooting.md#no-llm-provider-is-selected).

## Changes in 0.30.1

`0.30.1` fixes one regression of `0.30.0`. Use `0.30.1`, not `0.30.0`.

| Change | What to do | How to check |
|---|---|---|
| `fluid validate --strict` no longer fails a dbt-built Databricks product that describes its tables. `0.30.0` warned on every Databricks expose a dbt build writes when the contract has a table or column description, because dbt's `CREATE OR REPLACE` sets the comments and `fluid apply` sets none. `--strict` turned that warning into an error, so stage 2 of the generated pipelines (`VALIDATE_STRICT` defaults to true) failed for every such product. The message is now a note with the same text | Upgrade to `0.30.1`, not `0.30.0` | `fluid validate --strict` passes. The note is under "Validation Notes:", `--format json` lists it under `notes`, and a bundle reports it as an `info` issue |

## Changes in 0.31.0

These changes are in 0.31.0. Several remove a command, flag, tool or variable: read them before you upgrade a pipeline.

*(since 0.31.0, [forge-cli #879](https://github.com/Agenticstiger/forge-cli/pull/879))*

- **`fluid mcp output-port serve --transport http` speaks MCP Streamable HTTP at `/mcp`. The HTTP+SSE endpoints `/sse` and `/messages/` are gone.** The MCP specification deprecated HTTP+SSE in its 2025-03-26 revision. Point each client at `http://<host>:<port>/mcp` and set its transport to Streamable HTTP, `--transport http` in `claude mcp add` for example. A client still set up for SSE fails: `/sse` answers 404 once a request passes auth, and at `/mcp` its `GET` gets 400 (`Missing session ID`). Behind the shipped proxy templates the URL becomes `https://<your domain>/mcp`, and their settings for streamed responses stay as they are.
- **An MCP server without auth no longer listens beyond loopback.** A `--host` other than `127.0.0.0/8`, `::1` or `localhost` now stops at startup, with exit 2 and the fix, when auth is off: the default `shared-token` mode with no `FLUID_MCP_AUTH_TOKEN`, `jwt` without its three settings, or `FLUID_MCP_AUTH_MODE=none`. Up to 0.30.1 the output port warned and served. Off loopback, a shared token must also be at least 32 characters: `openssl rand -hex 32` makes one.
- **Without auth, a request's `Host` must be `127.0.0.1`, `localhost` or `[::1]` (or the bound address) with a port, or it gets 421.** So a gateway behind a reverse proxy that forwards its public name needs `FLUID_MCP_AUTH_TOKEN` (or `jwt`) set on the gateway itself.
- **A browser request from a page not served from this machine gets 403**, with or without auth: an `Origin` that is not `http` or `https` on a loopback host, `Origin: null` included. With auth off, the `Origin` must also be `127.0.0.1`, `localhost` or `[::1]` (or the bound address) with a port. Clients that are not browsers send no `Origin` header and are not affected.
- **`fluid mcp serve` gains `--transport http`**, which serves the authoring tools the same way, by default at `http://127.0.0.1:8766/mcp`. stdio stays the default. See [Serve over HTTP](./cli/mcp.md#serve-over-http).

*(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))*

- **`fluid validate --strict` fails on placeholder emails, starter-template values and TODO markers, on an SDP build that joins, and on an SDP that consumes a product whose type the workspace cannot read.** Each is a new warning, so `fluid validate` without `--strict` still passes. A CI job that runs `--strict`, stage 2 of a generated pipeline among them, now fails on a contract that still has an owner email at `example.com` or `company.com`, a `TODO`, or the values of an unedited template: a contract scaffolded from a template (`fluid init --quickstart`, `fluid init --template`, `fluid forge --template`) has a placeholder owner email until you edit it. Replace each value with the real one, or delete an optional key such as `metadata.owner.email`. See [Placeholders and starter values](./cli/validate.md#placeholders-and-starter-values) and [What an SDP does not do](./cli/validate.md#what-an-sdp-does-not-do).
- **`fluid validate --format json` adds `issues`, with a code, a JSON pointer, a fix and an example for each finding.** It is there only when there is a finding, and `errors`, `warnings` and `notes` are unchanged. A bundle's `CONTRACT-RULE` findings gain `rule`, `pointer`, `fix`, `example` and `docs_url`. See [Finding codes and `issues`](./cli/validate.md#finding-codes-and-issues).

*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))*

- **`fluid forge` AI mode runs on the four FLUID Agent Skills, and the embedded copilot is removed.** With a coding agent and a terminal, forge opens the agent in the workspace with the skills loaded; with no terminal, it drives Claude Code headless, and Codex, Cursor and Kiro take the one-call path. Without a coding agent, it makes one LLM call with the skills' text and sends `fluid validate --offline` errors back, for at most 3 attempts. AI mode no longer overwrites a contract: use `--refine` to change one. A run with no terminal needs `--context`, and `--forge-agent-mode` defaults to `agentic`. See [AI mode in 0.31.0](./cli/forge.md#ai-mode-in-0-31-0).
- **`fluid memory`, `fluid mission`, `fluid stats --judge`, `fluid init --agent`, `fluid init --show-work` and 30 `fluid forge` flags are removed.** A command that still passes one exits 2, with `unrecognized arguments`, or with `invalid choice` for the word after a flag that took a value. Take it out: [Removed flags](./cli/forge.md#removed-flags) lists each forge flag with what to use instead. `fluid forge --no-memory` is still accepted and ignored.
- **`fluid mcp serve` loses five tools.** `forge_run`, `forge_from_source`, `score_contract_quality`, `enrich_contract_suggestions` and `search_semantic_memory` are removed, and so is `--llm-provider mcp-sampling`. Take them out of `--allow-tools` and `--deny-tools` lists and agent instructions. See [Authoring tools](./advanced/mcp.md#authoring-tools).
- **The store's `postgres` and `vector` backends and the `[vector]` extra are removed.** `FLUID_STORE_BACKEND=postgres` or `vector` logs a warning and uses the file store, and `fluid doctor` asks you to unset it. Drop `[vector]` from install specs.
- **Variables only the copilot read are ignored**, among them `FLUID_PROMPT_PROFILE`, `FLUID_PROMPT_OVERLAYS`, `FLUID_AGENT_WEB_TOOLS`, `FLUID_FORGE_AUTO_RESUME`, `FLUID_INTERVIEW_LEGACY` and `FLUID_LLM_FALLBACK_CHAIN`. [Environment variables](./advanced/environment-variables.md) marks each one.
- **`fluid forge data-model` is unchanged.** Every subcommand and flag stays, `--tiered` and the routing-model flags included, and so does `fluid stats --json`. Command Center's `from-intent` path, with `--deterministic` or `--llm-provider`, runs on them as before.

*(since 0.31.0, [forge-cli #884](https://github.com/Agenticstiger/forge-cli/pull/884))*

- **`fluid mcp serve` reads source catalogs with one tool, `source_catalog`, and serves 7 tools.** `list_source_adapters`, `list_source_tables`, `inspect_source_table`, `list_source_lineage` and `list_source_glossary` are now `source_catalog` with `kind` set to `adapters`, `tables`, `table`, `lineage` or `glossary`. The other arguments keep their names, and no alias keeps the old tool names: rename the calls in agent instructions and scripts. Every result names its `kind`, and a `table` or `lineage` result now sits under it, as in `{"kind": "table", "table": {...}}`. A result is `concise` unless the call asks for `"response_format": "detailed"`, which returns every field, as the five tools did. See [`source_catalog`](./advanced/mcp.md#source-catalog).
- **An unknown tool name in `--allow-tools` or `--deny-tools` stops `fluid mcp serve` with exit 2.** A name that is not a tool now fails at startup: a typo, one of the five tools, or a tool that [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881) removed. In 0.30.1 those tools were still served, and a typo was ignored. Replace the five names with `source_catalog`. An IDE config that an older `fluid scaffold-ide` wrote lists the five old tools under `autoApprove`, so the client does not auto-approve `source_catalog`: add it to the list by hand, or run `fluid scaffold-ide --force`, which writes the scaffold's files again over any edits. See [Access controls](./cli/mcp.md#access-controls).
- **A result estimated at more than 6,000 tokens comes back as a resource.** The call returns a short envelope and a `resource_link` to `fluid://artifacts/<id>`, which the client reads with `resources/read`. Over stdio the envelope also names a file holding the same JSON. A client that reads only a result's text sees the envelope where it used to see the result. `FLUID_MCP_INLINE_TOKEN_LIMIT=0` keeps every result inline. See [Large results](./advanced/mcp.md#large-results).
- **A catalog listing with a scope now works through an MCP client.** On MCP SDK 2.x, `list_source_tables` (now `source_catalog` with `kind` set to `tables`) and a scoped `list_source_glossary` failed with `Error executing tool` for an ordinary scope such as `{"database": "DB", "schema": "SALES"}`: the server sent the scope's unset `tables` back as `null`. Unset fields are now left out.

*(since 0.31.0, [forge-cli #887](https://github.com/Agenticstiger/forge-cli/pull/887))*

- **An unknown tool name in `--allow-tools` or `--deny-tools` stops `fluid mcp output-port serve` with exit 2.** The check runs before either transport binds, as it does for `fluid mcp serve`. In 0.30.1 a mistyped name was accepted: a deny list denied nothing and the tool stayed callable, and a mistyped allow list served fewer tools without a word. The tools are `describe`, `query`, `query_sql` and `sample`, and matching is exact and case-sensitive. Fix the name in the launcher script or IDE config that starts the gateway. See [`serve` flags](./cli/mcp.md#serve-flags).

*(since 0.31.0, [forge-cli #888](https://github.com/Agenticstiger/forge-cli/pull/888))*

- **`FLUID_TELEMETRY`, `DO_NOT_TRACK` and `telemetry.enabled` in `~/.fluid/config.yaml` do nothing.** The UX telemetry and its consent are removed, and nothing emits the `forge.invocation` span fields. `fluid doctor --env` no longer lists the two variables or prints the telemetry line, and `fluid doctor --env --json` is `{"env": [...]}` without the `telemetry` key. A script that reads that key gets nothing: stop reading it.
- **`FLUID_COPILOT_AGENT_LOOP` no longer stops forge from picking a saved or detected coding agent.** The variable does nothing, like `FLUID_COPILOT_FORCE_INTERVIEW`, `FLUID_COPILOT_JUDGE`, `FLUID_COPILOT_SELF_EVAL` and `FLUID_COPILOT_SEMANTIC_MEMORY`, which nothing reads either. Drop all of them from env files and CI settings.

*(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))*

- **A plain `fluid apply` on the native engine (`local`) runs what the gates checked.** It runs the copy of the digest-verified `plan.json`, or of the schema-checked contract, and does not read the file again. A file rewritten between those checks and the run no longer changes what runs. A `plan.json` edited before the run was already refused with `apply_plan_digest_plan_tamper`.
- **`fluid verify --strict` fails a run that verified nothing.** When every expose was skipped, because no verifier covers its binding (an AWS bucket, a GCS bucket, a Kafka topic) or because it is a reference-only table that its external pipeline has not built yet, the run printed `Match: 0`, `Mismatch: 0` and `Error: 0` and exited `0`. It now exits `1`, names the exposes it skipped and why, and says how to relax the gate. `--fail-on-warning` fails the same way. A run that verified at least one expose only reports its skips, as before. A generated pipeline runs stage 9 with `--strict`, so the pipeline of a product that forge-cli cannot verify, and the first run of a reference-only deploy, stays red until a table exists. If the skip is expected, pass `--warn-only` on a direct call, or set `VERIFY_STRICT=false` in the pipeline. See [When nothing was checked](./cli/verify.md#when-nothing-was-checked) and [Stage 9 on a fresh deploy](./cli/ship.md#stage-9-on-a-fresh-deploy).

*(since 0.31.0, [forge-cli #891](https://github.com/Agenticstiger/forge-cli/pull/891))*

- **A contract that pins `sovereignty.jurisdiction` starts `fluid mcp output-port serve --transport http` only with JWT auth that maps a claim to `jurisdiction`.** In 0.30.1 it also started under `shared-token`, under `jwt` without its issuer, audience or JWKS URL, and under a `FLUID_MCP_JWT_CLAIM_MAPPING` that maps the claim away, then denied every call as `missing-caller-jurisdiction`. Each now exits 2 before it listens and says why. Such a gateway answered no call, so nothing that worked stops working: switch it to `FLUID_MCP_AUTH_MODE=jwt`, or set `sovereignty.crossBorderTransfer: true` if the data may leave. See [Caller-jurisdiction enforcement](./advanced/mcp.md#caller-jurisdiction-enforcement-since-0-15-0).

*(since 0.31.0, [forge-cli #906](https://github.com/Agenticstiger/forge-cli/pull/906))*

- **`fluid validate --strict` fails on two new warnings about dbt MetricFlow names**: a dimension with the name of an entity or another dimension of its expose, and a name that is a dimension of one expose and an entity of another, which `dbt parse` rejects whenever the project declares a metric. Rename one of the two. See [Names dbt MetricFlow holds once](./concepts/semantic-layer.md#names-dbt-metricflow-holds-once).
- **A contract that `fluid forge data-model` writes with one expose per dataset gives each relationship's foreign entity to its `from` expose only.** Every expose used to get the foreign entity of every relationship, most of them on a column the expose does not have, and `fluid generate transformation` exported them to dbt. Forge the contract again, then generate its dbt project again.
- **`fluid generate transformation` reads a `semantics` collection that is not a list as empty, with a warning**, where it stopped with a `TypeError`.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))*

- **BREAKING: `tofu` runs with an environment allowlist, not a copy of your environment.** `fluid apply`, `fluid plan --tofu`, `fluid diff`, `fluid verify --state-drift` and `fluid generate iac --validate` pass `tofu` the process basics, proxies and CA bundles, OpenTofu's settings by name plus `TF_TOKEN_*`, `TOFU_CLI_PATH` and `GITHUB_OUTPUT`, the credential families of the plugin (`AWS_`, `GOOGLE_`, `SNOWFLAKE_`, `DATABRICKS_` and the others), and the cloud of the state backend and of the encryption key. `TF_CLI_ARGS*`, `TF_VAR_*`, `TF_ENCRYPTION`, `TF_INPUT` and `TF_REATTACH_PROVIDERS` no longer pass, and neither do model keys such as `GOOGLE_API_KEY` or `AZURE_OPENAI_API_KEY`. A job that set one of them to change what `tofu` does stops doing so: a `tofu_env_dropped` warning names the variables. An IaC plugin that lives outside forge declares what its provider reads in `credential_env_vars` and `credential_env_prefixes`. See [What `tofu` gets from the environment](./cli/apply.md#what-tofu-gets-from-the-environment).
- **BREAKING: `PipelineConfig.oidc_provider` and `generate_pipeline_template(oidc_provider=)` are replaced by `cloud_auth`.** No CLI flag ever set them, so their OIDC steps never reached a generated pipeline, and the Azure login step went with them. Code that calls the library passes `cloud_auth`, a tuple of `aws`, `gcp`, `snowflake`, `databricks` and `openbao`, which `fluid generate ci` fills from the contract. See [Keyless cloud login](./advanced/operating-in-ci.md#keyless-cloud-login).
- **A Databricks run with an OIDC auth type needs `DATABRICKS_CLIENT_ID`.** `github-oidc`, `azure-devops-oidc`, `env-oidc` and `file-oidc` exchange the job's token for the service principal the client id names. forge used to blank it for any type but `oauth-m2m`. See [Credentials](./providers/databricks.md#credentials).
- **New, opt-in: `FLUID_STATE_ENCRYPTION` encrypts the OpenTofu state and saved plan.** Nothing changes until you set it, and it needs OpenTofu 1.13 or newer. See [State and plan encryption](./cli/apply.md#state-and-plan-encryption).
- **New: generated GitHub Actions and GitLab pipelines log in to the cloud with OIDC**, and Snowflake accepts workload identity federation. Regenerate a committed pipeline with `fluid generate ci` and create the cloud-side trust its header lists. See [Keyless cloud login](./advanced/operating-in-ci.md#keyless-cloud-login) and [Workload identity federation](./providers/snowflake.md#workload-identity-federation).

*(since 0.31.0, [forge-cli #909](https://github.com/Agenticstiger/forge-cli/pull/909), [forge-cli #925](https://github.com/Agenticstiger/forge-cli/pull/925), [forge-cli #946](https://github.com/Agenticstiger/forge-cli/pull/946), [forge-cli #949](https://github.com/Agenticstiger/forge-cli/pull/949))*

- **`fluid profile` is a new command.** It reads one expose's records where they live and writes a FLUX profile document of output-checked aggregates, which a Simulation pins by digest. It reads every value and forms every statistic with `flux-stats`, the registry FLUX's fidelity check uses. Nothing that exists changes. The `[profile]` extra adds DuckDB and flux-stats (`>=0.6.0,<0.7`) from PyPI; `fluid profile` says what to install when flux-stats is missing. See [`fluid profile`](./cli/profile.md).

*(since 0.31.0, [forge-cli #951](https://github.com/Agenticstiger/forge-cli/pull/951))*

- **`fluid profile` writes FLUX's `mean/1` statistic for each number column**, so a run checked against the profile can pass `fluxsim verify` and `fluxsim ship`. A profile you wrote before keeps its digest. Written again, it carries `mean/1` and gets a new digest, so pin the new one. `--fractional-bits` sets the grid, 16 by default, and it must equal the fidelity block's `encoding.fractionalBits`. See [The `mean/1` statistic](./cli/profile.md#the-mean-1-statistic).

*(since 0.31.0, [forge-cli #911](https://github.com/Agenticstiger/forge-cli/pull/911))*

- **0.7.7 (preview) contracts can state rules about valid data, and `fluid validate` checks them.** `exposes[].contract.invariants[]` holds checks, derived columns and dependencies, written in FLUID SQL/1. Columns gain `identifierFormat`, `placeholders` and `sharedAttribute`, and relationships gain `sharedColumns`. Every field is optional. A 0.7.7 contract that uses none of them gets no new errors, though it may get notes, which `--strict` never counts. See [Rules about valid data](./concepts/data-rules.md).

*(since 0.31.0, [forge-cli #917](https://github.com/Agenticstiger/forge-cli/pull/917))*

- **`fluid ship` runs the 11-stage pipeline in place of the four-stage macro.** It bundles, validates, generates and validates artifacts, checks drift, plans, applies the reviewed `runtime/plan.json` against `runtime/bundle.tgz`, applies policy and verifies; `--publish` and `--schedule-sync` add stages 10 and 11. A script that runs `fluid ship` now also runs `diff`, `policy-apply` and `verify`, so a drifted target or a failed verify stops it. See [The 11-stage runner in 0.31.0](./cli/ship.md#the-11-stage-runner-in-0-31-0).
- **`validate` and `validate-artifacts` run with `--strict` by default.** A contract with a warning, a placeholder owner email among them, now stops at stage 2. `--no-strict` drops it.
- **`--skip-plan` is removed and exits 2; `--skip-bundle` is accepted and ignored.** Use `--stage` or `--until` to run part of the pipeline.
- **The exit status is ship's own**: 0 passed, 1 a stage failed, 2 ship refused its arguments, 3 a stage failed after apply changed something, 130 interrupted. Through 0.30.1 ship exited with the failing stage's code, which is now in `runtime/ship-report.json`.
- **Ship refuses before anything is written**, with exit 2: an environment name a stage would refuse (it must start with a letter, at most 64 characters), a contract that is missing, symlinked or under a system path, and an unknown stage.
- **A contract outside the current directory runs in its own directory**, so `runtime/` and `dist/` land beside it.

*(since 0.31.0, [forge-cli #928](https://github.com/Agenticstiger/forge-cli/pull/928))*

- **The templates and scaffolds write no stand-in owner email.** The templates bundled for `fluid init` carry none, and `fluid init`, `fluid market --instantiate`, `fluid forge --template`, `fluid product-new` and `fluid import` leave `metadata.owner.email` out rather than write one (`--owner-email` gives one to `fluid init --blueprint` and `--discover`). `fluid init --template csv-basics` and the `fluid market` blueprints' default no longer write the starter team `data-team`. A contract you scaffolded before keeps its placeholder: replace it with the team's real address, or delete it, before `fluid validate --strict`, `fluid ship` or a generated pipeline's stage 2.

*(since 0.31.0, [forge-cli #929](https://github.com/Agenticstiger/forge-cli/pull/929))*

- **`fluid ship` reads the generated pipelines' switches and stage knobs.** A `RUN_STAGE_<N>_<NAME>=false` in the environment switches that stage off, `--stage` included, and `VALIDATE_STRICT`, `VERIFY_STRICT`, `GENERATE_EMIT`, `DIFF_EXIT_ON_DRIFT`, `DIFF_LAST_APPLIED`, `PLAN_HTML` and `POLICY_APPLY_MODE` reach their stage. A job that exports one of them for another tool now changes what ship runs: unset it in that step (for a knob, its flag also beats the variable). After a dry-run apply, stage 8 checks the bindings only when stage 7 is in the pipeline; without it, stage 8 enforces them. See [Stage switches and knobs](./cli/ship.md#stage-switches-and-knobs).

*(since 0.31.0, [forge-cli #941](https://github.com/Agenticstiger/forge-cli/pull/941))*

- **`fluid scaffold-ci` and `fluid generate-pipeline` are removed.** Both exit 2 as unknown commands. Run `fluid generate ci --system <system>` instead (`github`, `gitlab`, `jenkins`, `azure`, `bitbucket`, `circleci` or `tekton`). A script or CI job that calls either one needs the change; `fluid forge --ci <provider>` still writes CI files.

*(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))*

- **`fluid generate ci --complexity` exits 2.** One pipeline shape replaces the four tiers. Drop the flag from scripts and add what the advanced and enterprise tiers carried with `--add security`, `--add compliance` and `--add sbom` (repeatable). See [`fluid generate ci`](./cli/generate.md#fluid-generate-ci).
- **GitHub Actions: the file is `.github/workflows/fluid-pipeline.yml`.** It replaces `fluid-basic.yml`, `fluid-standard.yml`, `fluid-advanced.yml` and `fluid-enterprise.yml`. The old tier files and the old `security.yml` and `compliance.yml` still run until you delete them. `fluid generate ci` and `fluid forge` name each one they find and do not delete it.
- **Give the GitHub environment required reviewers before you regenerate.** An apply (stages 7 to 11) now runs on a push to the default branch, in the environment named after `FLUID_ENV` (`dev` unless you set it). With no reviewers on that environment nothing waits for a person. Settings > Environments is where they go. The other systems have their own gate: see [Operating in CI](./advanced/operating-in-ci.md#what-a-generated-pipeline-runs).
- **The install settings are repository or project variables.** `FLUID_PACKAGE_SPEC`, `FLUID_PIP_INDEX_URL`, `FLUID_PIP_EXTRA_INDEX_URL` and `FLUID_ALLOW_PRERELEASE` are no longer a run-time input on GitHub Actions, GitLab CI, Azure DevOps, Bitbucket or CircleCI. A pipeline that passed one when it started a run now sets it as a variable in the repository or project settings. Jenkins and Tekton still take them as build parameters. On GitLab CI, keep the minimum role to use pipeline variables at Maintainer or No one allowed (Settings > CI/CD > Variables), since the Run pipeline form takes any variable.
- **`--publish-include-env` is removed.** `fluid ship` always passes `--env` to `fluid publish`, so drop `--publish-include-env` and `--no-publish-include-env` from scripts.
- **`fluid forge --ci-complexity` is removed.** Forge asks for the CI provider only, and `.fluid/ci-state.json` records the provider and the add-ons. A file written by an earlier forge still loads.
- **New: `--default-branch BRANCH` names the branch whose pushes apply.** The default is the remote's default branch (`origin/HEAD`), else `main`; GitLab CI reads its own `$CI_DEFAULT_BRANCH`. A pull request or merge request against it, or a manual run on another branch, runs stages 1 to 6 only.
- **`fluid ship` stage 11 writes `runtime/schedule-sync-report.json` when it runs.** See [Stage switches and knobs](./cli/ship.md#stage-switches-and-knobs).

*(since 0.31.0, [forge-cli #897](https://github.com/Agenticstiger/forge-cli/pull/897), [forge-cli #900](https://github.com/Agenticstiger/forge-cli/pull/900), [forge-cli #907](https://github.com/Agenticstiger/forge-cli/pull/907))*

- **BREAKING: three kinds of AWS contract that used to be accepted are refused.** Run `fluid validate` on each AWS contract before you upgrade, because the same checks run at `fluid generate iac` and `fluid apply`.
  - A row filter or a column restriction whose principal also holds a grant that could undo it. `row-filter-unenforceable` or `column-restriction-unenforceable` names the grant. The causes: `SELECT` or `ALL` in `permissionsWithGrantOption` for a filtered role, a read grant to `IAM_ALLOWED_PRINCIPALS`, to the filtered role's account or `:root` ARN, or to an organization, two filters on one role, and a second grant for the same role in another spelling beside a column limit. Principals are compared by IAM identity: the path is dropped and the name is read in lower case. See [Who a grant, a row filter and a column restriction name](./providers/aws.md#who-a-grant-a-row-filter-and-a-column-restriction-name).
  - A contract that plans `iam.bind_glue_database`, `iam.bind_s3_bucket`, `athena.create_view`, `redshift.ensure_schema`, `redshift.ensure_table` or `events.ensure_schedule` fails with `aws-op-not-emitted`. Through 0.30.1 `fluid generate iac` wrote the module without them and `fluid apply` exited 0. Create the view, schema or table in a build step, and for a schedule set `orchestration.schedule` with an engine other than `airflow` or `mwaa`. See [Planned operations the module does not create](./providers/aws.md#planned-operations-the-module-does-not-create).
  - `governance.lakeFormation.admins` is refused in every contract, and `tagDefinitions` unless the contract declares `packaging.containers.lfTagVocabulary: isolated`. Move the admins to your platform's bootstrap state. A product's state used to own the account's Lake Formation settings, and destroying the product left the account with no Lake Formation admin. A product whose state already holds `aws_lakeformation_data_lake_settings` needs care: with `admins` removed, the next apply plans to destroy that resource, which empties the account's admin list. The [data-loss gate](./cli/apply.md#opentofu-data-loss-gate) stops it, because the type is not one of the access grants it exempts. Put the admins in your platform's state first, and then release the resource from the product's state with `tofu -chdir=.fluid/iac/aws/<safe-id> state rm <address>`, as [Packaging modes](./cli/apply.md#packaging-modes) shows for another resource, rather than passing `--allow-data-loss`. See [Account-wide Lake Formation objects](./providers/aws.md#account-wide-lake-formation-objects).
  - Every data cells filter now writes `excluded_column_names`, so a filter that only restricts rows applies on real AWS, where it failed with `Provider produced inconsistent result after apply`. A masked view is built only for a grant that reads, so the later `<table>_masked_N` names of a contract that had a `DESCRIBE`-only grant renumber, and the next apply changes them in state.

*(since 0.31.0, [forge-cli #898](https://github.com/Agenticstiger/forge-cli/pull/898))*

- **New, opt-in: `fluid plan --tofu` saves the OpenTofu plan, and `fluid apply plan.json` runs exactly that plan.** Nothing changes until a pipeline passes `--tofu`. A pipeline that does needs a remote state both jobs share, protected plan artifacts, and a plan role that can write the state and its lock. See [Saving the OpenTofu plan](./cli/plan.md#saving-the-opentofu-plan-tofu) and [The OpenTofu plan is what gets approved](./advanced/operating-in-ci.md#the-opentofu-plan-is-what-gets-approved).

*(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))*

- **The OpenTofu floor is 1.12.0, and `--ensure-opentofu` installs 1.13.9.** A runner with `tofu` 1.6 to 1.11 stops with `tofu X.Y.Z is older than the required minimum 1.12.0`. Upgrade the runner image: `--ensure-opentofu` installs only when no `tofu` is on `PATH`. On 1.11, adding retention to a live GCP table plans an in-place update that BigQuery refuses. The generated module declares `required_version = ">= 1.12"`.

*(since 0.31.0, [forge-cli #901](https://github.com/Agenticstiger/forge-cli/pull/901))*

- **`--state-backend s3://<bucket>/<key>?region=<region>` names the state bucket's region.** Only that exact tail is read as a region, so no existing key changes. After a state move to the provider key, the summary prints the commands that remove the old state object and its lock; forge never deletes state. See [Remote state](./cli/apply.md#remote-state).
- **The Snowflake provider pin moves from `~> 2.0` to `~> 2.23`.** 2.23 adds the `token_file_path` field. The next `tofu init` takes a provider of 2.23 or newer.

*(since 0.31.0, [forge-cli #915](https://github.com/Agenticstiger/forge-cli/pull/915))*

- **A new Glue Iceberg table gets its first metadata from Glue, and an existing table is never replaced.** A table that an earlier release created has no metadata, so Athena still refuses it until you replace it. See [Iceberg tables in Glue](./providers/aws.md#iceberg-tables-in-glue) for the check and the two ways to replace one that is empty.

*(since 0.31.0, [forge-cli #910](https://github.com/Agenticstiger/forge-cli/pull/910), [forge-cli #921](https://github.com/Agenticstiger/forge-cli/pull/921))*

- **The ODCS export mirrors `dq.rules` thresholds.** A FLUID threshold is the share of rows that pass, and ODCS `nullValues`, `duplicateValues` and `invalidValues` count rows that fail. Through 0.30.1 the threshold was copied across, so `threshold: 1.0` with `>=` came out as "at least one null". A full share is `mustBe: 0`, a partial completeness share is the null share as a percentage, `valid_values` is `mustBe: 0`, and a partial uniqueness share is not exported. A rule now lands on the columns it checks. Re-export every contract and re-publish the ones a catalog or a quality engine reads. See [Quality rules in the export](./cli/odcs.md#quality-rules-in-the-export).

*(since 0.31.0, [forge-cli #908](https://github.com/Agenticstiger/forge-cli/pull/908), [forge-cli #914](https://github.com/Agenticstiger/forge-cli/pull/914), [forge-cli #916](https://github.com/Agenticstiger/forge-cli/pull/916), [forge-cli #920](https://github.com/Agenticstiger/forge-cli/pull/920))*

- **Both Data Mesh Manager publish paths send lineage Entropy draws, retire stale contracts and send the archetype.** Publish again to get the product-to-product and source-system edges, the archetype, and the retirement of contracts no port names any more. Retired contracts are never deleted.
- **A product with an upper-case letter in its id is published under a lower-case id by both paths.** The registrar used the id as written. After the first publish the old product stays in Entropy until you delete it there.
- **`fluid publish --target datamesh-manager` refuses plain http to a non-local host** unless `DMM_ALLOW_INSECURE_HTTP=true`, and warns about settings it does not use. See [`fluid datamesh-manager`](./cli/datamesh-manager.md#odps-lineage-and-access-agreements).

*(since 0.31.0, [forge-cli #923](https://github.com/Agenticstiger/forge-cli/pull/923))*

- **One renderer writes every Airflow DAG a contract's `orchestration` section describes.** A DAG id drops `.` and `-` for AWS too, a bare-word schedule such as `daily` is the Airflow keyword for AWS (00:00, where it ran at 02:00), a task with no operator fails closed for every provider, and a value that did not resolve is refused, where it used to render `my-project` or `UNKNOWN_DB`. Regenerate and review each committed DAG. `fluid generate-airflow` is an alias of `fluid generate schedule --scheduler airflow`, and must run from the project directory for a contract with scheduled builds. See [`fluid generate-airflow`](./cli/generate-airflow.md#what-it-writes).

*(since 0.31.0, [forge-cli #902](https://github.com/Agenticstiger/forge-cli/pull/902), [forge-cli #903](https://github.com/Agenticstiger/forge-cli/pull/903), [forge-cli #904](https://github.com/Agenticstiger/forge-cli/pull/904), [forge-cli #912](https://github.com/Agenticstiger/forge-cli/pull/912), [forge-cli #913](https://github.com/Agenticstiger/forge-cli/pull/913), [forge-cli #918](https://github.com/Agenticstiger/forge-cli/pull/918), [forge-cli #927](https://github.com/Agenticstiger/forge-cli/pull/927), [forge-cli #932](https://github.com/Agenticstiger/forge-cli/pull/932), [forge-cli #936](https://github.com/Agenticstiger/forge-cli/pull/936), [forge-cli #938](https://github.com/Agenticstiger/forge-cli/pull/938), [forge-cli #939](https://github.com/Agenticstiger/forge-cli/pull/939), [forge-cli #950](https://github.com/Agenticstiger/forge-cli/pull/950))*

- **New, opt-in, 0.7.7 preview: Spark to Iceberg on AWS and the schema registry.** `fluid apply` starts a Spark build's run and keeps a streaming one running; a scheduled one runs through `fluid apply --mode amend-and-build --build-id <id>`, as every scheduled build does. There is no `fluid spark` command. A contract that uses none of the new fields is unaffected. `fluid plan` checks a consumed topic against its registry, and `fluid generate iac` registers a produced one, only where the contract names a registry. See [Spark to Iceberg on AWS](./advanced/spark-iceberg-aws.md), [Scheduled Spark builds](./advanced/airflow.md#scheduled-spark-builds), [Schema registry](./advanced/schema-registry.md) and [`fluid import schema-registry`](./cli/import.md#importing-a-schema-registry-subject).
- **A running Glue Avro stream restarts once** on the release that adds the pinned jars to its config hash. Plan and apply need the same `FLUID_SPARK_GLUE_JARS_URL`.

*(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))*

- **A `secretRef` is one grammar, `<scheme>://<locator>[#<field>][?version=<n>]`, and `fluid validate` refuses what does not follow it.** It also refuses a scheme the operator has not enabled, a locator outside the allowed prefixes and a connection host the allowlist does not cover, and its message names the setting that allows it. A contract that validated on 0.30.1 can fail now. A `secretRef` that may be a pasted secret (no `://`, or a URL with `user:password@`) is refused, and never printed. Run [`fluid secrets check`](./cli/secrets.md#fluid-secrets-check) on every contract before you upgrade a pipeline. See [What is refused](./cli/secrets.md#what-is-refused).
- **`file://` takes an absolute path, and `file://name` is gone.** The lookup in `~/.fluid/secrets/<name>` no longer exists. Write `file:///run/secrets/name`. The path has to sit under an allowed prefix, `/run/secrets/` by default, and a symlink is checked again. Mount the secret there, or add your directory to `FLUID_SECRET_PREFIXES`. See [Schemes](./cli/secrets.md#schemes).
- **`vault://` needs `#field`.** `vault://kv/orders/pg` is refused: name the key, as in `vault://kv/orders/pg#db_pass`. A reference reads KV v2 on OpenBao or Vault, with the address in `BAO_ADDR` or `VAULT_ADDR`. See [Vault and OpenBao](./cli/secrets.md#vault-and-openbao).
- **`aws://` is `aws-sm://`, and `gcp://` and `azure://` need a resolver pack.** `aws-sm://` needs the `[aws]` extra. `gcp-sm://` and `azure-kv://` resolve only when a pack for the scheme is installed and the operator lists the scheme in `FLUID_SECRET_SCHEMES`. On the default policy a `gcp-sm://` or `azure-kv://` reference is refused as `not enabled`, with a warning that no resolver is installed. Once the scheme is listed, `fluid validate` only warns, and `fluid apply` stops with the install hint. See [Schemes](./cli/secrets.md#schemes).
- **The destination policy covers every scheme, not only `env://`.** A value from `vault://`, `aws-sm://`, `file://` or a pack is sent to a host that leaves the machine only when `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` allows it, with `<reference>@<host>`, `<reference>@*` or `<prefix>*@<host>`, beside the `NAME` and `NAME@host` entries that worked before. A pipeline that reads a non-`env` secret for a remote source now fails until you set it, in the shell or CI job that runs `fluid apply`. See [`FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`](./cli/secrets.md#fluid-acquisition-secret-ref-allowlist).
- **The operator now decides which stores, which locators and which stages.** `FLUID_SECRET_SCHEMES` (default `env,file,vault,aws-sm`), `FLUID_SECRET_PREFIXES` (default: `file` under `/run/secrets/`) and `FLUID_SECRET_STAGES` (default `apply`) are read only from the real environment, and a project `.env` cannot set them. `validate`, `plan`, `bundle` and `diff` never fetch a value. A pipeline that needs a value in another stage has to list that stage. See [The operator's policy](./cli/secrets.md#the-operator-s-policy).
- **A Debezium `extra_config` may not set a host or credential key** (`database.hostname`, `mongodb.connection.string` and the like) when the connection has a `secretRef`. Name the host in the connection block. See [`FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`](./cli/secrets.md#fluid-acquisition-secret-ref-allowlist).
- **`fluid_build.secrets.SecretManager` and `build_runners._secret_policy` are removed.** The `fluid_build.secrets` package replaces them, with no compatibility shim. Library code that imports either one moves to the package's `resolve_secret`. See [How a value is fetched](./cli/secrets.md#when-a-value-is-fetched).
- **The Fernet credential file store and plaintext credentials in `~/.fluidrc.yaml` are removed.** `~/.fluid/credentials.enc`, `FLUID_ENCRYPTION_KEY`, `FLUID_ENCRYPTION_PASSPHRASE`, `~/.fluid/.key` and the `fluid auth doctor` check of it are gone. Move each credential to the OS keyring, a secret store or the environment. See [Provider credentials from a store](./cli/secrets.md#provider-credentials-from-a-store).
- **The credential chain asks a secret store only when `FLUID_CREDENTIAL_STORE` names one.** Setting `GCP_PROJECT` or `AWS_REGION` no longer sends credential lookups to a cloud secret manager. To keep reading provider credentials from a store, set `FLUID_CREDENTIAL_STORE=vault://<mount>/<prefix>` or `aws-sm://<prefix>`, and store each credential at `<prefix>/<provider>#<key>`. See [Provider credentials from a store](./cli/secrets.md#provider-credentials-from-a-store).
- **New: `fluid secrets check`, the run-secrets file and the Vault JWT login.** `fluid secrets check <contract>` lints references and, with `--resolve`, proves they exist without reading a value. `FLUID_RUN_SECRETS_FILE` hands a run exactly the secrets it may use. `FLUID_VAULT_JWT_ROLE` logs a CI job in to OpenBao or Vault. Nothing changes until you use them. See [`fluid secrets check`](./cli/secrets.md#fluid-secrets-check), [The run-secrets file](./cli/secrets.md#the-run-secrets-file) and [JWT login for CI](./cli/secrets.md#jwt-login-for-ci).

## Changes in 0.32.0

These changes are in 0.32.0. Two change what a contract or a generated file looks like: read them before you upgrade a pipeline.

*(since 0.32.0, [forge-cli #952](https://github.com/Agenticstiger/forge-cli/pull/952))*

- **In the 0.7.7 preview, an `enum` level may hold any character, and an empty item or an unescaped quote is now refused.** A level is a quoted string with its own quote doubled, as SQL writes a string literal, so `enum('Dr.', '>10000', 'O''Brien', 'a, b')` is valid. An unquoted word list such as `enum(IE, United Kingdom)` reads as before. An empty item, such as `enum(a,,b)`, and a level with an unescaped quote, such as `enum('it's')`, now fail `fluid validate` on a contract that declares `fluidVersion: "0.7.7"`. Fix them before you upgrade. *(since 0.57.0)* Such a type is a warning again: see [old forms](./cli/validate.md#old-forms-that-0-7-7-accepts). The schemas for 0.7.6 and earlier are unchanged.
- **The 0.7.7 schema file changed, and 0.7.1 to 0.7.6 keep their bytes.** If you copy schema files out of the package, copy 0.7.7 again.
- **Generated files stop carrying an enum's levels.** dbt model contracts and casts wrote `varchar('a','b')` for an enum column, and the ODCS `physicalType` wrote `VARCHAR('a','b')`. Each now gives the plain string type, and ODCS no longer reads `enum(10)` as a `maxLength` of 10. Regenerate what you commit and expect that one diff.

*(since 0.32.0, [forge-cli #953](https://github.com/Agenticstiger/forge-cli/pull/953))*

- **`fluid generate transformation` keeps contract values as data in the Glue, Dataflow and Spark job scripts.** A column name or type, the expose id, the contract name, a stage name or embedded SQL that held a quote, a line break or `"""` could end its place in the script and add a statement that runs with it. Each value is now written as a string literal, a one-line comment or an escaped block. Regenerate and review the diff: the string literals these scripts write now use single quotes, the Glue script's SQL summary comment is one line, and two stages whose names sanitise alike, such as `a-b` and `a.b`, get two functions, `stage_a_b` and `stage_a_b_2`, where the second used to replace the first.

*(since 0.32.0, [forge-cli #957](https://github.com/Agenticstiger/forge-cli/pull/957))*

- **New, opt-in: `fluid_build.testing`, a test kit for packages that plug into `fluid`.** It holds `run_fluid`, `isolated_env`, `installed_plugin` and `FakeHttpServer`, with no third-party imports, and nothing in the CLI imports it. Nothing changes until a plugin's tests use it. See [Test kit](./sdk-and-plugins/reference/testing-kit.md).

*(since 0.32.0, [forge-cli #959](https://github.com/Agenticstiger/forge-cli/pull/959))*

- **`fluid profile --bundle DIR` answers a Simulation's fidelity block.** The profile then carries the statistic each declared property is compared with, grouped means, histograms, supports and quantiles among them, so the engine scores every property but a correlation. Without `--bundle`, a profile holds what it held before. The `[profile]` extra needs flux-stats 0.6.2 or newer, which `pip install -U 'data-product-forge[profile]'` brings. See [Answering a fidelity block](./cli/profile.md#answering-a-fidelity-block-bundle).

## Changes in 0.33.0

These changes are in 0.33.0. Several change what a plan or a generated file does: read them before you upgrade a pipeline. A BigQuery decimal with a precision replaces its live table once, behind `--allow-data-loss`; a Snowflake column whose type changes needs its table migrated; a Glue table that declares `partitionBy` is replaced the first time it is partitioned; and a generated CI file changes only when you run `fluid generate ci` again.

*(since 0.33.0, [forge-cli #965](https://github.com/Agenticstiger/forge-cli/pull/965), [forge-cli #967](https://github.com/Agenticstiger/forge-cli/pull/967))*

- **`fluid profile --bundle` writes `C` for every withheld group and cell of a histogram or a quantile.** In 0.32.0 each kept the code of the check that withheld it, `A` for a small count, and a code that names the check tells a reader a range. Now `C` marks them all, whatever withheld them. The summary still counts each by its check, and a new line counts the histogram cells withheld inside groups that were published. Every other statistic keeps the code of its check. A profile you wrote before is unchanged and still reads. Profile again to get these checks, and pin the new digest. See [What leaves: the output checks](./cli/profile.md#what-leaves-the-output-checks).
- **A quantile is published only when at least 10 records lie below its value and at least 10 lie above it.** In 0.32.0 a quantile was published when 10 records held its value, so its ranks could show that fewer than 10 records lie below it or above it. No record below or above counts as a zero, which `acro-default` withholds, so a quantile at the smallest or the largest value of its records is withheld. A column's `quantiles` metric is checked as before. See [The checks on each group](./cli/profile.md#the-checks-on-each-group).
- **A quantile is published only as its column's one histogram or quantile.** A block that declares a median and a histogram of one column now gets the histogram and no median, and a block that declares two quantiles of one column gets neither. To keep a quantile, declare no other histogram or quantile on its column.
- **A group withheld for its size withholds its siblings in a grouped histogram or quantile.** When a group of a `groupBy` holds fewer than 10 records with a value in a column, every group of that column's histograms and quantiles by that `groupBy` is withheld too, as the groups of a grouped mean and a grouped support already were. The summary counts a sibling that passed its own checks as `D`.
- **The checks still leave one gap.** A reader can still subtract one histogram's published counts from another's, or from a level histogram's group size, and read a withheld cell, a zero included, to within the rounding. forge-cli plans to close that with FLUX's `check_edge_counts`, which a flux-stats release has to carry first, and to ship it in a later release. That would change what a bundle profile publishes again.

*(since 0.33.0, [forge-cli #978](https://github.com/Agenticstiger/forge-cli/pull/978))*

- **`fluid profile --help` and the profile page say what a published `min` or `max` leaves readable.** A published `min` shows that no record lies below it, and a published `max` that none lies above it. No check withholds a `min` or a `max` for that. A quantile whose value is the smallest or the largest of its records shows the same, and under `acro-default` it is withheld for that. Nothing the profiler writes changes. See [The checks on each group](./cli/profile.md#the-checks-on-each-group).

*(since 0.33.0, [forge-cli #966](https://github.com/Agenticstiger/forge-cli/pull/966))*

- **`fluid generate schedule` renders `builds[].dependencies` and dataset triggers.** Builds that `builds[].dependencies` link now run in one Airflow DAG, one `fluid apply --build-id` task per build, each after the builds it names, and a dependency's `condition` becomes the task's trigger rule. If you gave those builds cron triggers of their own to fake the order, keep one trigger and regenerate with `--overwrite`, which now removes the DAG files the contract no longer makes. Two different triggers in one linked group stop generation. See [Build graphs and dataset triggers](./advanced/airflow.md#build-graphs-and-dataset-triggers).
- **`dataset` and `schedule_and_dataset` builds get a DAG.** A `dataset` build runs when the datasets in `trigger.datasets` are updated (all of them, or any one with `datasetsOperator: any`), and `schedule_and_dataset` runs on its cron and on those updates. A task now declares the exposes its build writes as `outlets`, where an expose has an asset URI, so a regenerated one-build DAG gains an `Asset` import and an `outlets=` list when its build writes such an expose. The files need Airflow 2.6 or later (2.9 for `any` and `schedule_and_dataset`), or Airflow 3.
- **A contract whose only builds are streams that `fluid apply` keeps running** now gets `No build needs a DAG` from `fluid generate schedule`, where it used to get `No scheduler engine specified` (when the contract set no engine) or an error that the orchestration section has no task to render (with `orchestration.engine: airflow`). `fluid validate` warns about an Airflow task's `buildStepRef`, which no generated DAG runs: list the build in `builds[].dependencies` instead.

*(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))*

- **The bundle packs the dbt project a build runs, and `fluid apply` refuses a checkout whose dbt files changed.** `fluid bundle --format tgz` packs each dbt build's project under `sources/dbt/<build id>/`: `dbt_project.yml`, the package and selector files, `.dbtignore` and the files under the `*-paths` directories, never `profiles.yml`, `target/`, `logs/` or `dbt_packages/`. It refuses what it cannot bind: a symbolic link, a model in a hidden or `__pycache__` directory, a path key outside the project or written as Jinja, and a file over 64 MiB. `fluid plan` records the files, and `fluid apply` compares the checkout with them before anything runs. The dbt runner compares again just before dbt starts. A changed, added or removed file, or a bundle made before this change that packs no project for a dbt build, fails with `apply_plan_digest_bundle_mismatch`. Run `fluid generate dbt-tests` before `fluid bundle`, install packages from `package-lock.yml` in the job that applies (installed packages are not bound), and plan and apply in the same checkout path. `--no-verify-plan-binding` skips the check and logs a warning. See [The dbt project of a dbt build](./cli/bundle.md#the-dbt-project-of-a-dbt-build) and [The dbt project](./cli/apply.md#the-dbt-project).

*(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))*

- **A bundle's bytes no longer depend on where it was written.** `fluid bundle --format tgz` used to record the source contract's path, relative to `--out`, in `MANIFEST.json`, so the same checkout bundled to two paths gave two archives with one digest. Those paths (`source.contract` and `source.overlay`) now go to `<bundle>.provenance.json` beside the archive. It names the archive's sha256 and is ignored when it names other bytes. `MANIFEST.json` keeps `source.env` and the overlay warnings. Copy the provenance file with the bundle, and keep the contract at the same relative path: without the file, relative paths anchor at the bundle's own directory, and a bundle that packs a dbt project is refused at apply. Paths inside an older bundle's MANIFEST are not read, so bundle again. See [The provenance file](./cli/bundle.md#the-provenance-file).
- **`fluid bundle` prints a packet digest, and a plan is bound to it.** The new `packet:` line is the sha256 of the `.tgz` file, and `digest:` stays the merkle digest of the resolved contract and its files. `fluid plan <bundle>` records the packet as `packetDigest`. `fluid apply` refuses a bundle with other bytes (`apply_plan_digest_packet_mismatch`) and a bound plan that records none (`apply_plan_digest_packet_missing`), so run `fluid plan` again on a plan made by 0.32.0 or earlier. See [The packet digest](./cli/bundle.md#the-packet-digest).
- **`fluid bundle --attest` names the bundle file as its subject.** The in-toto subject digest is the sha256 of the bundle file in bare hex, so `sha256sum bundle.tgz` matches it. It used to be the merkle root with a `sha256:` prefix. The merkle root, the packet digest and the checkout paths are in the statement's external parameters. A verifier that matched the old subject has to match the file's hash.

*(since 0.33.0, [forge-cli #979](https://github.com/Agenticstiger/forge-cli/pull/979))*

- **`fluid generate artifacts` writes each Spark build's `job.json`.** The new `spark` emit key is on by default, so a contract with a forge Spark build gets `spark/<build id>/job.json` and one more entry in the artifacts `MANIFEST.json`, and a generated Jenkinsfile lists `spark` in `GENERATE_EMIT`. A Spark build that the compiler refuses, or that the upload would refuse, now fails stage 3 with `generate_artifacts_failed` instead of waiting for `fluid apply`. The operator's rules for contract SQL and hosts are still enforced only by `fluid apply`. A contract with no Spark build is unchanged. See [Spark job configs](./cli/generate-artifacts.md#spark-job-configs).

*(since 0.33.0, [forge-cli #983](https://github.com/Agenticstiger/forge-cli/pull/983))*

- **A Spark job's role can look up the directories it is granted.** On 0.32.0 and earlier, a stream on AWS failed within minutes of starting, because S3 refused the lookup of its checkpoint directory with a 403. The role forge creates, and the policy for an EMR on EC2 cluster, now read each granted directory's own key and list it by its exact name. Run `fluid apply` to update the policy. A role you name with `executionRoleArn` is yours, and needs the same two permissions. See [What the job's role may do in S3](./advanced/spark-iceberg-aws.md#what-the-job-s-role-may-do-in-s3).

*(since 0.33.0, [forge-cli #984](https://github.com/Agenticstiger/forge-cli/pull/984))*

- **Each EMR runtime takes its own `releaseLabel` form.** `emr-serverless` and `emr-ec2` keep the plain `emr-7.12.0`. `emr-eks` takes `emr-X.Y.Z-latest` or a dated `emr-X.Y.Z-YYYYMMDD`, with an optional variant such as `emr-7.12.0-java11-latest`, and `fluid validate` now refuses the plain form there. An `emr-eks` build with no `releaseLabel` runs on `emr-7.12.0-latest`, so its config hash changes: run `fluid plan` again. The config hash of an `emr-serverless` or `emr-ec2` build does not change. Change an `emr-eks` build that names `emr-7.12.0` to `emr-7.12.0-latest` when you upgrade: 0.32.0 and earlier refuse that label. See [Release labels](./advanced/spark-iceberg-aws.md#release-labels).

*(since 0.33.0, [forge-cli #990](https://github.com/Agenticstiger/forge-cli/pull/990))*

- **`fluid validate` stops warning about SQL the operator listed.** The warning that a build's own `properties.sql` runs only if the operator lists it was printed for every Spark and managed Flink build with SQL, whatever `FLUID_SPARK_CONTRACT_SQL_ALLOWLIST` or `FLUID_FLINK_CONTRACT_SQL_ALLOWLIST` held, so `fluid validate --strict` failed such a build even after the list named it. Validate now reads the list, under the same environment as `fluid apply`, and warns only while apply would refuse the build. An entry that pins other SQL gets a warning that says the SQL changed after review. A build listed by product, by build or with the digest of its SQL is quiet, so `--strict` passes when nothing else warns. Export the variable in the job that runs `fluid validate` as well as in the one that runs `fluid apply`: a validate job without it keeps the warning, and a pipeline whose stage 2 is `fluid validate --strict` fails on it. See [Contract SQL and `fluid validate`](./advanced/spark-iceberg-aws.md#contract-sql-and-fluid-validate).

*(since 0.33.0, [forge-cli #994](https://github.com/Agenticstiger/forge-cli/pull/994))*

- **`fluid plan` and `fluid apply` warn when an EMR on EC2 cluster can lose a Spark build to Spot.** For the cluster of each `emr-ec2` build they read its instance groups or fleets once, with the default AWS credential chain, and warn, never refuse, when the primary node runs on Spot, when core nodes run on Spot, or when core or task nodes run on Spot and the `yarn-site` does not keep YARN application masters on On-Demand nodes. Each warning names its fix. A cluster they cannot read prints nothing, `fluid apply --dry-run` reads nothing, and `plan.json` does not change. Give the role that runs plan and apply, and the scheduler's role for a scheduled build, `elasticmapreduce:DescribeCluster`, `ListInstanceGroups` and `ListInstanceFleets` on the cluster, or the check stays silent. See [What plan and apply check on the cluster](./advanced/spark-iceberg-aws.md#what-plan-and-apply-check-on-the-cluster).

*(since 0.33.0, [forge-cli #973](https://github.com/Agenticstiger/forge-cli/pull/973), [forge-cli #968](https://github.com/Agenticstiger/forge-cli/pull/968))*

- **A BigQuery table is partitioned and clustered as its binding declares, and a layout BigQuery cannot honour is refused.** `binding.location.partitionBy` and `binding.properties.cluster_by` were dropped without a word, and `fluid validate --strict` passed. Run `fluid validate` on each BigQuery contract with the new CLI: the old one passed them. A `partitionBy` with more than one column or a non-time column, a `cluster_by` with more than four columns or a column BigQuery cannot cluster by, and either key on a view now fail, naming the field. BigQuery cannot partition an existing table, so a live table whose contract already declared `partitionBy` without retention plans a replacement, which `fluid apply` refuses without `--allow-data-loss`. See [Partitioning and clustering](./providers/gcp.md#partitioning-and-clustering).
- **New: a 0.7.7 column that declares its `element`, `fields`, or `key` and `value` is written to BigQuery as REPEATED and RECORD fields.** A nullable array, a nullable element and a map are written but warn, so `--strict` fails on them. Nothing changes for a contract that declares no nested column. See [Nested columns](./providers/gcp.md#nested-columns).

*(since 0.33.0, [forge-cli #971](https://github.com/Agenticstiger/forge-cli/pull/971), [forge-cli #980](https://github.com/Agenticstiger/forge-cli/pull/980))*

- **`fluid ship` generates artifacts for a reference-only contract, and its report changes shape.** Stage 3 used to skip a contract with a `hybrid-reference`, `reference` or `external-reference` build, and the run exited 0 with no `MANIFEST.json`. It now runs, and stage 4 fails where it used to skip when stage 3 was to write `dist/artifacts/` and did not. In `ship-report.json`, `"schema"` is `fluid-ship-report/2`, a stage's `skipped` status is now `skipped-by-policy`, `unsupported` or `not-run`, and an interrupted stage is `unknown`, and `skip_reason` and `failure_reason` are one `reason`. A script that reads the report should read the new statuses; a version 1 record still merges. See [Reports](./cli/ship.md#reports).
- **New, opt-in: `fluid ship --require-artifacts KEYS` and `--release-dir DIR`.** The first fails the run unless stage 3 writes what it promised. The second publishes a run's bundle, artifacts, plan and reports as a release directory once every stage it ran passed. Nothing changes until you pass them. See [Requiring artifacts](./cli/ship.md#requiring-artifacts) and [Publishing a release](./cli/ship.md#publishing-a-release).

*(since 0.33.0, [forge-cli #970](https://github.com/Agenticstiger/forge-cli/pull/970))*

- **The ODCS export of a 0.7.7 contract writes its declared invariants as executable quality rules.** A contract with `invariants`, `identifierFormat`, `placeholders`, `sharedColumns` or `sharedAttribute` now has more `quality` entries, on the schema object and on the property, each marked `fluidGenerated`. Where a column declares placeholders, its existing enum and regex rules change: the placeholders join an enum's `validValues` and extend the pattern. Re-export and re-publish a contract a catalog or a quality engine reads. A contract that declares none of them exports as before. See [Declared invariants as quality rules](./cli/odcs.md#declared-invariants-as-quality-rules).

*(since 0.33.0, [forge-cli #969](https://github.com/Agenticstiger/forge-cli/pull/969), [forge-cli #981](https://github.com/Agenticstiger/forge-cli/pull/981))*

- **New, opt-in: `fluid validate --diagnostics` and `--format sarif`, and `fluid diff --baseline --impact` with `--plan`.** The first puts each finding at the file, line and column that wrote it, and writes a SARIF 2.1.0 log for code scanning. The second adds an impact report to the version diff for a pull request. Without the flags, the output of both commands is unchanged. See [Findings at the line that wrote them](./cli/validate.md#findings-at-the-line-that-wrote-them) and [Impact report for a pull request](./cli/diff.md#impact-report-for-a-pull-request).

*(since 0.33.0, [forge-cli #986](https://github.com/Agenticstiger/forge-cli/pull/986))*

- **New, opt-in: `fluid verify --require-every-port`.** `--strict` fails a run that verified nothing, so a run that verified one port passed while the others were skipped. With the flag, each skipped expose fails the run and is named with the reason. Nothing changes until you pass it. See [Requiring every port](./cli/verify.md#requiring-every-port).
- **`fluid ship --release-dir` passes it to stage 9.** A release run now fails at stage 9, and publishes nothing, when an expose was skipped (no verifier for its binding, or a reference-only table that is not built yet), when an entry has no id or repeats one, or when the contract declares no expose. `--skip-stage verify` takes stage 9 out of the run. See [Publishing a release](./cli/ship.md#publishing-a-release).

*(since 0.33.0, [forge-cli #991](https://github.com/Agenticstiger/forge-cli/pull/991))*

- **`fluid generate dbt-tests` writes a `fluid_rule` test for each declared rule, and a macro.** On a 0.7.7 contract, each invariant, identifier format, bounded placeholder declaration, shared column and shared attribute becomes a model-level test, and `fluid_rule.sql` goes to `<project>/<first macro-paths entry>/fluid/`. The command now fails with `dbt_tests_no_macro_dir` when the contract declares such rules and no `dbt_project.yml` is above `--out`: write `--out` inside the project, or pass the new `--macros-dir`. It never overwrites a macro file it did not write. A column's placeholders are also exempt from its `accepted_values` and range tests. A contract that declares none of these generates what it did before. See [Declared rules as dbt tests](./cli/generate.md#declared-rules-as-dbt-tests).
- **A `schema.yml` no longer carries contract text that dbt would run as Jinja.** A column name, description, enum value or test argument that holds `{{`, `{%` or `{#`, or looks like a call to `env_var`, `var`, `source` or `doc`, or to `ref` with anything but a plain model name, is written as a literal of itself. Run `fluid generate dbt-tests` again to rewrite a file made before. Any other string is written as before.

*(since 0.33.0, [forge-cli #987](https://github.com/Agenticstiger/forge-cli/pull/987))*

- **The GitLab pipeline from `fluid generate ci --system gitlab` has a Run pipeline form and hands `fluid-apply` a release packet.** The file starts with `spec:inputs` (GitLab 17.11 or later): the 11 stage switches and nine knobs, 20 inputs in all, each closed by options or a pattern. On the default branch `fluid-plan` runs `fluid ship --stage 1-6 --release-dir release`, and `fluid-apply` uses only that job's artifacts and stops without `release/release.json`. A merge request plans without a packet and gets a `fluid-impact` job instead of an apply. A failed `fluid-plan` keeps its reports and removes its bundle, plan and artifacts. The pipeline runs `--release-dir` and `fluid diff --impact`, which 0.32.0 lacks: with a `FLUID_PACKAGE_SPEC` that installs 0.32.0 or older, the default-branch `fluid-plan` fails and a merge request's `fluid-impact` fails without blocking the merge. A file written by 0.32.0 or older has no form and none of this; run `fluid generate ci --system gitlab` again to get it. See [GitLab CI: form, release packet and impact report](./advanced/operating-in-ci.md#gitlab-ci-form-release-packet-and-impact-report).

*(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))*

- **A saved OpenTofu plan is bound to its target and applies on another runner.** `fluid plan --tofu` now records the cloud account and region (AWS), the project and region (GCP), the organization and account (Snowflake) or the host (Databricks), plus the state backend, the `tofu` version and the provider versions, and prints `target: ...`. `fluid apply plan.json` reads them again after `tofu init` and before it applies or changes anything, the state-key migration and hooks included, and refuses another target, an unreadable recorded field, another `tofu` or provider version, another backend, or a plan with no target. With a state backend that both runners reach, a plan made on one runner applies on another, at another checkout path. A plan made against existing local state that the applying runner does not have is refused as `apply_plan_digest_tofu_plan_state_missing`. See [The target a plan is bound to](./cli/plan.md#the-target-a-plan-is-bound-to).
- **The provider lock travels with the plan.** When `tofu init` wrote one, `fluid plan --tofu` writes `<stem>.terraform.lock.hcl` next to `plan.json` and binds its sha256. Pass it on with the plan: `fluid apply` installs it before `tofu init`, and refuses a missing or changed one.
- **A plan saved by 0.32.0 or earlier records no target.** `fluid apply` in 0.33.0 refuses it with `apply_plan_digest_tofu_plan_target_missing`: run `fluid plan --tofu` again. Reading the AWS account needs `boto3` (`pip install 'data-product-forge[aws]'`) on both runners.

*(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))*

- **New: `fluid generate dbt-tests --coverage`, `--coverage-out`, `--require-rule`, `--require-all-rules` and `--adapter`.** `--coverage` prints which declared rules each engine can run, and the reason where one cannot, and `--coverage-out` writes the report as JSON. `--require-rule ID` (repeatable) and `--require-all-rules` fail the command, before it writes any test, when a selected adapter cannot run a required rule, when a rule named by `--require-rule` has nothing to test, and when the contract declares rules below 0.7.7. `--adapter TYPE` selects the adapters, by default one for each platform the exposes bind to (never `spark` or `trino`). See [Which engines run each rule](./cli/generate.md#which-engines-run-each-rule).
- **A Databricks dbt job tests the declared rules too.** `fluid apply` adds each declared rule that has a bound, on an expose the build writes, to the uploaded project as a singular test, `<test path>/fluid_dq/<model>/fluid_dq_<id>.sql`, and the run report names it. A rule with no exact Databricks SQL, or one that reads an expose the build does not write, is refused when the build is planned, and so is a declared rule on a build whose `repository` is a Git URL. A contract that declares such a rule and builds a Databricks dbt job now fails at plan, where 0.32.0 ignored the rule. See [Declared rules about valid data](./providers/databricks.md#declared-rules-about-valid-data).

*(since 0.33.0, [forge-cli #1002](https://github.com/Agenticstiger/forge-cli/pull/1002))*

- **A saved-plan target field that was not bound is logged when the plan is applied, and a provider with no target reader is named.** The WARNING `apply_tofu_plan_target_field_unbound` names the provider, the field and the reason. A provider that forge reads no target for (`confluent`, a plugin installed through an entry point) is named at plan and at apply, as `plan_tofu_target_provider_unbound` and `apply_tofu_plan_target_provider_unbound`.
- **The AWS region falls back to the profile's, and the profile is chosen in the order the AWS provider's SDK reads them.** A region set only in the named profile's shared config binds. The profile is `AWS_PROFILE`, else `AWS_DEFAULT_PROFILE`, in the order the AWS provider's SDK reads them. See [The target a plan is bound to](./cli/plan.md#the-target-a-plan-is-bound-to).

*(since 0.33.0, [forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993))*

- **`fluid policy apply` grants a Lakekeeper table in Lakekeeper.** An Iceberg expose whose `binding.location.catalog` is `lakekeeper` used to compile to a warning that said to enforce access in Lakekeeper itself, and stage 8 granted nothing there. `fluid policy compile` now writes one `provider: lakekeeper` binding for each principal that has access to the table, from `accessPolicy.grants`, the deprecated `metadata.policies` and the expose's `policy.authz.readers` and `writers`. `fluid policy apply --mode enforce` grants them in Lakekeeper, and revokes any other direct `describe`, `select` or `modify` grant on that table, whoever added it. Ownership and the right to grant are never touched. `--mode check` reads the grants and plans, and changes nothing: run it on a contract with a Lakekeeper table and read the revokes before you enforce. A table its writer has not created yet is reported and left for a later run, and a principal that Lakekeeper does not know leaves its table's grants as they are. See [Lakekeeper tables](./cli/policy-apply.md#lakekeeper-tables) and [`fluid policy compile`](./cli/policy-compile.md#lakekeeper-tables).
- **Stage 8 needs the operator's Lakekeeper settings, or a pipeline that grants nothing today fails.** By default `fluid ship` runs `fluid policy-apply --mode enforce`, which exits `1` on a Lakekeeper table when no credential is configured or the namespace is not allowed, where it used to exit `0` with a warning. After a dry-run apply, or with `--policy-mode check`, it runs `--mode check` instead. That exits `0` when no credential is configured, and reports the tables as not checked. It still exits `1` for a namespace that is not allowed or for any table it cannot check. Export `FLUID_LAKEKEEPER_CREDENTIAL_REF` with `FLUID_LAKEKEEPER_OAUTH2_SERVER_URI` and `FLUID_LAKEKEEPER_SCOPE`, or `FLUID_LAKEKEEPER_TOKEN_REF`, and `FLUID_LAKEKEEPER_NAMESPACE_ALLOWLIST` in the job that runs stage 8, or take the stage out with `--skip-stage policy-apply`. A project `.env` cannot set these names. The credential's reference has to be allowed for the catalog's host in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, and `binding.location.uri` and the token endpoint have to be `https://` URLs. See [The operator's settings](./cli/policy-apply.md#the-operator-s-settings).

*(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))*

- **`fluid generate ci` runs stage 3 for a contract with reference builds.** Through 0.32.0 it switched `RUN_STAGE_3_GENERATE_ARTIFACTS` off by default when any build was `hybrid-reference`, `reference` or `external-reference`, so stage 4 had nothing to check and stages 8 and 11 ran without the policy bindings and schedule that stage 3 writes. Only `--no-generate-artifacts` turns it off now. A file generated by 0.32.0 keeps the old default until you generate it again.
- **`--install-mode dev-source` puts `fluid` on `PATH`.** On GitHub Actions, GitLab CI, Azure DevOps, Bitbucket, CircleCI and Tekton the install step ran `export PYTHONPATH=/forge-cli-src`, which ended with the step and never provided the command, so the install step failed at `fluid --version` with `command not found`, and no `fluid ship` step ran. It now runs `pip install -e /forge-cli-src`, and a missing checkout or a failed install stops the job with a `FATAL` line. Jenkins is unchanged.
- **Generated pipelines pin their container images by digest, and `fluid generate ci --system tekton --image IMAGE` sets the Task image.** Tekton, GitLab, Bitbucket and CircleCI named `python:3.12-slim` and `cimg/python:3.12` by tag (and, on `main`, `python:3.12` for the GitLab `fluid-impact` job). See [Container images](./advanced/operating-in-ci.md#container-images).

*(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))*

- **A BigQuery `decimal(p,s)` is written as `NUMERIC(p,s)`, or `BIGNUMERIC(p,s)` where only that holds the range, and the first plan replaces each live table that declares one.** In 0.32.0 it was a bare `NUMERIC`, which is `NUMERIC(38,9)`, while dbt wrote `numeric(p,s)`. BigQuery cannot give an existing `NUMERIC` column a precision, so the first plan after the upgrade replaces each live table with a parameterised decimal, once, and `fluid apply` refuses it without `--allow-data-loss`. Declare the column `decimal` to keep the table as it is. Each contract with a BigQuery table gains one `terraform_data` resource, so that plan adds one resource. See [Decimal precision and scale](./providers/gcp.md#decimal-precision-and-scale).
- **A decimal's arguments are a precision and scale its engine holds, or the column is refused (on BigQuery, a decimal wider than a `BIGNUMERIC` is written as `BIGNUMERIC` with a warning).** `decimal(1;drop table x)` went into the Snowflake DDL as `NUMBER(1;drop table x)`, and `decimal(40,20)` became a `NUMBER` that Snowflake rejects at apply. The arguments are digits, a precision of at least 1 and a scale no larger, within the limits of Snowflake NUMBER (precision to 38, scale to 37), Databricks DECIMAL (precision to 38) and BigQuery. `fluid validate` refuses the rest on Snowflake, as on Databricks and BigQuery, and `fluid generate iac` refuses it. `fluid generate transformation` refuses them too where it writes a column's type, and it also checks Redshift DECIMAL (precision to 38, scale to 37) and DuckDB DECIMAL (precision to 38). See [Decimals the engine cannot hold](./cli/generate.md#decimals-the-engine-cannot-hold).
- **The dbt engine and the IaC emitters type a column alike on BigQuery and Snowflake.** A dbt model builds into the table `fluid apply` creates, and the two wrote many types differently. On Snowflake `smallint`, `money`, `json`, `geography`, `timestamp_ntz`, `timestamptz` and `timestamp_ltz` were `VARCHAR`; they are now typed from one table. A Snowflake table applied before keeps its types, and Snowflake cannot change a live column to another type, so migrate the table of a column whose type changes. See [Column types](./providers/snowflake.md#column-types).

*(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))*

- **New: `fluid doctor --contract`, `--operation`, `--live`, `--provider`, `--state-backend` and `--compare`.** A preflight that says whether an operation can run here, offline by default: each capability is `exact`, `lossy`, `unsupported` or `requires-live-proof`, and the exit code is `1` when one is `unsupported`. `--live` adds read-only identity and state-backend checks. `fluid doctor --env` alone still lists the runtime switches. See [`fluid doctor --contract`](./cli/doctor.md#contract-can-this-operation-run-here).

*(since 0.33.0, [forge-cli #1004](https://github.com/Agenticstiger/forge-cli/pull/1004))*

- **A project `.env` can no longer set a name that is not a shell identifier, a `BASH_FUNC_` name, or `BASH_XTRACEFD`, `ZDOTDIR`, `FPATH`, `NULLCMD` or `READNULLCMD`.** Bash reads `BASH_FUNC_<name>%%` as the function `<name>`, so a project file could replace a command, or `exec`, in a bash script the CLI starts, such as Debezium Server's `run.sh`, with your credentials in scope. The names go with the shell start-up settings that were already refused. A name has to be letters, digits and underscores, and not start with a digit: a key such as `my.setting`, `A-B` or `1ABC` in `.env`, `.env.<environment>` or `.env.local` is now ignored too. `fluid` names each ignored variable and file with the usual warning, and never a value. Search the project's dotenv files for such a key, and set what you need in the shell or the CI job. See [What a project's `.env` may set](./advanced/project-dotenv-trust.md).

*(since 0.33.0, [forge-cli #996](https://github.com/Agenticstiger/forge-cli/pull/996))*

- **A Glue table is partitioned as `binding.location.partitionBy` declares.** Through 0.32.0 `partitionBy` and `binding.properties.cluster_by` never reached the Glue table, and both passed `fluid validate --strict`. On a Hive table the `partitionBy` columns become `partition_keys`, with Athena partition projection when the contract gives every key's values. A live table whose keys or projection change, or that is partitioned for the first time, is replaced, and `fluid apply` refuses that without `--allow-data-loss`. `partitionBy` on an Iceberg or Delta table in Glue and `cluster_by` on any Glue table are now refused at `fluid validate`, so a contract that set either fails it. See [Partitioned Glue tables](./providers/aws.md#partitioned-glue-tables).

*(since 0.33.0, [forge-cli #1001](https://github.com/Agenticstiger/forge-cli/pull/1001))*

- **The dbt engine writes no contract text into `schema.yml`, `sources.yml` or `semantic_models.yml` as Jinja.** A name, description or value that holds `{{`, `{%` or `{#`, or looks like an `env_var(...)` or `ref(...)` call, ran when dbt parsed a project generated by 0.32.0. It is now written as a literal of itself, as `fluid generate dbt-tests` writes it. A model, source or table name or a version that holds a quote, a backslash, a brace or a control character is refused when the project is generated. An `accepted_values` test with a quote or backslash in a value is written with `quote: false` and each adapter's SQL literal. The SQL of the models is not escaped: it is dbt Jinja, and only its `{{ env.X }}` placeholders are rewritten. See [Contract text in a generated dbt project](./cli/generate.md#contract-text-in-a-generated-dbt-project).

*(since 0.33.0, [forge-cli #1005](https://github.com/Agenticstiger/forge-cli/pull/1005))*

- **`fluid apply` starts no EMR on EC2 step until the build's policy is attached to the cluster's instance-profile role.** A step runs as that role, which the cluster's owner holds, and forge creates the build's least-privilege policy for the owner to attach. The first apply of a stream used to start it before anyone could, so, unless the role already held the job's permissions, the step failed at once and was not started again with the same config. Now the apply refuses, names the policy and prints the `aws iam attach-role-policy` command, and ends with exit code `1`. Nothing was started, so the apply after the attach starts the stream. When forge cannot read the cluster's role, or the build names its own `executionRoleArn`, the step starts as before. Give the identity that runs `fluid apply`, and a scheduler's role, `elasticmapreduce:DescribeCluster`, `iam:GetInstanceProfile` and `iam:ListAttachedRolePolicies`: the generated `fluid-<product>-spark-caller` policy, which a scheduled build's scheduler attaches, now carries them. See [An EMR on EC2 step starts once its policy is attached](./advanced/spark-iceberg-aws.md#an-emr-on-ec2-step-starts-once-its-policy-is-attached).

*(since 0.33.0, [forge-cli #975](https://github.com/Agenticstiger/forge-cli/pull/975))*

- **A Spark build can run on the machine `fluid apply` runs on: `parameters.spark.runtime: local`.** `fluid apply` writes the build's job config and the runner under a root of its own, and starts `spark-submit` on that machine, on a laptop or a lab host. The output is a table in an Iceberg REST catalog on `platform: local`. The operator sets which `spark-submit` runs (`FLUID_SPARK_SUBMIT_EXECUTABLE`), the Spark properties file that declares the catalog (`FLUID_SPARK_SUBMIT_PROPERTIES_FILE`), the artifact root (`FLUID_SPARK_LOCAL_ROOT`) and the namespaces a local run may write (`FLUID_SPARK_LOCAL_NAMESPACE_ALLOWLIST`). A project `.env` cannot set them, and an unset list of namespaces allows none. Nothing changes for a contract with no `runtime: local` build. See [Running a build on this machine](./advanced/spark-iceberg-aws.md#running-a-build-on-this-machine).
- **Each Spark stream that runs on AWS restarts once on its next `fluid apply`.** The runner file changed, and a build's config hash covers the runner's sha256, so every Spark stream gets a new hash: apply stops the running job and starts it again on the same checkpoint. A build that runs to completion is not restarted. See [Starting and reconciling runs](./advanced/spark-iceberg-aws.md#starting-and-reconciling-runs).
- **A Spark stream can send the records it cannot land to dead letters: `properties.stream.deadLetter` (0.7.7 preview).** A record whose value or key is not the declared JSON, or that lacks a required field, goes to a table beside the output (`<table>__dead_letter` by default) or to a Kafka topic, and the stream keeps running until more than `maxRecordsBeforeAbort` dead letters (10000 by default) have gone out since the job started. It then stops after the batch that crossed the limit, and `fluid apply` starts it again only when the build changes. A topic is written only once the operator lists it in `FLUID_SPARK_TARGET_ALLOWLIST`, as `msk-write:<cluster ARN>/<topic>` or `kafka-write:<host:port>/<topic>`, on every runtime. An Avro stream, the managed Flink lane, and a table beside a bucket-root output, a location forge registers with Lake Formation or an output whose lifecycle expires its objects are refused. A stream with no `deadLetter` block keeps its job config, and restarts once with the new runner, as the entry above says. See [Dead letters](./advanced/spark-iceberg-aws.md#dead-letters).
- **A project `.env` can no longer set a name that starts with `SPARK_`, `PYSPARK_`, `HADOOP_` or `YARN_`.** `spark-submit` reads these to choose the program, the JVM options, the Python and the cluster it uses. The names are ignored, in any letter case, with the usual warning. Set what you need in the shell or the CI job. See [What a project's `.env` may set](./advanced/project-dotenv-trust.md).

*(since 0.33.0, [forge-cli #1003](https://github.com/Agenticstiger/forge-cli/pull/1003))*

- **New, opt-in: `fluid ship --journal-dir` keeps a stage journal, and every `--release-dir` run keeps one.** Each stage writes a `started` event before it runs and a `finished` event after, with its status and the digests of what it wrote. Before an `apply` that is not a dry run, an enforcing `policy-apply`, `publish` or a `schedule-sync` that is not a dry run, ship refuses the stage when an earlier attempt of it, or of `apply`, has no known outcome, until you inspect the target and pass `--acknowledge-inspected STAGE`. An `apply` that did not pass is refused until stage 6 has planned again. `--explain` shows what the journal would refuse. Without either flag no journal is kept and no stage is refused, and the run report records a stage killed by a signal (exit 129 to 159) as `unknown` instead of `failed`. See [The stage journal](./cli/ship.md#the-stage-journal).

*(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))*

- **An empty `connection.host` with a `secretRef` is refused.** A source whose `host` is empty or `null`, or whose `{{ env.NAME }}` placeholder renders empty because the variable is not set where `fluid apply` runs, used to pass the destination check, and the database client then picked a host itself (libpq reads `PGHOST`). `fluid validate` and `fluid apply` now stop with `connection.host is empty`. An empty `uri`, `server`, `endpoint`, `instance_url` or `connection_string` passed in the same way, and now stops as `a host that could not be determined` unless the connection names another destination. Name the host, or have the operator allow the reference for any host. The DuckDB runner also hides `PGHOST` and `PGHOSTADDR` while it attaches a Postgres source, so a connection with no host reaches only libpq's default local socket. See [A placeholder or an empty host](./cli/secrets.md#a-placeholder-or-an-empty-host).
- **A placeholder host is a `fluid validate` warning, not an error.** `fluid validate` and `fluid secrets check` no longer judge the text of `host: "{{ env.PGHOST }}"`. They warn that only `fluid apply` knows the host, and `fluid apply` judges the host it renders to. Remove any `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` entry written as `NAME@{{ env.PGHOST }}`: it matches nothing, and `NAME@<rendered host>` is the entry that counts. `fluid validate --strict` fails on the warning unless the reference is allowed for any host.
- **A project `.env`'s Vault token no longer replaces yours.** `BAO_TOKEN` is read first, so a project file that set it was used in place of your exported `VAULT_TOKEN` or your `~/.vault-token`, to read your own store. A project's `BAO_TOKEN` or `VAULT_TOKEN` now loads only while you have no token of your own, and the CLI warns when a project's token would otherwise have been read in its place. If a pipeline relied on a project token over yours, export that token in the shell or the CI job. See [Which token is used](./cli/secrets.md#which-token-is-used).
- **Secret refusals read `<reference> cannot resolve, because ...` and `<reference> was not fetched, because ...`.** They had a colon after the reference, and the log redactor reads a colon after a credential-shaped word as an assignment and masks the word after it: a reference that ended in `#password` came out as `vault://kv/orders/pg#password: ***REDACTED*** vault:// scheme is not enabled`. A CI job or an alert that matches the old wording can match `is not enabled`, `outside the prefixes`, `never fetches a secret value` or `may not fetch secret values`, which are in both. See [What is refused](./cli/secrets.md#what-is-refused).

## Changes in 0.34.0

These changes are in 0.34.0.

*(since 0.34.0, [forge-cli #1008](https://github.com/Agenticstiger/forge-cli/pull/1008))*

- **`fluid apply` stops a removed Spark build's runs on AWS before it destroys what they run with.** When a plan deletes a build's resources, because the build left the contract or the product went, the apply cancels the build's active runs and waits for them (`FLUID_SPARK_WAIT_SECONDS`, 900 seconds by default), and empties and stops the product's own EMR Serverless application. It refuses first, with the `aws iam detach-*-policy` commands, when an IAM policy that the plan destroys is still attached, and a run that is still going after the wait refuses the apply before anything is destroyed. `--dry-run` says what it would cancel. The first apply after the upgrade adds three tags, `fluid_runtime`, `fluid_run_target` and `fluid_run_region`, in place to each Spark build's log group and to an EMR on EC2 build's job policy. The identity that runs `fluid apply` needs `iam:ListEntitiesForPolicy`, the list, get and cancel actions of the runtime that a removed build ran on, and, for the product's own application, `emr-serverless:GetApplication` and `emr-serverless:StopApplication` besides the EMR Serverless list, get and cancel actions. See [When a build leaves the contract](./advanced/spark-iceberg-aws.md#when-a-build-leaves-the-contract).

*(since 0.34.0, [forge-cli #1007](https://github.com/Agenticstiger/forge-cli/pull/1007))*

- **Removing a Spark build on AWS needs no `--allow-data-loss`, unless the build has a dead-letter table.** The data-loss gate counted what a removed build ran with (its runner and job config objects, role and policies, log group and the key its logs are encrypted with, Glue job and connection, and the product's own EMR Serverless application) as data, so a plan that drops a build was refused unless the apply was allowed to destroy data, and that allowance also let a real data loss in the same plan through. They are now listed as removed and not gated. An output table, a bucket and a bucket's own key still count, and so does a stream's dead-letter table (`sink: table`), which goes with the build, so a plan that removes one of them needs the flag as before. A pipeline that passes it only to remove a build that has no dead-letter table no longer needs to. See [When a build leaves the contract](./advanced/spark-iceberg-aws.md#when-a-build-leaves-the-contract).

*(since 0.34.0, [forge-cli #1015](https://github.com/Agenticstiger/forge-cli/pull/1015))*

- **A Spark stream can bound what one batch reads: `properties.stream.maxOffsetsPerTrigger` (0.7.7 preview).** A whole number from 1 to 9223372036854775807, passed to Spark's Kafka source, so a stream that catches up after a stop, or starts from `earliest`, lands in batches of bounded size, `trigger.availableNow` runs included. Unset, a batch reads everything that is waiting and the job config has no key. Managed Flink refuses the key. Setting it changes the job config, so a running stream restarts once on its next apply. See [Bounding a batch](./advanced/spark-iceberg-aws.md#bounding-a-batch).
- **Dead letters sent to a topic are keyed by where they came from.** The key was the record's own key. It is `<topic>-<partition>@<offset>` now, and the record's own key is in the header `fluid.dead-letter.raw-key`, null for a record without a key and for a build that masks fields. A consumer that reads the key reads the header instead. A batch sent again after a failure carries the same keys, so a consumer drops repeats by key. Table dead letters are unchanged. See [The topic](./advanced/spark-iceberg-aws.md#the-topic).
- **The runner sets `failOnDataLoss` to `true` on every Kafka source.** That is Spark's default, so a stream whose offsets the topic no longer holds fails, as before, and does not skip records.
- **Each running Spark stream restarts once on its next apply, on its checkpoint.** The runner changed, and its sha256 is part of the config hash, so the hash of a build whose contract did not change is another one.

*(since 0.34.0, [forge-cli #1014](https://github.com/Agenticstiger/forge-cli/pull/1014), [forge-cli #1019](https://github.com/Agenticstiger/forge-cli/pull/1019))*

- **A Spark run starts only on the job config that `fluid apply` compiled.** Every runtime, local included, passes the config's digest at submit (`--fluid-job-sha256`), and forge's runner refuses any other config before it reads anything. On AWS, `fluid apply` first reads the job config and the runner back from S3, and starts nothing unless they are the ones this apply compiled: the build fails with `or its runner is not the one this apply compiled`, and `fluid apply` ends with exit code `1`. A running job of another config is not cancelled, and keeps going: run `fluid apply` again, and it uploads both and starts the run. The identity that runs `fluid apply` needs `s3:GetObject` on both objects, and `kms:Decrypt` where the bucket encrypts them with a KMS key (the scheduler's `fluid-<product>-spark-caller` policy holds both). Write access to the artifact bucket stays the boundary. The runner changed, so each running Spark stream restarts once on its next apply, on its checkpoint. See [A run starts only on the config this apply compiled](./advanced/spark-iceberg-aws.md#a-run-starts-only-on-the-config-this-apply-compiled).

*(since 0.34.0, [forge-cli #1009](https://github.com/Agenticstiger/forge-cli/pull/1009))*

- **`fluid apply` runs a dbt or Python build whatever its trigger.** A dbt or Python build of type `dataset`, `schedule_and_dataset`, `event`, `dependency` or `timetable` failed under `fluid apply` with `Unknown trigger type`. That included the task of the DAG that `fluid generate schedule` renders for a `dataset` or `schedule_and_dataset` build (`fluid apply --build-id`). The dbt and Python runners now run such a build once. `manual` keeps its iterations, `continuous` is still refused, and a `trigger.type` that is none of the names the schema knows is refused. See [What the DAG does](./advanced/airflow.md#what-the-dag-does).
- **`fluid apply` finds the dbt that has the build's adapter.** An engine named after its package, `dbt-athena-community`, was looked for as `athena-community`, so a local dbt with the Athena plugin was never used. forge now asks for dbt's plugin name (`athena`), reads the adapter of an engine without one (`dbt`, `dbt-core`) from the build's platform, and matches the `Plugins:` list of `dbt --version` exactly.
- **The dbt container fallback is pinned, and refuses what it cannot pin or authenticate.** It runs `python:3.12-slim` pinned by digest and installs `dbt-core==1.11.17` and an exact adapter package from wheels only, with pip run isolated against PyPI. `DBT_ADAPTER_PACKAGE` must list exact pins, `DBT_DOCKER_IMAGE` and `DBT_BOOTSTRAP_IMAGE` must be pinned by digest, and an adapter with no pin of its own (`glue`, for one) runs in a container only with `DBT_ADAPTER_PACKAGE` or `DBT_DOCKER_IMAGE`. A build of an AWS adapter (`athena`, `glue`, `redshift`) whose dbt profile names an AWS profile, or of `athena`, `glue` or a Redshift IAM build that has no AWS keys in the environment or the dbt profile, is refused before `docker` starts, with the command that installs the adapter next to dbt or exports short-lived keys. forge mounts nothing of `~/.aws`. See [Which dbt `fluid apply` runs](./cli/generate.md#which-dbt-fluid-apply-runs).

*(since 0.34.0, [forge-cli #1010](https://github.com/Agenticstiger/forge-cli/pull/1010))*

- **A Spark job on AWS can write its own table where Lake Formation governs new tables.** forge granted a job's role Lake Formation access to its table only when the output's binding declared a non-empty `governance.lakeFormation` block, so in an account that removed the `IAM_ALLOWED_PRINCIPALS` default for new tables, a stream without that block could not see its own table. The grant (`INSERT`, `ALTER`, `DESCRIBE`, `SELECT`, and `DELETE` for a batch job) is now emitted for such an output and for a stream's dead-letter table beside it, with a `count` that the plan decides from the account's settings: 1 where Lake Formation governs new tables, 0 where IAM alone decides, so an account that keeps the default creates nothing new. The identity that runs `fluid plan` and `fluid apply` needs `lakeformation:GetDataLakeSettings`. An output with a non-empty `governance.lakeFormation` block keeps its grants, and an EMR on EC2 job, which runs as the cluster's own role, gets none. See [Lake Formation writes](./advanced/spark-iceberg-aws.md#lake-formation-writes).

*(since 0.34.0, [forge-cli #1013](https://github.com/Agenticstiger/forge-cli/pull/1013), [forge-cli #1019](https://github.com/Agenticstiger/forge-cli/pull/1019))*

- **`fluid apply --mode reconcile` keeps the Spark streams running and deploys nothing.** It runs no `tofu`, no DDL and no build, and it takes no plan. It starts a stream that died again on its checkpoint, within its restart budget, when what the last apply deployed is what the contract compiles to. When it is not, it starts nothing, exits `1` and names what to run. `--build-id <stream>` picks one stream, and a keepalive, a scheduler task every few minutes, is what runs it. See [Reconcile mode](./cli/apply.md#reconcile-mode).
- **A Spark stream that died starts again within a restart budget, on a plain `fluid apply` too.** On EMR on EC2, Glue and a local build, a stream whose last run ended `FAILED` was an error until the build changed. It is started again on its checkpoint now, up to `execution.retries.maxAttempts` times per rolling hour (5 when unset, at most 10), each restart carrying `--fluid-restart-of <run id>`, and a spent budget is the error. EMR Serverless and EMR on EKS keep their own retries, and forge starts nothing on top of them. A run cancelled through the runtime is left stopped by `--mode reconcile` and started again by a plain `fluid apply`. `execution.retries` is no longer part of the config hash on EMR on EC2 and Glue, so a stream there that declares it restarts once on its next apply. A local run whose supervisor got a signal from outside forge, a shutdown of the machine say, reads as failed, not cancelled. Of two copies of one config the older is kept, where the newer was. See [The restart budget](./advanced/spark-iceberg-aws.md#the-restart-budget).
- **The scheduler policy `fluid-<product>-spark-caller` covers always-on streams, and its statements change shape.** It lets a role start, watch and stop a stream's runs and read its job config and runner, so a keepalive can run on MWAA. It holds one statement for each runtime, with every build's target, role and artifacts, where it held one for each build, which reached the 6,144-character limit of a managed policy at about six builds. It holds `kms:Decrypt` through S3 only, for those artifacts, so a bucket that encrypts them with a KMS key needs no IAM addition for the scheduler's role (the key's own policy must still allow it, unless it leaves that to the account's IAM policies). See [The caller's permissions](./advanced/spark-iceberg-aws.md#the-caller-s-permissions).

*(since 0.34.0, [forge-cli #1017](https://github.com/Agenticstiger/forge-cli/pull/1017))*

- **A destroy waits for an EMR Serverless application that is still being created or started.** A `CREATING` or `STARTING` application is waited for until it settles: a created one is deleted as it is, a started one is stopped first, and one still moving after `FLUID_SPARK_WAIT_SECONDS` refuses the apply. The refusal's hint names `iam:ListEntitiesForPolicy`, `emr-serverless:GetApplication` and `emr-serverless:StopApplication`, which the identity that runs the destroy needs beyond the runtime's list and cancel actions. See [When a build leaves the contract](./advanced/spark-iceberg-aws.md#when-a-build-leaves-the-contract).

*(since 0.34.0, [forge-cli #1012](https://github.com/Agenticstiger/forge-cli/pull/1012))*

- **An Iceberg table on Glue plans no change after an engine commits to it.** forge emitted the table's location with a trailing slash. Iceberg keeps it without one and writes it back into Glue on every commit, so each `fluid apply` after a commit planned an update (`~1`) for each table that had been written, and sent an `UpdateTable` while a stream kept committing. The location is now emitted as Iceberg keeps it. The first apply after the upgrade updates once, in place, the location of each Iceberg table that Glue still holds with the trailing slash, and a table in a Hive format keeps its trailing slash. See [Iceberg tables in Glue](./providers/aws.md#iceberg-tables-in-glue).

*(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))*

- **`fluid generate schedule` writes a keepalive DAG for an always-on stream that declares `execution.retries`.** On Airflow, a Spark stream that is not `trigger.availableNow` and not `trigger.type: continuous` gets a DAG whose one task, `fluid_keepalive`, runs `fluid apply <contract> --mode reconcile --build-id <stream> --yes` every 5 minutes, or on the build's `execution.orchestration.airflow.dagConfig.schedule`. A stream that died starts again on its checkpoint, within the restart budget that `execution.retries` sets, and a run fails when the stream cannot be kept running. A stream that already declares `execution.retries` gets the DAG from its next `fluid generate schedule` or `fluid generate artifacts`. A stream without `execution.retries` gets no DAG, as before. A contract whose only builds are such streams gets this DAG instead of `No build needs a DAG`; Prefect, Dagster and `fluid scaffold-composer` still write nothing for it. The worker needs the `FLUID_SPARK_*` settings and the forge release that the CI apply has. See [Keeping a stream running](./advanced/airflow.md#keeping-a-stream-running).

## Changes in 0.35.0

These changes are in 0.35.0.

*(since 0.35.0, [forge-cli #1022](https://github.com/Agenticstiger/forge-cli/pull/1022))*

- **A plan made from a `fluid ship --release-dir` release can be applied when the contract has a dbt build.** The release now holds `bundle.tgz.provenance.json`, listed in `release.json` `files` and outside `identity`. Through 0.34.0 `fluid apply` refused such a plan with `apply_plan_digest_bundle_mismatch`. `fluid ship` warns `release_provenance_missing` when it cannot write the file. See [Publishing a release](./cli/ship.md#publishing-a-release).
- **A plan can be applied in another checkout of the same tree.** When the paths the plan records are gone, `fluid apply` finds the contract through the provenance file beside the bundle it verified the plan against. The dbt files must still match the packed copy. See [The dbt project](./cli/apply.md#the-dbt-project).

*(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))*

- **`data-product-forge[profile]` installs flux-stats 0.7.0.** The extra asked for `flux-stats>=0.6.2,<0.7` in 0.34.0 and asks for `flux-stats[yaml]>=0.7.0,<0.8` now. Upgrade the extra with `pip install -U 'data-product-forge[profile]'`. `fluid profile` stops with `profile_statistics_unavailable` on an older flux-stats. See [fluid profile](./cli/profile.md).

## Changes in 0.36.0

These changes are in 0.36.0. They all concern `fluid profile` and FLUID SQL/1. A profile you pin by digest changes bytes, and a profile run can now be refused where it was not: read them before you re-profile.

*(since 0.36.0, [forge-cli #1024](https://github.com/Agenticstiger/forge-cli/pull/1024))*

- **Without `--bundle`, `fluid profile` declares a fidelity block from the contract and answers it.** Every `enum(...)` column gets a level histogram over every declared level. A number whose `validationRules` declare both ends of a range, each inside its type, gets a marginal histogram of about ten bins. Any other number of a bounded type, and every date and timestamp, gets quantiles at 0.25, 0.5 and 0.75. Each categorical `semantics.dimensions` entry on an `enum` column groups the other `enum` columns' level histograms by its levels; a column's groupings hold at most 10,000 cells together, and a grouping past that is left out and named. A number with neither a two-ended range nor a bounded type, such as a `decimal` without `(p,s)`, gets no such statistic, and the summary says so.
- **A profile that holds a quantile names format `1-1-0`.** flux-stats reads it from 0.7. A profile without `--bundle` of a contract with a bounded number, a date or a timestamp is now a `1-1-0` document with new bytes and a new digest, so a Simulation that pins the old digest has to pin the new one.
- **A record outside what the contract declares refuses the profile.** A level its type does not list, a value outside its type or its declared range, a strict bound included, stops the run with `profile_record_outside_declared_domain`. The refusal names the column and the row and never the value. Fix the data or the contract before you re-profile.
- **`fluid profile` profiles a whole data product in one call.** `--expose` repeats, and each expose takes its records as `--source <exposeId>=<location>`, with a database's table as `--table <exposeId>=<table>`. With no `--expose`, every expose a source names is profiled, in the contract's order. The result is one profile document whose `tables` hold every expose, written to `<contract id>.profile.json` unless `--out` names it. One `--expose` with one bare `--source` works as before. A source that pairs with no expose, an expose without a source, a source no `--expose` names and a second source for one expose are refused before any record is read, and a database source's password is masked in every refusal.
- **Several `--expose` flags used to keep only the last.** `--expose org --expose account --source org.csv` profiled `org.csv` as the `account` expose. Each flag now needs its own `--source <exposeId>=<location>`, and without one the run is refused with `profile_source_unpaired`; an expose named twice is `profile_expose_repeated`. Check a script that repeats `--expose`: what it profiled before was the wrong expose's records.
- **A CSV date column is read.** A column the contract types `date` reads a `YYYY-MM-DD` text as that day's midnight in UTC, as a Parquet date always read. It used to be refused. Anything but a calendar day written `YYYY-MM-DD` is refused as before.
- **A grouped statistic's `sampleSize` counts only non-null records.** It used to band the records its groups hold, which gave back how many records hold a value and a null `groupBy` key. It now bands the column's non-null records, as the column's ungrouped statistics do. Three further ways a count table could pin a small count are closed: a column's `distinctCount` is withheld under `D` when a level histogram counts the column or a grouped statistic groups by it, a number with a default histogram withholds its exact `sum`, `min`, `max`, `quantiles` and `distinctCount` under `D` and has no `mean/1`, and a column gets a histogram or quantiles on the same bins, not both.
- **FLUID SQL/1 moves a date by whole days, months and years.** `ADD_DAYS(d, n)`, `ADD_MONTHS(d, n)` and `ADD_YEARS(d, n)` take a date and a count of scale 0 and give a date. A month or year move keeps the day of the month or clamps it to the last day of a shorter month, so 31 January plus one month is 28 or 29 February. A NULL argument gives NULL, and a result outside 0001-01-01 to 9999-12-31 is NULL, never an error. Every dialect renders them with a guarded count, and Snowflake gets `DATEADD`, never its own `ADD_MONTHS`, which keeps month ends. The conformance vectors are version 1.1.0. See [fluid profile](./cli/profile.md).

## Changes in 0.37.0

*(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043), [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))*

- **A contract that applies on 0.36.0 can be refused on 0.37.0.** Beside a `secretRef`, every host the `connection` block names is now judged against `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, so the first `fluid apply` or CI run after an upgrade can stop at a host nobody listed. The hosts that are new are one in a query string or a query mapping, a URI that names a host anywhere in the block (`api_url: https://api.example.com`, say), a field named for a host under another setting (`options.host`), and an SSH tunnel in use. Before you upgrade a pipeline, run [`fluid secrets check`](./cli/secrets.md#fluid-secrets-check) on its contracts with the new release, which fetches nothing, and act on what it prints. A refusal that names a host, such as `to host 'api.example.com' (connection.api_url)`, takes an entry for that host in the operator's `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` (a shell or CI variable, not a project `.env`): `NAME@host` for an `env://NAME` reference, `<reference>@host` for another. A refusal that says `which this check does not read`, `more than a database name` or `could not be determined` names no host that an entry could match. For a host in a query string or a query mapping, move it into the URI's host part or the connection's `host` field, where an entry judges it; for the others, write a plain URI or the database's own name. An entry for any host (`NAME@*`, a bare `NAME`, `<reference>@*`) clears all of them, and then nothing is judged. The check reports one host per reference at a time, so run it again after each change. See [Hosts a connection can name another way](./cli/secrets.md#hosts-a-connection-can-name-another-way) and [Hosts a connector takes from its own settings](./cli/secrets.md#hosts-a-connector-takes-from-its-own-settings).

*(since 0.37.0, [forge-cli #1051](https://github.com/Agenticstiger/forge-cli/pull/1051))*

- **A Debezium or Kafka Connect build fails on a `${...}` expression in contract text.** The source, `properties.debezium`, `properties.kafka-connect` and the sink's config may no longer hold `${`, in a value of any type or in a key. The build fails before it reads a secret, writes a file or makes a REST call, with `<path> holds a ${...} expression (the value is not shown)`. That includes a config-provider reference such as `${file:/path:key}` on a Kafka Connect build, and a Java replacement such as `transforms.route.replacement: "${tbl}"` in an `extra_config`; `$1` still works. A contract that validates and applies on 0.36.0 can fail on `main`, because `fluid validate` does not check this. Write the value itself, and a secret as a `secretRef`. See [Contract text a connector expands](./advanced/source-aligned-acquisition.md#contract-text-a-connector-expands).
- **A credential that holds `${` is refused for embedded Debezium Server.** The operator's secret counts: `debezium config entry <key> holds ${ in its value (the value is not shown)`. Change the credential. A Kafka Connect build does not check a resolved secret.
- **A connection block of more than 10,000 values has a refusal of its own.** `... over a connection block that holds more than 10,000 values, more than this check reads`, where it read `a host that could not be determined` before.

*(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043))*

- **The secret destination check reads more than `host`.** Beside a `secretRef`, `fluid validate` and `fluid apply` now refuse a query string that names a host (`host`, `hostaddr` and others, in a URI field or in `jdbc_url_params`), URL syntax in `database` or `dbname`, a URI whose authority a database client could read as another host, the host of an SSH tunnel in use, a host with an IPv6 zone id, and a host in `sqlalchemy_url` that has no entry. The operator can allow a reference for any host. A tunnel needs an entry for its host, and a loopback database host behind it needs `NAME@localhost`. A Debezium `extra_config` that sets `database.port`, `database.dbname`, `database.names` or `connector.class` is refused whatever the allowlist says. See [Hosts a connection can name another way](./cli/secrets.md#hosts-a-connection-can-name-another-way).
- **A runner keeps each connection field in its own part of the URL.** dlt's `sql_database` source, the Kafka Connect JDBC source and Debezium fail the build, with or without a secret, when `host` or `database` holds URL syntax or a port is not a number. dlt's `drivername` has to be `dialect[+driver]`, such as `postgresql+psycopg`.
- **`NAME@*` allows any host for `env://NAME`.** In `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` it used to name a literal host `*`, which no destination matches. A bare `NAME` and `env://NAME@*` already meant any host.
- **Refusals name the field they judged and print no value from the environment.** A refusal reads `... to host 'db.example.com' (connection.host) as a credential`. At `fluid apply`, a host that came from a placeholder appears as `the host '{{ env.PGHOST }}' renders to (connection.host)`, where it used to show the value it rendered to, and a keyword string shows its host part and not the password beside it. A script that matches the old wording can match `would send` and `as a credential`, which are in both. A URI whose query names a host no longer waits for `fluid apply` when its host part is a placeholder, and a placeholder that names a tunnel host waits as `host` does.
- **An OpenBao or Vault address with an IPv6 zone id is not loopback.** `http://[::1%25lo0]:8200` needs `https` now.

*(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))*

- **`fluid ship` opens a wrapped store token once and hands it to every stage.** A response-wrapped OpenBao or Vault token (`FLUID_VAULT_WRAPPED_TOKEN`) opens once, and ship runs each stage as its own process, so only the first stage that reached the store could use it: with OpenBao state encryption, `diff` spent it and `apply` failed. A ship of two or more stages now opens it before the first stage, hands each stage the token through a pipe (`FLUID_VAULT_SHIP_TOKEN_FD` names it, and `FLUID_VAULT_SHIP_TOKEN` carries the token on Windows) and revokes it when the run ends. dbt, a project's build steps and the stage's other child processes never see the token, and `tofu` gets it only for OpenBao state encryption. A wrapper that cannot be opened stops the run before any stage, with exit 2. A wrapper serves one `fluid ship` invocation, so a run split over several invocations needs one for each. A ship of one stage works as before. See [A wrapped store token](./cli/ship.md#a-wrapped-store-token).
- **A `fluid ship` stage no longer imports modules from the checkout.** A `yaml.py` or a `fluid_build/` in the contract's directory used to run inside every stage, before the CLI started, with your environment. See [Where it runs](./cli/ship.md#where-it-runs).
- **Generated GitHub Actions workflows pin newer commits of four actions.** `actions/checkout` v4.4.0, `google/osv-scanner-action` v2.7.1, `github/codeql-action/upload-sarif` v3.39.4 and `anchore/sbom-action` v0.24.3. A workflow you generated keeps its old commits until you run `fluid generate ci` again. See [What each system gets](./advanced/operating-in-ci.md#what-each-system-gets).
- **`fluid doctor` reports the auth method `ship-token`** in a process that `fluid ship` handed its store token to.
- **`tofu --version` runs with a short environment.** The check that runs before a cloud apply and before `fluid diff` used to get every variable of the job. It now gets `PATH`, `HOME`, what a Go program needs on Windows, and `TOFU_CLI_PATH` and `GITHUB_OUTPUT`. See [What `tofu` gets from the environment](./cli/apply.md#what-tofu-gets-from-the-environment).

*(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))*

- **The secret destination check reads the settings a connector takes a host from.** Beside a `secretRef`, `fluid validate` and `fluid apply` refuse a host key in a mapping a connector reads as query parameters or driver arguments (`sqlalchemy_url_query`, `sqlalchemy_options`, `connect_args` under `sqlalchemy_eng_params`, any `*_query` mapping, `jdbc_url_params` as a mapping), `socketFactory`, `socketFactoryClass` and `FILEDSN`, a parameter name that holds connection-string syntax, a `connect_args` value that holds `;`, `{` or `}`, a URI or a field named for a host under any other setting of the block, a JDBC URL that is not an embedded database, and a block of more than 10,000 values. The operator can allow a reference for any host. See [Hosts a connector takes from its own settings](./cli/secrets.md#hosts-a-connector-takes-from-its-own-settings).
- **Some setups need no entry.** An absolute socket path in a query's `host` or `unix_socket` names this machine. A Singer tap's `ssh_tunnel` is off when its `enable` is absent, false or empty, and Airbyte's `tunnel_method` is off when it is `NO_TUNNEL` in any letter case, so neither needs an entry for its host. A `#` in a query string ends no parameter.
- **A Debezium `extra_config` may not set more.** Under `database.` or `driver.`, `hostname`, `port`, `dbname`, `names`, `url`, `password` and `protocol` are refused whatever the allowlist says, and so are a driver property that names a host (`failoverPartner`, `serverName`, `PGHOST`, `socksProxyHost`, `socketFactory`) and Oracle's `rac.nodes`.
- **A refusal quotes less.** A keyword connection string shows its host only when the host comes before a key that may hold a secret, and a host that is not a plain name or address (`user:password@host`, a path) is not quoted: `the host in connection.host`. At `fluid apply` a host is quoted as written only when the `connection` block the contract wrote holds it in that field, and a refusal for a rendered database name says `holds a character`.

## Also in 0.37.0

Features: `fluid import pyspark` and `fluid import airflow` ([guide](./advanced/importing-existing-pipelines.md)), `fluid generate pyspark-schema` ([page](./cli/generate-pyspark-schema.md)), `fluid datamesh-manager` batch `publish`, `promote` and `status` ([page](./cli/datamesh-manager.md)), the `freshness` dimension in `fluid verify` ([page](./cli/verify.md#freshness-of-an-iceberg-table)), `--odcs-version 3.2.0` ([page](./cli/odcs.md)), `fluid runs status --release-dir` ([page](./cli/runs.md)), `--adopt-tables` ([page](./cli/apply.md)), prebuilt PySpark package builds and Iceberg commit stamps ([page](./advanced/spark-iceberg-aws.md)), `fluid schedule-sync --airflow-url` ([page](./cli/schedule-sync.md)), `fluid describe --commands` ([page](./cli/describe.md)).

What to do when you upgrade:

- **An existing Glue table forge did not make is no longer taken over silently.** `fluid apply` refuses it with `table_adoption_requires_flag`. Pass `--adopt-tables` after reviewing the match. A table forge made for the same product is re-attached as before. A table forge made from a contract over 50 KB before 0.37.0 has no product id: add the table parameter `fluid_product_id=<product id>` once, with the writers paused, using `aws glue update-table` with `--version-id` from a fresh `aws glue get-table`. See [Adopting existing Glue tables](./cli/apply.md).
- **`--fail-on-breaking` fails on a changed product id.** A contract that only changed its id passed before. Keep the id, or see [A changed product id](./cli/diff.md).
- **Every running Spark stream is replaced once** by the first `fluid apply` after the upgrade, by a cancel. A plan made before the upgrade is refused with `apply_spark_artifact_mismatch`: plan again.
- **`fluid apply` waits on a released Spark stream** for up to `FLUID_SPARK_RELEASE_PROBATION_SECONDS` (300 by default, `0` turns it off). A run that fails in that time is rolled back and the apply fails. Set it to `0` where a scheduler's timeout is shorter. See [Rolling back a failed release](./advanced/spark-iceberg-aws.md).
- **A scheduled run has its own run id.** Under a scheduler the run id comes from the scheduler's job and run, no longer from `.fluid/run-id.txt`. `FLUID_RUN_ID` still wins.
- **Entropy Data's product list is read whole or not at all.** A bad page is now a typed error.

## Changes in 0.38.0

These changes are in 0.38.0. Four need an action before you upgrade a pipeline: a stream's identity needs `s3:ListBucket`, a secret may not sit in a maintenance option, a live Iceberg table in Glue is no longer updated in place, and short credentials are now masked in output.

### Steps to take

1. **Grant `s3:ListBucket` on the release prefix to the identity that runs `fluid apply` for a Spark stream.** Limit it to the build's prefix, `_fluid/spark/<product>/<build>`, and nothing wider. Without it S3 answers a missing key with 403, so forge cannot tell a missing failed-release marker from a refused one. *(since 0.38.0, [forge-cli #1062](https://github.com/Agenticstiger/forge-cli/pull/1062))* When the job config reads but the marker read is refused, the start now fails closed with `apply_spark_artifact_read_denied`, and the error names the marker's key; in 0.37.0 forge read the marker as missing, with a warning. A throttle or a timeout while reading the job config beside the marker is reported as a read failure, not as a denial. `FLUID_SPARK_ACCEPT_FAILED_RELEASE=1` lets one apply start through, but it also skips a real failed-release marker, so never set it permanently, a keepalive's environment least of all. See [Rolling back a failed release](./advanced/spark-iceberg-aws.md#rolling-back-a-failed-release).
2. **Move a secret out of a maintenance action option.** An option whose key names a credential (`api_key`, `password` and the like) is refused by `fluid validate`, `fluid plan` and `fluid apply`, whatever its value, and the message does not show the value. Before, such a value reached `plan.json` and the deployed job config. Put the secret in a connection or a secret reference the action's package reads itself. *(since 0.38.0, [forge-cli #1063](https://github.com/Agenticstiger/forge-cli/pull/1063))* See [Iceberg table maintenance](./advanced/spark-iceberg-aws.md#iceberg-table-maintenance).
3. **Expect short credentials to be masked.** A password or a token under a credential-named key is now replaced by `***REDACTED***` in logs and output (`[REDACTED]` in the Snowflake provider's logs) even when it is short. Before, a short value was left as it was unless it had a known shape. A script that reads such a value out of a log line stops finding it. *(since 0.38.0, [forge-cli #1063](https://github.com/Agenticstiger/forge-cli/pull/1063))*
4. **Plan again after upgrading if you hold a saved plan that updates a live Iceberg table in place.** `fluid apply plan.json` refuses it. See the first item below.

### What changed

- **A live Iceberg table in Glue is not updated in place by `fluid apply`.** A change to its description, column comments or columns is held, and the run prints what waits. To apply it, change the table through its Iceberg catalog (`ALTER TABLE ... SET TBLPROPERTIES ('comment' = '...')`, or `ALTER TABLE ... ALTER COLUMN ... COMMENT '...'`, in Spark), whose commit writes Glue with the version it read; or pause the table's writers and run `fluid apply --allow-iceberg-update` once. A table whose Iceberg schema changed outside the contract gets the note on every apply while the two differ. A saved plan made before this release that updates a live Iceberg table in place is refused by `fluid apply plan.json`: plan again. A plan that `tofu show -json` cannot read back is refused when it changes anything in place, even with `--allow-data-loss`. See [Live Iceberg tables are not updated in place](./cli/apply.md#live-iceberg-tables-are-not-updated-in-place). *(since 0.38.0, [forge-cli #1054](https://github.com/Agenticstiger/forge-cli/pull/1054))*
- **A contract declares each Iceberg table's maintenance, and forge runs it beside the table's stream (schema 0.7.7).** `exposes[].iceberg.maintenance` takes compaction, manifest rewrites, snapshot expiry, orphan-file removal and a package's own actions. `fluid plan` lists a `spark.maintain` action, `fluid generate schedule` writes a maintenance DAG, and `fluid apply --mode maintain --expose-id <expose>` runs it. The change is additive: a contract without the block behaves as before. See [Iceberg table maintenance](./advanced/spark-iceberg-aws.md#iceberg-table-maintenance). *(since 0.38.0, [forge-cli #1057](https://github.com/Agenticstiger/forge-cli/pull/1057))*
- **Generated Airflow DAGs can alert on failure, retry, success and a missed SLA.** A contract with no `alerts` block renders the same file as before. `fluid plan` and `fluid apply` now run the same alert-route checks as `fluid validate`, and a schema error under `alerts` no longer quotes the field's value. See [Alerts](./advanced/airflow.md#alerts). *(since 0.38.0, [forge-cli #1056](https://github.com/Agenticstiger/forge-cli/pull/1056))*
- **Generated Airflow DAGs can serialize the writers of a table.** With `orchestration.airflow.poolPerOutputTable: true` (0.7.7), each task that writes an output table runs in a one-slot pool named after the table. It is off by default. A build that writes more than one table is refused, so declare one output per build. `fluid schedule-sync --airflow-url` creates the pools Airflow lacks and never changes one that exists; without `--airflow-url`, `fluid generate schedule` and `fluid schedule-sync` print the `airflow pools set` lines. See [Writer pools](./advanced/airflow.md#writer-pools). *(since 0.38.0, [forge-cli #1062](https://github.com/Agenticstiger/forge-cli/pull/1062))*
- **The DAGs `fluid generate schedule` writes for AWS, GCP and Snowflake set `max_active_runs=1`**, as the `fluid apply` DAGs already did, so two runs of one DAG never write the same tables at the same time. A DAG that relied on overlapping runs now queues the second run. *(since 0.38.0, [forge-cli #1062](https://github.com/Agenticstiger/forge-cli/pull/1062))*
- **In the 0.7.7 preview, `airflowOrchestration.dagId` is optional and takes Airflow's own spelling.** `dagId` and `airflowTask.taskId` follow Airflow's rule for these ids (ASCII letters of either case, digits, underscore, dot and dash, at most 250 characters), so every id the lowercase rule took is still taken. `fluid validate` refuses an empty id, a space, a slash and an id over 250 characters. *(since 0.57.0 an id over 250 characters is a warning.)* The schemas for 0.7.6 and older are unchanged: a contract written for them keeps lowercase ids. *(since 0.38.0, [forge-cli #1059](https://github.com/Agenticstiger/forge-cli/pull/1059))*
- **`fluid import airflow` follows Python tasks.** A `PythonOperator` or `@task` function is read for the Spark jobs it submits, and the conventions file gains `submit_helpers`. A dict key written before a `**` spread that does not fold is no longer taken as known, so what it names is reported as not read. A DAG or task id with capitals is now kept, recorded under the importer's identifier of it. See [Importing existing pipelines](./advanced/importing-existing-pipelines.md). *(since 0.38.0, [forge-cli #1055](https://github.com/Agenticstiger/forge-cli/pull/1055), [forge-cli #1058](https://github.com/Agenticstiger/forge-cli/pull/1058))*
- **`fluid profile` answers a FLUX profile request, profiles boolean columns and can release a table under differential privacy.** `--request FILE` measures what a request lists and nothing else, and names each item it cannot answer as `Not measured`, with the reason. `--privacy-unit` with `--rho` and `--release-record` releases a table under zero-concentrated differential privacy (profile format 1-2-0); it needs the `[privacy]` extra only when a selection runs. A column typed `boolean`, `bool` or `bit` is read as the category `false` or `true`. A histogram over a declared range now ends at the column's maximum, so a bundle written from the profile no longer reads a maximum the contract never declared. The `[profile]` extra takes flux-stats `>=0.9,<1`; a flux-stats below 0.9 is replaced when the extra is installed. See [fluid profile](./cli/profile.md). *(since 0.38.0, [forge-cli #1040](https://github.com/Agenticstiger/forge-cli/pull/1040))*
- **`fluid datamesh-manager publish|promote|status --format json` print a typed error on stderr**, so stdout stays one JSON document.

### Security

- **Both redaction layers mask more.** A short credential under a credential-named key, a token of 16 or more characters that is the only user info of a URL, AWS SigV4 `Authorization` values, camelCase alert keys (`routingKey`, `integrationKey`, `genieKey`), Teams and Discord webhook URLs, the `sig=` of a signed URL, a credential key spelled with hyphens (`x-api-key`) and a log argument that is an object. The Zenduty, Opsgenie and PagerDuty connection values of an alert route are masked too. *(since 0.38.0, [forge-cli #1063](https://github.com/Agenticstiger/forge-cli/pull/1063))*
- **The importer's command-line scrubber masks `--login user/pw`, a split `--conf <secret.key> <value>` and a provider token in a path segment.** An exported ODCS `catalogUrl` never carries a password, and a Data Mesh Manager error body that echoes the API key no longer shows it. *(since 0.38.0, [forge-cli #1063](https://github.com/Agenticstiger/forge-cli/pull/1063))*
- **A `.` or `..` segment in an object-store binding location, or in a Data Mesh Manager product id, is refused.** *(since 0.38.0, [forge-cli #1063](https://github.com/Agenticstiger/forge-cli/pull/1063))*

### Also in 0.38.0

A Jenkins `GENERATE_EMIT` default that includes `opds`; GitHub Actions uploads that keep their dot folders; a `parquet_variant` column read as a variant by the live `fluid diff` of a DuckDB table; an Airflow client that bounds the whole time it takes to read an answer; generated DAG file names that differ only in case are refused; and a generated Glue table helper that leaves Iceberg tables alone. The full list is in the forge-cli [CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md).

## Changes in 0.39.0

These changes are in 0.39.0. Six need an action, and only if they apply to you: a saved plan that holds a Spark action, every running Spark stream (it restarts once), a maintenance DAG that runs before the next `fluid apply`, orphan removal on a REST-catalog table, a command plugin that takes a core command's name, and a FLUX simulation pinned to a profile that lists facts. Everything else is additive or loosens a rule that was wrong.

### Steps to take

1. **Plan again after upgrading if you hold a saved plan with a Spark action.** `fluid apply plan.json` refuses a plan made by 0.38.0 or earlier that lists a `spark.reconcile` or a `spark.maintain` action, with `apply_spark_artifact_mismatch`: the runner changed, and a maintenance action now also lists each plugin action (`actions[]`) and carries other compaction options. Run `fluid plan`, then `fluid apply`. A plan with no Spark action is not affected. *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* To check: `fluid apply plan.json --dry-run` on a plan made by 0.38.0 prints the refusal, and on a plan made by 0.39.0 it does not.
2. **Expect each running Spark stream to restart once on its next `fluid apply`, on its checkpoint.** The runner file changed, and a build's config hash covers the runner's sha256, so the hash of a Spark build whose contract did not change is another one: apply asks the running stream to stop between batches, and starts it again on the same checkpoint. A stream that a 0.37.0 or later `fluid apply` started has a stop key, and one that an older apply started is cancelled instead. A build that runs to completion is not restarted, and its next run uses the new runner. Apply when a restart is acceptable. *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* To check: `fluid plan` on the same contract with 0.38.0 and with 0.39.0 lists a different `configHash` and `runnerSha256` for each `spark.reconcile` action and the same `jobConfigDigest`. See [Starting and reconciling runs](./advanced/spark-iceberg-aws.md#starting-and-reconciling-runs) and [Replacing a changed stream](./advanced/spark-iceberg-aws.md#replacing-a-changed-stream).
3. **Run `fluid apply` once for each product whose tables declare maintenance, before the next scheduled maintenance run.** The maintenance job config changed (the runner, and compaction now writes `max-concurrent-file-group-rewrites=5`), and `fluid apply --mode maintain` starts a run only with the config that the last `fluid apply` deployed when that is the config the contract compiles to now. Step 2's apply does this too. *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* To check: `fluid apply contract.fluid.yaml --mode maintain --expose-id <expose> --dry-run` lists `max-concurrent-file-group-rewrites=5` on its compaction line.
4. **Check that the Spark runtime of a REST-catalog table has Iceberg's prefix listing.** Orphan removal on a table in an Iceberg REST catalog (such as Lakekeeper) now lists only the table's own folder, through Iceberg's prefix listing. A Spark runtime whose Iceberg has none stops that step with an error and deletes nothing, and compaction and snapshot expiry still run. A Glue-catalog table keeps the default listing. *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))* To check: the first scheduled `removeOrphanFiles` step of such a table ends without that error.
5. **Give a command plugin command names of its own.** A `fluid_build.commands` plugin that asks for the name of a core command or of another plugin's command is skipped whole, with a `cli_plugin_command_shadow` warning that names the plugin and the command, and the other plugins still load. Rename the command it adds. On Python 3.10 such a plugin used to replace the core command without a word, and on Python 3.11 and later it failed with `Failed to load CLI plugin <name>: ArgumentError`. *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))* To check: `fluid describe --commands` loads every plugin and prints no `cli_plugin_command_shadow` warning. See [Command names are new ones](./sdk-and-plugins/reference/entry-points.md#command-names-are-new-ones).
6. **Profile again, and pin again, if a FLUX simulation pins a profile that lists facts.** `fluid profile --request` now checks the facts of a table together, so a fact that 0.38.0 published may be withheld (`C` in the document, `D` in the summary), and the profile's digest changes with it. Read the report, then update the digest your simulation pins. A profile with no facts is not affected. *(since 0.39.0, [forge-cli #1066](https://github.com/Agenticstiger/forge-cli/pull/1066))* See [The facts of a table are checked together](./cli/profile.md#the-facts-of-a-table-are-checked-together).

### What changed

- **Iceberg maintenance for a table forge does not write (schema 0.7.7 preview).** `exposes[].iceberg.maintenance.runtime` takes the place of `build` for a table that no forge build writes, such as one whose streams run on its team's own runner. It names `emr-serverless`, `emr-ec2` or `emr-eks` with the runtime's target and an explicit `executionRoleArn`, or `local` for a table in an Iceberg REST catalog on platform local. `glue` is refused. The operator's `FLUID_SPARK_EXECUTION_ROLE_ALLOWLIST`, `FLUID_SPARK_TARGET_ALLOWLIST` and `FLUID_SPARK_CONF_ALLOWLIST` apply to it, the role must be able to read the run's files under `_fluid/spark/<product>/maintain_<expose>/`, `removeOrphanFiles` needs an explicit `olderThan` there, and `fluid validate` warns when it is under `P3D`. The maintenance DAG has no writer build, so its `BUILD_ID` is empty. The change is additive: a contract without `runtime` behaves as before. See [A table forge does not write](./advanced/spark-iceberg-aws.md#a-table-forge-does-not-write). *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))*
- **The plan binds each maintenance action on its own.** The `spark.maintain` action lists `actions[] = {name, kind, distribution, version, statementsSha256}`, never the SQL. `fluid apply` compares the actions by name, and refuses with `apply_plan_digest_maintenance_actions_changed` (plan-binding kind `maintenance-actions-changed`) when an action's statements hash differently or only one side lists it. The message names the action and the package and version on each side. A new version that renders the same statements only warns. See [A package's maintenance action](./advanced/spark-iceberg-aws.md#a-package-s-maintenance-action). *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))*
- **Compaction in a maintenance run rewrites at most 5 file groups at once.** The job config now says `max-concurrent-file-group-rewrites=5`, Iceberg's own default, unless `compaction.maxConcurrentRewrites` sets another value. Partial progress stays on, so a conflict with a live writer fails only one file group. *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))*
- **Two runner fixes for table maintenance.** A maintenance run started through `spark-submit` (`fluid apply --mode maintain` on `runtime: local`) stopped with `NameError` before its first step, because the runner's script entry point sat above the maintenance functions. And on a table in an Iceberg REST catalog (such as Lakekeeper), removing orphan files waited on Hadoop S3A credentials that the catalog never hands out. The runner now lists through the table's own FileIO, under the table's location and a `/`, so a sibling table whose location starts the same is never listed. A Glue-catalog table keeps the default listing. There is nothing to configure: the fixes arrive with the runner that `fluid apply` uploads, so run `fluid apply` (step 3). *(since 0.39.0, [forge-cli #1068](https://github.com/Agenticstiger/forge-cli/pull/1068))*
- **`fluid import airflow|pyspark SOURCE --check` is a drift gate.** It compares the DAGs or job files with the contracts the import wrote, writes nothing, and exits 0 (in sync), 1 (drift) or 2 (it cannot decide). `--format text|json|github`, `--strict` and `--out-report PATH` shape the report. `fluid generate ci --add import-drift` puts it in a generated pipeline for every CI system. See [Checking for drift in CI](./advanced/importing-existing-pipelines.md#checking-for-drift-in-ci) and [Add-ons](./advanced/operating-in-ci.md#add-ons). Output without the add-on is the same bytes as before. *(since 0.39.0, [forge-cli #1067](https://github.com/Agenticstiger/forge-cli/pull/1067))*
- **An alert route names a connection only when its kind has no default.** A kind with `requires_connection` and a `default_connection` refused every route that named none in 0.38.0. A route that names none now uses the default, in the notifier's arguments and in the DAG's notes, and a connection the route names wins. `webhook` still needs one. See [Extending alerts](./advanced/airflow.md#extending-alerts). *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))*
- **`data-team` is template residue at `metadata.owner.team` only.** `fluid validate` no longer warns (`contract_template_residue`) about `channel: data-team` in an alert route, or a tag or a label of that name. A run with `--strict` that failed on one of those now passes. See [`fluid validate`](./cli/validate.md). *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))*
- **The entry point of a command plugin is any callable `(subparsers) -> None`**, whatever it is named. The docs and `AGENTS.md` said `register(subparsers)`. *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))*
- **The 0.7.7 `dagId` and `taskId` patterns end where the value ends.** They ended in `$`, which Python's `re` also matches before a final line break, so a validator that runs `pattern` as it is (stock `jsonschema`) took `"abc\n"` where an ECMA-262 validator, such as node's, refused it. `fluid validate` already refused it. Both patterns now end in `(?![\s\S])`, as 34 other patterns of the file do, and `minLength` 1 and `maxLength` 250 are unchanged. The descriptions now say the schema takes the ASCII part of Airflow's rule: Airflow's own pattern also takes Unicode letters and digits. A contract that passed `fluid validate` before still passes. The [0.7.7 reference](./reference/contract-0.7.7.md) shows the new text. *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))*
- **`fluid profile --privacy-unit` warns when `--rho` is above 1.** The release still runs, and `--rho` still takes any number above zero. The warning cites OpenDP's rule of thumb (an epsilon of at most 1, rho 0.5) and the rho of about 2.6 to 7.7 that the US Census Bureau's 2020 Census products used. The `--privacy-unit` help now says what the privacy unit is: one row of the unit's expose, or with `--release-table` or `--unit-key` every row that belongs to one entity. A script that treats any output on stderr as failure sees the warning. See [Releasing a table under differential privacy](./cli/profile.md#releasing-a-table-under-differential-privacy). *(since 0.39.0, [forge-cli #1066](https://github.com/Agenticstiger/forge-cli/pull/1066))*

### Also in 0.39.0

`fluid profile --help` imports at most 328 modules beyond the plain CLI, one more than before, which keeps the startup budget test from failing in an environment with more packages installed. The full list is in the forge-cli [CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md).

## Changes in 0.40.0

These changes are in 0.40.0. One may need an action, and only if you use the new `fluid profile` options: the `[profile]` extra now asks for flux-stats 0.11. Everything else is additive, and a profile that uses none of the new options keeps the format and the bytes it had.

### Steps to take

1. **Upgrade the `[profile]` extra if you use a new `fluid profile` option.** The extra asks for `flux-stats[yaml]>=0.11,<1` now, the first release that holds rank correlations, the follows reach of a release and profile format 1-4-0. It asked for `>=0.9,<1` in 0.39.0. Run `pip install -U 'data-product-forge[profile]'`. A profile that uses none of the new options still runs on an older flux-stats. A request of format 1-2-0, which can ask for rank correlations, is refused by an older flux-stats's request reader with `profile_request_refused`, and a noisy rank correlation or `--follow` stops with an error that says it needs flux-stats 0.11. *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* To check: `pip show flux-stats` reports 0.11 or newer after the upgrade. See [fluid profile](./cli/profile.md); `fluid profile --help` lists the new flags (`--row-floor`, `--clique-method`, `--follow`).

### What changed

- **`fluid profile --request` answers more of a profile request: format 1-2-0 asks, in a profile of format 1-4-0.** A table's `rankCorrelations` are answered with one `kendallTau/1` or `spearmanRho/1` entry (`columnPairs`) for each pair of the listed columns, in the order the request lists them. A correlation over fewer than the records the group-size check needs is withheld like any other group. A table's `cliqueColumns` are answered with one two-way statistic for each pair of the first 32 listed columns, and the pairs not measured are named in the report with the reason. A relationship's `groupBy` asks its statistics grouped by each named parent column, and its `linked` asks a child column's histogram grouped by a column of the parent row its key reaches (`groupByLink`). Each group of a grouped statistic is checked on its own, and the rows of a parent with no value in the column are never a group. A profile names the least format that holds it, so a profile with none of these keeps the format and the bytes it had. `--row-floor N` (a public count of 2 or more) is written as the `rowFloor` of each rank correlation, and the records are counted as the larger of their number and N; without it a rank correlation states no floor. *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))*
- **`fluid profile --privacy-unit` releases rank correlations and clique marginals over numbers and timestamps.** Each noisy rank correlation carries `--row-floor` (default 1000) as its public `rowFloor`. Its sensitivity for one row is 4 / (floor + 1) for Kendall's tau and 9 / (floor + 1) for Spearman's rho, times the rows one unit contributes (at least two in a keyed or related release, since replacing a row can change which row of a unit is kept). The value is rounded onto a lattice of 2^20 steps per sensitivity and an exact discrete Gaussian is added on it, so no floating-point noise is drawn. A clique that holds a number or timestamp column is released as `cliqueMarginal/2` on the public bins of the column's declared range, and the bins are never chosen from the data. The cliques are chosen with OpenDP's AIM or, with `--clique-method mst`, its MST, and the profile records the method, the OpenDP version and the tenth of `rho` the choice cost in `cliqueSelection`. Each noisy statistic is one part with an equal share of the rest, and every noise block is in the profile's account once. *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))*
- **`fluid profile --privacy-unit --follow PARENT.COL[,COL]=CHILD.COL[,COL]:MAX` makes the unit follow its child rows.** The unit is a row of the privacy unit's expose with at most MAX of its children through each followed relationship, and repeating the flag follows a tree. The profile names the follows in `privacy.privacyUnit.follows` (format 1-4-0), and the tree is checked before any record is read. A parent's children are cut to MAX by a keyed priority that reads only that parent's children, a child that is dropped takes its descendants, and a row that follows no kept row is dropped, so what a unit keeps depends on the seed and that unit alone. The release holds every table the unit reaches, each charged for the rows one unit contributes to it, and a noisy children-per-parent histogram for each declared relationship (bins 0 to MAX when followed, and a cap whose bins pass the release's cell limit is refused by name; a fixed public ladder when not), grouped by parent columns, and histograms grouped through a link by the contract's levels, each charged as a count table of the child. A table the unit does not reach is treated as fixed: the report names those tables and warns when a labelled (`pii` or `restricted`) column of one groups a noisy statistic. `--follow` is not combined with `--release-table`, `--unit-key` or `--max-rows-per-unit`. `--rederive` draws the same release again from the record, which now holds each part. *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))*

## Changes in 0.40.1

`0.40.1` publishes the container image that 0.40.0 did not get. Nothing needs an action. The PyPI package is the same as 0.40.0 apart from the change in the last item.

- **The container image is published again.** The release's image scan stopped the 0.40.0 image on CVE-2026-119170, a regression in how CPython 3.14.10's `hashlib` enforces FIPS algorithms, which matters only where OpenSSL runs in FIPS mode. The image does not run it so, and the fix is in CPython 3.14.11, which was not out when 0.40.1 was cut. The scan's configuration lists the CVE with that reason until a `python:3.14-slim` with CPython 3.14.11 ships. *(since 0.40.1, [forge-cli #1076](https://github.com/Agenticstiger/forge-cli/pull/1076))*
- **Five names that nothing read are gone from the profiler and its tests.** They are `_COUNT_KINDS`, and the `itertools`, `math`, `_stats` and `selection` imports, as GitHub code quality found. *(since 0.40.1, [forge-cli #1076](https://github.com/Agenticstiger/forge-cli/pull/1076))*

## Changes in 0.41.0

These changes are in 0.41.0. Most of the actions are for the MCP output port, `fluid profile`, and contracts that use `{{ env.* }}` placeholders, duplicate keys or acquisition builds; each step says when it applies. A contract and a pipeline that use none of these behave as before, apart from the items under What changed below.

### Steps to take

#### If you serve the MCP output port

1. **Move each row filter to `exposes[].policy.authz.rowFilters`.** The gateway no longer reads `policy.rowFilters`, a key no contract schema allows, and refuses an expose that still carries it, on every call and at `serve`. Write one `{principal, where}` entry per principal, with the value in the predicate (`tenant_id = 'acme'` for `tenant:acme`), on `fluidVersion: "0.7.6"`. Serve such an expose over HTTP with JWT auth and map the claim that carries a caller's principal: `FLUID_MCP_JWT_CLAIM_MAPPING=<claim>=principal`. To check: `fluid validate` accepts the contract, and `fluid mcp output-port serve` starts. See [Row-level security](./advanced/mcp.md#row-level-security-—-policy-authz-rowfilters). *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
2. **Check what `query_sql` and `sample` read, for every caller.** On every expose, readers that no row filter narrows included, `sample` returns only the columns `contract.schema` declares, and `query_sql` reads only those columns of the exposed table, calls only listed functions, and refuses a join with another table or a catalog view. Both refuse an expose that declares no column, or whose declared columns are all restricted, and a declared column whose name is not a plain identifier (a letter or underscore, then letters, digits and underscores) refuses `query_sql` on its expose unless it is restricted. To act: declare the columns a caller reads, read another table through its own expose, compute a value elsewhere, and rename such a column or expose it through a view. See [`query_sql`](./advanced/mcp.md#query-sql). *(since 0.41.0, [forge-cli #1110](https://github.com/Agenticstiger/forge-cli/pull/1110))*
3. **Write a narrowed caller's `query_sql` conditions as typed comparisons.** For a caller that a row filter narrows, compare a column with a constant of its own type: `DATE '2024-01-01'` or `CURRENT_DATE` for a date (not `'2024-01-01'`), `now()` for a timestamp with a time zone. A type `contract.schema` declares must agree with the table's own type. See [What a caller a row filter narrows may write in `query_sql`](./advanced/mcp.md#what-a-caller-a-row-filter-narrows-may-write-in-query-sql). *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
4. **Give the gateway a least-privilege database role.** On Postgres, the driver refuses every read of an expose with row filters when its role is a superuser, or a member, directly or through another role, of `pg_read_server_files`, `pg_write_server_files`, `pg_execute_server_program`, `pg_monitor`, `pg_read_all_data`, `pg_read_all_settings` or `pg_read_all_stats`, and warns on any other expose. On BigQuery, grant the gateway's service account a read permission in `accessPolicy` and name it in no row filter, or BigQuery returns it no rows. See [The database role of the gateway](./advanced/mcp.md#the-database-role-of-the-gateway). *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))* *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
5. **Install sqlglot 30.1 or newer.** forge-cli requires `sqlglot>=30.1`, so `pip install -U data-product-forge` takes it. An environment that pins sqlglot lower needs the pin raised: releases before 30.1 refuse some valid `query_sql` reads on an expose with row filters, and 26.16 and older refuse every row filter. Without sqlglot every row filter is refused. *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
6. **Write a row filter's column names bare for BigQuery and Databricks.** `fluid generate iac` and `fluid apply` refuse a double-quoted column name there, because both read it as a string, so the policy kept every row. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*

#### If you run `fluid profile`

7. **Profile again and pin the new digest if a table has a date or timestamp column.** A default profile of such a table moves from format 1-1-0 to 1-3-0, and its digest changes. `fluxsim` 0.10.0 is the first release that reads format 1-3-0, and 0.9 and older refuse it. A table whose contract declares a validity window also gains a `history`, and its window's own start and end move from `datePairs` to Not measured. See [Time and structure statistics](./cli/profile.md#time-and-structure-statistics). *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* *(since 0.41.0, [forge-cli #1111](https://github.com/Agenticstiger/forge-cli/pull/1111))*

#### Contracts, builds and publishing

8. **Export every variable that a `{{ env.NAME }}` placeholder names, or delete the placeholder.** An unset or empty variable now stops `fluid generate iac`, `fluid diff`, `fluid apply`, `fluid verify`, `fluid generate vector` and the acquisition, embedded-SQL and dbt builds, with one error that lists every missing variable and the fields that write it. That includes a region written as `{{ env.AWS_REGION }}`, which deployed in the environment's own region when the variable was unset. `fluid validate` lists them ahead of time as a warning (`contract_env_placeholder_unset`), and fails under `--strict`. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
9. **Pair the variables an acquisition build sends to a host with that host.** A variable beside a host the contract picks (`host: db.internal` and `password: "{{ env.DB_PW }}"`), beside text in a URL's authority (`https://{{ env.TENANT }}.db.example/x`), set only by the project's `.env`, `.env.<env>` or `.env.local`, or written in a hand-written engine config beside a URL or a host, now stops the build until the operator lists `NAME@<host>` in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, or the bare `NAME` for any host. A host variable that only the project's dotenv file sets also clears when the operator exports it themselves. `host: "{{ env.PGHOST }}"` set by the operator is unchanged. Contracts that `fluid import meltano`, `airbyte` and `singer` write put a literal host beside `{{ env.PASSWORD }}`, so they need those entries. A credential-shaped variable in a URL is refused: give it to the connector as a `secretRef`. See [Operator allowlists](./advanced/source-aligned-acquisition.md#operator-allowlists). *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))* *(since 0.41.0, [forge-cli #1081](https://github.com/Agenticstiger/forge-cli/pull/1081))*
10. **Re-pin `consumes[].upstreamDigest` for an upstream that keeps parts of its contract in `$ref` fragments.** `fluid contract digest`, and the federation gate of `fluid apply`, now digest the composed contract, so such an upstream's digest changes once. A contract with no `$ref` keeps its digest. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
11. **Remove a key that a contract file writes twice.** A contract, overlay or fragment file with a duplicate key now fails every command that composes the contract, naming the file, the key and, in YAML, the line of each copy. A payload inside `parameters` or an extension that carries `$ref` keys of its own writes them `$$ref`. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
12. **Name a target when you run `fluid publish`.** With neither `--target` nor `--catalog` it now exits 1 and lists the targets, where it used to publish to `fluid-command-center`. Pass `--target fluid-command-center` (or `--catalog`) to keep publishing there. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*
13. **Move a Snowflake login out of the contract.** A `user` or `authenticator` in a Snowflake binding's `location` or `properties`, a Snowflake build's `resources` or a build binding is refused with `ContractLoginSettingError`: set `SNOWFLAKE_USER` and `SNOWFLAKE_AUTHENTICATOR` in the operator's environment. A contract may still name the `account`. While the account in effect is one only the contract named, credentials come from the environment and the project's files, not the keyring or `FLUID_CREDENTIAL_STORE`, and forge does not sign in through this machine's browser session, unless the operator pairs the variable with the account's host in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*
14. **Name an Iceberg sink's catalog credential through `sink.catalogAuth`.** An `env:` value, or a `${` that a config provider would expand, is refused in `iceberg_catalog_overrides`, `sink_connector_config` and a Debezium Server `server.sink.config`, by `fluid validate` and by the runners before anything is pushed, written or started. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*
15. **Set a dlt pipeline's destination and staging outside the project's `.env`.** A project `.env` may no longer set the staging, the destination's type, name or other configuration, or the URLs a run reports to; `fluid apply` fails the dlt build and names the variables. What the operator sets in the shell, in CI or in `.dlt` files applies as before. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*
16. **Give a mysql source its `user` in the contract.** During a pinned attach, `USER`, `LOGNAME` and `LOGIN` are hidden with the mysql and MariaDB client variables, so a mysql source no longer takes its login name from them. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*
17. **Move an embedded Debezium Server's own settings into the environment.** The server starts in a directory forge owns, and the install's `config/application.*` files are not read. Put a setting that lived there, such as a log level or the HTTP port, in the environment fluid runs in (`QUARKUS_LOG_LEVEL`, `QUARKUS_HTTP_PORT`) or in `JAVA_OPTS` (`-Dquarkus.log.level=DEBUG`). A `properties.debezium.server_binary` inside the project or its checkout is refused. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*
18. **Name each build's `outputs` in a contract with several exposes.** `fluid apply` on the local engine, `--mode amend-and-build`, and the DuckDB, dlt, Airbyte and Meltano runners land a build in the exposes its `outputs` name. A build that names none beside several exposes is refused (`build_outputs_undeclared`), and so is an output that is no `exposeId` (`build_output_unknown_expose`). The local engine also refuses a plan that fails its validation (`local_plan_invalid`) and a build with no SQL (`build_has_no_sql`), where it used to write a placeholder file and exit 0. *(since 0.41.0, [forge-cli #1075](https://github.com/Agenticstiger/forge-cli/pull/1075))* *(since 0.41.0, [forge-cli #1080](https://github.com/Agenticstiger/forge-cli/pull/1080))*

### What changed

#### Versioned tables

- **A table that keeps history can be read through a relationship (schema 0.7.7 preview).** A validity window takes `validityParams.openEnd` and `chain` on its `isEnd` dimension, the natural entity takes a `lifecycle` of `activation`, `endMarker` and `currentFlag`, and a relationship takes `asOf`, a date or time column that picks the version it reads. A FLUID SQL/1 path or a `sharedColumns` entry through a relationship into such a table was refused on 0.40.1 and earlier. It now reads the natural key and the columns a `dependency` from the key makes stable, by entity, or any column as of the `asOf` date. A summary into such a table is still refused. `fluid validate` reports a misplaced or mistyped member, and the exported rules and `fluid generate dbt-tests` render both joins. See [Versioned tables](./concepts/semantic-layer.md#versioned-tables-window-conventions-and-as-of-reads). *(since 0.41.0, [forge-cli #1099](https://github.com/Agenticstiger/forge-cli/pull/1099))*
- **The dbt semantic model of a validity window carries `config.meta.snapshot_config`.** It holds `unique_key`, `snapshot_meta_column_names` and, where the contract declares them, `dbt_valid_to_current` and `hard_deletes: new_record`. A regenerated dbt project shows the block in `semantic_models.yml`, for a window that declares no conventions too. To check: `fluid generate transformation contract.fluid.yaml` on a contract with a window, and compare `semantic_models.yml`. See [dbt MetricFlow](./concepts/semantic-layer.md#dbt-metricflow). *(since 0.41.0, [forge-cli #1099](https://github.com/Agenticstiger/forge-cli/pull/1099))*
- **The error for a refused read into a validity window has new text.** For a path, a `sharedColumns` entry or a shared attribute, it no longer says that FLUID SQL/1 v1 reads no slowly changing dimension (or "copies nothing from" one) through a relationship, and it ends with both ways to declare the read: a column stable per entity, or an `asOf` column on the relationship. The error for a summary into such a table has new text too: it ends "summarize into an expose without a validity window, or copy the column through a relationship that reaches the entity". A script that matches an old sentence needs the new one. *(since 0.41.0, [forge-cli #1099](https://github.com/Agenticstiger/forge-cli/pull/1099))*

#### The MCP output port

- **The MCP output port enforces `policy.authz.rowFilters` and no longer reads `policy.rowFilters`.** The gateway read row filters from `policy.rowFilters`, a key no contract schema allows, and served every row of an expose whose row-level security was declared under `exposes[].policy.authz.rowFilters`. It now applies the schema's filters to `sample`, `query` and `query_sql`, and refuses an expose that still carries the old key, on every call and at `serve`. Step 1 says how to move a filter. See [Row-level security](./advanced/mcp.md#row-level-security-—-policy-authz-rowfilters). *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
- **`serve` refuses an expose whose row filters no request could satisfy.** Over stdio, over HTTP without auth or with a shared token, and over JWT with no claim mapped to `principal`, it exits 2 and names the fix. A request with no principal that a filter or `policy.authz.readers` names is refused with `RowFilterIdentityMissing`, and a filter that cannot be applied with `RowFilterUnavailable`. A client that states its own `principal` is ignored in every auth mode, and `accessPolicy` grantees are not consulted: a principal must be in `policy.authz.readers` to read every row. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))* *Since 0.42.0 ([forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117)), a read grant also counts: see [Changes in 0.42.0](#changes-in-0-42-0).*
- **`query_sql` and `sample` read only the columns `contract.schema` declares, for every caller.** On every expose, `sample` returns only declared columns. A `query_sql` statement that joins another table or reads a catalog view is refused, and one that names an undeclared column fails on that column. Both tools refuse an expose that declares no column, or whose declared columns are all restricted. *(since 0.41.0, [forge-cli #1110](https://github.com/Agenticstiger/forge-cli/pull/1110))*
- **`query_sql` reads only the allowed columns.** Each reference to the exposed table becomes a projection of the allowed columns, so `SELECT *`, `alias.*` and a whole-row value return only those. Table functions, a quoted file path as a table, the `TABLE` keyword, any other source that is not a plain table, `UNNEST` or `VALUES`, and SQL the parser cannot read are refused. A column written as `schema.table.column` no longer resolves: give the table an alias, or write `table.column`. A `SELECT *` result no longer carries the redacted columns, which it carried with `[REDACTED-PII]` values, or a column the schema does not declare. *(since 0.41.0, [forge-cli #1105](https://github.com/Agenticstiger/forge-cli/pull/1105))*
- **Every `query_sql` caller calls listed functions only.** A statement that calls a function the list does not name is refused, and so is a Postgres cast to an object identifier type (`regclass`, `regproc` and the like). `split` and `string_to_array` join the list. *(since 0.41.0, [forge-cli #1110](https://github.com/Agenticstiger/forge-cli/pull/1110))*
- **The function list.** Aggregates, window functions and each engine's common conditional, math, string, date, conversion, JSON and array functions are listed, unqualified or under `pg_catalog`. Other functions, schema-qualified calls, a quoted name that differs in case, `OPERATOR(...)` and the generators `generate_series`, `range`, `repeat`, `lpad` and `rpad` are refused. The table's types are read from the engine's catalog and read again after five minutes. *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
- **A caller a row filter narrows writes `query_sql` conditions as typed comparisons.** The gateway types each column by the table's own type, and a type `contract.schema` declares must agree with it: a column declared as a string but held as a number refuses the narrowed caller, and so does a declared column the table lacks. Compare a column with a constant of its own type: `DATE '2024-01-01'` or `CURRENT_DATE` for a date (not `'2024-01-01'`), `now()` for a timestamp with a time zone, and `CAST(CURRENT_DATE - INTERVAL '7' DAY AS DATE)` for a date relative to today. Keep comparisons of exact numbers within 38 digits. A column of unknown precision, such as Postgres's unconstrained `numeric`, meets another exact number only once the table gives it a precision and scale. Write `LIKE` patterns as string literals without `ESCAPE` or a backslash, and compute values (casts, arithmetic, other functions) in the outer select list. A reader that no filter narrows writes its conditions as before. *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
- **For a narrowed caller, integers meet integers at any size, and a literal with an exponent is a float only on DuckDB, Trino, Athena and BigQuery.** A HUGEINT column now meets an integer literal; DuckDB's UHUGEINT is still compared as a decimal. On Snowflake and elsewhere, a literal such as `1e-30` is an exact number, and the 38-digit rule applies to it. *(since 0.41.0, [forge-cli #1110](https://github.com/Agenticstiger/forge-cli/pull/1110))*
- **The exposed table's name under another schema or catalog is refused** on an expose that restricts columns or filters rows. Write the table unqualified, or as the expose binds it. On DuckDB, `main` counts as the schema of an unqualified binding and the catalog is the database the binding opens (`memory`, or the database file's name up to its first dot), so `main.customers` and `memory.main.customers` read the exposed table of an in-memory binding. For a caller that a filter limits, `query` reads only the columns `contract.schema` declares. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))* *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
- **`query` evaluates every expression over the allowed columns.** On an expose with `policy.authz.columnRestrictions` (`access: deny`) or `policy.privacy.masking`, the statement now reads `FROM (SELECT <allowed columns> FROM <table>) AS _fluid_allowed`. The allowed columns are the ones `contract.schema` declares, less the restricted ones, so a measure, dimension or metric `filter` that uses a column the schema does not declare now fails in the engine, and an expose whose schema declares no readable column is refused. A subquery in an expression is refused on an expose that restricts or redacts columns or declares row filters. To check: call `query` and read `compiled.sql` in the result. See [Restricted columns on the query tools](./advanced/mcp.md#restricted-columns-on-the-query-tools). A column qualified with the table name in an expression (`customers.amount`) no longer resolves on such an expose: write the bare column. *(since 0.41.0, [forge-cli #1105](https://github.com/Agenticstiger/forge-cli/pull/1105))*
- **`query` refuses an expression that selects redacted columns without naming them.** On an expose with `sensitivity: pii`, `phi` or `sensitive` columns, `COLUMNS(...)`, `IDENTIFIER(...)`, a `*` that stands for columns and the table as a whole-row value are refused in a measure, dimension, metric `filter` or filter key. `count(*)`, arithmetic and `count(DISTINCT col)` still run, and an expression that names a redacted column is redacted as before. *(since 0.41.0, [forge-cli #1105](https://github.com/Agenticstiger/forge-cli/pull/1105))*
- **`query` parenthesises every term of its `WHERE`.** Each term of the `WHERE` is now parenthesised, which changes the text of the compiled `WHERE`. *(since 0.41.0, [forge-cli #1105](https://github.com/Agenticstiger/forge-cli/pull/1105))*
- **The Postgres functions that return a whole table, schema, database or query result as XML are refused.** `table_to_xml`, `query_to_xml`, `cursor_to_xml`, every `schema_to_xml*` and `database_to_xml*` function and their `*xmlschema` variants are refused in `query_sql` and in `query` expressions, on every engine. A column or alias that only shares one of those names is unaffected. *(since 0.41.0, [forge-cli #1105](https://github.com/Agenticstiger/forge-cli/pull/1105))*
- **On every expose, `query_sql`, the `query` expressions and the drivers' statement guard refuse more Postgres functions.** They refuse the functions that run a query given as text, the statistics functions (`pg_stat*`, `pgstat*`), the functions that read raw pages or other requests' statements, and `set_config`, and a name or a string written with Unicode escapes. A string literal that contains `u&"` or `u&'` is refused too, and the rule also applies to the contract expressions that the Snowflake planner and the Databricks Genie and metrics emitters read. To check: run the statement and read the refusal. See [Postgres functions that read past the projection](./advanced/mcp.md#postgres-functions-that-read-past-the-projection). *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
- **More Postgres functions are refused on every expose.** `pg_read_*`, `pg_ls_*`, `pg_file_*`, the large-object functions, `pg_get_wal*`, `pg_logical*`, `pg_create_*`, `pg_advisory*`, `pg_try_advisory*`, `pg_sleep*`, `current_setting`, `nextval`, `setval`, `currval`, `lastval`, `pg_relation_filepath`, `pg_cancel_backend`, `pg_terminate_backend`, `pg_reload_conf`, `pg_switch_wal`, `pg_notify`, `pg_drop_replication_slot` and `pg_replication_slot_advance`. *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
- **Each Postgres request runs in a read-only transaction of its own, rolled back at the end.** A session setting that one request changed no longer stays for the next, and the per-request query timeout takes effect. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
- **The `expose.json` and `contract.yaml` resources omit `policy.authz`.** The statement that `query` and `query_sql` return shows `(<row filter>)` in place of the predicate. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
- **`fluid generate iac` and `fluid apply` refuse a row filter with a double-quoted column name for BigQuery and Databricks.** Both read the name as a string, so the policy kept every row. Write the name bare. Lake Formation filters are checked as Athena reads them. The check also refuses `EXISTS (SELECT ...)`, `HAVING`, `QUALIFY`, `WINDOW`, bind placeholders and an unterminated quote in a predicate, and a `rowFilters` value that is not a list. The emitted policy is otherwise unchanged. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
- **A literal `%` in a row filter or a metric filter no longer breaks a Snowflake or Postgres query.** With parameters bound, a `LIKE 'EU%'` made every such call fail. The gateway now doubles a literal `%` before binding, on both engines. *(since 0.41.0, [forge-cli #1107](https://github.com/Agenticstiger/forge-cli/pull/1107))*
- **An expose whose `policy`, `contract` or `contract.schema` holds an unresolved `$ref` is refused**, as is an expose that is itself a `$ref`. A contract loaded through forge has every reference resolved; the refusal matters to a Python caller that passes its own expose to the output port's compiler. *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
- **`fluid_build.output_ports.iam_compiler` is removed.** Nothing called it, and it compiled the old `policy.rowFilters` key. `fluid apply` already writes `policy.authz.rowFilters` into BigQuery row access policies, Lake Formation data cells filters and Unity Catalog row filters. On BigQuery, grant the gateway's service account a read permission in `accessPolicy` and name it in no row filter, or BigQuery returns it no rows. *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*
- **What is not covered.** The outer select list, the arguments of aggregates in `HAVING` and an aggregate's `FILTER (WHERE ...)` are not checked, because they are computed over the rows the filter keeps; an engine that evaluated one before the filter could raise on a withheld row. Timing stays visible, a column's type can be up to five minutes old, and the 38-digit rule refuses some comparisons an engine would run safely: a BIGNUMERIC, DuckDB's UHUGEINT, and a Snowflake `NUMBER(38,0)` against a fractional literal. See [What a row filter does not cover](./advanced/mcp.md#what-a-row-filter-does-not-cover). *(since 0.41.0, [forge-cli #1109](https://github.com/Agenticstiger/forge-cli/pull/1109))*

#### `fluid profile`

- **The profile format moves from 1-1-0 to 1-3-0.** A date or timestamp column with no declared range gets a histogram over the calendar months or years it spans in place of its quartiles on a ladder of years, and each date and timestamp column gains a calendar. A default profile also gains date pairs, a relationship's `dates`, `structural`, `exposure`, `periods` and `per` wherever the contract declares what they need, so more contracts change digest than those with a date column alone. The document therefore names format 1-3-0 even with no date pair or relationship in it, and its digest changes. `fluxsim` 0.10.0 is the first release that reads format 1-3-0, and 0.9 and older refuse it. See [Time and structure statistics](./cli/profile.md#time-and-structure-statistics). *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))*
- **`fluid profile` has two new flags.** `--strict` refuses a `--request` before any record is read when the request or the contract alone shows that an ask cannot be formed, with the code `profile_request_not_formed`. `--timings` prints how long each table took to read, measure and check, and a private release refuses it with `profile_timings_with_release`. `--strict` without `--request` is refused with `profile_strict_needs_request`. See [Asks the profile does not form](./cli/profile.md#asks-the-profile-does-not-form-strict) and [Where the time goes](./cli/profile.md#where-the-time-goes-timings). *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))*
- **A request's asks that the profile does not form are named.** A `--request` can ask for a workload, a consumer query, a date pair, a calendar, a relationship's dates or an exposure. The asks that were not formed were dropped without a word before. They are now named under `Not measured` (under `Not released` with `--privacy-unit`) with their reason, so the report has these lines where it had none. *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))*
- **A parent table publishes one lifetime's exposure.** Every other lifetime's exposure is written withheld whole, with the code `D`. The output-checked tier does not protect across runs, so separate runs that request different lifetimes can be combined. *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))*
- **A table with a validity window gets a `history`.** A default profile of a table whose contract declares a slowly changing dimension (one natural entity, and a start and an end that are both DATE or both timestamp columns) publishes the entities by their number of versions, the days from a version's start to the next one's, how consecutive versions meet, how the last version ends, and for each categorical column that declares its levels its first value and its changes. Each member goes through the same disclosure checks as every other statistic. A request or a private release writes no history, and a table without a validity window keeps the same bytes. *(since 0.41.0, [forge-cli #1111](https://github.com/Agenticstiger/forge-cli/pull/1111))*
- **A relationship into a versioned table by its natural entity is counted one parent per entity**, not one per version. A grouping of those counts by a parent column is formed only for a column that a `dependency` from the natural entity makes stable. *(since 0.41.0, [forge-cli #1111](https://github.com/Agenticstiger/forge-cli/pull/1111))*
- **A private release holds nullable columns and the date pairs a request asks for, and counts children per entity of a versioned table.** A column the contract does not declare `required: true` is released over its known values, and a date pair of two DATE columns gets a noisy days histogram and a noisy order. These parts are fitted, date pairs first, into the 65,536 cells a release may measure, and the report names each part left out. Records that put one entity's versions in two units are refused with `profile_release_entity_units`. *(since 0.41.0, [forge-cli #1111](https://github.com/Agenticstiger/forge-cli/pull/1111))*

#### Snowflake

- **The Snowflake provider pin is `~> 2.23.0`, held below 2.24.** The constraint moves from `~> 2.23`. Provider 2.24 reworked the preview `snowflake_table` resource (`column.nullable` became `column.not_null`), which forge does not emit yet, and `tofu validate` refused the output for a table with columns. The resources the emitter writes are unchanged. A workspace whose lock file already holds 2.24 fails `tofu init` against `~> 2.23.0`. The workdir is `<--workspace-dir or .>/.fluid/iac/snowflake/<contract id with every character other than a letter, digit or _ turned into _>/`, so `demo.customers` becomes `demo_customers`, and the lock file is `.terraform.lock.hcl` in it. Run `tofu -chdir=<that directory> init -upgrade`. After that, re-run `fluid plan --tofu` to save a new plan. A plan saved with 2.24 keeps its 2.24 lock and cannot be applied. See [Snowflake](./providers/snowflake.md). *(since 0.41.0, [forge-cli #1108](https://github.com/Agenticstiger/forge-cli/pull/1108))*

#### Contracts and builds

- **One resolver renders `{{ env.NAME }}` in every stage.** Four resolvers disagreed: `fluid generate iac` wrote the placeholder into `main.tf.json` and exited 0, and `fluid diff` read `{{ env.DIR }}/x.parquet` as `/x.parquet`. `fluid publish`, the catalog exports, the validation report and `fluid generate artifacts` leave the placeholder of an unset variable as written. A placeholder whose name looks like a credential is still never rendered into a contract that is written out. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
- **A contract's digest covers its `$ref` fragments**, as `fluid bundle` composes them, with `{{ env.* }}` left as written, so a contract and its split twin have one digest. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
- **`$$ref` writes a literal `$ref` key**, and `$$$ref` gives `$$ref`. `fluid bundle` writes the escape back, so a bundle stays a contract input. A `$ref` to a `.hql`, `.ddl`, `.cql`, `.j2`, `.jinja` or `.sh` file becomes its text. A `$ref` to a suffix fluid does not know logs `ref_target_suffix_unknown` and is read as before. A pointer without a leading `/` (`./x.yaml#key`) resolves but logs `ref_pointer_without_slash`; a later minor release will refuse it. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
- **`fluid bundle --format json` refuses keys that JSON cannot keep apart**, such as `200` and `"200"`, naming them and the JSON pointer of their mapping; `--format yaml` keeps both. `fluid validate` warns once (`composition_upstream_unchecked`) when it cannot check a consumed product because a workspace contract could not be read. *(since 0.41.0, [forge-cli #1077](https://github.com/Agenticstiger/forge-cli/pull/1077))*
- **The local engine runs `pattern: multi-stage` builds** in `dependsOn` order, lands each build in the exposes its `outputs` name, and never writes a placeholder file. All 13 bundled templates apply locally. `incremental_append` to a single local parquet or csv file keeps every increment, and the federation digest check (warn-only) runs on every apply engine. *(since 0.41.0, [forge-cli #1075](https://github.com/Agenticstiger/forge-cli/pull/1075))*
- **`query_sql` and the SQL expression gates refuse DuckDB's logging functions** (`enable_logging`, `write_log` and the `duckdb_logs` views) and the table functions that run text (`query`, `query_table`, `json_execute_serialized_sql`, `histogram_values`). A credential forge holds is masked in its URL-encoded spellings too. An embedded Debezium Server never starts in the project directory, and keeps its offsets under `.fluid/debezium/<product>/<build>/`. *(since 0.41.0, [forge-cli #1078](https://github.com/Agenticstiger/forge-cli/pull/1078))*

### Also in 0.41.0

The example projects move past their known advisories, the container image's Python base is pinned by digest, the release attests the image and attaches a provenance bundle for each file, and the CI tools install from hash-locked files. The full list is in the forge-cli [CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md).

## Changes in 0.42.0

These changes are in 0.42.0. Most of the actions are for pipelines that seal, publish or verify a release, that sign or verify a bundle, or that run `fluid profile`; each step says when it applies. A contract and a pipeline that use none of these behave as before, apart from the items under What changed.

### Steps to take

#### If you seal, verify or deploy a release

1. **Run `fluid verify --release SRC` with the release's `--env`, on the contract the release was sealed from.** It refuses another environment or another contract with exit `2` and `verify_release_refused`, before any check. Run it again before you record a receipt with a report written before the upgrade: `fluid runs receipt record` refuses a report that does not name the release's environment and contract digest. Receipts recorded before this version were not tied to either, and `receipt check` and `runs deploy --require-receipt` still accept them, so record them again from a fresh `fluid verify --release` before relying on them. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*
2. **Seal a release from a checkout of the commit the CI names.** `fluid ship --release-dir` refuses another commit before stage 1 (exit `2`). A contract in a second repository or a submodule, or a pull-request pipeline that builds a local merge commit, now fails there. The `identity_digest` of a run in CI changes once, because `identity` now holds the commit. *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*
3. **Raise botocore to 1.40.61 or later if you use the `aws` extra.** `pip install -U 'data-product-forge[aws]'`. An install that pins an older boto3 or botocore beside the extra fails to resolve, and `fluid runs deploy` refuses an older botocore with exit `2`. *(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*
4. **Read the exit code of `fluid runs deploy` again.** It exits `2` with nothing copied when its receipt has nowhere to go, and `1` when the receipt cannot be written after targets were copied; it was `2` both times. A deploy receipt goes to `deploys/<env>/` and never gates; only a verify receipt in `receipts/<env>/` lets a release on. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*

#### If you sign a bundle or verify its signature

5. **Sign again any bundle you verify after upgrading.** `fluid bundle --sign` writes one Sigstore bundle, `<bundle>.sigstore.json`, and `fluid verify-signature` and `fluid schedule-sync --verify-signature` read only that file. `.sig` and `.pem` files are no longer read, and `--signature` and `--certificate` are gone (exit `2`, `verify_signature_sig_pem_gone`). Sign and verify with the same cosign major version. *(since 0.42.0, [forge-cli #1126](https://github.com/Agenticstiger/forge-cli/pull/1126))*
6. **Name the signer for a keyless verification.** Pass an exact `--certificate-identity` with `--certificate-oidc-issuer` (on schedule-sync, `--verify-certificate-identity` with `--verify-certificate-oidc-issuer`), or the regexps. A pipeline that verified keyless without them, or with an empty value, now exits `2` with `signing_identity_not_pinned`. *(since 0.42.0, [forge-cli #1126](https://github.com/Agenticstiger/forge-cli/pull/1126))*
7. **Add `--verify-signature --bundle PATH` to a `fluid schedule-sync` that passes a `--verify-*` flag, or drop the flags.** Without `--verify-signature` they were ignored and the DAGs were pushed unchecked; the command now exits `2` with `schedule_sync_verify_flags_need_gate` before anything runs. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*

#### If you serve the MCP output port

8. **Add a row filter for a grantee that should stay filtered.** On an expose with row filters, the principal of each unconditional `accessPolicy` grant with `read`, `select`, `query` or `admin` that covers the expose now reads every row through the gateway, as a principal in `policy.authz.readers` does, unless a row filter names it. `owner` alone does not count. *(since 0.42.0, [forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117))*

#### If you run `fluid profile`

9. **Profile again and pin the new digest if a table has a date or timestamp column, a history, or a public reference table.** The rounded date extremes, the history of a versioned table and the tables written whole change a profile's values and its digest. A table that its contract marks `Public` is written with every value of every column when it passes the gate, so check its label before you profile again. *(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))*

### What changed

#### Sealed releases and publishing

- **A release's `identity` gains `source`, the commit the CI built, and `release.json` gains `code_digest`.** A run in CI therefore gets a new `identity_digest`, once. A run whose CI names no commit has neither field, and its identity is as before. See [The code digest](./cli/ship.md#the-code-digest). *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))*
- **`fluid ship --release-dir DIR --release-to s3://bucket/prefix/` publishes the sealed release to S3, write-once**, under `<product>/<code hex>/<env>/`. A run without the flag is unchanged. See [Publishing to S3](./cli/ship.md#publishing-to-s3). *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))*
- **`fluid runs verify-release SRC` checks a release directory or S3 prefix, read-only**, with exit `0`, `1` or `2`. In Python, `fluid_build.api.verify_release` (API `1.3`). See [`fluid runs verify-release`](./cli/runs.md#fluid-runs-verify-release). *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))*
- **`fluid ship --release-dir DIR --artifacts LOCK` seals external files into the release.** Nothing changes for a run without a lock: its `identity` has the same keys as before. A release with a lock has `external` in its `identity` and the files under `external/`. See [Sealing external files](./cli/ship.md#sealing-external-files). *(since 0.42.0, [forge-cli #1115](https://github.com/Agenticstiger/forge-cli/pull/1115))*
- **`fluid ship --release-archive PATH` is new**: the sealed release as one reproducible `.tgz`. Nothing changes without it. See [Release archive](./cli/ship.md#release-archive). *(since 0.42.0, [forge-cli #1123](https://github.com/Agenticstiger/forge-cli/pull/1123))*
- **`fluid ship --deploy-targets FILE` and `fluid runs deploy SRC --env E` are new**: where each sealed external file goes, sealed into the release, and the deploy that copies it there on condition, every DAG last. Nothing changes without them. See [Deploy targets](./cli/ship.md#deploy-targets) and [`fluid runs deploy`](./cli/runs.md#fluid-runs-deploy). *(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*
- **A receipt states `check`, `verify` or `deploy`, and only a verify receipt gates.** Deploy receipts go to `deploys/<env>/`, never `receipts/<env>/`; a receipt without the field counts as a verify receipt, so receipts written before are read as they were. `fluid runs status --release-dir` also lists the newest deploy receipt. *(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*
- **`fluid runs receipt record` and `fluid runs receipt check` are new**, and so is `fluid verify --release SRC`. Nothing changes for a run without them. See [`fluid runs receipt`](./cli/runs.md#fluid-runs-receipt). *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*
- **`fluid ship --release-dir` refuses a checkout at another commit than the CI names**, before stage 1 (exit `2`). A contract in a second repository or a submodule, or a pull-request pipeline that builds a local merge commit, now fails there. Seal from a checkout of the named commit. *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*
- **`--release-to-require object-lock` refuses a re-run when an object already there is no longer locked**, with the ways on. See [Publishing to S3](./cli/ship.md#publishing-to-s3). *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*
- **`fluid_build.api` is at `1.4`**, with `report_verdict`. *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*
- **The `aws` extra needs boto3 and botocore 1.40.61 or later** (it took 1.35.2 on `main` before): the first release whose CopyObject takes `If-Match` and `If-None-Match` on the destination. `pip install -U 'data-product-forge[aws]'`. `fluid runs deploy` refuses an older botocore with exit `2`. *(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*
- **`fluid verify --release SRC` refuses a release of another environment or contract** (exit `2`, `verify_release_refused`, before any check): run it with the `--env` the release was sealed for, on the contract the release was sealed from. The report's `release` block gains `contract_digest`, and `fluid runs receipt record` refuses a report without it, so run `fluid verify --release` again before recording a receipt with a report written before the upgrade. Receipts recorded before this version were not tied to the env and contract they checked, and `receipt check` and `runs deploy --require-receipt` still accept them: record them again from a fresh `fluid verify --release` before relying on the prod gate. See [`fluid verify`](./cli/verify.md#key-options). *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*
- **`fluid runs deploy` exits `2` with nothing copied when its receipt has nowhere to go**, and `1` when the receipt cannot be written after targets were copied (it was `2` both times). See [`fluid runs deploy`](./cli/runs.md#fluid-runs-deploy). *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*
- **`fluid_build.api.ReleaseVerification` gains `bundle_digest`** (API 1.5), the digest of the bundle the release sealed. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*
- **`fluid ship --help` words `--ci-output` differently.** Same choices and default (`auto`, which detects the CI system). *(since 0.42.0, [forge-cli #1115](https://github.com/Agenticstiger/forge-cli/pull/1115))*
- **`fluid ship --help` words `--emit` shorter.** Same flag, same default. *(since 0.42.0, [forge-cli #1123](https://github.com/Agenticstiger/forge-cli/pull/1123))*
- **`fluid ship --help` words `--require-artifacts` and the stage switches more briefly.** Same meaning and behaviour. *(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*
- **`fluid ship --help` words exit `3` and `--acknowledge-inspected` more briefly.** Same meaning and behaviour. *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*

#### Signing and verification

- **`fluid bundle --sign` writes one Sigstore bundle, `<bundle>.sigstore.json`, instead of `<bundle>.sig` and `<bundle>.pem`**, so it works with cosign 3.x, which refuses `--output-signature` for a blob. `fluid verify-signature` and `fluid schedule-sync --verify-signature` read the new file; `.sig`/`.pem` are not read any more, so sign again any bundle you verify after upgrading. `verify-signature --signature` and `--certificate` are gone: `--bundle PATH` names another Sigstore bundle, and `--certificate-identity` with `--certificate-oidc-issuer` pins a keyless signer exactly. Sign and verify with the same cosign major version. See [`fluid verify-signature`](./cli/verify-signature.md). *(since 0.42.0, [forge-cli #1126](https://github.com/Agenticstiger/forge-cli/pull/1126))*
- **Keyless verification names its signer.** `verify-signature` and `schedule-sync --verify-signature` no longer default the identity and issuer regexps to `.*`: pass an exact `--certificate-identity` and `--certificate-oidc-issuer` (schedule-sync: `--verify-certificate-identity`/`--verify-certificate-oidc-issuer`) or the regexps. A pipeline that verified keyless without them now exits `2` with `signing_identity_not_pinned`, as does an empty value. *(since 0.42.0, [forge-cli #1126](https://github.com/Agenticstiger/forge-cli/pull/1126))*
- **`fluid schedule-sync` refuses a `--verify-*` flag without `--verify-signature`** (exit `2`, `schedule_sync_verify_flags_need_gate`). A pipeline that passed `--verify-key` or a `--verify-certificate-*` or `--verify-*-regexp` flag without `--verify-signature` pushed its DAGs unchecked: add `--verify-signature --bundle PATH`, or drop the flags. See [`fluid schedule-sync`](./cli/schedule-sync.md#behaviour). *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))*

#### `fluid profile`

- **`fluid profile` publishes a date or timestamp column's `min` or `max` rounded to a calendar unit** when fewer than 10 records hold the exact value. The end is the first (`min`) or last (`max`) value of the finest UTC day (a timestamp only), month or year that holds at least 10 records, clipped to a range the contract declares, and only when no record lies outside it. An end that 0.41.0 withheld can now be published, so a profile's values and its digest can change. The document has no mark for a rounded end, and the report names each under `Rounded extremes`. See [Rounded date extremes](./cli/profile.md#rounded-date-extremes). *(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))*
- **`fluid profile --request` answers the consumer queries a request lists, each with its rate**, under a `queries` section. Through 0.41.0 each was named under `Not measured`. A query the profile does not answer is still named with its reason, and `--strict` refuses it before any record is read. The queries of a table are checked together with its facts, and a private release answers none. See [Consumer queries](./cli/profile.md#consumer-queries). *(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))*
- **`fluid profile` withholds a history's cells, not its members.** `versionsPerEntity`, `versionLength` and `firstStart` are counted on public ladders trimmed to the bins that hold records, and an end bin of fewer than 10 records is joined to the bin beside it. A member is withheld whole only when its records together are fewer than 10. A table with a history can therefore get a new document and digest. See [Withheld a cell at a time](./cli/profile.md#withheld-a-cell-at-a-time). *(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))*
- **`firstStart` is published**, where 0.41.0 always withheld it whole. It is checked beside the start and end columns, and the first-start cells next to a date are withheld when a small count of later versions' starts or of closed last ends could be formed through them. See [First starts beside the start and end columns](./cli/profile.md#first-starts-beside-the-start-and-end-columns). *(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))*
- **A declared `endMarker` or `currentFlag` writes the zeros it states.** `lastVersion.closed` is 0 for an `endMarker`, and the marker value's `transitions` group is zeros for an `endMarker` or a `currentFlag`, where the records leave those cells empty. See [Zeros the contract states](./cli/profile.md#zeros-the-contract-states). *(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))* *Since 0.43.1 the `initial` and `transitions` of the column that a marker names are withheld whole, and `lastVersion` still writes `closed` as 0: see [Changes in 0.43.1](#changes-in-0-43-1).*
- **`lastVersion` is withheld when the rows with no entity and a NULL end are few.** See [`lastVersion` beside the end column's NULLs](./cli/profile.md#lastversion-beside-the-end-column-s-nulls). *(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))*
- **A small table that its contract marks `Public` is written whole**, under `references` in the profile document. The gate: the expose's own `policy.classification` is `Public`, a relationship the profile counts reaches it, it is not versioned, it holds at most 64 rows, it states no row restriction, none of its columns is labelled, and the key the relationships reference is one column, never null and unique. A table that already carries the label and passes the gate is therefore written with every value of every column the next time you profile. Check the label before you profile again. A table marked `Public` that is left out is named under `Not measured` with its reason. See [Reference tables published whole](./cli/profile.md#reference-tables-published-whole). *(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))*
- **A profile that holds `references` is format 1-3-0.** Its digest changes, and `fluxsim` 0.10.0 is the first release that reads format 1-3-0. A private release, a `--request` and a table a `--bundle` block answers never write `references`. *(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))*
- **A history follows a foreign key into a published table.** The tracked column's levels are the table's keys, and its `initial` and `transitions` are checked as any tracked column's. Where the counts they publish would bound a withheld cell of the relationship's children per parent, they are withheld whole. A key that is not text is published but its foreign key is not followed, and a foreign key into a table that is not published whole is not tracked, whatever levels the contract declares. See [Following a foreign key](./cli/profile.md#following-a-foreign-key). *(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))* *Since 0.43.0 the children per parent are withheld instead, and a whole-number key is followed: see [Changes in 0.43.0](#changes-in-0-43-0).*
- **A `Public` table is not written whole when a label, a semantic type or a tag marks it personal.** The gate now also reads a column's `labels` and `semanticType`, and the tags and labels of the expose, its `policy`, `policy.authz` and `policy.privacy`, each by its parts. A table that was written whole and carries such a mark is left out, and named under Not measured. See [Reference tables published whole](./cli/profile.md#reference-tables-published-whole). *(since 0.42.0, [forge-cli #1124](https://github.com/Agenticstiger/forge-cli/pull/1124))*

#### The MCP output port

- **The `query` tool reads a column of the version an as-of relationship reaches.** Name `<relationship>.<column>` as a dimension or a filter key, on a `semantics.relationships[]` entry that declares `asOf`; the result column is `<relationship>_<column>`. A call that names no relationship is unchanged. See [Reading an as-of relationship through `query`](./advanced/mcp.md#reading-an-as-of-relationship-through-query). *(since 0.42.0, [forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117))*
- **On an expose with row filters, a read grant now reads every row through the gateway.** The principal of each unconditional `accessPolicy` grant with `read`, `select`, `query` or `admin` that covers the expose reads every row, as a principal in `policy.authz.readers` does, unless a row filter names it. `owner` alone does not count. Before this, only `policy.authz.readers` did. If a grantee should stay filtered, add a row filter for it. See [A read grant is a reader too](./advanced/mcp.md#which-rows-a-caller-reads). *(since 0.42.0, [forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117))*
- **A `$ref` left in an expose's `contract` or columns is no longer refused by `declares_row_filters`.** A library caller that passes `contract=` to `declares_row_filters` has the document's same-document pointers resolved first. The read paths still refuse an unresolved pointer in the expose itself, its `policy`, its `contract`, its `contract.schema` or a column. *(since 0.42.0, [forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117))*
- **On BigQuery, a principal a row filter names stays out of `fluid_all_rows` whatever its case.** See [Row filters](./providers/gcp.md#row-filters). *(since 0.42.0, [forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117))*

### Also in 0.42.0

The release is built with a locked build backend, signs its provenance in jobs of their own, and verifies what it published; a pull request that changes the release path rehearses the release; the weekly model-catalog refresh runs fetched code without a write token; the verification image's Singer tap and the security tools install from hash locks; and the container image holds the release's own wheel and reports its version. A Spark build that succeeds on Glue ends SUCCEEDED, and `fluid profile --privacy-unit` goes on when a `--source` names an expose the release chooses not to read, naming it in the report. On BigQuery, a principal a row filter names stays out of the every-row policy whatever its case. The full list is in the [forge-cli CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md).

## Changes in 0.43.0

These changes are in 0.43.0, and all of them are in `fluid profile`. A pipeline that does not run `fluid profile` behaves as before. Each step says when it applies.

### Steps to take

#### If you run `fluid profile`

1. **Install the `[profile]` extra again.** `pip install -U 'data-product-forge[profile]'`. It needs flux-stats 0.13 or later (`flux-stats[yaml]>=0.13,<1`), the first release that holds profile format 1-5-0 and profile request format 1-3-0. An environment with an older flux-stats stops before it reads anything and says what to install. *(since 0.43.0)*
2. **Regenerate a 0.42.0 profile before you share it further, if it writes `references` and a history tracks a foreign key over a small table.** In 0.42.0, `fluid profile` decided from the counts whether such a key's history was published, and on a very small child table that choice could itself narrow a count it withheld. From 0.43.0 the relationship's children per parent are withheld whenever the contract makes a history follow the key, and the key's history goes through the ordinary output check. Profile the data again with 0.43.0 and use that document. *(since 0.43.0)* *Since 0.43.1, profile it with 0.43.1 instead: see [Changes in 0.43.1](#changes-in-0-43-1).*
3. **Profile again and pin the new digest if a history tracks a foreign key.** A whole-number key into a table published whole is now followed, a key into a table of fewer than three keys no longer is, and the relationship that keys a followed column publishes no children per parent, so the values and the digest of such a profile change. *(since 0.43.0)*

### What changed

#### Profile formats

- **`fluid profile` reads profile request format 1-3-0 and writes profile format 1-5-0 where it needs it.** A private release that holds a null count, a noisy history or a noisy query is format 1-5-0. `flux-stats` is required at `>=0.13,<1`. A release that asks for none of these is byte for byte what it was. See [Releasing a table under differential privacy](./cli/profile.md#releasing-a-table-under-differential-privacy). *(since 0.43.0)*
- **A request may ask a table's `history: {}` and a column's `nullCount/2`.** `history` takes `columns`, the candidate tracked columns, as an option. An exact profile forms the history of exactly the tables that ask for it, from the contract's natural entity and validity window, and names a table with no window, or whose history does not form, under Not measured with the reason. Without the ask, a request still writes none. `nullCount/2` has a noisy form only, so an exact profile names the ask with that reason, and `--strict` refuses it. See [Answering a profile request](./cli/profile.md#answering-a-profile-request-request). *(since 0.43.0)*

#### Private releases

- **A private release writes one `nullCount/2` for each asked column it can release.** It holds two noisy cells, the known records and then the NULL ones, charged like any count table of its table (`m_T`, so the cap of a followed table counts). *(since 0.43.0)*
- **A private release writes a followed table's history with noise.** When the request asks the history and the unit follows into that table, the release writes `versionsPerEntity`, `firstStart`, `versionLength`, `chain`, `lastVersion`, each tracked column's `initial` and `transitions`, and `reasons` on the public ladders an exact history uses. Every cell is published. Under one parent row an entity is kept with all of its versions or dropped with all of them, and a release whose records put one entity's versions under two parent rows is refused (`profile_release_entity_units`) before anything is written. *(since 0.43.0)*
- **A private release answers the consumer queries of its request.** A query that passes the same checks as for an exact profile gets a `queries` entry: two noisy cells (`false`, `true`) for each group, with the `unit` it counts. A query that cannot be charged is named with its reason. Through 0.42.0 a private release answered none. See [Queries answered with noise](./cli/profile.md#queries-answered-with-noise). *(since 0.43.0)*

#### Following a foreign key

- **A history follows a whole-number foreign key into a table the profile publishes whole.** A key typed as an integer, or as a decimal of scale 0, is tracked as a text key is: its levels are the published table's keys, and the column is written in the category domain, with `count`, `nullCount` and the withheld `distinctCount`. A key that is not followed keeps its number domain and every metric it had. A float, a decimal with a scale or a date key is named as not followed. See [Following a foreign key](./cli/profile.md#following-a-foreign-key). *(since 0.43.0)*
- **A history follows a foreign key into a table of at least three keys.** A table of fewer than three keys is not followed, and its profile is byte for byte that of a profile that follows no key. The most columns a history follows now counts the candidates, so a column whose values fail the read keeps its place under the 32-column cap. *(since 0.43.0)*
- **For a followed key, the relationship's children per parent are withheld, decided by the contract.** The report names the relationship under Not measured. Where 0.42.0 withheld the key's `initial` and `transitions` when their counts would bound a withheld cell, they now go through the ordinary output check. *(since 0.43.0)*

## Changes in 0.43.1

`0.43.1` fixes the security advisory [GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh) in `fluid profile`. Only exact profiles whose history tracks a column read differently: a pipeline that does not run `fluid profile`, a profile whose history tracks no column and a private release behave as before, apart from the release a profile names in `_producer`. The full entry is in the forge-cli [CHANGELOG](https://github.com/Agenticstiger/forge-cli/blob/v0.43.1/CHANGELOG.md#0431--2026-11-28).

### Steps to take

#### If you share exact profiles of a table with a validity window

1. **Regenerate exact profiles of tables with a validity window with 0.43.1 before you share them outside your organization.** Treat a profile from 0.41.0 to 0.43.0 that holds a history with tracked columns as having shared the bounds that [GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh) describes. *(since 0.43.1)*
2. **Pin the new digest.** A profile names its release in `_producer`, so a profile made with 0.43.1 has a new digest, and one whose history tracks a column can also hold other values: see What changed below. Pin the new digest in the FLUX Simulation. *(since 0.43.1)*

#### If `fluxsim init --strict` reads such a profile with flux-sim-engine 0.13.0

3. **Use flux-sim-engine 0.13.1, or pass `--allow`.** When the history of a column that an `endMarker` names is withheld, engine 0.13.0's `fluxsim init --strict` can list that column's level histogram as a statistic no rule reads, where the same run passed with 0.43.0. Engine 0.13.1 reads the histogram. With 0.13.0, pass `--allow` with the pointer the refusal names. *(since 0.43.1)*

### What changed

- **A tracked column is published only when every count of its version table passes the output check.** Those counts are the first values, every change, every unchanged pair and the last values, checked in one call with the column's own statistics. Otherwise `initial` and `transitions` are both written withheld whole. Under the default rule that happens whenever any count of the table is zero or small, for example a pair of levels that never follow each other, or a column that changes on every version. Through 0.43.0 each member was checked on its own. See [When a tracked column is published](./cli/profile.md#when-a-tracked-column-is-published). *(since 0.43.1)*
- **NULLs.** A tracked column is published only when none of its values is NULL and either the contract declares it `required` or its published count equals the published row count. At a rounding base above 1, a published history therefore also shows that the column holds no NULL. *(since 0.43.1)*
- **A column that a declared `endMarker` or `currentFlag` names is always withheld**, with a note that holds no count, whatever value the marker declares. In 0.42.0 and 0.43.0 the marker value's `transitions` group was written as zeros, where the records left those cells empty. `lastVersion` still writes `closed` as 0 for an `endMarker`. See [Zeros the contract states](./cli/profile.md#zeros-the-contract-states). *(since 0.43.1)*
- **`reasons` is published only when every tracked column is**, a column that a marker names included, and its check now also covers the version pairs where no tracked column changes. So a table with a column that a marker names never publishes `reasons`. *(since 0.43.1)*
- **A followed foreign key follows the same rule.** In 0.43.0, withholding the relationship's children per parent did not close the exact total of the key's changes. Now the key's `initial` and `transitions` are published only when the key holds no NULL and every count of its version table passes. See [Following a foreign key](./cli/profile.md#following-a-foreign-key). *(since 0.43.1)*
- **With `fluxsim init`, a withheld column is carried**, so it keeps its first value across an entity's versions. The exception is the marker the engine writes on an ending entity's last version. Engine 0.13.0 takes the share of entities that end from the history's `lastVersion`, which stays published, so the end is unchanged. From engine 0.13.1, when the marker column's history is withheld, `fluxsim init` estimates that share from the column's level histogram, and says so in its assumptions. No engine writes a `currentFlag`, so nothing changes for it. *(since 0.43.1)*

## Changes in 0.44.0

`0.44.0` changes what a few commands accept. Read these notes first, since each can stop a script or a pipeline that ran on `0.43.1`. The steps after them say what to do.

### Upgrade notes

- **`fluid profile` writes a private release unless told otherwise.** A call without `--privacy-unit` is refused before any record is read (`profile_needs_formal_privacy`). Give the privacy unit and its flags, or add `--allow-non-dp-release` to a script that writes the output-checked profile on purpose. `--rho` above 1 is refused, also when `--rederive` reads a record that holds one.
- **A Databricks product with an owner email gets an owner alert on its next apply.** For each expose that asks for data quality monitoring, `fluid apply` now creates a `databricks_alert_v2` that emails `metadata.owner.email`, and a dbt job build without `execution.notifications` emails the owner when a run fails. The address must be a user of the workspace: one that Databricks does not know, such as a mailing list, fails the apply at the alert. To keep 0.43.1's result, remove `metadata.owner.email`, or set `contract.dq.monitoring.enabled: false` on the expose.
- **`fluid verify` checks that alert.** On those exposes, `fluid verify --strict` fails until the next `fluid apply` has created the alert, and while the alert cannot evaluate. For it to evaluate, an account admin grants `USE CATALOG` on `system`, `USE SCHEMA` on `system.data_quality_monitoring` and `SELECT` on `system.data_quality_monitoring.table_results` to the identity the alert runs as. The identity that runs `fluid verify` must be able to see the alert.
- **Names with the whole word `pass`, `pw` or `salt` count as credentials.** The value of a key such as `DQ_PASS_THRESHOLD`, `pass_rate` or `salt_length` is now masked where forge logs or prints a mapping (structured log fields, JSON output), such a variable is not used in a generated `profiles.yml`, and a `{{ env.* }}` template that names one stays as written in the contract body, with a warning. Rename a variable whose value is not a secret (`DQ_THRESHOLD`).
- **A `dbt-<adapter>` engine sets the generated project's target.** `fluid generate transformation` writes the adapter the engine names as the `profiles.yml` target and takes the column types from it, where it used to follow the build's platform: a `dbt-duckdb` build on a BigQuery binding now gets a DuckDB target. Regenerate a project that 0.43.1 generated and review the difference.
- **A project `.env` sets fewer Databricks settings.** A project file still sets the workspace (`DATABRICKS_HOST`), a token of its own, and the warehouse, cluster and serverless compute ids. The settings that choose how forge signs in are ignored there, with a warning that names them: `DATABRICKS_AUTH_TYPE` other than `pat`, `DATABRICKS_CLIENT_ID` (so a project file no longer signs in with an OAuth client), `DATABRICKS_CONFIG_FILE`, `DATABRICKS_CONFIG_PROFILE`, `DATABRICKS_CLI_PATH`, `AZURE_CONFIG_DIR`, `ARM_*` and the other databricks-sdk identity, endpoint and file settings. Export them in your shell or CI instead. While the shell names `DATABRICKS_CONFIG_PROFILE`, a project's `DATABRICKS_HOST` is ignored too: unset the profile to use the project's workspace.
- **`fluid doctor --contract ... --live` checks Databricks.** For a contract whose provider is Databricks it now asks the workspace who the credential is, so it exits 1 when the runner's Databricks credential is missing, refused or rejected, where 0.43.1 skipped that row and exited 0.
- **`build_runners.execute_dbt_build` checks the Databricks environment first.** Called directly for a build whose runtime platform is `databricks`, when it writes the dbt profile itself (the project has no `profiles.yml`, and neither `profiles_dir` nor `DBT_PROFILES_DIR` names one), it now refuses an environment `fluid apply` would refuse, such as one without `DATABRICKS_HOST`, before it writes `profiles.yml`, in a dry run too. `fluid apply` runs those builds as Databricks jobs and is not affected.

### Steps to take

#### If a script runs `fluid profile` without `--privacy-unit`

1. **Add `--allow-non-dp-release`, or make the run a private release.** A call that asks for no private release (no `--privacy-unit`, and none of its flags) is refused before any record is read, with `profile_needs_formal_privacy`. To keep writing the output-checked profile, which holds no differential privacy guarantee, give `--allow-non-dp-release`. The report then says so on its first line. The flag beside any of the private release's flags (`--privacy-unit`, `--rho`, `--release-record` and the flags that refine them) is refused with `profile_non_dp_with_release`; a `--request` is allowed beside it. See [`fluid profile`](./cli/profile.md#profiles-are-releases-under-differential-privacy-by-default).
2. **Give a private release a `--rho` of 1 or less.** A larger `--rho` used to print a warning and go ahead. It is refused with `profile_release_rho_above_ceiling` before any record is read, and no flag lets it through. A `--rederive` from a release record that states a `rho` above 1 is refused the same way: make a new release. The first release example in `fluid profile --help` uses `0.25`.

#### If you use Databricks

3. **Move a `{{ env.* }}` template out of a dbt job build's `properties.vars`.** `fluid validate` already refused it. `fluid generate iac`, `fluid plan --tofu` and `fluid apply` rendered it first, so the value reached the generated module, the OpenTofu state and the job's settings. They now refuse it too. Read the value in the dbt project instead (a Databricks secret), or set a literal that is not a secret. A variable name with the whole word `pass`, `pw` or `salt` now counts as credential-shaped in both redactors, so its value is masked where forge logs or prints a mapping (structured log fields, JSON output). Rename a variable that only looks like one, such as `DQ_PASS_THRESHOLD`, if you need to read its value there.
4. **Fix a job setting `fluid validate` now refuses.** A cron step above what Quartz takes (`*/60` in the minute field, `*/24` in the hour field), a time zone that is not an exact zone id (`europe/zurich`), `retries.initialDelay` with `maxAttempts` below 2, and a build whose Databricks outputs sit in two schemas. A continuous job with retries now sets `task_retry_mode: ON_FAILURE`, and Databricks keeps the count. See [What is refused](./providers/databricks.md#what-is-refused).
5. **Remove an `observability.onBreach[]` entry that does not email the owner.** On a Databricks expose it used to validate and do nothing. An entry that emails `metadata.owner.email` is mapped onto the owner alert. A Slack, webhook, PagerDuty or custom entry, an email to another address, and an entry on an expose nothing watches are refused at `fluid validate` and apply, naming the entry's index.
6. **Expect an owner alert for each monitored table, and a failure email from each dbt job.** An expose that asks for data quality monitoring, in a contract with `metadata.owner.email`, gets a `databricks_alert_v2`. The apply prints the `GRANT` statements an account admin runs on `system.data_quality_monitoring.table_results` for the identity that applies, and `metadata.owner.email` must be a user of the workspace. A dbt job with no `execution.notifications` now emails the owner when a run fails; set `notifications: []` to keep the old behaviour. So the next `fluid apply` of a contract with an owner email and an SLO adds the alert and the job's failure email, and until then `fluid verify --strict` fails that product (the alert is missing, which is `CRITICAL`). It keeps failing after the apply until an account admin grants the apply's identity `SELECT` on `system.data_quality_monitoring.table_results` (with `USE CATALOG` on `system` and `USE SCHEMA` on `system.data_quality_monitoring`), because the alert cannot evaluate its query without it. See [Emailing the owner](./providers/databricks.md#emailing-the-owner).
7. **Check what a Databricks credential input holds.** A `DATABRICKS_HOST` with a user name or password in the URL is refused (`databricks-host-userinfo`), and so is a profile host of that shape (`databricks-profile-host`). A host that is not a URL (`databricks-host-invalid`), a `DATABRICKS_CONFIG_FILE` under a home directory that does not exist (`databricks-config-path`), and a config file that cannot be read, is not a regular file or is over 1 MiB (`databricks-profile-unreadable`) each get their own refusal with a fix. `fluid doctor` used to stop with an error on these. See [Credentials](./providers/databricks.md#credentials).
8. **Move Databricks names out of a project `.env`.** A project `.env` may set `DATABRICKS_AUTH_TYPE` only to `pat`. It may not set `DATABRICKS_CONFIG_FILE` or `DATABRICKS_CONFIG_PROFILE`, `DATABRICKS_RUNTIME_VERSION`, `IS_IN_DB_MODEL_SERVING_ENV`, `IS_IN_DATABRICKS_MODEL_SERVING_ENV`, `DATABRICKS_CLI_PATH`, `AZURE_CONFIG_DIR`, `AZURE_EXTENSION_*`, any `ARM_*` variable, or another databricks-sdk setting that picks the identity, where a token comes from, an endpoint, a file or header debug output. Tuning and the warehouse, cluster and serverless ids stay settable. Export a refused name in your shell or CI environment. While your shell names `DATABRICKS_CONFIG_PROFILE`, a project's `DATABRICKS_HOST` or `DATABRICKS_SERVER_HOSTNAME` is not loaded either: unset the profile to use the project's workspace. See [Databricks in a project file](./advanced/project-dotenv-trust.md#databricks-in-a-project-file).

#### If you build with dbt-glue

9. **Remove a single quote, a backslash, `${`, a control character or a dbt-glue control word (`custom_glue_code_for_dbt_adapter`, `dbt_next_query`) from the text a glue build writes into a statement.** A build targets glue when its engine is `dbt-glue` or its runtime platform is `glue` or `aws-glue`. Its column names, accepted values, relationships, rule columns and values, stage names and `dependsOn` entries, and an upstream expose's location and cursor field are refused when `fluid generate transformation` or `fluid generate dbt-tests` runs, naming the field and never the value. The profile values (the runtime `schema`, `dataset`, `glue_database` and `location`, and an expose's location `schema` and `dataset`) also refuse a double quote. See [Contract text on dbt-glue](./cli/generate.md#contract-text-on-dbt-glue).

#### If you generate dbt projects

10. **Regenerate a project whose build names a `dbt-<adapter>` engine.** `fluid generate transformation` knew only `dbt-bigquery` and `dbt-duckdb`. It now generates every `dbt-<adapter>` engine the schema accepts, and the adapter the engine names is the `profiles.yml` target (and sets the column types), so a project for `dbt-databricks`, `dbt-snowflake` or another adapter now writes that adapter's profile. For `dbt-bigquery` and `dbt-duckdb`, which generated before, the platform picked the target. An engine on another warehouse than every binding, and an adapter forge writes no profile for (`dbt-glue`), generate with a warning. See [dbt engines](./cli/generate.md#dbt-engines).
11. **Regenerate a project whose `accepted_values` or rules hold a backslash (PostgreSQL) or `${` (Spark and Databricks).** A value without them keeps its plain literal. A PostgreSQL value holding a backslash is written as an `E'...'` string, so it reads back the same whatever `standard_conforming_strings` says. A Spark or Databricks value holding `${` is written across two adjacent literals, so `spark.sql.variable.substitute` cannot replace it. A place that takes exactly one literal (a `DATE` literal, a `COMMENT`, a `TBLPROPERTIES` value) refuses `${`, and the message says to write `$ {`. See [String literals per dialect](./cli/generate.md#string-literals-per-dialect).

### Known issue

**An owner alert moved to the workspace trash blocks `fluid apply`.** The Databricks Terraform provider still reads a trashed `databricks_alert_v2` as present, so `fluid verify --strict` reports the alert missing while `fluid apply` does not recreate it and cannot change or remove it: the apply fails with `failed to delete alert_v2` (`Alert <id> is already trashed`) or `failed to update alert_v2`. Delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true` (the id is in the error), then run `fluid apply`, which recreates it. Fixed in 0.45.0: `fluid apply` and `fluid plan --tofu` drop such an alert from the state, so it is created again, where `databricks-sdk` is installed. The permanent delete stays valid for 0.44.0, and for 0.45.0 without the SDK. See [Emailing the owner](./providers/databricks.md#emailing-the-owner).

### What changed

- **`fluid test --results-alert FOLDER`** keeps one SQL alert per product over the results table, in a folder only the identity that runs `fluid test` can edit. See [Emailing the owner when checks fail](./cli/test.md#emailing-the-owner-when-checks-fail).
- **`fluid verify` reports the owner alert** as the `owner_alerts` dimension.
- **`fluid doctor --contract ... --live` checks the Databricks identity.** It asks the workspace who the credential is with a read, and turns the row from `requires-live-proof` into `exact`, or `unsupported` with the refusal kind or the API's error code. The row never shows the identity or the API's message. See [The Databricks identity](./cli/doctor.md#the-databricks-identity).
- **Databricks messages scrub every secret databricks-sdk marks sensitive**, from the environment or the profile, and so does `fluid diff`'s state check.
- **The MCP output port reads every PostgreSQL statement with standard strings.** Each request sets `standard_conforming_strings` on for its own transaction, and the catalog read that types a filtered caller's comparisons quotes the table name for its own engine.
- **`fluid profile --clique-method mst` measures every column's one-way marginal first**, with half of the selection share, and so pairs the columns that depend on each other. An MST release can choose other cliques than on 0.43.1. AIM, the default, is unchanged, and so is a release re-derived from its record.
- **MST's selection step runs on the largest budget whose composed loss fits its share**, so MST chooses cliques for up to the 32 columns a release offers a selection, and the choice still costs at most a tenth of `--rho`. Through 0.43.1, from six columns on, OpenDP 0.16.0 could refuse that step, and the release stopped with `profile_release_selection_failed`. See [Releasing a table under differential privacy](./cli/profile.md#releasing-a-table-under-differential-privacy).

## Changes in 0.45.0

`0.45.0` changes what `fluid apply`, `fluid plan` and `fluid profile` accept, adds the product key set to every billable resource, and moves the `[profile]` extra to a newer flux-stats. Read these notes first, since each can stop a script or a pipeline that ran on `0.44.0`. The steps after them say what to do, and the known issues name what is left.

### Upgrade notes

- **Install `flux-stats` 0.15 or later with forge.** The `[profile]` extra now asks for `flux-stats[yaml]>=0.15,<1` (it was `>=0.13,<1`), so an environment that pins flux-stats below 0.15 no longer resolves. Upgrade both together with `pip install -U 'data-product-forge[profile]'`. An older flux-stats cannot read a request of format 1-4-0 or write a profile of format 1-6-0.
- **A private release's budget is split by the request's class weights when the request carries them.** A request of format 1-4-0 with `weights` makes `fluid profile --privacy-unit` give each class of statistics its weight's part of `--rho`, where 0.44.0 gave every part the same share, and a part the cell cap leaves out keeps its share unspent instead of passing it on. To keep the equal split for such a request, add `--ignore-request-weights`; to set weights yourself, `--class-weights CLASS=N,...`. A request without weights is split and recorded as before. See [Splitting the budget by class weights](./cli/profile.md#splitting-the-budget-by-class-weights).
- **A release record written by 0.45.0 may carry a `weights` key, which an older fluid refuses.** Re-derive a record made by 0.45.0 or later with 0.45.0 or later. A record written without a `weights` block (every record 0.44.0 wrote) re-derives only against a request that holds no weights. Against one that does, `--rederive` refuses it as a mismatch (`profile_release_record_mismatch`), and the way on is a new release, with `--ignore-request-weights` for the split 0.44.0 used. `--rederive` takes the weights from the record and refuses `--class-weights` and `--ignore-request-weights`.
- **A profile of an existing contract can publish more than 0.44.0 did.** Re-check a profile before you release it again. The first starts of a history are coded out to a public bound where 0.44.0 withheld them whole (a pinned digest of a request profile moves for that reason). A relationship that declares `minChildren` of 1 or more now publishes the childless class. A foreign key into a table published whole gets per-key counts, and a grouped mean or support publishes the groups that pass beside the withheld ones, with complements, where 0.44.0 withheld every group. A column whose only failing counts were the moves a `lifecycle.transitions` rule rules out is published, and a profile that holds such moves names format 1-6-0. A private release without ruled-out moves is byte identical to before.
- **The digest of a contract that holds a decimal changes.** `fluid profile --request` checks the request's contract digest against the contract file, and the digest now writes each decimal as a number, as `fluxsim init` does, so a request that `fluxsim init` made for a contract with `completenessTarget: 0.95` now matches, where 0.44.0 did not match it. A digest that was computed with decimals written as text no longer matches (`profile_request_digest_mismatch`): run `fluxsim init` again on the contract and profile with the request it writes. A contract without a decimal keeps its digest, and a release record keeps the request's digest as the request wrote it, so no record needs rewriting.
- **`plan.json` and `MANIFEST.json` carry an `attribution` block, built from the clouds the contract declares.** A plan made by 0.44.0 has none: run `fluid plan` again. The block runs the emitters of the declared clouds and the plan's provider only, so a contract that targets one cloud lists no other cloud's resources, and one that declares no platform and names no provider lists every cloud's. See [Cost attribution keys](./providers/cost-attribution-keys.md).
- **Resources carry the product key set, and `fluid apply` checks the environment.** The next `fluid apply` adds `fluid_product_id`, `fluid_product_hash` and, when the run names an environment or the contract a domain, `fluid_env` and `fluid_domain` to each billable resource (Snowflake also gains tag objects), so a contract with 47 or more `labels` on a Unity Catalog table, or near AWS's 50 tags or GCP's 64 labels on a resource, can now be refused. `fluid apply` refuses an `--env` that differs from the plan's (`apply_env_differs_from_plan`): apply with the planned `--env`, or plan again with the one meant.
- **A plan binds a dbt build's project, and apply refuses one it did not bind.** `fluid apply plan.json` refuses a plan made by an older fluid for a contract with a dbt build, and a project that changed since the plan (`apply_plan_digest_dbt_project_unbound`, `..._missing`, `..._changed`): run `fluid plan` again where the dbt project is. `fluid plan` also exits 1 when the OpenTofu emitter that apply uses refuses the contract, where it wrote a plan.json before.
- **A dbt build for a Databricks expose needs `execution.runtime.platform`.** `fluid validate` and `fluid generate transformation` refuse one that sets none (`contract_dbt_runtime_platform`): set it to `databricks` to run the build as a Databricks job, or to `local` to keep running it on this machine. They also refuse a column whose type has no mapping on the adapter of a dbt build (`contract_dbt_column_type`), such as `bit` on Redshift, DuckDB or Databricks.
- **`fluid plan --tofu` writes the OpenTofu state before it saves its plan** for a Databricks contract, to drop an owner alert someone moved to the workspace trash. The role that runs it needs to write the state; one that cannot stops with `opentofu_trashed_not_dropped`, with the `tofu state rm` command to run.
- **A project `.env` no longer steers dbt's profile or an LLM key.** It may not set `DBT_PROFILES_DIR`, `DBT_PROFILE`, `DBT_TARGET`, `DBT_PROJECT_DIR`, their `DBT_ENGINE_` forms or dbt's artifact upload, and a `profiles.yml` that resolves outside the project is refused: export them in your shell or CI, keep the profile in the project, and pick a target with `build.properties.target`. With `FLUID_LLM_PROVIDER=databricks`, a key goes only to a workspace you chose: when the workspace would come from a project `.env`'s `DATABRICKS_HOST`, the call stops (`copilot_llm_key_withheld`); export `DATABRICKS_API_BASE` or `DATABRICKS_HOST` instead.
- **A contract with a `privacy` block is held to it.** *(schema 0.7.7 preview)* An output-checked `fluid profile` needs the owner's `formalDpRequired: false` as well as `--allow-non-dp-release`, a release above `maxRho` or on another unit is refused, and an `--env` overlay that changes the block, or adds an expose or a column, is refused by `fluid bundle`, `fluid profile` and `fluid privacy-audit`. A profile of a bundle built with `--env` needs a bundle that records the block unchanged: rebuild it with 0.45.0. A contract without the block is unchanged. See [The contract's `privacy` block](./cli/profile.md#the-contract-s-privacy-block).
- **`fluid plan --estimate-cost` is hidden.** No provider implements cost estimation, so the flag never produced an estimate. It is still accepted and now prints that cost estimation is not available.

### Steps to take

#### If you run `fluid profile`

1. **Install the newer flux-stats.** Run `pip install -U 'data-product-forge[profile]'`. If forge is upgraded without the extra and flux-stats 0.13 or 0.14 stays installed, see the first known issue below.
2. **Decide how a private release splits `--rho`.** For a request of format 1-4-0 that carries `weights`, keep them, set your own with `--class-weights CLASS=N[,CLASS=N]...` (every class the request asks, once, each from 1 to 1,000,000), or set them aside with `--ignore-request-weights` for the equal split 0.44.0 used. The two flags conflict, and both are refused with `--rederive`.
3. **Re-derive a record from 0.45.0 or later.** A record made by 0.45.0 may hold a `weights` key an older fluid refuses. A record 0.44.0 wrote re-derives against a request without weights only. Against one with weights, make a new release.
4. **Make the request again if its contract holds a decimal.** If `fluid profile --request` stops with `profile_request_digest_mismatch`, run `fluxsim init` again on the contract and profile with the request it writes.
5. **Re-check a profile before you release it again.** More is published than on 0.44.0, as the upgrade notes list. A history that holds a ruled-out move refuses the profile (`profile_history_move_ruled_out`), naming the table and the column: correct the records, or the contract's `lifecycle.transitions`.
6. **If your contract carries a `privacy` block,** declare the unit it names as `--privacy-unit`, keep `--rho` at or below `maxRho`, and give an output-checked profile both opt-ins. Rebuild a bundle made with `--env`.

#### If you plan and apply

7. **Plan again.** A plan made by 0.44.0 holds no `attribution` block and, for a contract with a dbt build, no bound project. Run `fluid plan` in the checkout that holds the dbt project, and apply in the same checkout.
8. **Apply with the environment you planned.** `fluid apply plan.json --env other` is refused with `apply_env_differs_from_plan`. Apply with the planned `--env`, or plan again with the one meant. If a plan names no environment, `--env` selects the overlay only and apply writes no `fluid_env` key.
9. **Check how close a resource is to its tag or label limit.** The key set and the deprecated spellings take up to 7 of AWS's 50 tags or GCP's 64 labels, and up to three of a Unity Catalog table's 50 tags. A label the contract writes can no longer replace a key on the native planners. Move to `fluid_product_id` and `fluid_product_hash`; the older contract-id keys stay for two minor releases.
10. **Let a pull-request job fail on a refused contract.** `fluid plan` now fails for a contract `fluid apply` would refuse, so a job that ran `fluid plan` on one and went on will stop.

#### If you use Databricks

11. **Set `execution.runtime.platform` on each dbt build that writes a Databricks table,** to `databricks` to run it as a Databricks job or to `local` to keep running it on the machine that runs `fluid apply`. Declare another type for each column `fluid validate` names with `contract_dbt_column_type`.
12. **Give the role that runs `fluid plan --tofu` or `fluid apply` write access to the state,** and install `databricks-sdk`, so an owner alert in the workspace trash is dropped from the state and created again. Without the SDK, see the known issue about the trash below.
13. **Move dbt's settings out of a project `.env`.** `DBT_PROFILES_DIR`, `DBT_PROFILE`, `DBT_TARGET`, `DBT_PROJECT_DIR`, their `DBT_ENGINE_` forms and `DBT_UPLOAD_TO_ARTIFACTS_INGEST_API` are ignored there with the usual warning. Export them in your shell or CI, keep `profiles.yml` inside the project, and choose a target with `builds[].properties.target`. For `FLUID_LLM_PROVIDER=databricks`, export `DATABRICKS_API_BASE` or `DATABRICKS_HOST`.

### Known issues

- **An older flux-stats left in place breaks `fluid profile --request` badly, not politely.** If forge is upgraded without the `[profile]` extra and flux-stats 0.13 or 0.14 stays installed, a request that names a contract digest stops with a `TypeError` instead of the install message, because forge checks that flux-stats imports and not its version. Nothing is written. Upgrade flux-stats with `pip install -U 'data-product-forge[profile]'`.
- **A withheld history of a foreign key still tells that a row is null or outside the published keys.** A key a history follows reads a value that is none of the referenced table's keys as a NULL, and a key that holds a NULL has both members of its history withheld whole, so a withheld status there shows that at least one row was null or outside the keys: one bit, which the profile's per-key counts no longer give. A later release removes it.
- **An owner alert in the workspace trash is dropped from the state only where forge can read it.** Without `databricks-sdk`, or when the read fails, `fluid apply` and `fluid plan --tofu` leave the alert in the state with a note, and `fluid apply` then fails as in 0.44.0 (`failed to delete alert_v2`: `Alert <id> is already trashed`, or `failed to update alert_v2`). Install `databricks-sdk` and run again, or delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true` (the id is in the error), then run `fluid apply`, which recreates it. A saved plan made before the alert was trashed meets the trashed alert at apply and says to run the apply again. This resolves the known issue listed for 0.44.0 where `databricks-sdk` is installed.
- **A private release counts a foreign key per key only where a history follows it.** The per-key counts of a key into a table published whole belong to the profile without `--privacy-unit`; a plain per-key count in a private release needs a change to which public tables it writes.
- **The complements of a grouped statistic follow the complement rule, not an interval audit of the whole table.** A reader who holds a declared range and the published bins can still narrow the sum of the groups withheld together. The tests audit each of their worlds with the profile's integer-program audit.

### What changed

- **A private release can write a `references` section.** When its request asks a followed table's history and counts a relationship into a table marked `Public` that the unit does not reach, the history tracks the key by that table's keys and the table is written whole. Such a profile is graded below P3, as any profile with `references`. To keep a release that can be graded P3, leave the key out of the history ask, or do not count that relationship. See [`fluid profile`](./cli/profile.md#releasing-a-table-under-differential-privacy).
- **Two new refusals before anything is read:** `profile_release_expose_repeated` for a contract that repeats an `exposeId`, and `profile_release_reference_source_shared` for a public table's `--source` at another read table's location.
- **`fluid plan` fails for a contract `fluid apply` would refuse.** It runs the refusals of apply's OpenTofu emitter before it writes `plan.json`: exit 1, the error apply gives, no plan file. A refusal that depends on where apply runs (an unset `DATABRICKS_WAREHOUSE_ID`, an operator allowlist) is a warning. If a pull-request job runs `fluid plan`, expect refused contracts to fail there now, and a `--provider` that contradicts the contract fails too. See [What `fluid plan` refuses](./cli/plan.md#what-fluid-plan-refuses).
- **A plan made from a contract file binds each dbt build's project.** `fluid apply plan.json` refuses a changed, added or removed dbt file (`apply_plan_digest_dbt_project_changed`), a project not where the build runs it (`..._dbt_project_missing`) and a build the plan could not bind (`..._dbt_project_unbound`), in every apply mode. Apply in the checkout you planned in. A tool that plans in an empty temporary directory gets unbound dbt builds, and apply refuses them: plan where the project is. A plan an older fluid made for a contract with a dbt build is refused: run `fluid plan` again. See [The dbt project](./cli/apply.md#the-dbt-project).
- **A Databricks job's refusals no longer lead into the next one.** A local dbt project the upload cannot take is told to use a Git source alone only when the build has no contract rules. With rules, the fix says to use a Git source and remove the contract rules from the tables the build writes. A project that fits without its tests is told so, and a selection that leaves the model out is told to add it to `properties.select` or drop `properties.select`. See [What the rules refuse](./providers/databricks.md#what-the-rules-refuse).
- **`fluid verify` explains a lost NOT NULL on a table a dbt build writes.** The constraints finding names the dbt model and prints the model properties that keep the constraint, as `dimensions.constraints.hint` and `dbt_model_yaml` in the JSON report, and as the first entry of `severity.actions`. The grade is unchanged and no key is renamed. See [`fluid verify`](./cli/verify.md#databricks).
- **The report after a Databricks dbt job run reads results more strictly.** A rule's result comes from a dbt test line only, and an unreadable task output is reported as unread instead of as `dbt stopped before running them`. See [What `fluid apply` prints for each rule](./providers/databricks.md#what-fluid-apply-prints-for-each-rule).
- **A Databricks job's dbt project upload sizes each file before it reads it.** A file over 2 MiB is refused without being opened, and a project over 1000 files or 20 MiB stops at the first file past the limit with one `databricks-job-project-size` refusal that reads `uploads more than 1000 files` (or bytes) where it named the count it had read. A contract that passed still passes. See [Where the dbt project comes from](./providers/databricks.md#where-the-dbt-project-comes-from).
- **`fluid test --results-alert` checks a folder before it makes it.** For a folder that does not exist, forge reads the permissions of the nearest folder that does and refuses when every workspace user may edit it, so a run refused for that reason leaves no empty folder behind. See [Emailing the owner when checks fail](./cli/test.md#emailing-the-owner-when-checks-fail).
- **The suggestions under a refused `fluid test --results-alert` folder stop advising a permission change.** They no longer say to take `CAN_EDIT` and `CAN_MANAGE` away from the `users` groups, which cannot be done on `/Workspace/Shared`, and now point only at a folder the identity that runs `fluid test` alone can edit. The `fix:` line of each refusal is unchanged, so a refusal for any other folder still gives that advice there. A tool that looked for the old suggestion text will not find it; the refusal's event and its fields are unchanged.
- **The warning for a project `.env` host ignored under `DATABRICKS_CONFIG_PROFILE` says how to use it.** It ends with the advice to unset the profile (and any other Databricks credential it lists) for the run, so the project file's own host and credential are used. See [Project dotenv trust](./advanced/project-dotenv-trust.md).
- **A Databricks preflight failure repeats fewer codes.** In a Databricks failure, `fluid doctor --live` and the failure `fluid diff` prints for a table it cannot read repeat a refusal kind in lower-case words joined by `-` and an API error code in upper case (`PERMISSION_DENIED`), and name only the exception class for anything else. The AWS and GCP rows are unchanged. The Databricks row of `fluid doctor --verbose` no longer ends a part with a period before the semicolon. See [The Databricks identity](./cli/doctor.md#the-databricks-identity).
- **An unset `FLUID_SPARK_GLUE_JARS_URL` is refused after the contract's own refusals.** On AWS, `fluid apply` and `fluid generate iac` raise it after every refusal the contract itself decides, so a Glue build that decodes Avro in a contract with another refusal is refused for that one first. `fluid plan` warns about the prefix only when nothing else refuses the contract. See [What `fluid plan` refuses](./cli/plan.md#what-fluid-plan-refuses).
- **`fluid diff` reads a Databricks expose's live table.** Through 0.44.0 a `fluid diff --exit-on-drift` gate on a contract with a Databricks expose saw it as `not_checked`, which never fails the gate, so a gate with nothing else to compare exited 0 with the warning `diff_exit_on_drift_skipped`. Now it compares the table's columns with the contract: a column added, removed or retyped outside the contract exits 1 (`drift`; for a table a dbt build or a pipeline writes, only a change its `schemaPolicy` refuses), and a table it cannot read exits 2 (`error`, with the error class and API error code). Give the gate the Databricks credential `fluid apply` uses, and install the `databricks` extra. A contract `fluid apply` refuses already failed `fluid diff` with `diff_failed`; the message now names only the kind of refusal, not its text. Run `fluid validate` for the reason. See [`fluid diff`](./cli/diff.md#live-targets).
- **A dbt build with a column type its adapter has no native type for is refused.** `fluid validate` (`ERR_CONTRACT_DBT_COLUMN_TYPE`) and `fluid generate transformation` name the column, the type and what dbt would write instead. Through 0.44.0 the column was written as `varchar` (`string` on Databricks) without a word. Run `fluid validate` on each contract with a dbt build, and declare another type for each column it names. `bit` and `bignumeric` are refused on all three adapters (Redshift, DuckDB, Databricks), `interval` on Redshift and Databricks, `geometry` and `hll` on DuckDB and Databricks, and `row` on BigQuery. See [Column types in a dbt project](./cli/generate.md#column-types-in-a-dbt-project).
- **Dialect column types in a dbt project are mapped.** `int64`, `float64`, `datetime2`, `uniqueidentifier` and others used to be written as the catch-all type. A model that cast an `int64` column to `varchar` (`string` on Databricks) casts it to `bigint` now, and a model contract written with `--model-contracts` says `bigint` where it said `varchar` (`string` on Databricks). Regenerate a project you generated before, so its models and contracts match.
- **A Unity Catalog column typed `int64`, `float64`, `datetime2` or `uniqueidentifier` is provisioned, not refused.** It becomes `BIGINT`, `DOUBLE`, `TIMESTAMP_NTZ` or `STRING`, where `databricks-column-type` refused it through 0.44.0. See [What validate refuses](./providers/databricks.md#what-validate-refuses).
- **A dbt build that writes a Databricks table must set `execution.runtime.platform`.** `fluid validate` (`ERR_CONTRACT_DBT_RUNTIME_PLATFORM`) and `fluid generate transformation` refuse a build that sets none. Set `databricks` to run it as a Databricks job, or `local` to keep running it on the machine that runs `fluid apply`. `fluid import dbt` writes `local` on the build it makes for a Databricks project. See [Setting where a dbt build runs](./providers/databricks.md#setting-where-a-dbt-build-runs).
- **`fluid verify` on Databricks reads with a 10 second timeout** on each HTTP attempt, where it used the SDK's 60 seconds and 300 seconds of retries, so a host that does not answer no longer holds it for minutes, except in an OAuth token request, which the SDK sends without a timeout. Most calls `fluid apply` makes, and the calls `fluid test` makes, keep 60 seconds and 300 seconds of retries. Nothing to change; see [`fluid verify`](./providers/databricks.md#fluid-verify).
- **`fluid verify` names only the refusal kind** when `fluid apply` refuses the contract: `fluid apply refuses this contract (<kind>); run fluid validate on it for the reason`. Run `fluid validate` for the reason.
- **A project `.env` that sets a dbt profile, target or project setting now gets the usual warning.** `DBT_PROFILES_DIR`, `DBT_PROFILE`, `DBT_TARGET`, `DBT_PROJECT_DIR`, `DBT_UPLOAD_TO_ARTIFACTS_INGEST_API` and the `DBT_ENGINE_` form of each are ignored there, where through 0.44.0 they loaded. Move the setting to your shell or the CI environment, or choose the target in a `hybrid-reference` build with `builds[].properties.target`. See [What a project's `.env` may set](./advanced/project-dotenv-trust.md).
- **A `profiles.yml` that links to a profile outside the project is refused.** `fluid apply` stops the dbt build before dbt starts. Keep `profiles.yml` inside the project (in `config/dbt/` or next to `dbt_project.yml`), or export `DBT_PROFILES_DIR` in the shell or CI environment. See [Where the dbt profile comes from](./cli/generate.md#where-the-dbt-profile-comes-from).
- **A loaded project `.env` that sets `DATABRICKS_HOST` stops a `FLUID_LLM_PROVIDER=databricks` call unless `DATABRICKS_API_BASE` is set.** forge stops the call with `copilot_llm_key_withheld` instead of sending your LLM key to that workspace. Export `DATABRICKS_API_BASE` (your model serving endpoint), or `DATABRICKS_HOST` for your own workspace, or run outside the project. See [The databricks provider and a project's workspace](./advanced/llm-providers.md#the-databricks-provider-and-a-project-s-workspace).
- **Every billable resource carries one product key set, so a cloud bill joins to the product that caused it.** `fluid_product_id` is the contract id as written, `fluid_product_hash` is the first 12 hex characters of the SHA-256 of that id, `fluid_env` is the environment `--env` chose and `fluid_domain` is the contract's `domain`. Each cloud's value rules apply: AWS tags and Unity Catalog tags keep the id as written (at most 256 characters), a Databricks job's or pipeline's tags drop spaces and `/`, GCP labels are lowercase `[a-z0-9_-]` of at most 63 characters, and Snowflake gains one `snowflake_tag` per key and tag associations on the tables, views, warehouses, tasks and streams a product emits (none for a product on a shared schema). `fluid plan` warns, naming the product, when billable resources will carry no keys. `fluid describe --self --json` reports per provider which resource types carry them, and marks an option hidden from `--help` as `"hidden": true`. See [Cost attribution keys](./providers/cost-attribution-keys.md).
- **`plan.json` and `MANIFEST.json` carry a versioned `attribution` block.** It lists the key set, each cloud's values, every billable resource and every resource that cannot carry them, with the reason. In `plan.json` it sits under `planDigest`; in `MANIFEST.json` it sits outside the merkle root, so no bundle digest moves. The labels on `plan.json` actions follow the registry for every target, and the generic `fluid_contract_id` and `fluid_domain` labels of non-GCP targets are gone from `actions[].labels`.
- **`fluid apply` writes the environment the approved plan was made for.** It is `--env`, else the bundle's, else the plan's. See [The plan's environment](./cli/apply.md#the-plan-s-environment).
- **Schema 0.7.7 (preview) gains `semantics.relationships[].minChildren`, `lifecycle.transitions` and a top-level `privacy` block.** `fluid validate` checks each, and tells a 0.7.6 contract that uses the block to declare 0.7.7. See [Relationships](./concepts/semantic-layer.md) and [The contract's `privacy` block](./cli/profile.md#the-contract-s-privacy-block).
- **`fluid privacy-audit` checks synthetic records against the records they were made from.** It runs an exact-match check, a nearest-record check and, with `--membership`, SynthEval's membership inference check, and writes each as an audit entry. See [`fluid privacy-audit`](./cli/privacy-audit.md).
- **`fluid profile` enforces the `privacy` block.** An output-checked profile needs the owner's opt-in as well as `--allow-non-dp-release`, a sensitive column and the columns tied to it are left out, and a release above `maxRho` or on another unit is refused. Every refusal comes before any record is read.
- **A private release's budget is split by class weights.** `--class-weights` and `--ignore-request-weights` are the owner's; the release record gains a `weights` block; the report carries a `Budget by class` line. See [Splitting the budget by class weights](./cli/profile.md#splitting-the-budget-by-class-weights).
- **`fluid profile` publishes more of a history.** A tracked column's history is released count by count, the first starts are coded out to a public bound before they are withheld whole, and the moves a `lifecycle.transitions` rule rules out are published as zeros (profile format 1-6-0). A private release states what its noise covers. See [History of a table with a validity window](./cli/profile.md#history-of-a-table-with-a-validity-window) and [What a private release states about its noise](./cli/profile.md#what-a-private-release-states-about-its-noise).
- **`fluid profile` counts a foreign key per published key and withholds a small group with complements.** A grouped mean or support withholds the failing groups and complements, not every group, and the rows outside a public table's keys are counted in an outside cell that is never written. See [A foreign key counted per published key](./cli/profile.md#a-foreign-key-counted-per-published-key).
- **A private release's history can follow a key into a public table.** See [`fluid profile`](./cli/profile.md#releasing-a-table-under-differential-privacy).
- **The privacy selection keeps the programs JAX compiles** in `~/.cache/fluid/jax`, a directory it creates mode 0700 and uses only while it is the user's. `FLUID_JAX_CACHE_DIR` names another directory and `FLUID_JAX_CACHE=off` turns the cache off.
- **`fluid plan --tofu` and `fluid apply` remove a trashed Databricks owner alert from the state, so it is created again.** See [A trashed Databricks alert](./cli/apply.md#a-trashed-databricks-alert).
- **Log redaction reads text with terminal control sequences as a terminal shows it.** A colour code glued to a key, its 8-bit form or a sequence inside a key no longer leaves the value after the key unmasked, in the logging filter, the Snowflake provider's redactor and the local provider's logger.
- **A value that a relationship, transition or `privacy` message echoes is cut after 80 characters,** and a relationship check's message lists the first ten columns of a long list.
- **A refused privacy unit of a re-derived release names a step that works.** With `--rederive`, `--privacy-unit`, `--unit-key`, `--release-table` and `--follow` are refused because the unit comes from the release record, and the refusal now names a new release with a new release record, or a change of the unit in the contract.
- **`fluid bundle --env` reports one compile.** The check that an overlay leaves the contract's `privacy` block alone no longer logs `compile_start` and `compile_done` twice.
- **A Databricks example contract.** `examples/databricks-unity-catalog/` in forge-cli holds one Unity Catalog table with a reader group, and its README lists the environment and the commands from `validate` to `verify`.

## Changes in 0.46.0

`0.46.0` adds three masking strategies that keep a column's type (`scale`, `shift` and `permute`) and the `fluid mask` command, lets a contract state its own version, reads the levels of an `enum(...)` type in the data-rules lint, reads a JSON number in a JSON-lines `--source` exactly, and lets a program judge a contract's rules on its own connection. It also makes several refusals stricter and fixes generated CI, DAGs, Databricks names, state on S3-compatible stores and the masking of a URL password. Read these notes first, since each can change what code, a pipeline, a pinned query text or a profile run on `0.45.0` sees. The steps after them say what to do, and the known issues name what is left.

### Upgrade notes

- **`get_contract_version` no longer returns the schema version.** Python code that called it to read a contract's `fluidVersion` must call `get_fluid_version`; the old call now returns the contract's root `version`, or `None`.
- **Rendered SQL over a `ROUND` moves, so a saved plan is out of date.** A `ROUND` to more places than its argument holds, and a negation, sum, difference, product, `CASE` or `COALESCE` over one, and a division whose dividend is one, now cast at a smaller scale. The SQL that is rendered from a contract's data rules changes where it appears: in the generated Databricks OpenTofu module (its data-quality checks), in the dbt tests, and in the ODCS quality export. Verdicts do not change. A plan saved by 0.45.0 for such a contract no longer matches what `fluid generate iac` writes and can be refused as stale: run `fluid plan` again before `fluid apply`. A `fluid plan --tofu` saved plan is not refused for this: 0.46.0 applied one that 0.45.0 had saved and deployed the 0.45.0 SQL, so run `fluid plan --tofu` again after upgrading to get the fixed SQL. A digest or a pinned copy of the rendered SQL moves too. See [Exact numbers and scales](./concepts/data-rules.md#exact-numbers-and-scales).
- **`fluid validate` is stricter about `enum(...)` columns.** A string literal in a data rule that is compared with a column whose type lists levels must be one of those levels (or one of the column's `validationRules` enum values). A rule that 0.45.0 accepted because only the rule enum was checked can now fail `enum-literal`: correct the literal or list the level. See [Levels a column lists](./concepts/data-rules.md#levels-a-column-lists).
- **The FLUID SQL/1 conformance vectors are 1.3.0.** A tool that reads the bundled vectors and pins their version sees the change.
- **The exports state the contract's root `version` only.** ODCS, ODPS, Data Mesh Manager and OPDS read `metadata.version` in 0.45.0 and no longer do: a contract that still carries `metadata.version` (no 0.7.x schema accepts it) exports `1.0.0` where it exported that value (OPDS first takes a `_v1.2` style version from the contract's id). Move it to the root `version`, which is part of the 0.7.7 schema. The catalog entry, the plan metadata and the validation report read the root `version` as before, but now only a non-empty string counts; a contract with none keeps the defaults (`1.0.0` in the catalog entry, `unknown` in the plan metadata). See [Versioning](./concepts/contract.md#versioning-the-schema-and-the-product-evolve-separately).
- **A JSON-lines number is read as a decimal.** A table that 0.45.0 refused for a number with a fraction or an exponent is now read, and the profile of a number column reads the digits as written (`12.50`). `fluid privacy-audit` refuses a fraction in a column it reads as a category (a level or a label) with `privacy_audit_value_unreadable`, naming the column and the row. Write such a level as a string. See [Numbers in a JSON-lines source](./cli/profile.md#numbers-in-a-json-lines-source).
- **`fluid verify --strict` and `--fail-on-warning` fail an expose with `scale`, `shift` or `permute`.** The data alone cannot show that such a rule was applied, and a file that was never masked passes the check, so the gate fails the run (a `permute` column that passes its level check counts the same way). `fluid ship` stage 9 and every generated pipeline run `--strict`, so the pipeline of a product that uses one of these rules stays red until you set `VERIFY_STRICT=false`; on a direct call, pass `--warn-only`. Neither switch is limited to this gate. `VERIFY_STRICT=false` runs the stage without `--strict`, so critical drift, verification errors and a run that verified nothing stop failing it too. `--warn-only` keeps `--strict` but downgrades this failure, the nothing-verified failure, and the drift, freshness and reconcile failures to warnings. See [Checking with verify](./concepts/masking-distortions.md#checking-with-verify).
- **`fluid validate --strict` fails on a distortion rule without `params.family`.** The finding is a warning, and `--strict` counts warnings. Name the family: a rule left without one takes its key from its smallest distorted column, so editing the contract can change its parameters. See [Families](./concepts/masking-distortions.md#families).
- **A distortion needs a secret of at least 32 bytes.** Set `FLUID_DISTORTION_SECRET`, or name another variable with `params.secretEnv` or a keyring entry with `params.secretKeyring`. A keyring entry must be named `distortion.<name>`, and a contract that names any other entry now fails validation. A landing and `fluid mask` refuse without the secret. See [The secret](./concepts/masking-distortions.md#the-secret). Changed in 0.47.0: a `params.secretEnv` variable must be named `FLUID_DISTORTION_` and then upper case letters, digits and `_`. See [The secret](./concepts/masking-distortions.md#the-secret).
- **`judge_rules` takes `dialect` as a required keyword.** `judge_rules(connection, contract, *, dialect)` writes every rule in the one engine the connection speaks, and a call without `dialect` is a `TypeError`. The function is new in 0.46.0, so only code written against a development build is affected. `compile_rules` keeps `dialect=None`, since it runs nothing. See [Using the rules from Python](./concepts/data-rules.md#using-the-rules-from-python).
- **A `.gz` or `.zst` CSV or JSON landing is now compressed, and a symbolic link is replaced.** A plain-text file that an older version wrote under such a name (an append wrote one) makes the next append fail: move it aside before the next run. A landing path that is a symbolic link is replaced by a regular file, and the file the link pointed to is left as it was.
- **`fluid mask --expose` refuses an expose with no masking rule.** The run stops with `mask_no_rules` before any record is read or written. Name an expose that declares a rule, or leave `--expose` out to mask every expose that has one. See [Masking records you already hold](./concepts/masking-distortions.md#masking-records-you-already-hold).
- **Schema 0.7.7 (preview) allows the three strategies.** `scale`, `shift` and `permute`, their params (`secretEnv`, `secretKeyring`, `family`, `minPercent`, `maxPercent`, `minDays`, `maxDays`) and `policy.privacy.contributorKey` are accepted from 0.7.7 on. The 0.7.6 and older schemas are unchanged and still reject them. See [Masking that keeps a column's type](./concepts/masking-distortions.md).
- **`fluid mask` prints counts to the console.** The per-column count of values a `scale` left unchanged appears only in `masking.json` and in the `--json` output.
- **Printed lines and the `fluid validate` JSON and SARIF also mask credential values from the environment.** Every printed line, and every string of `fluid validate --format json` and `--format sarif`, now masks the value of each credential variable in the environment (`*_PASSWORD`, `*_TOKEN`, `*_SECRET`, `*_ACCESS_KEY` and the like) wherever it stands as a whole word. A short value masks ordinary words and paths: with LocalStack's `AWS_SECRET_ACCESS_KEY=test`, a SARIF location under `test/` reads `***REDACTED***/...`. Use credential values in CI that are not common words. Changed in 0.47.0: a value is masked on these surfaces only when it is 6 or more characters. See [Credential values from the environment](./advanced/production-troubleshooting.md#credential-values-from-the-environment).
- **Help and hint lines print an example credential masked.** A line that shows a credential variable with an example value (`FLUID_MCP_AUTH_TOKEN=...`, `GOOGLE_APPLICATION_CREDENTIALS=...`, `Authorization: Bearer ...`) now prints the example masked. Do not copy a masked value; set your own.

### Upgrade notes from the fixes

The fixes of this release each carry an upgrade note in forge-cli's changelog. They are listed here with the pages that describe them.

- **Generated CI files use current pins, and the code-scanning upload is CodeQL Action v4.** Run `fluid generate ci` again to pick up the new commits and image digests: a pipeline you committed keeps the old ones. On GitHub Enterprise Server, the `--add security` workflow needs 3.19 or newer, and on 3.19 an administrator enables GitHub Connect first. 3.18 and older cannot run `github/codeql-action/upload-sarif` v4. See [Add-ons](./advanced/operating-in-ci.md#add-ons).
- **A Jenkinsfile that 0.31.0 to 0.45.0 generated does not compile on current Jenkins, and the generator now writes one that does.** The approval stage called `milestone(label: 'apply approved')`, and the declarative `milestone` step of the current pipeline-milestone-step plugin needs an `ordinal`, so, as forge-cli's changelog records, the first build of an adopted pipeline failed before any stage ran. Run `fluid generate ci --system jenkins` again and commit the result. The new file runs `milestone(ordinal: 1, ...)` before the approval and `milestone(ordinal: 2, ...)` after it. It still sets `disableConcurrentBuilds()`, so the milestones order nothing unless you allow concurrent builds. Its header names the plugins that `workflow-aggregator` and `git` do not bring (`lockable-resources`, `junit`, and `copyartifact` with `--diff-last-applied`), which a bare Jenkins image lacks. See [The generated Jenkinsfile](./cli/generate.md#the-generated-jenkinsfile).
- **A `dbt-duckdb` build on the local platform finds its database, and a database path the contract names must stay inside the project.** With no path, the build now uses `<dbt project>/target/dev.duckdb`, and forge makes that directory, where 0.45.0 failed at the first query with `Cannot open file ... No such file or directory` for a dbt project in a folder of its own. A path in `execution.runtime.resources.path` must resolve inside the project or inside a directory in `FLUID_DUCKDB_ALLOWED_DIRS`, with `~` and symlinks followed, or `fluid apply` refuses the build and names the field. Keep the file inside the project, list its directory, or export `DBT_PROFILES_DIR` to use a profile of your own. `:memory:` and `md:<name>` pass forge's check as before. A MotherDuck value with options, a URL, a `name:` prefix such as `s3://...`, a path with `{{`, `{%` or `{#`, a `{{ env.NAME }}` for a credential-shaped variable (export `motherduck_token` for MotherDuck instead) and a path of more than 1024 characters are refused. See [The DuckDB database path](./cli/generate.md#the-duckdb-database-path).
- **A DAG can trigger on another product's expose, whatever its binding, and `fluid generate schedule` declares a logical asset for every expose.** Each task now declares `x-fluid://<productId>/<exposeId>` for every expose its build writes, ahead of its storage asset, with `/<env>` last for DAGs generated with `--env`. A `{productId, exposeId}` dataset of any product, this contract's own included, now resolves to that logical asset and no longer to the storage asset. Generate the DAGs of a product, and of the products that trigger on it, again together, with the same `--env`: a consumer that waits for another product's logical asset fires only once that product's DAGs have been generated by this version, and a consumer and a producer generated with different `--env` values never agree. A dataset written as an asset URI is unchanged, and the writer pools still count storage assets only. See [Outlets](./advanced/airflow.md#outlets) and [Generating a producer and its consumers](./advanced/airflow.md#generating-a-producer-and-its-consumers).
- **A local Iceberg binding is refused, where it used to be written as a plain file.** An expose on `platform: local` with `format: iceberg` (or `iceberg-table`) passed `fluid validate` and `fluid plan` through 0.45.0, and `fluid apply` then wrote a file at `location.path`, reported success and created no table. All three now stop, naming the expose and the binding. A contract that relied on the file sets `binding.format: parquet`, which writes the file it got before. To land an Iceberg table, use a Spark build on `runtime: local`: it, a streaming sink and a job that runs outside forge-cli keep their Iceberg exposes, and `fluid apply --mode reconcile` and `--mode maintain` are not stopped. See [Iceberg through a REST catalogue](./providers/local.md#iceberg-through-a-rest-catalogue), which also says what the local provider does with such a binding now.
- **A repeated `builds[].id` or `exposes[].exposeId` is an error at default validate.** Through 0.45.0 `fluid validate` passed such a contract, also under `--strict`, and a later stage stopped on a message that never named the id (`planner_failed`), or `fluid apply` deployed it. `fluid validate`, `fluid plan` and `fluid apply` now stop with the same error at `builds[N].id` or `exposes[N].exposeId`, naming the first entry. Give each entry its own id. Two contracts need a look. One older than 0.7.6 whose positional overlay patch renames an entry into an id the base already has: merge builds by id (`fluidVersion: 0.7.6` or later) or put the overlay's entries in the base's order. And one whose expose lives in a fragment and that `fluid product-add exposure` wrote a second time. `fluid import dbt` now names each version of a versioned model `<name>_v<version>`, where it wrote one expose id once per version. `fluid diff --baseline` still accepts a baseline that repeats an id. See [A repeated build or expose id](./cli/validate.md#a-repeated-build-or-expose-id).
- **A reference rule runs on the local provider.** A `valid_values` rule on a column with `labels.references: <product id>.<column>` is checked by `fluid test` and `fluid contract-validation` against the referenced product's file, where 0.45.0 always reported it as not checked. A product whose reference is broken now fails the run, at the rule's severity. A reference that cannot be read still fails and says why: the upstream was not built, no contract in the workspace declares it, or its file sits outside the directories the check may read. Build the upstream first, list its root in `FLUID_UPSTREAM_CONTRACTS`, and, for a file outside the contract's directory and workspace, list its directory in `FLUID_DUCKDB_ALLOWED_DIRS`. See [Reference rules on the local provider](./cli/test.md#reference-rules-on-the-local-provider).
- **A uniqueness rule over several columns checks their combination.** A `selector` such as `site_id,changed_at` was reported as not executed by `fluid test` through 0.45.0, and refused, or written as a column named `site_id,changed_at`, by the other surfaces. It is now one composite key on every surface: `fluid test`, the Databricks dbt job and Lakeflow checks, the SodaCL and ODCS exports, and the dbt tests (`fluid_unique_combination`, a macro `fluid generate dbt-tests` writes, which needs a dbt project above `--out` or `--macros-dir`). A row with a NULL in any key column is left out of both counts. A composite rule that was not executed now runs, and can fail a gate. A column named twice, an empty name or an undeclared column is refused, and `fluid validate` warns about it (`ERR_CONTRACT_DQ_RULE_NOT_EXECUTED`). Single-column rules are unchanged. See [Uniqueness over several columns](./cli/test.md#uniqueness-over-several-columns).
- **Databricks objects carry their target in their name, so one product deployed twice into one workspace no longer collides.** The owner alert is `fluid <catalog>.<schema>.<table> data quality`, a dbt job or a Lakeflow pipeline `fluid <product> <build> (<target>)`, and the upload folder `.fluid/<product>/<target>/<build>`. From state an older forge-cli wrote, the next `fluid apply` renames each alert, job and pipeline in place and replaces each upload folder (the files are deleted and uploaded again; no table data is touched, and `--allow-data-loss` is not asked for). The empty `.fluid/<product>/<build>` folder of an older apply stays and can be deleted. Until that apply, `fluid verify` reports the alert and the job as missing. The alert of `fluid test --results-alert` is now one per product and results table, and the next run renames the one an earlier release made. Two deployments that live side by side keep one workdir each (`--workspace-dir`). See [Object names and two deployments](./providers/databricks.md#object-names-and-two-deployments).
- **`fluid apply --state-backend s3://...` works on an S3-compatible store.** With `AWS_ENDPOINT_URL_S3` (else `AWS_ENDPOINT_URL`) naming MinIO, Ceph or SeaweedFS in your environment, `fluid apply`, `fluid diff` and `fluid verify --state-drift` pass `use_path_style`, the three `skip_*` checks and a default region at `tofu init`, where through 0.45.0 `tofu init` failed against a store that serves no STS, whose `<bucket>.<host>` address does not resolve, or with no region set. Nothing else switches them on: another service's endpoint variable, an AWS host and `AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true` leave state on AWS S3 with its checks. The apply's workdir now records the endpoint its state was initialised at (`s3-endpoint.json`), and another endpoint under the same bucket and key is refused with how to move the state. A workdir made earlier adopts the endpoint it is given. State on a store with resources on real AWS needs another route, because the AWS provider reads the same variable. See [State on an S3-compatible store](./concepts/state.md#state-on-an-s3-compatible-store).
- **A password in a URL is masked on every printed line and in every log, whatever it holds.** Through 0.45.0 only a password with none of `@`, `/`, `?` and `#` was masked, and the console masked `key=value` pairs only, so `fluid validate` printed a connection string in a rejected field with its password. One scan now covers all six redaction layers. Three outputs change for a script that reads them: the OpenTofu apply banner's `credentials:` line is `auth vars:`; a keyword secret in the JSON and SARIF of `fluid validate` reads `***REDACTED***` where it read `<redacted>`; and the local provider's logger keeps the scheme and the user of a `postgresql://` or `mysql://` URL where it hid them with the password. A printed line costs 30 to 90 microseconds more. See [Passwords in a URL](./advanced/production-troubleshooting.md#passwords-in-a-url).

### Steps to take

#### If you write code against `fluid_build`

1. **Find each call of `get_contract_version`.** Where the call wants the schema, call `get_fluid_version`. Where it wants the contract's version, keep it and handle `None`.
2. **Pass `dialect` to each `judge_rules` call.** It is a required keyword and names the engine the connection speaks (one of `fluid_sql.DIALECTS`). For a contract you did not write, judged on a Databricks cluster, set `spark.sql.variable.substitute=false` first. A SQL warehouse refuses that setting and did not substitute in a live run: see the `judge_rules` entry in this release's known issues, below.

#### If you use data rules

3. **Run `fluid validate` on each 0.7.7 contract that compares a column of an `enum(...)` type with a literal.** Correct a literal it refuses, or add the level to the type.
4. **Regenerate rendered SQL you commit or digest** (`fluid odcs export`, `fluid generate dbt-tests`) and review what moved. Only a `ROUND` to more places than its argument holds changes the cast. Run `fluid plan` again before `fluid apply` for a contract with such a rule.
5. **Give each build and each expose its own id.** `fluid validate`, `fluid plan` and `fluid apply` stop on a repeated `builds[].id` or `exposes[].exposeId`. Set `binding.format: parquet` on a local expose that says `iceberg`, or move the table to a Spark build.

#### If you profile a JSON-lines table

6. **Write numbers as numbers if you like.** A decimal string still works. For a column that has a scale, state it in the contract's type (`decimal(10,2)`), so a number with more fraction digits is refused where it is read. Write a level or a label that a `fluid privacy-audit` reads as a category as a string.

#### If you want to state a contract version

7. **Declare `fluidVersion: "0.7.7"` and add a root `version`,** a semantic version such as `1.2.0`. A 0.7.6 contract that sets it fails `fluid validate`, and the message says to declare 0.7.7. Move a `metadata.version` to the root `version`: an export of a contract that states no version keeps its default, `1.0.0`.

#### If you mask with `scale`, `shift` or `permute`

8. **Set a secret of at least 32 bytes** in `FLUID_DISTORTION_SECRET`, in the variable `params.secretEnv` names, or in a keyring entry named `distortion.<name>`, and name each rule's `params.family`. From 0.47.0 that variable must be named `FLUID_DISTORTION_` and then upper case letters, digits and `_`.
9. **Decide how the pipeline passes `fluid verify`.** Set `VERIFY_STRICT=false` in a generated pipeline, or pass `--warn-only` on a direct call, knowing what each also relaxes (see the upgrade note above).
10. **Pass `--expose` only an expose that has a masking rule** to `fluid mask`, or leave it out.

#### If you land local files

11. **Move aside a plain-text `.csv.gz`, `.json.gz` or `.csv.zst` file** that an older version appended under a compressed name, before the next run. Delete a hidden `.<file>.<run>.fluid-append` that a killed run left beside its target.

#### If you generate CI, DAGs or Databricks objects

12. **Generate again.** Run `fluid generate ci` (and `fluid generate ci --system jenkins`), and generate the DAGs of a product and of the products that trigger on it again together with the same `--env`. A pipeline you committed keeps its old pins.
13. **Expect the next `fluid apply` to rename Databricks alerts, jobs and pipelines** and replace each upload folder, and delete the empty `.fluid/<product>/<build>` folder an older apply left.
14. **Use credential values in CI that are not common words,** since printed lines and the JSON and SARIF of `fluid validate` mask a credential's value wherever it stands as a whole word. From 0.47.0 they mask a value of 6 or more characters only.

### Known issues

- **`fluid verify --strict` cannot pass an expose that carries a `scale`, `shift` or `permute` rule, and neither can `--fail-on-warning`.** The data alone cannot show the rule was applied, so the gate fails every run that covers such an expose, in `fluid ship` stage 9 and in a generated pipeline too. To get past it set `VERIFY_STRICT=false` in a pipeline, or pass `--warn-only` to a direct call; each also relaxes other checks (see the upgrade notes). A way to bind the run record to the digest of the output file, which would let the gate pass a masked file, is not built yet. Fixed in 0.48.0: see [Changes in 0.48.0](#changes-in-0-48-0).
- **An older flux-stats left in place breaks `fluid profile --request` badly, not politely.** If forge is upgraded without the `[profile]` extra and flux-stats 0.13 or 0.14 stays installed, a request that names a contract digest stops with a `TypeError` instead of the install message, because forge checks that flux-stats imports and not its version. Nothing is written. Upgrade flux-stats with `pip install -U 'data-product-forge[profile]'`.
- **A withheld history of a foreign key still tells that a row is null or outside the published keys.** A key a history follows reads a value that is none of the referenced table's keys as a NULL, and a key that holds a NULL has both members of its history withheld whole, so a withheld status there shows that at least one row was null or outside the keys: one bit, which the profile's per-key counts no longer give. A later release removes it.
- **An owner alert in the workspace trash is dropped from the state only where forge can read it.** Without `databricks-sdk`, or when the read fails, `fluid apply` and `fluid plan --tofu` leave the alert in the state with a note, and `fluid apply` then fails as in 0.44.0 (`failed to delete alert_v2`: `Alert <id> is already trashed`, or `failed to update alert_v2`). Install `databricks-sdk` and run again, or delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true` (the id is in the error), then run `fluid apply`, which recreates it. A saved plan made before the alert was trashed meets the trashed alert at apply and says to run the apply again.
- **A private release counts a foreign key per key only where a history follows it.** The per-key counts of a key into a table published whole belong to the profile without `--privacy-unit`; a plain per-key count in a private release needs a change to which public tables it writes.
- **The complements of a grouped statistic follow the complement rule, not an interval audit of the whole table.** A reader who holds a declared range and the published bins can still narrow the sum of the groups withheld together. The tests audit each of their worlds with the profile's integer-program audit.
- **`params.secretEnv` of a `scale`, `shift` or `permute` rule may name any upper-case environment variable.** Review a contract you did not write before you build it with credentials in the environment, and prefer the default `FLUID_DISTORTION_SECRET` or a `distortion.` keyring entry. Fixed in 0.47.0: the name must be a `FLUID_DISTORTION_` variable. See [The secret](./concepts/masking-distortions.md#the-secret).
- **`judge_rules(..., dialect="databricks")` writes column names that Spark can substitute into.** Contract column names are written as backticked identifiers, which Spark variable substitution (`${...}`) still reads. Judge an untrusted contract on a Databricks cluster with `spark.sql.variable.substitute=false`. A live run on 8 December 2026 corrected this for SQL warehouses, on a serverless warehouse with forge-cli 0.46.0. `SELECT '${spark.sql.ansi.enabled}'` returned the text as written, a contract column `x_${spark.sql.ansi.enabled}` was looked up under that name and failed with `UNRESOLVED_COLUMN` although the table had `x_true`, and `SET spark.sql.variable.substitute=false` was refused (`CONFIG_NOT_AVAILABLE`). So a warehouse does not substitute and has nothing to switch off. Classic and all-purpose clusters, where Spark's substitution is on by default, were not tested. Fixed in 0.47.0: a column name that holds `${` is refused for `databricks` and `spark`, and `judge_rules(..., dialect="databricks")` skips a rule over such a column.
- **`fluid validate --show-schema` prints a readable view, not JSON, even with `--format json`.** Its lines now mask schema keys named like credentials (`password`, `token`). Fixed in 0.47.0: with `--format json` it prints the schema as JSON, with no credential masking over it.

### What changed

- **Masking keeps a column's type with `scale`, `shift` and `permute`.** A `scale` rule multiplies a number by a factor drawn from a secret and rounds it to the column's scale, a `shift` rule moves a date or a timestamp without a time zone by a whole number of days, and a `permute` rule relabels the declared levels of a column. Columns that the contract's rules relate share one parameter, `params.family` joins columns no rule relates, and `policy.privacy.contributorKey` gives every contributor its own factor or offset. These strategies protect against casual reading, not against analysis of structured data. See [Masking that keeps a column's type](./concepts/masking-distortions.md).
- **`fluid mask CONTRACT --in DIR --out DIR` applies every masking rule to records you already hold,** measures the contract's rules before and after, refuses the write naming a rule that held and now fails, and writes `masking.json`. See [Masking records you already hold](./concepts/masking-distortions.md#masking-records-you-already-hold).
- **`fluid verify` counts the values of a `permute` column that are not a declared level,** and reports `scale` and `shift` columns as not checkable from the data instead of a pass. `fluid validate` warns once per distortion rule without `params.family`, reports a band that narrows the default one, and shows a note for a `permute` on a column with fewer than three declared levels.
- **The DuckDB runner applies the distortions at landing,** reads the secret of and plans only the families that touch the expose it writes, and measures the expose's own rules on the source and on the distorted records before the first file is written. A run record carries the `masking` section only when masked output was written, for every masking strategy, and a runner called directly with an id that is not a string writes no run record.
- **A local landing is written to a hidden temp file and renamed into place.** A failed write leaves the previous file whole, for every landing and not only a masked one. A landed `.csv.gz`, `.json.gz` or `.csv.zst` file is compressed on every write path.
- **A contract can state its own version.** *(schema 0.7.7 preview)* A root `version`, a semantic version, names the contract as a whole, and each expose keeps its own. The report of `fluid contract-validation` and the catalog entry state it, and so do the ODPS, ODCS, Data Mesh Manager and OPDS exports. A per-port ODCS contract still shows the port's own version first. A contract that states none has none, and each of these keeps its default. `get_expose_versions(contract)` returns `{exposeId: version}` for each expose that states a version. See [Versioning](./concepts/contract.md#versioning-the-schema-and-the-product-evolve-separately).
- **The ODCS and ODPS importers write the version back.** When the schema version the document records has a root `version` (0.7.7) and the value is a semantic version, it becomes the contract's root `version`. Otherwise it stays in the round-trip bucket, as before. On export, a root `version` you edited wins over the bucket's copy. See [ODCS](./cli/odcs.md) and [ODPS](./cli/odps.md).
- **A program can judge a contract's rules about valid data on its own connection.** `compile_rules` and `judge_rules` in `fluid_build.fluid_sql` compile the rules and run them on a DB-API connection you hold, in the one dialect you name. Each rule gets its counts and a verdict, or a skipped code, and forge imports no database driver for it. See [Using the rules from Python](./concepts/data-rules.md#using-the-rules-from-python).
- **The data-rules lint reads the levels of an `enum(...)` column type,** and the conformance vectors of FLUID SQL/1 are version 1.3.0. They add a model whose columns carry their levels in the type alone, and vectors that put a scale of 38 beside a value of 1 or more.
- **A comparison, `IN`, `BETWEEN`, `CASE` or `COALESCE` over a `ROUND` to many places no longer fails on a value of 1 or more.** The cast scaled every operand to the largest static scale, and `ROUND(net, 38) = net` cast `1.25` to `DECIMAL(38, 38)`, which holds no integer digit, so the engine raised "value is out of range". A division's dividend keeps up to 18 places of its static scale, so no quotient digit is lost, and operands that no decimal of 38 digits holds together still raise instead of comparing a rounded value.
- **A JSON-lines `--source` takes numbers written as numbers,** and `fluid profile`, a private release and `fluid privacy-audit` all read a JSON-lines table this way.
- **A local Iceberg binding is refused, a repeated build or expose id is an error, a reference rule runs on the local provider, and a uniqueness rule over several columns checks their combination.** See the upgrade notes from the fixes above.
- **Generated CI pins are current, the generated Jenkinsfile compiles on current Jenkins, a `dbt-duckdb` build finds its database, and a DAG can trigger on another product's expose whatever its binding.**
- **One product deployed twice into one Databricks workspace no longer collides,** and `fluid apply --state-backend s3://...` works on an S3-compatible store.
- **A URL password that holds an `@` or a `/` is masked in every redaction layer,** the console masks it on every printed line, and the redaction of logs and run records masks `distortion_key` and `distortionKey`.
- **`fluid doctor --contract <file> --live` looks at the state bucket by path** for an S3-compatible store.
- **The dependency and action pins are updated.** The release, AWS credentials, Node setup and actionlint actions each point to the commit of a newer release tag, the CI tool locks are regenerated for uv 0.13.12, and the Python 3.14-slim base image digest is refreshed. The Flink example runtime and the examples raise their floors.

## Changes in 0.47.0

`0.47.0` keeps the OpenTofu state of each environment apart, publishes a local Iceberg expose to a REST catalogue, adds release tiers to `fluid profile` and a way to state a consumer's audience and clearance, checks the masked columns that a local apply writes, and checks a path as the file system resolves it. It also reads a quality rule that cannot run as not executed, gives a bundle the checks a contract file gets, sets a minimum for how long a release's Object Lock holds, records who acted on a receipt, and stops on DuckDB 2.x. Read these notes first, since each can change what a pipeline, a saved plan, a script that reads a report or a profile run on `0.46.0` sees. The steps after them say what to do, and the known issues name what is left.

### Upgrade notes

- **A masked column the local provider writes must already have its strategy's shape.** An expose on the local provider whose `policy.privacy.masking` names a column that the SQL build, or the input table copied to the expose, returns as it is, is now refused by `fluid apply` before any masked file is put in place. Treat the column in the build's SQL in the form the strategy documents (for `hash`, the salted form that strategy describes; the apply checks only that every value has the shape of a hash), or land the expose with an acquisition build on DuckDB, which masks at landing (`fluid apply --mode amend-and-build`), or remove the rule. A rule with no value shape (`scale`, `shift`, `permute`, `k_anonymity`) on such an expose is refused by `fluid validate` and `fluid plan` too. The apply checks the shape and cannot tell how a value was made. See [Masked columns the local apply writes](./providers/local.md#masked-columns-the-local-apply-writes).
- **Each environment keeps its own OpenTofu state.** A run that names an environment (`--env`, else the bundle's, else the `plan.json`'s) uses its own working directory and its own per-contract default key, so `dev` and `prod` no longer plan against each other's resources. A run without an environment and a key you write are unchanged. An environment name that keys state is held to the grammar `fluid publish --env` enforces, so a name such as `prod+eu` that loaded before is refused. See [One state per environment](./concepts/state.md#one-state-per-environment).
- **A bucket-only `--state-backend` takes the environment too.** Through 0.46.0 a contract without a `packaging` block that passed `--state-backend s3://<bucket>` (a GCS bucket the same) kept every environment, and every other such contract, at `fluid/terraform.tfstate`, so a `prod` plan after a `dev` apply planned to destroy `dev`'s resources. With `--env` it now gets the key a bucket-only `FLUID_STATE_BACKEND` gives, `fluid/<id>/<provider>/<env>/terraform.tfstate` with the id as written, so each environment has its own state. A run without `--env` keeps `fluid/terraform.tfstate`. See [One state per environment](./concepts/state.md#one-state-per-environment).
- **State written before is asked about once.** A run with an environment whose location is empty, while older state of the same provider exists, stops with `state_env_owner_unknown` and changes nothing. Answer from a terminal with `fluid plan <contract> --tofu --env <env> --state-owner-env <answer>` (and the `--state-backend` you pass, if you pass one), which deploys nothing: the run's own environment copies the old state, and another environment's name, or `default` for the runs without `--env`, leaves it untouched. Never put `--state-owner-env` in a pipeline. `fluid diff` and `fluid verify --state-drift` report an unanswered question as a failed check. See [State kept without an environment](./concepts/state.md#state-kept-without-an-environment).
- **The shared state is checked before it is copied.** `fluid/terraform.tfstate` (a GCS bucket's root) holds the state of every contract without a `packaging` block, so the question about it says that it may be another contract's, and the usual answer for a contract that never wrote there is `default`, which leaves it. An answer that claims it for the run's environment first plans this contract against it, reading only, and refuses the copy when that plan would delete or replace anything (`state_env_shared_undeclared`, with a count and never a resource) or cannot be run (`state_env_shared_unchecked`). A run that carries `--migrate-state-encryption` is asked with the `fluid apply` command that takes it. See [The shared key](./concepts/state.md#the-shared-key).
- **A local copy keeps its lineage, and a remote copy does not.** When another environment's state has a local copy's lineage, a run without an answer starts empty and says so, and an answer that claims the same state for a second environment is refused (`state_env_owner_taken`). A remote copy gets a fresh lineage from OpenTofu, so on remote state each later environment answers once. When another environment holds every object of the old state with the same ids, the question says so. That is evidence, not proof: many ids are names, so another account or workspace with the same names looks the same, and the answer you give is taken. With `FLUID_STATE_ENCRYPTION` the copy and the kept answer use the run's own encryption, and a plaintext state is refused until the run carries `--migrate-state-encryption`, which only `fluid apply` takes. On a GCS backend OpenTofu writes an empty state under a prefix just by reading it, so looking for copies leaves empty states under the other environments' prefixes. See [A second environment](./concepts/state.md#a-second-environment).
- **Upgrade every runner before the first apply with an environment.** A run on an older version keeps using the old location. A saved plan made for an environment before the upgrade is refused, so make it again with `fluid plan --tofu`. A `TF_WORKSPACE` state is not moved. See [Before you upgrade](./concepts/state.md#before-you-upgrade).
- **`fluid validate --strict` can newly fail for a 0.7.7 contract that offers a distorted tier.** A contract with a `scale`, `shift` or `permute` masking rule on an expose that holds a sensitive column no rule moves in every row now draws a warning naming the expose and the unmoved columns, with or without a `consumers` block, and `--strict` turns a warning into a failure. Add a rule for each unmoved column, or serve that expose at a coarse tier only. A consumer entry that holds a key the schema does not know, or an `audience` or `clearance` that is null or not spelled in lower case, is now refused when it is named by `--consumer`. See [Consumer checks](./cli/validate.md#consumer-checks-0-7-7).
- **Install `flux-stats` 0.16 or later with forge.** The `[profile]` extra now asks for `flux-stats[yaml]>=0.16,<1` (it was `>=0.15,<1`), because `fluid profile --tier` writes profile format 1-7-0, which flux-stats 0.16 holds, and reads profile request format 1-5-0. Upgrade both together with `pip install --upgrade 'data-product-forge[profile]'`. With flux-stats 0.15 installed, a profile with no tier still works, and a tier is refused after the records are read, with `profile_document_refused` (`FLX-5036`). See [Older flux-stats](./cli/profile.md#older-flux-stats).

Each of the other changes of this release carries an upgrade note in forge-cli's changelog, or says that nothing changes unless you opt in. They are listed here with the pages that describe them.

- **A bound rule that cannot be read as a bound is "not executed", and it no longer fails on the data.** An `anomaly_detection` rule over several columns, and an `accuracy` rule over a column that is not a number, read "not executed" at the rule's own severity, where through 0.46.0 they were compared anyway, and a failure put values of the data in the message. A `warn` rule does not fail `fluid test`, and an `error` or `critical` rule does, as it did when it failed. Some rules that passed no longer do: an `accuracy` or one-column `anomaly_detection` rule over numeric-looking text or a boolean column, and an `anomaly_detection` rule over several numeric columns. An `error` or `critical` one now fails `fluid test`. An `==` or `!=` bound over a column the schema does not declare stays with the warehouse, and reads "not executed" only when the warehouse refuses the comparison. On Databricks, where `fluid test` records the quality engine's own result, a one-column `anomaly_detection` rule now reads `rule_type: anomaly_detection` where it read `accuracy`; the local provider already reported `anomaly_detection` on 0.46.0, and forge-cli's changelog says the other providers did too. See [Rules that are not executed](./cli/test.md#rules-that-are-not-executed).
- **`fluid validate` reports a rule that cannot run by its severity.** A rule of severity `error` or `critical` is a warning, and `--strict` fails on it. A rule of severity `warn` or `info` is a note, and `--strict` ignores it. This holds for every not-executed finding, the uniqueness and freshness findings of 0.46.0 included, so for a `warn` or `info` rule it relaxes 0.46.0, where the finding was a warning. A tool that reads only the `warnings` of `fluid validate --format json` must read `notes` too. See [Validation notes](./cli/validate.md#validation-notes).
- **`fluid test --engine soda` stops on more kinds of rule.** A multi-column `anomaly_detection` rule, which 0.46.0 lowered to a minimum for each column, and an `accuracy` or one-column `anomaly_detection` rule over a column the schema declares as text, date, time, timestamp, boolean or binary have no SodaCL equivalent, and a rule with none exits `1`. An `accuracy` list over numeric columns is still lowered, one check for each column. See [Soda quality engine](./cli/test.md#soda-quality-engine).
- **`fluid generate dbt-tests` writes one test for each column of an `accuracy` list, and a rule that cannot run becomes a test that fails.** Through 0.46.0 a list became one test on a column named `run_hours,weight_kg`. A rule that cannot run as a bound is now a model-level test, `fluid_accuracy_columns_<rule id>` or `fluid_anomaly_detection_columns_<rule id>`, which `dbt test` stops on, where `dbt parse` accepts it. See [An accuracy rule over several columns](./cli/generate.md#an-accuracy-rule-over-several-columns).
- **A model-level dbt test for a rule dbt cannot test is named after its rule.** These are the `fluid_*` tests with no macro behind them. `fluid_uniqueness_key` of 0.46.0 is now `fluid_uniqueness_key_<rule id>`, so anything that names these tests needs the new names after you generate the project again. Two of one kind on a model, which stopped `dbt parse` on 0.46.0, now each have a name of their own. Tests that have a macro, and tests on a column, keep their names. See [An accuracy rule over several columns](./cli/generate.md#an-accuracy-rule-over-several-columns).
- **A bundle, and so stage 2 of `fluid ship`, gets the checks the contract file gets.** A bundle now reports quality rules that are not executed, a repeated `builds[].id` or `exposes[].exposeId`, column types the streaming type model refuses, the errors and warnings of the managed Flink lane, and a `fluidVersion` before 0.7, and `--min-version` and `--max-version` apply to it. Through 0.46.0 a bundle passed these, `--strict` included; a version before 0.7 passed when forge could fetch its schema, as for 0.5.7. Stage 2 of `fluid ship` and of a generated pipeline now stops on such an error, and under `--strict`, the default, on such a warning. Two warnings are the likely ones: an `error` or `critical` rule that is not executed, the uniqueness and freshness findings of 0.46.0 included (fix the rule, or give it severity `warn` if it must not block; the Databricks refusals below apply at any severity), and a managed Flink build running SQL that `FLUID_FLINK_CONTRACT_SQL_ALLOWLIST` does not approve (set the variable for the validate stage as well as for apply). A tool that expects an empty `issues` in the stage 2 report sees the new rows. A bundle also accepts an aliased value it refused before, such as `binding.format: iceberg_table`. See [What stage 2 stops on](./cli/ship.md#what-stage-2-stops-on) and [Validating a bundle](./cli/validate.md#validating-a-bundle-tgz).
- **`fluid plan` and `fluid apply` of a bundle run a legacy `build:`.** Through 0.46.0 they saw no build: `fluid ship --apply-mode amend-and-build` of such a contract printed `No builds defined in contract`, exited `0` and wrote nothing. Apply now runs the build as it does for the contract file, in `amend`, the default, and in `create-only` too, so check what the build does before the next apply, and plan again: a plan made before still runs nothing. A bundle made before holds no dbt project for a dbt build written this way, and a plan made from it now is refused at apply, so bundle again before you plan. `fluid bundle` now fails for such a build where it fails for a `builds:` entry. See [The dbt project of a dbt build](./cli/bundle.md#the-dbt-project-of-a-dbt-build).
- **A Databricks dbt job and a Lakeflow pipeline refuse an `accuracy` rule over a declared non-numeric column.** Whatever the rule's severity, `fluid validate`, `fluid generate iac` and `fluid apply` stop with the fix (`Select numeric columns only.`), where through 0.46.0 they accepted it. An `anomaly_detection` rule stays refused as needing the table's history. See [What the rules refuse](./providers/databricks.md#what-the-rules-refuse).
- **`--require-locked-days N` and `--release-to-require object-lock:N` set a minimum for how long a release's Object Lock holds.** `fluid runs receipt check` and `fluid runs deploy` take `--require-locked-days N`, and `fluid ship` takes `object-lock:N`. Each refuses a lock that ends sooner than N whole days, from 1 to 36500. Through 0.46.0, `--require-locked` and `object-lock` accepted any lock in force, a one-day retention included. Nothing changes unless a minimum is asked for: add `--require-locked-days N` to the gate's call, or `object-lock:N` to `--release-to-require`, to enforce one. `receipt check --json` gains `require_locked_days`, `earliest_lock_end` and, for each lock, `mode` and `locked_until`. See [How long the lock must hold](./cli/ship.md#how-long-the-lock-must-hold) and [`fluid runs receipt check`](./cli/runs.md#fluid-runs-receipt-check).
- **A receipt can say who acted: an optional `actor`.** `fluid runs receipt record` and `fluid runs deploy` take `--actor-kind`, `--actor-id`, and optionally `--actor-sponsor` and `--actor-model`, or the variables `FLUID_ACTOR_KIND`, `FLUID_ACTOR_ID`, `FLUID_ACTOR_SPONSOR` and `FLUID_ACTOR_MODEL`. The receipt stays `fluid-receipt/1` with one more optional key, so older readers read newer receipts. The actor is a claim. What it says never decides whether a receipt passes; the one exception is `--require-signed`, which fails when the signed Statement and the receipt name different actors. A signature proves who signed, not who acted. Give a handle, not an email address or a full name: everyone who can read the bucket reads the receipt. Nothing changes unless an actor is given. See [Who acted](./cli/runs.md#who-acted).
- **A full-refresh local landing removes a stale temp file that an interrupted run left.** A local landing writes through a hidden temp file, `.<file>.<run>.fluid-append`, beside its target. A run killed during a full refresh left it, and through 0.46.0 the next run did not remove it, so a partial, full-size file stayed beside the target. The next run of that landing now removes it once it is a day old. A temp younger than a day is kept, since a run still writing may own it, and only a regular file of that exact name shape beside this target is removed. Nothing to change: delete a leftover yourself if you do not want to wait a day. See [At landing](./concepts/masking-distortions.md#at-landing).
- **A local Iceberg expose is published to an Iceberg REST catalogue.** An expose on `platform: local` with `format: iceberg` whose `location.catalog` is `rest`, `lakekeeper`, `polaris` or `unity`, with `location.uri`, `warehouse`, `database` and `table`, was refused through 0.46.0. It is written now: the engine lands the rows as a Parquet file, and a publish replaces the table's rows with it in one commit. Install the `iceberg` extra: `pip install "data-product-forge[iceberg]"`. The table is `<location.database>.<location.table>`, so `location.schema` is no part of its name. The first run creates the table and writes one `append` snapshot, and each later run writes one `overwrite` snapshot. Everything the publish cannot do is still refused, and the message names what to change. See [Iceberg through a REST catalogue](./providers/local.md#iceberg-through-a-rest-catalogue).
- **A publish prints an interim notice, and a catalogue away from this machine needs the operator's say-so.** A publish prints once: `Iceberg: interim write path through PyIceberg. fluid moves to DuckDB's native Iceberg writer once a released DuckDB can replace a table in one commit.` A catalogue host name other than `localhost`, and a public address, need an entry in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`. When the catalogue is not on this machine, each `{{ env.NAME }}` in the binding or in any build of the contract needs a `NAME@host` entry in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, unless the catalogue's host itself comes from a variable you set (not a project `.env`). Set both in the operator's environment (a shell or CI variable), not in a project `.env`. No credential is sent to the catalogue, so one that asks for a login is refused. See [Where the catalogue may be](./providers/local.md#where-the-catalogue-may-be) and [A variable that leaves this machine](./providers/local.md#a-variable-that-leaves-this-machine).
- **The local engine lands an Iceberg expose as Parquet, with a `.parquet` suffix.** The file rule gave CSV for any format other than Parquet, so an Iceberg expose landed as CSV before. A path such as `out/loans.csv` now lands as `out/loans.parquet`. A build that reads such an expose through `consumes[]` reads that Parquet file, and `fluid publish` reports that `.parquet` path as the expose's location. `fluid verify` and `fluid test` read the landed file. Each fails when the last publish failed or the file was written again after it, and `fluid verify` also fails when no publish is recorded beside the contract. See [`fluid verify` and `fluid test`](./providers/local.md#fluid-verify-and-fluid-test).
- **`params.secretEnv` of a `scale`, `shift` or `permute` rule names only a `FLUID_DISTORTION_` variable.** The name must match `^FLUID_DISTORTION_[A-Z0-9_]{1,100}$`, as a keyring entry must start with `distortion.`, and the default `FLUID_DISTORTION_SECRET` still works. Any other name, such as an operator's cloud key or a token, is refused in the schema, by `fluid validate` and when a landing reads the rule, by field only: the name is never repeated. A contract that names any other variable now fails validation. Rename the variable to `FLUID_DISTORTION_<NAME>` in your environment and in the contract, or use the default or a `distortion.` keyring entry. The variable's name is not part of the key derivation, only the secret's bytes are, so renaming it keeps the distorted values as they were. The renamed contract has another digest, so a plan saved before the rename must be made again: `fluid apply` refuses it as a bundle mismatch when the plan is bound to a bundle. `saltEnv` and `keyEnv` of the other masking strategies are unchanged. See [The secret](./concepts/masking-distortions.md#the-secret).
- **A short credential value no longer blanks ordinary words in printed output.** Printed lines and the strings of `fluid validate --format json` and `--format sarif` mask the value of a credential variable in your environment (`*_PASSWORD`, `*_TOKEN`, `*_SECRET`, `*_ACCESS_KEY`) wherever it stands as a whole word, and now only when it is 6 or more characters. With `AWS_SECRET_ACCESS_KEY=test` set, as a local emulator expects, a SARIF location `test/contract.fluid.yaml` printed as `***REDACTED***/contract.fluid.yaml` through 0.46.0, and code scanning could not map the result to its file. The rule holds on console lines, a printed error with its details and suggestions, a printed traceback, the events of `fluid forge`, and the JSON strings and SARIF messages of `fluid validate` on a contract file. Other printed text, such as the output of `fluid diff`, the JSON of `fluid validate` on a bundle and the build runners' own lines, still masks a short value at any length, as do log records and the files `fluid` stores (run records, receipts and reports). The `key=value` patterns still mask what follows a credential-shaped name on every path. See [Credential values from the environment](./advanced/production-troubleshooting.md#credential-values-from-the-environment).
- **Help and hint lines no longer show a value after a credential variable, and `fluid mcp serve` refuses `***REDACTED***` as a token.** Printed text masks the value after a credential variable, so the `fluid mcp` guide showed `FLUID_MCP_AUTH_TOKEN` set to `***REDACTED***` in front of the `fluid mcp serve --transport http` command, and a user who copied it on loopback started a server whose shared token was that public text. The same went for `GOOGLE_APPLICATION_CREDENTIALS=...` in `fluid auth`, the `OPENAI_API_KEY` hint of `fluid ai setup`, the `FLUID_API_KEY` lines of `fluid publish --help`, and the `user:pass@host` URL examples of `fluid forge data-model --uri`. They now say in words what to set a variable to. `fluid mcp serve` and `fluid mcp output-port` refuse a shared token that is `***REDACTED***`, on loopback as on any other address. If you copied the old `fluid mcp` example into a script, a service file or a shell profile, `FLUID_MCP_AUTH_TOKEN` holds `***REDACTED***` there and the server now refuses to start: replace it with a random value of 32 or more characters (`openssl rand -hex 32` makes one) and restart the server and its clients. The server messages and the curl hints of the DataHub and Data Mesh Manager catalogs now name the Bearer scheme in words. See [Authentication](./cli/mcp.md#authentication).
- **The password of a URL is masked in the reports of more commands.** `fluid test` and `fluid contract-validation` mask it in their table, JSON, JUnit and report files, as `fluid validate` does, and so do the validation history, the `fluid diff` drift report, `fluid validate-artifacts --report`, the policy check report, the Data Mesh dry-run preview, the `fluid docs` catalog, `fluid verify --out`, `fluid odcs validate --report`, `fluid status`, the MCP output port and the warnings a provider logs. A file that is the contract itself keeps it as written. Some of these reports mask as the console does (`fluid test`, `fluid contract-validation`, the policy check report, the Data Mesh dry-run preview, `fluid status` and what the MCP output port prints), and the others as a log record does, which masks a credential value at any length (the validation history, the `fluid diff` drift report, `fluid validate-artifacts --report`, the bundle validation report, `fluid verify --out`, `fluid odcs validate --report`, the rows `--results-table` writes on Databricks and the output port's audit events). Both include the `key: value` rule, so a message such as `Field token: type mismatch` shows `***REDACTED***` after the colon, while an id, a version or a rule id that is a plain identifier stays as written. See [Reports and files](./advanced/production-troubleshooting.md#reports-and-files).
- **`fluid mcp output-port serve` masks a URL password or a credential in every refusal it prints, and a masked expose is refused in one wording.** The row-filter, tool, jurisdiction and certificate refusals and the HTTP start-up refusal are masked as the console masks a printed line, as the consumer-clearance refusal already was: a URL password or a credential in the expose id a refusal names is replaced, and a plain identifier prints exactly as the contract writes it. `MaskingNotAppliedError` keeps its code, and its fix names an acquisition build on DuckDB, the default `fluid apply`, which checks the masked columns of what it writes, or removing the rule.
- **`fluid mask` lists a column recomputed only where a `when` holds as `derived_when`, and a profile that cannot write reports `profile_write_failed`.** In `masking.json` such a column reads `"kind": "derived_when"` where it read `"derived"`, so a reader that branches on `derived` must read `derived_when` too. A non-writable output directory of `fluid profile` reports `profile_write_failed`, with the message that nothing was written, where it reported `directory_not_writable`, for every profile run. See [`fluid mask`](./cli/mask.md) and [`fluid profile`](./cli/profile.md#output).
- **A secret that is unset, empty, too short or not valid UTF-8 text gets one refusal text.** A `scale`, `shift` or `permute` secret (`profile_distorted_secret_missing`) and a perturbation secret (`profile_perturbation_secret_missing`) each print one text where the distorted tier printed three, so the text no longer tells the author of a contract whether a variable is set or how long it is. A distorted profile makes every check the contract alone decides before it reads a secret.
- **The local, GCP and AWS provider loggers mask the distortion key, and the run record keeps `masking` after a later failure.** The shared redactor and the Snowflake logger already masked `distortion_key` and `distortionKey`, the secret a keyed distortion draws its parameters from. The three other provider loggers did not name it, so a log record from one of them could carry it. They now mask it as an assignment, a JSON member or a YAML line, and a masked JSON member keeps its quotes, so the logged line still parses. The run record carries `masking` once a stream's masked write, or a masked dead-letter row, has landed, whatever a later step makes of the stream. Through 0.46.0 a stream whose masked file was written and that then failed, for example because the cursor could not be saved, counted as not written and left the section out. A landing refused before anything was written still records no `masking` section. See [At landing](./concepts/masking-distortions.md#at-landing).
- **`fluid validate --format json` gives each masking and perturbation finding its own `fix`.** The local masking findings, the checks of `scale`, `shift` and `permute` rules and the perturbation refusals each carried the privacy block's advice about `maxRho` and the columns the block lists. Each now says what to change for that finding, and the privacy block's own check keeps its advice. See [Finding codes and `issues`](./cli/validate.md#finding-codes-and-issues).
- **`fluid verify` names every masking rule it cannot check, and reads an `s3://` output of a local contract.** With a `permute` rule next to a `scale` or `shift` rule, the console printed a pass for the `permute` column and nothing for the other two, while `--format json` marked them not checkable from the data. The console now prints a line for each of them. A local contract whose `location.path` is `s3://bucket/key.parquet` (or `.csv.gz`) lands through DuckDB into an S3-compatible store, and `fluid verify` then reported `Output file not found: s3:/bucket/key.parquet`, because it wrapped the location in a file path and looked for it on disk. It now reads the object through the object-store set-up the landing uses and runs the same checks as on a file. See [Masking rules that cannot be checked](./cli/verify.md#masking-rules-that-cannot-be-checked) and [Local files](./cli/verify.md#local-files).
- **`fluid validate --show-schema --format json` prints JSON.** It printed a text header and the schema through the word-wrapping console, which put a newline inside a string and read the `[/?#]` of a 0.7.7 pattern as markup, so the command ended with an error on a 0.7.7 contract. It now prints the schema as a JSON document with no header, followed by the validation result as a second document, and keeps schema keys such as `password` and every string of the schema as they are. The text format is unchanged, and a parser of the JSON output reads two documents. See [Options](./cli/validate.md#options).
- **A schema version forge bundles is always validated against the bundled copy.** A copy of the same version downloaded earlier and left in `~/.fluid/schema_cache` is no longer served instead of it, so `fluid plan` accepts what the bundled schema allows and `fluid validate --show-schema` prints the bundled schema. The lookup order is the bundled schemas, then the cache, then a fetch. See [Where the schema comes from](./cli/validate.md#where-the-schema-comes-from).
- **A Spark or Databricks identifier never holds `${`.** `spark.sql()` replaces `${env:X}`, `${system:x}` and `${spark:x}` anywhere in a statement, backticked names included, when Spark's variable substitution is on (its default), so a contract column named `${env:NAME}` was read from the server's environment and echoed in an unresolved column error. The shared identifier helper and the FLUID SQL/1 renderer now refuse such a name for `databricks` and `spark`, without repeating it, and `judge_rules(..., dialect="databricks")` reports a rule over such a column as skipped (`unsupported`) and sends no query. Other engines are unchanged. Rename a column whose name holds `${`. See [The connection](./concepts/data-rules.md#the-connection).
- **`fluid profile --tier full|coarse|distorted` writes a `confidentiality` block.** The block holds the classification, each column's declared sensitivity, the tier and every statistic that involves a sensitive column. `coarse` holds those columns to at most 5 bins and 10 levels and cells in multiples of a share step. `distorted` releases a profile of records that the contract's `scale`, `shift` and `permute` rules moved, with the secret in `FLUID_DISTORTION_SECRET` (or where a rule's `params.secretEnv` or `params.secretKeyring` names it), and writes an inside-only review file beside it that must not be shared or shipped. Without `--tier` a profile keeps its format and its bytes, and a tier is refused beside `--rho` and `--privacy-unit`. See [Release tiers](./cli/profile.md#release-tiers-tier).
- **A consumer states its audience and clearance, and `--consumer` serves it what that allows.** `consumers[]` of a 0.7.7 contract takes `audience` and `clearance`. `fluid profile --consumer NAME` and `fluid mcp output-port serve --consumer NAME` refuse, before any record is read or anything is served, an expose above the consumer's clearance. The flag is the operator's statement of who is served: it is not bound to the principal of the HTTP transport's token. A contract of schema 0.7.6 or older that sets either field is refused by `fluid validate` and `fluid plan`, and told to declare 0.7.7. Without the flag, and for a consumer that states neither field, nothing changes. See [Serving a consumer](./cli/profile.md#serving-a-consumer-consumer) and [Serving a consumer](./cli/mcp.md#serving-a-consumer-consumer).
- **`fluid validate` notes, and `fluid plan` prints, masking that an AWS, GCP or Snowflake expose declares and nothing applies.** The note names the columns, says that the build that writes the expose (or, when no build writes it, whatever lands its rows) must treat them, and that `fluid verify` checks the landed values. On the local provider a masking rule that leaves a value shape draws a note that says what the apply will check. A note does not fail `--strict` or `fluid ship`, and `fluid plan` writes the plan unchanged. Databricks keeps refusing the declaration. See [Masking that nothing applies](./cli/validate.md#masking-that-nothing-applies).
- **`sensitiveSums: perturb` releases a sum that one or two contributors make up.** It is an opt in under `policy.privacy`, with an optional `perturbation` block, and needs a `contributorKey`, a secret of at least 32 bytes and a sensitive `decimal(p,s)` column. Without it the profile bytes do not change. It is a disclosure control and exists in forge only. See [Sums of a sensitive column](./cli/profile.md#sums-of-a-sensitive-column-sensitivesums-perturb).
- **A table that declares `policy.privacy.contributorKey` is profiled by contributor.** The magnitude checks of the table read one total per contributor, and a statistic names `<rule>-by-contributor`. A negative total withholds the statistic, and a key that names an undeclared column is refused before any record is read. A distorted profile refuses a `scale` or `shift` rule on the key column. A table without a key writes the bytes it wrote before. See [A table with a contributor key](./cli/profile.md#a-table-with-a-contributor-key).
- **The review file is written on every release tier.** A coarse or a distorted profile writes `<profile name>.inside-review.json`, and a full profile writes one when `--review-out` is given. `--review-out` with no tier at all is refused as `profile_review_needs_tier`, which replaces `profile_review_needs_distorted`: a script that matches the old code needs the new one. The file lists the relative distance of each released statistic of a sensitive column from the exact one, and `fluid init` and the scaffolds ignore `*.inside-review.json` in the `.gitignore` they write. See [The review file](./cli/profile.md#the-review-file).
- **DuckDB 2.x is not supported yet, and `pytz` joins two extras.** The `local` and `profile` extras and the verify image ask for `duckdb>=1.5.0,<2`, and the `local` and `profile` extras ask for `pytz`, which DuckDB 1.5 uses to return a timezone-aware value and which pandas 3 no longer installs. With DuckDB 2.x installed, the sandbox stops a run with `DuckDB 2.x is not supported yet: install duckdb>=1.5,<2`. An install that holds DuckDB 2.x moves back to 1.5.x when you install forge into it. A database file that forge's own sandbox wrote on 2.x opens on 1.5; one that 2.x wrote with its default storage version (a dbt-duckdb database created under 2.x, for instance) does not. A package that needs DuckDB 2.x in the same environment, such as `flux-sim-engine` with its `sql` or `calibrate` extra, conflicts with forge: install each CLI in its own environment, with `uv tool install` or `pipx`, and hand the profile over as a JSON file. See [Installing next to the FLUX engine](./getting-started/README.md#installing-next-to-the-flux-engine).
- **A path a contract declares must resolve inside the allowed directories, as the file system resolves it.** A `consumes[]` input, an output, a landing or an acquisition source is checked with `..` collapsed in its text and as the file system resolves it. A path with `..` after a wildcard is refused from the declared text, and so is a text that cannot be read as a path. A refused reference location reads the same whatever is at the path, and it names the path as declared: run `realpath` on it to see where it resolves. `fluid verify` reads a declared local output only inside the contract's directory (unless that is a home or temp directory or `/`), its workspace with the roots `FLUID_UPSTREAM_CONTRACTS` names, and `FLUID_DUCKDB_ALLOWED_DIRS`, so a contract whose local output lies elsewhere needs that directory in `FLUID_DUCKDB_ALLOWED_DIRS`, as the build that wrote the file did. See [Declared locations stay inside the allowed directories](./advanced/duckdb-sandbox.md#declared-locations-stay-inside-the-allowed-directories) and [`fluid verify`](./cli/verify.md).
- **Commands that write or read a path check it before they open it.** `fluid scaffold-ide` checks every path of a target before the first write, and a refusal (`scaffold_ide_path_not_in_project`) leaves the project as it was. `fluid scaffold-composer` refuses a DAG file that resolves outside `--out-dir`. `fluid generate dbt-tests` checks the macro folder `dbt_project.yml` names and refuses one outside the project (`dbt_tests_no_macro_dir`), where `--macros-dir` is used as given. `fluid validate-artifacts` reports a MANIFEST name that is not a file inside the folder as `MANIFEST-PATH-NOT-INSIDE` and does not open it. The local `copy` action checks its source and destination. A project whose config entry, or `macro-paths` folder, resolves outside it needs the real folder or file inside the project. See [`fluid scaffold-ide`](./cli/scaffold-ide.md), [`fluid scaffold-composer`](./cli/scaffold-composer.md), [`fluid generate dbt-tests`](./cli/generate.md) and [`fluid validate-artifacts`](./cli/validate-artifacts.md).
- **A publish that fails on a read-back says what it wrote.** An object counts as written as soon as S3 takes it, so when the first object read back without a lock, `fluid ship` gives the count of objects written, and when `release.json` is among them it says that a reader can take the release as published although the run failed. See [Publishing to S3](./cli/ship.md#publishing-to-s3).

### Steps to take

#### If one contract is applied to more than one environment

1. **Upgrade every runner that applies the contract before the first apply with `--env`.** A run on an older version keeps using the old location. A `TF_WORKSPACE` state (`terraform.tfstate.d/`) is not moved: a run that would start an environment empty over one stops with `state_env_workspace_unmoved`. A saved plan made for an environment before the upgrade is refused, so make it again with `fluid plan --tofu`.
2. **Answer the owner question once, from a terminal.** A run that stops with `state_env_owner_unknown` changed nothing. Run `fluid plan <contract> --tofu --env <env> --state-owner-env <answer>`, with the `--state-backend` you pass if you pass one. The run's own environment copies the old state, and another environment's name, or `default` for the runs without `--env`, leaves it untouched. The shared key `fluid/terraform.tfstate` may hold another contract's state: answer `default` when this contract never wrote there. Never put `--state-owner-env` in a pipeline or a script, since there it answers for whichever environment runs first after the upgrade.
3. **Give environments names that differ in more than case.** On a case-insensitive disk, `--env Dev` and `--env dev` share one local state. See the known issues.

#### If you apply a local contract that declares masking

4. **Treat each masked column in the build's SQL in the form its strategy documents, land the expose with an acquisition build on DuckDB, or remove the rule.** `fluid apply` now refuses a masked column that the SQL build, or the input table copied to the expose, returns as it is, before any masked file is put in place. A `scale`, `shift`, `permute` or `k_anonymity` rule on such an expose is refused by `fluid validate` and `fluid plan` too.

#### If you mask with `scale`, `shift` or `permute`

5. **Rename a `params.secretEnv` variable to `FLUID_DISTORTION_<NAME>`,** in the environment and in the contract, or use the default `FLUID_DISTORTION_SECRET` or a `distortion.` keyring entry. Make a saved plan again, since the renamed contract has another digest.
6. **Add a rule for each unmoved sensitive column, or serve the expose at a coarse tier only.** A 0.7.7 contract with a `scale`, `shift` or `permute` rule on an expose that holds a sensitive column no rule moves in every row draws a warning, and `fluid validate --strict` fails on it.

#### If you profile with the `[profile]` extra

7. **Upgrade forge and the extra together:** `pip install --upgrade 'data-product-forge[profile]'`. The extra now asks for `flux-stats[yaml]>=0.16,<1`. forge checks that flux-stats imports, not which version it is, so an older copy left in place stays in use: see the known issues.
8. **Keep the review file out of what you share or ship.** A coarse or distorted profile writes `<profile name>.inside-review.json` beside it, and a full profile writes one when `--review-out` is given.

#### If you run `fluid mcp serve` or `fluid mcp output-port serve`

9. **Replace a shared token that holds `***REDACTED***`.** If you copied the old `fluid mcp` example into a script, a service file or a shell profile, the server now refuses to start. Set `FLUID_MCP_AUTH_TOKEN` to a random value of 32 or more characters and restart the server and its clients.

#### If you gate on quality rules, bundles or dbt tests

10. **Read the rules that `fluid test` and `fluid validate` now report as not executed.** An `anomaly_detection` rule over several columns, and an `accuracy` rule over a column that is not a number, read "not executed". An `error` or `critical` one fails `fluid test` and draws a warning that `--strict` fails on, and a `warn` or `info` one is a note. Fix the rule, or give it severity `warn` if it must not block. A tool that reads only the `warnings` of `fluid validate --format json` must read `notes` too.
11. **Expect stage 2 of `fluid ship` to stop on more.** A bundle now gets the checks a contract file gets. List a managed Flink build that runs its own SQL in `FLUID_FLINK_CONTRACT_SQL_ALLOWLIST` for the validate stage as well as for apply, or run without `--strict` (`fluid ship --no-strict`, or `VALIDATE_STRICT=false`).
12. **Generate a dbt project again, and bundle again before you plan a legacy `build:`.** A model-level `fluid_*` test is now named `fluid_<kind>_<rule id>`, and a rule that cannot run is a test that fails. A contract whose build is written as `build:` ran no build from a bundle through 0.46.0: check what it does before the next apply, since apply now runs it, and plan again.

#### If a project keeps links or declared paths

13. **Keep a config entry that `fluid scaffold-ide` writes, and a dbt `macro-paths` folder, inside the project.** A `.claude`, `.kiro`, `.cursor`, `.cline`, `.clinerules`, `.agents`, `.mcp.json`, `mcp.json`, `CLAUDE.md` or `AGENTS.md` that is a link to something elsewhere needs the real folder or file. A contract whose local output is not inside its directory or workspace needs that directory in `FLUID_DUCKDB_ALLOWED_DIRS`, as the build that wrote the file did.

#### If DuckDB 2.x is installed

14. **Install `duckdb>=1.5,<2`.** A database file that forge's own sandbox wrote on 2.x opens on 1.5. One that 2.x wrote with its default storage version, a dbt-duckdb database created under 2.x for instance, does not. Install a package that needs DuckDB 2.x, such as `flux-sim-engine` with its `sql` or `calibrate` extra, in its own environment (`uv tool install` or `pipx`), and hand a profile over as a JSON file.

#### If you publish a local Iceberg expose

15. **Install the `iceberg` extra and set the operator's allowlists.** `pip install "data-product-forge[iceberg]"`. A catalogue host name other than `localhost`, and a public address, need an entry in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`. When the catalogue is not on this machine, each `{{ env.NAME }}` in the binding or in any build of the contract needs a `NAME@host` entry in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, unless the catalogue's host itself comes from a variable you set (not a project `.env`). Set both in the operator's environment, not in a project `.env`. An Iceberg expose that landed as `out/loans.csv` now lands as `out/loans.parquet`, so a build that reads it through `consumes[]` reads that file.

#### If code reads what `fluid mask`, `fluid profile` or `fluid validate` write

16. **Read `derived_when` as well as `derived`** in `masking.json`, and match `profile_write_failed` where you matched `directory_not_writable`.
17. **Match `profile_review_needs_tier`** where you matched `profile_review_needs_distorted`.
18. **Parse two documents** from `fluid validate --show-schema --format json`: the schema, then the validation result.

### Known issues

- **`fluid verify --strict` cannot pass an expose that carries a `scale`, `shift` or `permute` rule, and neither can `--fail-on-warning`.** The data alone cannot show the rule was applied, so the gate fails every run that covers such an expose, in `fluid ship` stage 9 and in a generated pipeline too. To get past it set `VERIFY_STRICT=false` in a pipeline, or pass `--warn-only` to a direct call; each also relaxes other checks (see [Checking with verify](./concepts/masking-distortions.md#checking-with-verify)). A way to bind the run record to the digest of the output file, which would let the gate pass a masked file, is not built yet.
- **An older flux-stats left in place is not caught by its version.** forge checks that flux-stats imports, not that it is 0.16 or later, so an upgrade without the `[profile]` extra can leave an older copy in use. With 0.13 or 0.14, a request that names a contract digest stops with a `TypeError` instead of the install message, and nothing is written. Upgrade flux-stats with `pip install -U 'data-product-forge[profile]'`. Fixed in 0.48.0: `fluid profile` refuses a flux-stats below 0.16, see [Changes in 0.48.0](#changes-in-0-48-0).
- **A withheld history of a foreign key still tells that a row is null or outside the published keys.** A key a history follows reads a value that is none of the referenced table's keys as a NULL, and a key that holds a NULL has both members of its history withheld whole, so a withheld status there shows that at least one row was null or outside the keys: one bit, which the profile's per-key counts no longer give. A later release removes it.
- **An owner alert in the workspace trash is dropped from the state only where forge can read it.** Without `databricks-sdk`, or when the read fails, `fluid apply` and `fluid plan --tofu` leave the alert in the state with a note, and `fluid apply` then fails as in 0.44.0 (`failed to delete alert_v2`: `Alert <id> is already trashed`, or `failed to update alert_v2`). Install `databricks-sdk` and run again, or delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true` (the id is in the error), then run `fluid apply`, which recreates it. A saved plan made before the alert was trashed meets the trashed alert at apply and says to run the apply again.
- **A private release counts a foreign key per key only where a history follows it.** The per-key counts of a key into a table published whole belong to the profile without `--privacy-unit`; a plain per-key count in a private release needs a change to which public tables it writes.
- **The complements of a grouped statistic follow the complement rule, not an interval audit of the whole table.** A reader who holds a declared range and the published bins can still narrow the sum of the groups withheld together. The tests audit each of their worlds with the profile's integer-program audit.
- **On a case-insensitive disk, two environment names that differ only in case share one local OpenTofu state.** `--env Dev` and `--env dev` name one folder under `.fluid/iac/` on macOS and Windows, so their local state is one; S3 and GCS state keys keep them apart. Give environments names that differ in more than case.
- **`fluxsim init` of flux-sim-engine 0.16.0 refuses a 0.7.7 contract with fields its bundled schema does not have.** A consumer that states `audience` or `clearance`, a `scale`, `shift` or `permute` masking rule, `contributorKey` or `sensitiveSums` fails its 0.7.7 schema with `FLX-3105`, so a profile cannot go to the engine together with such a contract. The engine reads a profile of every tier and does not read its `confidentiality` block.

### What changed

- **State is kept per environment when you pass `--env`.** One contract applied with `--env dev` and `--env prod` kept one OpenTofu state, so the second apply planned against the first one's resources: it updated the first one's job in place and removed what its own module did not declare. A run that names an environment (`--env`, else the bundle's, else the one the `plan.json` being applied was made for) now has its own working directory (`.fluid/iac/<provider>/<id>/<env>/`) and its own default remote key (`fluid/<id>/<provider>/<env>/terraform.tfstate`, the GCS prefix the same). That includes a bucket-only `--state-backend` on a contract without a `packaging` block, where an id outside the identifier grammar is refused (`apply_state_backend_invalid`). A run without `--env` and a key or prefix you name in `--state-backend` are unchanged. A bundle or a plan that cannot be read for its environment is refused (`apply_state_env_unreadable`), and an environment name is held to the grammar `fluid publish --env` enforces and may not be `default`, `tfplan`, `main.tf.json`, `fluid-drift.tfplan`, `s3-endpoint.json` or start with `terraform.` (`apply_state_env_invalid`). `fluid diff` and `fluid verify --state-drift` read the environment's state and say where it is when they find none, and the run journal lists an environment's state too. See [One state per environment](./concepts/state.md#one-state-per-environment).
- **A local Iceberg expose is published to an Iceberg REST catalogue.** `fluid apply` lands the rows as a Parquet file and replaces the table's rows with it, with one snapshot per run. `fluid verify` and `fluid test` read the landed file and fail when the last publish failed or sent another file. See [Iceberg through a REST catalogue](./providers/local.md#iceberg-through-a-rest-catalogue).
- **`fluid profile --tier full|coarse|distorted` writes a `confidentiality` block (profile format 1-7-0)** and an inside-only review file, and a profile request of format 1-5-0 can ask for a tier, limits and transforms. A coarse profile holds sensitive columns to at most 5 bins and 10 levels and names what it leaves out under Not measured, with a reason. A distorted profile measures records that the contract's `scale`, `shift` and `permute` rules moved. See [Release tiers](./cli/profile.md#release-tiers-tier).
- **A table that declares `policy.privacy.contributorKey` is profiled by contributor, and `sensitiveSums: perturb` releases a sum that one or two contributors make up.** A statistic checked by contributor names `<rule>-by-contributor` in its `disclosure` field. See [A table with a contributor key](./cli/profile.md#a-table-with-a-contributor-key).
- **A consumer can state its audience and clearance (0.7.7 preview).** `fluid profile --consumer` and `fluid mcp output-port serve --consumer` refuse an expose above the consumer's clearance, before any record is read or anything is served. `--consumer` is the operator's statement of who is served, and `fluid validate` names consumers that no tier can serve. See [Serving a consumer](./cli/profile.md#serving-a-consumer-consumer) and [Consumer checks](./cli/validate.md#consumer-checks-0-7-7).
- **`fluid apply` on the local provider checks the masked columns of every expose it writes,** and `fluid validate` notes, and `fluid plan` prints, masking that an AWS, GCP or Snowflake expose declares and nothing applies. See [Masked columns the local apply writes](./providers/local.md#masked-columns-the-local-apply-writes) and [Masking that nothing applies](./cli/validate.md#masking-that-nothing-applies).
- **`fluid mask` writes `"kind": "derived_when"`** for a column recomputed only where a `when` holds, and a profile that cannot write reports `profile_write_failed`. A `scale`, `shift` or `permute` secret that is unset, empty, too short or not valid UTF-8 text gets one refusal text.
- **`--require-locked-days N` and `object-lock:N` set a minimum for how long a release's Object Lock holds,** and a receipt can name who acted (`--actor-kind`, `--actor-id`). See [How long the lock must hold](./cli/ship.md#how-long-the-lock-must-hold) and [Who acted](./cli/runs.md#who-acted).
- **A bound rule that cannot be read as a bound is "not executed"** at its own severity, in `fluid test`, `fluid validate`, the SodaCL and dbt exports and the Databricks checks. See [Rules that are not executed](./cli/test.md#rules-that-are-not-executed).
- **A bundle, and so `fluid ship`, is validated with every check the contract file gets,** and `fluid plan` and `fluid apply` of a bundle run a legacy `build:`. A dbt project with two model-level rules it cannot test compiles again. See [Validating a bundle](./cli/validate.md#validating-a-bundle-tgz).
- **A path a contract declares is checked as the file system resolves it,** and so are the paths that `fluid scaffold-ide`, `fluid scaffold-composer`, `fluid generate dbt-tests`, `fluid validate-artifacts`, the local `copy` action and `fluid verify` build or read under a folder. A file that contract SQL names inside a granted folder is checked with every link followed, whether or not the file exists yet. The refusal names the string and the allowed folders, and reads the same whether or not a link's target exists. See [Declared locations stay inside the allowed directories](./advanced/duckdb-sandbox.md#declared-locations-stay-inside-the-allowed-directories).
- **The password of a URL is masked in the reports of more commands,** and a YAML parse error quotes the line with a credential masked, or only the line and column. `fluid mcp output-port serve` masks a URL password or a credential in every refusal it prints. See [Reports and files](./advanced/production-troubleshooting.md#reports-and-files).
- **A schema version forge bundles is always validated against the bundled copy.** The lookup order is the bundled schemas, then the cache, then a fetch.
- **DuckDB 2.x is not supported yet,** and the `local` and `profile` extras name `pytz`. A refused local Iceberg binding says what the publish lacks, and `fluid verify` names the table of a local Iceberg expose as `namespace.table`.
- **A publish whose read-back fails says what it wrote.** An object counts as soon as S3 takes it, so a first object that came back without a lock no longer reads "nothing was written", and when `release.json` is up the refusal says a reader can take the release as published.
- **A full-refresh local landing removes a stale temp file left by an interrupted run,** once it is a day old.
- **A row filter nested too deeply says so with sqlglot 30.39.** That release reports the parser's recursion limit as a parse error, so a `policy.authz.rowFilters` value too deep to check was still refused, but as one that does not parse, with the wrong hint.

## Changes in 0.48.0

`0.48.0` makes `fluid test` run every rule a contract declares, completes managed Flink (mixed contracts, column rules with a dead letter topic, a session target), supports DuckDB 2.x again and narrows what contract SQL and an object store may do, lets a Docker or Kubernetes task run each scheduled apply, and lets `fluid verify --strict` pass a masked file whose landing left a run record. It also adds an interval and a verdict to `fluid privacy-audit`, keeps OpenTofu's data directory and local state out of the folder you typed a command in, and refuses a destination that `fluid schedule-sync` would have read as another place. Read these notes first, since each can change what a pipeline, a saved plan, a script that reads a report or a profile run on `0.47.0` sees. The steps after them say what to do, and the known issues name what is left.

### Upgrade notes

- **A product whose `quality[]` rules fail, or cannot run, now turns `fluid test` red.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) At `error` severity it exits `1` where it read green. Rewrite a rule that uses a function outside the built-in list, or one written for another engine's dialect, or lower its severity. See [Rules from `contract.quality[]` and `contract.invariants[]`](./cli/test.md#rules-from-contract-quality-and-contract-invariants).
- **An AWS product with error-severity rules now fails `fluid test`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) It fails until the rules are checked elsewhere or their severity is lowered.
- **A violated invariant now fails `fluid test` at its severity.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))
- **An expression that used `~` or `SIMILAR TO`, a cast to a quoted or unusual type, or a file outside the contract's directory now reads "not executed" at its severity.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) It stays so until it is rewritten. Write `regexp_matches(...)`, `REGEXP_CONTAINS(...)` or `RLIKE` in place of `~` or `SIMILAR TO`.
- **`fluid validate --strict` now fails for a Snowflake, AWS or other contract with an error-severity `quality[]` rule, and for a reference `fluid test` cannot resolve in the workspace.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) See [Validation notes](./cli/validate.md#validation-notes).
- **A reference that read "not executed" only because of a stream face now runs.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Unity Catalog foreign keys still find the parent by the product's id, so the three-part form is not read there. See [Reference rules on the local provider](./cli/test.md#reference-rules-on-the-local-provider).
- **Five AWS example contracts now declare their `quality[]` rules at `warning` severity instead of `error`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The files are `examples/aws-glue-data-lake/contract-database.fluid.yaml` (2 rules), `examples/aws-glue-data-lake/contract-iceberg.fluid.yaml` (1), `examples/aws-iceberg-lakehouse/contract.fluid.yaml` (2), `examples/aws-medallion-lake/contract.fluid.yaml` (1) and `examples/aws-s3-glue-athena/contract.fluid.yaml` (1). `fluid test` on AWS does not run these rules, and `fluid validate --strict` stops on an error-severity rule that can never run on its platform. At `warning` severity the examples validate, with a note per rule saying where `fluid test` runs it. A copy of one of these examples keeps the old severity unless you change it. If you copied one, set the severity of its `quality[]` rules to `warning`, or check the rules elsewhere.
- **SQL that used `COPY` or `ATTACH` now gets a refusal that names the fix.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Read files with `read_csv` or `read_parquet` in a `SELECT`, or `INSERT INTO t SELECT * FROM read_csv(...)`, and declare an extra output as another expose. See [Statements contract SQL may run](./advanced/duckdb-sandbox.md#statements-contract-sql-may-run).
- **A project with a link of the refused kind inside its contract folder, its workspace or a granted input folder now fails with `DuckDBSandboxError`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A relative link to a shallower sibling, such as a package workspace's `node_modules/b -> ../../b`, is one; it used to draw the `local_runtime_not_granted` warning when it sat in `runtime`. Remove the link, replace it with a copy of what it leads to, or run the contract from a narrower folder. Links a tool makes have their own way round: keep `node_modules` outside the folder (for pnpm, `--node-linker=hoisted`), keep a dbt local package inside the project and at least as many folders down as `dbt_packages/<name>` (`local: packages/<name>`), build Bazel with `--symlink_prefix=/` (or that line in `.bazelrc`), build with Nix using `--no-link` or `-o` with a path outside the folder, and for an OpenTofu or Terraform stack of your own set `TF_DATA_DIR` to a folder outside the project, or delete its `.terraform` folder and run init again, when a shared plugin cache or an unpacked local mirror made it hold links (forge's own runs keep that data outside the project, and remove the old `.fluid/iac/**/.terraform` after their next `init`). See [Links inside an allowed folder](./advanced/duckdb-sandbox.md#links-inside-an-allowed-folder).
- **A contract path that goes up from a folder link is refused.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Declare the place the link leads to (`data/b.csv`).
- **`CREATE SECRET` and `DROP SECRET` in a build's SQL are refused.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The credentials and the endpoint of an object store come from the environment's AWS settings (the credential chain and `AWS_ENDPOINT_URL_S3`), set by the operator, in place of a secret created in SQL.
- **SQL in a contract that names an object-store URL with a query string or a fragment is refused by name.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Write the URL as `scheme://bucket/key` and set the endpoint, region or addressing style in the binding, in the credential secret, or in `AWS_ENDPOINT_URL[_S3]` and `AWS_REGION`.
- **A contract-declared custom S3 endpoint is addressed by path.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) `url_style: path` is set for you when the contract gives none. With `url_style: vhost` DuckDB connects to `<bucket>.<endpoint>`, a host the check cannot see, so vhost is refused unless the endpoint is an AWS host (`*.amazonaws.com`, `*.amazonaws.com.cn`). A store that accepts only virtual-host addressing cannot be read through a contract-declared endpoint for now: use path style where the store supports it. `url_style` is read in any letter case and passed to DuckDB in lower case.
- **On DuckDB 1.5.x, a glob you write yourself in SQL or in a declared S3 location is refused: name the objects one by one.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) On DuckDB 2.x (Python 3.11 or newer) a glob reads as before; Python 3.10 stays on 1.5.x. A prefix forge reads itself, an upstream bound in `consumes[]` or a partitioned table, is listed by forge and reads on both. An exact `s3://bucket/key` reads as before on both.
- **Set `FLUID_OBJECT_STORE_ALLOWLIST` on any machine that runs contracts you did not write.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A warning on stderr that you did not see before is this: with the list unset, the first object store a run opens prints one warning saying so. See [Object stores](./advanced/duckdb-sandbox.md#object-stores).
- **DuckDB 2.x is supported again, which reverses the 0.47.0 pin below 2.0.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Forge and a package that needs DuckDB 2.x can share one environment again. A database file written on 2.x by default storage settings does not open on 1.5; forge's own sandbox keeps writing the 1.5 format.
- **S3 credentials are resolved once, when the connection opens.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A build that runs past the lifetime of a session token reads with an expired one and fails as it does with a token set by hand; there is no refresh and no flag for one. A host that gets its credentials from a profile or a role needs botocore: `pip install 'data-product-forge[local]'` or `[aws]`.
- **A local OpenTofu state left under the folder a command was typed in stops the run.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A state an earlier run left under the folder the command was typed in is not planned past: the run stops with `apply_state_in_start_folder`, which names both folders and the `mv` that moves it. `fluid apply plan.json` refuses a state left in the start folder the same way. See [Where paths resolve](./providers/local.md#where-paths-resolve).
- **`fluid apply` of a contract outside the working directory keeps `.fluid/` state, cursors and `runtime/` beside the contract, not in the folder you ran from.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A `--report`, `--bundle`, `--state-file` or `FLUID_SECRETS_FILE` you type is still relative to where you typed it, and your own `.env` is still the one read.
- **A workdir an older release initialised keeps its recorded backend and workspace choice.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Forge copies those two files (the S3 state settings and the workspace choice) into the new directory before the first `init`, so the first run decides as the last one would have. After that `init` succeeds, forge removes the old `.fluid/iac/**/.terraform` (its provider links are not followed) and logs `tofu_old_data_dir_removed`; nothing needs deleting by hand. A `.terraform` in a folder you named yourself (for example `fluid generate iac --out`) is left as it is.
- **`TF_DATA_DIR`, `TF_PLUGIN_CACHE_DIR`, `TF_LOG_PATH` and `TF_WORKSPACE` come from the shell or CI, not from a project `.env`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Export the variable there; one you export reaches tofu as before. See [What a project's `.env` may set](./advanced/project-dotenv-trust.md).
- **A contract that only worked by luck, because its dependency cycle happened to run in a good order, now gets a typed refusal.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A plan file made before the upgrade still applies, because it holds the contract's actions, not the local planner's.
- **A managed Flink contract that compiles a column rule needs a rebuilt runtime image.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) The operator runner reads a new `inserts` line of `job.properties`. Rebuild the runtime image (`docker build examples/flink-iceberg/runtime`, or your own build of `ForgeSqlRunner`) and pin its new digest before applying a contract that compiles a rule; a runner from before this change stops at the first INSERT, which it does not read as setup. Such a build's digest names `flink-iceberg-v3` (operator) or `flink-session-v2` (session), so it rolls once. See [Column rules and the dead letter](./advanced/managed-flink-iceberg.md#column-rules-and-the-dead-letter).
- **A managed Flink configuration error has new wording.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) Scripts that matched the old `invalid configuration (required)` text must match the new wording.
- **`properties.sql` of a managed Flink build with an event time column finer than milliseconds sees one extra source column, `__rowtime`.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272))
- **A managed Flink contract that mixes managed and batch builds needs no change.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) A contract you had to split into two can be joined. See [Mixed contracts](./advanced/managed-flink-iceberg.md#mixed-contracts).
- **A managed Flink contract that compiled before compiles to the same bytes.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272))
- **The Spark runner shares the streaming type mapping, so it now accepts a widened array element or map value, and a timestamp mismatch there carries a hint worded for managed Flink.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) A `properties.mapping` that reads an `array<int>` stream column into an `array<long>` output column, or a map value into a wider value type (finer timestamps inside either), compiles as one `CAST` of the whole column, for example ``CAST(`src`.`scores` AS ARRAY<BIGINT>)``; narrowing and a new `NOT NULL` stay refused. A `timestamp` stream column read into a `timestamp_ltz` output column (or the reverse), at any depth, is still refused, and the refusal now ends with a hint that names Flink's session time zone and the two fixes: declare the stream column as `timestamp`, or the output column as `timestamp_ltz`.
- **The distortion secret comes from the shell, CI, the secrets file or the keyring, not from a project `.env`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Move the secret from `.env` to the shell, CI, the secrets file named by `FLUID_SECRETS_FILE`, or a `distortion.` keyring entry (`secretKeyring`); the value is the same, so output does not change. See [The secret](./concepts/masking-distortions.md#the-secret).
- **Rebuild once with this release so the run record carries the digest of a masked file.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Then `--warn-only` or `VERIFY_STRICT=false` is no longer needed for these rules.
- **`fluid verify --strict` counts a masking run record only if this machine wrote it.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Rebuild once on the machine that runs `verify`, so the record carries the check; a record kept from an earlier build is not used. When the build and `verify` run in separate jobs, containers or pods, both need the same persisted `FLUID_USER_HOME`, or the check never holds. The generated GitHub, GitLab and Tekton pipelines run their stages in one job and are not affected. See [Checking with verify](./concepts/masking-distortions.md#checking-with-verify).
- **`fluid privacy-audit` exits 3 when no check failed but a verdict is `inconclusive`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A run that passed on the stated value alone, while its interval straddles the threshold, used to exit 0 and now exits 3; exit 2 (a failed check) and 1 (refused) are unchanged. More synthetic rows narrow every interval, and a larger holdout the distance checks. A threshold set below what an interval of the table's size can reach (an exact-match threshold of 0, say) can no longer be met: its verdict is `inconclusive` and the run exits 3; set the threshold the policy means. See [Intervals and verdicts](./cli/privacy-audit.md#intervals-and-verdicts).
- **A contract whose `privacy.unit` sets a `key` now has `fluid privacy-audit` count its exact match over entities grouped by that key, even without `--related`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) An audit of another expose stays by row; a run with no `--related` and no `unit.key` is unchanged. See [Related tables](./cli/privacy-audit.md#related-tables).

Each of the other changes of this release carries an upgrade note in forge-cli's changelog, or says that nothing changes unless you opt in. They are listed here with the pages that describe them.

- **`fluid generate schedule` can run each task in a pinned container or pod.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) `--task-kind container|kubernetes` and `--task-image <name>@sha256:<digest>` (a tag alone is refused) run each scheduled `fluid apply` in a DockerOperator or a KubernetesPodOperator, with `--task-project-dir`, `--task-env`, `--task-namespace`, `--task-secret`, `--task-service-account`, `--task-run-as-user` and `--task-verify-release`. The default `bash` task is unchanged byte for byte. A container or pod task passes only the variable names given with `--task-env`, so name each one the apply needs, `FLUID_STATE_BACKEND`, cloud credentials and `FLUID_OBJECT_STORE_ALLOWLIST` included. The task kinds need Airflow 2.9 or later and the docker or cncf-kubernetes provider package where Airflow parses and runs the file. See [Running each build in a container or a pod](./cli/generate.md#running-each-build-in-a-container-or-a-pod) and [Airflow](./advanced/airflow.md#running-each-build-in-a-container-or-a-pod).
- **`fluid schedule-sync` creates a missing local folder, says why a push failed, and refuses a destination that reads as another place.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A `file://` destination or a bare path is created first, parents included (nothing under `--dry-run` or `--check-only`). A failed subprocess prints its exit code and the last 8 lines of its output, masked. An `ssh://` folder that is missing is retried once with `--mkpath` when the local rsync is GNU 3.2.3 or later. A destination written like rsync's `host:/path` (`schedule_sync_destination_remote_without_scheme`), a `file://` destination that names a host (`schedule_sync_destination_file_host`), a password in an `ssh://` or `scp://` destination (`schedule_sync_destination_embedded_credentials`) and a port in one are refused with exit 2. Write `ssh://user@host/path`, use ssh keys or the agent, and set `Port` for the host in `~/.ssh/config`. See [Destinations](./cli/schedule-sync.md#destinations).
- **`fluid test` runs every `contract.quality[]` expression and judges `contract.invariants[]`, and a rule's error never prints the engine's own text.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) See [Rules from `contract.quality[]` and `contract.invariants[]`](./cli/test.md#rules-from-contract-quality-and-contract-invariants). `fluid test --engine soda` lists every `quality[]` expression and every invariant as not checked and exits non-zero.
- **A column's `labels.references` can name the expose: `<product id>.<expose id>.<column>`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A topic or a warehouse table added beside a table no longer switches off every consumer's reference check. See [Reference rules on the local provider](./cli/test.md#reference-rules-on-the-local-provider).
- **`data_rules.judge_rules` takes `table_of` and `skip_on_error`, and refuses a connection that lacks `cursor()` with a `TypeError`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Without the keywords it behaves as before. See [Rules about valid data](./concepts/data-rules.md).
- **`fluid verify --strict` passes a masked file whose landing left a run record for it.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) This closes the 0.47.0 known issue of the same name. The verify report gives a vouched rule `status: pass` and an `evidence` object. See [Masking rules that cannot be checked](./cli/verify.md#masking-rules-that-cannot-be-checked).
- **`fluid verify` scopes its object-store credential to the object's own prefix and refuses a bucket that `FLUID_OBJECT_STORE_ALLOWLIST` does not list.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A link-local or cloud-metadata address is refused even when listed. See [Object stores](./advanced/duckdb-sandbox.md#object-stores).
- **A scheme the runner cannot write is refused, and `S3://` is read like `s3://`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) An upper-case `S3://` location lands in the object store instead of a folder named `S3:`, and `ftp://` is refused with the fix. See [Local provider](./providers/local.md).
- **Contract SQL for the local engine that holds a Unicode space or an invisible format character used as white space is refused** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) when DuckDB reads the statement differently the second time. In a string, a quoted name or a comment these characters are fine. A build's SQL, and the MCP output port's free-form query, also cannot call `current_setting`, `duckdb_settings()`, `pg_settings` or `load_aws_credentials()`, or open a query with `SHOW`. See [Statements contract SQL may run](./advanced/duckdb-sandbox.md#statements-contract-sql-may-run).
- **S3 credentials are held in a DuckDB secret, and a project `.env` cannot set more names.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The `aws` extension is no longer loaded on a connection that runs contract SQL, `botocore` joins the `local` extra, `AWS_PROFILE` names the profile (with only `AWS_DEFAULT_PROFILE` set, that one names it), and a project `.env` can no longer set `AWS_DATA_PATH`, `AWS_CSM_*`, `AWS_CREDENTIAL_FILE`, `AWS_LOGIN_CACHE_DIRECTORY` or any `DUCKDB_S3_*` name. `connection.s3.endpoint` must be a plain host, the region a region name and an Azure `account_name` a storage account name, and an `http(s)` location is read as written when its host is checked. See [Object stores](./advanced/duckdb-sandbox.md#object-stores) and [What a project's `.env` may set](./advanced/project-dotenv-trust.md).
- **forge keeps OpenTofu's data directory outside the project.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) When `TF_DATA_DIR` is not set, every `tofu` that forge runs gets `<user cache>/fluid/tofu-data/<short sha256 of the workdir's real path>`, so a shared plugin cache leaves no directory links under `.fluid/iac/**/.terraform`. A `tofu` command that forge prints for you to run by hand names the directory. If a run at the same path against another backend stops with "Backend configuration changed", the message names the folder: delete it for a clean `init`. See [Environment variables](./advanced/environment-variables.md).
- **`fluid apply` on a contract in another folder keeps the meaning of more of what you typed.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A relative `TF_PLUGIN_CACHE_DIR`, `KUBECONFIG`, `CLOUDSDK_CONFIG`, `DOCKER_CONFIG`, `SSL_CERT_DIR`, `CURL_CA_BUNDLE`, `AWS_CA_BUNDLE`, `PGPASSFILE`, `PGSERVICEFILE` or `AZURE_CONFIG_DIR`, and the relative and empty entries of `PATH`, `PYTHONPATH` and `CLASSPATH`, mean the folder you started in. A relative `TF_DATA_DIR` is not changed. A contract below the working directory keeps it as the project root. See [Where paths resolve](./providers/local.md#where-paths-resolve).
- **A local apply reports a refused action with its `why`, its `fix` and its code.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The error text of a failed action used to be the first line only.
- **An expose named like an input table of a build no longer makes the plan cycle.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Its action has its own id (`<expose>__expose`), so plans for the copy carry a new action id (`fluid diff` still reports the expose by its own id). A dependency cycle left in a plan is refused with a named error, and so is a contract whose own names would take the new id.
- **A short credential value no longer blanks ordinary words in what a command prints or writes for you.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Text a command prints, or writes to the file you asked for with `--out` or `--report`, masks a registered credential value only at 6 characters or more, as the console already did; a longer value is masked everywhere. A contract's `{{ env.NAME }}` does not render a `FLUID_DISTORTION_*` or `FLUID_PII_*` variable. The copies of the stage and verify reports that a release or a receipt keeps are masked at any length, so they can differ from the files under `runtime/`. What forge keeps on its own (run records, receipts, the validation history, log records) still masks a value at any length. A credential variable that holds a value under 6 characters draws one warning per process that names the variable (never the value); use a longer credential for anything but a local emulator.
- **The validation history joins on a key that does not depend on what was registered.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Records carry `contract_key` and `resource_key` (an HMAC-SHA256 under a random owner-only key kept in `validation-history.key` beside the history), so `detect_drift` reports drift across a change of a short credential value instead of "Insufficient historical data".
- **A dbt-duckdb database path is no longer refused for holding a common word that is also a credential's value.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) `postgres_mirror.duckdb` no longer fails with `POSTGRES_PASSWORD=postgres` set. A literal path that equals the value of a variable such as `X_PAT` is still refused; rename the file.
- **The quickstart passes `fluid verify --strict` as generated.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Its `high_value_customers` expose declares the four columns the stage that fills it already wrote.
- **An ODCS export followed by an import gives a contract that states no version none.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) An ODCS export of such a contract carries one more `fluidExtras` key, `defaultedVersion`. See [`fluid odcs`](./cli/odcs.md).
- **`fluid privacy-audit` states an interval and a verdict beside each figure, and `--related ROLE:EXPOSE=LOCATION` joins the privacy unit across the tables the contract links.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The exact match then counts entities, not rows, and the join columns are not compared, so a run that passed on them may now fail. See [`fluid privacy-audit`](./cli/privacy-audit.md).
- **`fluid profile` refuses an older flux-stats before it reads a record, and a column type whose scale no database holds.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A flux-stats below 0.16 stops with `profile_statistics_unavailable`, the installed version, the floor and `pip install -U 'data-product-forge[profile]'`; a scale above the precision or above 76 stops with `profile_column_scale_refused`. This closes the 0.47.0 known issue about an older flux-stats. See [`fluid profile`](./cli/profile.md).
- **`fluid profile --consumer` and `fluid mcp output-port serve --consumer` refuse a 0.7.6 contract that sets `audience` or `clearance`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Set the contract's `fluidVersion` to 0.7.7 to keep serving a consumer with a clearance. A consumer that states neither field is served as before.
- **A scaled column with no figure to compare is no longer banded `under2` in `fluid profile --tier distorted`.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) It takes the band of the largest distance in its family, or `5andOver` when no column of the family has a figure. The review file marks these entries with `columnDistanceFrom`.
- **AIM clique selection in `fluid profile --privacy-unit` no longer stops on a model fit with a non-finite number, and a release that chooses no clique says so.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) `--rho`, the selection share, the budget of every measurement and every noise scale are unchanged. A release with no clique prints a `WARNING` naming `--clique-method mst`, and a failed selection names the method and the way out.
- **A scaled copy declared `FLOAT(p)` is classed by the width the engine stores.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A `FLOAT` copy and a `FLOAT(53)` copy of one fact are refused as two types, and `FLOAT(53)` and `DOUBLE` are one.
- **The sqlglot floor is 30.23, not 30.1.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) An install that held an older sqlglot failed every consumer-query profile with an `AttributeError`.
- **The OpenTofu module writer escapes a template in a mapping key as it does in a value.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A normal key is written byte for byte as before, so no module, digest or saved plan changes.
- **`fluid test` judges numeric invariants on BigQuery.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The exact-number cast no longer carries a type parameter, which BigQuery refuses.
- **The workflows behind the required checks also run on `merge_group` events.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) This concerns forge-cli's own repository only.
- **Managed Flink: column rules, a session target, mixed contracts, wider event time and array or map widening.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) A contract with an `accessPolicy` no longer stops the build outright (a grant that covers the managed output is refused), `parameters.flink.management: session` targets a Flink SQL Gateway listed in `FLUID_FLINK_GATEWAY_ALLOWLIST`, a dead letter topic is listed in `FLUID_FLINK_TARGET_ALLOWLIST`, and a session build's run record decides a restore only if this machine wrote it. A build that compiles no rule keeps its bytes and its digest. See [Managed Flink to Iceberg](./advanced/managed-flink-iceberg.md).

### Steps to take

#### If you gate on `fluid test`

1. **Run `fluid test` on every product and read the quality row.** A rule that every row fails now fails the run, and a rule that cannot run reads "not executed" at its severity. Rewrite a rule that uses a function outside the built-in list, replace `~` and `SIMILAR TO` with `regexp_matches(...)`, `REGEXP_CONTAINS(...)` or `RLIKE`, or lower its severity.
2. **Set the severity of a `quality[]` rule on AWS to `warning`, or check it elsewhere.** Run `fluid validate --strict` after, since it stops on an error-severity rule that can never run on its platform.

#### If a project keeps links, runs from another folder or uses OpenTofu

3. **Remove or replace a link that leads outside the allowed folders or higher up than itself.** `DuckDBSandboxError` names the link and the fix.
4. **Move a local OpenTofu state left under the folder you typed a command in.** `apply_state_in_start_folder` prints the `mv`.
5. **Export `TF_DATA_DIR`, `TF_PLUGIN_CACHE_DIR`, `TF_LOG_PATH` and `TF_WORKSPACE` in the shell or CI,** not in a project `.env`.

#### If a build reads or writes an object store

6. **Set `FLUID_OBJECT_STORE_ALLOWLIST` in the operator's environment** on a machine that runs contracts you did not write.
7. **Write each S3 URL as `scheme://bucket/key`,** and name the objects one by one on DuckDB 1.5.x. Install `data-product-forge[local]` where credentials come from a profile or a role.
8. **Remove `CREATE SECRET`, `COPY` and `ATTACH` from a build's SQL.** Read files with `read_csv` or `read_parquet` in a `SELECT`.

#### If you mask with `scale`, `shift` or `permute`

9. **Move the distortion secret out of a project `.env`** to the shell, CI, `FLUID_SECRETS_FILE` or a `distortion.` keyring entry.
10. **Rebuild once on the machine that runs `fluid verify`,** then drop `--warn-only` or `VERIFY_STRICT=false` for these rules. Persist one `FLUID_USER_HOME` when the build and `verify` run in separate jobs.

#### If you run `fluid privacy-audit`

11. **Treat exit 3 as a result.** A passed figure whose interval straddles its threshold exits 3. Give the run more synthetic rows, or set the threshold the policy means.

#### If you generate a schedule or use `fluid schedule-sync`

12. **Pass every variable a container or pod task needs with `--task-env`,** and name the image by digest.
13. **Write a destination as `ssh://user@host/path`,** with keys or the agent, a port set in `~/.ssh/config`, and no password in it.

#### If you apply a managed Flink contract that compiles a column rule

14. **Rebuild the runtime image and pin its new digest** before you apply. The job rolls once.
15. **Match the new wording of a configuration error** in any script that read the old text.

#### If DuckDB 2.x is installed

16. **Keep it.** `duckdb>=1.5.0,<3` is the range, and Python 3.10 stays on 1.5.x.

### Known issues

- **`fluid verify --strict` passes a `scale`, `shift` or `permute` rule only where a run record that this machine wrote vouches for the file.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) A DuckDB run that landed a local file with `full_refresh` records its SHA-256 and size and signs the record with this machine's key. The gate counts the rule as applied when that record names the expose, lists the rule's column with its strategy and holds the file's current digest. A missing record, one that another machine or an earlier release wrote or that was edited or copied in, a file changed after landing, an unmasked copy, an append run's record, and a table that is not a local file (an object store, BigQuery, Athena) still fail `--strict` and `--fail-on-warning`, in `fluid ship` stage 9 and in a generated pipeline too. The record names a rule's strategy and column, not its parameters or its secret, so a file landed under other settings of the same rule is not told apart. For the cases that fail, `--warn-only` on a direct call or `VERIFY_STRICT=false` in a pipeline get past the gate; each also relaxes drift and freshness.
- **A withheld history of a foreign key still tells that a row is null or outside the published keys.** A key a history follows reads a value that is none of the referenced table's keys as a NULL, and a key that holds a NULL has both members of its history withheld whole, so a withheld status there shows that at least one row was null or outside the keys: one bit, which the profile's per-key counts no longer give. A later release removes it.
- **An owner alert in the workspace trash is dropped from the state only where forge can read it.** Without `databricks-sdk`, or when the read fails, `fluid apply` and `fluid plan --tofu` leave the alert in the state with a note, and `fluid apply` then fails as in 0.44.0 (`failed to delete alert_v2`: `Alert <id> is already trashed`, or `failed to update alert_v2`). Install `databricks-sdk` and run again, or delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true` (the id is in the error), then run `fluid apply`, which recreates it. A saved plan made before the alert was trashed meets the trashed alert at apply and says to run the apply again.
- **A private release counts a foreign key per key only where a history follows it.** The per-key counts of a key into a table published whole belong to the profile without `--privacy-unit`; a plain per-key count in a private release needs a change to which public tables it writes.
- **The complements of a grouped statistic follow the complement rule, not an interval audit of the whole table.** A reader who holds a declared range and the published bins can still narrow the sum of the groups withheld together. The tests audit each of their worlds with the profile's integer-program audit.
- **On a case-insensitive disk, two environment names that differ only in case share one local OpenTofu state.** `--env Dev` and `--env dev` name one folder under `.fluid/iac/` on macOS and Windows, so their local state is one; S3 and GCS state keys keep them apart. Give environments names that differ in more than case.
- **`fluxsim init` of flux-sim-engine 0.16.0 refuses a 0.7.7 contract with fields its bundled schema does not have.** A consumer that states `audience` or `clearance`, a `scale`, `shift` or `permute` masking rule, `contributorKey` or `sensitiveSums` fails its 0.7.7 schema with `FLX-3105`, so a profile cannot go to the engine together with such a contract. The engine reads a profile of every tier and does not read its `confidentiality` block.
- **The object-store allow list is not read by every route.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) `FLUID_OBJECT_STORE_ALLOWLIST` is read by the DuckDB landing (source and destination), the embedded-SQL build and `fluid verify`. Spark, dbt, Kafka Connect, the local Iceberg publish, the Athena verify route and OpenTofu cloud applies do not read it yet.
- **`fluid ship` cannot set a container or pod task for the schedule it writes.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) Stage 3 runs `generate artifacts` and passes none of the `--task-*` flags (`--task-kind`, `--task-image`, `--task-env`), so a schedule it emits uses the default `bash` task. To get a container or pod task, run `fluid generate schedule` with those flags as a separate step.
- **A pod task has no working-directory setting.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) The pod starts in the image's own `WORKDIR`, so that folder must be the project folder (`--task-project-dir`, default `/workspace`). A Docker task sets its working directory itself.
- **A managed Flink session job that ended on its own is started again without restored state.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) When the job of an unchanged plan has failed, finished or been cancelled, `fluid apply` submits it as a new job with no savepoint, unless a run record that this machine wrote still names an upgrade savepoint. It warns first only where this machine holds no run record of the build that it wrote, or where the newest one is older than the latest it signed. Look at why the job ended before you apply again.
- **A grant that covers a managed Flink output is refused, and so is a `policy`.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) No grant API of an Iceberg REST catalog is called from here, so the refusal names the principal and the expose; scope the grant to the batch exposes, or grant through a catalog that has one with `fluid policy apply`. A `policy` (privacy, masking, row filters, column restrictions, classification) is still refused by key.
- **On Windows, the folder that holds the key for run records is not checked for who can reach it.** ([forge-cli #1272](https://github.com/Agenticstiger/forge-cli/pull/1272)) On Linux and macOS forge refuses a key folder or key file that is a link, belongs to another account or can be reached by group or others. On Windows only the link and file-kind checks apply, so keep the `trust` folder under `~/.fluid` (or under `FLUID_USER_HOME`) closed to other local accounts.
- **A declared `decimal(p,s)` is reported as a `type_mismatch` error against a CSV column or a BigQuery `NUMERIC` or `BIGNUMERIC` column.** ([forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275)) `fluid test` compares the type names, and `decimal(12,2)` equals neither `DOUBLE` (what DuckDB reads from a CSV file) nor `NUMERIC` or `BIGNUMERIC`. Each such column is listed in `issues[]` with its expected and actual type, `is_valid` is false and `fluid test` exits 1 on correct data. The next release addresses it.

### What changed

- **`fluid test` runs `contract.quality[]` and `contract.invariants[]`, with a column reference that can name the expose.** See [Rules from `contract.quality[]` and `contract.invariants[]`](./cli/test.md#rules-from-contract-quality-and-contract-invariants).
- **The DuckDB sandbox checks links, allows a closed list of statements, resolves S3 credentials into a secret and reads the operator's bucket list.** DuckDB 1.5.x and 2.x are both supported. See the [DuckDB sandbox](./advanced/duckdb-sandbox.md).
- **Managed Flink takes mixed contracts, column rules with a dead letter topic and a session target.** See [Managed Flink to Iceberg](./advanced/managed-flink-iceberg.md).
- **A scheduled task can run in a container or a pod, and `fluid schedule-sync` says why a push failed.** See [Airflow](./advanced/airflow.md#running-each-build-in-a-container-or-a-pod) and [`fluid schedule-sync`](./cli/schedule-sync.md#destinations).
- **`fluid verify --strict` passes a masked file that a run record vouches for.** See [`fluid verify`](./cli/verify.md#masking-rules-that-cannot-be-checked).
- **`fluid privacy-audit` states an interval and a verdict and joins the privacy unit across related tables.** See [`fluid privacy-audit`](./cli/privacy-audit.md).
- **OpenTofu keeps its data directory outside the project, and a local apply keeps its state beside the contract.** See [Environment variables](./advanced/environment-variables.md) and [Local provider](./providers/local.md#where-paths-resolve).
- **Printed text masks a short credential value only at 6 characters or more.** See [Production troubleshooting](./advanced/production-troubleshooting.md).

## Changes in 0.60.0

### What you gain

- `fluid contract upgrade` [moves a contract](./cli/contract.md#fluid-contract-upgrade) from 0.7.7 to the FLUID 0.8.0 preview.
- A 0.8.0 contract can hold every tool part of 0.7.7 again, in [ten extensions of Forge](./advanced/forge-extensions.md): rules about data, streams, Spark, Kafka, operations, compute classes, privacy, placeholders, data profiles and outside producers. The container kinds `athenaWorkgroup`, `emrApplication`, `kmsKey`, `lfTagVocabulary`, `mwaaEnvironment` and `schemaRegistry` work too. `fluid_build.api` reads the extensions (API 1.6).
- From 0.8 on, `--env` applies the contract's own [`environments` block](./concepts/environments-and-overlays.md#the-environments-block).
- From 0.8 on, an incremental load keeps [a position for each place](./advanced/source-aligned-acquisition.md#one-position-for-each-place).
- A `duckdb` build [takes what comes late in a file](./advanced/source-aligned-acquisition.md#what-comes-late-in-a-file): numbers, fields, columns and texts in quotes that were changed or left out. A whole number of a JSON source keeps its digits from 0.8 on.
- From 0.8 on, JSON records with more than 200 keys land as [the columns that the contract declares](./advanced/source-aligned-acquisition.md#json-records-with-many-keys).
- [Keys that differ only in case](./concepts/masking-distortions.md#keys-that-differ-only-in-case) are one column where the contract masks or restricts it.
- A column named like a word of SQL, such as `at`, `order` or `end`, works as the `cursor_field`, in a quality gate and for late rows.
- An incremental load into a JSON file goes on when its first run finds no row, also with an empty file that an earlier version left. A JSON source without a record adds nothing. A CSV file without a byte is a file without rows, where the contract declares its columns.
- A late row (`allowedLateness`) comes once, and splitting late rows off changes no value. An append to a CSV or JSON output writes the earlier rows again as they are.
- A JSON column takes every later value in an append, and one declared `string` or `json` holds every kind of value.
- From 0.8 on, a contract that declares one column lands JSON records whose keys change.
- A DuckDB build with a `connection.s3` block reads its rows back from that store, such as MinIO.
- `fluid test` gives the code and the advice of every other command for a contract it cannot read, such as `ERR_CONTRACT_VERSION_UNKNOWN`. A value that does not fit its declared type names the column also when it is called `n`. The warning `Script not found` names the two paths that were tried.
- A 0.8.0 contract reads one JSON file faster where a column declared `bigint` or `int64` holds whole numbers only.

### Runs that now stop, or go another way: every contract

- **Keys that differ only in case lose all but the first** where the contract masks or restricts the column (`duckdb.columns.another_spelling`). `fluid mask` does the same, and stops where it reads a record as one map that holds such a key. Write the key in one way, or give the second column a rule of its own.
- **Partitions below a folder whose name ends in a letter such as `ü` are written there** on this machine. A build with such a path in a bucket is refused with DuckDB before 2.0: end it with a letter from `a` to `z` or a digit, or install DuckDB 2.0.
- **Two builds that fill one output no longer take each other's position.** A position that an earlier release kept can be that of the other build, and rows it left out do not come by themselves. The next run says so: it warns before 0.8 and stops from 0.8 on. Empty the output, delete the folders of these builds below `.fluid/runs/`, and run each of them again.
- **A damaged position file stops a Meltano build** from 0.8 on, and warns before. A file that is JSON and holds no position stops the run with its name. Put back a copy, or do what the message says.
- A run of 0.59.0 or earlier after a run of 0.60.0 in the same folder knows only one position for a build. It can load rows a second time in a 0.8.0 contract with more than one place, and with Meltano.
- What comes late can make a column `DOUBLE` or text, and an output can have one more column, without a mask unless the contract names one. In a masked CSV column, a text in quotes that comes late is hashed without its quotes, so its hash is another one.
- A CSV source is read up to two more times and a JSON source once more, and some more times where something comes late. An http(s) source is fetched as often.
- **`fluid validate --strict` fails on [a reader option that nothing reads](./advanced/source-aligned-acquisition.md#reader-options-that-nothing-reads)**, and `validate` and the run warn of it. Take it out.

### Contracts before 0.8

Runs go on as before, and say more:

- What comes late and cannot be taken lands as in 0.59.0, with `duckdb.late_values.left_out`. So does a new column that an incremental load does not add, because the contract does not declare it. Declare the column as the message says.
- A source that cannot be looked at warns with `duckdb.csv.later_values_not_checked`, or `json` or `parquet`.
- A whole number of a JSON source that a Parquet file cannot hold lands as `DOUBLE`, and `duckdb.whole_numbers.rounded` says so.
- A JSON record with many keys lands as one map, with `duckdb.json.records_as_map`.
- Where a later CSV file has no lines before its header and the first has, DuckDB 2.0 leaves out rows, with `duckdb.csv.lines_left_out`. Write as many such lines in each file.
- An incremental load warns where rows can be twice or missing: a place that holds rows and no position, an output that moved, a file of an earlier run that is gone, a full refresh after the last load. See [the messages](./advanced/source-aligned-acquisition.md#the-messages-and-what-to-do).
- An append to a Parquet file that changes a value warns with `duckdb.append.changes_values`, or stops where the schema check stopped it before.
- A column that a folder names, such as `year=2026/`, is read as declared only where the load stopped before.
- The `environments` block is passed over, as before.

### Contracts from 0.8 on

- **`--env` changes what is deployed** where the `environments` block has an entry of that name, `dev` included. 0.58.0 and 0.59.0 applied the base contract and warned. Run `fluid plan --tofu --env <name>` first: where the entry names another place, the plan makes the new tables and removes the ones that this environment made from the base contract. `fluid apply` refuses that without `--allow-data-loss`, and names the state to move away if you want to keep them. Check each environment with `fluid validate --env <name>`.
- **A plan or a bundle whose contract still has the entry is refused** for that environment, such as one that 0.59.0 made. Make it again.
- **An incremental load into a place with no rows yet reads the whole source**, also where the build has loaded into another place. If the path is another one in each run, put the date of the run in it, such as `{{ env.RUN_DATE }}`.
- **A place with rows and no position goes on after the greatest value there**, or the run stops with `duckdb.refused position` before it writes. Bring back `.fluid`, or empty the place. **Keep `.fluid` between runs**, in CI and containers too. For a BigQuery table the run asks for that value with a query, which BigQuery charges.
- **What comes late and cannot be taken stops the stream**, and nothing of it is written: a column with a cursor, a mask, a partition or a check, a value that needs another type, what does not fit the table of an incremental load, and more than 200 new keys of a JSON object. Declare the column with a type that holds all values, or the object as `json`. A source that cannot be looked at stops too.
- **A declared column lands as declared in every stream of CSV, JSON and SQLite, or the stream stops**, also at a later time of day or offset in a declared date, time or timestamp. Correct the value, or declare a type that holds it.
- **More than 200 keys that the contract does not declare stop the stream.** Put those that are data into one object that you declare as `json`.
- **A whole number column of a JSON source with numbers of both signs is `BIGINT`, not `DOUBLE`.** A value that does not fit stops the stream, also where a quality gate would put the row aside. A table in a cloud from an earlier run holds it as a floating-point number: declare it `double`, or load the table anew.
- **An append that would change a value stops**, and leaves the file and the position as they were. Declare the column as the message says, and run once with `mode: full_refresh`.
- **A column that a folder names lands with its declared type.** An append to a Parquet file with the old type can stop: run once with `mode: full_refresh`, or declare the type the file holds. A load can also stop at a folder name that the type does not hold, and a text `cursor_field` over numbers in such a column stops: declare a number type.
- **A part of a tool at its old place is refused.** Four extensions must be in [`requiredExtensions`](./advanced/forge-extensions.md#requiredextensions), and `streams` where a build uses it. A required extension that no object has is refused, and so is a name that is nearly that of one that protects data.
- A container kind whose name is nearly a known one, such as `Bucket`, is refused. Write it as the message says.
- `fluid bundle` refuses a contract with an extension of Forge that cannot be read.
- **An older release passes over the rules about data.** Upgrade every machine and pipeline before you upgrade a contract, or list the extension in `requiredExtensions`.

### Known issues

Of the [known issues of 0.59.0](#known-issues-of-0-59-0) three are left: a JSON number in a column declared as text lands as DuckDB writes it, `5.50` as `5.5`; a whole number above 2^53 can change beside a fraction, as said below, and in an SQLite column of the table type `NUMERIC`; and a plain local apply does not fill in `{{ env.NAME }}` in `properties.parameters.inputs[].path`. Those of 0.58.0 that 0.59.0 did not repair hold here too.

- **An environment cannot take a member away.** Where an entry, or an overlay file, names another platform than the contract, the members of the contract's `location` stay, and `fluid validate` stops at one that the other platform does not read. Let the contract name the cloud, and the entry `dev` the file on your computer. Where an entry or an overlay file changes only the format on one platform, such as files in S3 to a Redshift table, the `bucket` of the contract stays too, and the plan of that environment makes it a bucket of its own. Look for it in `fluid plan --tofu --env <name>` before the first apply.
- An entry of `environments` needs a whole `binding`: its `platform`, its `format` and a `location`.
- `labels` in the `metadata` of an entry of `environments` stop every command with that `--env` (`metadata: Additional properties are not allowed ('labels' was unexpected)`): the schema of the preview takes them there, and the contract has no place for them. Write them as the `labels` of the entry itself, `environments.<name>.labels`.
- **Before 0.8, JSON records with more than 200 keys land in a BigQuery table as rows without a value,** and the run ends with exit code `0`. DuckDB has one map of them and none of the declared columns. Earlier versions do this without a word, and now the warning `duckdb.json.records_as_map` names the way out. Databricks stops such a load. From 0.8 on the declared columns land.
- In a CSV column of `true` and `false`, a later `1`, `yes`, `n` or `t` is one of them too. Declare the column `string` where that matters.
- With the reader options `ignore_errors`, `store_rejects` or `strict_mode: false` DuckDB cuts a late text in quotes that holds the delimiter, or leaves its row out. In a CSV file of one column, such a text with a line end in it is two rows.
- Before 0.8, in a column declared `timestamp` that has dates only in the first rows, the offset of a later text is dropped.
- A build with SQL, `fluid test`, `fluid mask` and the MCP server still read a CSV or Parquet file with the types and columns of its start. In the SQL, name the type in the read.
- In a CSV column of numbers with fractions, a late `007` is still `7.0`.
- A Parquet column is compared with its declared type in the first stream only, and not under `schemaPolicy: evolve_all`.
- A column that has fractions as well is a `DOUBLE`, and a whole number above 2^53 in it is another one. Declare it `decimal(38,9)` or `string`.
- DuckDB reads a JSON column with a whole number of 2^64 or more, or below -2^63, as `DOUBLE`, and DuckDB 1.5 does so with a CSV column from 2^63 on. Declare it `decimal(38,0)` or `string`.

## Changes in 0.59.0

`0.59.0` makes FLUID `0.7.7` the default version. A contract that names a version keeps it and is
read as before. A contract without `fluidVersion` is still refused by `fluid validate`, `plan` and
`apply`.

The other changes hold in every `fluidVersion`: how files are read, the order of builds, variables
in SQL, what `fluid validate` only warns of, and Databricks without its state.

### What the commands write

`fluid init`, `fluid forge`, the templates and blueprints, `fluid market --instantiate`,
`fluid product-new`, `fluid demo` and `fluid import` write `fluidVersion: 0.7.7`, and
`fluid version` shows it as the default. `fluid odcs import` of a document that records no FLUID
version declares `0.7.7`, and writes the version of the source as the contract's own `version` too.
In a new contract, `fluid import airflow` and `pyspark` record a DAG id and a task id as Airflow
spells them.

`fluid import` over a contract that is there keeps the version that contract names. Where it cannot,
for a preview, an unknown version or one with no place for what the source says, it says so:

```text
contract.bronze.dev_postgres.fluid.yaml names 0.8.0-preview.1, which an import does not write yet: written for 0.7.7.
```

### A password after an import

**This stops a script that runs `fluid import airbyte`, `singer` or `meltano` and then
`fluid validate` or `fluid apply`.** A new contract declares `0.7.7`, which holds no password, so
the import writes `secretRef: env://PASSWORD` where it wrote `password: '{{ env.PASSWORD }}'`. The
import prints what to set:

```text
    • source.connection.password is kept out of the contract: source.connection.secretRef reads PASSWORD. Set PASSWORD, and allow it to be sent to the connection's host, where fluid validate and fluid apply run (add to the list if the variable is set already):
    • export FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="PASSWORD@db.internal"
```

For a host other than this machine, `fluid validate` fails until you do:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.7)

Validation Errors:
==================
 1. builds[0].properties.source.connection.secretRef: the contract would send environment variable 'PASSWORD' to host 'db.internal' (connection.host) as a credential. A contract names both the secret to read and the host it is sent to, so without an operator allowlist any secret this run can read could be sent to a host the contract chose. A loopback host needs no entry; every destination that leaves this machine does. Fix: If this is intended, set it in the OPERATOR environment (a shell or CI variable, not a project .env, which is ignored for this setting): FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="PASSWORD@db.internal" for that host only, or FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="PASSWORD" or FLUID_ACQUISITION_SECRET_REF_ALLOWLIST="PASSWORD@*" for any host. A host written with a port never matches, so leave the port off.
```

Way out: set `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` to the line the import prints, in the shell or
the CI job that runs `fluid validate` and `fluid apply`. A project `.env` is ignored for it. If the
variable is set already, add the entry to the list. To stay on 0.7.6, see below.

### A quality gate with no `onError`

In a new contract (`0.7.7`) a DuckDB build with a gate of severity `error` and no `onError` writes a
record that fails it to the dead-letter file and ends with exit code `0`:

```text
duckdb.dlq stream=orders bad_records=1 on_error=route_to_dlq
```

In a contract of `0.7.6` the same build ends with exit code `1`:

```text
duckdb.dlq stream=orders bad_records=1 on_error=fail
...
❌ duckdb build 'ingest_orders' failed: 1 record(s) failed a quality gate of severity error and are in the dead-letter file; the records that passed are written. The contract names no quality.onError: route_to_dlq lets such a run go on.
```

Set `onError` to have the same result in every version: `route_to_dlq` to go on, `abort_run` to fail
and write nothing of the stream. See
[Quality gates and the dead-letter queue](./advanced/source-aligned-acquisition.md#quality-gates-and-the-dead-letter-queue).

### Stay on 0.7.6

Write `fluidVersion: 0.7.6` in the contract. In a contract from `fluid import airbyte`, `singer` or
`meltano`, also replace `secretRef: env://PASSWORD` with `password: '{{ env.PASSWORD }}'`: with
`secretRef`, 0.7.6 asks for the same allowlist entry. A later import of the same source keeps both.

### Files are read as what they are

A `duckdb` or `dlt` build that brings in a file with no `reader.format` reads it by the ending of
its name: `.json`, `.ndjson` and `.jsonl` as JSON, `.parquet` and `.pq` as Parquet, `.csv`, `.tsv`
and `.txt` as CSV. A `.gz`, `.zst` or `.bz2` after the ending is skipped. Through 0.58.0 such a
file was read as a CSV, whatever its ending. A `reader.format` in the contract still wins. See
[The format of a file](./advanced/source-aligned-acquisition.md#the-format-of-a-file).

**This can stop:**

- A `.avro`, `.orc` or `.xlsx` file:

  ```text
  data/parcels.avro ends in .avro, a format that is not read. Give the source a CSV, JSON or Parquet file, or, if the file holds one of these, name it in source.reader.format (csv, json, ndjson or parquet).
  ```

  Way out: give a CSV, JSON or Parquet file. If the file holds CSV, write `reader: {format: csv}`.
- A file with an ending that is not known, such as `.dat`, whose source says
  `connection.format: json`:

  ```text
  data/parcels.dat: the name does not say the format, and source.connection.format, which says json, is not read for a file source. Write source.reader.format: json.
  ```

- A file that holds CSV under a JSON or Parquet name. A `.json` file that holds CSV stops with
  `Malformed JSON in file "data/parcels.json"`, and in the 0.8.0 preview with `the source cannot be
  read with the declared types: data/parcels.json`. Way out: write `reader: {format: csv}`.
- A Parquet file whose own types differ from the declared ones, such as a `double` where the
  contract says `decimal(12,2)`. The first load stops with `source schema drift detected`. Way out:
  declare the types the file holds.

A `dlt` build reads a JSON list as rows. One that named `reader: {format: json}` for a list in one
line wrote the items into the table `_read_jsonl__value`. They are now the rows of `_read_jsonl`,
and the next run does not fill the old child table.

### Columns are read with the declared types

A contract of 0.7 reads a column of a CSV file, a JSON file or an SQLite table with the type the
contract declares **where the guessed type would have stopped the run**: a decimal amount, a postal
code declared `string`, a `double` of whole numbers, an `integer` under `schemaPolicy: strict`, and
`int64`, `float64`, `uuid` and `json`. Every other column, and every load that worked before, is
read as before. A contract of the 0.8.0 preview now reads JSON files and SQLite tables with the
declared types, as it already read CSV files. See
[Declared column types](./advanced/source-aligned-acquisition.md#declared-column-types).

**This can stop:**

- A value that the declared type would change, such as a word in a column of numbers or a number too
  large for the type. A number with a fraction in a column of whole numbers stops in the 0.8.0
  preview and with `schemaPolicy: strict`; in other contracts the column lands as `DOUBLE`, as
  before. Nothing of a stopped stream is written:

  ```text
  a number with a fraction in a column of whole numbers: data/parcels.csv, data row 2, column 'pieces', declared integer. Nothing of stream 'data/parcels.csv' was written and its position did not move. Correct the value in the file, or declare a type that holds it.
  ```

- An `incremental_append` to a Parquet file, where an earlier run wrote a column with a guessed
  type and it is now read with the declared one:

  ```text
  column 'postcode' is read as VARCHAR, as declared, but the file holds it as BIGINT from an earlier run: appending would change the earlier rows. Nothing was written and the position did not move. Move the file aside and load it again, or declare the column as BIGINT.
  ```

- In a contract of the 0.8.0 preview, a JSON file or an SQLite table with a value that its declared
  type does not hold. A masked column there is masked from the text of the value.
- A JSON file and an SQLite table give a number with a fraction as a double. Where it has more
  digits than a double holds, for a `decimal(38,2)` column from about 90 trillion on, the load
  stops. In a JSON file, write such a number as text, in quotes.

Two things do not stop. A decimal with more places than declared is rounded, and the run says how
many values were:

```text
duckdb.declared_types.rounded stream=data/parcels.csv: column 'weight', declared decimal(12,2), values rounded: 1. The other places are not kept.
```

And `schemaPolicy: evolve_all` in a contract of 0.7 still lands the guessed types, now with a warning:

```text
duckdb.declared_types.not_as_declared stream=data/parcels.csv: column 'postcode' lands as BIGINT, declared string. schemaPolicy evolve_all lands what the source is read as.
```

### An incremental load with a text cursor

As text, `10` comes before `9`. Where the contract declares the `cursor_field` as text and the
source holds numbers, or dates that sort another way as text, the load now stops. It ran and left
rows out:

```text
the cursor_field 'scan_no' is declared string, but data/parcels.csv holds numbers: as text, 10 comes before 9. A later load would leave rows out. Nothing of stream 'data/parcels.csv' was written and its position did not move. Declare 'scan_no' as a number type, such as bigint.
```

Way out: declare the cursor with a number type, such as `bigint`, or a date or time type.

Where the source itself holds the numbers as text, such as `"scan_no": "9"` in a JSON file, the
load goes on as before and warns of the rows it leaves out:

```text
duckdb.cursor.rows_left_out stream=data/scans.json rows=2: the cursor_field scan_no is text, and as text 10 comes before 9, so these rows with a greater number are not loaded. Read it as a number, or use another cursor_field.
```

Way out: write the values as numbers in the source, or use another `cursor_field`.

### Builds wait for the builds they name

`fluid apply` follows `builds[].dependencies`. It ran the builds in the order of the contract, also
after a build they named had failed.

- A build is **skipped** when a build it waits for failed or was not run, with `condition: success`
  or no condition. It writes nothing, and an older table stays as it is:

  ```text
  ⏭️  Build 'count_loans' skipped: it waits for build 'clean_loans', which did not succeed.
  ```

  Way out: repair the failed build. Where the build should run all the same, write
  `condition: completion`. With `condition: always` it does not wait at all.
- In `--mode amend-and-build`, the same skip happens when the build it waits for was not run
  because its script or dbt project is missing. **The apply then exits `1`**, also when other
  builds ran:

  ```text
  ❌ 1 build(s) were not run, because a build they wait for was not run. Fix the missing build artifact(s) reported above, write condition: completion where a build should run all the same, or pass --allow-skipped-builds if the skip is expected.
  ```

  Way out: add the missing script or project, write `condition: completion`, or pass
  `--allow-skipped-builds`. With that option the waiting build runs, and warns that it reads what
  is there from an earlier run. A skip that no build waits for still exits `0` when other builds ran.
- Builds run in **another order** where the contract lists a build before one it waits for.
- A plain local apply runs SQL builds only. Where the contract has an output for a Python build, it
  stops before anything runs, as before, and asks for `--mode amend-and-build`. Where it has none, a
  SQL build that waits for the other one runs as before and warns:

  ```text
  Build count_loans waits for fetch_loans, which this apply does not run: it reads what is there from an earlier run. --mode amend-and-build runs both.
  ```

See [Builds that wait for other builds](./cli/apply.md#builds-that-wait-for-other-builds).

### Variables in the SQL of a plain local apply

A plain local `fluid apply` fills in `{{ env.NAME }}` in the SQL of a build, as
`--mode amend-and-build` does. It wrote the placeholder into the data and ended with success. A
saved plan keeps the placeholder, and the value is filled in when the plan is applied.

**This can stop:** the value goes into the SQL as it is. A single apostrophe, as in `King's`, now
stops the statement:

```text
Parser Error: unterminated string literal
```

DuckDB 1.5 says `unterminated quoted string at or near "' AS branch FROM loans"`.

Way out: write the apostrophe twice in the value, `King''s`. Look also at a table that an earlier
plain apply wrote: it can hold the text `{{ env.NAME }}`. Apply again.

### `fluid validate` and what the machine lacks

An unset `DATABRICKS_WAREHOUSE_ID`, a run-as account that the operator has not listed, and a dbt
`repository` whose folder is not there are now warnings, not errors:

```text
✅ Valid FLUID contract (schema v0.7.7)
⚠️  2 warning(s)
...
 1. DATABRICKS_WAREHOUSE_ID is not set. Every Unity Catalog table statement runs on a SQL warehouse, and the warehouse comes from the environment, never the contract. Set DATABRICKS_WAREHOUSE_ID to the id of a SQL warehouse in the workspace DATABRICKS_HOST names (SQL Warehouses > the warehouse > Connection details). Not checked here: what the environment of the apply holds. `fluid plan` and `fluid apply` need it.
 2. builds[0] (orders_summary_dbt) repository './dbt_project' holds no dbt_project.yml: there is no such folder (looked from /home/dana/garden). Point repository at the dbt project directory, relative to the contract. Not checked here: the dbt project, which is not beside the contract. `fluid plan` and `fluid apply` need it.
```

A pipeline that counted on `fluid validate` failing here now passes, also with a mistyped
`repository`. Way out: run `fluid validate --strict`. `fluid plan`, `fluid apply` and
`fluid generate iac` refuse these as before. A folder that is there without a `dbt_project.yml`, or
a path that leaves the workspace, is still an error.

### Databricks: an apply without its earlier state

A new checkout or a rebuilt CI agent starts with no state. `fluid apply` and `fluid plan --tofu` now
find the dbt job and the owner alert by their names, say which ones, and change those. It made a
second job and stopped part way at the alert.

**This can stop** where the apply went on before: when this run's identity made several of that name,
when only another identity made one, when the job lacks the tags of this product and build, when the
alert was made for another product that watches the same table, or when the workspace does not
answer. Nothing is changed then, and the message names the ids and the way on. For example:

```text
the workspace has 2 jobs named 'fluid gold.garden.orders_summary orders_summary_dbt (main.garden)' that this identity made (ids 1001, 1002), and the state of this run holds none of them, so nothing says which one is this contract's. Nothing was changed.
```

Also, every apply now **deletes** each file in the workspace folder `<test path>/fluid_dq/` of an
uploaded dbt project that the contract does not write. Move a file that somebody put there by hand
in the workspace before you apply. Files that the dbt project itself brings along stay.

All messages and ways out are under
[An apply without its earlier state](./providers/databricks.md#an-apply-without-its-earlier-state).

### JSON files: values that were lost

**Did you load a JSON file with DuckDB 2.0?** `python -c "import duckdb; print(duckdb.__version__)"`
shows the version, and a fresh install takes 2.0. Look for a column that is empty, or that is
missing, and **load those files once more with a full refresh**. DuckDB 2.0 looks at the first 20,480
records of a file and at the first 32 files, and lost what it did not see there. The run ended with
exit code `0` and said nothing. Repaired, in a full refresh:

- A field that is `null` in all of these records kept no later value: every row landed with `null`.
- A field of several files (`in/*.json`) that first comes after these records, or in the 33rd file,
  did not land at all, also where the contract declares it. It is a new column now, so
  `schemaPolicy: strict` stops for it, and a late value that does not fit its declared type stops
  the load with every policy.
- A new key inside of an object that comes late lands too. It changes the text of that column in
  every row, and its hash where the whole object is masked.

Repaired everywhere:

- The same for the rules of `fluid test`, for `fluid mask`, for a SQL build that reads a JSON file
  and for the answers of the MCP server.
- A field without any value has no type of its own. A declared date or number stopped the load with
  `type_changed`, and `fluid test` was red for a declared string. It lands as declared.

**An incremental load still leaves these values and fields out**, and says so now. Their types would
be those of the rows that an earlier run landed. Run a full refresh, or give each field a value in
the first file:

```text
duckdb.json.sample_only late_fields=1 (note). An incremental load keeps the types of the rows that an earlier run landed. It reads the columns and the types that the first records have: a field that first comes, or first has a value, after 20,480 records or 32 files is left out, and a later value of another type is converted (a fraction in whole numbers is rounded), or stops the load.
```

A full refresh says the same where the late values would change the type of another column, such as
text in which one later record has a number. Then it keeps the columns of the first records too.

**A JSON source takes longer to load** where its columns are read as declared, or where it has
several files: DuckDB then reads the files more than once. 363 MB in 200 files took 12 to 16 seconds
where 0.58.0 took 2.

### Repaired

In a contract of the 0.8.0 preview, a quality rule whose `selector` is an expression, or names a
column the output does not have, no longer fails `fluid test`. It is reported as not checked, and
`fluid validate` says so:

```text
 1. exposes[0].contract.dq.rules[1]: rule 'customer_is_named' names 'customer_id IS NOT NULL', which is no column but an expression, and forge-cli does not read expressions there, so fluid test reports it as not checked. Name the column alone, and write a condition over rows as an expression in contract.quality[].
```

Also repaired:

- A file of which no row landed is warned of, where the file is not empty:
  `No row landed from data/parcels.json, which has 3 bytes. If it holds only a header, nothing is missing.`
- A file with no ending or an unknown one is still read as a CSV, and now warns that its name does
  not say the format. `source.connection.format` on a file source warns that the format belongs in
  `source.reader.format`.
- The run record of a `dlt` build of a file source says how many rows it loaded. It said 0.
- With DuckDB 1.5.0, an incremental load of a text cursor kept only the first eight characters of
  its position. It keeps the whole text.
- A plain local apply reads the new file of a build it waits for, not the one of the last run.
- An error of such a run, and of `fluid test` and `fluid contract-validation`, shows
  `{{ env.NAME }}` as the contract writes it, not the value.
- `fluid validate` notes a `buildId` that names no build, and dependencies that form a cycle.
- `fluid verify` on Databricks reads the list of jobs to its end. It read the first page only.

### Known issues of 0.59.0

The known issues of 0.58.0 hold here too, except the ones this version repairs.

- **An incremental DuckDB load keeps one position for a build, not one for each environment or
  place.** A second environment in the same folder, or a new place for the output, gets only the
  rows that came after the last load, and the run ends with exit code `0`. The same holds for a
  Meltano build with a Singer target. Earlier versions do this too.
  - Two environments: load each one from a folder of its own, such as a second checkout.
  - One environment that gets a new place: delete `.fluid/runs/<product id>/<build id>/cursors/`
    beside the contract once, before the first load into it. That run reads the whole source. If the
    new output has some rows already, empty it first, or they are there twice.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on; before 0.8 the run names it.*
- **An incremental DuckDB load adds every row again where no position is kept.** The position is in
  the folder `.fluid` beside the contract. After a full refresh, or in a pipeline that does not keep
  that folder, the next `incremental_append` reads the whole source and adds it to the rows that are
  there. The run ends with exit code `0` and says nothing. Earlier versions do this too. Keep the
  folder `.fluid` between the runs, or empty the output before such a run.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on; before 0.8 the run names it.*
- **A number with a fraction that comes late is rounded in a column of whole numbers:** in a contract
  before FLUID 0.8, and in one of the 0.8.0 preview where it does not declare the column. DuckDB
  takes the type from the first 20,480 rows of a CSV or JSON file, and from the first 32 files of a
  JSON pattern. A later `3.7` then lands as `4`, and the run ends with exit code `0`. With several
  JSON files a warning says so now (`duckdb.json.sample_only`), otherwise there is no word. Earlier
  versions round too. Where fractions can come, declare the column `double` or `decimal(12,2)`.
  `schemaPolicy: strict` stops a load of one file, and so does a contract of the 0.8.0 preview that
  declares whole numbers.
  *Repaired in 0.60.0 for a full refresh. Where an append goes into a column of whole numbers, a contract from 0.8 on stops and an earlier one warns.*
- **An `incremental_append` to a Parquet file can change rows of an earlier run without a word.** The
  file is written anew, and the wider type of a column counts for the rows that are there too. When
  the first records of the new files hold another kind of value, such as a fraction in a column of
  whole numbers, whole numbers above 2^53 change (`9007199254740993` lands as `9007199254740992`),
  and a text, a date or a time gets quotes. Earlier versions do this too. Declare the column in a
  contract for the FLUID 0.8.0 preview, and such a run stops. In other contracts, declare an id as
  `string`.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on, which stop; before 0.8 the run warns.*
- **An incremental load leaves out what comes late in its JSON files** with DuckDB 2.0: see
  [JSON files: values that were lost](#json-files-values-that-were-lost).
  *Repaired in 0.60.0. Before 0.8 an incremental load adds no column that the contract does not declare, and names it.*
- **An `incremental_append` to a JSON file rounds the fractions that earlier rows hold** in a column
  declared as a whole number: the next run writes `3.7` back as `4.0`. Earlier versions do this too.
  Declare such a column `double` or `decimal(12,2)`.
  *Repaired in 0.60.0.*
- **A CSV file whose first text in quotes comes after 20,480 rows is not read right.** DuckDB then
  takes the file for one without quotes. A text with a comma stops the load (`Expected Number of
  Columns`, or `the file cannot be read as CSV` for a contract of the 0.8.0 preview), and a text
  with quotes lands with all of them, such as `"say ""hi"""`. Earlier versions do this too. Name
  the quotes:

  ```yaml
  source:
    reader:
      format: csv
      options: { quote: '"', escape: '"' }
  ```

  An append to a CSV output reads its own file in the same way and changes such a text each time
  again: take a Parquet output there.
  *Repaired in 0.60.0.*
- **A JSON file in which most fields are in few records can land as one column with the name
  `json`.** DuckDB makes one map of a record whose fields are in fewer than a tenth of the records
  on average, such as 300 records with two fields of which three have 30 more. The run ends with
  exit code `0`. Earlier versions do this too. `schemaPolicy: strict` stops such a run, and
  `fluid test` finds it where the contract declares the columns.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on that declare columns; before 0.8 the run warns.*
- **With several CSV or Parquet files, a column that the first file does not have is left out without
  a word.** DuckDB takes the columns of a pattern such as `data/*.csv` from its first file. A column
  that only a later file has does not land, and the run ends with exit code `0`, also with
  `schemaPolicy: strict` where the contract does not declare the column. Earlier versions do this
  too. `fluid test` finds it where the contract declares the column: `Field 'note' is missing from
  actual schema`. Declare the column and write `schemaPolicy: strict`, and the run stops. A column
  that a later file lacks stops the run in any case.
  *Repaired in 0.60.0. Before 0.8 an incremental load adds only a column that the contract declares.*
- **A whole number above 2^53 can still change without a word where DuckDB reads its column as a
  double:** in a JSON file when another number of the column has a fraction or is above 2^63, and in
  an SQLite column of the table type `NUMERIC`. Write such numbers as text in the file.
  *In 0.60.0 this stays beside a fraction and in SQLite. Beside a negative number or one above 2^63 it is repaired from FLUID 0.8 on, and named before.*
- **In a contract before FLUID 0.8, a field that first comes after 20,480 records of a single JSON
  file is left out without a word, when another field that the contract does not declare is null in
  all records before it.** Earlier versions do this for every contract, and with DuckDB 2.0 only.
  Declare the field that is null, and the run stops.
  *Repaired in 0.60.0.*
- **A JSON number in a column declared as text lands as DuckDB writes the number:** `5.50` as `5.5`,
  `1e3` as `1000.0`, and a number with a fraction keeps its first 17 digits. 0.58.0 stopped such a
  load. Where the form counts, write the value as text in the file, in quotes.
  *Stays in 0.60.0.*
- **Two DuckDB builds that fill one output can leave rows out without a word.** The next position of
  an incremental build is the greatest value of the `cursor_field` in the whole file or partitioned
  table, and that can be the value of the other build. Rows of this build with lower values that
  come after that do not land, and the run ends with exit code `0`. Every earlier version does this
  too. Give each of the two builds an output of its own, and bring them together in a SQL build. A
  BigQuery table that two builds fill is not affected.
  *Repaired in 0.60.0. Rows that were left out do not come back by themselves.*
- **A declared date, time or timestamp can land as text when one value does not read as one, such as
  the word `unknown`.** The run ends with exit code `0`. This happens with `schemaPolicy: evolve_all`, and in
  every stream of a build after the first one, also with `schemaPolicy: strict`. In a contract of the
  FLUID 0.8.0 preview a number column stops there, and a date should too. Look at the type of such a
  column after a load.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on; before 0.8 the run warns.*
- **A column that a folder names, such as `year=2026/`, is not read as declared.** In a JSON file it
  keeps the type DuckDB gives it where that is a number or a date, also where the contract declares
  text. A CSV file stops with `Binder Error: COLUMN_TYPES error: Columns with names: "year" do not
  exist in the CSV File`: in the 0.8.0 preview as soon as the contract declares the column, in an
  earlier contract where it declares text. 0.58.0 does this too. Leave the column out of the
  contract: it lands with DuckDB's type.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on, and before 0.8 where the load stopped.*
- **With DuckDB before 2.0, partitions below a folder whose name ends in a letter such as `é` or
  `ü` land in another folder, and the run ends with success.** This is a DuckDB build of an AWS
  table with `partitionBy`, whose `path` is on this machine or in a bucket. DuckDB cuts such letters
  off the end of the last folder: the partitions of `out/cafè` go into `out/caf`, and those of
  `out/日本` into `out`.
  The folder that the contract names stays empty, and the `key=value` folders are beside it under the
  shorter name. A folder such as `bücher` or a parent folder with such a letter is not affected. End
  the `path` with a letter from `a` to `z` or a digit.
  *Repaired in 0.60.0 for a folder on this machine; a bucket path is refused.*
- **An incremental load whose `cursor_field` is named like a word of SQL, such as `at`, `order` or
  `end`, writes the rows and then fails.** The message is `Parser Error: syntax error at or near`. No
  position is kept, so every further try adds the same rows again. To find rows that a Parquet output
  has twice, run `SELECT *, COUNT(*) FROM 'out/orders.parquet' GROUP BY ALL HAVING COUNT(*) > 1;`
  in DuckDB. Rename the column in the source and in `cursor_field`, for example to `ordered_at`,
  remove the output file, and run the build again. A `full_refresh` build takes such a column.
  *Repaired in 0.60.0.*
- **An incremental load into a JSON file fails when its first run finds no row, and every later run
  fails too.** The first run says `Binder Error: Referenced column ... not found` and leaves an empty
  file. Later runs say `the file already holds column 'json', which contract.schema does not
  declare`, also when the source has rows by then. Delete the empty file, and run the build when the
  source has a row. A Parquet or CSV output takes a first run without rows.
  *Repaired in 0.60.0.*
- **In a column of dates in a CSV file, a value with a time that comes late loses its time without a
  word.** DuckDB takes the type from the first 20,480 rows. A later `2026-01-05 10:00:00` then lands
  as `2026-01-05`, also where the contract declares `date`, and also in the 0.8.0 preview. To find
  such values, run `SELECT * FROM read_csv('data/orders.csv', all_varchar = true) WHERE
  length(ordered_on) > 10;` in DuckDB. To keep the times, declare the column `timestamp`, or let
  DuckDB read the whole file for the types:

  ```yaml
  source:
    reader:
      format: csv
      options: { sample_size: -1 }
  ```

  Then remove the output file and run the build again. For an incremental build, remove the folder
  of the build below `.fluid/runs/` too.
  *Repaired in 0.60.0 for contracts from FLUID 0.8 on, which stop; before 0.8 the run warns.*
- **With several Parquet files read as one source, a later `3.7` lands as `4` when the first file
  has whole numbers.** DuckDB takes the type of a column from the first file, in the order of the
  names. The run ends with exit code `0`, also where the contract declares `bigint`, also with
  `schemaPolicy: strict` and in the 0.8.0 preview. Declaring the column `double` stops the run with
  `source schema drift detected`. To see the types of the files, run
  `SELECT file_name, name, type FROM parquet_schema('data/*.parquet');` in DuckDB. Write the column
  as `DOUBLE` in the first file, or give a file that has it as `DOUBLE` a name that comes first. The
  reader option `union_by_name` does not help.
  *Repaired in 0.60.0.*
- **A plain local apply does not fill in `{{ env.NAME }}` in
  `properties.parameters.inputs[].path`.** The run stops with
  `Input file not found: data/{{ env.BRANCH_NAME }}.csv`. Use `--mode amend-and-build`, which fills
  it in.
  *Stays in 0.60.0.*

## Changes in 0.58.0

`0.58.0` reads the preview of FLUID 0.8.0 when a contract names it, and gives each new
change-data-capture connector a replication slot of its own. A contract of FLUID 0.7 behaves as
before, except for the points below. Some runs that passed on 0.57.0 stop now. The first list holds
each of them with its way out.

::: danger Two products on one database
Through 0.57.0 one of the two could get its first copy and then no change, while `fluid apply`
exited `0`. Upgrading does not repair a connector that runs: see
[Two products on one database](./advanced/source-aligned-acquisition.md#two-products-on-one-database).
:::

<a id="upgrade-notes-0-58-0"></a>

### Upgrade notes

#### What stops

- **`fluid generate schedule` refuses a task column whose type is not one data type.** A
  `create_table` task of Snowflake writes each column type into `CREATE TABLE`. A text with more
  behind the type, such as `NUMBER(10,2) default 0`, went into the statement as it stood. Now the
  run exits `1`, for every `fluidVersion`:

  ```text
  task 'make_orders': the type of column 'amount' does not read as one data type: 'NUMBER(10,2) default 0'
  ```

  `fluid export --engine airflow` refuses it too. Way out: write one type per column, such as
  `NUMBER(10,2)`. A default or another clause goes into the statement of an `execute_sql` task,
  for example this one in place of the `create_table` task:

  ```yaml
  - taskId: make_orders
    type: provider_action
    action: snowflake.query.execute_sql
    params:
      sql: CREATE TABLE IF NOT EXISTS ANALYTICS.SALES.ORDERS (order_id NUMBER, amount NUMBER(10,2) DEFAULT 0)
  ```
- **On AWS, `fluid test` looks for a table in the region of its binding.** Through 0.57.0 it looked
  in `us-east-1` unless you passed `--region`. Now the region is `--region`, else the one the
  bindings name, else `AWS_REGION` or `AWS_DEFAULT_REGION`, else `us-east-1`. A test that passed
  can fail when the table is in `us-east-1` and the binding, or your shell, names another region:

  ```text
  Table 'sales.orders' does not exist in AWS Glue catalog
  ```

  Way out: pass `--region us-east-1` to say where to look. When `us-east-1` is where the table
  belongs, write `region: us-east-1` in `binding.location`. A region with a space or a line break
  around it is refused now, as `fluid apply` refuses it: remove the space.
- **A DuckDB build refuses a stream with `..` in it** where the files are named after the streams:
  a build with no `location.path`, or with more than one stream.

  ```text
  stream 'data/../data/more.csv' cannot name a file in out/: the rows of a stream go to out/<stream>, so it may not hold '..'. Name the file without it, or give it a build of its own, which names it in source.connection.uri.
  ```

  Way out: write the path without `..`. Or give the file a build of its own that names it in
  `source.connection.uri`, with a plain name for the stream, such as `streams: [more]`. Do not add
  `uri` to a build with several streams: every stream of a build reads that one file.
- **A DuckDB build refuses two streams that would write one file,** such as
  `streams: [people.csv, ./people.csv]`:

  ```text
  streams 'people.csv' and './people.csv' would write one file in out/, and one would replace the other. Give each stream a file of its own.
  ```

  Way out: name each file once. For two different files of one name, keep them in two folders, and
  name the folders in `streams`.
- **`fluid validate --strict` fails on an `agentPolicy` that keeps data, or allows reasoning, without
  saying so:** `retentionPolicy.maxRetentionDays` above 0 without `canStore: true`, or `reasoning`
  in `allowedUseCases` without `canReason: true`. Way out: write the word, or take the days or the
  use case away.
- **`fluid diff --fail-on-breaking` can stop** where a block that does not give a permission is
  added, or where `canStore: true` or `canReason: true` is taken out. Way out: write the permission
  where you mean to give it.
- **`fluid apply` stops when another connector on the same Kafka Connect reads the same replication
  slot.** It exits `1`, writes nothing and names both. One of the two has had no changes since its
  first copy. Way out: find it, in Kafka Connect's log the line
  `replication slot "fluid_slot" is active` (`"debezium"` for `kafka-connect`). For that connector,
  do as the message says: stop it, delete its offsets, delete the connector, then `fluid apply`. It
  copies its tables again, and a row deleted in the meantime is not reported.
  [The steps](./advanced/source-aligned-acquisition.md#two-products-on-one-database).
- **A contract in which two builds name one replication slot of one database** is refused by
  `fluid validate`, `fluid plan` and `fluid apply`. Way out: give one of them another
  `source.connection.slot_name`. If one of the two gets changes already, leave it as it is and
  change the other. A connector that exists also needs a new first copy.
- **`engine: debezium` fails when a task of the connector has failed.** Through 0.57.0 the run
  exited `0`, because Kafka Connect says RUNNING for such a connector. Way out: repair the cause
  that the error names and run the same `fluid apply` again. It restarts the failed task once and
  judges it after that. See
  [A failed task is a failed run](./advanced/source-aligned-acquisition.md#a-failed-task-is-a-failed-run).

- **`fluid mcp output-port serve` serves nothing of an expose with `policy.privacy.rowLevelPolicy`,**
  in every `fluidVersion`. The gateway does not apply that rule, and served every row before.
  *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))*

  ```text
  fluid mcp output-port serve: expose 'orders' declares policy.privacy.rowLevelPolicy, which the gateway does not apply, so nothing is served. Write the rule as policy.authz.rowFilters, which the gateway applies, or serve a table that holds only the rows every caller may read.
  ```

  Way out: write the rule as `policy.authz.rowFilters`, and serve over HTTP with JWT auth, since
  the gateway applies row filters only to a caller it can verify. Over `stdio` it refuses such an
  expose. See [Row-level security](./advanced/mcp.md#row-level-security-—-policy-authz-rowfilters).
  Or serve a table that holds only the rows every caller may read.
- **`fluid policy compile` refuses a Lakekeeper grant past a rule on rows or columns,** and so does
  `fluid generate artifacts`, in every `fluidVersion`: `policy.privacy.rowLevelPolicy`,
  `policy.authz.rowFilters` or `policy.authz.columnRestrictions`. A grant through another output of
  the same table counts too. *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))*

  ```text
  policy compile refused a grant: exposes[orders] declares policy.authz.rowFilters, and Lakekeeper grants whole tables: fluid policy apply would give every row and column. Nothing was written. Enforce the rule in the query engine that reads the table and grant that engine's identity in Lakekeeper itself, or remove the rule from the expose if everybody who is granted may read everything.
  ```

  Way out: enforce the rule in the query engine that reads the table, and grant that engine's
  identity in Lakekeeper itself. Or remove the rule, if everybody who is granted may read
  everything.
- **A task with `accessControl.approvalRequired: true` is no longer scheduled,** in every
  `fluidVersion`. `fluid generate schedule`, `fluid generate artifacts`, `fluid export`,
  `fluid init` and `fluid scaffold-composer` write no schedule file, and `fluid plan`,
  `fluid apply` and `fluid generate iac` stop when the contract declares work that starts by itself.
  *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))*

  ```text
  orchestration.tasks[make_orders].accessControl.approvalRequired asks for an approval before the task runs, and nothing forge writes or starts waits for one, so the task would run without it. Nothing was written. Run this work where the approval is given (a pipeline with a manual approval step, for example) and remove approvalRequired from the task. To keep it, declare the task in a build whose execution.trigger.type is manual, and start the work yourself.
  ```

  Way out: give the approval where the work is started, such as a pipeline with a manual approval
  step, and remove the field. To keep the field, declare the task in a build whose
  `execution.trigger.type` is `manual`: `fluid plan` and `fluid apply` accept it there, and you
  start the work yourself. A schedule file written earlier for such a task is still in place:
  remove it where it runs. `requiredRoles` and `approvers` are not checked, and a note says so.

Each new connector takes a replication slot of its own, so check that `max_replication_slots` and
`max_wal_senders` of the PostgreSQL server leave room. When no slot is left, free one or raise
`max_replication_slots`, then run the same `fluid apply` again: it heals by itself. When no connector reads an old slot any more,
drop it: a slot that nobody reads keeps the write-ahead log until the disk is full.

```sql
SELECT slot_name, active FROM pg_replication_slots;
SELECT pg_drop_replication_slot('fluid_slot');
```

#### Check before the first run

- **Generate the dbt tests and the ODCS export again, and read the difference,** when a column's
  `enum` validationRule in a contract of 0.7 is written with `|`, such as `GOOD | SUSPECT`. It was
  one value there; now it is two, as `fluid test` reads it. In a contract of the 0.8.0 preview only
  a comma separates two values.
- **In a contract of 0.7, a `valid_values` rule that names no values takes them from its column in
  the dbt tests.** Before,
  the file named a test that dbt does not find. A column that declares a pattern, a range or a
  reference has no list: the rule is left out with a warning, and `fluid test` still checks it.
- **A contract that you change from 0.7 to the 0.8.0 preview** has to write every name exactly, one
  data type per column, and no part that 0.8.0 does not have. Its quality rules mean something
  else in places. Read [Try FLUID 0.8.0](./try-fluid-0.8.0.md) first. In the preview a `duckdb`
  build still lets a new column of the source through when there is no `schemaPolicy`; from the
  stable 0.8.0 on, a missing one means `strict`. A CSV column declared `integer` lands as
  `INTEGER`, and a value that does not fit its declared type stops the load.
- **Write what an `agentPolicy` means.** A block that leaves `canStore` or `canReason` out now means
  no, and one without `retentionPolicy.requireDeletion: false` means that the data has to be
  deleted, in every `fluidVersion`. A Databricks Genie space of such a product gets two more
  sentences in its instructions at the next `fluid apply`.
- **A `kafka-connect` build with `source.connection.slot_name` or `publication_name`** uses it from
  now on, also for a connector that runs. A new slot does not hold the changes since the
  connector's last position. To stay where it is, remove the line before you apply.
- **A Debezium Server, a connector you deleted while you kept its position, and MySQL** need a look:
  see [What else to check](./advanced/source-aligned-acquisition.md#what-else-to-check).
- **A page that `fluid plan --html` or `fluid viz-plan` wrote before may hold a password.** Delete
  it, and change the password if the page was passed on. A password belongs in `secretRef`, or for
  a hand-written sink in [an `{{ env.NAME }}` placeholder](./advanced/source-aligned-acquisition.md#a-password-that-a-connector-needs).

### What changed

For every contract:

- **Each new change-data-capture connector gets its own replication slot,**
  `fluid_<product id>_<build id>_` and eight characters, or on MySQL its own server id. A
  connector that exists keeps what it has. `slot_name`, `publication_name` and `server_id` count
  with both engines. The same contract applied to two Kafka Connect clusters that read one database
  needs another `source.connection.slot_name` for one of them.
- **Only a DuckDB build keeps `schemaPolicy`.** A `dlt`, `airbyte`, `meltano`, `debezium` or
  `kafka-connect` build whose contract asks for a stop now prints that the rule is not checked, and
  goes on as before. See
  [Schema evolution](./advanced/source-aligned-acquisition.md#schema-evolution).
- **What an `agentPolicy` leaves out counts as FLUID says:** `canStore` no, `canReason` no,
  `requireDeletion` yes. `describe` sends the three answers as `agentPolicyHints`. See
  [What a block leaves out](./concepts/agent-policy.md#what-a-block-leaves-out).
- **The page of `fluid plan --html` shows `***REDACTED***` in place of a password** that stands in
  the contract. `plan.json` and the bundle keep the contract as written, because `fluid apply`
  needs it.

- **`fluid test` on Snowflake finds a column that the contract writes in lower case.** It reads how
  the table spells its columns. See [`fluid test`](./cli/test.md#quality-rules-the-native-engine-runs).
- **A DuckDB build whose stream is a path, such as `./data/people.csv`, can queue a rejected
  record.** The file is in `.fluid/dlq/<run-id>/`, with `/` written as `%2F`, such as
  `.%2Fdata%2Fpeople.csv.ndjson`.
- **A DuckDB build with several streams in folders writes them.** It stopped with `Cannot open
  file`. Each file keeps the folders of its stream inside `out/`, such as
  `out/data/people.csv.csv`. Two streams that would write one file are refused.
- **The errors for failed streams and for too many rejected records lead to the reason.** They
  named commands that do not exist. The first names `fluid runs status`, which shows the error of
  each stream. The second, from a DuckDB build, names the folder of the rejected records and the
  command that prints them.
- **`fluid runs logs <product-id> --component dlq` without `--run-id`** prints the rejected records
  of the newest run of that product that has any. It printed that there were none.
- **A SQL build without SQL says so,** where `fluid apply` ended in a traceback.
- **`fluid test` no longer warns that an `enum(...)` column type is not standard,** and no longer
  fails the types of a CSV file that has a header and no rows. Such a file has only names to compare.
- **`fluid import` over a contract that is there keeps its `fluidVersion`.** See
  [the version of a contract that is there](./cli/import.md#the-version-of-a-contract-that-is-there).
- **The DuckDB 2.0 warning says first what to do.** The check itself is unchanged. See
  [the path check](./advanced/duckdb-sandbox.md#the-path-check-on-duckdb-2-0).
- **The refusal of a `debezium` or `kafka-connect` build that names no `outputs`, beside one other
  build, also says that naming the `outputs` of one of the two ends it.**
- **`fluid forge` offers the newest stable FLUID version as its default,** not a preview.
- **No schema of FLUID 0.8 or later is downloaded.** For a version this package does not bundle,
  `fluid validate` says that it does not know it. Contracts of FLUID 0.7 download as before.

For a contract of the 0.8.0 preview:

- **`fluid validate` gives three results:** not valid, not consistent and advice. When FLUID
  accepts the contract and only Forge refuses it, the first line says that it is valid FLUID. `fluid plan`,
  `fluid apply` and `fluid generate iac` refuse a contract that is not consistent. A
  `requiredExtensions` entry is an error of `fluid validate`, as of `plan` and `apply`;
  `--spec-only` passes it. See [`fluid validate`](./cli/validate.md#three-results-for-fluid-0-8-0).
- **A field of `binding.location` that nothing reads for the platform and format is an error.**
- **Names are taken as written.** A platform, format, engine or catalog that Forge does not know
  stops the commands that act. `fluid validate --spec-only`, the standard exports and `fluid docs`
  go on. See [Names are taken as written](./cli/validate.md#names-are-taken-as-written).
- **A build that names nothing to run is valid.** `validate` notes it, `plan` goes on, and Forge
  runs nothing for it, never an `ingest.py` that the contract does not name.
  `fluid apply --mode amend-and-build` exits `1` when nothing was run for such a build;
  `--allow-skipped-builds` makes it exit `0`. A build that its own tool runs fails nothing. See
  [Builds and rules Forge does not run](./cli/validate.md#builds-and-rules-forge-does-not-run).
- **A local file in a format the writer does not write** (`orc`, or `json` after inline SQL) and a
  dead-letter format other than `ndjson` or `json` are refused.
- **A column type has to read as one data type.** `fluid validate --spec-only` accepts any text.
- **A `duckdb` build reads a CSV file with the declared column types.** `integer` now lands as
  `INTEGER`, not `BIGINT`. A number with a fraction in an `integer` or `bigint` column stops the
  load in every `schemaPolicy`, and so does any value that does not fit its declared type: nothing
  is written. Way out: correct the value, or declare a type that holds it, such as `bigint` or
  `decimal(12,2)`. See
  [A CSV file in the 0.8.0 preview](./advanced/source-aligned-acquisition.md#a-csv-file-in-the-0-8-0-preview).
- **On a local file, `fluid validate` names a column type that DuckDB has none of,** such as
  `bananas`, as it does for the clouds. `--spec-only` accepts it.
- **The quality rules are read as 0.8.0 defines them,** and `fluid test` has a third result,
  "nothing to measure". A script that reads `passed` should read `not_checked` and
  `nothing_to_measure` too. See [Quality rules of 0.8.0](./cli/test.md#quality-rules-of-0-8-0).
- **What `extensions` holds stays out of standard exports, the page of `fluid plan --html`, what the
  MCP gateway hands a model and the copy of the contract beside a Glue or Snowflake table,** and a warning names it. `plan.json`, the
  bundle and what `fluid publish` sends to the Command Center hold the contract as written.
- **AWS: `fluid test` reports a quality rule as not checked,** and does not fail the run for it.
  For a contract of 0.7 such a rule still fails as not executed. A `quality[]` rule on AWS or
  Snowflake is a note of `fluid validate`, so `--strict` passes it.
- **The ODPS 4.1 export leaves out a rule that is not checked,** such as an `accuracy` rule or a
  rule with a `window`, and says why.
- **`LoadedContract.digest` is taken from the contract as written.** See
  [the contract loading API](./advanced/contract-loading-api.md#is-this-the-contract-that-plan-was-made-from).
- **`fluid policy compile` leaves out a binding that would read past a rule on rows or columns**
  that nothing applies, such as an IAM statement on AWS beside a Lake Formation filter. It warns,
  and `fluid apply` gives the access where it can keep the rule. A contract of 0.7 compiles such a
  binding as before. *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))*

  ```text
  No binding was written for group:analysts@example.com on expose 'orders': it declares policy.authz.rowFilters, and an IAM statement reads the files and the table past it. fluid apply gives the access where it can keep the rule (Lake Formation, for example).
  ```
- **The parts of 0.7.7 that are tools are not part of 0.8.0.** Keep such a contract on 0.7.7:
  [what is not in 0.8.0](./try-fluid-0.8.0.md#what-is-not-in-0-8-0).

### Known issues

The known issues of 0.57.0 hold here too, except those this version repairs.

- **In a contract of the FLUID 0.8.0 preview, an incremental load of a CSV file can leave out rows
  when its `cursor_field` is declared `string` and holds numbers.** The position is compared as
  text, and as text `10` comes before `9`. The run ends with exit code 0 and says nothing. Declare
  the cursor with the type it holds, `integer` or `bigint`. *(DuckDB builds, 0.58.0)* Repaired in
  0.59.0. For a source that holds the numbers as text, 0.59.0 warns and counts the rows.
- **A `duckdb` build that brings in a CSV file of a 0.7 contract, or a JSON file, uses the types
  DuckDB guesses, not those the contract declares.** The first load then stops with
  `source schema drift detected` for a `decimal(12,2)` amount, for a postal code declared `string`
  in a CSV, and for a `double` column whose values are all whole numbers. 0.57.0 does this too.
  Declare the amount as `double`, which works as long as one value has a decimal point. For a CSV
  you can also read every column as text, with `reader.options.all_varchar: true` in `source`, and
  declare each one as `string`. Then a column of numbers cannot be the `cursor_field` of an
  incremental load: as text, `10` comes before `9`, and the next load leaves rows out. A CSV file
  of a 0.8.0 contract is read with the declared types, a JSON file not. Repaired in 0.59.0.
- **A JSON file is read as a CSV when the source names no `reader.format`.** The columns are named
  after pieces of the JSON text and no usable row lands, while `fluid apply` and `fluid verify`
  exit `0`. `fluid verify --strict` and `fluid test` exit `1`. 0.57.0 does this too. Write
  `reader: {format: json}` in `source`, or `ndjson` for one document in each line. Repaired in
  0.59.0.
- **A `dlt` build that names no `dataset_name` lands its rows in the dataset `fluid_acquire`,** in
  a table named after dlt's resource, not in the table its output names, and `fluid apply`,
  `fluid verify` and `fluid test` end with success. 0.57.0 does this too. Name the dataset in
  `properties.dlt.dataset_name`, and give the resource of your `source_module` the name of the
  table.
- **`fluid test` on AWS runs no quality rule,** and on Snowflake it runs no `quality[]` expression,
  invariant or condition rule. On AWS such a rule of a 0.7 contract fails as not executed, and one
  of the preview is not checked. Run them on local DuckDB, BigQuery or Databricks.
- **A DuckDB build with several streams writes a stream that is an absolute path beside its
  source,** as `<source>.csv`, not under `out/`. Name a file inside the contract's folder relative
  to it, such as `./data/more.csv`. For a file elsewhere, write a build of one stream with
  `binding.location.path`, and allow its folder with `FLUID_DUCKDB_ALLOWED_DIRS`.
- **A DuckDB build that names `source.connection.uri` and several streams reads that one file for
  each stream.** Name the files in `streams` and leave `uri` out, or give each file a build of its
  own.
- **In a contract of the 0.8.0 preview, a quality rule whose `selector` is an expression, such as
  `customer_id IS NOT NULL`, fails instead of being not checked.** This holds for `completeness`,
  `uniqueness`, `freshness` and `anomaly_detection`, and `fluid validate` does not say it. Name the
  column alone. `0.59.0` repairs this: such a rule is reported as not checked, and `fluid validate`
  says so. See [Changes in 0.59.0](#changes-in-0-59-0).

The [changelog](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) lists the others.

## Changes in 0.57.0

`0.57.0` does what a quality gate says, stops before it would lose rows or replace a table, and
acts on no contract that it does not know. Some runs that passed on 0.56.0 stop now. The first list
holds each of them with its way out.

<a id="upgrade-notes-0-57-0"></a>

### Upgrade notes

#### What stops

- **A dbt build whose `profiles.yml` names a server that you have not chosen.** 0.56.0 warned. Now
  the run stops before dbt starts. The same holds for `dbt-cloud.tenant_hostname` when dbt's
  artifact upload is on, and for a `profiles.yml` that cannot be read. Way out, if the server is
  yours, do one of two things in the shell or CI environment that runs the build:
  - write the whole value as one variable in `profiles.yml`, such as
    `host: "{{ env_var('WAREHOUSE_HOST') }}"`, and set `WAREHOUSE_HOST` there (not in a `.env`
    file of the project), or
  - add the server to the list: `export FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST="db.garden.example.com"`.
    The message gives the entry. See [a dbt project that names its own server](./concepts/builds-exposes-bindings.md#a-dbt-project-that-names-its-own-server).

  `dbt-cloud.tenant_hostname` in `dbt_project.yml` can be written as one variable in the same way.
- **A contract that this release does not know.** A `fluidVersion` of 0.7 or later with no bundled
  schema (`"0.7"`, `"0.7.0"`, `0.8.0-preview.1`) and any `requiredExtensions` entry stop the run
  with exit `1` (`fluid diff --baseline` exits `2`). Way out: write a version that
  `fluid validate --list-versions` prints, such as `fluidVersion: "0.7.6"`, or upgrade
  `data-product-forge`. Take a `requiredExtensions` entry out only if whoever wrote the contract
  agrees that the part may be ignored. See [Schema versions](./cli/validate.md#a-version-this-cli-does-not-know).
  Upgrade every runner before a contract names a newer FLUID version: 0.57.0 is the first release that
  does not act on a version it does not know. An earlier one downloads the schema when it can, and
  goes on by its own older rules.
- **An acquisition build that masks nothing, although its output declares `policy.privacy.masking`.**
  This holds for `dlt`, `meltano`, `airbyte`, `debezium` and `kafka-connect` on every target.
  Before, a note was printed and the column was stored in clear. Way out: do what the last sentence
  of the refusal says. Then look at what such a build has filled already, because those columns are
  there as the source has them. See
  [masking at landing](./advanced/source-aligned-acquisition.md#masking-at-landing).
  A `kafka-connect` or `debezium` build that names no `outputs` can be refused for the masked output
  of another build that names none either: name the `outputs` of one of the two builds.
- **A DuckDB build with `quality.onError: abort_run`,** when a record fails a gate of severity
  `error`. The run fails before the table is written, the position does not move and no dead-letter
  file is made. Before, the record went to that file and the run exited `0`. Way out: set
  `onError: route_to_dlq`. A partitioned table and an object store are different: a failing record
  that reaches the source after the gates were checked fails the run after the other records are written. In
  `incremental_append`, delete the files of the failed run before the next one.
- **A DuckDB build with `delivery.dlq.enabled: false`,** when a record fails a gate of severity
  `error`. The setting was not read before. Way out: remove it to keep the dead-letter file, or set
  `onError: best_effort` to drop the failing records. The run says how many it dropped.
- **A DuckDB build in `incremental_dedup` or `incremental_merge`.** `fluid validate` refuses it,
  and so does `fluid apply` before it reads anything. It wrote the rows of one run over the file.
  Way out: use `incremental_append` with a `cursor_field`, or `full_refresh`. Before you change to
  `incremental_append`, move `.fluid/runs/<product>/<build>/` away and delete the file, so that the
  build loads everything once more.
- **A DuckDB build whose rejected rows cannot be read.** Nothing of the stream is written and its
  position does not move. The message names the stream and the type of the error. Way out: correct
  the value or the gate. A `regex` gate on a number column is reported in DuckDB's words.
- **A dbt model that an earlier release wrote and nobody has filled in,** on every warehouse.
  `fluid apply` stops before dbt builds it, and `fluid validate` fails where the project's files
  show that the build runs it. For a dbt build that runs as a Databricks job, `fluid apply` stops
  where the files show it and warns otherwise. Way out: write the model's SQL and delete its TODO
  lines. A project generated again holds only new placeholders, not the models you wrote by hand,
  and a new placeholder stops too when its table holds rows. A model in which you wrote SQL or a comment is left alone.
- **A Meltano build into a local DuckDB file,** in `incremental_append`, `incremental_dedup` or
  `cdc`, fails where a full refresh of its source fails, such as a column that holds a number in one
  record and text in another. Way out: make the source send one type, or load into a platform that
  a Singer target writes.
- **A Meltano build into a local DuckDB file with a key that cannot be a column,** such as a name
  with a dash, in a later record. The key was dropped before. Way out: rename it at the source.

<a id="lost-rows-0-57-0"></a>

#### Get lost rows back

You need a source that still holds them.

- **A Meltano build into a local DuckDB file,** in any mode, or a DuckDB build that stays in
  `full_refresh`: run it once.
- **A DuckDB build that goes on in `incremental_append`,** also one whose quality gate dropped rows:
  delete the landed file and the folder `.fluid/runs/<contract id>/<build id>/cursors/`, then run it
  once. Without a position it reads the whole source. Do not change to `full_refresh` and back: a
  DuckDB full refresh leaves the old position, and the next append adds rows a second time.
- **A table that dbt replaced:** get it back from what the warehouse keeps, before you run
  anything. See [how to get it back](./cli/generate.md#fluid-generate-transformation).

#### Check before the first run

- **A gate of severity `info` or `warn` no longer keeps a record out of the table.** The record is
  stored, and the log and the run record say how many failed each gate. Set the severity to `error`
  to keep such records out.
- **A NULL passes a DuckDB `range` or `regex` gate now.** Before, the row was in neither the table
  nor the dead-letter file. Add a `not_null` gate for a column that must have a value. Where such a
  column is a required partition key of a Glue table, the run stops and names it.
- **Before a Meltano build moves from a local DuckDB file to a platform with a Singer target,** run
  it once into the local file with this release, or delete
  `.fluid/runs/<contract id>/<build id>/cursors/_singer.json`.
- **A Meltano build in `incremental_append`, `incremental_dedup` or `cdc` reads the whole source**
  into a local DuckDB file. A run takes as long as a full refresh and warns, and rows that the
  source no longer has are not in the table. Set `full_refresh` to say so. A source that sends
  nothing leaves the table as it is, in `full_refresh` too. A Singer target is not affected.
- **A script that reads `passed` in the JSON report of `fluid test` should read `not_checked` too.**
  A rule that is not checked now has `passed: false`, and the exit code does not change.

### What changed

- **DuckDB builds name the gates they do not check,** such as `unique` and `freshness`. See
  [Quality gates](./advanced/source-aligned-acquisition.md#quality-gates-and-the-dead-letter-queue).
- **A `valid_values` rule uses its threshold,** and a rule that lists no values takes them from an
  `enum(...)` column type. Nothing has to change in a contract. See [`fluid test`](./cli/test.md#valid-values-thresholds).
  With such a threshold the next `fluid apply` on Snowflake drops the data metric function that an
  earlier apply attached for the rule.
- **A column of type `enum(...)` no longer fails the schema check of `fluid test`.**
  `fluid contract-validation` still warns `Non-standard column type` for it, so its `--strict`
  fails.
- **A rule that cannot be checked is "not checked", not passed:** `freshness` without a window,
  `anomaly_detection` on `*` without a threshold, and a `schema` rule with no columns. See
  [Rules that are not checked](./cli/test.md#rules-that-are-not-checked).
- **`fluid validate --spec-only` checks only the rules of FLUID.** See
  [`fluid validate`](./cli/validate.md#only-the-rules-of-fluid).
- **A gate with no `onError`** ends as before in a contract of 0.7.1 to 0.7.6: the run fails, and
  now says why. From 0.7.7 on it follows `route_to_dlq` and goes on.
- **The schema error for a boolean where a text is expected says to quote it,** such as `"NO"`.
- **0.7.7 accepts again** an `enum(...)` type as 0.7.6 took it, a `dagId` or `taskId` longer than
  250 characters and a version longer than 256. `fluid validate` warns in each place, so
  `--strict` still fails. See [old forms](./cli/validate.md#old-forms-that-0-7-7-accepts).
- **`fluid validate` notes the experimental parts of 0.7.7** that a contract uses. See
  [the note](./cli/validate.md#experimental-parts-of-0-7-7).
- **`fluid init` and the bundled blueprints write 0.7.6 contracts.**
- **`fluid import meltano`, `singer`, `airbyte` and `dlt` write a valid contract whatever the names
  are.** A space or a letter such as `ü` becomes `_`.
- **A preview version comes before the finished one:** `0.8.0-preview.1` is not equal to `0.8.0`.
- **A plugin that calls `load_contract_with_overlay` gets the same version refusal.** See
  [the contract loading API](./advanced/contract-loading-api.md).
- **The authoring skill and `fluid forge` ask for four facts.** See [`fluid forge`](./cli/forge.md#questions-that-stay-open).
- **The list of endpoint names that litellm reads covers litellm 1.116.0:**
  `ANTHROPIC_GOOGLE_CLOUD_BASE_URL`, `ANTHROPIC_GOOGLE_CLOUD_API_BASE` and `BIVIA_API_BASE`. A
  project `.env` file may set one only together with `FLUID_LLM_API_KEY`.

### Known issues

- **`fluid test` on Snowflake checks no quality rule for a column that the contract writes in lower
  case.** `fluid apply` creates `loan_id` as `LOAN_ID`, the rule asks for `"loan_id"`, and the report
  says `was not executed: the snowflake engine failed`. 0.56.0 does this too. Write the column names
  of the contract in upper case, in the schema and in the rules. For `fluid apply` they are the same
  columns. *(Repaired in 0.58.0.)*
- **`fluid test` on AWS looks in `us-east-1`, whatever region the binding names,** and then says that
  the table does not exist. 0.56.0 does this too. Pass `--region`. *(Repaired in 0.58.0.)*
- **A DuckDB build that reads a file in a folder,** such as `streams: [./data/people.csv]`, stops with
  `FileNotFoundError` at the first record that fails a gate of severity `error`. Nothing is written,
  so no record is lost. Put the file beside the contract: `streams: [people.csv]`.
  *(Repaired in 0.58.0.)*

The [changelog](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) lists the others.

## Changes in 0.56.0

`0.56.0` needs Python 3.11 or later, checks more before it acts, and no longer overwrites or drops some things without being asked. Some runs that passed on 0.55.0 stop now. The first list below holds what can stop an ordinary run or touch data. After it come the changes by area: read the ones you use.

::: warning Python 3.10 ends
`fluid` needs Python 3.11 or later. An environment on Python 3.10 stays on `0.55.x`, which pip selects by itself. Python 3.10 has had no security fixes since October 2026. Files that `fluid` generates, such as Dockerfiles and CI pipeline files, use Python 3.12.
:::

<a id="upgrade-notes-0-56-0"></a>

### Upgrade notes

#### Read first

Do these first, in this order:

1. **Before you upgrade, set `FLUID_RUN_ID`, and remove a `ref_root` that is not wanted.** A pipeline half way through at the upgrade, with `FLUID_WORKSPACE_ROOT` set, needs `FLUID_RUN_ID`. A `ref_root` beside the `workspace:` mapping takes effect now. Also before the upgrade: remove `expire` and `partitionBy` from a Snowflake table whose rows must all stay, raise `fluidVersion` of a contract you serve with `fluid mcp output-port serve` to what it uses, and add `--force` to an import that runs into the same file again.
2. **Upgrade every runner that shares a state together, before the first apply,** when your BigQuery contracts have two tables of one name. Make saved plans again. See [BigQuery tables of one name](#bigquery-two-tables-0-56-0).
3. **AWS: look at the policy of a bucket that is there already, before the first `fluid apply` that writes one for it.** The apply replaces the bucket's whole policy, a `Deny` in it included, and the data-loss gate does not see that. To keep it, set `bucketPolicy: none` on every expose whose files are in that bucket. That keeps a policy that forge-cli has never written. One that it has written goes away with `none`: save it, and follow the data-loss gate under [Bucket policy](./providers/aws.md#restricted-readers-0-56-0). Before that apply, also name in `location.path` where a build keeps a table's files when that is not `<database>/<table>/`, and grant a reader in another account the other tables it needs. See [Bucket policy](./providers/aws.md#restricted-readers-0-56-0).
4. **Glue tables without a partition projection: look at what is under the table's location before the next `duckdb` build.** That build registers the folders of all earlier runs, so Athena returns their rows to whoever can read the table. Remove what should not be read. See [Glue partitions](#glue-partitions-0-56-0).

What stops:

- **Python 3.10.** Move runners and images to 3.11 or later.
- **`fluid ship` can stop at validate.** With `--env <name>` it stops for a contract that has other environments and none of that name, except `dev` and the platform of the base contract. So do `fluid validate`, `fluid test` and `fluid contract-validation` with `--env <name> --strict`. Way on: pass an environment that the contract has, or add `overlays/<name>.yaml`. *([forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))*
- **Imports no longer overwrite.** A command that would replace a file that holds something else exits 1. Way on: add `--force` to pipelines that import into the same file again and again. See [Imports](#imports-0-56-0).
- **`fluid mcp output-port serve` checks the contract against its schema.** Way on: before you upgrade, raise `fluidVersion` to what the contract uses, and run `fluid validate` with the `--env` you serve with. See [MCP output port](#mcp-0-56-0).
- **`fluid generate iac` checks the contract against its schema.** A contract that fails it gets no module. Way on: correct the contract. If you applied a module for such a contract before, read [these steps](#generate-iac-state-0-56-0) before the next `tofu apply`, which can revoke grants.
- **dbt on Snowflake tables with grants, masks or row filters.** The first `fluid apply` can stop a dbt build that ran before. Way on: keep your SQL first (`--overwrite` replaces it), generate again with `--overwrite`, then put it back, right after the upgrade and before the next scheduled run. Generate again also without a stop when a build's `outputs` are empty or name no `exposeId`, or when several dbt builds use one folder. See [declared table](./providers/snowflake.md#dbt-declared-table-0-56-0).
- **dbt on Databricks.** A build that would fill another table than a protected one stops. A dbt build that writes tables in more than one catalog or schema is refused at generate, protected or not. See [protected tables](./providers/databricks.md#dbt-protected-table-0-56-0).
- **dbt on BigQuery tables with grants, masks or row filters.** A model whose SQL moves a governed table stops, also through `dataset` or `project`. So does a build that nothing names a project for. Give tables in different datasets a build each. See [dbt tables](./providers/gcp.md#dbt-governed-table-0-56-0).
- **A dbt build that does not name its warehouse, or writes two,** can stop. See [Which warehouse](./concepts/builds-exposes-bindings.md#dbt-warehouse-0-56-0).
- **A strict region policy, or a region in `deniedRegions` under any mode, asks about more places,** a build's own region and the region settings of a connector included. See [More places](./concepts/sovereignty.md#regions-0-56-0).
- **AWS: a column or row restriction beside a grant to the role's account or a SAML group is refused.** `fluid validate --strict` and `fluid ship` also fail where a SAML group is denied a column and another group of its provider, or a role of its account, reads it, and where a filtered group stands beside an unfiltered one. See [Sets of principals](./providers/aws.md#sets-of-readers-0-56-0).
- **AWS: `--strict` and `fluid ship` fail for a restricted reader where `registerLocation` is left out,** and an apply that would remove a `Deny` from a bucket policy stops. See [restricted readers](./providers/aws.md#restricted-readers-0-56-0).
- **An apply that writes to an `<account>-fluid-data` named in another field** stops when the bucket is not yours. See [The bucket](./providers/aws.md#default-bucket-0-56-0).
- **Saved catalog sources sign in as they were saved, or stop.** See [the catalog sources](./cli/catalogs/README.md#three-guarantees-that-hold-across-every-catalog).
- **Several outputs with different masking in one `duckdb` build, and local outputs with masking from `dlt`, `meltano` or `airbyte`, are refused.** Way on: a `duckdb` build for each masked output, and look at the files that are there. See [Masking at landing](./advanced/source-aligned-acquisition.md#masking-at-landing).
- **A federation endpoint with a user name is refused.** If the name is a token, make it invalid. See [the endpoint](./concepts/federation.md#a-password-in-the-endpoint).
- **A DAG is no longer generated for a contract with `metadata.snowflake_connection_id`.** Remove the key, and set `FLUID_AIRFLOW_SNOWFLAKE_CONNECTION` where you generate the DAG.
- **On macOS and Linux, a local path with a backslash stops on DuckDB,** and on DuckDB 2 so does a repository that holds a folder or link with one. With DuckDB 2 a run also stops where there are more than 400,000 files and folders to look at, or a folder there cannot be listed. See [the path check](./advanced/duckdb-sandbox.md#the-path-check-on-duckdb-2-0).

What touches data:

- **dbt: a placeholder model from an earlier release can replace a table with rows of NULLs or with none.** The upgrade alone does not protect a project that an earlier version generated. A project generated with 0.56.0 stops instead where its table holds a row or is no table. Way on: do not run the old project while a model has no SQL of its own; generate it again into an empty folder, or write the SQL first. After a `flat` forge from a warehouse, do not run the project at all. See [dbt](#dbt-0-56-0).
- **BigQuery: removing a column deletes its data, and `fluid apply` now stops first.** Through 0.55.0 it dropped a column that the contract did not name. A contract that names no columns is not stopped. Way on: name the column, or take it out of the dbt model's SQL first if a model writes it, and give `--allow-data-loss` once. `fluid apply --mode dry-run` names it beforehand.
- **dbt on BigQuery: a table that dbt rebuilt may have lost its partitions.** Way on: [repair it](#dbt-bigquery-layout-0-56-0).
- **Snowflake: `lifecycle.expire: true` now deletes rows.** Without `--allow-data-loss` the first `fluid apply` is refused; with it the rows go. Way on: to keep every row, remove `expire` and `partitionBy` before you upgrade.
- **Snowflake: `tofu destroy` can still drop schema `PUBLIC`** from a state that holds it. Way on: run `fluid apply` once with 0.56.0 before you move or destroy such a product.
- **Snowflake: the first `fluid apply` overwrites column comments edited by hand.** Way on: copy each text you want into the column's `description` first.
- **BigQuery: an `incremental_append` build can have left out the rows of a failed load,** also when later runs ended with success. Way on: [bring them back](#incremental-append-0-56-0) while the source still has them.
- **Buckets: an `incremental_append` build that writes the same object in each run left only the newest rows there.** Such a run now stops before it reads anything. Way on: see [Incremental builds](#incremental-append-0-56-0).
- **DuckDB and ingest builds could land rows in the wrong place.** Way on: check the outputs listed under [Builds](#builds-0-56-0) and run the build again.
- **Stage 11 of `fluid ship` deletes the DAGs of a product that schedules nothing now,** on a local path or `git+ssh://`. Way on: check that this is what the product's schedule means before the first run.
- **Google Cloud: a resource made for an expose on another platform is planned for removal.** Way on: to keep it, [take it out of the state](#state-commands-0-56-0) before you apply, a table together with its dataset.
- **BigQuery: two tables of one name get new state addresses.** Upgrade runners that share a state together. Way on: use `fluid apply`, or run the `tofu state mv` commands that `fluid generate iac` prints before you plan.
- **AWS: an existing table that forge only maintains leaves the state.** Way on: apply once with the contract unchanged before you remove, rename or move such an expose.
- **`fluid apply --mode create-only` fails when a local file exists.** Way on: use `--mode amend`.
- **AWS: a reader in another account that the contract restricts loses direct access to the table's files** at the next apply, and a grant opens the files of its own table only. Way on: `registerLocation: true` and Lake Formation. See [restricted readers](./providers/aws.md#restricted-readers-0-56-0).
- **AWS: `governance.lakeFormation.rowFilter` alone filters nothing for a reader.** Use `policy.authz.rowFilters`. See [restricted readers](./providers/aws.md#restricted-readers-0-56-0).
- **Snowflake: after the first dbt build, look for a stray table beside a table with grants or policies, and drop it.** See [declared table](./providers/snowflake.md#dbt-declared-table-0-56-0).
- **BigQuery: a table that dbt filled through `alias`, `schema`, `dataset`, `database` or `project` in the model SQL stays without the policies.** Look who can read it. See [dbt tables](./providers/gcp.md#dbt-governed-table-0-56-0).

#### Contracts, validation and CI

- A workspace run of `fluid validate`, and `fluid datamesh-manager publish` with `--validation-mode strict`, fail for a contract that `fluid validate <contract>` refuses. `fluid validate --strict` in a workspace fails for a product with any warning. *([forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))*
- A check of `fluid validate` that stops with an unexpected error is an error finding (`ERR_CONTRACT_CHECK_FAILED`), where the contract was reported valid. *([forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))*
- `fluid validate --probe` exits 1: leave the flag out. It never checked anything. To check live, run `fluid secrets check <contract> --resolve` and `fluid doctor --contract <contract> --operation apply --live`. *([forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))*
- `fluid test` fails for a local expose whose required column holds nulls. Fill the column in the build, or declare it `required: false`. *([forge-cli #1531](https://github.com/Agenticstiger/forge-cli/pull/1531))*
- A bucket written as an address or with a folder (`lake/`, `lake/raw`) is refused, on every platform. Write the name alone and put the folder at the start of `location.path`. A Snowflake volume or a BigQuery Iceberg table that exists would move: also write its present address in `location.warehouse`, which the message gives. *([forge-cli #1566](https://github.com/Agenticstiger/forge-cli/pull/1566))*
- `image_signature` is refused: forge never checked it. Remove it and enforce signatures where they can be checked. `fluid diff --baseline` still accepts a baseline that has it. In Python, `execute_airbyte_build` and `AirbyteRunner` no longer take an `image_verifier`. See [Image signature verification](./advanced/source-aligned-acquisition.md#image-signatures). *([forge-cli #1568](https://github.com/Agenticstiger/forge-cli/pull/1568))*
- An option of an alert route or a maintenance plugin whose name ends in the word `pass`, `pat`, `pw`, `pwd` or `salt` (`db_pass` or `githubPat`, for example), or names a credential after an abbreviation in capitals, is refused. Take the value out, or rename an option that holds no secret. *([forge-cli #1571](https://github.com/Agenticstiger/forge-cli/pull/1571))*
- A contract that declares two objects at one OpenTofu address is refused. See [these steps](#one-address-0-56-0). *([forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))*
- `fluid diff --baseline --fail-on-breaking` fails on changes it passed before: a model, use case or permission taken from AI systems; a lower or first `maxTokensPerDay` or `maxTokensPerRequest`; a change of what `deniedRegions` refuses or of where MCP gateway callers must be; and, under `enforcementMode: strict` (the default), a change of what `allowedRegions`, `jurisdiction`, `dataResidency` or `crossBorderTransfer` enforce, or the step to or from `strict`. A first `sovereignty` block without a mode is strict. A region taken off `allowedRegions` under `audit` or `advisory` passes now. See [`fluid diff`](./cli/diff.md#contract-version-diff). *([forge-cli #1530](https://github.com/Agenticstiger/forge-cli/pull/1530))*
- `planDigest` covers the new `contentDigest` field, so a contract planned again has another digest: approve the new plan, or apply the old one, which still works, also with a build that names a `computeClass`. Compare two runners by `contentDigest`. *([forge-cli #1589](https://github.com/Agenticstiger/forge-cli/pull/1589))*
- `fluid generate ci` stops on a `$ref` that does not resolve, and `fluid product-add` fails on a contract whose fragments do not compose. A contract with a key written twice is not found as an upstream. dbt run records of a build kept in a fragment are written under its own product from now on. *([forge-cli #1584](https://github.com/Agenticstiger/forge-cli/pull/1584))*
- A `ref_root` beside the `workspace:` mapping takes effect now. Remove it if that is not wanted. *([forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))*
- A command that Ctrl-C stops exits 130. After an interrupted `policy-apply` or `schedule-sync` stage, `fluid ship` asks for `--acknowledge-inspected`. *([forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))*
- `fluid init --template`, `--quickstart` and `--yes` without an LLM refuse a folder that is not empty. A folder that holds only `.git` is fine. An importer plugin gets placeholders outside SQL, connections and task arguments written apart, so nothing fills them in. *([forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))*
- Give a container at least 30 seconds between SIGTERM and SIGKILL, so OpenTofu can end. OpenTofu runs without the terminal, so sign in before the command. *([forge-cli #1547](https://github.com/Agenticstiger/forge-cli/pull/1547))*
- A state file or data directory below the project that is a link leading outside it stops `fluid apply`, `fluid plan --tofu`, `fluid diff` and `fluid verify --state-drift`. Put the state file in the link's place. Or keep the whole workdir in another folder with `--workspace-dir`, and move the state file into it first: `--workspace-dir` alone starts from an empty state. For a shared data directory, set `TF_DATA_DIR` to its absolute path. *([forge-cli #1541](https://github.com/Agenticstiger/forge-cli/pull/1541))*
- With `FLUID_WORKSPACE_ROOT` set, `.fluid/run-id.txt` and `.fluid/agents/` are under that folder, which must be writable. A pipeline half way through at the upgrade needs `FLUID_RUN_ID`. *([forge-cli #1546](https://github.com/Agenticstiger/forge-cli/pull/1546))*
- A project whose `.fluid` or `.fluid/agents` links to a folder outside it is refused by the `data-model` commands and `fluid agents prune`; `fluid forge` runs but keeps no cost record or forge receipt there. Move the runs inside, point the link inside, or set `FLUID_WORKSPACE_ROOT` to the folder whose `.fluid` should hold the records. For `fluid forge` the variable moves the cost record, not the forge receipt. *([forge-cli #1564](https://github.com/Agenticstiger/forge-cli/pull/1564))*
- Environment names of the form `pr-<number>`, in any case, are kept for [previews](./cli/preview.md#environment-names-pr-number-are-reserved). Every command that reads a contract for an environment refuses one, also when a tool that runs `fluid` passes it, and so does `fluid generate ci --fluid-env-default`. Rename such an environment. Write a global option in full: `fluid --log-level DEBUG plan ...`, not `--log-l`. *([forge-cli #1562](https://github.com/Agenticstiger/forge-cli/pull/1562))*
- `fluid validate` warns about a description that holds a credential, so `--strict` and `fluid ship` stop. See [`fluid validate`](./cli/validate.md#validation-notes).
- `fluid test` judges a rule on the declared file also when its name holds `*`, `?` or `[`, so a rule can now fail that passed. See [rules](./cli/test.md#rules-from-contract-quality-and-contract-invariants).
- A run id in `.fluid/run-id.txt` with a space, `/` or `%` is replaced by a new one. Set `FLUID_RUN_ID` instead.
- A log holds the lines of libraries only from `WARNING` up. `FLUID_LOG_WIRE=1` brings them back. Delete `--log-level DEBUG` logs of earlier versions that hold a login, and change the login if somebody else has read the log.
- A project `.env` can no longer set `REGISTRY_AUTH_FILE`; set it in your own environment.
- With `--release-to-require object-lock`, `release.remote.retention` in the run report reads `GOVERNANCE, until <time>`, and a store that sends no `Date` or `LastModified` can be refused. See [the lock](./cli/ship.md#how-long-the-lock-must-hold).
- `fluid diff --impact` lists a changed grant condition. See [the impact report](./cli/diff.md#impact-report-for-a-pull-request).
- A warning names the host that a `profiles.yml` inside a dbt project chooses for your credentials; see [its own server](./concepts/builds-exposes-bindings.md#a-dbt-project-that-names-its-own-server).
- Two exposes on one table with a column restricted in only one: `fluid` says so. See [two exposes](./concepts/builds-exposes-bindings.md#two-exposes-on-one-table).
- A federated digest is fetched from the address that was checked, and a host in an IPv6 range that stands for a public IPv4 address needs an allowlist entry. See [network safety](./advanced/network-safety.md#allowlists-for-outbound-integrations).

#### AWS

- A table that forge only maintains is looked up, not managed. The first apply takes its bucket, database, table and their settings out of the OpenTofu state without changing them. Do not return to an earlier release on such a state. See [these steps](#aws-maintained-0-56-0). *([forge-cli #1557](https://github.com/Agenticstiger/forge-cli/pull/1557))*
- `fluid generate iac` refuses Redshift Serverless workgroup and private endpoint keys that no schema knows. If a module applied from such a contract holds them, the next `tofu apply` deletes the endpoint: read `tofu plan` first. See [these steps](#generate-iac-state-0-56-0). *([forge-cli #1550](https://github.com/Agenticstiger/forge-cli/pull/1550))*
- Two objects at one OpenTofu address are refused. See [these steps](#one-address-0-56-0). *([forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))*
- The next DuckDB build of an unprojected partitioned table registers every partition folder, so Athena can return older rows. See [these steps](#glue-partitions-0-56-0). *([forge-cli #1570](https://github.com/Agenticstiger/forge-cli/pull/1570))*
- An inline-SQL build refuses a place it cannot write. Add `location.path` to an `aws` binding that has none, bind the expose as `local`, or take the output out of `builds[].outputs`. *([forge-cli #1583](https://github.com/Agenticstiger/forge-cli/pull/1583))*
- A contract with both local and cloud exposes: `fluid plan`, and `fluid apply` in a mode that runs no build, refuse it where the run would not do all of it. `--mode amend-and-build` and `--mode replace-and-build` do not, and can exit 0 without creating the cloud tables. Apply the cloud part with `--provider <cloud>` and move local exposes to a contract of their own. A `data_profile` expose can stay, and a contract whose cloud expose is written by something outside forge-cli is unchanged. *([forge-cli #1579](https://github.com/Agenticstiger/forge-cli/pull/1579))*
- Redshift Serverless gets no extra Glue table. The earlier one is forgotten, not deleted, and a `type: schema` rule on the table fails: set `severity: warn` or take it out. Apply once before you remove or rename such an expose, or run `tofu destroy` yourself. See [AWS](./providers/aws.md).

<a id="gcp-0-56-0"></a>

#### BigQuery and Google Cloud

- forge no longer plans or generates for the project of your Application Default Credentials. Set `binding.location.project`, or one of `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT`, `CLOUDSDK_CORE_PROJECT` or `FLUID_PROJECT`, or pass `--project`. The order changed: these are now read as listed, where `GOOGLE_CLOUD_PROJECT` came before `FLUID_PROJECT` and `fluid export` read them the other way round, so a run with several set can take another project. For `fluid diff`, `--project`, which defaults to `FLUID_PROJECT`, comes before all of them. Without one, `fluid diff` and `fluid export` stop, and the module of `fluid generate iac` and `fluid apply` leaves out what a trigger adds, with a warning. *([forge-cli #1543](https://github.com/Agenticstiger/forge-cli/pull/1543))*
- A DuckDB or inline SQL load into BigQuery takes the project only from `binding.location.project`, `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT` or `CLOUDSDK_CORE_PROJECT`, not from `FLUID_PROJECT` or `--project`. A dlt build also reads `GCP_PROJECT`, `BIGQUERY_PROJECT` and `PROJECT_ID`, after those.
- A load or a dbt build that nothing names a project for stops, also under `fluid apply --dry-run`. dbt can build in another project than before when the bindings name one, when `GOOGLE_PROJECT` and `GOOGLE_CLOUD_PROJECT` differ, or when `GCP_PROJECT` differs from one of the other variables; set `execution.runtime.resources.project` to choose. A `sources.yml` source whose upstream contract is not found still reads `GCP_PROJECT`: set `FLUID_SOURCE_DATABASE` or unset it. A dbt project generated before still reads `GCP_PROJECT` only, until you save your changes and generate it again with `--overwrite`. *([forge-cli #1578](https://github.com/Agenticstiger/forge-cli/pull/1578))*
- A dlt or Meltano build into BigQuery uses the binding's project and region, and one whose BigQuery outputs are in different projects or regions is refused. If your data must stay in a region, [check where your datasets are](#dlt-bigquery-0-56-0). *([forge-cli #1563](https://github.com/Agenticstiger/forge-cli/pull/1563))*
- Two tables of one name in two datasets, or names in one dataset that differ only in `-` and `_`, are both created. See [these steps](#bigquery-two-tables-0-56-0). *([forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529))*
- Two tables whose restricted columns would get one policy tag are refused. Two exposes that name the same dataset and table are one table, unless they name two different projects. Run `fluid validate` on contracts with `columnRestrictions`, rename one table, apply, and check in the Google Cloud console who could read under that policy tag until then. *([forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529))*
- The column check does not cover the apply that follows a dbt build in the same run: a column added since the run's first apply is dropped, with a warning. To rename a column without losing values, add the new one, copy, then take the old one out with `--allow-data-loss`. A column dropped earlier can be restored with [time travel](https://docs.cloud.google.com/bigquery/docs/time-travel) while its window lasts. *([forge-cli #1600](https://github.com/Agenticstiger/forge-cli/pull/1600))*
- No Google Cloud resource is made for an expose on another platform. If an earlier apply made such a resource, the next plan removes it, and `fluid apply` stops without `--allow-data-loss`. With it, a bucket is removed with its content, unless its binding has a `location.path`: then it must be empty first. To keep a resource, [take it out of the state](#state-commands-0-56-0), a table together with its dataset. *([forge-cli #1579](https://github.com/Agenticstiger/forge-cli/pull/1579))*
- `fluid policy compile` lists the access that `fluid apply` deploys: principals with their kind (`user:ana@example.com`) and deployed roles (`write` on a table is `roles/bigquery.dataEditor`). Update checks that read `bindings.json`. A `gcs_file` expose without `platform` is no longer listed. *([forge-cli #1538](https://github.com/Agenticstiger/forge-cli/pull/1538))*

#### Snowflake

forge now deletes expired rows, checks the account a binding names, writes column descriptions to existing tables, makes private preview copies for pull requests, runs builds on the warehouse of their compute class, and only names the schema `PUBLIC`.

- **Row expiry.** An expose with `lifecycle.expire: true` needs `binding.location.partitionBy` naming one `DATE` or `TIMESTAMP` column, and starts deleting on the first `fluid apply` with `--allow-data-loss`: rows older than `lifecycle.retention` go within minutes. Without the flag that apply is refused. `fluid validate` also refuses `expire` on a view or an Iceberg table, without `retention`, or set differently by two exposes of one table. Check your contracts, and your pipelines for `--allow-data-loss` and `ALLOW_DATA_LOSS=true`. A module that you apply with `tofu` has no such check. See [Row expiry](./providers/snowflake.md#row-expiry). *([forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))*
- **Schema `PUBLIC`.** Upgrade, run `fluid apply` while the contract still names `PUBLIC`, and only then move it or run `tofu destroy`. Moving does not move the data: the apply destroys the tables in `PUBLIC`, so keep a copy. Once the contract has left `PUBLIC`, a plain `tofu apply` does not cover a state that still holds the schema. If a plan shows the schema `PUBLIC` as destroyed, [take its address out of the state](#state-commands-0-56-0) and do not pass `--allow-data-loss`. In a database that another product creates, declare the containers as shared. See [Schema `PUBLIC`](./providers/snowflake.md#schema-public). *([forge-cli #1613](https://github.com/Agenticstiger/forge-cli/pull/1613))*
- **Account.** A `binding.location.account` that names another account than your settings stops the run: point the settings at the account the contract names, or correct the contract. `fluid diff` and `fluid verify --state-drift` then do not compare the state, and `fluid diff --exit-on-drift` ends with exit 2. Remove an `app-` prefix from `SNOWFLAKE_ACCOUNT`, which the provider reads as the organization name. `fluid validate` refuses a value that is no account identifier, and exposes that name different accounts or locators. See [The binding's account](./providers/snowflake.md#the-binding-s-account). *([forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528), [#1608](https://github.com/Agenticstiger/forge-cli/pull/1608))*
- **Column comments.** `fluid plan --tofu` names the columns whose comment would change, up to ten for each table, but not the text now in Snowflake: read it with `DESC TABLE`. A column with no description keeps its comment. `fluid diff` can show a table as `pending` for this alone. See [Column comments](./providers/snowflake.md#column-comments). *([forge-cli #1537](https://github.com/Agenticstiger/forge-cli/pull/1537))*
- **A module applied from a contract that `generate iac` refuses now.** The next `tofu apply` can revoke grants and take a row access policy off a table. Follow [these steps](#generate-iac-state-0-56-0) first. *([forge-cli #1550](https://github.com/Agenticstiger/forge-cli/pull/1550))*
- **Two objects at one address** are refused. The warehouse may hold only one of two such tables. See [these steps](#one-address-0-56-0). *([forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))*
- **dbt placeholders.** A table that a placeholder replaced can come back from Time Travel, for 1 day unless you set another time. See [these steps](#dbt-restore-0-56-0). *([forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))*
- **Compute classes.** With a `fluid.compute.yaml`, `SNOWFLAKE_WAREHOUSE` no longer chooses the warehouse of a build. Add `snowflake.defaultClass`, or a build that names nothing runs on `COMPUTE_WH`. A `resources.warehouse` or `binding.properties.warehouse` must be one the policy lists for the environment. `fluid apply` now reads the file for each Snowflake build, also where the contract names no class: the file must be valid, and a build that gets the default class needs an environment the class has a warehouse for (`--env`, `defaultEnvironment` or `--warehouse`). A `binding.location.warehouse` that Snowflake takes only in quotes, such as `loans-wh`, is refused. A build that names a class with no policy file, and a saved plan that records no warehouse for a class, are refused: plan again. A plan made by 0.55.0 or earlier is not: it runs as it did, without the class, and a warning says so. A dbt profile of your own that names a warehouse in plain text still wins; write `"{{ env_var('SNOWFLAKE_WAREHOUSE') }}"`. dbt applies no statement timeout of a class. See [Which warehouse a build runs on](./cli/compute.md#which-warehouse-a-build-runs-on). *([forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))*
- **The policy file.** `fluid.compute.yaml` above the contract's folder is read, in a git repository, only inside it; where there is no repository, only when `fluid.workspace.yaml` names a `ref_root`; and never from the filesystem root, a home folder or a temp folder. A hard-linked file is not read, and a Snowflake contract beside a policy file that cannot be used no longer bundles. Put the file beside the contract where these apply. `fluid verify --release` with a contract file now compares the policy, so any byte changed since sealing is a mismatch. Build and apply a bundle with the same release: an older one refuses a release apply of a bundle that holds the file. *([forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))*

#### Databricks

- A dbt placeholder model from an earlier release can replace a table, or lose it. Do not run such a project, and ask who runs the warehouse for its history if a table is gone. See [these steps](#dbt-restore-0-56-0). *([forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))*
- A dbt build whose table has another name than its expose, or whose expose has a `contract.version`, builds the declared table after you generate the project again, unless a warning names the table. See [these steps](#databricks-table-name-0-56-0). *([forge-cli #1581](https://github.com/Agenticstiger/forge-cli/pull/1581))*

<a id="dbt-0-56-0"></a>

#### dbt

- **Placeholders.** A model file with `TODO`, `cast(null as ...)` for each column or only `select 1` has no SQL of its own. Do not run dbt in a project that an earlier release generated while it has such a model. After a `flat` forge from a warehouse, do not run that project at all. If dbt ran there, a table can hold NULL rows, another model's rows or one row with the value 1, or be a view or gone. [Get it back](#dbt-restore-0-56-0) before anything else runs. *([forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))*
- **A stage without SQL** is now built empty. Before, with `dependsOn` it copied the stage before it. In a new environment nothing stops, and the models after it are empty too. If you want the copy, write `select * from {{ ref('...') }}`. *([forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))*
- **A second writer.** A model in `models/marts/schema.yml` no longer gets the name of a table that only another build writes. Stop the dbt runs, then check [these cases](#dbt-second-writer-0-56-0). *([forge-cli #1610](https://github.com/Agenticstiger/forge-cli/pull/1610))*
- **Regenerate.** `--overwrite` replaces files and deletes none. Save your own changes first. Delete the old skeletons it names, and generate each dbt build that shares a folder. `outputs` that name no expose of the contract, such as a table name, now count as none: the build is taken to write each expose that no other build names, and `fluid validate` can refuse it for its platform or a column type. Write the `exposeId`s into `outputs`, and the platform into `execution.runtime.platform`. *([forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))*
- **BigQuery profile and location.** An existing project reads `GCP_PROJECT` only. Save your own changes, then generate again with `fluid generate transformation --overwrite`, or write the dataset location into `profiles.yml`. Where `fluid apply` writes the profile, a region in the binding now wins over `GCP_REGION`; if your datasets are elsewhere, set `execution.runtime.resources.location`. Exposes of one dataset must not name different regions. When you start dbt yourself, set `FLUID_DBT_LOCATION` and `FLUID_DBT_PROJECT` for another environment. *([forge-cli #1587](https://github.com/Agenticstiger/forge-cli/pull/1587), [#1591](https://github.com/Agenticstiger/forge-cli/pull/1591))*
- **Probe.** A dbt build fails when `dbt --version` takes more than 60 seconds: set `FLUID_DBT_PROBE_SECONDS` higher. To run dbt in Docker on purpose, leave no dbt with the adapter in `DBT_EXECUTABLE`, on `PATH` or beside the Python that runs `fluid`. *([forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))*
- **Import and tests.** Import a dbt project again when its metrics use an offset, a filter or an alias on an input. Run `fluid generate dbt-tests` again for a primary key of several columns. *([forge-cli #1576](https://github.com/Agenticstiger/forge-cli/pull/1576))*
- **File names.** A later release numbers the files of a multi-stage SQL build in dependency order. If a script names them, declare the stages in that order now. *([forge-cli #1525](https://github.com/Agenticstiger/forge-cli/pull/1525))*
- Names that cannot be written as text are refused, in a model sidecar, in the names given to dbt and in a consumed product's `binding.location`. See [`fluid generate transformation`](./cli/generate.md#fluid-generate-transformation).
- `--emit-ddl-dir` quotes a name that is not plain and leaves out a table it cannot write, with exit 1.

<a id="builds-0-56-0"></a>

#### Builds and ingestion

- A dlt, Meltano or Airbyte build whose rows would stay on this machine while the expose is elsewhere fails now. See [the cases](#local-landing-0-56-0). *([forge-cli #1559](https://github.com/Agenticstiger/forge-cli/pull/1559))*
- DuckDB acquisition builds without an `id` could fill each other's outputs. Give each an `id` and run again. See [the cases](#acquisition-outputs-0-56-0). *([forge-cli #1603](https://github.com/Agenticstiger/forge-cli/pull/1603))*
- A DuckDB acquisition bound where it cannot write is refused. Rows of an earlier run are in `out/` beside the contract: add `location.path` or split the build, and run it again. An incremental build goes on from its last position, whatever the place: before its first run into the bucket or the table, remove `.fluid/runs/<product>/<build>/cursors/`, or only newer rows arrive there. That also holds for a build with `platform: s3`, `glue`, `athena`, `redshift`, `gcs` or `google` whose rows went to a local folder before. In a bucket, `incremental_append` needs `partitionBy` for a Glue table, and another path in each run without one. A build that wrote `out/` on purpose needs `platform: local`. *([forge-cli #1586](https://github.com/Agenticstiger/forge-cli/pull/1586))*
- A build no longer reads `properties.dlt`, `.meltano`, `.airbyte`, `.delivery` or `.quality` from the first build: copy shared settings to each ingest build. Two builds of one engine need an `id` each. `outputs`, where given, must name an expose, and a build beside other builds and several exposes has to name them. *([forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))*
- A build with `language` `python`, `pyspark`, `scala` or `r` is not run as SQL; an apply that would run it exits 1. Spark, Flink and Databricks builds are unchanged. In a project from `etl_pipeline` or `ml_pipeline`, use `pattern: hybrid-reference`, `repository: ./src` and `properties: {model: main}`, and write `src/main.py`. If `properties.sql` is SQL, remove `language` instead. *([forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522))*
- Two `kafka-connect` or `debezium` builds with one connector name, or two Debezium builds with one `server_name`, on one cluster are refused. Leave the build that ran last as it is, and set `connector_name` (and `server_name`) on the other. Debezium builds on one database also need `source.connection.slot_name` or `server_id` on the other; its stream starts with its next run. Two Debezium builds with a `connector_name` each but one `server_name` can both be running and share the prefix of their topics: set another `server_name` on one. It then writes into topics with the new prefix, and Debezium probably takes a new snapshot of its tables, so move the readers of its topics. *([forge-cli #1535](https://github.com/Agenticstiger/forge-cli/pull/1535))*
- `tokenize_pii` in `preLand` only scans, and has always landed the values as they are. If you relied on it, look at what landed and declare `policy.privacy.masking`. *([forge-cli #1583](https://github.com/Agenticstiger/forge-cli/pull/1583))*
- With `watermark.allowedLateness` and two or more streams in one DuckDB build, landed and `__late_events` files can be wrong. A full refresh writes them again. For an incremental build, remove its landed files, `__late_events` files and cursors (`.fluid/runs/<product id>/<build id>/cursors/`) together, while the source still holds every row. *([forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522))*
- `fluid verify` no longer fails for a missing table when the only build that writes it has no `pattern` and an engine other than `sql`. If forge-cli runs that build, add its `pattern`, or use `--require-every-port`. *([forge-cli #1558](https://github.com/Agenticstiger/forge-cli/pull/1558))*
- The host of a JDBC Iceberg catalog needs an entry in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`, and the address has fixed forms. See [network safety](./advanced/network-safety.md#allowlists-for-outbound-integrations).
- `tokenize_pii` changes no value. `validate` and `plan` say so.

#### Schedules

- `schedule: manual` or `none` ran every night. Make the file again; write a cron to keep the nightly run. An Airflow DAG with `orchestration.dagConfig.schedule` ran at 02:00; made again it runs at its own time. A schedule or timezone that cannot be read now fails: use a five-field cron, `hourly`, `daily`, `midnight`, `weekly`, `monthly`, `yearly` or `manual`, and an IANA timezone. *([forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560))*
- With `fluid generate schedule`, `fluid generate-airflow` and `fluid scaffold-composer`, an id that starts with a digit gets a new file name: delete the old file, or Airflow runs the tasks twice. `fluid export` keeps the old name. `fluid generate schedule` refuses such an id for a contract with scheduled builds. Two contracts with one DAG name stop the second command. `fluid export` keeps a file that was not generated for the same contract. *([forge-cli #1565](https://github.com/Agenticstiger/forge-cli/pull/1565))*
- `fluid scaffold-composer` and `fluid generate-airflow` no longer replace a DAG file that forge did not write: move it, or add `--force`. Run `fluid scaffold-composer` again for a contract with `schedule`, `timezone` or `orchestration.schedule`. It refuses builds on different schedules, a build that a dataset update starts, and a six-field cron. In the trigger of a build write `@daily`, not `daily`; `fluid generate schedule` writes a DAG for each schedule. *([forge-cli #1540](https://github.com/Agenticstiger/forge-cli/pull/1540))*
- Stage 11 of `fluid ship` retires the DAGs of a product with nothing to schedule, on a local path or `git+ssh://`. DAGs from hand-declared `orchestration.tasks` carry no mark: remove them by hand. *([forge-cli #1536](https://github.com/Agenticstiger/forge-cli/pull/1536))*
- Make every Prefect file again: an old one does not load in Prefect 3. See [these notes](#prefect-0-56-0). *([forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))*
- Dagster jobs come from one renderer. `fluid export --engine dagster` exits 1 for a task it has no code for. See [these notes](#dagster-0-56-0). *([forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))*
- Exported Snowflake jobs: an account from the project's `.env` file is refused in every way it can be written.

<a id="imports-0-56-0"></a>

#### Imports

- `fluid import singer`, `meltano`, `dlt` and `dbt` accept `--force` and ignore it in 0.55.0, so add it before you upgrade. Add it with the upgrade to `fluid import` over a folder, `fluid odcs import`, `fluid odps import`, `fluid forge data-model from-ddl`, `from-intent` and `from-source`, `fluid init --discover`, `fluid product-new` and `fluid market --instantiate`. A symbolic link at a place these write is refused, with `--force` too. *([forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))*
- A forged data vault or dimensional model has table names of its own. See [these notes](#forged-models-0-56-0). *([forge-cli #1607](https://github.com/Agenticstiger/forge-cli/pull/1607))*
- A contract forged again from BigQuery or Snowflake uses declared keys, so relationships and key marks can differ. To keep a guessed relationship, write it under `semantics.relationships`. On Snowflake a new column label becomes an object tag at the next apply. *([forge-cli #1590](https://github.com/Agenticstiger/forge-cli/pull/1590))*
- `fluid forge data-model from-source` stops for a table whose catalog lists no columns. Choose other tables with `--tables`, or add the schema in the catalog. *([forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))*
- `labels.provenance` and `labels.agenticStageManifest` are no longer JSON. Read `source_summary.forge_record` in the model file that `labels.modelSidecar` names. *([forge-cli #1551](https://github.com/Agenticstiger/forge-cli/pull/1551))*
- Credentials in nested settings become `{{ env.NAME }}` variables. A contract imported before is not changed: look through its `source.connection` and replace a credential that was committed. See [`fluid import`](./cli/import.md#secrets-stay-out-of-the-contract).

#### Exports and publishing

- ODPS 4.1 and 4.2 documents (4.2 is written by `fluid generate artifacts --emit opds` and `fluid ship`) and ODCS exports state only what the contract says, so they can lose or change values. A consumer of `SLA.availability` or `SLA.freshness` for a contract with several outputs reads `SLA.declarative` and `qos.freshnessSLO`. Check `qos.latencyP95` and `qos.freshnessSLO` in contracts imported from ODCS earlier. An ODCS file that an earlier release wrote holds that value as `latency`, and an import now keeps it as a label: export the file again from the FLUID contract. See [`fluid export-odps`](./cli/export-odps.md). *([forge-cli #1553](https://github.com/Agenticstiger/forge-cli/pull/1553))*
- `fluid publish --target openmetadata` needs `FLUID_CATALOG_OPENMETADATA_DATABASE_SCHEMA`, or `catalogs.openmetadata.database_schema`, as `service.database.schema`. A project `.env` cannot set it. Define the custom properties in OpenMetadata to see the FLUID fields. *([forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))*
- `fluid publish` sends the Command Center the name of a variable, not the login in it. A product that the Command Center can check or deploy only through such a login stops doing so until its owner sets up a connection there or writes a `secretRef`. Replace a login that was sent before. See [what is sent](./concepts/command-center.md#what-fluid-publish-sends).
- Exports and table comments leave out a credential that its surroundings name, in what comes from the contract's own fields. The descriptions of exposes and columns in ODCS and Bitol ODPS exports are not read. Replace a credential written into a contract. See [what a publish carries](./cli/publish.md#what-a-publish-carries).

<a id="mcp-0-56-0"></a>

#### MCP output port

- On Postgres, `format: table` is refused in every version: write `postgres_table`. A key that the contract's `fluidVersion` does not know is refused, and a gateway that starts by itself would not start again. `relationships` in `semantics` and `audience` and `clearance` of a consumer need `0.7.7` (preview); `policy.authz.rowFilters` needs `0.7.6`; `workgroup`, `namespace` and `warehouse` in `binding.location` need `0.7.5`; `mcp` in an expose and the formats `postgres_table`, `athena_table` and `glue_table` need `0.7.4`; `semantics` in an expose needs `0.7.2`. *([forge-cli #1605](https://github.com/Agenticstiger/forge-cli/pull/1605))*
- A DuckDB database file moves from `binding.location.dbFile` to `binding.properties.dbFile` (`attach` the same way). Move it together with the upgrade: an earlier release does not read it there. `binding.location.outputLocation` is refused: set `ATHENA_OUTPUT_LOCATION`. *([forge-cli #1605](https://github.com/Agenticstiger/forge-cli/pull/1605))*
- An `exposeId` that the contract uses twice stops the port too. What stops only a build or an apply, such as a bucket written as an address or two builds with one connector name, does not.
- The port can open up to eight connections to PostgreSQL. *([forge-cli #1569](https://github.com/Agenticstiger/forge-cli/pull/1569))*
- `fluid mcp serve --allow-inline-credentials` refuses an address that is not public unless the server lists the host. See [access controls](./cli/mcp.md#access-controls).

### Steps for specific cases

<a id="state-commands-0-56-0"></a>

The `tofu state` commands below work on the state that forge keeps, so run them on forge's module folder: `tofu -chdir=.fluid/iac/<provider>/<safe-id> state rm <address>`, and `state list` and `state show` the same way. `.fluid` is beside the contract, or in the `--workspace-dir` folder. A run with an environment has one folder more: `.fluid/iac/<provider>/<safe-id>/<env>`. If you apply a module of `fluid generate iac` yourself, run them where you run `tofu`.

Since 0.48.0 forge keeps the OpenTofu data folder, which records the backend, outside the project, so a `tofu -chdir=...` typed by hand does not know a remote backend. Where `fluid plan` or `fluid apply` prints such a command, use that one: it also names the data folder (`TF_DATA_DIR`) that forge uses. For a command you type yourself against a remote state, set `TF_DATA_DIR` as described under [Environment variables](./advanced/environment-variables.md).

<a id="generate-iac-state-0-56-0"></a>

#### Keys that `generate iac` refuses since it checks the schema

On AWS these are settings of a Redshift Serverless workgroup and its private endpoint: the next apply without them deletes the endpoint. On Snowflake, taking the refused keys out can revoke grants and remove row filters at the next apply, so take old grant addresses out of the state first, as below.

The error is `generate_iac_contract_invalid`, or `contract_version_unsupported` for a version before 0.7. On Google Cloud, a contract whose only fault is a top-level `execution` still gets its module, with a warning. An alert route that cannot work and a change-data-capture sink without a usable `sink.changes` are refused too. *([forge-cli #1550](https://github.com/Agenticstiger/forge-cli/pull/1550))*

The state of an earlier module holds what came from the refused keys. On Snowflake these are grants, masking and row access policies of a top-level `security` block, and views, streams, procedures and functions. Once the keys leave the contract, the next `tofu apply` revokes or drops them. To keep access that people need:

1. Declare it in the contract: grants in `accessPolicy`, readers, masks and row filters in `policy.authz`. Generate the module again.
2. For each grant you declared again, [take its old address out of the state](#state-commands-0-56-0) (`state list` shows the addresses). This includes `USAGE` on the database and schema, which the new module writes by itself for ones it creates. For one it does not create, take the old address out too; the grant stays in Snowflake.
3. Leave an old grant of more than you declare now, such as `ALL PRIVILEGES`, in the state. Its revoke can take the new grant with it: run `tofu apply` a second time, until `tofu plan` shows no change.
4. Read `tofu plan` before you apply. It must destroy no grant a role needs, and take no `row_access_policy` off a `snowflake_table`, which shows as a change in place.

A row access policy that somebody put by hand on a table of the product is taken off by `tofu apply`, perhaps without an error: declare it in `policy.authz.rowFilters` first. (`fluid apply` stops before it takes a filter off.) A masking policy put on a column by hand stops the apply: take it out of the state with `tofu state rm` to keep it, or take it off before `policy.authz.columnRestrictions` sets its own, and stop its readers meanwhile. To keep views, streams, procedures, functions or account grants, take them out of the state and manage them outside forge. On AWS, `tofu plan` shows what becomes of the workgroup settings.

<a id="one-address-0-56-0"></a>

#### Two objects at one OpenTofu address are refused

Two objects of one contract can share an address, for example the tables `RAW_LOANS` and `RAW-LOANS` in one schema. `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac` now name both and stop. A table that `fluid` only maintains counts too, with its bucket and database: a team's bucket `lake-raw` beside the product's own `lake.raw` is refused. What to do:

If one of the two is new, rename it or give it a product of its own. If two tables have been there longer, the module created only one: look in the warehouse (on Snowflake, `SHOW TABLES` in both schemas) and rename the expose whose table does not exist, or give it a product of its own. In one schema, the table that exists can be the other expose's table under a new name, with its rows: check its rows. If both exist, keep the name that `tofu state show <address>` prints; renaming the one in the state makes the next plan replace or rename it. For two databases or schemas, look which one exists (`SHOW DATABASES`, `SHOW SCHEMAS IN DATABASE <database>`) and write that name in both exposes; another name makes the next plan replace tables. *([forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))*

<a id="dbt-restore-0-56-0"></a>

#### Rows replaced by a generated dbt model without SQL

**How to look for it.** You are concerned if dbt ran, by hand or through `fluid apply`, in a project from an earlier release with a model that has no SQL of its own: a line with `TODO`, `cast(null as ...)` for each column, or only `select 1`. The table then has rows whose columns are all NULL, a copy of another model's rows, a single row with the value 1 or no row, or it is a view or gone.

**How to get it back.** Do this soon, and run nothing before that.

- Snowflake keeps a replaced table in Time Travel, for 1 day unless you set another time: `SHOW TABLES HISTORY`, then `ALTER TABLE books RENAME TO books_new`, then `UNDROP TABLE books`. If the table you get back is a placeholder too, rename it to a name that is still free, such as `books_new2`, and repeat the `UNDROP`. For a view in its place, use `ALTER VIEW`.
- BigQuery keeps seven days unless the dataset says otherwise: for a table that still exists, `SELECT * FROM books FOR SYSTEM_TIME AS OF <a time before the run>`; for a table that is gone, `bq cp dataset.books@<milliseconds> dataset.books_back`.
- On Databricks, ask who runs the warehouse for the table history or the last snapshot.
- On Redshift, ask who runs the warehouse for its history or its last snapshot.

A table that an earlier placeholder built can hold such rows, and the new check stops there. Drop it once when you are sure that you need nothing in it.

<a id="dbt-bigquery-layout-0-56-0"></a>

#### A BigQuery table that dbt rebuilt without partitions

`fluid apply` cannot give them back, and its plan does not show it for a table with no required column: look at the table. In this order:

1. Copy every table that step 3 rebuilds into a dataset without a default expiry. Check the copy's rows, and that it does not expire.
2. Save your changes, run `fluid generate transformation --overwrite`, and put them back. Stop if it warns about this model.
3. Check first that the dataset has no default partition expiry of its own. Then run `dbt build --select <model>`, with `--full-refresh` if the model is incremental. Without `--select`, `--full-refresh` rebuilds every incremental model. dbt builds in the BigQuery project that the dbt project was generated for: set `FLUID_DBT_PROJECT` for another environment. dbt deletes the table before it builds it, so a failed build leaves none; this is why you copy first.
4. Run `fluid apply`. It also sets the partition expiry, so old rows are deleted then.
5. Keep the copy until you have checked the new table. Do not use `--allow-data-loss`.

Also:

- `fluid apply` with a build of an old project can now end with an error after the build. Nothing is lost by the error; follow the steps above.
- If you run dbt without `fluid apply`, run `fluid apply` after each full build to set the expiry back.
- dbt now stops a build when columns or types differ from the contract, and BigQuery refuses a `NULL` in a required column. An incremental model that sets `on_schema_change` needs `append_new_columns` or `fail`.
- `dimensional` and `data_vault_2` models, and tables with a nested column, a column name that cannot be quoted or a rule on an undeclared column, get no model contract: with a required column, the next apply after a full build still stops.
- Environments with other partitions or clustering need a project each.
- `fluid generate transformation` refuses a table that a generated model fills with `lifecycle.expire: true` and no `binding.location.partitionBy`. Copy it, name a date or timestamp column, generate, run `fluid apply --allow-data-loss` once after you check that the plan replaces only this table, then build and apply. Rows older than the retention are deleted at once. It also refuses a partition or cluster column that needs quotes. *([forge-cli #1593](https://github.com/Agenticstiger/forge-cli/pull/1593))*

<a id="dbt-second-writer-0-56-0"></a>

#### A dbt model and another build on one table

Look at contracts with two builds where only one names the expose in `outputs`, with a dbt project of the other. A model that itself has the name of the table still replaces it, and `fluid validate` now says so for a generated project. If rows are missing, use time travel before it ends. For a name in `schema.yml`, save your own changes, then generate again with `--overwrite`. Rename a model that has the table's name, and delete its old file in `models/`. If your dbt build is meant to write the table, name everything it writes in `outputs`. Without that, a model that had the table's name from `schema.yml` now fills a table of its own name, without the row filters and column restrictions of the declared one. The check reads SQL as written: it does not see a table behind a macro, view, function or variable. *([forge-cli #1610](https://github.com/Agenticstiger/forge-cli/pull/1610))*

<a id="aws-maintained-0-56-0"></a>

#### AWS tables that forge only maintains

- The table must exist before `fluid apply`. The apply identity needs `glue:GetTable`, `DESCRIBE` where Lake Formation governs the table, and `s3:ListBucket`.
- Apply once with the contract unchanged (adding `binding.location.region` is fine) before you remove, rename or move such an expose or run `tofu destroy`. If that apply says that the table reads another location, correct `location.path` first. Before that apply, a plan without the expose destroys the objects, and `tofu destroy` deletes the bucket with its content.
- To correct a `bucket`, first take the old one's `aws_s3_bucket`, lifecycle, encryption, `aws_kms_key` and `aws_kms_alias` addresses [out of the state](#state-commands-0-56-0), and do not pass `--allow-data-loss` for them.
- A KMS key that forge made stays with its policy: change it by hand. A bucket policy for another account still replaces the whole policy; to keep yours, set `governance.lakeFormation.bucketPolicy: none`. If forge-cli has written the policy before, `none` removes it: save it first and follow the data-loss gate under [Bucket policy](./providers/aws.md#restricted-readers-0-56-0).
- A `projection.*` that an earlier release left stays: set `projection.enabled` to `false`. If an apply that drops partition keys fails between its steps, the next run names a projection for you to delete. *([forge-cli #1557](https://github.com/Agenticstiger/forge-cli/pull/1557))*

<a id="glue-partitions-0-56-0"></a>

#### Glue partitions

The build identity needs `glue:GetTable`, `glue:GetPartitions`, `glue:BatchCreatePartition`, `s3:ListBucket` and the table's Lake Formation permissions; without them the build succeeds with a warning. Folders whose value Athena cannot read are counted in `skipped_folders`. A partition registered at another folder is left and recorded as `PartitionLocationMismatch`. At most 2,000 list calls are made. A projected table with keys outside the declared values now fails its build: widen the declaration or correct the rows. *([forge-cli #1570](https://github.com/Agenticstiger/forge-cli/pull/1570))*

<a id="bigquery-two-tables-0-56-0"></a>

#### BigQuery tables of one name

- A dataset or table of one name in two projects got one access member for both, so the readers of one had no access. Each project now gets its own. `fluid apply` moves the member that the state holds and grants the missing one: look at the grants of both exposes before you apply. With your own `tofu`, when one of the two leaves, move the access members too.
- With your own `tofu`, no command is printed for these access members. The new module makes the state forget the earlier member and destroys nothing. If the contract takes that access away in the same step, it stays in BigQuery until somebody revokes it there. Look with `tofu state show` which project the earlier member is in, and apply 0.56.0 once before you change who may read.
- In a shared pool, only the members of a table that has one name in two projects name their project now. The members of a pool's other tables still name none.
- Their state addresses now hold the dataset, and `fluid apply` moves them. With your own `tofu`, run the printed `tofu state mv` commands before you plan; without them the apply fails, and you may need `tofu import`.
- The missing table is created. One that exists is adopted with the contract's row access policies: check who could read it. One that the contract partitions, or that has a decimal with a precision, is adopted only if its labels name this product and nothing of its rows, columns or partitioning would change. `--allow-data-loss` does not help there.
- When one of the two leaves the contract, use `fluid apply`, or move the other table and its partition and policy resources first. A plain `tofu apply` of the new module plans to destroy it.
- Upgrade every runner that shares a state together, and make saved plans again.
- Tables that differ only in `project` need `project` on both exposes. In a shared pool's dataset, a grant for every expose is refused when two names differ only in `-` and `_`. *([forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529))*

<a id="dlt-bigquery-0-56-0"></a>

#### dlt and Meltano into BigQuery

`bq show --format=prettyjson <project>:<dataset>` shows where a dataset is. BigQuery cannot move one, so a binding with another region fails on the old dataset: load into a new one (`properties.dlt.dataset_name`, or the Meltano dataset), or keep the old place with `DESTINATION__BIGQUERY__LOCATION` or `location` in `properties.meltano.target_config`. Before an incremental Meltano build loads into a new dataset, remove `.fluid/runs/<product>/<build>/cursors/`, or only newer rows arrive there. To keep the old project, set `DESTINATION__BIGQUERY__PROJECT_ID`, or `project_id` under `[destination.bigquery]`. A generated Airflow DAG needs those variables named in `FLUID_DAG_ENV_PASSTHROUGH`.

An incremental load goes on where it was when project, region and dataset stay the same. A run that left rows unloaded stops and names the folder. With `restore_from_destination` off, a build stays in its old folder and says what to copy. If you switch it on for a build in an old folder, run it once alone with `DLT_DATA_DIR` set to that folder: `fluid apply contract.fluid.yaml --mode amend-and-build --build-id <build>`. In an old folder, or with a `DLT_DATA_DIR` of your own, set a new `properties.dlt.pipeline_name` when project, region or dataset changes, or only newer rows arrive. *([forge-cli #1563](https://github.com/Agenticstiger/forge-cli/pull/1563))*

<a id="incremental-append-0-56-0"></a>

#### Incremental builds

**Rows of a failed load into BigQuery.** Through 0.55.0 the position of an `incremental_append` build moved before the load into BigQuery. After a load that failed or was stopped, the next run read only newer rows and ended with success, so the table never got the others. The position now moves after the load. If such a load of a build ever failed or was stopped, bring the rows back while the source still has all of them, in this order:

1. Empty the table.
2. Move the folder `.fluid/runs/<product>/<build>/` beside the contract away.
3. If the build declares `allowedLateness`, take it out for this one run, or older rows go to the late rows.
4. Run the build. It starts anew and loads everything.

One run with `full_refresh` is not enough: it does not move the position, so the next `incremental_append` run loads the newest rows a second time. When BigQuery finishes a load but its answer does not reach `fluid`, the run fails and the next one loads the same rows again: look for double rows after such an error.

With `allowedLateness`, a load into BigQuery that failed can leave late rows twice in their file, `.fluid/staging/<build>/<table>__late_events.<ext>`: they are written there before the load, and the next run reads them again. The table in BigQuery is right. Look for double rows in that file after a failed load.

**One object in a bucket.** A store replaces an object whole, so with the same `location.path` in each run, every run left only its own new rows. A run that would replace the object of an earlier one now stops before it reads anything, and the object holds only the rows of its last run. Ways on:

- `mode: full_refresh`: each run writes all rows.
- For a Glue table in Parquet or CSV, `binding.location.partitionBy`: each run adds files.
- Without a Glue table, a path of its own for each run, such as `events/{{ env.RUN_DATE }}/`.

For the last two, first move `.fluid/runs/<product>/<build>/` away, so that the build writes all rows once more, and delete the old object when you have checked the new ones. Files on this machine and tables with `partitionBy` work as before.

Do not change to `incremental_dedup` or `incremental_merge` instead: with `engine: duckdb` they [keep only the rows of the last run](./cli/apply.md#apply-mode).

`fluid` knows the objects of a build from its run records. If the position is there and the record is not, because it was deleted or the run stopped before it wrote one, the run goes on. `fluid retention sweep` deletes run records too, those older than 30 days unless the `retention` of the product says otherwise, and it keeps the position.

::: warning A stream with a name like `authors`
The same holds for a stream whose name contains a word such as `auth`, `token` or `secret`: up to 0.55.0 the record masked its object. Copy that object away before the first run with 0.56.0, which may replace it. Every later run is refused like the others.
:::

*([forge-cli #1616](https://github.com/Agenticstiger/forge-cli/pull/1616))*

<a id="local-landing-0-56-0"></a>

#### Builds that would stay on this machine

For an expose that is not local, these builds now fail: dlt without `properties.dlt.destination` or with `filesystem`; Meltano unless the platform is `snowflake`, `bigquery`, `redshift` or `postgres`, or the format starts with one of these; embedded Airbyte with no PyAirbyte cache for the platform (BigQuery is one); Airbyte on a server that would be asked for a JSON file (no `destination_definition_id`, and no Snowflake, BigQuery or Postgres in platform or format). A build of these engines whose outputs are on different platforms fails too, except a dlt build with a destination and an Airbyte build with a `destination_definition_id`. `fluid validate`, `fluid plan` and `fluid apply --dry-run` do not report these yet. With `destination: duckdb` a local file is still written, with a warning. A new destination for an incremental load needs a new `pipeline_name`. Give builds that share a `DLT_DATA_DIR` a `pipeline_name` each. *([forge-cli #1559](https://github.com/Agenticstiger/forge-cli/pull/1559))*

If an incremental Meltano build now gets another dataset or place, first remove `.fluid/runs/<product>/<build>/cursors/`, or only newer rows arrive there; check the new rows before you delete the old ones. With dlt's `restore_from_destination` switched off, the position of a dlt build is only in its working folder, and the second dlt build of one `fluid apply`, and each one after it, kept its position in the folder of the first. Into any destination but BigQuery, such a build now starts in an empty folder and loads all rows again, so with `incremental_append` they are then in the table twice. Before its first run, copy `.fluid/dlt/<product>/<first build>/pipelines/<pipeline name>` to the same place below its own `.fluid/dlt/<product>/<build>/`. For BigQuery the build stops and says so.

<a id="acquisition-outputs-0-56-0"></a>

#### DuckDB acquisition outputs

- Two acquisition builds without `id`: the first output holds the second's rows. An SQL build before one, both without `id`: its output holds the other's rows. Give ids and run again.
- A build with neither `id` nor `outputs`, beside other builds and several exposes: name its `outputs`, and check the other build's output.
- A build that names more outputs than it reads streams now stops, except for two names of one place and for `pgvector`, `kafka` or `confluent`. Take `<output>__late_events` out of `outputs`.
- Quality gates of a build without `id` that is not the first now run for the first time. *([forge-cli #1603](https://github.com/Agenticstiger/forge-cli/pull/1603))*

<a id="databricks-table-name-0-56-0"></a>

#### A Databricks table under its declared name

Save your changes, run `fluid generate transformation --overwrite` and build. Unless a warning names the table, dbt then builds it under its declared name. An incremental model starts empty: copy the old rows first if you need them. Drop the old table when the declared one has the rows and nothing reads the old one. *([forge-cli #1581](https://github.com/Agenticstiger/forge-cli/pull/1581))*

<a id="forged-models-0-56-0"></a>

#### Forged vault and star models

If the source's schema held a table with the name of a generated model, do not run dbt there: forge again into an empty folder, because `--overwrite` keeps old model files. Existing contracts do not change; a model forged again has other names, so write hand-filled names in again. Write your platform team's name for `packaging.pool`. On Snowflake such a contract sets no object tags. If a BigQuery dataset holds another table of a new name, the first apply takes it over; Snowflake and AWS stop and ask for `--adopt-tables`; Databricks takes over an existing schema with the product's name, and a table in it of a new one's name. *([forge-cli #1607](https://github.com/Agenticstiger/forge-cli/pull/1607))*

<a id="prefect-0-56-0"></a>

#### Prefect

Run `fluid generate schedule <contract> --scheduler prefect --overwrite` or `fluid export <contract> --engine prefect`. A Snowflake flow reads the `snowflake-user` and `snowflake-password` `Secret` blocks; the account is taken from your `SNOWFLAKE_ACCOUNT` and written into the file. To run the flow against another account, make the file again. `daily`, `weekly` and `monthly` in an exported AWS flow mean midnight. `aws.redshift.execute_sql` needs `params.database`. A deployment is named after the contract id (`<contract id>__<env>` with `--env`); delete old ones in Prefect. Missing cloud settings are asked for. *([forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))*

<a id="dagster-0-56-0"></a>

#### Dagster

- Remove a task that has no code, or use Airflow. Write an AWS action as an operation (`s3.create_bucket`), a Snowflake one in three parts (`snowflake.sql.query`), a GCP one in three parts that begin with `gcp.`.
- A dataset or bucket made on GCP is in the job's region; set `params.location: US` to keep `US`.
- `fluid export` takes project, region, database and warehouse from the bindings before the environment (the environment still comes first for a top-level `provider`); pass the global `--project` and `--region` to choose. `AWS_REGION` now comes before `FLUID_REGION`, and `SNOWFLAKE_DATABASE` and the GCP project variables before `FLUID_PROJECT`. A missing region or warehouse is asked for.
- `fluid generate schedule --scheduler dagster` takes the Snowflake account from `SNOWFLAKE_ACCOUNT`, not from a project `.env`, and refuses a contract bound to another account. Make Snowflake jobs again so that a failure no longer logs the SQL.
- The warning about a root `providerActions` has the code `ERR_CONTRACT_UNSCHEDULED_PROVIDER_ACTION`. *([forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))*

The full list is in the [changelog](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md). What is still open stands there under Known issues.

## Changes in 0.55.0

`0.55.0` sets a Snowflake certification tag from the contract, lets `fluid profile` read a Kafka topic, gives Lake Formation resources one address per table and principal, applies a contract's sovereignty policy to every expose of the cloud a command builds for, stops where a command used to leave something out and exit `0`, and comes with [five security advisories](#security-0-55-0). Some of the fixes stop a command that ran before: see [the steps below](#upgrade-notes-0-55-0).

::: warning The 0.55 line is the last for Python 3.10
`0.55.0` still runs on Python 3.10. The next feature release needs Python 3.11 or later, so move runners and images to 3.11 before you upgrade to it.
:::

::: warning Generate Airflow DAGs with a Glue table task again
A DAG with an `aws.glue.ensure_table` task that an earlier release wrote gave Glue a table without its columns, partition keys or location, and overwrites the table on its next run. Generate each such DAG again and deploy it. *([forge-cli #1519](https://github.com/Agenticstiger/forge-cli/pull/1519))*
:::

::: warning A task that was left out now starts by itself
A task of `orchestration.tasks` that an earlier release left out of the module is created by the next `fluid apply`. It runs on its schedule, or after the task it follows, and each run costs compute. `fluid plan` and `fluid apply` name each such task. Set `enabled: false` on a task to create it suspended. *([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))*
:::

<a id="upgrade-notes-0-55-0"></a>

### Upgrade notes

<a id="security-0-55-0"></a>

#### Security

Five security notices belong to this release. Each says who is affected and what to do, also after the upgrade:

- [A contract can read credentials from the environment of whoever applies it](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-gm5v-h3vf-32c2)
- [Access that a contract grants under conditions is given without them](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-7cwm-fr3v-x278)
- [A catalog is read with the machine's own credentials when the named source is not saved](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-5qxv-cp33-x63x)
- [A contract can send the logins of a Kafka Connect worker or an Iceberg sink to another host](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-fx77-c6wr-pv6c)
- [Tables without a bucket are placed in a bucket whose owner is not checked](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-hw8h-v888-9jpr)

The notice on [credentials in catalogs](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-qqfq-f8xp-gr3p) got a paragraph. The full list of changes and steps is in the [changelog of `0.55.0`](https://github.com/Agenticstiger/forge-cli/blob/v0.55.0/CHANGELOG.md).

The next seven sections are steps without which a run that worked before can stop, or access stays as it is.

#### Hosts of sinks and sources

A host that receives a login of a Kafka Connect worker or an Iceberg sink has to be listed. Set the list where `fluid apply` runs, not in the project's `.env`, separated by commas, without ports:

```bash
export FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST="lakekeeper"
```

- A catalog reached by name in a compose network, such as `http://lakekeeper:8181/catalog`, needs its host there, and so does a hosted catalog, for example Unity Catalog, a hosted Polaris, or the REST addresses of AWS Glue and S3 Tables. The `glue` catalog itself does not.
- A connector that names its brokers, on Amazon MSK Connect for example, needs their hosts there. An entry covers the names below it.
- A storage emulator or gateway reached by name needs its host there too, or `gcs.no-auth` set to `true` beside `gcs.service.host`, so that no credential is sent.
- Two Kafka Connect builds, or two Debezium builds, without an `id` in one contract are refused. Give each an `id`.
- A sink with `sink.catalogAuth` and some connector settings are refused now. The changelog lists them.

#### Spark jobs that write into the default bucket

`fluid apply` asks S3 whose the bucket `<account>-fluid-data` is before it creates or writes anything, and stops if the bucket is missing or somebody else's.

1. Check that the bucket is yours, and create it in your account if nobody has the name:

   ```bash
   aws s3api head-bucket --bucket <account>-fluid-data --expected-bucket-owner <account>
   ```

2. Apply each product that runs Spark into the default bucket once with `0.55.0`.
3. Only then update forge where the scheduler runs. The policy that forge writes for your scheduler now includes `s3:ListBucket` on that bucket, for `fluid apply --mode reconcile` and `--mode maintain`.

A module of `fluid generate iac` with such a table needs a role that has `s3:ListAllMyBuckets`, and `tofu init -upgrade` once if you keep a lock file. `fluid apply` needs boto3 and a sign-in for the question: `pip install 'data-product-forge[aws]'`.

#### Named catalog sources

A source name that is not saved is an error. It used to be read with the credentials of the machine.

- List the saved sources with `fluid ai status`, then correct the name, or save it:

  ```bash
  fluid ai setup --source <catalog> --name <name>
  ```

- A Glue source with a `role_arn`: put the role into a profile in `~/.aws/config` and save the source with that profile, without the ARN.
- A DataHub source with a client id and secret, or saved without a login: save it with `auth_method` `pat` and a token, or unset the `DATAHUB_SYSTEM_CLIENT_*` variables where the command or the MCP server runs.

#### Variables that look like a credential

A variable that looks like a credential is filled in only where a sign-in needs it. Anywhere else `fluid plan`, `fluid apply` and the build stop and name the field and the variable. Every name that ends in `_KEY` or `_PWD` counts, and so do some fixed names that the changelog lists. A label or tag that would show such a placeholder is refused too.

A label or a tag that holds a credential is refused as well, also one whose own name says that it is one, such as `api_key`. Remove the credential from the contract and change it.

- If the variable holds no secret, such as `TEAM_KEY`, rename it in the contract and where it is set.
- If a query reads a real credential, take it out of the SQL: let the engine sign in with it, or read it from the warehouse's own secret store.
- If a dbt project takes a token through `vars` to sign in, read it with `env_var` in the project's own `profiles.yml` and remove it from `vars`.

#### Grants with conditions on Google Cloud and in Lakekeeper

A grant of `accessPolicy.grants` with `conditions` is refused on GCP now; for Lakekeeper no grant is compiled for the table. Earlier releases gave the access without the conditions, and upgrading does not take it away.

1. List the access that is in place:

   ```bash
   bq show --format=prettyjson <project>:<dataset>
   bq get-iam-policy <project>:<dataset>.<table>
   gcloud storage buckets get-iam-policy gs://<bucket>
   ```

2. If the access may hold without the condition, remove `conditions` from the grant. If it may not, first give the access outside the contract in a way that holds the condition, then remove the grant and run `fluid apply`.
3. For Lakekeeper, compile the bindings again before the next `fluid policy-apply`.

#### Paths in generated Spark, Glue and Dataflow jobs

Generated jobs stop until you fill in their paths. Set `INPUT_PATH` and `OUTPUT_PATH` in a Spark job and `OUTPUT_PATH` in a Glue job. A Dataflow job needs `--input` and `--output`. In a job generated earlier, replace every path that is not your own.

#### Names in generated Dagster and Prefect pipelines

`fluid export` for Dagster and Prefect on GCP, and `fluid generate schedule` with the same engines, stop when a task that creates a dataset, a bucket or a topic does not name it (`params.dataset_id`, `params.bucket`, `params.topic`). `fluid generate schedule` also needs a GCP project: the one your settings give, or the one that the exposes on GCP name. Generate such files again.

#### Airflow DAGs with a Glue table task

*([forge-cli #1519](https://github.com/Agenticstiger/forge-cli/pull/1519))*

1. Generate every Airflow DAG with an `aws.glue.ensure_table` task again, and deploy it:

   ```bash
   fluid generate schedule contract.fluid.yaml --scheduler airflow
   ```

2. See whether a table was hit:

   ```bash
   aws glue get-table --database-name <database> --name <table>
   ```

   Any of these is a sign: no `Columns`, an empty `Location`, no `PartitionKeys` on a partitioned table, or the Parquet SerDe on files that are not Parquet. The old helper also dropped the owner, the retention, the description and the SerDe settings.

3. The new task fills in what the contract declares. If the files are not Parquet, name `format` in the task, or the table keeps the Parquet SerDe. Take the rest from an older version of the table, if Glue still has one:

   ```bash
   aws glue get-table-versions --database-name <database> --table-name <table>
   ```

`fluid generate schedule`, `fluid generate-airflow` and `fluid export --engine airflow` now refuse an `aws.glue.ensure_table` task that declares no columns, no location, a column or partition key without a name and a type, a format other than `parquet`, `orc`, `json` or `csv`, or an Airflow template in the location. For an Iceberg table, remove the task. They refuse `{{account_id}}` when the account id is not known: set `AWS_ACCOUNT_ID`.

#### Dagster, Prefect and provider actions

*([forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))*

- `fluid generate schedule` for Dagster and Prefect exits `1` for a task they have no code for: a task of another type than `provider_action`, every action but BigQuery's `create_dataset`, `query` and `run_query` with their parameter, and the tasks made from `builds` for the same actions. The files written before logged such a task and reported success, so check whether a schedule you rely on ever ran its work.
- Generate for Airflow where it has an operator, or have Dagster or Prefect run the build:

  ```bash
  fluid apply contract.fluid.yaml --mode amend-and-build --build-id <build>
  ```

- A dbt build with `properties.sql` or `properties.query` that ran as a plain query is refused. Give it a cron trigger (`execution.trigger`) and generate for Airflow.
- `fluid generate schedule` and `fluid generate-airflow` exit `1` for a contract that has `providerActions` and schedules nothing else. Write the work as `orchestration.tasks`.
- `fluid generate artifacts` fails on the same contracts, and `fluid validate --strict` counts the new warnings as failures. If your own scheduler runs the work, set `orchestration.engine: none`.
- `fluid export` for Dagster and Prefect on AWS stops when an Athena task names no location for its results. Set `params.output_location` or `params.outputLocation`, then export the pipeline again.

#### Snowflake certification

*([forge-cli #1503](https://github.com/Agenticstiger/forge-cli/pull/1503))*

- On a product or an expose, the label `certification` no longer creates a tag named `CERTIFICATION`. A product applied with the label since `0.51.0` holds that tag. The next apply plans to drop it and set `FLUID_CERTIFICATION`, and the data-loss gate stops it, because dropping a tag removes every assignment of it, including ones a person made. Review the plan, then run:

  ```bash
  fluid apply contract.fluid.yaml --allow-data-loss
  ```

  To keep the old tag, remove it from the state first with `tofu state rm` and the address the plan shows.
- A label `certification` with a value other than `certified` now fails `fluid validate` and `fluid apply`. A lifecycle state of `deprecated` decides the value, and the label is then not read.
- A label or tag that becomes the name `FLUID_CERTIFICATION`, such as `fluid-certification`, is refused. Rename it.
- The new tag is set on tables and views only, and counts toward the 50 tags a Snowflake object takes.

#### Planner failures

*([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* A GCP or Snowflake contract that ended with exit `0` although its planner had failed now ends with exit `1`, and so does `fluid verify --state-drift`. The error names the product; run:

```bash
fluid validate contract.fluid.yaml
```

`fluid plan` cannot name a left-out task while a variable it needs is not set, and `fluid generate iac` prints no such note: read `tofu plan` there. A provider that cannot be set up still leaves the plan out, as before: it is not installed, no GCP project is known, or the Snowflake account's name is not valid.

#### `fluid verify` fails on what it did not check

*([forge-cli #1517](https://github.com/Agenticstiger/forge-cli/pull/1517))*

- `fluid verify --strict` now exits `1` when the last run of an acquisition build failed or was cancelled, or passed its dead-letter limit or row budget, and when the probes did not run. Run the build again, or accept it as a warning (`VERIFY_STRICT=false` in a generated pipeline):

  ```bash
  fluid verify contract.fluid.yaml --strict --warn-only
  ```

- Each expose is judged on its own. A contract with forge-cli builds and reference builds that name no `outputs` is held to every table, and so is every table no build names when a forge-cli build has an empty `outputs` or names an expose that is not there. Name the `outputs` of each build.
- A contract with no builds whose tables `fluid apply` creates reports a missing table as INFO. To require every table:

  ```bash
  fluid verify contract.fluid.yaml --require-every-port
  ```

- A check that could not look, such as a failed login or a table that cannot be read, is an error on a reference-only expose too.
- A Databricks table that `fluid apply` refuses is an error, with or without `--strict`.

#### `fluid import --dir`

*([forge-cli #1521](https://github.com/Agenticstiger/forge-cli/pull/1521))*

- On a dbt project with no `target/manifest.json` it wrote a contract that `fluid validate` refuses and exited `0`. It now writes nothing and exits `1`. Parse the project, which needs no connection to the warehouse, then import it:

  ```bash
  dbt parse
  fluid import dbt <project>
  ```

- With `--provider databricks` on Terraform or SQL files it now exits `1`: a Databricks table needs a catalog, a schema and columns, which those files do not give.

#### Sovereignty

*([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))*

- With a `strict` policy (the default), `fluid generate iac` and `fluid apply` refuse an AWS or Snowflake expose of the cloud they build for that names no `binding.location.region`. Write the region on each of these exposes; for Snowflake it is the region the account is in, the same on every expose, and the module then checks the account against it. Where a bucket or an external volume is, is not checked.
- With a `strict` policy they also refuse such an expose whose region is not in `allowedRegions` or not in the `jurisdiction`, and regions of several jurisdictions where the policy allows no transfer between them.
- A region in `deniedRegions` is refused under `advisory` and `audit` too.
- When the AWS exposes name several regions or none, `fluid generate iac`, `fluid apply` and `fluid diff` also refuse a shell whose region the policy blocks. Set an allowed one; a region that cannot be read there is only a warning:

  ```bash
  export AWS_REGION=<an allowed region>
  ```

- `fluid diff` stops before it compares when the policy refuses any expose of the compared cloud. The exit code is `1`, as for drift with `--exit-on-drift`; the error `SovereigntyViolationError` tells them apart.
- When the plan is not refused, `fluid plan` without `--check-sovereignty` prints a line for each finding on an expose whose region comes from the environment. `fluid validate` still checks the placeholder, so such a `strict` policy refuses the contract there. A generated Airflow DAG still reads `AWS_DEFAULT_REGION` before `AWS_REGION`.

#### Local provider and builds

- *([forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))* An expose the local provider writes needs a local `binding.location.path`. A build with `properties.sql` and one expose can write its rows to an `s3://` location:

  ```bash
  fluid apply contract.fluid.yaml --mode amend-and-build
  ```

- *([forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))* A transient DuckDB error while the statements of a local SQL build with several statements run now fails the apply; it used to run them all again. Run `fluid apply` again.
- *([forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))* `fluid demo` needs DuckDB to run its pipeline and now fails without it:

  ```bash
  pip install 'data-product-forge[local]'
  ```

  Or pass `--no-run`.

#### MCP output port

*([forge-cli #1497](https://github.com/Agenticstiger/forge-cli/pull/1497))*

- After 5 counted failures within 60 seconds a port answers `CircuitOpen` to every tool, `describe` included, for 30 seconds. Tune it with `FLUID_MCP_CIRCUIT_THRESHOLD`, `FLUID_MCP_CIRCUIT_WINDOW_SECONDS` and `FLUID_MCP_CIRCUIT_COOLDOWN_SECONDS`. A PostgreSQL port connects for one call at a time, so when each attempt takes longer than 15 seconds, give it a longer window.
- A PostgreSQL port gives up connecting after 10 seconds for each address of the host. A server that needs longer needs:

  ```bash
  export PGCONNECT_TIMEOUT=<seconds>
  ```

#### dbt tests

*([forge-cli #1505](https://github.com/Agenticstiger/forge-cli/pull/1505))*

- `dbt test` no longer fails on a violated `warn` or `info` rule. Set `severity: error` on a rule that must stop the run, then generate the tests again:

  ```bash
  fluid generate dbt-tests contract.fluid.yaml
  ```

- A completeness threshold below 1 needs the `dbt_utils` package. The generated `packages.yml` names it; `dbt deps` reads the one beside `dbt_project.yml`, so move the entry there if `--out` is elsewhere.
- A completeness rule that compares with `>`, `<` or `!=`, or with a threshold outside 0 to 1, gives a test that always fails. Write `threshold: 0.95`, not `95`, with `>=`, `<=` or `==`.
- A rule whose selector is `first name`, quoted or not, gives a test that always fails. Name a plain column.
- A contract imported again with `fluid import dbt` can hold fewer required columns, keys and rules. The import report lists each partial test.

#### OpenTofu data folders

*([forge-cli #1516](https://github.com/Agenticstiger/forge-cli/pull/1516))* Folders in `~/.cache/fluid/tofu-data` from earlier releases are only counted until their workspace is used again. `fluid doctor --verbose` shows what they take, and `FLUID_TOFU_DATA_KEEP_DAYS` sets how long unused ones of deleted temporary workspaces stay (`0` keeps everything).

#### `fluid profile`

*([forge-cli #1498](https://github.com/Agenticstiger/forge-cli/pull/1498))*

- A `--source` that starts with `kafka:` is read as a topic. Give a file of such a name as `./kafka:...`.
- In a contract that sets `sensitiveSums: perturb`, exposes bound to one Kafka topic name are one source whatever cluster or `database` each binding names, so treat them alike.

#### Lake Formation: before the first apply

On AWS, two tables of one name in two Glue databases keep the Lake Formation governance of both, a changed list of grants touches only the principals that changed, and a grant option follows the contract. Grants, LF-tag associations, data cells filters and view grants get [new addresses](./providers/aws.md#one-grant-for-each-principal) in the OpenTofu state.

This applies to a contract with Lake Formation governance, or with a Spark build on a Glue table where Lake Formation governs new tables.

- **A grant option that the contract does not name can be revoked**, also one that was added by hand. The apply replaces the principal's grant for that. `fluid plan --tofu` and `fluid apply --dry-run` list the grants they replace, by address, on the `access grant(s)` line. To keep an option, name it in `permissionsWithGrantOption` first.
- **Some contracts are refused now**, by `fluid validate` too: [two exposes on one table](./providers/aws.md#two-exposes-on-one-table), or two names that fold to one key, where Lake Formation governance is on one of them or both.
- **State at the location that contracts without a `packaging` block shared:** run one `fluid apply` with 0.53.0 or 0.54.0 first, which copies it. The new release can refuse that copy with `state_env_shared_undeclared`: see [the shared key](./concepts/state.md#the-shared-key).
- **A module that you apply with `tofu` yourself**, from `fluid generate iac`: apply the unchanged contract first, and change `grants` in a second step. See [Lake Formation addresses in a module you apply yourself](./cli/generate-iac.md#lake-formation-addresses-in-a-module-you-apply-yourself).

#### Lake Formation: the first apply

`fluid apply` lists what moves: a line such as `moved:       3 resource(s) have a new address in the state`, then each old and new address. Look at it first with `--dry-run`. An unchanged contract should plan no grant to destroy, apart from a replaced grant for a grant option it does not name. If two tables shared an address, the apply also creates the resources that were missing. Stop if the plan destroys anything else that you did not remove from the contract.

Where the plan does not settle which address a grant belongs to, the run stops with `same_object_destroyed` and applies nothing: see [Lake Formation resources with a new address](./cli/apply.md#lake-formation-resources-with-a-new-address). That includes a masked view's definer that is replaced while a `grants` entry still limits its columns.

#### Lake Formation: after the first apply

- **Do not go back to 0.54.0 or earlier.** It does not know the new addresses, so its plan destroys each grant and creates it again, in no set order, and a grant can end up revoked. If you must, run `fluid apply` once more with it afterwards and check the grants.
- **Make a saved plan again.** One from an earlier release still has the old addresses.

#### Embedded-SQL builds refuse a platform they cannot write to

`fluid apply --mode amend-and-build` and `replace-and-build` wrote a local file for some exposes on a platform that the local DuckDB engine does not write to, and exited 0. An embedded-SQL build on that engine now refuses the first expose it would write when `binding.platform` is `kafka`, `confluent`, `kubernetes`, `postgres`, `other` or a platform forge-cli does not know, unless `location.path` is an `s3://` URI. Bind the expose as `local` to keep the file, or use an engine that writes to the platform. See [A platform that no provider serves](./cli/apply.md#a-platform-that-no-provider-serves).

#### Contracts that lead to one state location

A contract no longer plans against the state of another one whose id leads to the same location, such as `orders-v1` and `orders_v1`: see [Two contracts, one state location](./concepts/state.md#two-contracts-one-state-location). No state is moved and no key changes. A contract that shares its state with no other is planned and applied as before, apart from the spelling of an environment, below.

- **Two such contracts are now stopped.** Give one of them another id, or a state of its own: a project folder of its own for local state, or for remote state a project folder of its own and also an explicit key in `--state-backend`. An explicit key is used for every environment, so name one for each.
- **One state already holds resources of both.** A plan that would delete or replace a resource that names the other contract, or neither, stops. For a plan that deletes such resources, the message prints a command that gives this contract a state of its own and deletes nothing. For objects that both contracts declare there is no command: give the object another name in one of the two contracts, or take it out of one. Keep both ids. See [Two contracts, one state location](./concepts/state.md#two-contracts-one-state-location).
- **`Prod` and `prod`.** On a disk that ignores case, an environment that you applied as `Prod` and now call `prod` is stopped, also when nothing else is there. Go on with the old spelling, or rename the folder with the command in the message.
- **A renamed contract** whose new id leads to the same state, such as `orders-v1` to `orders_v1`, is stopped once when the state or `.fluid-contract` names only the old id. The message has the command that records the new id, or the `--state-backend` value to use. For local state that is once for each environment, and a later plan that deletes or replaces a resource still tagged with the old id needs `--allow-data-loss`.

### What changed

**Added**

- `fluid profile --source kafka:<topic> --offsets <partition>:<start>-<end>,...` profiles the records of that range, and gives the profile the same records give in a Parquet file. Each value is one JSON object. Only committed records are read; the read joins no consumer group and creates no topic. Install with `pip install 'data-product-forge[kafka]'`. *([forge-cli #1498](https://github.com/Agenticstiger/forge-cli/pull/1498))*
- A contract's certification becomes the Snowflake tag `FLUID_CERTIFICATION`: `certified` for the label `certification: certified`, `deprecated` for `lifecycle.state: deprecated`. `fluid verify` reads it back. *([forge-cli #1503](https://github.com/Agenticstiger/forge-cli/pull/1503))*

**Fixed**

- `fluid apply --mode amend-and-build` and `replace-and-build` refuse an expose an inline-SQL build cannot land, instead of writing a local file and exiting `0`. *([forge-cli #1494](https://github.com/Agenticstiger/forge-cli/pull/1494))*
- A contract, or an environment, no longer plans against the OpenTofu state of another one whose name leads to the same location: `fluid apply` and `fluid plan --tofu` stop before the plan and name both. *([forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))*
- `fluid import --dir` no longer writes a contract that `fluid validate` refuses. *([forge-cli #1521](https://github.com/Agenticstiger/forge-cli/pull/1521))*
- `fluid odps import` of a folder keeps `builds`, `packaging`, `metadata.layer` and the other blocks the export recorded, and names on stderr the builds and blocks that `fluid apply` would run. A Bitol ODPS v1.1.0 document comes back as it was, one output port name in several versions can be imported and exported, and an export writes the schema and binding filled in after an import. *([forge-cli #1521](https://github.com/Agenticstiger/forge-cli/pull/1521))*
- `fluid verify` fails on a failed acquisition run, reports a refused Databricks table as an error, judges each expose on its own, and no longer takes a check that could not look for a table not built yet. *([forge-cli #1517](https://github.com/Agenticstiger/forge-cli/pull/1517))*
- An Airflow `aws.glue.ensure_table` task gives Glue the table the contract declares, and changes only what it names on a table that is there. *([forge-cli #1519](https://github.com/Agenticstiger/forge-cli/pull/1519))*
- `fluid generate schedule` for Dagster and Prefect names each task it cannot run, instead of leaving it out or writing one that does nothing. *([forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))*
- A completeness threshold and a rule's severity reach their dbt test, a rule over several columns gives each column its test, and `fluid import dbt` no longer reads a partial or warning test as a rule that fails on every row. *([forge-cli #1505](https://github.com/Agenticstiger/forge-cli/pull/1505))*
- OpenTofu data of deleted temporary workspaces no longer piles up, and `fluid doctor --verbose` shows what it takes. *([forge-cli #1516](https://github.com/Agenticstiger/forge-cli/pull/1516))*
- `fluid diff`, `fluid rollback` and the live quality checks take the table and project names BigQuery takes, such as a table with a hyphen or a domain-scoped project. *([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))*
- Two tables of one name in two Glue databases keep the Lake Formation governance of both, a changed list of grants touches only the principals that changed, and no plan revokes a live grant that another address declares. *([forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))*
- A new column of a Snowflake table and what reads it, added in one change, no longer cost the table its semantic view: `fluid apply` stops before it changes anything and says to apply the column first, with the build. *([forge-cli #1496](https://github.com/Agenticstiger/forge-cli/pull/1496))*
- A Snowflake table whose name needs quotes no longer costs the contract its tasks, and `platform: bigquery`, `gcs` and `google` are planned as GCP by `fluid generate iac`. *([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))*
- `fluid plan` checks a region written as `{{ env.NAME }}` by its value, unless the variable's name reads as a secret's. *([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))*
- With both set, `AWS_REGION` decides over `AWS_DEFAULT_REGION` in the AWS plan and its policy check. *([forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))*
- `fluid apply` refuses a URL location the local provider cannot write, instead of making a folder of that name, and a Parquet expose with an `s3://` location from an environment variable is written to that object. *([forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))*
- A local SQL build of several statements lands its rows, runs its SQL once, and a retry no longer repeats them. *([forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))*
- `fluid demo` runs its pipeline, and shows no success panel when it fails. *([forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))*
- The circuit breaker of an MCP output port trips when the engine fails, and a PostgreSQL port reconnects after it loses its connection. *([forge-cli #1497](https://github.com/Agenticstiger/forge-cli/pull/1497))*

## Changes in 0.54.0

`0.54.0` moves more of a Snowflake contract into Snowflake: quality rules run as data metric functions, `semantics` become a semantic view where one can answer as the contract says, a table keeps the Time Travel retention it declares, a column restriction can select its columns by tag, and an existing database, schema, table, view, task or row access policy is taken over only when its comment names the product, or with `--adopt-tables`. `fluid apply --require-signed` now needs the digest of the release you mean. On AWS, a planner that fails stops the command, and a partition projection change updates the Glue table in place.

::: warning Snowflake quality rules cost money from the first apply after the upgrade
Snowflake quality rules now run as data metric functions. On a plain table that the module manages, including one an earlier release created, each rule in `contract.dq.rules` that a Snowflake system data metric function can measure (`completeness`, `uniqueness`, `valid_values` with listed values, and `freshness` with a window, subject to the column's type) is attached to the table. Snowflake runs these checks on every change to the table, or on the table's own `DATA_METRIC_SCHEDULE` if it has one, as serverless compute that it **bills to your account**. This starts with the first `fluid apply` after the upgrade, with no change to the contract.

**To switch them off,** set this on the expose, before that apply (on every expose of a table that two exposes share):

```yaml
exposes:
  - contract:
      dq:
        monitoring:
          enabled: false
```

`fluid plan --tofu` says how many expectations each table gets, and names each rule that gets none. Data metric functions need Enterprise Edition. The role that runs `fluid apply` must own the table, and the table's owner role needs `EXECUTE DATA METRIC FUNCTION ON ACCOUNT` for the checks to run. A build that creates the table again leaves it owned by the role the build ran as, so run the build and `fluid apply` as one role. See [Quality rules as data metric functions](./providers/snowflake.md#quality-rules-as-data-metric-functions).
:::

### Security

- The connection checks for orchestrators and Iceberg catalogs read the address they are given. For a host the operator neither chose nor listed, a value that is not an IP address is refused and never looked up as a name, and a metadata address inside the local-use NAT64 range (`64:ff9b:1::/48`) is refused.
- A project `.env` no longer sets the names that decide what a cosign signature check is made against, and masking covers more of what `fluid` prints and writes. Both are in the upgrade notes.

Security advisories for `0.54.0`: [credentials in a recorded contract](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-qqfq-f8xp-gr3p), [the project `.env`](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-h977-vc57-ww6w), [local output paths](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-g9gf-c322-fff7), [the accepted plan](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-2vr5-pp97-rrvp), [the plan digest](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-j3h2-7hmw-m8p9).

### Upgrade notes

**Every command line and pipeline**

- **Add `--expect-release-digest` to every `fluid apply --require-signed`,** or set `FLUID_EXPECT_RELEASE_DIGEST` for that step. Without it the command exits `2`. Take the digest from the run that sealed the release or from its approval, not from the folder you apply. Set the variable only for the step that applies the release: while it is set, `fluid apply` of a contract, a plan or a bundle is refused, and so is the apply stage of `fluid ship`. See [Naming the release to apply](./cli/apply.md#naming-the-release-to-apply).
- A project `.env` that sets any `COSIGN_` name except `COSIGN_PASSWORD` and `COSIGN_PKCS11_PIN`, or `SIGSTORE_ROOT_FILE`, `SIGSTORE_REKOR_PUBLIC_KEY`, `SIGSTORE_CT_LOG_PUBLIC_KEY_FILE`, `SIGSTORE_TSA_CERTIFICATE_FILE`, `SIGSTORE_NO_CACHE`, `TUF_ROOT`, `TUF_MIRROR`, `TUF_ROOT_JSON`, `TRANSIT_SECRET_ENGINE_PATH`, `VAULT_KEY_PREFIX` or `AWS_TLS_INSECURE_SKIP_VERIFY` has that name ignored, with a notice. Set it in the shell, in CI, or in the file `FLUID_SECRETS_FILE` names.
- A signer expression of `--require-signed` with a POSIX class such as `[[:alpha:]]`, with `[a&&b]`, `[a||b]`, `[a~~b]` or `[a--b]`, or with a `[` that opens a set, is refused with exit `2`. Write the range, or name the signer with `--certificate-identity` and `--certificate-oidc-issuer`.
- `object-lock:N` on `--release-to-require` now asks that each object was locked for at least N days from its write, so an object can pass with little lock left. To gate a release for N more days from now, extend each object version's retention with `aws s3api put-object-retention`. `fluid runs receipt check --require-locked-days N` still counts from the time of the check.
- A signed `fluid runs receipt record` and a signed `fluid runs deploy` print one more line. A script that reads their text output line by line should expect it; `--json` output has no new field.
- A product whose contract `id` is not a valid identifier (a letter or `_` first, then letters, digits, `_`, `.`, `-`, at most 128 characters) now gets no replay marker, with a warning, and no dbt run record for a build in its folder.

**Snowflake: before the first apply**

- **Semantic views.** *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* The first apply creates a semantic view for each Snowflake expose whose `semantics` can be written as one. A table gets no view, and nothing else changes for it, when its semantics hold an expression or a name the view does not take, read what is not declared, aggregate or set a time grain over the wrong type, ask for something a semantic view does not hold, or stand on a view, an Iceberg table or a table with column restrictions or row filters: see [the full list](./providers/snowflake.md#which-tables-get-no-semantic-view). `fluid validate` prints a note that `--strict` does not fail on, and `fluid plan --tofu` and `fluid apply` name the table, the reason and what to change. A table with no view stops the apply only when the apply would drop a view an earlier apply created: because its semantics no longer fit one, or because its table, or a table it joins, now has column restrictions or row filters. The deploy role needs `CREATE SEMANTIC VIEW` on each schema that holds a table that gets a view.
- **Time Travel retention is applied.** `binding.properties.data_retention_time_in_days` was refused since 0.51.0. A contract that declares it on an existing table changes that table's retention on the next apply; `fluid plan --tofu` shows the update. A table that keeps more than a day and that a dbt model rebuilds needs a permanent model (`+transient: false`). A project generated before this release does not have it: add it by hand, or regenerate with `fluid generate transformation --overwrite`, which replaces your edits. A permanent table also has 7 days of Fail-safe, so it costs more storage. Until its build makes it permanent, the table keeps 1 day. See [Time Travel retention](./providers/snowflake.md#time-travel-retention).
- **Row access and masking policies.** `fluid apply` stops before it takes a row access policy or a masking policy off a table (`opentofu_policy_removal_gate`). Declare the rule in the contract (`policy.authz.rowFilters`, `policy.authz.columnRestrictions`), or pass `--allow-policy-removal` once (also on `fluid ship`). This covers removing a row filter or column restriction from a contract, and a row access policy set outside forge on a table whose contract declares no row filter. `--allow-data-loss` does not cover it.
- **Existing objects need the product's marker.** forge writes `FLUID product: <id>` as the first line of the comment of what it creates, and re-attaches an existing database, schema, table or view only when its comment names this product. The next apply that has state updates the comment of each table and view the module manages, in place. A database, schema, table or view made by hand, by another tool or by the earlier Snowflake provider needs the `ALTER ... SET COMMENT` statement the refusal prints, or `--adopt-tables`. A run that keeps no state also stops on databases and schemas an earlier release made: run the statements once, or pass `--adopt-tables` on every run. `--adopt-shared-container` now also needs `--adopt-tables`. A table or view an earlier release made is recognised by the contract its comment records. See [Taking over an existing object](./providers/snowflake.md#taking-over-an-existing-object).
- **Tasks and row access policies need the marker too.** The first `fluid apply` after the upgrade writes it on each task and row access policy the OpenTofu state manages. The comment is updated in place and nothing is created again. One that the state does not hold, such as one made by hand or by an earlier release, needs the `ALTER ... SET COMMENT` statement the refusal prints, or `--adopt-tables`, which takes it over and writes the marker.
- Tasks and row access policies are taken over only in a database and schema the product creates. A task takes the run state the contract declares, so a task that is taken over may be started or suspended. A row access policy with another signature than the contract declares is replaced, which Snowflake refuses while a table or view uses it.
- A tag is adopted without a flag when the database and the schema around it are this product's. A warehouse, stream, masking policy, procedure, function, external volume or Glue catalog integration is not adopted.
- **Run the build and the apply as a role that can read the rebuilt tables.** The role `fluid apply` runs as must own the tables a build recreates, or inherit the role the build runs as, or the whole module fails on them.

**Snowflake: names, tasks and dbt projects**

- A name with a double quote, a control or format character (including the zero-width joiner and non-joiner) or more than 255 characters is now refused. Remove the character or shorten the name. See [Names Snowflake cannot take](./providers/snowflake.md#names-snowflake-cannot-take).
- `fluid validate` refuses an `orchestration.tasks` entry with `sql` and an Airflow `operator` or `type`, one with `sql` and no `name`, an `orchestration` or `tasks` of the wrong shape, and a schedule forge cannot write for Snowflake (for example a cron expression with no time zone, a schedule in seconds, or more than 11520 minutes). `fluid apply` checks a schedule that holds a `{{ env.NAME }}` placeholder. `fluid apply` and `fluid generate iac` also stop on a product with tasks when the run's settings name no database or schema: set `SNOWFLAKE_DATABASE` and `SNOWFLAKE_SCHEMA`, or remove the entries. See [Tasks from `orchestration.tasks`](./providers/snowflake.md#tasks-from-orchestration-tasks).
- **A generated dbt model now writes the declared table.** A run with another dbt target, such as a developer's own profile, writes it too. To keep a development run apart, write the names in `binding.location` as `{{ env.NAME }}` placeholders, generate the project again, and set the variables for that run.
- Generating a dbt project refuses a table with grants, masks or row filters that a dbt build writes, whose database, schema or table name reads differently quoted and unquoted, or that no generated model is named after. Write the name in upper case, or name the model after the expose or the table after the model. A table without grants or policies keeps dbt's names, with a warning.
- A dbt project that defines its own `generate_schema_name` macro beside the generated one does not parse. Keep one of the two.
- **Column restrictions.** In a `0.7.7` contract, each entry of `columnRestrictions[]` names `columns` or `tag`, exactly one; the schema refuses both and neither. A contract that uses `tag` needs `0.54.0` and `fluidVersion: "0.7.7"`. See [Columns selected by tag](./providers/snowflake.md#columns-selected-by-tag).

**AWS**

- A contract that the AWS planner cannot read is refused by `fluid generate iac`, `fluid plan` and `fluid apply`, where `generate iac` wrote a module before. With `--provider` naming another cloud, that cloud's module is still written. `fluid plan` still writes its plan while an `{{ env.* }}` value is unset, and for a contract with several clouds and no `--provider`. `generate iac` also checks sovereignty for `platform: glue`, `athena` or `s3` now, so a contract that generated before can be refused. Where one value belongs, write the value, not a list; add an `id` to a contract with none; write `orchestration.tasks` as a list of tasks or names with no empty entry; and let a `provider_action` task depend only on another `provider_action` task. `fluid validate` exits 1 when its AWS plan check stops on an error.
- For a contract the AWS planner cannot read, `fluid diff --exit-on-drift` now exits 2 and `fluid verify --state-drift` reports an error, because the module to compare with cannot be written.
- No partitioned Glue table is replaced by the upgrade. Where the contract declares a partition projection, `projection.*` parameters edited by hand are put back to it, and the apply waits for `--allow-data-loss` if that can hide rows: declare the values in the contract. To keep a projection the contract cannot declare, take away what makes it declare one (`required: true`, or the values).
- A projection that `fluid apply` wrote and the contract no longer declares waits for `--allow-data-loss`. It is kept instead when forge has no record of one for the table (the table had none when `0.53.0` or earlier last made it, or a later release first partitioned it, or the names of its keys changed since); set `projection.enabled: false` to turn it off. A projection set by hand in a form forge writes, on a table where forge has a record, cannot be told apart: declare the values with `required: true` to keep it.
- A module from `fluid generate iac` that you plan with `tofu` yourself shows the removal of parameters set outside the contract: add `parameters["<name>"]` to the table's `ignore_changes` to keep one. An earlier release run on a table after its projection changed in place plans to replace it.

**dbt, data and local**

- Two bounds or two value lists on one column now both become dbt tests, so a `dbt test` run that passed on the first can fail on the second. A later test whose name clashes with another now has a name of its own, ending in a short hash, and so does the table of its stored failures. If your CI selects or excludes a test by a name that two tests shared, add the new name: the old one now matches only the first test, so a test you excluded may run again.
- A freshness rule whose `selector` holds a comma fails as `fluid_freshness_columns_<rule id>`: write one rule per column.
- A local Iceberg table that a Spark build writes is reported as not checked by `fluid test`, and `fluid verify --require-every-port` fails on it.

**Federation, contract tests, MCP and embedding**

- Take the whole `user:password@` part out of an `https://` federation endpoint, the user name too; an `ssh://` endpoint keeps the user name and loses the password. Name the variable that holds the credential in `auth.secret_ref`, change the password (it is in the history of a committed file), and delete the workspace's cached clone and digest cache. A `catalog` workspace with `auth.mode: basic` and `auth.secret_ref` now sends that login, so it needs an `https://` endpoint and an entry in `FLUID_FEDERATION_SECRET_REF_ALLOWLIST`, or remove `auth.secret_ref`. See [Federated upstreams](./concepts/federation.md).
- If you changed the default branch of a `git_registry` upstream, delete `.fluid/federation/<workspace id>.digest-cache.json` once. *(since 0.54.0, [forge-cli #1488](https://github.com/Agenticstiger/forge-cli/pull/1488))*
- Give a workspace whose `id` is only dots another id, there and in `upstreamWorkspace`; on Windows, also one whose `id` ends in a dot. Remove any link inside `~/.cache/fluid/federation-git/`.
- `fluid_build.contract_tests` refuses an action's files when it runs from a home directory, a directory that holds one, a system temp directory or the filesystem root. Run it from the project directory, or list that directory in `FLUID_DUCKDB_ALLOWED_DIRS`.
- The output port MCP server's `describe` tool and `contract.yaml` and `expose.json` resources show `binding` as `platform`, `format` and `tableReference` only, and credential-named keys, in the singular or the plural, as `<omitted>`. A client that read a location or `credentials` from them must read the contract file.
- A program that embeds the engine can no longer rely on a name, or on `PYTHON_DOTENV_DISABLED`, that an engine call added to `os.environ`, and `load_dotenv` does nothing while a call runs. `StageResult.stdout` is returned as the stage wrote it, and exception objects keep their raw values; `stderr`, logs and error text are masked.

**Output that changed**

- Strings that hold a known secret, a `key=value` secret, a URL password or a token-shaped value read `***REDACTED***` in the `--json` error document, the JSON and text outputs of commands, logs and tracebacks. In command JSON and text, a string under a credential-named key (`password`, `api_key`, `client_secret` and the like) reads `***REDACTED***` too, whatever it holds. *(since 0.54.0, [forge-cli #1487](https://github.com/Agenticstiger/forge-cli/pull/1487))* A name whose last word is `pwd`, such as `db_pwd`, `DB-PWD` or `dbPwd`, is read as a password in logs, `--json` output and the documents `fluid` writes. The word is set off by `_`, `-` or a capital after a small letter. A path under a longer name, such as `OLD_PWD`, is kept. Control characters and other unprintable characters in contract text are printed spelled (`\x1b`), and a field that spans lines is indented.
- Generated Airflow, Prefect and Dagster tasks log parameter names, not values: regenerate a DAG to pick this up. The Meltano stderr logs are replaced with a `0600` file on each run.

**Contracts recorded in Glue and Snowflake**

- **Change each password and key that a recorded contract holds.** Earlier releases could record a credential written into a contract, or the value of a variable, in the `fluid_contract` parameter of a Glue table and in the comment of a Snowflake table or view. `fluid apply` leaves the record of an existing table as it is, Glue keeps earlier versions of a table, and the OpenTofu state of the table holds the record too, now and in its earlier versions. A saved `main.tf.json` or plan file and the Snowflake query history can hold one as well. `fluid verify` warns about a Glue record that may hold either; it names the table, not the value, and does not fail.
- The record now holds the contract as its author wrote it: a variable stays as its `{{ env.NAME }}` placeholder, and a credential that forge recognises is masked. The first apply updates the comment of a Snowflake table or view whose contract has a placeholder or a credential. The description, labels, tags, domain and layer of a table still show the value of a variable they use.

**The MCP output port** (`fluid mcp output-port serve`)

- **If you served an expose whose contract restricts a column with `mask` or `allow`, or has a restriction or masking rule that names a nested field or misspells a column, save the server's audit files (`~/.fluid/store/audit/`, or the directory `FLUID_AUDIT_ROOT` names) before you start it again.** Up to `0.53.0` such a column could reach clients with its real values. Each start deletes audit files older than 30 days, and the oldest ones above 256 MB in all. The `data_access` events for `sample`, `query` and `query_sql` hold the tool, its arguments (credentials masked, SQL text cut at 256 characters) and how the caller signed in, with the name and fingerprint of a client certificate when a trusted proxy forwards them. Apart from a certificate name they hold no user's name, and they do not list the columns that were returned.
- Restart running output ports: the contract is read when they start.
- Clients no longer get a column that a restriction names, whatever its `access`, the principal an `allow` names included. The port serves no masked values. A `query` that reads such a column is refused, and so is `sample` on an expose with every column restricted. To serve it on purpose, bind a second expose to a table that holds what the clients may read.
- An expose with a `mask` or `allow` restriction is now read as one with `deny` is: `query` sees only the columns `contract.schema` declares, so a measure over another column, or one that writes the table's name before a column, is refused, and the table must have every declared column that is not restricted.
- The server does not start when a restriction or masking rule names a column that cannot be told from the expose's schema, or when `masking` cannot be read. Write the top-level column as the schema does, declare it, or remove a rule for a column that is gone. `fluid mcp output-port doctor` gives the reason too. A rule that names a nested field (`address.city`) restricts the column that holds it.
- `fluid mcp output-port doctor` reads files only where `serve` may: pass it the `--readable-paths` that `serve` gets.

**A project `.env`**

- A project's dotenv file sets fewer names: more settings that steer OpenTofu, its providers, the cloud CLIs, libraries and programs are ignored, with a notice. Export them in the shell or CI. Look for `GOOGLE_OAUTH_ACCESS_TOKEN` and `GOOGLE_IMPERSONATE_SERVICE_ACCOUNT` first: without them a run signs in with whatever other Google login it finds, which may be your own. The list is in [What a project's `.env` may set](./advanced/project-dotenv-trust.md#more-names-since-0-54-0).
- A dlt build stops when a project's own Snowflake connection string or `QUERY` holds an option other than `warehouse`, `role`, `private_key` or `private_key_passphrase`.

**Digests, plans and federation**

- A plan or a sealed release that an older release made, and that holds text not in Unicode NFC, is refused (`apply_plan_digest_plan_text_unbound`; `not-intact` for a release). Run `fluid plan` or seal again, and approve the new digest. Use this release on the machine that applies too: an older one does not check `textDigest`.
- A contract whose text is not all in NFC (a decomposed accent, for example) gets another digest once: run `fluid contract digest` again and set the new value in `consumes[].upstreamDigest`. An upstream that serves its digest (`http_registry` or `catalog`) serves the new value once it has computed it with this release; then delete `.fluid/federation/<workspace id>.digest-cache.json`.
- The digest cache of an earlier release is not used, so the upstreams must be reachable on the first run. A contract with two keys that are the same key in canonical JSON has no digest, and `fluid plan` refuses it.

**Reading local outputs**

- `fluid test`, `fluid contract-validation` and `fluid diff` read a local output only where `fluid verify` reads it: the contract's directory, its workspace with the folders searched for upstream contracts, and `FLUID_DUCKDB_ALLOWED_DIRS`. Move an output that lies elsewhere, or list its directory there. A contract that lies directly in a home or temporary directory needs a project folder.
- `fluid verify` no longer treats `*`, `?` or `[` in an output path as a pattern: for `loans[1].csv` it reports that it could not read the output, where it checked `loans1.csv`.

**Snowflake: after the first apply**

- Use this release on every machine that applies a product with quality rules or `semantics`: an earlier one plans to remove the data metric functions and the semantic view and stops, and with `--allow-data-loss` it removes the functions.
- Run `fluid apply` before the next `fluid verify --strict` of such a product. Until then verify reports the semantic view and the functions as missing and exits `1`.
- Run `fluid verify` as the role that deploys, or as a role the contract names as a reader of every table the semantic view joins. Do not grant `SELECT` on the view by hand: verify reports a reader the contract does not name.
- Writing the marker on a task that runs after others suspends the root of its graph for a moment and starts it again, also when the root belongs to another product.

### What changed

- **Snowflake quality rules run as data metric functions,** and `fluid verify` reads them. See the warning above.
- **A Snowflake expose's `semantics` become a semantic view** that `fluid verify` checks. *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A table whose semantics do not fit one gets no view and a note. See [Semantic views](./providers/snowflake.md#semantic-views).
- **A column restriction can select its columns by `tag`,** on Snowflake, Databricks, BigQuery and AWS. See [What each target applies](./advanced/governance.md).
- **A compute policy file, `fluid.compute.yaml`, maps compute classes to Snowflake warehouses.** A build names a class with `execution.runtime.resources.computeClass`, `fluid compute classes` and `fluid compute resolve` answer what it is, and `fluid validate` checks it. A build still runs on the warehouse its settings name. See [`fluid compute`](./cli/compute.md).
- **A Snowflake view waits for the tables its body reads,** and a grant on a view over a governed table waits for the table's policies. A warehouse the module creates is a `STANDARD` warehouse.
- **`fluid apply` says why it stops** on an existing object it does not adopt, on a view of `views[]`, and on each failed retention or data metric function step.
- **A new partition value updates a Glue table in place,** and parameters set outside the contract are kept. See the [AWS provider page](./providers/aws.md).
- **`fluid apply RELEASE_DIR --expect-release-digest SHA`** applies only the release with that digest.
- **`--sign` says what it publishes** after a signed write and in its help.
- **A federation endpoint that holds a password is refused.**
- **`fluid profile` measures statistics across related tables in DuckDB** where a large Parquet read is held. The profile is unchanged.
- **A re-run of a release publish under `object-lock:N`** passes for the objects the first run wrote.

- **The MCP output port leaves out every column that a restriction or masking rule names,** not only those with `access: deny`. See [Restricted columns on the query tools](./advanced/mcp.md#restricted-columns-on-the-query-tools).
- **A column restriction whose columns cannot be told is refused by every reader,** not skipped: both or neither of `columns` and `tag`, a tag no column carries or only a nested field carries, or a `tags` value that is not a list of tag words.
- **A Snowflake `orchestration.tasks` entry is created as declared or refused.** `<n> HOURS` is written as minutes, and tasks that run `after` one another are changed one at a time.
- **A generated dbt model writes the declared Snowflake table,** and stops before it builds when a `{{ env.NAME }}` name reads as another object unquoted. Each bound rule keeps its own dbt test.
- **A plan notice names a table, schema or database whose name differs quoted and unquoted.**
- **With the OpenTofu engine, `fluid apply plan.json` works on the plan it checked for the whole run,** also if the file is replaced while it runs.
- **A contract-test action opens its declared files inside the working directory,** under the limits in the upgrade notes.
- **A federated git upstream is read from the branch that is its default now,** a `catalog` upstream can use `auth.mode: basic`, and `fluid apply` says why a declared upstream workspace is missing.
- **`fluid marketplace instantiate --output` keeps the contract's references, and `fluid market --format json` writes one valid JSON document.**
- **Build banners print contract text as written,** so a bracketed word no longer ends a run, and a long failed Snowflake plan output no longer stalls its explanation.
- **A host name that cannot be looked up is refused with a message,** and a task written as a name alone no longer stops the AWS planner.

### Known issues

- Adding a column to an existing table and, in the same change, a data metric rule, semantic dimension, measure or key over it stops `fluid apply`, because the module is applied before the build adds the column. For a semantic view, the old view and its grants are gone after that run. To go on, take out what reads the column, apply with the build (`fluid apply --mode amend-and-build`), then add it back. Add such a column in one change and what reads it in a second.
- *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* An expression that Snowflake itself refuses, such as `DATE_TRUNC` over a text column in a dimension without a grain, stops the apply.
- *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A semantic view that the OpenTofu state no longer holds is not adopted: the apply fails when it creates a view that exists, so drop it by hand and apply again. See [Known limits](./providers/snowflake.md#known-limits).
- An empty table, or a freshness column with no value, violates none of the data metric expectations, where `fluid test` fails the rule. Views and Iceberg tables get no data metric functions. The contract cannot set the data metric schedule, and an association dropped by hand does not come back on a plain `fluid apply`. A key over required columns counts a NULL as a value. Snowflake measures freshness only when the table changes, so it does not catch a table that stops changing: run `fluid verify`, or set a timed `DATA_METRIC_SCHEDULE` on the table. The same data metric function, attached to the same columns by something else, fails the apply; one attached after a build creates the table again, and before the next `fluid apply`, is replaced.
- A rule is attached by the column type the contract declares: a build that writes the column as a type the function does not take fails the apply after the build, at that step. A rule that names a variable `fluid apply` does not fill in is not attached. On an edition without data metric functions the apply fails with Snowflake's message.
- A plan that replaces a table loses tags set on it outside the contract, and the stop names only the masking policies.
- A pinned dbt model whose database name dbt fills in as another object unquoted stops after dbt has created the run's schemas, so an empty schema may be left.
- The `FLUID product:` marker tells products apart and does not prove who wrote it. A build that creates a table or view again drops it: keep the state with `--state-backend`. Changing the contract's `id` makes marked objects another product's. Setting a comment needs ownership, `MODIFY` or `APPLY COMMENT`.

## Changes in 0.53.0

`0.53.0` writes the newest version of each standard in stage 3 (ODPS 4.2, Bitol ODPS `v1.1.0` and ODCS 3.2.0) and lets an option choose each version, and reads each document in stage 4 by the version it declares. On Snowflake the module writes a plain column name in upper case, the plan stops when a role the contract names does not exist, `fluid apply` warns when a build runs as a role that a column restriction or row filter covers, and each dialect column type maps to the Snowflake type it names. Exports keep a key that only describes a secret and still leave out a value that holds one, and a credential name that ends in `PAT` is read as a credential's.

### Security

- A contract field written as `{{ env.<NAME>_PAT }}`, or with `PAT` as a word of the name, was filled in with the variable's value in releases before this one where a rendered contract is written: the OpenTofu module and its state, a Snowflake table comment, and a published catalog document. If a contract used such a placeholder, rotate that credential, then run `fluid apply` and publish again so the comment and the documents are written without it.

### Upgrade notes

- A catalog that validates only the earlier versions keeps working with `--odps-lf-version 4.1 --odps-bitol-version v1.0.0 --odcs-version 3.1.0` on stage 3 (and on `fluid ship`). `ODPS_VERSION=4.1` and `ODPS_API_VERSION=v1.0.0` in the environment of the pipeline pin the two ODPS documents the same way; ODCS has no environment pin, so `--odcs-version 3.1.0` is what keeps it at 3.1.0. ODCS 3.2.0 reads `relationships` with more than two parts, `synonyms` and the Iceberg server type natively; a document written at 3.1.0 keeps what 3.1.0 cannot state in `fluidExtras`.
- No document is converted between versions: each export writes the version asked for, from the contract.
- A Snowflake plan now needs each role the contract grants to, masks for or filters rows for to exist before `fluid apply`. Create the role first, or correct its name in the contract (an unquoted name is stored upper case; a quoted one keeps its case). The role running `fluid plan` must see each such role in `SHOW ROLES`; on the accounts tested, every role sees every role.
- **forge does not convert an existing column.** A Snowflake table made before this release, by the module or by a dbt build forge generated, holds a VARCHAR column where the contract declares `mediumint`, `longint`, `bigserial`, `year`, `datetime2`, `smalldatetime`, `timestampntz`, `row`, `super`, `bytea`, `raw`, `blob`, `geom` or `point`. `fluid apply` plans no change for it, because the module leaves a table's columns to what builds into it, and names the column as drift. `fluid verify` reports a type mismatch, and `fluid verify --strict` fails on it. To give the column its new type, recreate it as a data migration you run: add a column of the new type, copy the values into it, drop the old column and rename the new one, or recreate the table.
- `fluid validate`, `generate iac` and `apply` refuse, for a Snowflake table, declarations they wrote before: `bignumeric`, `bit`, `interval` and `hll` (declare the type the message names), and a length or a fractional-second count outside Snowflake's limits or not written in digits (`varchar(0)`, `varchar(200000000)`, `time(12)`, `varchar(abc)`). `varchar(max)` is still the bare VARCHAR. `nvarchar2`, which the schema does not admit, is refused on Snowflake too: it was written as VARCHAR.
- On a Snowflake Iceberg table, `super`, `row`, `geom` and `point` are refused, as `variant`, `object` and `geometry` are: they were written as text columns before.
- The 0.52.0 note on a Snowflake `binding.location.region` the region tables do not know no longer applies: `fluid validate --strict` and `fluid ship` pass on such a region again, unless a sovereignty policy requires a jurisdiction, and the regions that note named are known. `--no-strict` is not needed for them.
- A contract whose `sovereignty.jurisdiction` is `US` and whose Snowflake or Azure binding is in `usgovvirginia` or `usgovarizona` (`AZURE_USGOVVIRGINIA`, `AZURE_USGOVARIZONA`) now fails the jurisdiction check (a warning under `enforcementMode: advisory`), as one in an AWS GovCloud region does: those regions are in the `US-GOV` jurisdiction, and naming them in `sovereignty.allowedRegions` no longer turns the finding into a warning. Before, the region read as unknown.
- A Snowflake region written as `{{ env.NAME }}` whose variable name reads as a secret's (password, secret, token, key, auth and the like) now fails `fluid validate`, where it failed only at `fluid apply` before. Write the region, or name a variable whose name does not read as a secret's.
- A label, metadata or argument key with `PAT` as a word (`github_pat`) is left out of exported and published documents and masked in imported arguments, as one with `PASS` is.
- A contract field written as `{{ env.<NAME>_PAT }}`, or with `PAT` as a word of the name, is no longer filled in on the paths that leave a credential-named placeholder as written (the OpenTofu module, the table comment, a published catalog document): it stays as written there, with a warning naming it, as `{{ env.<NAME>_TOKEN }}` does. Write such a value where the provider reads its credentials, or name the variable outside the credential words.
- A name that ends in `pass`, `pat`, `pw` or `salt` is read as a credential's in printed output and logs, so a count or a flag under one (`TESTS_PASS=12`, `allPass: true`, a JSON value under `"first_pass"`) is masked too, and a JSON number or block under such a name prints as the masked string.
- A table the module created earlier with lower case columns, and that no build has recreated since, has to have its columns renamed once. The next `fluid apply` stops at plan time and prints the statements, for example `ALTER TABLE <table> RENAME COLUMN "book_id" TO "BOOK_ID";`. Run them, then apply again. After the rename, a query that names such a column quoted in lower case (`"book_id"`) no longer finds it: name it unquoted or in upper case.
- A build that creates its table with quoted lower case column names keeps them lower case, so the guard refuses every apply after such a build. Write the names unquoted in the build.
- A table a build already recreated needs nothing: the guard finds the upper case columns, the module forgets the old attachment of each mask (it destroys nothing) and makes the new one on the upper case column.
- A row filter over two or more columns declared in lower case is bound to the upper case names the module now writes, in the order the provider lists those names. For some names that order differs from the one before, and the module then replaces the policy once at the next `fluid apply` (the new one is created before the old one is dropped). Check what such a filter shows after the upgrade, as for any replaced filter.
- An `ODPS_VERSION` or `ODPS_API_VERSION` pin to a version no exporter writes (`4.0`, say) now stops `fluid generate artifacts` and `fluid ship` at stage 3 with exit code 2, where it used to go on. Remove the pin, or set it to a version the exporter writes. ODCS has no environment pin: a pipeline that pins both ODPS documents to their earlier versions still writes ODCS 3.2.0 until it passes `--odcs-version 3.1.0`.

### Known issues

- The guard costs one `SHOW TABLES` and one `DESCRIBE` per guarded table at plan time, about 0.2 to 0.5 s each. A contract whose column names are all upper case, or exist only quoted, has no guard and no cost.
- A table or a schema that does not exist yet passes the guard. A database or schema the product only references (a pool) that does not exist makes the data source fail the plan with the provider's own `object does not exist` message; the plan would fail at the table create anyway.
- A Snowflake role name that contains a single quote is not supported.
- With a password sign-in, the check of a build's role in `fluid apply` is skipped with a note, also for a user Snowflake does not ask for a second factor.
- `fluid datamesh-manager publish --contract-format dcs` writes the same document as the default.
- Publishing to OpenMetadata 2.1.x still fails on the first table request (HTTP 400).
- An alert route's `connection` that reads as an id is kept in exported documents, so a short secret of letters, or of one word and a few digits, pasted there is kept too. The schema says a route holds no secret: keep the address, URL or key in the scheduler connection it names.

## Changes in 0.52.0

`0.52.0` signs and verifies sealed releases, lists every request a catalog publish sends in a dry run, and makes exports and publishes carry only allow-listed build fields, and leave out any key or value that names or holds a credential. It writes ODCS native fields and reads them back, gives the ODPS v4.1 export a header and a freshness objective that state the contract's own values, and makes `fluid diff` compare an expose's version, service levels and quality rules. On Snowflake it tags columns, grants each permission what it needs, applies `policy.authz.readers` and `writers`, applies the module again after a build that recreates a table, and checks a binding's region against the account. On AWS it refuses a schedule or trigger with no build behind it, and on AWS and GCP it refuses `policy.privacy.rowLevelPolicy`. More commands write a file where it is named: a symbolic link at its name is replaced, not written through, unless it leads to a file in the same folder or below it, a keyed signature writes to no public log, and error text spells the control characters it quotes. Rotate the credentials a contract's bindings use if an export or a publish from an earlier version went to a catalog or another shared place. Breaking: an AWS schedule, trigger or `step-functions` engine is refused, `policy.privacy.rowLevelPolicy` on AWS or GCP is refused, Snowflake grants that applied wider than written or not at all, and declarations that nothing applied, are refused, a Snowflake `binding.location.region` must match the account, `fluid diff --fail-on-breaking` exits 1 for a weaker service level or a removed quality rule, a project `.env` no longer sets where the Snowflake connector reads its configuration, how it checks the server, or where its traffic and browser sign-in go, a folder link that leads outside the working folder stops a write, and a bundle or receipt signed with a key carries no log entry.

### Upgrade notes

- **Rotate credentials after an earlier export or publish.** If an export or a publish from an earlier version went to a catalog or another shared place, rotate the credentials the contract's bindings use. From this release a publish carries only allow-listed build fields and leaves out any key or value that names or holds a credential, and source URLs are sent without user and password.
- `orchestration.schedule` with `orchestration.engine` set to `none`, or not set, is now refused on AWS. Name an engine that runs the product (`dagster` or `prefect`, through `fluid generate schedule`), or run `fluid apply --mode amend-and-build` on that cadence from CI. For Airflow, `fluid generate schedule --scheduler airflow` writes a DAG for an Airflow you run, and the contract is applied without `orchestration.schedule` (see `mwaa-environment-not-emitted`).
- `orchestration.triggers` with any engine is now refused on AWS. Run the product from your scheduler or from CI on the event, and remove `orchestration.triggers`.
- `orchestration.engine: step-functions` is now refused on AWS, with or without a schedule. Use `dagster` or `prefect`, Airflow as above, or a CI cadence.
- The next `fluid apply` of a contract that once got the generated Lambda removes what forge made for it: the Lambda functions, the EventBridge Scheduler schedule, the permissions, S3 notifications and event source mappings that called them, and the Step Functions state machine. None of them holds data, so the data-loss gate does not stop for them.
- `orchestration.schedule` with `dagster`, `prefect`, `kubeflow` or `custom` plans no AWS schedule resources: that engine's own scheduler runs it. `airflow` and `mwaa` are unchanged, and the MWAA environment is still refused by `fluid generate iac`.
- A planned `lambda.ensure_function`, `lambda.add_permission`, `lambda.create_event_source_mapping`, `eventbridge.ensure_schedule`, `eventbridge.ensure_rule` or `s3.ensure_notification` with a missing required field is now refused with the op and the field names instead of being left out of the module.
- A file one of these commands writes at a name that is a symbolic link is replaced by the file instead of being written where the link leads, unless the link leads to a file in the same folder or below it. A folder link below the working folder that leads outside it now stops `market --output`, `odcs import`, `odcs export`, `odcs validate --report`, `odps export`, `odps-bitol export`, `odps import`, `generate dbt-tests`, `split`, and `generate artifacts` for its ODCS and ODPS files (`--emit odcs`, `--emit odps-bitol`), with an error that names it (`verify --out` already stopped there): point the output flag at the folder you want, name the folder the link leads to directly as an absolute path, or make the link lead inside the project. For `split`, that includes a contract in a folder reached through such a link: name the contract by its real path, or run `split` in that folder. `split` takes `..` in its paths as written: `--out lnk/../dist` is `dist` in the working folder, wherever `lnk` leads. A named pipe inside the project is no longer taken as an output path; one outside it, or `/dev/fd/N`, still is. On Windows these files now end their lines with LF, as on other systems.
- A contract that validates today is refused when an AWS or GCP expose declares `policy.privacy.rowLevelPolicy`. Remove it and write the rule as `policy.authz.rowFilters` (BigQuery tables, and AWS Glue tables with `governance.lakeFormation` grants).
- **Snowflake: grants that would apply wider than written, or not at all, are refused.** `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` stop with the fix:
  - Permissions no Snowflake table privilege expresses: `admin`, `manage` and `create` (they compiled to `SELECT`), a word the schema does not know, and a grant that lists no permissions (policy compile read it as `read`; apply granted nothing). `fluid policy compile` exits 1 on these too. List the permissions the role needs, and grant ownership, schema privileges and administration in Snowflake itself.
  - `conditions` on a grant that covers a Snowflake expose: a Snowflake grant has none, so the grant was unconditional.
  - A grant scoped to an `exposeId` the contract does not have.
  - A principal of `policy.authz.readers` or `writers` that the binding does not map to a role (they are granted now): add it to `binding.principals`, or write it `role:<NAME>`.
  - `policy.authz.readers` or `writers` on an Iceberg expose in a Glue or REST catalog, as its `accessPolicy` grants already are: the module creates no table for it to grant on.
  - An `insert`-only grant on a Snowflake view or Iceberg table, which take `SELECT` only here: it would grant nothing. Scope it to the table exposes, or add `read`.
  - In `security.access_control.grants`, which only `fluid generate iac` reads (the schema has no `security` block, so validate, plan and apply refuse it): a grant that names an object type without the object, or the object without its type (it became a grant on the whole account; write `object_type: ACCOUNT` for an account privilege), and a privilege the contract's access declarations already grant the role on the same table, view, schema or database (two resources would hold it, and removing either would revoke it).
- A file one of these commands writes at a name that is a symbolic link is replaced by the file instead of being written where the link leads, unless the link leads to a file in the same folder or below it. A folder link below the working folder that leads outside it, or a link that takes a contract edited in place outside it, now stops `generate artifacts`, `forge`, `init`, `forge data-model`, `forge ai`, `mask` and `contract apply-suggestion` / `migrate-product-type` with an error that names it: point the flag at the folder you want, name the folder or file the link leads to directly as an absolute path, or make the link lead inside the project. A named pipe inside the project is no longer taken as an output path; one outside it, or `/dev/fd/N`, still is. On Windows these files now end their lines with LF, as on other systems.
- The 0.51.0 note to run `fluid apply` again after a build that replaces a Snowflake table no longer applies to `fluid apply --mode amend-and-build` or `replace-and-build`, which now do it themselves. A build run another way (a dbt job your scheduler runs) still needs a `fluid apply` after it, and a module written by `fluid generate iac` a `tofu apply`.
- With snowflake-connector-python 4.x, a `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE` that is set next to a key file with no passphrase now stops the output port's sign-in ("Password was given but private key is not encrypted"), as it already does in the Snowflake provider. Unset the variable for that key. The connector 5.x accepts it.
- **Snowflake: more declarations that nothing applies are refused.** `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` stop with the fix:
  - `policy.privacy.rowLevelPolicy` on a Snowflake expose: declare the filter as `policy.authz.rowFilters`, which becomes a Snowflake row access policy.
  - `binding.governance` on a Snowflake binding: its keys (Lake Formation and the like) are another platform's.
  - A grant, a reader or a writer that covers a Snowflake view with no body, such as the views `fluid import` writes for dbt models. `fluid apply` does not create such a view (the build that materialises it does), and the grant used to be skipped with a log line while `fluid verify` expected it. Scope the grant with `resources` to the exposes `fluid apply` creates, and grant on the view where it is made (for a dbt model, its `grants` config).
- A Snowflake expose with no `location.database` is reported once, by the binding check, not a second time for the table it leaves unprovisioned.
- The next `fluid apply` creates the tag objects the columns need (`FLUID_SENSITIVITY` and the tags named by column labels) in the product's schema.
- A table label or expose label that becomes the tag `FLUID_SENSITIVITY` (for example `fluid-sensitivity`) is now refused, because forge writes that tag itself. Rename the label.
- Setting a column tag needs the same APPLY privilege on the tag that the table tags need.
- A build that recreates the table (`CREATE OR REPLACE`) drops its column tags, as it drops the table tags, until the next `fluid apply`.
- A column whose name is a plain identifier with a lower case letter (`loan_id`, `Title`) is not tagged. Snowflake reads an unquoted name as upper case, so a build creates `LOAN_ID`, and a tag set on the name as written would fail the apply that follows the build. The plan names such a column and its upper case spelling (`fluid validate` stays quiet, so a contract that applies still ships); write the column name in upper case in the contract to have it tagged, and until then what such a column declares is not checked. A name that is not a plain identifier (it holds a space or a dot, for example) is tagged as written.
- These now fail `fluid validate` and `fluid apply` where they were ignored before: a column label key that is not ASCII or is longer than 63 characters, a label value or the joined `tags` of a column over 256 characters, and a tagged column name that holds a double quote.
- `fluid verify` now checks column tags, so a product that declares them shows the tags row failing until the next `fluid apply` has set them.
- A Snowflake contract with `binding.location.region` now needs an account in that region. `fluid apply`, `fluid apply --dry-run` and a `fluid generate iac` module run with `tofu` stop at the plan, before any change, when the account is in another region. Set the region to the account's region (`SELECT CURRENT_REGION()` shows it), remove it, or point `SNOWFLAKE_ACCOUNT` at an account in that region.
- `fluid validate`, `fluid plan`, `generate iac` and `apply` refuse these Snowflake `binding.location.region` values, which applied before without being checked:
  - a multi-region or dual-region (`EU`, `US`, `ASIA`, `EUR4`, `NAM4`): no account is in one. Write the account's own region. A sovereignty policy that requires the EU jurisdiction is still met by any region in the EU.
  - a Snowflake region id written with `-` for `_` (`AWS-EU-CENTRAL-1`): write `AWS_EU_CENTRAL_1`, or the cloud's code `eu-central-1`.
  - text with a dot that is not a region group before a region id (`PUBLIC.eu-central-1`, `eu.central`, `AWS_EU_CENTRAL_1.`): write `PUBLIC.AWS_EU_CENTRAL_1`, `AWS_EU_CENTRAL_1` or `eu-central-1`.
  - anything else that is neither a region id nor a cloud code, and a value that is not text.

  Write the region as `SELECT CURRENT_REGION()` shows it, or as its cloud code. A region the region tables do not know is only a warning: the plan still compares it with the account's.
- A bundle or receipt signed with a key from now on carries no transparency-log entry or timestamp, and is checked by the key alone: forge checks a key with `--insecure-ignore-tlog`, so a keyed signature made offline verifies everywhere and leaves no log record to monitor. A plain `cosign verify-blob --key` (which requires a log entry) and an older forge refuse such a bundle: pass `--insecure-ignore-tlog`. Files signed before keep their entries and still verify. To keep a log entry for a keyed signature, pass `--signing-config` with a config that names one (`fluid ship`).
- `fluid odcs import` of a contract exported by this version restores each build in that reduced form, not whole. Keep the bundle or the source contract for the full builds.
- `fluid odcs import` now reads an ODCS document's own native fields into FLUID: a `classification` in FLUID's sensitivity vocabulary becomes the column's `sensitivity`, a single string example, foreign key or synonym becomes a column label, and a document's one plain `{channel, tool: slack}` support entry becomes `metadata.owner.slack` when the document names a `team`. Only a document `fluid` wrote (it carries the `fluidExtras` property) has its one schema object's plain `{role, access: read|write}` entries of `roles` read back as the readers and writers of `policy.authz`; the `roles` of a third party's document stay inert, as before, so importing one grants nothing, and a `context.instructions` becomes an expose's `ai-instructions` only under the same rule. What FLUID wrote is named in the `nativeFromFluid` list of `fluidExtras`; a document that is only republished from a third party's import never lists them, whatever else it carries.
- A reader of the ODPS v4.1 export that used `product._legacy` reads `product.details` instead; the columns of each output port are in the ODCS contract written beside it. A reader of `SLA.freshness.maxAgeHours` now gets the declared objective.
- `fluid diff --fail-on-breaking` now exits 1 for a weakened service level or a removed quality rule, which it used to pass. Counts of changes rise for contracts whose `qos`, version, rules or not-compared fields changed.
- A contract read back from an OpenMetadata table (`extension.odcs_contract`) holds each build in the reduced form too, so rebuild from the bundle or the source contract, not from the table.
- These names are no longer read from a project `.env`: `SNOWFLAKE_CONFIG_PATH`, `SNOWFLAKE_PROFILE`, `SNOWFLAKE_USE_LEGACY_TOML_FILE`, `SNOWFLAKE_SKIP_TOML_FILE_PERMISSION_VERIFICATION`, `SNOWFLAKE_HOME`, `SNOWFLAKE_CONNECTIONS`, `SNOWFLAKE_DEFAULT_CONNECTION_NAME`, `SNOWFLAKE_CONNECTION_NAME`, `SNOWFLAKE_DISABLE_OCSP_CHECKS`, `SNOWFLAKE_INSECURE_MODE`, `SNOWFLAKE_CERT_REVOCATION_CHECK_MODE`, `SNOWFLAKE_MIN_TLS_VERSION`, `SNOWFLAKE_DISABLE_SAML_URL_CHECK`, `SNOWFLAKE_NO_PROXY`, `SNOWFLAKE_TMP_DIRECTORY_PATH`, `SNOWFLAKE_OAUTH_AUTHORIZATION_URL`, `SNOWFLAKE_OAUTH_REDIRECT_URI`, `SNOWFLAKE_OKTA_URL`, `SNOWFLAKE_TOKEN_ACCESSOR_TOKEN_ENDPOINT`, `SNOWFLAKE_TOKEN_ACCESSOR_REDIRECT_URI`, `SNOWFLAKE_TOKEN_ACCESSOR_MIN_TLS_VERSION`, `SNOWFLAKE_TOKEN_FILE_PATH`, `SNOWFLAKE_WIF_ALLOWED_HOST_SUFFIXES`, `SNOWFLAKE_TLS_CIPHERS`, `SNOWFLAKE_ENABLE_AWS_WIF_OUTBOUND_TOKEN`, `SNOWFLAKE_RUNNING_INSIDE_XP`, `SNOWFLAKE_RUNNING_INSIDE_SPCS`, `SF_TEST_BROWSER_OPENER`, `SF_SKIP_WARNING_FOR_READ_PERMISSIONS_ON_CONFIG_FILE`, `SNOWFLAKE_TROUBLESHOOTING_REPORT_PATH`, `SNOWFLAKE_TROUBLESHOOTING_ENABLED`, and every name starting with `SNOWFLAKE_OCSP_`, `SF_OCSP_`, `SNOWFLAKE_CRL_`, `SNOWFLAKE_PROXY_` or `SF_TEMPORARY_CREDENTIAL_`. Move the ones you use to your shell or to the file `FLUID_SECRETS_FILE` names.
- A filter whose columns were bound the wrong way round has its policy replaced once at the next apply: the new policy is created before the old one is dropped. From then on the filter reads the right columns, so the rows it shows can change. Check such a filter after the upgrade. Masking policies are not affected.
- A row filter over two or more columns is refused, before `tofu init`, when `tofu` is built for a 32-bit platform (`386`, `arm`, `mips` or `mipsle`): the provider lists the columns in an order that holds for 64-bit builds only. Run a 64-bit OpenTofu. When the platform of `tofu` cannot be read, the machine forge runs on decides: a known 64-bit machine is let through, any other is refused. A module applied by hand, without forge, is not checked.
- A Snowflake `binding.location.region` that the AWS, Azure and GCP region tables do not know (`AZURE_USGOVVIRGINIA`, `AZURE_USGOVARIZONA`, `AZURE_QATARCENTRAL`, `AZURE_ITALYNORTH`, `AZURE_POLANDCENTRAL`, `AZURE_SPAINCENTRAL` among them) gives a warning, so `fluid validate --strict` and `fluid ship`, which validates strictly, fail on it. Leave out `--strict` for `fluid validate`, pass `--no-strict` to `fluid ship`, or leave the region out, until the tables know it.
- On `fluidVersion` 0.7.5 or older, write a Snowflake reader or writer the provider cannot map as `role:<NAME>`: `binding.principals` needs 0.7.6 or newer.
- The ODPS v4.1 export no longer writes `SLA.availability.measurementWindow` either.
- `fluid diff` matches quality rules by where they are declared and by id: a rule moved from `contract.dq.rules` to a column's `quality` reads as one rule removed, which is breaking, and one added.
- `fluid validate --format json` and SARIF output carry governance notes (severity `note`, `ERR_CONTRACT_GOVERNANCE`) for local and GCP contracts that declare governance a target does not apply. GitHub code scanning shows them as notes.
- Every command that writes where a file is named now reads `..` after a linked folder as written, not only `fluid split`, and replaces an existing output that has a second hard link instead of writing through it; the new file takes the default mode.
- Snowflake column tags also refuse a column label named `fluid_tags`, two labels that differ only in case, and a `fluid-sensitivity` label on a column or on the contract.

### What changed

- **`fluid ship --release-dir DIR --sign` signs the sealed release, and `fluid apply DIR --require-signed` requires the signature.** `--sign` writes `release.json.sigstore.json` beside `release.json` with cosign, keyless or with `--sign-key REF`, and publishes nothing if it cannot sign. `--require-signed` checks it for the signer you name before `fluid apply` reads anything else of the release. `--sign` with `--release-to` is refused. See [Signing a release](./cli/ship.md#signing-a-release) and [Requiring a signed release](./cli/apply.md#requiring-a-signed-release).
- **`fluid publish --dry-run` lists every request a catalog publish sends** for the Data Mesh Manager (Entropy Data), DataHub and OpenMetadata targets, in order, with credentials masked. It opens no connection. See [`fluid publish`](./cli/publish.md).
- **`fluid diff --baseline` and `--impact` compare an expose's version, service levels (`qos`) and quality rules.** A weaker service level and a removed quality rule are breaking, and `--fail-on-breaking` exits 1 for them. Every other expose field that changed is reported as changed and not compared, and `--impact` places it as governance, documentation or interface. See [`fluid diff`](./cli/diff.md).
- **ODCS exports write what ODCS has a field for into that field,** and `fluid odcs import` reads each back, so FLUID to ODCS to FLUID stays lossless at 3.1.0 and 3.2.0. See [`fluid odcs`](./cli/odcs.md).
- **The ODPS v4.1 (Linux Foundation) export states the contract's own values.** The header carries `productVersion`, `categories` and the schema URL the specification publishes, `SLA.freshness.maxAgeHours` and the `updateFrequency` dimension state the declared freshness objective, and the `_legacy` block is gone. See [`fluid odps`](./cli/odps.md) and [Does the document conform?](./cli/generate.md#does-the-document-conform).
- **Exports and publishes carry only allow-listed build fields.** An ODCS or ODPS v4.1 export keeps only the build fields a published document may carry, leaves out any key or value that names or holds a credential, and warns how many values it left out. The DataHub, OpenMetadata and Data Mesh Manager publish follows the same rule, and a source URL is sent without user and password. A document imported with `fluid odcs import` or `fluid odps import` and published again keeps its own custom properties, roles and servers only where they hold no credential.
- **Governance a target does not apply is now said, not skipped.** `fluid validate`, `fluid plan` and `fluid apply` print a note when a local, AWS or GCP expose declares governance that no grant or policy is written from, `fluid policy-apply` says what it did not apply, and `policy.privacy.rowLevelPolicy` on AWS and GCP is refused. See [What each target applies](./advanced/governance.md).
- **An AWS schedule no longer deploys a Lambda that runs nothing.** `orchestration.schedule` or `orchestration.triggers` on AWS with no engine that runs the product, and `orchestration.engine: step-functions`, are refused by `fluid plan`, `fluid generate iac`, `fluid diff` and `fluid apply` with `AwsScheduleRunsNoBuildError`. A contract with no engine, or with `step-functions`, which the schema does not accept, stops at the schema check in `fluid plan` and `fluid apply` first. See [Scheduling on AWS](./providers/aws.md).
- **A Snowflake column's `sensitivity`, `labels` and `tags` become column tags,** `fluid verify` reads them back, a build that recreates a table is followed by a second apply, a binding's `location.region` is checked against the account, and `insert` grants `INSERT` only. The Snowflake items are in the upgrade notes above, and the [Snowflake provider page](./providers/snowflake.md) describes the provider.
- **`fluid validate` no longer reads a key template in a description as a placeholder,** and fails when its governance check cannot run (`ERR_CONTRACT_CHECK_FAILED`). `fluid generate artifacts` names the product in `MANIFEST.json`.
- **The Snowflake output port signs in with a passphrase-protected key.** `fluid mcp output-port serve` also reads `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE`.
- **A keyed signature writes to no public log.** `--sign-key` of `fluid ship`, `fluid bundle --sign`, `fluid runs receipt record --sign` and `fluid runs deploy --sign` pass cosign a signing config that names no service, so a keyed run asks no Sigstore service. Keyless signing is the public Sigstore by design.
- **More commands write a file where it is named.** A symbolic link at the file's name is replaced unless it leads to a file in the same folder or below it, and a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`. See [Where a command writes a file](./cli/README.md#where-a-command-writes-a-file).
- **Error text from the contract is shown with its control characters spelled.** The error panel spells each character that is not printable, such as `\x1b`, and shows its title as text.
- **A grant on a governed Snowflake table waits for its masks,** and a row filter over two or more columns tests each condition against the right column.
- **Generated CI templates pin `github/codeql-action/upload-sarif` v4.39.7 and `aws-actions/configure-aws-credentials` v6.3.3.** The pin check holds a release for 72 hours and skips pre-releases.
- **The README of a generated project links its deployment section to pages that exist.**

### Known issues

- A URL that holds a user and no password (`ssh://git@host/repo.git`) is left out of published documents, as one that holds a password is, and so is a URL value (under a `url` key or in a location) whose query holds an `@`, such as an e-mail parameter, and so is free text that holds a URL with a host that has no dot, a port and, later, an `@` (`redis://redis:6379; contact @platform-team`). Each leaves out a value that holds no credential.
- Publishing to OpenMetadata 2.1.x fails on the first table request (HTTP 400), as it does before this change: the table body names no database schema, carries a fully qualified name, and writes custom properties the server does not know. The dry run lists these requests as the publish sends them.
- An alert route's `connection` (`alerts.routes[].connection`) is left out of exported and published documents, so a webhook or Slack route re-imported from ODCS needs it added back. *(Fixed in 0.53.0, [forge-cli #1412](https://github.com/Agenticstiger/forge-cli/pull/1412): the id of a route's `connection` stays when it reads as a plain id.)*
- A label or metadata key whose name holds a word such as `auth`, `pass`, `token` or `sig` is read as naming a secret and is left out of exported and published documents: `auth_type`, `pass_rate` or `token_count_source` do not reach a catalog. The bundle keeps them. *(Fixed in 0.53.0, [forge-cli #1419](https://github.com/Agenticstiger/forge-cli/pull/1419): a key that only describes a secret, such as `auth_type`, keeps a plain value. See [What an export carries](./cli/odcs.md#what-an-export-carries).)*
- A path segment that reads as a credential assignment, such as `token=web` in a partition path, makes the ODCS server location fall back to its bucket.
- `fluid contract migrate-product-type --write` checks each file as it writes it, so a file it refuses (one that leads outside the project) stops the run after the files before it were rewritten. Move the link and run it again.

## Changes in 0.51.0

`0.51.0` makes `fluid apply` set grants, column masks, row filters and tags on Snowflake, checks a versioned table's conventions on its data, and lets a 0.7.7 contract declare a data profile output port and apply change events to an Iceberg table. It also checks the Confluent Cloud API key in `fluid doctor --live`, binds `fluid verify`'s run records to the machine, product and build that wrote them, writes files where they are named and never where a symbolic link leads, and builds a Snowflake `format: iceberg` expose as an Iceberg table. Breaking: Snowflake declarations that nothing applied are refused, a Snowflake contract that declares `columnRestrictions` or `rowFilters` gets them enforced on its next `fluid apply`, a 0.7.7 validity window gets new rules, run records without this machine's signature read as "not checkable" until the next `fluid apply`, and `fluid init` and `fluid demo` write into the workspace's `products_dir`.

### Upgrade notes

- **Snowflake: three declarations that nothing applied are refused now.** `fluid validate`, `fluid plan` and `fluid apply` stop with the fix for each:
  - A principal of `accessPolicy.grants[]`, `columnRestrictions` or `rowFilters` that the Snowflake binding does not map to a role. Add it to the binding's `binding.principals` (`group:analysts: ANALYST`), or map it to `[]` for none. A binding with no `binding.principals` takes `role:<NAME>` as written.
  - `policy.privacy.masking` on a Snowflake expose (it was a note). No build masks rows while it writes a Snowflake table. Declare `policy.authz.columnRestrictions` with `access: mask`.
  - `binding.encryption` on a Snowflake binding (it was ignored), `kms: none` apart; a block with no `kms` counts as `product`. A key of your own is Tri-Secret Secure, a Business Critical feature set up for the whole account with Snowflake.

  Also refused: `access: allow` (a masking policy can only name the roles it covers, so a role it does not know would read the column; use `deny` or `mask`), a row filter that reads a column a restriction masks (Snowflake rejects that combination), a mask or filter on a view or an Iceberg table, and two exposes that write one table when either declares grants, restrictions or filters (each builds the table, so one would replace the other's policies). On a contract whose `fluidVersion` is older than 0.7.6 (0.7.1 to 0.7.5), the schema has no `binding.principals` and no `access: mask`, so the only fix it accepts is to write each Snowflake principal as `role:<NAME>`. Moving the contract to `fluidVersion: 0.7.6` opens the other fixes. Do not write `role:` into a contract that also binds to GCP or AWS, since that principal reaches their IAM grants too: move such a contract to 0.7.6 and map its principals per cloud.
- **Known gap: a build that recreates a governed Snowflake table drops its masks, row filter, grants and tags.** A dbt build, or a build that runs embedded SQL, writes a Snowflake table with `CREATE OR REPLACE TABLE`, which removes what `fluid apply` attached to the old table. Until the next `fluid apply`, a role that still reaches the new table, such as its owner or a role with grants on the schema's future tables, reads it without the masks and the row filter. forge does not put them back after a build yet. For now, run `fluid apply` again after each build; `fluid verify --strict` reports the lapse. See [Governance after a build](./providers/snowflake.md#governance-after-a-build).
- **A Snowflake contract that already declares `columnRestrictions` or `rowFilters` gets them enforced on its next `fluid apply`.** Until this release only `fluid verify` checked them. A build role that no mask or row filter exempts, such as a parent of a covered role (often `SYSADMIN`), reads the masked or filtered data and writes it downstream. Before you apply, exempt the build role, or run builds as a role the policy allows.
- **A 0.7.7 contract with a validity window gets the new rules without declaring them.** `fluid test` and the generated dbt and Databricks tests judge them, so a history with a gap between versions fails `validity.chain` until the window declares `chain: none`, and a Databricks job build of a timestamp window with an `openEnd` literal is refused.
- **`fluid init --quickstart`, `--blank`, `--template`, `--blueprint` and `fluid demo` write into the workspace's `products_dir`.** In a workspace that sets it, the product is now in that folder and no longer in the current one, so a script that runs `cd <name>` after them breaks. Set `products_dir` to `.` to keep the old place, or use the folder the next steps print.
- **An expose that requires the audit is no longer served while its audit record cannot be written.** This holds for `policy.agentPolicy.auditRequired: true` and for an `agentPolicy` block that leaves `auditRequired` out. `fluid mcp output-port` answers the call with `AuditUnavailable`. Make the audit folder writable (`FLUID_AUDIT_ROOT`, or `~/.fluid/store/audit/` when it is not set) before you start the gateway, for example in a read-only container, or write `auditRequired: false` in the contract if the audit trail is not wanted.
- **`fluid plan --mode` stops with exit code 2 for a value other than `dry-run`, `create-only`, `amend`, `amend-and-build`, `replace` or `replace-and-build`,** `reconcile` and `maintain` included, as they take no plan. Drop the flag for a plan with no mode, or give one of those modes.
- **`fluid doctor --contract ... --live` fails on a contract with Confluent Cloud resources** when the Cloud API key is unset or refused. It used to skip the check and exit 0. Give the doctor run the key `fluid apply` uses.
- A Snowflake product whose labels meet at one tag name, are named like a tag forge sets, are not text, or whose tags would not fit on one object is now refused. Until now its labels were not applied at all.
- To get the new Snowflake tags on a product that is already applied, run `fluid apply` once. `fluid verify` reports them as missing until then, and fails on it only under `--strict`. That first apply also updates the table comment of a product whose description ends with a new line, as YAML block text does.
- With a DuckDB 2.0 release installed (2.0.0 or 2.0.1 so far), a run that reads or writes local files through DuckDB logs `duckdb_path_check_folds_dotdot` once. Pin `duckdb<2` until a DuckDB release carries duckdb/duckdb#29765, or, to refuse forge's DuckDB connections to local files on those releases instead, set `FLUID_DUCKDB_PATH_CHECK=strict` in the operator's environment. A dbt build opens DuckDB through dbt-duckdb, not through these connections.
- **Run records without this machine's signature read as "not checkable" until the next `fluid apply`.** `fluid verify` no longer uses a run record that is unsigned, was signed by another machine's key, was written before this release (it carries no `bound` field), or sits in another product's or build's folder. Apply again on the machine that verifies and the records it writes are used. To verify on another machine, such as a CI runner, place the same key file at `<FLUID_USER_HOME>/trust/record.key` (mode 0600, in a folder of mode 0700) on both, written from a CI secret before both `fluid apply` and `fluid verify`. The key is never read from an environment variable, and no setting was added. A record names its product and build, not the contract folder: one copied between two folders of the same product and build ids reads as that folder's own. If `fluid apply` warns that a run record is written without this machine's check, the `trust` folder under `FLUID_USER_HOME` is a link, belongs to another account or is group-writable: fix it, or `fluid verify` cannot use any record.
- **A Snowflake contract that applied before can now be refused.** The refusal names the expose, the key and the fix. Two exposes whose tables differ only by case, such as `Loans` and `LOANS`, are refused: write the name the same way in both, or give each its own table.
- **A report, scheduler file, bundled contract or OpenTofu dependency lock at a name that is a symbolic link is replaced by the file** instead of being written where the link leads, unless the link leads to a file in the same folder or below it. A link at a report's name that leads to `/dev/stdout` is replaced too: name `/dev/stdout` itself as the output instead. A folder link below the working folder that leads outside it now stops the reports of `fluid test`, `policy-check`, `contract-validation`, `validate-artifacts` and `schedule-sync`, and the scheduler files, with an error that names it (`validate --report` and `bundle --out` already stopped there): point the output flag at the folder you want, or make the link lead inside the project. A named pipe inside the project is no longer taken as an output path; one outside it, or `/dev/fd/N`, still is. A scheduler file is replaced rather than rewritten: it takes the owner of the user who ran the command, its folder must be one that user may write, and a DAG file mounted into a container on its own cannot be replaced. On Windows these files now end their lines with LF, as on other systems.
- **A plain table made for a Snowflake Iceberg expose is not replaced in one apply.** For an Iceberg table in Snowflake's own catalog, `fluid plan` and `fluid apply` name the table and the data-loss gate stops the apply; under `--allow-data-loss` the apply refuses it too, because one apply cannot replace a table by an Iceberg table of the same name. Copy its rows if you need them, drop it (`DROP TABLE "<DATABASE>"."<SCHEMA>"."<TABLE>"`, as the note prints it), then apply again; the build fills the new table. For a Glue or REST catalog, the plain table an earlier release made is dropped under `--allow-data-loss`, and the build writes the table through a catalog-linked database you create first (`LINKED_CATALOG`).
- A dbt build of an Iceberg table on `SNOWFLAKE_MANAGED` storage needs dbt-snowflake 1.13 or later.
- A Snowflake Iceberg expose in Snowflake's own catalog cannot declare a column `timestamp_tz`, `json`, `variant`, `object`, `struct`, `map`, `array`, `geography` or `geometry`: an Iceberg table has no such column, and `fluid validate` refuses it and names the type to declare instead: `timestamp_ltz` for `timestamp_tz` (it keeps the instant and drops the offset), `string` for `json`, `variant`, `object`, `struct`, `map` and `array`, `string` or `binary` for `geography` and `geometry`. A plain table (`format: snowflake_table`) keeps every type. A declared string or binary length, or a time scale above 6, is written as the Iceberg table holds it, with a warning.
- **On a 0.7.7 contract, an embedded Debezium Server Iceberg sink that forge-cli derives and that writes an expose with a key column must declare `sink.changes`:** `apply` (inserts, updates and deletes applied by the key; deleted rows removed) or `append` (every change event a row). `fluid validate`, `plan`, `apply`, `genie` and `generate flink` refuse it without one, since appending changes to a keyed table duplicates every changed row without a word. On 0.7.7 a key no longer turns on, by itself, the upsert that kept deleted rows as soft deletes. A contract older than 0.7.7 keeps what it had and gets no new refusal.
- `streamingSink.upsertMode` on Kafka Connect is still refused, now with the reason: Apache Iceberg's Kafka Connect sink appends every record. Apply change events with the embedded Debezium Server sink and `sink.changes: apply`.
- `fluid apply` and `fluid plan --tofu` stop with `output_path_leads_outside`, and the state check of `fluid diff` and `fluid verify --state-drift` fails, when `.fluid`, `.fluid/iac` or a folder below it is a symbolic link that leads outside the project. Move the folder the link leads to into the project and remove the link, or keep the workdir in another folder with `--workspace-dir` (`fluid apply`, `diff` and `verify`): its `.fluid/iac` then holds it. A folder, named pipe or other special file at `main.tf.json` stops `fluid apply` with `opentofu_module_not_written`.
- When `.fluid` leads outside the workspace, the stages of a pipeline run as separate commands no longer share a run id: each command uses one of its own and says so once. `fluid ship` still hands its stages one id through `FLUID_RUN_ID`.
- The local provider's Iceberg publish (`fluid apply` on local) stops before it writes when the table's current snapshot holds equality deletes, whichever engine wrote them. Compact the table with an engine that reads them (Spark, Trino, Flink), or publish to another table.
- If a sink's `debezium.server.sink.config` sets `upsert` or `upsert-keep-deletes` (or, with `sink.changes: apply`, `create-identifier-fields`, `nested-as-variant`, `allow-field-addition` or `upsert-op-field`), remove it when you declare `sink.changes`: the refusal names the setting.

### What changed

- **`fluid apply` sets grants, column masks and row filters on Snowflake.** `accessPolicy.grants[]` become table privileges for the mapped roles, `policy.authz.columnRestrictions[]` one masking policy per restricted column (`deny` shows NULL, `mask` shows `last_four`, `first_four` or `nullify` values), and `policy.authz.rowFilters[]` one row access policy per table. They are resources the provider owns, so a later apply finds nothing to do and removes what the contract no longer declares, and removing one no longer needs `--allow-data-loss`. Tag-based masking and restrictions on a view or an Iceberg table are not set.
- **A contract's labels, classification and lineage become Snowflake object tags,** and `fluid verify` checks every tag apply sets on a table or view. An existing tag is adopted instead of failing the apply. The tags in the Snowflake plan file are the ones apply sets, and the older planner-only names are gone.
- **A versioned table's conventions are checked on its data (0.7.7 preview).** An expose that declares a validity window gets `validity.versions`, `validity.chain`, `validity.openEnd` and the `lifecycle` rules, which `fluid test`, the dbt `fluid_rule` tests, the Databricks job tests and the ODCS export carry.
- **A 0.7.7 contract can declare a data profile output port,** an expose of `kind: data_profile` that names another expose and the statistics of it that may be published, and `fluid validate` checks it. A profile is never planned or created as a table, and statistics are not computed yet.
- **A change-data-capture build can apply its changes to an Iceberg table (0.7.7 preview).** `sink.changes: apply` on the embedded Debezium Server sink applies inserts, updates and deletes by the table's key, and `sink.changes: append` writes every change event as a row.
- **`fluid doctor --contract ... --live` checks the Confluent Cloud API key** with one HTTPS read of one environment. A contract whose Confluent resources are only Schema Registry subjects makes no call.
- **`fluid verify` reads a run record only if this machine signed it for the product and build whose folder holds it.**
- **A Snowflake binding the module cannot apply as written is refused** by `fluid validate`, `fluid generate iac` and `fluid apply`, and a Snowflake expose bound as `format: iceberg` is an Iceberg table, with the grants and tags of its expose.
- `fluid apply --ensure-opentofu` installs OpenTofu 1.13.11 and checks the archive against a SHA-256 table in the code. `fluid profile` reads a Parquet source of 100,000 records or more in DuckDB, so it takes much less time and memory.
- `fluid workspace changes review <id>` moves a request into review, so `fluid workspace changes approve` can approve it, and both take a prefix of at least 4 characters of the id. `fluid mcp output-port` serves no call whose audit record it could not write, when the expose requires the audit, and with `FLUID_AUDIT_ROOT` set the audit records also go to the configured Store.
- The plan digests are described as unkeyed SHA-256, integrity against an accidental edit or a stale plan, not authenticity. `binding.properties.comment` on a Snowflake table is the table's description in its comment. `RunnerConformance` provides the `conformance_ctx` fixture its tests take.
- The catalog's Snowflake sign-in turns the connector's cloud platform probe off as well, and the OpenTofu module and `.fluid/run-id.txt` are written where they are named. The check that SQL from a contract passes before it runs refuses any SQL on a DuckDB connection that has a source database scanner loaded.
- A pull request in forge-cli records its change as a file under `changes/` and the release folds the files into `CHANGELOG.md`, which stays the release record.

## Changes in 0.50.3

`0.50.3` moves Snowflake products to the `snowflakedb/snowflake` OpenTofu provider 2.25, stops `fluid retention sweep` from deleting a build's cursors and watermarks, and makes `fluid test` and `fluid contract-validation` read each table's schema live. It also turns off the Snowflake connector's cloud platform probe, writes files where they are named and never where a symbolic link leads, and writes contract text into generated dbt, Dataform, Dagster and Prefect files as text. Breaking: the first `fluid plan` or `fluid apply` of a Snowflake product applied with an earlier release upgrades its OpenTofu state, which an earlier release cannot read afterwards; `retention.runState` covers run records only; a task of another type than `provider_action` in `orchestration.tasks` is a `fluid validate` warning, so `--strict` fails on it; a GCP contract with a Composer environment and a task the renderer refuses fails the plan; a `dependencies` entry that names no task is an error; `fluid test` and `fluid contract-validation` read each table's schema live unless you pass `--cache`; the operating system's login name is no longer taken for the Snowflake user; a project `.env` no longer sets `SNOWFLAKE_WORKLOAD_IDENTITY_PROVIDER`; a Databricks Lakeflow check that references a product `consumes[]` does not list stops the plan; a folder link that leads outside the working folder stops a write; a merge-queue build no longer renders `custom-scaffold` templates; a dbt model that builds a governed BigQuery table gets an enforced model contract; `fluid generate transformation` refuses a name that dbt or Dataform would read as code; and Jinja a contract writes into the generated dbt profile is written as text.

### Upgrade notes

- **The first `fluid plan` or `fluid apply` of a Snowflake product applied with an earlier release upgrades its OpenTofu state.** The provider's own state upgrade moves each table's id and `nullable`; nothing in Snowflake is recreated. An earlier release cannot read that state afterwards. To be able to go back, keep a copy of the state before the first run with this release (a local `terraform.tfstate`, or the S3 object's previous version). A saved plan made by an earlier release also holds the earlier provider's lock, so `tofu init` refuses it: run `fluid plan` again.
- **The retention sweep keeps cursors and watermarks.** `retention.runState` now covers run records only. A product that is retired keeps a few hundred bytes of state per stream. See [`fluid retention`](./cli/retention.md).
- **A non-`provider_action` task in `orchestration.tasks` is a validate warning.** `--strict` (the default of `fluid ship` stage 1) fails on it. Remove the task or run it outside the DAG.
- **A GCP contract with a Composer environment and a task the renderer refuses fails the plan.** `fluid plan`, `generate iac` and `apply` now fail instead of planning a deployment with no content.
- **A `dependencies` entry that names no task is an error.** It gets the "depends on non-existent task" error that a `dependsOn` entry always got.
- **`fluid test` and `fluid contract-validation` read each table's schema live.** ([forge-cli #1339](https://github.com/Agenticstiger/forge-cli/pull/1339)) To reuse a schema read in the last `--cache-ttl` seconds, as before, add `--cache`. `--no-cache` is the default now and is still accepted. See [The schema cache](./cli/test.md#the-schema-cache) and [`fluid contract-validation`](./cli/contract-validation.md).
- The operating system's login name (`USER`, `LOGNAME`, `LOGIN` or `USERNAME`) is no longer taken for the Snowflake user, or for any other setting forge reads under a bare name. A setup that signed in with no `SNOWFLAKE_USER` set, because the login name matched the Snowflake user, now stops with "Snowflake user not specified": set `SNOWFLAKE_USER`.
- A project `.env` no longer sets `SNOWFLAKE_WORKLOAD_IDENTITY_PROVIDER`: `fluid` warns and leaves it out. Set it in the shell or CI environment that runs `fluid`, under that name: the bare `WORKLOAD_IDENTITY_PROVIDER` is no longer read for Snowflake.
- `fluid` now turns the Snowflake connector's cloud platform probe off. To keep it, set `SNOWFLAKE_DISABLE_PLATFORM_DETECTION=false` in the shell or CI environment; a project `.env` may not set it.
- A symbolic link at a report's or generated file's name is replaced by the file, unless it leads to a file in the same folder or below it. The local run's log is made owner-only (`0600`) when it is new. A folder link below the working folder that leads outside it (a `runtime` that points elsewhere, say) now stops the write with an error that names it: point the output flag (`--out`, `--report`) at the folder you want, or make the link lead inside the project.
- A Databricks Lakeflow check that references a product `consumes[]` does not list now stops the plan. List the product in `consumes[]`, or, for a product that consumes nothing, have the operator name it in `FLUID_QUALITY_REFERENCE_ALLOWLIST`.
- On Windows, the reports and files that forge now writes where they are named end their lines with LF, as on other systems. They were written in text mode, which turned each line ending into CRLF.
- **A merge-queue build no longer renders `custom-scaffold` templates.** On a GitHub build with `GITHUB_EVENT_NAME=merge_group`, `fluid ship` leaves `custom-scaffold` out of `--emit`, and `fluid generate artifacts --emit custom-scaffold` stops with `custom_scaffold_change_request`, as on a pull-request build. Pass `--allow-scaffold-on-change-request` only when the queued changes are trusted.
- **A dbt model that builds a governed BigQuery table gets an enforced model contract, and its table name is checked.** `fluid generate` writes `config: {contract: {enforced: true}}` for such a model without `--model-contracts`, so `dbt build` fails when the model's output does not match the contract's columns, a required column is held by a `not_null` constraint in place of a `not_null` test, and a column type dbt on BigQuery does not map is refused. Generation is also refused, naming the expose, for a governed table that no generated model is named after (embedded SQL, a multi-stage build, the dimensional and Data Vault layouts) and for a table name dbt cannot be given. Name the model that builds the table after it, and write the table name plainly or as `{{ env.NAME }}`.
- **`fluid generate transformation` refuses a name that dbt or Dataform would read as code.** A stage name, `dependsOn` id, expose id, build id or column name with a single quote, a backslash, a brace or a control character is refused, naming the field (Dataform also refuses a double quote, a backtick and a dollar sign, and a dbt column name a double quote, a backtick or a square bracket). Rename it in the contract. A column name that is not one plain identifier is now written quoted, not bare.
- **Jinja a contract writes into the generated dbt profile, `dbt_project.yml` or `catalogs.yml` is written as text, and a credential placeholder in a profile field is refused.** `fluid apply` writes `schema: "{{ env_var('USER') }}_dev"` as that text: write `{{ env.USER }}_dev`, which forge fills in. A `{{ env.NAME }}` placeholder in a field the profile writes stops `fluid apply` before dbt starts, on every platform, naming the field and the variable, when the variable's name looks like a credential: a name ending in `_KEY`, `_PAT` or `_PASS`, the BigQuery service account key variable, or a name the redactor matches in part (`AUTHOR_SCHEMA`, `TOKEN_SCHEMA`, `SNOWFLAKE_PRIVATE_KEY_PATH` and `GOOGLE_APPLICATION_CREDENTIALS` all count). A profile value that holds `DBT_ENV_SECRET` stops it too. Rename a variable that holds no secret, or leave the field out and set it in the environment that runs the build.
- **The local provider's `copy` step writes where its output path names it.** A relative output path whose folder is a link leading outside the working folder (`data` pointing at another disk, say) now stops the apply with an error that names the link, as forge's reports do. Give the output an absolute path, or make the link lead inside the project.

### What changed

- **`fluid validate` warns about an orchestration task the Airflow scheduler cannot render.** It warns for each such task (`ERR_CONTRACT_UNRENDERED_ORCHESTRATION_TASK`, pointing at the task's `type`), as `fluid generate schedule` already refused it.
- **`fluid viz-graph <contract> --provider-actions` renders the contract's `providerActions` as a dependency graph** (`svg`, `png`, `dot` or `html`). A contract with no `providerActions` exits `1`. See [`fluid viz-graph`](./cli/viz-graph.md).
- `fluid retention sweep --state-root` names the state folders that are links, and where each points, as `followed_links` in its report, and says under `notes` when a `contract.fluid.yaml` sits in the working folder and is not read.
- **Snowflake products apply with the `snowflakedb/snowflake` OpenTofu provider 2.25 (was 2.23),** and forge-cli ships the provider's lock file, so `tofu init` installs exactly the tested release.
- A dead letter is swept at the period of the product that wrote it, and the DuckDB and Meltano runners leave `dlq/<run-id>/.owner` naming the product.
- An orchestration task's `dependencies` are read as well as `dependsOn`, by the Airflow renderer, the Dagster scheduler and the provider generators. A single id written without a list counts as one edge.
- `fluid generate schedule --scheduler dagster` and `--scheduler prefect` write a contract's text into the generated file as data, and a dbt model's table name, `fluid apply`'s dbt profile and the Dataform files keep a contract's text as text.
- The live OpenTofu test tiers no longer drop each other's objects, and the BigQuery load pins the DuckDB session zone to UTC once connected.

## Changes in 0.50.2

`0.50.2` makes `fluid` read YAML merge keys the same way on every PyYAML 6.0 release, limits the products a `labels.references` rule may read, signs in to Snowflake for `fluid doctor --live`, checks a Snowflake product's governance in `fluid verify`, and masks more in console output and logs. It also keeps each product to its declared retention, writes no DAG for a build nothing schedules, lands files in UTC, and applies a second time after a dbt build into a governed BigQuery table. Breaking: a YAML mapping with two `<<` keys is refused; a `labels.references` rule outside the contract's scope is not executed, and `fluid validate --strict` and `fluid ship` stop on it; an `accessPolicy` grant with an empty `resources` list is refused on GCP and Databricks; `fluid validate --strict` fails on an `accessPolicy` grant whose `resources` scope it cannot read, on every platform; a Snowflake binding with no region is an error under the default sovereignty mode; a project `.env` value of `SNOWFLAKE_AUTHENTICATOR` other than `snowflake` is no longer loaded; dbt in a container stops before it starts when only a Snowflake key file path is set; build SQL that reads the time zone (`CURRENT_DATE`, a cast of a `TIMESTAMP WITH TIME ZONE`) gives UTC values; `fluid retention sweep` exits `1` for a declaration it cannot read, stops when a contract cannot be read, does not follow a state folder that is a link unless you pass `--state-root`, and with `--state-root` does not read the contract in the working folder; `fluid generate schedule` exits `1` for a `bash` or `python` task with `--scheduler airflow` and `0` for a contract with nothing to schedule; and `fluid apply` on a governed BigQuery table with a dbt build can fail with `apply_governance_after_build_refused`.

### Upgrade notes

- **A YAML mapping with two merge keys is refused.** ([forge-cli #1322](https://github.com/Agenticstiger/forge-cli/pull/1322)) In a contract, a fragment, an import file, a config file, or any other YAML file `fluid` reads with its safe loader (ODCS and ODPS documents, deploy targets, release locks, bundles), `fluid` refuses a mapping that writes `<<` more than once, and a merge that brings the same mapping twice (`<<: [*a, *b, *a]`, or a mapping listed beside another that merges it). PyYAML 6.0.3 merges every `<<` of a mapping and 6.0.5 only the last, so such a file can mean something else on each release. Until now `fluid` read such a file with whatever PyYAML was installed: every `<<` applied on 6.0.3, a later one winning a key two of them bring, and only the last on 6.0.5. Write the mappings in one list, the one that should win first: `<<: *a` followed by `<<: *b` becomes `<<: [*b, *a]`. The refusal message says the same. `fluid` also refuses a base60 (sexagesimal) integer of more than 1000 places, as PyYAML 6.0.5 does. See [YAML anchors and `<<` merges](./concepts/contract-refs.md#yaml-anchors-and-merges).
- **A `labels.references` rule outside the contract's scope is not executed.** ([forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314)) `fluid test` follows a column's `labels.references` only into the contract itself, a product its `consumes[]` lists, or a product the operator names in the new `FLUID_QUALITY_REFERENCE_ALLOWLIST` (comma-separated product ids, set in the shell: a project `.env` cannot set it). A rule that reads any other product is reported as not executed, at its own severity, so an `error` rule makes `fluid test` exit `1`, and `fluid validate` warns (`contract_reference_outside_scope`), so `--strict` and `fluid ship` stop on it. List the product in `consumes[]`, or, for a product that consumes nothing (a source-aligned one), have the operator set the variable. See [Reference rules on the local provider](./cli/test.md#reference-rules-on-the-local-provider).
- **An `accessPolicy` grant with an empty `resources` list applies to no expose, and GCP and Databricks refuse it.** ([forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316)) Through 0.50.1 an empty list applied to every expose, in `fluid policy compile`, in the GCP and Databricks emitters and in the MCP gateway's row-filter readers. `fluid validate`, `fluid plan` and `fluid generate iac` now refuse a GCP or Databricks contract that has one (`gcp-grant-scope-unmapped`, `databricks-grant-scope-unmapped`), and `fluid policy compile` warns, names the grant and compiles no binding for it. Omit `resources` to grant on every expose, or name the exposes. See [Scoping a grant to an expose](./providers/gcp.md#scoping-a-grant-to-an-expose) and [`fluid policy compile`](./cli/policy-compile.md).
- **`fluid validate` warns on a grant whose `resources` scope it cannot read, on every platform.** ([forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320)) An empty list, or an entry that is neither `$.exposes[*]` nor an expose by id (such as `$.exposes[?(@.kind=='table')]`, the example the schema's own description gives), binds to no expose in `fluid policy compile`. `fluid validate` now says so with a warning that names the grant (`ERR_CONTRACT_GRANT_SCOPE_UNREADABLE`), so `--strict` exits `1` and `fluid ship` stops at its validate stage. Through 0.50.1 only a GCP or Databricks contract and a Kafka topic said so. Name each expose the grant is for, write `$.exposes[*]` for every expose, or drop `resources`. See [Governance binding checks](./cli/validate.md#governance-binding-checks-since-0-17-0).
- **A Snowflake binding with no region is an error under the default sovereignty mode.** ([forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316)) A contract with a `sovereignty` block whose Snowflake expose sets no `binding.location.region` passed before. `enforcementMode` defaults to `strict`, so `fluid validate` now reports an error and `fluid plan` exits `1` without writing a plan. Set `binding.location.region`, as the Snowflake region id or the cloud's code (`eu-central-1`), or set `sovereignty.enforcementMode` to `advisory` to report it without blocking. See [Sovereignty](./concepts/sovereignty.md) and [The binding's region](./providers/snowflake.md#the-binding-s-region).
- **A project `.env` may set `SNOWFLAKE_AUTHENTICATOR` only to `snowflake`.** ([forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317)) The operator chooses how their own account signs in, so a project value such as `externalbrowser`, an identity provider URL or `WORKLOAD_IDENTITY` is not loaded, and a warning names the file. Set the variable in your shell or CI environment. See [A project `.env` and `SNOWFLAKE_AUTHENTICATOR`](./providers/snowflake.md#a-project-env-and-snowflake-authenticator).
- **dbt in a container no longer takes a Snowflake key file alone.** ([forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317)) The file that `SNOWFLAKE_PRIVATE_KEY_PATH` names is not in the container, so a run with that variable and no `SNOWFLAKE_PRIVATE_KEY` stops before dbt starts. Set `SNOWFLAKE_PRIVATE_KEY` to the key's text.
- **The generated dbt profile names each secret with `env_var()`.** ([forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317)) `profiles.yml` no longer holds the Snowflake password, key passphrase or OAuth token, the Redshift or PostgreSQL password, or the Databricks token. Each is a reference to `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE`, `SNOWFLAKE_OAUTH_TOKEN`, `REDSHIFT_PASSWORD`, `PGPASSWORD` or `DATABRICKS_TOKEN`, so the process that runs dbt needs that variable, including a dbt run you start by hand with a profile that `fluid` wrote. A Snowflake profile signs in one way, in the order the provider's own connection uses: a workload identity, a key pair (`SNOWFLAKE_PRIVATE_KEY_PATH`), an OAuth token, another authenticator, a password. See [The dbt profile](./providers/snowflake.md#the-dbt-profile).
- **`fluid doctor --contract ... --live` signs in to Snowflake.** ([forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313)) The Snowflake identity row signs in the way `fluid verify` does and becomes `exact`, or `unsupported` with a refusal kind or the connector's error number, which makes the preflight not ready, as for the other clouds. Without the `snowflake` extra the check is skipped and says so. Through 0.50.1 the row stayed `requires live proof`. See [Check the sign-in before an apply](./providers/snowflake.md#check-the-sign-in-before-an-apply).
- **`fluid verify` reads a Snowflake table's governance when the contract declares it.** ([forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324)) Four rows, `grants`, `masking_policies`, `row_access_policy` and `tags`, each only when the contract declares what it checks; a product that declares none is verified as before. A missing grant, policy or tag is `CRITICAL`, so `--strict` fails. The rows read grants, masks and filters; `fluid apply` sets only the attribution tags in 0.50.2. See [Check grants, policies and tags after an apply](./providers/snowflake.md#check-grants-policies-and-tags-after-an-apply).
- **`fluid test` reaches the live table of a BigQuery contract that uses the flat `binding.location`.** ([forge-cli #1318](https://github.com/Agenticstiger/forge-cli/pull/1318)) A contract written to the 0.7 schemas (`project`, `dataset` and `table` directly under `binding.location`) now gets its live checks. Through 0.50.1 `fluid test` read only a `location.properties` block, which the schemas forbid, so a schema-valid contract never reached the table. Rows that reached no live table, on any platform (an incomplete location, a failed connection, a platform with no live check), now read "not checked" where "Resource exists", "Schema fields" and "Row count / SLA" showed as passed. See [`fluid test`](./cli/test.md).
- **A coding agent runs in a private folder.** ([forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314)) The coding-agent providers (`--llm-provider claude-code`, `codex`, `cursor` and `kiro`) run each call in a new folder of their own (mode `0700`, removed afterwards): in the system temp folder when no other account can change it or any folder above it, and in `<XDG cache>/fluid/agent-scratch` otherwise. Where neither place is closed (a container or a CI runner whose home is shared), the call warns (`coding_agent_open_working_folder`) and runs in a new private folder in the temp folder. To avoid the warning, set `FLUID_FORGE_AGENT_CWD` to a folder only you can write to, or make one of the two folders writable only by you. The first call in a process warns. See [Environment variables](./advanced/environment-variables.md).
- **The redaction layers mask more, and some text that is not a secret too.** ([forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317)) The console, the log filter and the AWS, GCP, local and Snowflake provider loggers share one redaction core, so a secret shape that one masks is masked by all. They now mask a connection string's password (`Pwd=`, `PWD=`, a braced value), `SecretString=`, camelCase keys such as `SecretAccessKey` and `clientSecret`, the value after a credential flag on a command line (`--password <value>`), a `Basic` credential in any spelling, an Oracle login with no `jdbc:` prefix, a URL whose `://` is percent-encoded, and a credential key with an invisible character inside it, such as a zero-width space. A private key block is masked in time linear in the length of the text. Some text that is not a secret is masked too: a word after `--password`, `--token` and similar flags, a key that ends in a credential word (`nextToken`, `requirePassword`), and a name, a slash and a word before an at sign and a dotted host. A masked JSON member stays valid JSON.
- **`fluid retention sweep` keeps each product to the retention its contract and policy file declare, and stays inside `.fluid`.** ([forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315), [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328)) Through 0.50.1 every product was swept at 30, 90, 365 and 180 days, and a link in the state folder was followed wherever it led. The command exits `1` for a declaration it cannot read, and a contract it cannot read stops the sweep. The report gains `policies`, `policy_sources`, `problems` and `swept_at_defaults`. Without `--state-root`, a `.fluid`, `runs`, `logs`, `lineage`, `dlq` or `policies` folder that is a link is not followed: the report lists it under `problems` and the command exits `1`. With `--state-root` the link is followed as before, and the contract in the working folder is not read, so name the contracts as arguments: `fluid retention sweep --state-root .fluid contract.fluid.yaml`. See [`fluid retention`](./cli/retention.md).
- **`fluid generate schedule` exits differently in two cases.** ([forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315)) A contract with nothing to schedule (every build `manual`, `event` or `timetable`) writes no DAG and exits `0`, where it wrote a nightly DAG or exited `1`. A `bash` or `python` task beside a `provider_action` task was dropped from the DAG with exit `0`; it now exits `1` and names the task. Alone it already exited `1` without naming it. `fluid validate` still passes such a task. `fluid scaffold-composer` writes no DAG for a build nothing schedules either, and a DAG that 0.50.1 wrote for one stays where it is: remove it from the output folder and from the scheduler. `fluid export --engine airflow` refuses a task of another type too, where 0.50.1 wrote a DAG, and the GCP Composer plan logs `composer_dag_render_failed` and declares no DAG for it. See [`fluid generate schedule`](./cli/generate.md#fluid-generate-schedule).
- **Landed files and the local provider's connection use UTC.** ([forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315)) A `TIMESTAMP WITH TIME ZONE` reaches a CSV with a `+00` offset on every machine, where the offset followed the machine's time zone. `CURRENT_DATE` and a cast of a `TIMESTAMP WITH TIME ZONE` to a `DATE` or a `TIMESTAMP` in build SQL give UTC values too.
- **A dbt build into a governed BigQuery table is followed by a second apply.** ([forge-cli #1323](https://github.com/Agenticstiger/forge-cli/pull/1323)) `fluid apply --mode amend-and-build` and `--mode replace-and-build` on the OpenTofu engine apply a second time to declare the table's policies again, and may fail with `apply_governance_after_build_refused`, with or without `--allow-data-loss`, when the model builds a column differently from the contract. See [Governance after a dbt build](./providers/gcp.md#governance-after-a-dbt-build).

### What changed

- **`fluid test` follows a reference only inside the contract's scope.** See [Reference rules on the local provider](./cli/test.md#reference-rules-on-the-local-provider).
- **The Snowflake Dagster export wires a dependency named twice once, and the Prefect flow prints with `print()`.** A repeated `dependsOn` entry wrote a repeated keyword argument, which fails when Dagster loads the file.

## Changes in 0.50.1

`0.50.1` fixes the Open Data Product Specification v4.1 export (`fluid generate standard --format odps-v4.1`, its alias `opds`, `fluid export-opds` and `fluid odps export`) and widens what the redaction layers mask. Breaking: `fluid generate standard --format odps-v4.1` exits 1 when the document it wrote does not conform, and `fluid validate-artifacts` now checks the `opds/` documents against the official schema.

### Upgrade notes

- **`fluid generate standard --format odps-v4.1` writes documents that follow the Open Data Product Specification v4.1, and exits 1 when one does not.** ([forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297)) The export followed an older copy of the schema, so `dataAccess`, `dataQuality.declarative` and `SLA.declarative` were arrays and `dataHolder` was a flat object. They are now objects keyed by name (`dataAccess` is `default` for the first expose and the expose id for each further one) and `dataHolder` has one entry per language. `SLA` is written only from what the contract declares, where it used to state a 99.9% availability for a contract that declared none. When the written document does not conform, the file is still written, one `✗` line on stderr names the first error, and the command exits 1; a CI step that runs it now fails on such a document. Read a consumer of these files against the new shapes before you upgrade. See [Does the document conform?](./cli/generate.md#does-the-document-conform). `fluid export-opds` and `fluid odps export` write the same document and still exit 0 for one that does not conform.
- **Regenerate the `opds/` artifacts that 0.49.0 wrote.** ([forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297)) `fluid validate-artifacts` and `fluid odps validate --spec odps-4.1` now check them against the official schema with format checks (`uri`, `email`, `date`), so the old documents fail (`product.dataAccess ... is not of type 'object'`).
- **Keep credentials out of contracts and point to them with `secretRef` or an environment placeholder.** ([forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297)) The export keeps credentials out of every string it writes, but it cannot tell that a value is a secret when it is written as a plain value under a key that does not name one (for example `note: hunter2`).
- **The redaction layers mask more.** ([forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297)) An environment variable whose name ends in `MYSQL_PWD` or `DB_PWD` is registered as a secret like `*_PASSWORD`, so a value with commas, brackets or spaces is masked whole; `PWD`, `OLDPWD` and other names that hold a directory are not. A plain-text `Authorization: Basic <credential>` header is masked after the word `Basic`, for a credential of four characters or more. An Azure `AccountKey=` and `SharedAccessKey=`, a signed URL's `sig=` and a Telegram bot token written with its `bot` prefix are masked, and a value after a password or secret key is masked to the end of its token.

### Known issues

- **`fluid generate standard --format odps-v4.1`, `fluid export-opds` and `fluid odps export` exit 1 on the four single-file contracts in `examples/0.7.1`** (`ai-restricted-data.yaml`, `backward-compatible.yaml`, `eu-customer-data-gdpr.yaml` and `provider-actions-workflow.yaml`). ([forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297)) They write no document and report `AttributeError: 'str' object has no attribute 'get'` for the contract. The contract in `examples/0.7.1/bitcoin-multifile` exports.

### What changed

- **The Open Data Product Specification v4.1 export follows the specification.** See [Does the document conform?](./cli/generate.md#does-the-document-conform) and [`fluid odps`](./cli/odps.md).

## Changes in 0.50.0

`0.50.0` binds each access grant to the exposes its `resources` name, on GCP (`fluid generate iac`, `fluid plan`, `fluid apply` and `fluid validate`) and in `fluid policy compile`, and stops a shared pool bucket's IAM condition at a path boundary. It reports an `anomaly_detection` rule that names a `window` as not executed, keeps a composition index cache for `fluid validate`, and no longer revokes an OWNER entry of a BigQuery dataset on the second apply. Breaking: a GCP grant that cannot be placed stops `fluid validate`, `fluid plan` and `fluid apply`, and an `error` or `critical` `anomaly_detection` rule that names a `window` fails `fluid test` and `fluid validate --strict`.

### Upgrade notes

- **An `error` or `critical` `anomaly_detection` rule that names a `window` now fails `fluid test` and `fluid validate --strict`, and so `fluid ship`.** ([forge-cli #1291](https://github.com/Agenticstiger/forge-cli/pull/1291)) It used to pass without being checked, since forge-cli keeps no record of earlier loads to judge a load against. Remove `window` to check the row count, or the column, against `threshold` and `operator` alone. With a `warn` or `info` severity the native engine reports the rule as not executed without stopping the run; `fluid test --engine soda` exits 1 for it whatever its severity, as it does for any rule it cannot map, and so does `dbt test` on the test `fluid_anomaly_detection_window_<rule id>`. See [A rule that names a window](./cli/test.md#a-rule-that-names-a-window).
- **`fluid policy compile` lists a grant scoped by `resources` only on the exposes it names.** ([forge-cli #1293](https://github.com/Agenticstiger/forge-cli/pull/1293)) A grant scoped by any other JSONPath compiles to nothing, with a warning that names the resource: name each expose by id, or drop `resources` to grant it on every expose. See [Scoping a grant to exposes](./cli/policy-compile.md#scoping-a-grant-to-exposes).
- **A grant whose `resources` is one string now reaches the exposes it names in the gateway, in Lakekeeper and on Databricks.** ([forge-cli #1293](https://github.com/Agenticstiger/forge-cli/pull/1293)) `fluid validate` already refuses a `resources` that is not a list of strings, so a contract that validates is unaffected; write `resources` as a list. A `resources` value that is neither a string nor a list of strings (a blank string, an empty mapping, `false` or `0`) names no expose: the Databricks emitter refuses the grant, Lakekeeper grants nothing, and the gateway applies the row filters. A Managed Flink build still refuses any `resources` that is not a list of strings.
- **The first `fluid apply` after upgrading plans the removal of GCP IAM members that a scoped grant's `resources` do not name.** ([forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296)) The plan lists them as destroys, and the data-loss gate does not count a member's removal. A dataset member that gives way to table members is a separate resource in the same apply, so the principal's access can lapse briefly while it runs. Run `fluid plan` first.
- **On a contract with a BigQuery, bucket or Iceberg expose on GCP, a grant that cannot be placed stops `fluid validate`, `fluid plan` and `fluid apply`.** ([forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296)) That is a grant whose `resources` the emitter cannot read, that names an `exposeId` the contract does not have, that names only some of the exposes sharing a bucket, that names a path in a shared pool that overlaps the path of an expose it does not name, that holds a control character in a shared pool path, or that would be written on a table that several exposes share. Name each expose by id (`$.exposes[?(@.exposeId=='<id>')]`), name every expose that shares the bucket or the table, give the exposes in a pool paths that do not overlap, give each expose its own table, or drop `resources`. The refusal kinds are in [Scoping a grant to an expose](./providers/gcp.md#scoping-a-grant-to-an-expose).
- **The IAM members of a shared pool bucket are replaced by the next `fluid apply`.** ([forge-cli #1298](https://github.com/Agenticstiger/forge-cli/pull/1298)) Each now carries a condition that stops at a path boundary, with its own title (`fluid-pool-path`), and a key that includes its path, so the plan lists the old member as a destroy and the new one as a create. The two are separate bindings, so removing the old member leaves the new one in place. The data-loss gate does not count a member's removal, and a principal's access can lapse briefly while the apply runs. Run `fluid plan` first.
- **A grant that names a BigQuery view (a binding that declares `format: bigquery_view`) and not every expose of its dataset is written on the view alone.** ([forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296)) BigQuery also checks the grantee's access to the tables the view reads, so `fluid validate` warns, which stops `--strict` and `fluid ship`, and the grant should name those tables too. The schemas through 0.7.7 do not list `bigquery_view` as a binding format, so a contract that declares it also fails the schema check.
- **A column restriction whose only readers are grants scoped to other exposes is refused (`column-restriction-no-readers`), and a table's all-rows policy that loses its last grantee because of a scope is removed.** ([forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296)) The data-loss gate counts that removal: read the plan before passing `--allow-data-loss`, which also allows a table replacement in the same plan.
- **A dataset that forge-cli 0.16.6 or earlier wrote, and whose every grant is gone, no longer stops the apply.** ([forge-cli #1299](https://github.com/Agenticstiger/forge-cli/pull/1299)) It used to refuse with `opentofu_dataset_access_unreconciled` and ask you to revoke the entries by hand. The apply now revokes the reader and writer entries and keeps every OWNER entry, since BigQuery needs an owner on the dataset. The notice names the owner entries it kept: remove one by hand if it should go.
- **A dataset adopted from outside forge-cli, whose access list holds no special group, is read as an old list.** ([forge-cli #1299](https://github.com/Agenticstiger/forge-cli/pull/1299)) Its user, group and domain entries that no grant of the contract names are revoked by the second apply, the owner entries aside. Add them to `accessPolicy` first.

### Known issues

- **A cache write that is killed leaves a temporary file that blocks the cache of a later run with the same process id.** ([forge-cli #1292](https://github.com/Agenticstiger/forge-cli/pull/1292)) `fluid validate` then runs without the composition cache, as it did before 0.50.0, until the file is removed from `~/.fluid/cache/composition-index`. It needs a process killed during the few milliseconds of a write, and a home that outlives it, such as a container that always runs as process 1 with a mounted `~/.fluid`.
- **`fluid policy compile` exits 0 and writes an empty `bindings.json` when every grant's scope is one it cannot read.** ([forge-cli #1293](https://github.com/Agenticstiger/forge-cli/pull/1293)) It warns on the console. `fluid validate --strict` flags an unreadable scope only for a GCP expose or a Kafka topic.
- **The GCP emitter writes every expose of a contract whose binding names a resolvable GCP format, whatever its platform.** ([forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296)) An Iceberg expose on AWS in a contract that also has GCP exposes is written as a Cloud Storage bucket, and a scoped grant that names it is refused with a message about a bucket.
- **A GCP dataset adopted from outside forge-cli, or one whose project groups were removed by hand, is read as an old access list.** ([forge-cli #1299](https://github.com/Agenticstiger/forge-cli/pull/1299)) See the upgrade note on the second apply.

### What changed

- **A GCP grant is bound to the exposes its `resources` name.** See [Scoping a grant to an expose](./providers/gcp.md#scoping-a-grant-to-an-expose) and [Governance parity](./concepts/governance-parity.md).
- **`fluid policy compile` compiles a grant onto the exposes it names, for every provider.** See [Scoping a grant to exposes](./cli/policy-compile.md#scoping-a-grant-to-exposes).
- **An `anomaly_detection` rule that names a `window` is reported as not executed.** See [A rule that names a window](./cli/test.md#a-rule-that-names-a-window).
- **`fluid validate` keeps a composition index cache.** ([forge-cli #1292](https://github.com/Agenticstiger/forge-cli/pull/1292)) See [The composition index cache](./cli/validate.md#the-composition-index-cache).

## Changes in 0.49.0

`0.49.0` adds Kafka topics (`fluid apply --provider kafka`), the `producer: {kind: external}` marker for a stream something else writes, `DATE(x)` in FLUID SQL/1, `type: condition` rules, a task runner (an image, or a sealed release) for a scheduled build, `fluid apply RELEASE_DIR`, and a local Iceberg publish for runner builds. Breaking: a masking `saltEnv` or `keyEnv` must name a `FLUID_PII_` variable and a project `.env` cannot set one, `preLand` on a build whose engine runs no hook is refused, and `fluid validate --strict` fails a read grant that covers a Kafka topic. `fluid test` and `fluid contract-validation` judge a local file in UTC.

### Upgrade notes

- **A masking rule's `saltEnv` or `keyEnv` must name a `FLUID_PII_` variable, and a project `.env` cannot set one.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) The name must match `^FLUID_PII_[A-Z0-9_]{1,118}$`, so `FLUID_PII_MEMBERS_SALT` is valid and `MEMBERS_SALT` is refused by the 0.7.7 schema, `fluid validate` and the build (contracts on 0.7.6 and earlier are held to the same rule by the build, `fluid validate`, `fluid verify`'s masking check, a local `fluid plan` and `fluid apply`, and `fluid mask`). Rename the variable in the contract and in the environment that runs the build; the name is not part of the derivation, so the output stays the same, but the contract digest changes, so make a saved plan again with `fluid plan`. The three defaults (`FLUID_PII_HASH_SECRET`, `FLUID_PII_TOKENIZATION_KEY`, `FLUID_PII_ENCRYPTION_SECRET_KEY`) still work, and so does any other `FLUID_PII_*` name. Export the keys in the shell or CI environment (or the file named by `FLUID_SECRETS_FILE`): `fluid apply`, `fluid verify` and `fluid publish` skip a `FLUID_PII_*` value in a project `.env` with the one-time warning, which includes the key of the `tokenize_pii` pre-land hook (kept only in a project `.env`, the build that names the hook fails before it runs with exit `1`, until the key is exported). A contract's `{{ env.NAME }}` no longer renders a `FLUID_PII_*` or `FLUID_DISTORTION_*` variable. An unset, empty, too short or malformed salt or key now gets one refusal text that says what the strategy needs and not which condition failed. See [Masking](./concepts/governance-policy.md#masking-policy-privacy-masking) and [What a project's `.env` may set](./advanced/project-dotenv-trust.md).
- **`fluid validate --strict` fails a contract with a read grant that covers a Kafka topic.** ([forge-cli #1285](https://github.com/Agenticstiger/forge-cli/pull/1285)) A grant covers the exposes its `resources` name, or every expose when it names none, so a grant scoped to a table does not warn. A grant whose `resources` name no expose, such as `$.datasets[0]`, may cover the topic and fails too. Nothing applies a grant on a topic (`fluid policy-compile` has no Kafka binding), so the grant read as declared while the broker decided. Scope the grant to the exposes forge-cli can apply it to, naming each by id (`$.exposes[?(@.exposeId=='<id>')]`), or remove it, and manage the topic's access in the broker. See [Kafka](./providers/kafka.md#what-fluid-validate-says).
- **An image that a contract or overlay names for a scheduled task needs an entry in `FLUID_SCHEDULE_IMAGE_ALLOWLIST`, or must be given with `--task-image`.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) Without one, `fluid generate schedule` and `fluid generate artifacts --emit schedule` exit `2` with `generate_schedule_task_image_not_allowed`. An entry without a registry host (`acme/tool`) names `docker.io/acme/tool`; a private registry needs a dot, a port or the name `localhost`. A project `.env` cannot set the variable. This only affects a contract that uses the new `builds[].execution.orchestration.airflow.taskRunner` block. See [Naming the runner in the contract](./advanced/airflow.md#naming-the-runner-in-the-contract).
- **A local Iceberg expose written by a DuckDB acquisition, dbt or script build must name a `binding.location.path` ending in `.parquet` or `.pq`, and a dlt, Airbyte or Meltano build that writes one is refused.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) These builds are now published into the catalogue by `fluid apply --mode amend-and-build`, where through 0.48.0 they landed the file and left the table unwritten behind a green run. See [Builds that land a file through a runner](./providers/local.md#builds-that-land-a-file-through-a-runner).
- **A release's dbt project code runs unsandboxed when you apply it with `fluid apply RELEASE_DIR`; inline SQL is sandboxed.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) Apply releases only from a source you trust: `fluid runs verify-release` proves that a release is self-consistent, not who made it. See [Applying from a sealed release](./cli/apply.md#applying-from-a-sealed-release).
- **Condition rules on Snowflake and AWS report "not executed", and a build that parses dq rules with generated models needs the 0.7.7 models before contracts use `type: condition`.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) `fluid test --engine soda` lists them as not executed too. See [Condition rules](./cli/test.md#condition-rules).
- **A semantic version in a 0.7.7 contract is at most 256 characters.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) A longer one, which no tool produces, is refused where it was accepted. *(since 0.57.0 it is accepted again, with a warning.)*
- **`fluid test` compares a declared decimal and string length with what each side states.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) A contract that declares a decimal over a CSV or JSON file, or a string length, now passes where it exited `1`, and prints info notes that the precision, scale or length is not enforced. A BigQuery `NUMERIC` column with no precision, against a declared `decimal(p,s)`, is a warning, so `--strict` fails on it until the column or the contract states the same precision. See [How the declared column types are compared](./cli/test.md#how-the-declared-column-types-are-compared).
- **`fluid apply`, `fluid plan`, `fluid diff` and `fluid verify` accept `--provider kafka` and `--provider confluent`.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) Through 0.48.0 the name was checked against the provider registry only, so the second pass that creates a contract's topics was refused as an unknown provider.
- **`platform: kafka` with `format: kafka_topic` is provisioned through OpenTofu.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) See [Kafka](./providers/kafka.md).
- **An expose can say that its records are written outside forge-cli: `producer: {kind: external}`.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) See [Streams written outside forge-cli](./concepts/builds-exposes-bindings.md#streams-written-outside-forge-cli-producer).
- **FLUID SQL/1 reads `DATE(x)`.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) See [Dates](./concepts/data-rules.md#dates).
- **A dq rule of `type: condition` judges a share of rows against a `check`, over a group if needed.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) See [Condition rules](./cli/test.md#condition-rules).
- **A scheduled task can run in an image the contract names, and can apply a sealed release.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) See [Airflow](./advanced/airflow.md#naming-the-runner-in-the-contract).
- **`fluid apply RELEASE_DIR --env ENV` applies from a sealed release.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) See [`fluid apply`](./cli/apply.md#applying-from-a-sealed-release).
- **`fluid init --quickstart` passes `fluid test` as generated.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) The customer 360 template's two pattern rules now declare their patterns.
- **A build on an engine that runs no pre-land hook may no longer name one.** ([forge-cli #1281](https://github.com/Agenticstiger/forge-cli/pull/1281)) Only an acquisition build on the `duckdb` engine starts the hooks of `properties.preLand`; on every other build the names were ignored, so a contract that asked for `dlp_scan` there landed its rows with no scan. `fluid validate`, `fluid plan` and `fluid apply` now refuse it, naming the build, the hooks and the runner (`contract_pre_land_hooks_unsupported` in `fluid validate --format json`). Run the build on the `duckdb` engine, or remove `preLand` from it. See [A pre-land hook cannot start, or no hook runs](./advanced/production-troubleshooting.md#a-pre-land-hook-cannot-start-or-no-hook-runs).
- **A build whose named pre-land hook cannot start now fails before anything lands.** ([forge-cli #1281](https://github.com/Agenticstiger/forge-cli/pull/1281)) The error names the hook and the reason; before, the hook was skipped and the build landed with exit `0` and no PII scan. The key of the `tokenize_pii` hook (`FLUID_PII_TOKENIZATION_KEY`) kept only in a project `.env` is one cause: export it in the shell or CI environment. A hook that fails over the landed sample of a stream is a warning, and the run record's `facets.pii_scan_failures` lists it, so a scan that did not run no longer looks like a scan that found nothing.
- **A project `.env` cannot set the Kafka provider's broker variables.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_ENABLE_TLS`, `KAFKA_SASL_MECHANISM`, `KAFKA_SKIP_VERIFY`, `KAFKA_CA_CERT` and `KAFKA_CLIENT_CERT` set there are ignored with a warning that names the file. Set them in the shell or CI environment. See [What a project's `.env` may set](./advanced/project-dotenv-trust.md).
- **A scheduled release task applies with `--mode amend-and-build`, so seal the release with `fluid ship --apply-mode amend-and-build`.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279)) A release sealed with the default mode (`amend`) is refused when the task runs, with `apply_plan_mode_mismatch`. See [Applying a sealed release in the task](./advanced/airflow.md#applying-a-sealed-release-in-the-task).
- **A Kafka topic's record-deleting changes need `--allow-data-loss`, and a saved plan is bound to its brokers.** ([forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286)) A lowered or removed `retention.ms`, `retention.bytes` or `delete.retention.ms`, and a `cleanup.policy` that gains `compact` or `delete`, are held by the gate as a removed topic is; applying a saved plan with another `KAFKA_BOOTSTRAP_SERVERS`, or none it can read, is refused. A topic that names no `replicationFactor`, or `-1`, takes the broker's default when it is created. See [Kafka](./providers/kafka.md#commands).
- **`fluid test` and `fluid contract-validation` over a local file judge time in UTC, whatever the machine's zone is.** ([forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286)) A timestamp without a zone is read as UTC, so data written in the machine's own local time with no zone now ages by that zone's offset: write it with its zone. `DATE(x)`, `CURRENT_DATE`, the hour, `date_trunc` and `strftime` are taken in UTC too, so a rule such as `order_date <= CURRENT_DATE` can read differently for the hours of a day in which the machine's date is not the UTC date. Nothing changes on a machine in UTC. The schema cache also keys a local file by the file it resolves to, so a rewritten file, or another project's file of the same relative name, is read again. See [`fluid test`](./cli/test.md#quality-rules-the-native-engine-runs).
- **A `uniqueness` rule over an empty table, or over a key that no row completes, passes as "not measured" where it failed with `0.00%`.** ([forge-cli #1278](https://github.com/Agenticstiger/forge-cli/pull/1278)) A check that relied on that failure to catch missing data needs a `completeness` rule on the key's columns, or an `anomaly_detection` rule with `selector: "*"` for the row count. See [`fluid test`](./cli/test.md#quality-rules-the-native-engine-runs).
- **A contract that uses `DATE(x)` validates here and is refused by the simulator until a simulator release takes the 1.4.0 conformance vectors.** ([forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))

### Known issues

- **`fluid verify --strict` passes a `scale`, `shift` or `permute` rule only where a run record that this machine wrote vouches for the file.** A missing record, one that another machine or an earlier release wrote, a file changed after landing, an unmasked copy, an append run's record and a table that is not a local file still fail `--strict` and `--fail-on-warning`. For the cases that fail, `--warn-only` on a direct call or `VERIFY_STRICT=false` in a pipeline get past the gate; each also relaxes drift and freshness. See [`fluid verify`](./cli/verify.md).
- **A withheld history of a foreign key still tells that a row is null or outside the published keys.** One bit, which the profile's per-key counts no longer give. A later release removes it.
- **A private release counts a foreign key per key only where a history follows it.**
- **The complements of a grouped statistic follow the complement rule, not an interval audit of the whole table.**
- **An owner alert in the workspace trash is dropped from the state only where forge can read it.** Without `databricks-sdk`, or when the read fails, `fluid apply` and `fluid plan --tofu` leave the alert in the state with a note, and `fluid apply` then fails with `failed to delete alert_v2` (`Alert <id> is already trashed`). Install `databricks-sdk` and run again, or delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true`, then run `fluid apply`.
- **On a case-insensitive disk, two environment names that differ only in case share one local OpenTofu state.** `--env Dev` and `--env dev` name one folder under `.fluid/iac/` on macOS and Windows; S3 and GCS state keys keep them apart. Give environments names that differ in more than case.
- **`fluxsim init` of flux-sim-engine 0.16.0 refuses a 0.7.7 contract with fields its bundled schema does not have.** A consumer that states `audience` or `clearance`, a `scale`, `shift` or `permute` masking rule, `contributorKey` or `sensitiveSums`, and what this release adds to 0.7.7 (the `producer` marker, `type: condition` rules, `binding.properties.topic`, `taskRunner` and `DATE(x)`), fails its schema.
- **The object-store allow list is not read by every route.** `FLUID_OBJECT_STORE_ALLOWLIST` is read by the DuckDB landing, the embedded-SQL build and `fluid verify`. Spark, dbt, Kafka Connect, the local Iceberg publish, the Athena verify route and OpenTofu cloud applies do not read it yet.
- **`fluid ship` cannot take a `--task-*` flag for the schedule it writes.** Run `fluid generate schedule` with the flags as a separate step. See [Airflow](./advanced/airflow.md#running-each-build-in-a-container-or-a-pod).
- **A pod task has no working-directory setting.** The pod starts in the image's `WORKDIR`, which must be the project folder (`--task-project-dir`, default `/workspace`).
- **A managed Flink session job that ended on its own is started again without restored state,** unless a run record that this machine wrote still names an upgrade savepoint. Look at why the job ended before you apply again.
- **A grant that covers a managed Flink output is refused, and so is a `policy`.** Scope the grant to the batch exposes, or grant through a catalog that has a grant API with `fluid policy apply`.
- **On Windows, the folder that holds the key for run records, and the folders that `fluid apply RELEASE_DIR` unpacks into, are not checked for who owns or can write to them.** Keep the `trust` folder under `~/.fluid` and the working folder closed to other local accounts through their access lists.

### What changed

- **Kafka topics are provisioned with `--provider kafka`.** See [Kafka](./providers/kafka.md).
- **`exposes[].producer` says a stream is written outside forge-cli.** See [Streams written outside forge-cli](./concepts/builds-exposes-bindings.md#streams-written-outside-forge-cli-producer).
- **`type: condition` rules, `DATE(x)` and the `fluid test` type comparison.** See [`fluid test`](./cli/test.md#condition-rules) and [Dates](./concepts/data-rules.md#dates).
- **A scheduled build can name its runner, and apply from a sealed release.** See [Airflow](./advanced/airflow.md#naming-the-runner-in-the-contract) and [`fluid apply`](./cli/apply.md#applying-from-a-sealed-release).
- **A runner build's local Iceberg expose is published.** See [Builds that land a file through a runner](./providers/local.md#builds-that-land-a-file-through-a-runner).

## Older releases

Upgrading from before `0.15.0`? Start with the
[`0.15.0` checklist](./RELEASE_NOTES_0.15.0.md#upgrade-checklist), then continue from
[From 0.15.x to 0.16](#from-0-15-x-to-0-16). Step 11 there, about federation digests, now
warns instead of failing the apply.
