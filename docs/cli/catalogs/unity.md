# Databricks Unity Catalog

Source-side catalog adapter for **Databricks Unity Catalog**. It reads
tables, columns, comments, the table owner and column classifications
where the SDK returns them.

It does not read lineage, glossaries or column tags, and it does not
carry column masks or certifications into the contract. It does not
read primary or foreign keys: relationships are guessed from column
names that end in `_id`.

> **Recommended for:** Databricks-native teams that document tables and
> columns in Unity.

## Install

```bash
pip install "data-product-forge[databricks]"
```

Adds the `databricks-sdk` runtime dep. Default install ships
without it; the adapter raises `CatalogConfigError` with the
install command if called without the extra.

## Privileges to grant

The adapter is **read-only on metadata** and never reads data values.
It reads through the Unity Tables API.

```sql
-- Run as a Unity Metastore Admin or workspace admin.
GRANT USE CATALOG       ON CATALOG main         TO `analyst@example.com`;
GRANT USE SCHEMA        ON SCHEMA main.biz_lab  TO `analyst@example.com`;
GRANT BROWSE            ON CATALOG main         TO `analyst@example.com`;
```

## Authentication methods

| Method | When to use | Setup |
|---|---|---|
| **`oauth_m2m`** ★ | Service principal (recommended) | Service principal client ID + secret. |
| `pat` | Local CLI use | Generate a personal access token from the workspace UI. |
| `azure_ad` | Azure Databricks via Azure AD | Azure tenant ID; uses the local Azure sign-in. |
| `google_id` | Databricks on Google Cloud | The service account to impersonate with this machine's Google sign-in. The wizard's prompt says "path": give the service account, not a file. |

★ `oauth_m2m` is the wizard default.

## Setup

```bash
fluid ai setup --source unity --name unity-prod
# Auth methods for unity:
#   1. OAuth M2M (recommended; service principal) ★
#   2. Personal Access Token (≤90-day expiry)
#   3. Azure AD
#   4. Google ID
# Pick an auth method [1-4, default=1]:
# Workspace host (e.g. https://abc.cloud.databricks.com)
# Service principal client ID
# Service principal client secret:
```

With `pat` it asks for `Workspace host` and `Personal access token`.

Or set env vars:

```bash
export DATABRICKS_HOST=https://dbc-12345.cloud.databricks.com
export DATABRICKS_TOKEN=dapi...                # for pat auth
export DATABRICKS_CLIENT_ID=...                # for oauth_m2m
export DATABRICKS_CLIENT_SECRET=...
```

## End-to-end demo

```bash
# 1. Configure once.
fluid ai setup --source unity --name unity-prod

# 2. Forge a Dimensional model from a Unity schema.
fluid forge data-model from-source \
  --source unity \
  --credential-id unity-prod \
  --catalog main --schema biz_lab \
  --technique dimensional \
  -o biz_lab.fluid.yaml

# 3. Generate dbt transformations.
fluid generate transformation biz_lab.fluid.yaml -o ./dbt_biz_lab --dbt-validate
```

Unity needs both `--catalog` and `--schema`. `--database` does not
select the catalog.

## What lands where

| Unity source | Forge output |
|---|---|
| Table `comment` | `OSIDataset.description` |
| Column `comment` | `OSIDataset.fields[].description` |
| Table owner | `metadata.owner.team`, except system roles |
| Column classifications | `labels.catalogClassifications` |
| Primary and foreign key constraints | Not read |
| Column tags, column masks, certification | Not carried into the contract |

## Column masks are honored, not bypassed

The adapter never reads data values, so a mask is never bypassed. The
mask is **not** written into the contract or the generated dbt project.
Keep enforcing it in Unity.

## Common errors

### `CatalogConfigError: databricks-sdk is not installed`
Run `pip install "data-product-forge[databricks]"`.

### `CatalogPermissionError: Unity denied a metadata read on ...`
The suggestions include:
```sql
GRANT USE CATALOG ON CATALOG `main` TO `<principal>`;
GRANT USE SCHEMA ON SCHEMA `main.biz_lab` TO `<principal>`;
GRANT BROWSE ON TABLE `main.biz_lab` TO `<principal>`;
```
For a schema-level failure, grant `BROWSE` on the catalog instead of
the last line.

### `CatalogConnectionError: Unity metadata read failed for ...`
Check the message. For an expired or revoked token, generate a new one
in the workspace UI (User Settings → Developer → Access tokens) and
rerun `fluid ai setup --source unity --name unity-prod`.

## See also

- [Catalog index](README.md)
- [`fluid forge data-model from-source`](../forge.md)
