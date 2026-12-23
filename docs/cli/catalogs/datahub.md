# DataHub Catalog

Source-side catalog adapter for **DataHub** (Acryl Data / open-source
DataHub). Reads dataset properties, schema, ownership and tags via the
DataHubGraph client.

`from-source` does not read lineage, business glossary, domains or
business attributes, and it does not carry tags into the contract.

::: warning Dataset names in 0.53.0
Each dataset is named after the last part of its URN, which is the
environment (for example `PROD`), not the table. Models forged from
DataHub have wrong table names, and tables of one name become one, so with more than
one dataset the model is wrong. Forge one table per run with `--tables`, then check
its name in the output and correct it.
:::

> **Recommended for:** teams running their own DataHub instance, or
> Acryl Cloud customers.

## Install

```bash
pip install "data-product-forge[datahub]"
```

Adds `acryl-datahub`. Default install ships without it.

## Privileges to grant

The adapter is **read-only on metadata**. DataHub's permission
model is policy-based:

1. Open the DataHub UI as an admin → Permissions → Policies.
2. Create or assign a policy that lets the user/group view the
   metadata of every dataset you want forge-cli to see
   (**`View Entity Page`**).

The pre-built **`Reader`** role is the simplest fit: assign it to the
`forge-cli` user/group.

## Authentication methods

| Method | When to use | Setup |
|---|---|---|
| **`pat`** ★ | Recommended | Personal Access Token from the DataHub UI (Profile → Generate token). |
| `oauth` | Not recommended in 0.53.0 | The wizard default. Choose `pat` instead. |
| `none` | Self-hosted dev DataHub | No auth, for sandbox instances only. |

★ Pick `pat`. In the wizard it is option 2, not the default.

## Setup

```bash
fluid ai setup --source datahub --name datahub-corp
# Auth methods for datahub:
#   1. OAuth (recommended for production) ★
#   2. Personal Access Token
#   3. No auth (dev / local only)
# Pick an auth method [1-3, default=1]:  choose 2
# DataHub GMS server
# Personal access token:
```

Or env vars:

```bash
export DATAHUB_SERVER=https://datahub.corp.example.com
export DATAHUB_TOKEN=eyJhbGc...     # PAT from the DataHub UI
```

`DATAHUB_GMS_HOST` and `DATAHUB_GMS_TOKEN` also work. When
you sign in with a token, unset `DATAHUB_OAUTH_CLIENT_ID` and
`DATAHUB_OAUTH_CLIENT_SECRET`.

## End-to-end demo

```bash
fluid ai setup --source datahub --name datahub-corp

fluid forge data-model from-source \
  --source datahub \
  --credential-id datahub-corp \
  --database snowflake \
  --schema analytics_db \
  --technique data-vault-2 \
  -o analytics.fluid.yaml
```

For DataHub, `--database` is the **platform** (`snowflake`,
`bigquery`, ...) and `--schema` is the **platform instance**. There is
no `--platform` flag.

`--tables` matches the last dotted part of the dataset name (for
example `orders`). Full URNs match nothing.

## URN normalisation: type the short form

This applies to the `fqn` of the MCP `source_catalog` tool, not to
`from-source`:

| You type | Adapter expands to |
|---|---|
| `urn:li:dataset:(urn:li:dataPlatform:snowflake,db.schema.orders,PROD)` | unchanged (full URN) |
| `snowflake.db.orders` | `urn:li:dataset:(urn:li:dataPlatform:snowflake,db.orders,PROD)` |

With three or more dotted parts, the first is read as the platform. See
`DataHubCatalogAdapter._normalise_urn` for the exact mapping.

## What lands where

| DataHub source | Forge output |
|---|---|
| Dataset description | `OSIDataset.description` |
| Schema column descriptions | `OSIDataset.fields[].description` |
| Ownership | `metadata.owner.team` (the owner URNs, joined with commas) |
| Tags | Not carried into the contract |
| Lineage, glossary terms, domains, business attributes, primary keys | Not read by `from-source` |

The exposed table's binding is the local parquet default, not the
source platform.

## Common errors

### `CatalogConfigError: acryl-datahub is not installed`
Run `pip install "data-product-forge[datahub]"`.

### `CatalogPermissionError: Catalog denied a metadata read on ...`
- Generate a new PAT from the DataHub UI (Profile → Generate token).
- Verify the policy assigned to your user lets you view the datasets
  you want to forge.

### `CatalogConnectionError: Catalog object not found: ...`
Verify the DataHub server URL is reachable and that the platform and
platform instance exist in DataHub.

### `none` auth warning at startup
You picked the `none` auth method. Switch to `pat` for any
non-sandbox deployment.

## Publishing to DataHub

The page above covers the **source-side** read adapter (`fluid forge data-model from-source --source datahub`). `v0.8.3` added a **publish-side** DataHub registrar: `fluid publish` registers a contract with DataHub so that the catalog reflects the data product alongside the underlying datasets.

### Opt in

Use `--target datahub` (see [Publish to DataHub](#publish-to-datahub)). An acquisition build can also list it:

```yaml
# contract.fluid.yaml (fragment: other build fields omitted)
builds:
  - id: ingest_orders
    pattern: acquisition
    outputs: [orders]
    properties:
      catalog:
        register: [datahub]
```

That list is honoured by `fluid publish` with any `--target`, never by `fluid apply`.

### Environment variables

| Variable | Purpose |
|---|---|
| `FLUID_CATALOG_DATAHUB_URL` | DataHub GMS endpoint (e.g. `https://datahub.corp.example.com/api/gms`). Falls back to `DATAHUB_GMS_URL`, `DATAHUB_GMS_HOST`, then `DATAHUB_SERVER`. |
| `FLUID_CATALOG_DATAHUB_TOKEN` | DataHub PAT used for the publish path. Falls back to `DATAHUB_GMS_TOKEN`, then `DATAHUB_TOKEN`. |
| `FLUID_CATALOG_DATAHUB_SPEC_BASE_URL` | Optional base URL for the contract and ODPS spec files. When set, the registrar links to `<base>/<product-id>/contract.fluid.yaml` and `spec.odps.yaml` instead of inlining them. See [What gets emitted](#what-gets-emitted). |

For a build's `register` list, when `FLUID_CATALOG_DATAHUB_URL` or `DATAHUB_GMS_URL` is set, `DATAHUB_TOKEN` and `FLUID_CATALOG_DATAHUB_SPEC_BASE_URL` are not read. They apply to `--target datahub`.

With no endpoint set, the registrar is not configured: it does not fall back to a default host.

The publish requests go through the CLI's guarded HTTP client, which does not follow redirects. For DataHub it allows private addresses, so a DataHub instance on an internal network is reachable. See [network safety](/forge_docs/advanced/network-safety.html).

### What gets emitted

| Contract field | DataHub entity |
|---|---|
| Data product | `DataProduct` (canonical MCP) |
| Output ports (datasets) | `Dataset` per port with full schema, ownership, tags, descriptions |
| Per-port contract | `DataContract` linked to the `Dataset` |
| `domain` (the contract's root field) | `Domain`, written on every publish. Its description is set to `FLUID domain: <domain>`, replacing an existing one. |
| `metadata.layer` / `metadata.productType` | Structured properties `fluid.layer` and `fluid.productType`, when the server supports structured properties. Otherwise only the `customProperties` below carry them. |
| Quality assertions | `Assertion` MCPs linked to the parent dataset |

The registrar also writes `customProperties`, which carry the FLUID classification, and the spec documents themselves:

| Key | On | Value |
|---|---|---|
| `fluid_layer`, `fluid_product_type`, `fluid_domain`, `fluid_version` | Each `Dataset` and the `DataProduct` | The contract's layer, product type, domain and version, each present only when the contract declares it. |
| `odcs_contract` | Each `Dataset` | The per-port ODCS YAML. Present only when no spec base URL is configured. |
| `fluid_contract`, `odps_spec` | The `DataProduct` | The FLUID contract YAML and the ODPS spec. Present only when no spec base URL is configured. |

The rule is to inline a document only when it would otherwise be unreadable. With `FLUID_CATALOG_DATAHUB_SPEC_BASE_URL` set, the documents are linked and left out of `customProperties`. With it unset, which is the default, they are inlined, so entity payloads are larger. `DataContract.rawContract` is not part of the open-source DataHub GraphQL schema, which is why the contract is not left to that entity alone.

::: tip Renamed in 0.15.0
The `customProperties` keys were `fluid.layer`, `fluid.productType` and `fluid.version` before 0.15.0, and `fluid_domain` is new. A saved search, dashboard or ingestion rule keyed on the dotted names needs updating. The structured properties keep their dotted `qualifiedName`: that is a different namespace.
:::

The writes are upserts: publishing the same contract again writes the same entities.

### Publish to DataHub

```bash
export FLUID_CATALOG_DATAHUB_URL=https://datahub.local:8080/api/gms
export FLUID_CATALOG_DATAHUB_TOKEN=$(cat ~/.datahub-pat)
fluid publish contract.fluid.yaml --target datahub
```

For a build that lists `datahub` in `register`, the output also has one line per output, `acquisition publish <product-id>/<output> → datahub`. A failure there does not change the exit code.

## See also

- [Catalog overview](./overview.md): the unified publish-side flow
- [Catalog index](README.md): source-side catalog reading
- [DataHub upstream docs](https://datahubproject.io/docs/): for
  installing / configuring DataHub itself.
