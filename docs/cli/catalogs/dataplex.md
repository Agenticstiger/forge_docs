# Google Dataplex Catalog

Source-side catalog adapter for **Google Dataplex**, Google Cloud's
universal metadata catalog.

*(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* The source reads tables and views with their columns, dataset and
description. Earlier releases failed while they created the SDK clients.
`fluid forge data-model from-source` stops when the catalog lists no columns
for a table, and names the table: name the other tables with `--tables`, or
add the schema in the catalog.

## Install

```bash
pip install "data-product-forge[gcp]"
```

Same extra as BigQuery: installs `google-cloud-dataplex` and
`google-cloud-bigquery` together.

## Privileges to grant

The adapter is **read-only on metadata**.

```bash
# Read entries from an entry group.
gcloud projects add-iam-policy-binding my-proj \
  --member="user:analyst@example.com" \
  --role="roles/dataplex.metadataReader"
```

## Authentication methods

Same as BigQuery: Dataplex uses the same Google auth stack.

| Method | When to use | Setup |
|---|---|---|
| **`adc`** ★ | Default | `gcloud auth application-default login`. |
| `service_account_json` | CI | Path to SA JSON key file. |

## Setup

```bash
fluid ai setup --source dataplex --name dataplex-prod
# Auth methods for dataplex:
#   1. Application Default Credentials (recommended) ★
#   2. Service Account JSON file
# Pick an auth method [1-2, default=1]:
# GCP project ID
# Dataplex location (or 'global')  [global]
```

With the service account method it also asks for
`Path to service account JSON`.

## SDK clients

The lineage and glossary clients are made only by the calls that need them.
Lineage needs the package `google-cloud-datacatalog-lineage`.

## End-to-end demo

No demo output is shown. The invocation form is:

```bash
fluid forge data-model from-source \
  --source dataplex \
  --credential-id dataplex-prod \
  --schema analytics \
  --tables orders customers \
  --technique data-vault-2 \
  -o analytics.fluid.yaml
```

`--catalog` names the entry group (default `@bigquery`). `--schema` (the
dataset) and `--tables` choose among its tables. The adapter ignores
`--database`.

## What lands where

| Dataplex source | Forge output |
|---|---|
| Entry description | `OSIDataset.description` |
| Data-quality score aspect | `labels.dataQualityScore` |
| Freshness aspect | `labels.freshnessSla` |
| Columns of the schema aspect | `OSIDataset.fields[]` |
| Entry `displayName` | Not read |
| Glossary terms, lineage links, classifications | Not read by `from-source` |

## Soft-fail on optional reads

`from-source` does not request lineage or glossary terms, so no lineage
or glossary role is needed for it.

## Common errors

### `CatalogConfigError: google-cloud-dataplex is not installed`
Run `pip install "data-product-forge[gcp]"`.

### `CatalogConnectionError: Dataplex client construction failed`
Check the Application Default Credentials or the service account file, and
that the Dataplex API is enabled.

## See also

- [Catalog index](README.md)
- [BigQuery catalog](bigquery.md): reads BigQuery tables and their declared keys
- [GCP provider page](../../providers/gcp.md)
