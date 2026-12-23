# OpenMetadata Catalog

`v0.8.3` ships an **OpenMetadata** publish-side registrar: `fluid publish` can register a contract in an [OpenMetadata](https://open-metadata.org/) server, so the catalog shows the data product alongside the underlying tables.

> **Recommended for:** teams running OpenMetadata as their data discovery / governance catalog.

::: tip Publish-side only on this page
There is no source-side OpenMetadata read adapter in `0.53.0`: `fluid forge data-model from-source` does not include OpenMetadata in its seven catalogs.
:::

::: warning Publishing to OpenMetadata 2.1.x fails in 0.53.0
The first table request is refused (HTTP 400): it names no database schema, carries a fully qualified name and writes custom properties the server does not know. A `--dry-run` lists the requests and still reports success.
:::

## Opt in

Name the target on the command line:

```bash
fluid publish contract.fluid.yaml --target openmetadata
```

An acquisition build can also list it, so that any `fluid publish` run with a `--target` registers it:

```yaml
# contract.fluid.yaml (fragment: other build fields omitted)
builds:
  - id: ingest_orders
    pattern: acquisition
    outputs: [orders]
    properties:
      catalog:
        register: [openmetadata]
```

`fluid apply` does not register anything.

## Environment variables

| Variable | Purpose |
|---|---|
| `FLUID_CATALOG_OPENMETADATA_URL` | OpenMetadata server URL without `/api` (e.g. `https://openmetadata.corp.example.com`). The registrar adds `/api/v1/...` itself. Falls back to `OPENMETADATA_SERVER_URL`, then `OPENMETADATA_HOST`. |
| `FLUID_CATALOG_OPENMETADATA_TOKEN` | OpenMetadata bearer token. Falls back to `OPENMETADATA_JWT_TOKEN`. |

For a build's `register` list, when `FLUID_CATALOG_OPENMETADATA_URL` is set, the token is read from `FLUID_CATALOG_OPENMETADATA_TOKEN` only.

The publish-side path uses the canonical SSRF-guarded HTTP client. See [network safety](/forge_docs/advanced/network-safety.html).

## What gets emitted

| Contract field | OpenMetadata entity |
|---|---|
| Output ports | `Table` per port (REST `PUT /api/v1/tables`) |
| Per-port schema | `Column` entries on the matching table |
| `metadata.layer` / `metadata.productType` | `extension.fluid_layer` and `extension.fluid_product_type` on the table |
| `domain` (the contract's root field) | `extension.fluid_domain` only. No `Domain` entity is created. |
| Tags / classifications | `tagFQN` references: root `tags` on the table, and on columns only the classifications of a build's run record (its `register` list). The registrar does not create tags, so they must already exist in OpenMetadata. |
| Per-port contract (ODCS) | `extension.odcs_contract`, and `PUT /api/v1/dataContracts/odcs/yaml` |

The writes are create-or-update requests, so re-publishing updates the same tables. The Data Contract request is not fatal: on a server without that route (before OpenMetadata 1.10) you get a warning and the table is still published.

## Verify a publish locally

```bash
export FLUID_CATALOG_OPENMETADATA_URL=https://openmetadata.local:8585
export FLUID_CATALOG_OPENMETADATA_TOKEN=$(cat ~/.openmetadata-pat)
fluid publish contract.fluid.yaml --target openmetadata
```

For a build that lists `openmetadata` in `register`, the output also has one line per output:

```text
  ✅ acquisition publish <product-id>/<output> → openmetadata
```

A failed registration from `register` does not change the exit code. A failed `--target` publish does.

## See also

- [Catalog overview](./overview.md): the unified publish-side flow
- [DataHub publish](./datahub.md#publishing-to-datahub): the parallel registrar for DataHub
- [DMM publish](./datamesh-manager.md#publishing-to-data-mesh-manager): the parallel registrar for Data Mesh Manager
- [OpenMetadata upstream docs](https://docs.open-metadata.org/): for installing / configuring OpenMetadata itself
