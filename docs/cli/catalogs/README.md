# Source Catalog Integration

Forge data products **from your existing catalog metadata**, so you
do not re-type table and column descriptions. forge-cli reads seven
catalog ecosystems through one vendor-neutral modeling layer and emits
one Fluid contract. The architecture is in
[Catalog integration architecture](../../advanced/v1.5-architecture.md).

```bash
fluid forge data-model from-source \
  --source snowflake \
  --credential-id snowflake-prod \
  --database BIZ_LAB --schema SEEDED \
  --technique data-vault-2 \
  -o biz_lab.fluid.yaml
```

This page is the catalog-by-catalog index. Each linked page is a
walkthrough: privileges to grant, env-vars to set, auth methods,
end-to-end demo, and error reference.

For the seven catalogs, `from-source` reads tables and their columns. It does not read
lineage, business glossaries or column tags (on Snowflake a column tag is read as a tag of its
table), and it writes no
sensitivity policy (`agentPolicy`). *(since 0.56.0, [forge-cli #1590](https://github.com/Agenticstiger/forge-cli/pull/1590))* The declared foreign keys of Snowflake and
BigQuery are used first. Other relationships are guessed from column names that end in `_id`,
and the run names those. A column classification that the source reads is kept as the label
`catalogClassification`. *(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* A domain that the source reads is the contract's `domain`.
Views are not read from Snowflake or BigQuery. Database sources (`--uri`) are different: they keep declared foreign keys, ignore `--technique` and write no audit event.

## Supported catalogs

| Catalog | What `from-source` reads | Optional install extra |
|---|---|---|
| [Snowflake Horizon](snowflake.md) | Base tables, columns, comments, table owner, object tags on tables | `pip install "data-product-forge[snowflake]"` |
| [Databricks Unity](unity.md) | Tables, columns, comments, table owner, column classifications | `pip install "data-product-forge[databricks]"` |
| [BigQuery](bigquery.md) | Base tables, columns, descriptions, table labels, primary and foreign keys | `pip install "data-product-forge[gcp]"` |
| [Dataplex](dataplex.md) | Tables, columns, dataset, description | `pip install "data-product-forge[gcp]"` |
| [AWS Glue](glue.md) | Tables, columns, partition columns, comments, table parameters, Lake Formation tags | `pip install "data-product-forge[aws]"` |
| [DataHub](datahub.md) | Dataset properties, schema, ownership, tags | `pip install "data-product-forge[datahub]"` |
| [Data Mesh Manager](datamesh-manager.md) | Data products, owner, domain, columns of the first output port | already in core deps (REST over `httpx`) |

Combined: `pip install "data-product-forge[catalogs]"` installs every
optional dep at once. Default `pip install data-product-forge` ships
with **zero catalog deps**: you opt into only the catalogs you use.

## Two ways to drive a catalog forge

The CLI forges a contract. Over MCP, catalogs are only read: no MCP tool forges from a catalog.

### 1. CLI: `fluid forge data-model from-source`

```bash
fluid forge data-model from-source \
  --source <catalog> \
  --credential-id <name> \
  --database <db> --schema <sch> \
  --tables orders customers \
  --technique data-vault-2 \
  -o contract.fluid.yaml
```

Non-interactive; works in CI. The `--source` value selects the
catalog adapter: `snowflake`, `unity`, `bigquery`, `dataplex`, `glue`,
`datahub` or `datamesh_manager`. It also takes `postgres`,
`postgresql`, `mysql` and `sqlite`, which read from `--uri` instead of
a saved credential. `--technique` is `data-vault-2` (default),
`dimensional`, `flat` or `custom`. `--credential-id` points at a row
in `~/.fluid/sources.yaml` configured via
`fluid ai setup --source CATALOG --name NAME`. The meaning of
`--database`, `--schema`, `--catalog` and `--tables` differs per
catalog: see each page.

### 2. MCP: `source_catalog`

*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* The `forge_from_source` MCP tool is removed; to build a contract from a catalog, use `fluid forge data-model from-source`. `fluid mcp serve` still reads catalogs. *(since 0.31.0, [forge-cli #884](https://github.com/Agenticstiger/forge-cli/pull/884))* It does so with one tool, `source_catalog`, in place of `list_source_adapters`, `list_source_tables`, `inspect_source_table`, `list_source_glossary` and `list_source_lineage`; see [`source_catalog`](../../advanced/mcp.md#source-catalog).

```jsonc
// .mcp.json (Claude Code, Cursor, any MCP client)
{
  "mcpServers": {
    "fluid": {
      "command": "fluid",
      "args": ["mcp", "serve"]
    }
  }
}
```

The tool reads with a saved credential id. Its `lineage` and
`glossary` kinds are separate from `from-source`: lineage is returned
for some catalogs (for example Snowflake, and upstream only on DataHub), and glossary terms
for DataHub.

## Setup wizard: `fluid ai setup --source CATALOG --name NAME`

For first-time setup of a new source:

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

This writes a row to `~/.fluid/sources.yaml`. Secrets go to the OS
keyring (macOS Keychain / Windows Credential Manager / Linux
secret-service); only non-sensitive fields land in that file. If no
keyring is available, the wizard refuses to save secrets unless you
set `FLUID_ALLOW_PLAINTEXT_SOURCE_SECRETS=1`, which writes them into
the file. `from-source` needs the same variable to read them from there.

## Three guarantees that hold across every catalog

1. **Read-only.** Adapters read metadata. **No `SELECT *` against any
   data table.**
2. **No data values fetched.** Tag values, descriptions,
   classifications, schema: never row data.
3. **Audited.** A `from-source` run that writes a contract from a catalog
   writes one audit event, and so does each successful catalog read by
   `source_catalog`, under `~/.fluid/store/audit/`. The events carry no
   password or token fields. *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `fluid memory` is removed; read the audit files in that directory.

::: warning A saved source signs in as it was saved
*(since 0.56.0)* With `--credential-id`, a command signs in as the source was saved, or it stops and names what is in its way:

- **Databricks Unity:** `DATABRICKS_AUTH_TYPE` no longer replaces a saved token, and `google_id` with a key file signs in with that file. `DATABRICKS_GROUP_ID` or `DATABRICKS_DISCOVERY_URL` stops a saved OAuth client. A source that names an account (`...gserviceaccount.com`) still impersonates it with this machine's Google login.
- **AWS Glue:** any other login that boto3 would find first stops a source with `instance_profile`, `sso` or `iam_role`; `iam_key` is not affected, and Lambda, ECS and EKS roles work as before. A source with `iam_role` and no profile stops where AWS keys or another `AWS_PROFILE` are set, and `instance_profile` stops there too and where the default profile has a login. Save the source with `iam_role` and a `profile_name`, unset the variable, or name no source. A source whose named profile holds no login of its own no longer reads with the role of the machine: save it with `instance_profile`.
- **DataHub:** a netrc login for the server stops it, a `default` entry too, and so does a `server` that is no `http(s)` address, such as `__from_env__`. A source with `none` also stops where `DATAHUB_AUTH_TYPE` or `DATAHUB_CLIENT_CERT_PATH` is set.
- **Data Mesh Manager:** an `auth_method` other than `api_key` stops it.
- A field in `~/.fluid/sources.yaml` that is not known, that the `auth_method` does not use, or that stands beside `config` is named and stops it. `description` may hold a note.

`adc`, `oidc`, `azure_ad` and Snowflake's `sso` use a login of this machine by definition. That does not change.
:::

## Auto-detection: `fluid ai status` lists what you have

```bash
fluid ai status
# Configured metadata sources:
#   • snowflake-prod   type=snowflake   auth=private_key   id=myorg-abc12345
#   • unity-staging    type=unity       auth=pat           id=https://dbc-12345.cloud.databricks.com
```

*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* The AI mode interview is removed. A coding agent now runs forge's AI mode with the FLUID skills, and asks its own follow-up questions.

## Error model

Catalog adapters raise typed exceptions, which can carry a
`suggestions: list[str]` field with the next action:

| Exception | When | Example suggestion |
|---|---|---|
| `CatalogConfigError` | Missing dep, wrong shape, missing required field | `Install via: pip install "data-product-forge[snowflake]"` |
| `CatalogConnectionError` | Network / hostname / not-found | `Verify SNOWFLAKE_ACCOUNT / SNOWFLAKE_USER / SNOWFLAKE_PASSWORD env vars are set.` |
| `CatalogPermissionError` | Missing privilege / wrong role | `Confirm your role has the USAGE on the database/schema and REFERENCES on the table privilege.` |

`from-source` prints the message and then the suggestions.

## See also

- [Forge data-model overview](../../forge-data-model.md)
- [MCP server walkthrough](../../advanced/mcp.md)
- [Add your own catalog adapter](../../contributing.md#add-a-catalog-adapter)
