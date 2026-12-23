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
sensitivity policy (`agentPolicy`). Relationships are guessed from
column names that end in `_id`; declared foreign keys are not used.
Views are not read from Snowflake or BigQuery. A table or product that carries a domain fails the run, see each page. Database sources (`--uri`) are different: they keep declared foreign keys, ignore `--technique` and write no audit event.

## Supported catalogs

| Catalog | What `from-source` reads | Optional install extra |
|---|---|---|
| [Snowflake Horizon](snowflake.md) | Base tables, columns, comments, table owner, object tags on tables | `pip install "data-product-forge[snowflake]"` |
| [Databricks Unity](unity.md) | Tables, columns, comments, table owner, column classifications | `pip install "data-product-forge[databricks]"` |
| [BigQuery](bigquery.md) | Base tables, columns, descriptions, table labels, primary keys | `pip install "data-product-forge[gcp]"` |
| [Dataplex](dataplex.md) | Fails in 0.53.0, see the page. Use BigQuery for BigQuery tables. | `pip install "data-product-forge[gcp]"` |
| [AWS Glue](glue.md) | Tables, columns, partition columns, comments, table parameters, Lake Formation tags | `pip install "data-product-forge[aws]"` |
| [DataHub](datahub.md) | Dataset properties, schema, ownership, tags. See the naming limit on the page. | `pip install "data-product-forge[datahub]"` |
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
