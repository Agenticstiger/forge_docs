# BigQuery Catalog

Source-side catalog adapter for **Google BigQuery**. Reads base tables
from `INFORMATION_SCHEMA.TABLES`, table and column metadata
(description, labels, schema) through the BigQuery client, and primary
keys from the constraint views. Views and materialized views are not
read.

`from-source` does not read lineage, glossaries or tags from a lineage
or catalog service. Declared foreign keys are not used: relationships
are guessed from column names that end in `_id`.

## Install

```bash
pip install "data-product-forge[gcp]"
```

Adds `google-cloud-bigquery` and `google-cloud-dataplex` (one extra
covers both adapters). Default install ships without them.

## Privileges to grant

The adapter is **read-only on metadata**. It needs
`metadataViewer` for the metadata and `jobUser` because it runs query
jobs against `INFORMATION_SCHEMA`.

```bash
gcloud projects add-iam-policy-binding my-proj \
  --member="user:analyst@example.com" \
  --role="roles/bigquery.metadataViewer"

gcloud projects add-iam-policy-binding my-proj \
  --member="user:analyst@example.com" \
  --role="roles/bigquery.jobUser"
```

No `bigquery.dataViewer` is needed (the adapter never queries data
tables).

## Authentication methods

| Method | When to use | Setup |
|---|---|---|
| **`adc`** ★ | Default: Application Default Credentials | `gcloud auth application-default login`; the adapter inherits. |
| `service_account_json` | CI / scripted runs | Path to a service-account JSON key file. |

★ `adc` is the recommended path.

## Setup

```bash
fluid ai setup --source bigquery --name bq-prod
# Auth methods for bigquery:
#   1. Application Default Credentials (recommended) ★
#   2. Service Account JSON file
# Pick an auth method [1-2, default=1]:
# GCP project ID
# Default location (e.g. EU, US, us-central1)
```

With the service account method it also asks for
`Path to service account JSON`.

Or env vars:

```bash
export GOOGLE_CLOUD_PROJECT=my-proj
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/sa.json   # service account key
export GOOGLE_CLOUD_LOCATION=EU                          # optional
```

With env vars only and no `GOOGLE_APPLICATION_CREDENTIALS`, pass
`--allow-metadata-service` to use Application Default Credentials.

## End-to-end demo

```bash
fluid ai setup --source bigquery --name bq-prod

fluid forge data-model from-source \
  --source bigquery \
  --credential-id bq-prod \
  --database my-proj --schema analytics \
  --technique dimensional \
  -o analytics.fluid.yaml

fluid generate transformation analytics.fluid.yaml -o ./dbt_analytics --dbt-validate
```

`--schema` (the dataset) is required. `--database` is the project and
defaults to the credential's project.

## What lands where

::: warning A domain stops the forge in 0.53.0
A `domain` table label is written to `metadata.domain`, which the contract schema refuses. The run fails validation and writes no contract.
:::

| BigQuery source | Forge output |
|---|---|
| Table description | `OSIDataset.description` |
| Column description | `OSIDataset.fields[].description` |
| Primary key | `OSIDataset.primary_key[]` |
| Foreign key | Not used. `OSIRelationship[]` comes from `_id` column names. |
| Table labels (`domain`, `team`, `owner` etc.) | `metadata.domain`, `metadata.owner.team` (see the warning above) |
| Partition and clustering columns | Not carried into dbt config |

## Project IDs with hyphens are honored

BigQuery project IDs allow hyphens (e.g. `my-proj`). The adapter's
identifier validator allows hyphens in the project segment but NOT
in dataset / table names (BigQuery rejects them there). Dataset and
table names follow the standard `^[A-Za-z_][A-Za-z0-9_]*$` pattern.

## Common errors

### `CatalogConfigError: google-cloud-bigquery is not installed`
Run `pip install "data-product-forge[gcp]"`.

### Permission denied
The suggestions name `roles/bigquery.metadataViewer` and the IAM
binding command:
```bash
gcloud projects add-iam-policy-binding my-proj \
  --member="user:analyst@example.com" \
  --role="roles/bigquery.metadataViewer"
```
A denial for creating jobs means `roles/bigquery.jobUser` is missing.

### Dataset not found
Verify the project and dataset names, and that the dataset is in the
location you configured.

## See also

- [Catalog index](README.md)
- [Dataplex catalog](dataplex.md): fails in 0.53.0, see its warning
- [GCP provider page](../../providers/gcp.md): for the publish-target
  side.
