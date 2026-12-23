# Data Mesh Manager Catalog

Source-side catalog adapter for **Data Mesh Manager** (the SaaS data
product registry). Reads data products, their names, descriptions,
owners, domains and the columns of the first output port via the DMM
REST API.

`from-source` does not use lineage, glossaries, tags, certifications,
product status or the data contract.

> **Recommended for:** organisations using Data Mesh Manager as
> their data-product registry. The contract can be published back to
> DMM with the [`fluid datamesh-manager`](../datamesh-manager.md)
> command.

## Install

**Already in core deps**: no optional extra needed. The adapter
uses `httpx` (already installed) over plain HTTPS to the DMM REST
API. No new SDK.

```bash
pip install data-product-forge   # default install is enough
```

## API key & permissions

The adapter is **read-only**. Create an API key in the DMM UI
(Settings → API Keys) that can read data products and data contracts,
and copy it (one-time display).

## Authentication methods

Single auth method: API key sent as a Bearer token. No OAuth
needed.

| Method | Setup |
|---|---|
| **`api_key`** ★ | API key from the DMM UI; sent as `Authorization: Bearer <key>` on every request. |

## Setup

```bash
fluid ai setup --source datamesh_manager --name dmm-prod
# Auth methods for datamesh_manager:
#   1. API Token (Bearer) ★
# Pick an auth method [1-1, default=1]:
# DMM API server (e.g. https://api.datamesh-manager.com)
# DMM API token:
```

Or env vars:

```bash
export DMM_API_URL=https://api.datamesh-manager.com
export DMM_API_KEY=dmm-...
```

`DATAMESH_MANAGER_SERVER` and `DATAMESH_MANAGER_API_KEY` also work.
Both a server and a key are needed.

## End-to-end demo

```bash
fluid ai setup --source datamesh_manager --name dmm-prod

# Forge from all data products in a domain.
fluid forge data-model from-source \
  --source datamesh_manager \
  --credential-id dmm-prod \
  --database commerce \
  --technique dimensional \
  -o commerce.fluid.yaml
```

The DMM `database` parameter maps to the DMM `domain` query
parameter.

```bash
# Or scope to specific data products by name.
fluid forge data-model from-source \
  --source datamesh_manager \
  --credential-id dmm-prod \
  --tables customer-orders product-catalog \
  -o orders.fluid.yaml
```

`--tables` matches the product `name` (the `id` when a product has no
name).

A product whose `tags` are a list makes the command fail with a `ValueError` in 0.53.0.

## What lands where

::: warning A domain stops the forge in 0.53.0
A data product's `domain` is written to `metadata.domain`, which the contract schema refuses. The run fails validation and writes no contract.
:::

| DMM source | Forge output |
|---|---|
| Data product `name` / `description` | `OSIDataset` name / description |
| First output port schema | `OSIDataset.fields[]` |
| Data product `owner` | `metadata.owner.team` |
| Data product `domain` | `metadata.domain` (see the warning above) |
| Status, data contract, lineage, certifications | Not used |

The exposed table's binding is the local parquet default.

## Per-call HTTP lifecycle

The DMM adapter opens an `httpx.Client` per request and closes it
after the response. This means **no MCP-server-spanning connection
state** when the adapter runs inside a long-lived MCP server
(`fluid mcp serve`).

## Common errors

### `CatalogPermissionError: Catalog denied a metadata read on ...`
API key invalid, expired, or without read access (401 / 403). Generate
a new key in the DMM UI.

### `CatalogConnectionError: Catalog object not found: ...`
A 404 means **resource not found**, not "auth issue": verify the URL
and product ID.

### `CatalogConnectionError: Catalog metadata read failed for ...`
Check the server URL is reachable and that no proxy blocks the DMM
domain. A trailing slash on the URL is removed for you.

## Publishing to Data Mesh Manager

The page above covers the **source-side** read adapter (`fluid forge data-model from-source --source datamesh_manager`). DMM is **bidirectional**: `fluid publish` pushes contracts back to DMM, closing the loop.

### Opt in

```bash
fluid publish contract.fluid.yaml --target datamesh_manager
```

An acquisition build can also list it, and `fluid publish` with any `--target` then registers it (`fluid apply` does not):

```yaml
# contract.fluid.yaml (fragment: other build fields omitted)
builds:
  - id: ingest_orders
    pattern: acquisition
    outputs: [orders]
    properties:
      catalog:
        register: [datamesh_manager]
```

### Environment variables

| Variable | Purpose |
|---|---|
| `FLUID_CATALOG_DMM_URL` | DMM REST endpoint. Default `https://api.datamesh-manager.com`. Falls back to legacy `DMM_API_URL`. |
| `FLUID_CATALOG_DMM_TOKEN` | DMM API key. Falls back to legacy `DMM_API_KEY`. |

Both legacy names (`DMM_API_URL` / `DMM_API_KEY`) are still honoured. With the target spelled `datamesh-manager`, `dmm` or `entropy-data`, the legacy names are read first.

### What gets emitted (Phase 1)

| Contract field | DMM entity |
|---|---|
| Data product | `PUT /api/dataproducts/{id}` in ODPS |
| Output port contracts | `PUT /api/datacontracts/{product_id}.{expose_id}` in ODCS, per asset (a contract that pins its own id uses that id) |
| Source system per build | `SourceSystem` upsert with proper lineage links (Phase 1) |
| Per-port `contractId` reference | Resolved via the ODPS → ODCS resolver so DMM sees the canonical contract identifier |

Phase 1 of the DMM flow emits the `SourceSystem` lineage links rather than the prior flat-dataset-list shape: `properties.source` on each build drives the upserts.

### Verify a publish locally

```bash
export FLUID_CATALOG_DMM_URL=https://api.datamesh-manager.com
export FLUID_CATALOG_DMM_TOKEN=dmm-...
fluid publish contract.fluid.yaml --target datamesh_manager
```

For a build that lists `datamesh_manager` in `register`, the output also has one line per output:

```text
  ✅ acquisition publish <product-id>/<output> → datamesh_manager
```

## See also

- [Catalog overview](./overview.md): the unified publish-side flow
- [Catalog index](README.md): source-side catalog reading
- [`fluid datamesh-manager` page](../datamesh-manager.md): for the
  full publish workflow (`fluid datamesh-manager publish --with-contract`).
