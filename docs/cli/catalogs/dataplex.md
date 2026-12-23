# Google Dataplex Catalog

Source-side catalog adapter for **Google Dataplex**, Google Cloud's
universal metadata catalog.

::: warning This source fails in 0.53.0
With the `google-cloud-dataplex` package that the `gcp` extra installs,
the source fails while it creates its SDK clients: it asks for lineage
and glossary clients that the package does not export. For BigQuery
tables, use the [BigQuery source](bigquery.md).
:::

The rest of this page describes what the adapter code is written to do.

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

## Three-client construction

When the adapter constructs SDK clients, it creates catalog, lineage
and glossary clients together. This is the step that fails in 0.53.0.

## End-to-end demo

No demo: the command stops with a `CatalogConnectionError`
(`Dataplex client construction failed`). The invocation form is:

```bash
fluid forge data-model from-source \
  --source dataplex \
  --credential-id dataplex-prod \
  --catalog '@custom-entry-group' \
  --technique data-vault-2 \
  -o custom.fluid.yaml
```

`--catalog` names the entry group (default `@bigquery`). The adapter
ignores `--database`, `--schema` and `--tables` and lists the whole
entry group.

## What lands where

What the adapter code maps, once the clients can be created:

| Dataplex source | Forge output |
|---|---|
| Entry description | `OSIDataset.description` |
| Data-quality score aspect | `labels.dataQualityScore` |
| Freshness aspect | `labels.freshnessSla` |
| Entry `displayName`, columns | Not read |
| Glossary terms, lineage links, classifications | Not read by `from-source` |

## Soft-fail on optional reads

`from-source` does not request lineage or glossary terms, so no lineage
or glossary role is needed for it.

## Common errors

### `CatalogConfigError: google-cloud-dataplex is not installed`
Run `pip install "data-product-forge[gcp]"`.

### `CatalogConnectionError: Dataplex client construction failed`
The known limit above. Use the [BigQuery source](bigquery.md).

## See also

- [Catalog index](README.md)
- [BigQuery catalog](bigquery.md): use this for BigQuery tables
- [GCP provider page](../../providers/gcp.md)
