# Providers

Fluid Forge uses one contract format across local and provider-backed execution targets.

> **Why it matters**
> Target a new cloud by editing `binding`, not the rest of the contract.
> Change an expose's `binding` (its `platform`, `format` and `location`) and the same contract compiles for `local` (DuckDB), `aws`, `gcp`, `snowflake` or `databricks`.

## Docs baseline

- CLI release covered by the primary docs: `0.56.0`
- Contract schema: `0.7.6` is the current stable version, and the default since `0.26.0`; `0.7.7` is a preview you opt into with `fluidVersion: "0.7.7"`. The GCP retention, encryption and `binding.principals` fields need `0.7.6`.
- Which `fluidVersion` each scaffolding command writes is listed in [`fluid init`](../cli/init.md#which-fluidversion-each-path-writes).

## Provider overview

`fluid providers` reports `aws`, `databricks`, `gcp`, `local` and `snowflake` *(from 0.27.0; `redshift` and `datamesh_manager` were retired: Redshift applies through `aws`, and Data Mesh Manager is a catalog you publish to with `fluid publish --target datamesh-manager`)*. These have a provider page:

| Provider | Plan / Apply | Scheduling docs stance | Status |
| --- | --- | --- | --- |
| [GCP](./gcp.md) | Yes (OpenTofu) | Prefer `fluid generate schedule` | Production |
| [AWS](./aws.md) | Yes (OpenTofu) | Prefer `fluid generate schedule` | Production |
| [Snowflake](./snowflake.md) | Yes (OpenTofu) | Prefer `fluid generate schedule` | Production |
| [Databricks](./databricks.md) | Yes (OpenTofu) | dbt builds run as Databricks jobs on their own trigger. *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* `--mode amend-and-build` also starts a run and waits for it. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* A build with `engine: lakeflow` runs as a Lakeflow pipeline, and `--mode amend-and-build` starts an update of a triggered one and waits for it | Added in 0.26.0 |
| [Local](./local.md) | Yes (native DuckDB) | Local-first onboarding | Production |
| [Kafka](./kafka.md) | *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Topics and registry subjects, a companion pass (OpenTofu) | Not a scheduler target | Preview, Apache Kafka proven  |

"Production" covers provisioning and builds. Governance differs by cloud: on GCP, `fluid apply` emits dataset grants, column policy tags and, on `0.7.6`, retention and Cloud KMS keys; on Snowflake, `fluid apply` grants the roles of `accessPolicy`, masks the columns of `columnRestrictions` and filters the rows of `rowFilters` since 0.51.0, and since 0.52.0 also grants the `policy.authz` readers and writers and sets a column's `sensitivity`, `labels` and `tags` as column tags. It refuses what nothing applies: `policy.privacy.masking` since 0.51.0, and `policy.privacy.rowLevelPolicy` and `binding.governance` since 0.52.0. Each provider page lists what its module emits.

> **ODCS / ODPS are spec exporters, not providers.** As of `v0.10.0` the open-standards exports (ODCS, ODPS, ODPS-Bitol) are surfaced by [`fluid exporters`](/forge_docs/cli/exporters.html) — they serialize a contract to a spec and do **not** deploy infrastructure, so they no longer appear in the `fluid providers` roster.

::: tip Runtime requirement for cloud apply
Since `v0.10.0`, `fluid apply` against `aws` / `gcp` / `snowflake` auto-compiles the contract to OpenTofu and delegates to the `tofu` binary — install `tofu ≥ 1.6.0` on `PATH`. *(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* Install `tofu ≥ 1.12.0`. `databricks` does the same since `0.26.0`. `local` keeps its native DuckDB apply, no `tofu` needed. See [`fluid generate iac`](/forge_docs/cli/generate-iac.html).
:::

The CLI surface today is asymmetric for the two spec exporters — `fluid odcs` exposes `export` / `import` / `validate` / `info`, while `fluid odps-bitol` exposes only `export` / `validate` / `info`. The unified `fluid odps` command covers both specs and adds an `import` subcommand for Bitol — see [`fluid odps`](../cli/odps.md) and [`fluid odcs`](../cli/odcs.md).

Compatibility note:
`fluid generate-airflow` still exists, but the primary docs path is `fluid generate schedule --scheduler airflow`.

## Quick start by provider

Each snippet assumes the contract's own `binding` names that cloud.
`--provider` disambiguates a contract that spans clouds or declares none — it does
not retarget one, and *since 0.15.0* a `--provider` that contradicts every cloud the
contract declares is rejected before anything is written, on both `fluid apply` and
`fluid generate iac`. To move a product between clouds, edit `binding`: the
[switch-clouds recipe](/forge_docs/recipes/switch-clouds.html) shows the diff, and the
[`sovereignty-platform-swap` example](https://github.com/Agenticstiger/forge-cli/tree/main/examples/sovereignty-platform-swap)
carries the same product for AWS, GCP and Snowflake; strip the `binding:` block from
the three files and the remainder is identical.

### GCP

```bash
pip install "data-product-forge[gcp,local]"
gcloud auth application-default login
fluid apply contract.fluid.yaml --provider gcp --yes
```

The project and region come from each binding's `location.project` and `location.region`; see [GCP](./gcp.md#where-the-resources-go).

### AWS

```bash
aws configure
fluid apply contract.fluid.yaml --provider aws --yes
```

### Snowflake

```bash
export SNOWFLAKE_ACCOUNT=myorg-myaccount
export SNOWFLAKE_USER=your_user
fluid apply contract.fluid.yaml --provider snowflake --yes
```

### Databricks

```bash
pip install "data-product-forge[databricks]"
export DATABRICKS_HOST=https://<workspace>.cloud.databricks.com
export DATABRICKS_TOKEN=<token>
export DATABRICKS_WAREHOUSE_ID=<warehouse-id>
fluid apply contract.fluid.yaml --provider databricks --yes
```

See [Databricks](./databricks.md#credentials) for the credential rules.

### Local

```bash
pip install "data-product-forge[local]"
```

Then follow [the local provider's quick start](./local.md#quick-start).

## Standards and catalogs

Beyond the cloud and local providers, Fluid Forge round-trips contracts against public data-product standards and **publishes** them to catalogs.

The full list of spec-export formats is surfaced by [`fluid exporters`](/forge_docs/cli/exporters.html). Exporters serialize a contract to a **spec** and are **not** cloud providers — for deployment targets see [`fluid providers`](/forge_docs/cli/providers.html).

### Standards exchange — `fluid odps`

The unified `fluid odps` command dispatches both export and import across the ODPS specs via `--spec`. The spec exporters themselves are bidirectional at the exporter layer (`render` + `import_contract` + `validate`).

| Spec | Command | What it is |
| --- | --- | --- |
| ODPS — Bitol 1.0.0 | `fluid odps export … --spec bitol-1.0.0` / `fluid odps import` | Bitol variant — 1 ODPS doc + N sibling ODCS contracts (one per output port). |
| ODPS — v4.1 | `fluid odps export … --spec odps-v4.1` | Open Data Product Initiative single-file variant. Export-only. |
| ODCS | `fluid odcs export` / `fluid odcs import` | Open Data Contract Standard v3.1.0 (Bitol.io). |

Exporter-specific entry points also remain: [`fluid odps-bitol`](/forge_docs/cli/odps-bitol.html) for the Bitol layout. New scripts should prefer `fluid odps` with `--spec`.

### Publishing — catalog registrars

`v0.8.3` consolidated catalog publishing under one registry. Contracts opt in via `properties.catalog.register: [<name>]`; three publish-side registrars are active:

| Catalog | Reference |
| --- | --- |
| DataHub | [`catalog overview`](/forge_docs/cli/catalogs/overview.html) → [DataHub publish](/forge_docs/cli/catalogs/datahub.html#publishing-to-datahub) |
| OpenMetadata | [OpenMetadata publish](/forge_docs/cli/catalogs/openmetadata.html) |
| Data Mesh Manager / Entropy Data | [DMM publish](/forge_docs/cli/catalogs/datamesh-manager.html#publishing-to-data-mesh-manager) |
| FLUID Command Center | [`fluid publish`](/forge_docs/cli/publish.html); since 0.17.0 `fluid apply` also reports each run to the Command Center configured for `fluid publish` (best effort, never changes the exit code; `FLUID_COMMAND_CENTER_ENABLED=false` turns it off) |

::: tip New in `0.15.0`
**DataHub `customProperties` keys lose their dots.** `fluid.layer` → `fluid_layer`,
`fluid.productType` → `fluid_product_type`, `fluid.version` → `fluid_version`, plus a
new `fluid_domain` — the underscore spelling every other emitter already used, so one
property is spelled the same way whichever catalog an analyst is browsing. **A saved
search, dashboard or ingestion rule keyed on the dotted names must be updated.**
DataHub *structured properties* keep their dotted `qualifiedName`; that is a separate
namespace, not an inconsistency.

The same release makes a published contract readable on a default OSS install at all.
The ODCS document was linked rather than inlined, but the link resolves only when
`spec_source_base_url` is configured — unset unless an operator supplies it via
`FLUID_CATALOG_DATAHUB_SPEC_BASE_URL` or the catalog config key — and
`DataContract.rawContract` is absent from the OSS GraphQL schema, so on a stock
install the contract was neither inlined, nor linked, nor readable. Large specs are
now linked when a base URL is set and inlined when it is not, so expect larger entity
payloads with no base URL configured: the dataset aspect carries `odcs_contract`, and
the DataProduct aspect `fluid_contract` and `odps_spec`. See
[DataHub publish](/forge_docs/cli/catalogs/datahub.html#publishing-to-datahub).

OpenMetadata gained the read half of the loop in the same release —
`OpenMetadataRegistrar.fetch_odcs_contract(fqn)` pulls an ODCS contract back out of
the catalog, preferring the verbatim copy fluid published over OpenMetadata's native
ODCS export, whose converter drops `servers` and six other top-level blocks. **No CLI
command calls it yet**: it is a library method, and nothing about `fluid publish`
changes.
:::

The previously-shipped `glue` and `snowflake_horizon` registrars were retired in `v0.8.3` and folded into the IaC layer — catalog metadata for those targets is now emitted as `aws_glue_catalog_table` / `snowflake_table` resources via [`fluid generate iac`](/forge_docs/cli/generate-iac.html). One source of truth, drift-detected by `tofu plan`.

## Notes

- Publishing one contract from two clouds (`--env aws`, then `--env gcp`) updates one Command Center product, keyed by the contract id, so the last publish sets its platform and location. `fluid generate ci --no-publish-stage-default` leaves the publish stage off for a second cloud's pipeline.
- Use the provider pages ([GCP](./gcp.md), [AWS](./aws.md), [Snowflake](./snowflake.md), [Databricks](./databricks.md), [Local](./local.md)) when you need deep target details.
- Use [CLI Reference](/forge_docs/cli/) for command syntax.
- Use [Getting Started](/forge_docs/getting-started/) for the local-first workflow.

---

> Need a hand with a specific provider? [Start a discussion](https://github.com/Agenticstiger/forge-cli/discussions) or [open an issue](https://github.com/Agenticstiger/forge-cli/issues).
