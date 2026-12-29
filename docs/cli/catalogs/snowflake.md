# Snowflake Horizon Catalog

Source-side catalog adapter for **Snowflake Horizon**. `from-source`
reads base tables from `INFORMATION_SCHEMA` (columns, comments,
table owner) and object tags on tables from
`ACCOUNT_USAGE.TAG_REFERENCES`. Views are not read.

A tag on a column is read as a tag of its table. It does not read lineage or glossaries, does not run
`SYSTEM$CLASSIFY`, and does not write sensitivity policies.

> **Recommended for:** Snowflake-first teams that keep table and
> column comments and tag their tables with owner and domain.

## Install

```bash
pip install "data-product-forge[snowflake]"
```

Adds the `snowflake-connector-python` runtime dep. Default install
ships without it; the adapter raises `CatalogConfigError` with the
`pip install` command if you call it without the extra.

## Privileges to grant

The adapter is **read-only on metadata** and never reads data values.

### Minimum (list + introspect tables)

```sql
-- Run as a role that can grant on the database / schema.
GRANT USAGE ON WAREHOUSE COMPUTE_WH TO ROLE ANALYST;
GRANT USAGE ON DATABASE BIZ_LAB TO ROLE ANALYST;
GRANT USAGE ON SCHEMA BIZ_LAB.SEEDED TO ROLE ANALYST;
GRANT REFERENCES ON ALL TABLES IN SCHEMA BIZ_LAB.SEEDED TO ROLE ANALYST;
GRANT REFERENCES ON FUTURE TABLES IN SCHEMA BIZ_LAB.SEEDED TO ROLE ANALYST;
```

### Full (also reads table tags)

```sql
-- Tag reads come from ACCOUNT_USAGE (lagged).
GRANT IMPORTED PRIVILEGES ON DATABASE SNOWFLAKE TO ROLE ANALYST;
```

If you skip this block, tag reads come back empty and you still get a
forge from `INFORMATION_SCHEMA` alone. The same privilege lets the MCP
`source_catalog` tool read lineage from `OBJECT_DEPENDENCIES`;
`from-source` does not.

## Authentication methods

| Method | When to use | Setup |
|---|---|---|
| **`private_key`** ★ | Default for production. No password. | Generate an RSA key pair with `openssl genrsa -out key.p8 2048`; upload the public key to the Snowflake user; give the wizard the path to `key.p8`. |
| `oauth` | Federated identities | OAuth token (short-lived, refreshed externally). |
| `sso` | SSO / Okta / Azure AD | A browser window opens for sign-in. |
| `password` | Legacy, not recommended | Set `SNOWFLAKE_PASSWORD` or store it in the OS keyring. |

★ `private_key` is the recommended path and the wizard default.

## Setup

```bash
fluid ai setup --source snowflake --name snowflake-prod
# Auth methods for snowflake:
#   1. Key-pair (recommended; rotation-friendly) ★
#   2. OAuth (Snowflake-managed)
#   3. SSO / External Browser (interactive)
#   4. Password (legacy; not recommended)
# Pick an auth method [1-4, default=1]:
# Snowflake account locator (e.g. abc-xyz.us-east-1)
# Snowflake user
# Path to private key (.p8 or .pem)
# Private key passphrase (leave blank if none):
# Snowflake role (optional)
# Snowflake warehouse (optional)
```

The wizard does not ask for a default database or schema: pass
`--database` and `--schema` to `from-source`.

Or set env vars directly:

```bash
export SNOWFLAKE_ACCOUNT=myorg-abc12345
export SNOWFLAKE_USER=analyst@example.com
export SNOWFLAKE_PRIVATE_KEY_PATH=/Users/me/.ssh/snowflake_key.p8
export SNOWFLAKE_WAREHOUSE=COMPUTE_WH
export SNOWFLAKE_ROLE=ANALYST
```

## End-to-end demo

```bash
# 1. Configure once.
fluid ai setup --source snowflake --name snowflake-prod

# 2. Forge a Data Vault 2.0 model from a schema.
fluid forge data-model from-source \
  --source snowflake \
  --credential-id snowflake-prod \
  --database BIZ_LAB --schema SEEDED \
  --technique data-vault-2 \
  -o biz_lab.fluid.yaml

# Output:
#   biz_lab.fluid.yaml                      Fluid contract (0.7.6, or 0.7.7
#                                           when it carries relationships)
#   biz_lab.fluid.yaml.model.json           Logical IR sidecar
#   biz_lab.fluid.yaml.model.md             Data model document
#   biz_lab.fluid.yaml.semantics.osi.yaml   OSI standalone

# 3. Generate dbt transformations from the same contract.
fluid generate transformation biz_lab.fluid.yaml -o ./dbt_biz_lab --dbt-validate
```

`--schema` defaults to `PUBLIC` in the adapter.

## What lands where

| Snowflake source | Forge output |
|---|---|
| Table `COMMENT` | `OSIDataset.description` |
| Column `COMMENT` | `OSIDataset.fields[].description` |
| Primary and foreign keys | *(since 0.56.0, [forge-cli #1590](https://github.com/Agenticstiger/forge-cli/pull/1590))* Read as declared. Foreign keys give `OSIRelationship[]`; the other columns are guessed from `_id` names. A key to a table outside the model is named and gives no relationship |
| Table tag `domain` (also `business_domain`, `data_domain`, `subject_area`) | `domain` *(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* |
| Table tag `team`, `owner`, `owner_team` and similar | `metadata.owner.team` |
| Table owner role (when no tag) | `metadata.owner.team`, except system roles |

## System roles never become owners

Snowflake's `ACCOUNTADMIN` / `SYSADMIN` / `SECURITYADMIN` /
`USERADMIN` / `ORGADMIN` / `PUBLIC` roles are **NOT promoted** to
`metadata.owner.team`. They land in `labels.catalogCreatingRoles`
(audit signal only) so the contract's owner field reflects the
business team, not the role that ran the DDL.

## Common errors

### `CatalogConfigError: snowflake-connector-python is not installed`
Run `pip install "data-product-forge[snowflake]"`.

### `CatalogPermissionError: Catalog denied a metadata read on ...`
The suggestions include a `Fix: run` line with `GRANT USAGE` and
`GRANT REFERENCES` statements. Replace `<role>` with your role.

### `CatalogConnectionError: Snowflake connection failed: ...`
Check `SNOWFLAKE_ACCOUNT` matches the part before
`.snowflakecomputing.com` in the Snowsight URL (not the full host,
and not just the org name).

### Tags come back empty
Likely missing `IMPORTED PRIVILEGES ON DATABASE SNOWFLAKE` for the
ACCOUNT_USAGE share. The forge still works.

## See also

- [Catalog index](README.md)
- [`fluid forge data-model from-source`](../forge.md)
- [Snowflake provider page](../../providers/snowflake.md): for the
  publish-target side (write contracts back to Snowflake).
