# Publishing to a Catalog — Overview

`v0.8.3` consolidated catalog publishing under one registry. Registration happens in `fluid publish`, never in `fluid apply`. You name a backend with `--target`, or an acquisition build lists it in `properties.catalog.register`. Endpoints and tokens come from the environment or a `catalogs.<name>` config block. This page covers three catalog backends; `fluid-command-center` is a separate `--target`.

> Looking for **source-side** catalog *reading* (forge a contract from existing catalog metadata)? That's a different flow — see the [catalog index](./README.md) for the `fluid forge data-model from-source` adapters (Snowflake, Databricks Unity, BigQuery, Dataplex, AWS Glue, DataHub, Data Mesh Manager).

## Opting a contract in

`register` belongs to an acquisition build, in `builds[].properties.catalog`. A contract has no root `properties` key.

```yaml
# contract.fluid.yaml (fragment: other build fields omitted)
builds:
  - id: ingest_orders
    pattern: acquisition
    outputs: [orders]
    properties:
      catalog:
        register: [datahub, datamesh_manager]
```

```bash
fluid publish contract.fluid.yaml --target datahub
```

`fluid publish` needs at least one `--target`. It publishes the contract to each target, then registers every acquisition build in the catalogs its `register` list names. For each output and catalog it prints:

```text
  ✅ acquisition publish <product-id>/<output> → datahub
```

A failed registration prints `⚠️` with the reason in brackets and does not change the exit code. With `--dry-run` or `--verify-only`, registration is only listed. The `catalog` block accepts only `register` and `documentation`. A contract that only needs a catalog copy, with no acquisition build, uses `--target` alone.

## Active publish-side backends

| Backend | Reference | Notes |
|---|---|---|
| `datahub` | [Publishing to DataHub](./datahub.md#publishing-to-datahub) | DataHub GMS REST + MCP. Emits `DataProduct` + `Domain` + `Datasets` + `DataContract` with full schema, ownership, tags, descriptions. The `fluid.layer` and `fluid.productType` structured properties, and the `fluid_layer`, `fluid_product_type`, `fluid_domain` and `fluid_version` custom properties, surface the medallion classification. |
| `openmetadata` | [Publishing to OpenMetadata](./openmetadata.md) | OpenMetadata REST (Tables, extension fields and Data Contracts). Fails against 2.1.x in 0.53.0, see the page. |
| `datamesh_manager` | [Publishing to Data Mesh Manager](./datamesh-manager.md#publishing-to-data-mesh-manager) | `PUT /api/dataproducts/{id}` in ODPS + `PUT /api/datacontracts/{product_id}.{expose_id}` (or the contract's pinned id) in ODCS per asset. Emits proper `SourceSystem` lineage links (Phase 1 of the DMM flow); per-port `contractId` resolves to a sibling ODCS contract. |

## How dispatch works

The publish stage (`build_runners/_catalog.py`) reads each acquisition build's `properties.catalog.register`, builds the registrar for each entry from env and config, and passes the same `CatalogPublicationPayload` to every backend. Each backend can still refuse it for its own reasons.

## Retired registrars — Glue + Snowflake Horizon

The previously-shipped `glue` and `snowflake_horizon` publish-side registrars were retired in `v0.8.3` (PR #140). The same metadata they used to push at publish time (table descriptions, per-column comments, FLUID classification tags, contract YAML) is now folded into the **IaC layer** and emitted into `aws_glue_catalog_table` and `snowflake_table` resources directly:

- One source of truth (the contract → IaC pipeline owns the catalog metadata along with the table itself).
- Drift detection comes free from `tofu plan`.
- No more out-of-band registrar writes fighting IaC state.

An acquisition build that still lists `glue`, `snowflake_horizon` or `unity` in `properties.catalog.register` gets `No registrar configured for target '<name>'` from `fluid publish`. The migration is:

1. Drop `glue` / `snowflake_horizon` / `unity` from the build's `properties.catalog.register`.
2. Run `fluid apply` against the cloud provider as usual — `aws` / `gcp` / `snowflake` providers auto-route through OpenTofu, which now owns the catalog metadata. See [`fluid generate iac`](../generate-iac.md) for the emit-and-review path.
3. `aws_glue_catalog_table.parameters` and `snowflake_table` comments now carry the same metadata.

## Databricks Unity Catalog

A Databricks Unity Catalog **read** adapter still exists under `fluid_build/copilot/catalog/unity.py` and powers `fluid forge data-model from-source --source unity` (see the [Unity catalog adapter page](./unity.md)). The publish-side Unity registrar was dropped — the OSS Unity Catalog server's strict `v0.4+` table-create validation made round-tripping the canonical payload too fragile for a generic publish path. Databricks-hosted UC remains addressable via the upstream Databricks SDK if needed.

## See also

- [`fluid publish`](../publish.html) — the user-facing publish command
- [Source-side catalog index](./README.md) — forge contracts *from* catalog metadata
- [Network safety](/forge_docs/advanced/network-safety.html) — SSRF posture on catalog HTTP calls
- [`fluid generate iac`](../generate-iac.md) — the IaC layer that absorbed Glue + Snowflake Horizon metadata
