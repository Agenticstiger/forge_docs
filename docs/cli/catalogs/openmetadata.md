# OpenMetadata Catalog

`v0.8.3` ships an **OpenMetadata** publish-side registrar: `fluid publish` can register a contract in an [OpenMetadata](https://open-metadata.org/) server, so the catalog shows the data product alongside the underlying tables.

> **Recommended for:** teams running OpenMetadata as their data discovery / governance catalog.

::: tip Publish-side only on this page
There is no source-side OpenMetadata read adapter in `0.53.0`: `fluid forge data-model from-source` does not include OpenMetadata in its seven catalogs.
:::

*(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* A publish sends a table that OpenMetadata accepts. Earlier releases were refused on the first request. The requests are checked against OpenMetadata's published schema (2.1.2), not against a live server.

::: warning Name the database schema
A publish and a `--dry-run` need `FLUID_CATALOG_OPENMETADATA_DATABASE_SCHEMA` (or `catalogs.openmetadata.database_schema`): the fully qualified name `service.database.schema`. It must exist in OpenMetadata. Without all three names they fail and send nothing. A project `.env` file cannot set it.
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
| `FLUID_CATALOG_OPENMETADATA_DATABASE_SCHEMA` | Fully qualified database schema, `service.database.schema`. Required. |
| `FLUID_CATALOG_OPENMETADATA_TOKEN` | OpenMetadata bearer token. Falls back to `OPENMETADATA_JWT_TOKEN`. |

For a build's `register` list, when `FLUID_CATALOG_OPENMETADATA_URL` is set, the token is read from `FLUID_CATALOG_OPENMETADATA_TOKEN` only.

The publish-side path uses the canonical SSRF-guarded HTTP client. See [network safety](/forge_docs/advanced/network-safety.html).

## What gets emitted

| Contract field | OpenMetadata entity |
|---|---|
| Output ports | `Table` per port, named as the binding names it (REST `PUT /api/v1/tables`). A topic or a port without columns is left out and named. |
| Per-port schema | `Column` entries on the matching table |
| `metadata.layer` / `metadata.productType` | `extension.fluid_layer` and `extension.fluid_product_type` on the table |
| `domain` (the contract's root field) | `extension.fluid_domain` only. No `Domain` entity is created. |
| Tags / classifications | `tagFQN` references: root `tags` on the table, and on columns only the classifications of a build's run record (its `register` list). The registrar does not create tags, so they must already exist in OpenMetadata. |
| Per-port contract (ODCS) | `extension.odcs_contract`, and `PUT /api/v1/dataContracts/odcs/yaml` |

*(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* A table that is there already is only added to: what its ingestion and stewards wrote stays, a data contract of theirs included, and the publish names where that differs from the contract. A binding that names another schema or database than the setting fails the publish.

The server takes only custom properties that are defined for tables. Define the ones the publish names under Settings > Custom Properties > Tables, all of type string. Properties and tags the server does not have are left out and named. With the property `fluid_product_id` defined, a table that another data product published is refused; `fluid_data_contract` marks the data contract forge registered. The Data Contract request is not fatal: on a server without that route (before OpenMetadata 1.10) you get a warning and the table is still published.

## Verify a publish locally

```bash
export FLUID_CATALOG_OPENMETADATA_URL=https://openmetadata.local:8585
export FLUID_CATALOG_OPENMETADATA_TOKEN=$(cat ~/.openmetadata-pat)
export FLUID_CATALOG_OPENMETADATA_DATABASE_SCHEMA=warehouse.LIBRARY.LENDING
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
