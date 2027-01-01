# Databricks Provider

Deploy data products to Databricks Unity Catalog (a schema, a managed Delta table and its grants) and run dbt builds as Databricks jobs, using the same contract format and CLI commands as the other providers.

**Status:** ✅ Added in CLI `0.26.0` ([forge-cli #769](https://github.com/Agenticstiger/forge-cli/pull/769) tables, credentials and verify; [#774](https://github.com/Agenticstiger/forge-cli/pull/774) dbt jobs)
**Tested Services:** Unity Catalog schemas, managed Delta tables, grants, serverless dbt jobs

> **Why it matters**
> Target Databricks with the same contract your other teams run elsewhere. Set `binding.platform: databricks` and `fluid apply` compiles the contract to an OpenTofu module for the `databricks/databricks` provider and runs it.

---

## Overview

- ✅ **Plan & Apply**: a schema, a managed Delta table and one grant per principal, through OpenTofu
- ✅ **Existing catalog**: `location.database` names a catalog that must already exist. forge-cli reads it and never creates, grants on or destroys it
- ✅ **dbt builds as jobs**: a dbt build whose `execution.runtime.platform` is `databricks` becomes a serverless job that Databricks runs on its own trigger. *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* `fluid apply --mode amend-and-build` also starts a run now and waits for it (see [Running the job from `fluid apply`](#running-the-job-from-fluid-apply))
- ✅ **Contract rules as dbt tests**: *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* The `dq.rules` of the exposes a dbt job writes run as dbt tests in the job, and a failing rule of severity `critical` or `error` fails the run (see [Contract rules as dbt tests](#contract-rules-as-dbt-tests))
- ✅ **Lakeflow pipelines**: *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* A build with `engine: lakeflow` (schema 0.7.7) becomes a Lakeflow Declarative Pipeline whose expectations are the contract's `dq.rules`, and `fluid apply --mode amend-and-build` runs it and prints each rule's counts (see [Lakeflow pipelines](#lakeflow-pipelines))
- ✅ **Residency**: `binding.location.region` is checked against the contract's `sovereignty` policy and against the workspace's metastore (see [Residency](#residency))
- ✅ **Verify**: `fluid verify` checks the live table's columns, `USE CATALOG` for every reader, the residency, the governance tags, the bound masks and row filter, and that each dbt job exists exactly once
- ✅ **One pinned credential**: the workspace comes from `DATABRICKS_HOST` only, and a run never falls back to a stray profile
- ✅ **Live drift**: *(since 0.45.0, [forge-cli #1171](https://github.com/Agenticstiger/forge-cli/pull/1171))* `fluid diff` reads the live table and compares its columns with the contract. Through 0.44.0 it had no Databricks inspector (see [`fluid diff`](#fluid-diff))
- ✅ **Column masks, row filters, denied columns**: Unity Catalog SQL functions that `fluid apply` binds on the table (see [Column masks and row filters](#column-masks-and-row-filters))
- ✅ **Metric views**: an expose's `semantics` block becomes a Unity Catalog metric view beside its table, which Genie, AI/BI dashboards and SQL read with `MEASURE()` (see [Metric views](#metric-views)) *([forge-cli #865](https://github.com/Agenticstiger/forge-cli/pull/865), since 0.30.0)*
- ✅ **Retention**: `lifecycle.expire` is accepted for a table rebuilt in full on every run, and `fluid verify` checks the table's Delta history against it (see [Retention](#retention))
- ✅ **Landing from a DuckDB acquisition**: the acquisition runner uploads Parquet to a Unity Catalog volume and loads the table with `INSERT OVERWRITE`, applying `policy.privacy.masking` before the data leaves the machine (see [Landing a DuckDB acquisition](#landing-a-duckdb-acquisition))
- ✅ **Described in Unity Catalog**: table and column comments from the contract, the product's identity as table tags, a column's `sensitivity` as a column tag, and Unity Catalog's certification (see [Comments and product tags](#comments-and-product-tags) and [Certification](#certification)) *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))*
- ✅ **Scoped grants**: an `accessPolicy` grant with `resources` is placed only on the tables it names (see [Scoping a grant to an expose](#scoping-a-grant-to-an-expose))
- ✅ **Data quality monitoring**: *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* An expose that states a freshness or completeness SLO turns on Databricks data quality monitoring for its schema, and Catalog Explorer shows the table's Quality indicator (see [Data quality monitoring](#data-quality-monitoring))
- ✅ **Owner alerts**: *(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* a Databricks SQL alert emails `metadata.owner.email` when a monitored table is judged unhealthy (see [Emailing the owner](#emailing-the-owner))
- ✅ **Genie spaces**: *(since 0.30.0, [forge-cli #863](https://github.com/Agenticstiger/forge-cli/pull/863))* `extensions.databricksGenie` gives the product one Genie space (see [Genie spaces](#genie-spaces))
- ✅ **Primary and foreign keys**: *(since 0.30.0, [forge-cli #860](https://github.com/Agenticstiger/forge-cli/pull/860))* `primary-key` columns that are `required: true`, and `foreign-key` columns with `labels.references`, become Unity Catalog keys, which are not enforced (see [The keys task](#the-keys-task) for dbt jobs)
- ✅ **`fluid test`**: *(since 0.30.0)* reads the live table's columns and runs the row count and most `dq.rules` as SQL on the warehouse, and names the rules it does not run (see [`fluid test`](../cli/test.md))
- ❌ **Iceberg, `packaging`, and the governance fields that are not mapped**: `fluid validate` refuses them rather than apply something that is not enforced (see [What validate refuses](#what-validate-refuses))

## Prerequisites

On Azure, give the [Azure Databricks setup checklist](../getting-started/azure-databricks-setup.md) to the team that prepares the workspace.

| You need | Why |
| --- | --- |
| OpenTofu `1.12.0` or newer on `PATH` | `fluid apply` runs `tofu`. An older one stops the run. *(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* The floor is `1.12.0`. Before, it was `1.6.0`. |
| A Unity Catalog workspace with an existing catalog | The catalog is read, never created. The identity that applies needs `USE CATALOG` and `CREATE SCHEMA` on it. |
| A SQL warehouse, its id in `DATABRICKS_WAREHOUSE_ID` | Every table statement runs on it, and so do the dbt jobs. Find the id under SQL Warehouses, Connection details. The id is not a secret. |
| A Unity Catalog volume of its own, `/Volumes/<catalog>/<schema>/<volume>` in `DATABRICKS_STAGING_VOLUME` | Only for a DuckDB acquisition that lands in Databricks (see [Landing a DuckDB acquisition](#landing-a-duckdb-acquisition)). |
| `pip install 'data-product-forge[databricks]'` | The extra brings `databricks-sdk`. `fluid verify` needs it, and so does `fluid apply` to bind [column masks and row filters](#column-masks-and-row-filters) and to [land a DuckDB acquisition](#landing-a-duckdb-acquisition). *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* An apply that [runs a dbt job](#running-the-job-from-fluid-apply) needs it too. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* So does one that [runs a Lakeflow pipeline](#running-it-from-fluid-apply). `fluid apply` also needs it for primary and foreign keys, [metric views](#metric-views) and a [Genie space](#genie-spaces), and `fluid test` needs it. |

## Credentials

The module takes the workspace and the credential from the environment, never from the contract. A contract that names a host (on a binding or a build) is refused, because the credential would be sent to it.

| Variable | Meaning |
| --- | --- |
| `DATABRICKS_HOST` | The workspace URL. Required. It must be `https://`; plain `http://` is accepted only for a loopback host such as `localhost`. |
| `DATABRICKS_TOKEN` | A personal access token. |
| `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` | An OAuth M2M service principal. |
| `DATABRICKS_AUTH_TYPE` | Chooses the method explicitly (`pat`, `oauth-m2m`, or another the profile names). |
| `DATABRICKS_CONFIG_PROFILE` | Use this one profile of the config file as the credential. Its `host` must equal `DATABRICKS_HOST`. |
| `DATABRICKS_CONFIG_FILE` | The config file, instead of `~/.databrickscfg`. |
| `DATABRICKS_WAREHOUSE_ID` | The SQL warehouse (above). |

The rules:

- With no `DATABRICKS_CONFIG_PROFILE`, the credential is the environment's: a token (`pat`) or the OAuth pair (`oauth-m2m`), or the method `DATABRICKS_AUTH_TYPE` names. The config file is not read.
- With `DATABRICKS_CONFIG_PROFILE`, that profile is the credential and no other profile is read. A laptop's `databricks auth login` profile works this way. *(since 0.44.0, [forge-cli #1172](https://github.com/Agenticstiger/forge-cli/pull/1172))* Set it in your shell or CI environment: a project `.env` may not set it, or `DATABRICKS_CONFIG_FILE`, and while your shell names a profile, a project's `DATABRICKS_HOST` or `DATABRICKS_SERVER_HOSTNAME` is not loaded. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The warning for the ignored host also says to unset the profile for this run to use the project file's own host and credential (see [Project dotenv trust](../advanced/project-dotenv-trust.md)).
- Two credentials at once are refused before `tofu` starts: a profile plus a token or secret in the environment, or a token plus an OAuth client with no `DATABRICKS_AUTH_TYPE` to choose between them. *(since 0.44.0, [forge-cli #1172](https://github.com/Agenticstiger/forge-cli/pull/1172))* The Unity Catalog reader (`fluid forge data-model from-source --source unity` and the MCP catalog tools) checks a token or OAuth client from the environment as `fluid apply` does. It signs in with that credential alone, reads no config file or profile, and refuses what apply refuses: a profile named next to a token (`databricks-auth-ambiguous`; the reader prints `The environment's Databricks credential is refused (databricks-auth-ambiguous).` and the fix, and keeps the reason, which can quote the host or the profile, out of its output), a token next to an OAuth client with no `DATABRICKS_AUTH_TYPE`, and a host that is not `https://` (plain `http://` only to this machine). A credential saved with `fluid ai setup` (the keyring, `~/.fluid/sources.yaml`) and `--allow-metadata-service` stay as they were.
- A profile for a different workspace than `DATABRICKS_HOST` is refused. So is a missing `DATABRICKS_HOST` and a plain-HTTP host.
- Before 0.26.0, a run without `DATABRICKS_HOST` went to whatever workspace the `DEFAULT` profile named, with its token.

*(since 0.44.0, [forge-cli #1157](https://github.com/Agenticstiger/forge-cli/pull/1157))* A credential input forge cannot use is refused with its own kind and a fix, and the message names the variable and never its value. `fluid doctor` shows it on the Databricks Provider row instead of stopping. `fluid apply` stops with `unsupported_binding` and the kind. `fluid verify` records an error for the target, with the kind in parentheses and the fix after it. `fluid diff` reports `State drift check: FAILED` with the message when there is an apply state to read, and exits 2 with `--exit-on-drift`:

| Kind | When |
| --- | --- |
| `databricks-host-userinfo` | `DATABRICKS_HOST` carries a user name or password in the URL. Before, it was kept as the workspace and `fluid doctor` printed it. |
| `databricks-host-invalid` | `DATABRICKS_HOST` is not a URL forge can read. |
| `databricks-config-path` | `DATABRICKS_CONFIG_FILE` starts with `~` and names a home directory that does not exist. |
| `databricks-profile-unreadable` | The config file cannot be read, is a directory or another file that is not a regular file (a FIFO, a terminal), is over 1 MiB, or is not valid text or INI. Before, it was reported as a missing profile. The file is opened without blocking and checked before it is read, so a FIFO does not hang the run. |
| `databricks-profile-host` | The profile's `host` carries a user name or password, or is not a URL forge can read. A profile for another workspace than `DATABRICKS_HOST` is refused as before. |

`databricks-host-insecure` now names the scheme and host name only, not the whole value. From `fluid doctor --features-only --verbose`:

```text
credential refused (databricks-host-userinfo): DATABRICKS_HOST carries a user name or password in the URL: it would be sent and printed with the host. Its value is not shown. Fix: Remove the user info from DATABRICKS_HOST; put the credential in DATABRICKS_TOKEN, DATABRICKS_CLIENT_SECRET or a profile.
credential refused (databricks-host-invalid): DATABRICKS_HOST is not a URL forge can read (its value is not shown). Fix: Set DATABRICKS_HOST to the workspace URL, for example https://<workspace>.cloud.databricks.com.
credential refused (databricks-config-path): DATABRICKS_CONFIG_FILE names a home directory that does not exist. Fix: Set DATABRICKS_CONFIG_FILE to an absolute path, or unset it to use ~/.databrickscfg.
credential refused (databricks-profile-unreadable): /work/cfgdir could not be read (not a regular file). Fix: Make /work/cfgdir a file this user may read, or point DATABRICKS_CONFIG_FILE at one.
credential refused (databricks-profile-host): profile 'p' names a host that carries a user name or password (its value is not shown). Fix: Correct the profile's host in /work/c.cfg, or point DATABRICKS_CONFIG_PROFILE at the profile for https://adb-1.azuredatabricks.net.
credential refused (databricks-host-insecure): DATABRICKS_HOST is http://adb-1.azuredatabricks.net, not an https:// URL: the credential would cross the network readable by anyone on the path. Fix: Set DATABRICKS_HOST to the workspace's https:// URL.
```

Messages scrub every secret databricks-sdk marks sensitive: the token, password, client secret, Azure client secret, Google credentials and the metadata service URL, whether they come from the environment or from a profile. `fluid diff`'s state check scrubs them too.

*(since 0.44.0, [forge-cli #1157](https://github.com/Agenticstiger/forge-cli/pull/1157))* A project `.env` may set `DATABRICKS_AUTH_TYPE` only to `pat`. *(since 0.44.0, [forge-cli #1172](https://github.com/Agenticstiger/forge-cli/pull/1172))* It may not set `DATABRICKS_CONFIG_FILE`, `DATABRICKS_CONFIG_PROFILE`, `DATABRICKS_RUNTIME_VERSION`, `IS_IN_DB_MODEL_SERVING_ENV`, `IS_IN_DATABRICKS_MODEL_SERVING_ENV`, `DATABRICKS_CLI_PATH`, `AZURE_CONFIG_DIR`, `AZURE_EXTENSION_*`, `ARM_*` or the other databricks-sdk settings that pick an identity or an endpoint. See [Databricks in a project file](../advanced/project-dotenv-trust.md#databricks-in-a-project-file).

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* The OIDC auth types `github-oidc`, `azure-devops-oidc`, `env-oidc` and `file-oidc` need no secret: the job's own token is exchanged for a Databricks one on behalf of a service principal. `DATABRICKS_CLIENT_ID`, the service principal's application id, is part of that credential. forge keeps it and requires it for these types, and `fluid apply` refuses a run that sets one of them without it. Before #905 forge blanked it for any type but `oauth-m2m`. `tofu` gets GitHub's `ACTIONS_ID_TOKEN_REQUEST_URL` and `ACTIONS_ID_TOKEN_REQUEST_TOKEN` for `github-oidc` only, and Azure DevOps's `SYSTEM_ACCESSTOKEN` and the other `SYSTEM_*` job variables for `azure-devops-oidc` only.

`fluid apply`, `fluid diff` and `fluid verify` all use this one policy. A Databricks personal access token is masked in logs.

## A minimal contract

One `delta_table` expose, with the location as catalog (`database`), schema and table:

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: sales.orders_dbx
name: Orders
description: Orders on Databricks
domain: sales

metadata:
  layer: Gold
  owner:
    team: data-engineering
    email: data-engineering@company.example.com

exposes:
  - exposeId: orders
    title: Orders
    version: "1.0.0"
    kind: table
    binding:
      platform: databricks
      format: delta_table
      location:
        database: main        # an existing catalog
        schema: sales         # the product owns this schema
        table: orders         # a managed Delta table
    policy:
      authz:
        readers:
          - "group:data-analysts"
    contract:
      schema:
        - name: order_id
          type: string
          required: true
        - name: amount
          type: decimal(18,2)
        - name: ordered_at
          type: timestamp
```

Check it and emit the module. No credentials are needed for either, only the warehouse id:

```bash
export DATABRICKS_WAREHOUSE_ID=<your-warehouse-id>
fluid validate contract.fluid.yaml
fluid generate iac contract.fluid.yaml --out iac
```

```text
✅ Valid FLUID contract (schema v0.7.5)

Wrote OpenTofu module: iac/main.tf.json  (provider: databricks, 12 resources)
```

The twelve resources are the schema, the table, two grants for `data-analysts` (`SELECT` on the table and `USE_SCHEMA` on the schema) and eight tags on the table, one `databricks_entity_tag_assignment` each: `fluid_product_id`, `fluid_product_hash`, `fluid_product_name`, `fluid_product_version`, `fluid_domain`, `fluid_layer`, `fluid_version` and `fluid_owner_team` (see [Comments and product tags](#comments-and-product-tags)). With `--env`, a ninth tag, `fluid_env`, makes thirteen. The catalog is a `databricks_catalog` data source, not a resource. The module pins `databricks/databricks` to `~> 1.140.0`, and `tofu init` checks it against a lock file shipped with forge-cli.

Then deploy:

```bash
export DATABRICKS_HOST=https://<workspace>.cloud.databricks.com
export DATABRICKS_TOKEN=<token>
fluid apply contract.fluid.yaml --yes
fluid verify contract.fluid.yaml
```

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* The repository has this shape as a worked example, `examples/databricks-unity-catalog`: one Unity Catalog table with `SELECT` for a reader group, and the commands that validate, apply, diff and verify it. Its catalog has to exist before the first apply, and the reader group needs the one-time `USE CATALOG` grant that [the catalog's owner runs](#use-catalog-is-the-owner-s-to-grant).

## What `fluid apply` provisions

| Contract | Databricks object |
| --- | --- |
| `location.database` | The catalog, read with `data.databricks_catalog`. A missing catalog fails `tofu plan`, `--mode dry-run` included, before anything is created. |
| `location.schema` | A `databricks_schema` the product owns. It is never force-destroyed: removing a schema that still holds tables fails. |
| `location.table`, `contract.schema` | A managed Delta `databricks_sql_table`. `delta.columnMapping.mode=name` is set, since Delta drops and renames columns only under column mapping. On a table a dbt build writes, column mapping is not set (see [Tables a dbt build writes](#tables-a-dbt-build-writes)). |
| `accessPolicy.grants`, `policy.authz.readers` and `writers` | One `databricks_grant` per principal on the table, plus `USE_SCHEMA` on the schema. For a table a Lakeflow pipeline creates, a reader gets `SELECT` and `USE_SCHEMA` on the schema instead. |
| A dbt build with `runtime.platform: databricks` | A serverless job and the workspace files it needs (see [dbt builds as jobs](#dbt-builds-as-jobs)). |
| `qos.freshnessSLO`, `qos.completenessTarget` or another freshness or completeness SLO | *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* A `databricks_data_quality_monitor` on the schema (see [Data quality monitoring](#data-quality-monitoring)). |
| A build with `engine: lakeflow` | *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* A serverless Lakeflow pipeline and its source file, and no table resource: the pipeline creates its table (see [Lakeflow pipelines](#lakeflow-pipelines)). |
| `labels`, the product's identity, `sensitivity`, certification | Unity Catalog tags, one `databricks_entity_tag_assignment` each (see [Governance tags](#governance-tags) and [Comments and product tags](#comments-and-product-tags)). A Lakeflow pipeline's table gets its tags from `fluid apply` after an update. |
| A monitored expose and `metadata.owner.email` | A `databricks_alert_v2` that emails the owner (see [Emailing the owner](#emailing-the-owner)). |
| An expose's `semantics` | A metric view, created by `fluid apply` outside OpenTofu (see [Metric views](#metric-views)). |
| `primary-key` columns that are `required: true`, and `foreign-key` columns with `labels.references` | Primary and foreign key constraints, declared outside OpenTofu. |
| `columnRestrictions`, `rowFilters` | Mask and row filter functions, bound by `fluid apply` outside OpenTofu (see [Column masks and row filters](#column-masks-and-row-filters)). |
| `extensions.databricksGenie` | A Genie space, made through the Genie API (see [Genie spaces](#genie-spaces)). |

Permissions map to table privileges: `read`, `select` and `query` to `SELECT`; `write`, `insert`, `update` and `delete` to `MODIFY`; `admin` and `manage` to `ALL_PRIVILEGES`. `create` has no table privilege and is skipped.

A principal is a user's email, a group's name or a service principal's application id, written bare. A `user:` or `group:` prefix is stripped. A service account or domain principal has no Unity Catalog counterpart, so map it in `binding.principals` or the run is refused.

A grant with `resources` goes only on the tables it names (see [Scoping a grant to an expose](#scoping-a-grant-to-an-expose)).

A grant is authoritative for its principal. If the schema already existed and other teams share it, each principal the contract names keeps `USE_SCHEMA` alone on it. Give a product its own schema.

### Scoping a grant to an expose

*(since 0.27.0, [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801))*

An `accessPolicy` grant may name the exposes it is for in `resources`. Databricks evaluates three shapes, and a grant without `resources` is for every expose:

```yaml
accessPolicy:
  grants:
    - principal: group:data-analysts
      permissions: [read]
      resources:
        - "$.exposes[?(@.exposeId=='orders')]"
```

| `resources` entry | Grant goes on |
| --- | --- |
| `$.exposes[?(@.exposeId=='<id>')]` (either quote, spaces allowed) | The table of that expose. Repeat the entry for several exposes. |
| `$.exposes[*]` or `$.exposes` | Every expose's table. |
| No `resources` | Every expose's table. |
| An empty list, `[]`. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* | None: it is refused as `databricks-grant-scope-unmapped`, by `fluid validate` too. Through 0.50.1 it went on every expose. Drop `resources` to cover every expose. |

Anything else is refused as `databricks-grant-scope-unmapped`, rather than placed on more tables than the contract names: a path forge-cli cannot evaluate, a blank entry, or an `exposeId` the contract does not have. `fluid verify` checks `USE CATALOG` per table, so a scoped principal is checked only on the tables it was granted. A reader named in `policy.authz.readers` or `writers` is for that expose alone, as before.

With `resources: []` and `DATABRICKS_WAREHOUSE_ID` set (without it the first error is `databricks-warehouse-unset`), `fluid generate iac` prints:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: databricks-grant-scope-unmapped
  error: accessPolicy grant to 'group:loan-readers' is scoped by '[]', which the Databricks emitter cannot evaluate, so it cannot tell which tables the grant is for. It is refused rather than placed on more tables than it names.
  remediation: ["Scope the grant with $.exposes[?(@.exposeId=='<id>')] for one expose (repeat it for several) or $.exposes[*] for every expose, or drop resources (every table of the product)."]
```

*(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* `fluid validate` also warns about such a grant, as it does on every platform: see [Governance binding checks](../cli/validate.md#governance-binding-checks-since-0-17-0).

### `USE CATALOG` is the owner's to grant

A reader needs `USE CATALOG` on the catalog as well. The catalog is not the product's, so forge-cli never grants it: a grant is authoritative, and it would revoke that principal's other privileges on the catalog for every product in it. `fluid apply` prints the statement the catalog's owner runs, and `fluid verify` checks it:

```text
data-analysts also need USE CATALOG on catalog main, which forge-cli never grants (the catalog is not the product's). Its owner runs: GRANT USE CATALOG ON CATALOG `main` TO `data-analysts`. fluid verify checks it.
```

### Changes the apply gates

| Change | Result |
| --- | --- |
| A dropped column, a partition change (a replace), a removed table | Refused unless `--allow-data-loss` is given. |
| A column rename | Refused unless `--allow-data-loss`: with the column count unchanged the provider renames by position, so the old values would stay under the new name. |
| A column reorder | Refused, flag or not. No apply can reach it. |
| A column type change | Fails at plan, naming the column. |
| A revoked grant | Not refused. |
| A removed label (its tag assignment) | Not refused: it holds no data. The apply prints it. |
| A removed data quality monitor | *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* Not refused: it holds no table data. The apply prints it (see [Data quality monitoring](#data-quality-monitoring)). |
| A missing catalog, missing credentials or an unreachable workspace | Missing credentials are refused before `tofu` runs, naming the variables to set. A missing catalog or an unreachable workspace fails at plan, naming the catalog or `DATABRICKS_HOST`. |

An apply that stops before it applies anything (`--mode dry-run`, a refusal, the data-loss gate, a failed plan) hands back any object it imported with `tofu state rm`. The objects stay as they are, and the next apply adopts them again.

### A schema the contract stops using

*([forge-cli #873](https://github.com/Agenticstiger/forge-cli/pull/873), since 0.30.0)*

When a table moves to another schema or catalog, or a schema's last expose is removed, the saved plan destroys the old schema. It destroys the table too, so the apply needs `--allow-data-loss`, and so does its dry-run. OpenTofu never force-destroys a schema, and Unity Catalog refuses to delete one that holds anything. Two things this product makes there are no OpenTofu resource, so nothing in the plan removes them: its [metric views](#metric-views) and the functions of its [column masks and row filters](#column-masks-and-row-filters). Before 0.30.0 the apply failed at that schema until they were dropped by hand.

Now `fluid apply` clears them, in each schema the saved plan destroys and the contract no longer names:

1. **Before `tofu apply`**, it drops this product's metric views over the tables the plan destroys or that no longer exist, and the mask and row filter functions that no table uses.
2. **`tofu apply`** destroys the tables. When they had masks or a row filter, their functions are still in the schema, so its destroy fails.
3. **Then** it drops those functions, plans again, and applies the destroys that waited (`tofu plan (the destroys that waited): +0 ~0 -<n>`). It does this only when every error was the failed destroy of such a schema, the drops cleared each of those schemas with nothing left in it, and the new plan holds only those destroys. Otherwise the apply's own error stands.

What it drops, and what it leaves:

- **Only the deploy identity's objects go.** A view or function another identity owns, or whose owner cannot be read, is left.
- **A view goes only with this product's `fluid.product_id`**, and only when the table it reads is one the plan destroys or no longer exists.
- **A function goes only under a name forge-cli gives one** (`fluid_rf_<table>_<hash8>`, `fluid_mask_<table>_<column>_<hash8>`), and never while a table or view of the schema still uses it. Unity Catalog binds a mask or a row filter by the function's name, so that table could read through whatever function someone made next under that name.
- **Only schemas this environment's own OpenTofu state holds are looked in.** They come from the saved plan, never from a search of the catalog, so another environment of the product keeps its objects.
- **Anything else the schema holds is named and left**: a table or view the plan keeps, another product's view, an object another identity owns, and a function a kept table uses or forge-cli did not name. The run prints `note: OpenTofu cannot destroy <schema> while it holds <what, and why>. Move or drop them, then re-run fluid apply.`, and the schema's destroy fails until they are moved or dropped. A volume or a model in the schema is neither dropped nor named.
- **A schema that cannot be read has nothing in it dropped.** Without `databricks-sdk`, or when the Databricks client cannot be created, no schema is checked, and the run says so.
- **`--mode dry-run` prints the drops and runs none.** Under `Schemas this apply destroys, and what is in them outside OpenTofu`, it lists what goes before the apply (`before apply: drop metric view <name>: <why>`) and what waits for the tables (`after tofu destroys <table>: drop function <name>`), each with its `DROP` statement, and ends with `dry-run: none of these statements ran.`

### Adopting an existing table

A table that already exists is imported before the first apply, not replaced. The existing grants of the principals the contract names are imported with it, so a privilege of one of them that the contract does not name shows in the plan as an update that removes it.

- **With column mapping** (`delta.columnMapping.mode=name`): adopted.
- **Without it**: refused, with or without `--allow-data-loss`. Setting the property upgrades the table's Delta protocol, which older readers and some external engines cannot read, and unsetting it does not undo that. The message gives the statement its owner runs once every reader can read column mapping:

  ```sql
  ALTER TABLE `main`.`sales`.`orders` SET TBLPROPERTIES ('delta.columnMapping.mode' = 'name')
  ```

  Or leave the table out of the contract, or let a dbt build write it.

## Governance

What a contract says about where its data lives and who may read it, and what forge-cli does with each field on Databricks. Each part below says what is enforced, where, and what `fluid verify` reads back.

| Contract | On Databricks | Verify dimension |
| --- | --- | --- |
| `binding.location.region` with `sovereignty` | Held by the policy at `fluid validate`, `fluid apply` and `generate iac`, and checked against the workspace's metastore at plan time (see [Residency](#residency)) | `residency` |
| `labels`, and the classification, jurisdiction, regulation and residency a contract carries | Unity Catalog tags on the schema and the table (see [Governance tags](#governance-tags)) | `governance_tags` |
| `description`, the product's identity, `sensitivity` and the certification label | Table and column comments, product tags on the table, column tags and `system.certification_status` *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* (see [Comments and product tags](#comments-and-product-tags) and [Certification](#certification)) | `governance_tags` |
| `lifecycle.expire` with `lifecycle.retention` | Accepted for a table rebuilt in full on every run, when the retention covers the table's Delta history (see [Retention](#retention)) | `retention` |
| `policy.authz.columnRestrictions` and `rowFilters` | SQL functions bound on the table as column masks and a row filter, by `fluid apply` only (see [Column masks and row filters](#column-masks-and-row-filters)) | `row_filter_masks` |

### Residency

*(since 0.27.0, [forge-cli #778](https://github.com/Agenticstiger/forge-cli/pull/778))*

A workspace is in one region. A contract's [`sovereignty`](../concepts/sovereignty.md) policy is checked for a Databricks expose as it is for the other clouds, from the region the expose declares in `binding.location.region`:

```yaml
sovereignty:
  jurisdiction: EU
  deniedRegions: [us-west-2]
  enforcementMode: strict

exposes:
  - exposeId: orders
    binding:
      platform: databricks
      format: delta_table
      location:
        database: main
        schema: sales
        table: orders
        region: eu-central-1     # the region of the workspace DATABRICKS_HOST names
```

The rules:

- **A declared region is held to the policy** (`allowedRegions`, `deniedRegions`, `jurisdiction`) like any cloud region.
- **With a `sovereignty` block, no region is a finding.** An error under `enforcementMode: strict`, a warning under `advisory`. Where the data lives cannot be checked without one.
- **The policy holds at apply, not only at validate.** `fluid apply` and `fluid generate iac` refuse a placement the policy forbids with `SovereigntyViolationError`, before any module is written, so before `tofu init`, an import or an adoption.
- **The refusal says why.** *(since 0.28.0, [forge-cli #835](https://github.com/Agenticstiger/forge-cli/pull/835))* `fluid generate iac` used to turn the refusal into `generate_iac_failed` and print only the finding. It now prints the error's panel, with the reason, the fix and the doc link, as `fluid apply` does. Captured with `jurisdiction: EU`, `allowedRegions: [eu-central-1]` and a `binding.location.region` of `us-west-2` (terminal width 100):

  ```text
╭────────────────────────────────── ✗ SovereigntyViolationError ───────────────────────────────────╮
│ Databricks placement refused by the sovereignty policy: orders: Region 'us-west-2' not in        │
│ allowed regions list; orders: Region 'us-west-2' (jurisdiction: US) does not match required      │
│ jurisdiction: EU                                                                                 │
│ why  contract.sovereignty is enforced (strict) and allows eu-central-1; the tables would be      │
│ created in the workspace DATABRICKS_HOST names.                                                  │
│ fix  Set binding.location.region on every databricks expose to the region of the workspace       │
│ DATABRICKS_HOST names, one the policy allows, or change the policy.                              │
│ doc  https://agenticstiger.github.io/forge_docs/concepts/sovereignty.html                        │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
  ```

  A refusal whose message is too long for the panel's title (one that lists every finding) is printed whole inside the panel, not cut at the border.
- **The spelling is exact.** The region must be a plain lower-case name: lower-case letters, digits and hyphens, starting with a letter, 2 to 63 characters, no spaces (`eu-central-1`, `westeurope`, `europe-west3`). Anything else is refused as `databricks-region-invalid`. It is not lower-cased for you: the policy compares the text as written, so `US-WEST-2` would otherwise pass a `deniedRegions: [us-west-2]` check and still plan against a workspace in us-west-2.
- **One region per contract.** The module applies to one workspace (`DATABRICKS_HOST`). Two Databricks exposes that declare different regions are refused as `databricks-region-conflict`.
- **The declaration is checked against the workspace, at plan time.** With a region declared, the module reads the workspace's metastore (`data.databricks_current_metastore`), and every schema it owns carries a precondition that the metastore's region equals the declared one. `tofu plan` fails, `--mode dry-run` included, before anything is written, when `DATABRICKS_HOST` names a workspace elsewhere. The run stops with `opentofu_plan_failed` and kind `databricks-residency-region`, and prints one line with both regions and the fix (the wording from [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), since 0.27.0):

  ```text
  the contract declares binding.location.region eu-central-1, but the workspace DATABRICKS_HOST names is in us-west-2. Point DATABRICKS_HOST at a workspace in eu-central-1, or correct binding.location.region.
  ```

  When the plan output does not show the live region, the line says "in a region the plan output does not show". The precondition sits on every schema the module owns, whichever expose declared the region.
- **No region and no `sovereignty` block** gives the module it always did.

`fluid verify` reads the workspace's metastore summary and reports a `residency` dimension: it passes when the region matches the declaration (compared without regard to case), fails with the fix when it does not, and is skipped when the contract declares none. A mismatch raises the result to `CRITICAL`.

::: warning Not proven live
Whether a real metastore reports its region in the spelling a contract declares (GCP's `europe-west3`, for one) is not proven against a live workspace, nor is a workspace with no metastore assigned, where the plan should fail on the data source. If the spelling differs, the plan fails and names both regions.
:::

### Governance tags

*(since 0.27.0, [forge-cli #779](https://github.com/Agenticstiger/forge-cli/pull/779))*

A contract's governance labels reach AWS as tags and Glue parameters and GCP as labels. On Databricks they are Unity Catalog tags, one `databricks_entity_tag_assignment` per tag, built from the same source as the other two clouds (`iac/governance_labels.py`). Before this change the Databricks module never read `labels`, and nothing said so.

The tags a contract carries are its and the expose's `labels`, plus `fluid_classification`, `fluid_jurisdiction`, `fluid_regulation` and `fluid_residency`, from the classification (the expose's `policy.classification`, else `metadata.classification`) and the contract's `sovereignty` block. Keys first pass through the label alphabet the three clouds share (lower-case letters, digits, `_` and `-`, at most 63 characters), so a tag has the same key on each. Values are written as the contract states them; see **Values** below.

| On | Carries |
| --- | --- |
| Each schema the product owns | The contract's own labels and governance values. Two exposes in one schema give the same tags. |
| Each table | The same, plus the expose's labels and classification. |

Two rules shape the keys:

- **A `-` in a key becomes `_`.** A Unity Catalog tag key may not contain `. , - = / :`, and a governance label key is lower-case letters, digits, `_` and `-`. `data-classification` is the tag `data_classification`; `fluid_jurisdiction` stays as it is.
- **Labels that meet at one key.** Before the tag key is built, a label key is lower-cased, each character other than a letter a to z, a digit, `_` or `-` becomes `-`, a key that does not start with a letter gets `l_`, and it is cut at 63 characters. So `Team` and `team`, or `cost center` and `cost-center`, are one label: give each label a key that still differs after this step. An expose label replaces a contract label with the same key. Two labels that differ only by `-` and `_` (`cost-center` and `cost_center`) are refused as `databricks-tag-collision`. More than the 50 tags a Unity Catalog securable holds is refused as `databricks-tags-too-many`. `fluid validate` reports both. *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* On a table, the product's own tags (see [Comments and product tags](#comments-and-product-tags)) count toward the 50 with the governance labels, and a label that becomes one of their keys is also `databricks-tag-collision`.

**Values.** *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* A tag value is the contract's text, less the surrounding whitespace Unity Catalog refuses. It keeps case, spaces and punctuation, and `fluid_regulation` joins the frameworks with `, `. A value over 256 characters is refused as `databricks-tag-value-too-long` rather than cut, and `fluid validate` reports it too. The cost attribution keys are the exception: in `fluid_product_id`, `fluid_env` and `fluid_domain`, any character other than a letter, a digit, a space or `_ . : / = + - @` becomes `_`, and the value is cut at 256 characters. Up to 0.29.0 a value went through the label alphabet as well: lower-cased, with each character other than a letter, a digit, `_` or `-` turned into `-`, and cut at 63 characters. GCP labels and AWS tags still do.

These labels and `sovereignty` fields, compiled offline with `fluid generate iac` on each release, give the same keys and these values:

```yaml
labels:
  business-value: "A single unrenewed ground lease can strand a multi-tenant tower"
  cost-center: CC-42
sovereignty:
  jurisdiction: US
  regulatoryFramework: [GDPR, CCPA]
```

| Tag | 0.29.0 | 0.30.0 |
| --- | --- | --- |
| `business_value` | `a-single-unrenewed-ground-lease-can-strand-a-multi-tenant-tower` | `A single unrenewed ground lease can strand a multi-tenant tower` |
| `cost_center` | `cc-42` | `CC-42` |
| `fluid_jurisdiction` | `us` | `US` |
| `fluid_regulation` | `gdpr_ccpa` | `GDPR, CCPA` |

**A deployment made before 0.30.0** gets the new values at its next `fluid apply`, which updates each changed tag in place (`~` in the plan). A tag assignment's address and import id depend on its key alone, and the provider (1.140.0) updates `tag_value` without replacing the assignment. So no table, schema or data is replaced or destroyed, and no `--allow-data-loss` is needed. Until that apply, `fluid verify` reports each old value as a changed tag, `CRITICAL`.

A contract with no labels gets the module it always did. *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* Since 0.28.0 that is no longer so for a table: a contract with no labels still gets the product's own tags on it.

An assignment that already exists is imported before the first apply, best-effort as grants are, so a run after lost state adopts it instead of failing. Removing a label destroys only its assignment. That holds no data, so it does not need `--allow-data-loss`: the apply prints it, as it does a revoked grant.

`fluid verify` reads the table's and its schema's tags into a `governance_tags` dimension. Every tag the contract implies must be there with its value. A missing or changed tag is `CRITICAL`, with `fluid apply` as the fix. A tag someone else set is ignored, and a module that sets no tag and no comment skips the dimension. The tag list is paginated: verify follows every page, and a repeated page token or more than 100 pages is an error, not a pass.

::: warning Tags on a table a dbt build writes
Databricks does not document whether a table keeps its tags across the `CREATE OR REPLACE` a dbt `table` materialization runs, and forge-cli has not proven it. If tags go missing after a build, `fluid apply` sets them again. `fluid verify` is the gate.
:::

*([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* forge-cli ran the change on Databricks Free Edition: a product carrying the 0.29.0 values planned `+0 ~17 -0` and applied, `information_schema.table_tags` then showed the values as the contract states them, and `fluid verify` passed on all 27 tags.

### Comments and product tags

*(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))*

`fluid apply` describes the table in Unity Catalog from the contract, so it looks like a native one.

**Comments.**

- The table's comment is the expose's `description`, else the product's. A product `description` written as an object contributes its `purpose`.
- A column's comment is its `contract.schema[].description`.
- A description with a backslash is refused as `databricks-comment-unsafe`: the provider escapes only quotes when it writes `COMMENT '...'`, and Databricks reads a backslash in a literal as an escape, so a trailing one, or one before a quote, would break the literal. One with `${` is refused as `databricks-comment-unsafe` too, because Spark may replace it with a variable, setting or environment value before the comment is stored.

**Product tags.** Each table carries these tags, built from the contract. A field the contract does not state makes no tag. *(since 0.45.0)* `fluid_product_id`, `fluid_product_hash`, `fluid_env` and `fluid_domain` are the cost attribution keys forge-cli writes on every cloud.

| Tag | From |
| --- | --- |
| `fluid_product_id` | `id` |
| `fluid_product_hash` | *(since 0.45.0)* the first 12 hex characters of the SHA-256 of `id` |
| `fluid_env` | *(since 0.45.0)* the run's environment: `--env`, else the one of the bundle or approved plan being applied; no tag without one |
| `fluid_product_name` | `name` |
| `fluid_domain` | `domain`, else `metadata.domain` |
| `fluid_layer` | `metadata.layer` |
| `fluid_product_type` | `metadata.productType` |
| `fluid_product_version` | the expose's `version` |
| `fluid_version` | `fluidVersion` |
| `fluid_owner_team` | `metadata.owner.team` |

These count toward Unity Catalog's 50 tags per securable, together with the governance labels, the classification tags and the certification tag. A contract with no labels still carries these. A label that becomes one of these keys is refused as `databricks-tag-collision`, but only for a key the contract states: with no `metadata.productType`, a label `fluid_product_type` is no collision. A tag value longer than 256 characters is refused as `databricks-tag-value-too-long`, rather than cut, since a cut id or name would name another product.

The table's owner is unchanged. The deploy identity keeps owning it, which the masks, the row filter and the fail-safe lock depend on. The owner team is only a tag.

**Column tags.** A column the contract classifies with `sensitivity` carries it as the column tag `fluid_sensitivity`. A table holds at most 1,000 column tags, and more is refused as `databricks-tags-too-many`. A `sensitivity` over 256 characters is refused as `databricks-tag-value-too-long`.

A contract with one classified column and two labels, validated and compiled offline (`fluid generate iac`), gave these table tags, with the column tag on `email` (the listing is from before 0.45.0, which adds `fluid_product_hash` and, with `--env`, `fluid_env`):

```text
cost_center            cc42
fluid_domain           sales
fluid_layer            Gold
fluid_owner_team       data-engineering
fluid_product_id       sales.orders_dbx
fluid_product_name     Orders
fluid_product_version  1.0.0
fluid_version          0.7.5
system.certification_status  certified
```

Read back on a live workspace on 2026-11-04 (comments, product tags, column tags and `certified`, with an admin token). Not tried live: a non-admin identity holding only ASSIGN.

#### Comments on a dbt-written table

On a table a dbt build writes, the comments stay dbt's. Its `CREATE OR REPLACE` sets the table and column comments from the model (with `persist_docs`), so forge-cli sets none there. The product tags, the column tags and the certification are still set. `fluid validate` passes and, when the contract describes the table or a column, says so in a note. *(since 0.30.1, [forge-cli #876](https://github.com/Agenticstiger/forge-cli/pull/876))* A note asks nothing of you, so `--strict` passes. It is shown under "Validation Notes:" in the text output and under a `notes` key in the JSON output. Up to 0.30.0 it was a warning, and `--strict` failed on it. Captured:

```text
✅ Valid FLUID contract (schema v0.7.6)
Validation completed in 0.016s

Validation Notes:
=================
 1. exposes[0] (orders) is written by dbt, whose CREATE OR REPLACE sets the table and column comments: Unity Catalog shows the dbt model's descriptions (with persist_docs), not the contract's, so fluid apply sets none.
```

`fluid verify` checks no comment on such a table.

### Certification

*(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))*

Unity Catalog marks an asset as certified or deprecated with the system governed tag `system.certification_status`. forge-cli sets it on each Databricks table from the contract:

| Value | When |
| --- | --- |
| `deprecated` | `lifecycle.state` is `deprecated`, on the expose, else on the product. |
| `certified` | The label `certification: certified` is on the expose, else on the product, and the state is not `deprecated`. |

- **A deprecated product is never shown as certified**, whatever its label.
- **The label is not also a plain tag.** It becomes the certification tag and no `certification` tag.
- **Any other value is refused** as `databricks-certification-invalid` (compared in lower case, so `Certified` passes as `certified`), unless the state is `deprecated`, which wins before the label is read. Unity Catalog's tag takes only `certified` and `deprecated`.
- **Scope.** *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* A `labels.certification` on the product certifies every Databricks table of the product. One on an expose certifies only that expose's table.
- **ASSIGN.** This tag is a system governed tag, so the deploy identity needs the ASSIGN permission on it, besides `APPLY TAG` on the table. That comes from Databricks' documentation and the SDK's `EntityTagAssignmentsAPI.create`. It was read back live with an admin token (2026-11-04); a non-admin identity holding only ASSIGN was not tried. The apply engine prints a note after the `tofu plan` summary, indented by two spaces, on a dry run too:

```text
  note: system.certification_status is set on main.sales.orders (certified): a system governed tag, so this identity needs the ASSIGN permission on it, which an account or workspace admin grants, or the tag assignment fails.
```

The text is the plugin's `plan_notices` output for the example contract, captured offline; the engine adds the `note: ` prefix and the indent.

### Column masks and row filters

*(since 0.27.0, [forge-cli #785](https://github.com/Agenticstiger/forge-cli/pull/785))*

`policy.authz.columnRestrictions` and `policy.authz.rowFilters` were refused on Databricks. They are now enforced by Unity Catalog itself: forge-cli creates SQL functions and binds them on the table with `ALTER TABLE ... SET ROW FILTER` and `ALTER COLUMN ... SET MASK`. The engine then rewrites a restricted principal's query, whichever tool sends it. The semantics are the ones GCP and AWS give the same fields, with the differences noted below.

```yaml
exposes:
  - exposeId: orders
    # binding and contract.schema as above, with a `region` column
    policy:
      authz:
        readers:
          - "group:data-analysts"
          - "group:contractors"
        columnRestrictions:
          - principal: group:data-analysts
            columns: [amount]
            access: mask
            mask: last_four        # last_four, first_four or nullify
          - principal: group:contractors
            columns: [amount, ordered_at]
            access: deny
        rowFilters:               # fluidVersion 0.7.6
          - principal: group:data-analysts
            where: "region = 'EMEA'"
```

*(since 0.54.0, `fluidVersion: "0.7.7"`)* An entry of `columnRestrictions[]` may write `tag` instead of `columns`, exactly one of the two: it covers every column of the expose's schema whose `tags` hold that word, and a column tagged later is covered at the next `fluid apply`. An entry with both or neither, a tag that no column carries or only a nested field carries, and a `tags` value that is not a list of words are refused.

#### Why `fluid apply` binds them, outside OpenTofu

The `databricks/databricks` provider (1.140.0) has no function resource and no mask or filter attribute on `databricks_sql_table` ([terraform-provider-databricks #4550](https://github.com/databricks/terraform-provider-databricks/issues/4550)). So the statements run on the SQL warehouse `DATABRICKS_WAREHOUSE_ID` names, through the SQL Statement Execution API, in two hooks `fluid apply` runs around `tofu apply`:

| Hook | Does |
| --- | --- |
| Before `tofu apply` | Binds the masks and filter on every table that already exists, so a grant the apply adds lands on a protected table. A filter that needs a column the apply adds is held, until the real one can bind, by a deny-all row filter. A failure here stops the run before `tofu apply`. |
| After `tofu apply` | Binds what is still missing, on the tables the apply created (empty at that moment), and drops what the contract no longer restricts. |

- **Only what differs runs.** The live bindings are read from the Tables API first, so a second apply executes no statement. `--mode dry-run` prints the statements and runs none.
- **Removed restrictions are dropped after the apply** (`DROP ROW FILTER`, `DROP MASK`). The apply prints it as an access-widening change. It is not gated by `--allow-data-loss`, since no data is lost. Only a filter or mask whose function carries this module's `fluid_` prefix is ever dropped.
- **A binding made by hand is never replaced silently.** Where the contract asks for a row filter or mask and the table has one whose function lacks the `fluid_` prefix, the run stops before any change, on any table, and names the table, the column and the live function. Remove it, or move its rule into the contract.
- **A failed `tofu apply` still binds.** A table the apply created, its grants and the dbt job that fills it can exist with no mask or filter. A bind-only pass runs before the apply's own error is raised: it binds what exists, closes what it cannot bind, skips a table that was never created and drops nothing. The run still exits with `opentofu_apply_failed`.
- **dbt rebuilds keep them.** Databricks documents that a row filter and masks survive the `CREATE OR REPLACE TABLE` a dbt build runs. This is not proven against a live workspace.
- **The `[databricks]` extra is needed at apply** for such a contract, and the run says so when it is missing: `pip install 'data-product-forge[databricks]'`.

#### `fluid generate iac` refuses such a contract

The module `fluid generate iac` writes holds no mask or filter, and a plain `tofu apply` of it would create the table and grant `SELECT` with none of them, exposing unmasked data to the principals the contract restricts. So it refuses, as `databricks-enforcement-outside-module`, before it writes a module:

- use `fluid apply`, which binds the masks and filters before it grants, and revokes access when it cannot (`--mode dry-run` shows the statements), or
- remove the restrictions from the contract.

`fluid apply`, `fluid plan` and `fluid validate` are unaffected.

#### What the functions are

Each function is created once, as `CREATE FUNCTION IF NOT EXISTS`, under a name that carries a hash of its definition: `fluid_rf_<table>_<hash8>` for the row filter and `fluid_mask_<table>_<column>_<hash8>` for a mask, in the table's schema. Unity Catalog refuses to replace a function a filter or mask uses, so a changed predicate or rule is a new function, bound in place of the old one, and the same contract always names the same function. A superseded function is dropped by `fluid apply` after the apply succeeds ([forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), since 0.27.0), when no table in the schema uses it and the run's identity owns it, and the run prints `dropped superseded function <name>`. Only `fluid_rf_<table>_…`, `fluid_mask_<table>_<column>_…` and deny-all functions of the contract's tables are candidates. A function owned by another identity, or by an owner that cannot be read, is left and printed as `left function <name>: …`. A `DROP` that fails prints `note: superseded function <name> was not dropped: …` and the apply still succeeds. When a schema's tables or functions cannot all be read, nothing in it is dropped. *(since 0.28.0, [forge-cli #835](https://github.com/Agenticstiger/forge-cli/pull/835))* `fluid apply --mode dry-run` now lists those drops and runs nothing. For each `fluid_` mask or row-filter function the clean-up would drop, it prints `would drop superseded function <name> (after the apply, if it succeeds)`, and `would leave function <name>: <why>` where it would leave one. It works out the list against the bindings the apply leaves, so a function bound now to a table the contract manages is listed as droppable when the contract no longer expects it. When a schema cannot be read, the dry run prints `note: orphan functions in <catalog>.<schema> not listed: ...`. This is from the code at v0.28.0 and was not run against a live workspace. *([forge-cli #873](https://github.com/Agenticstiger/forge-cli/pull/873), since 0.30.0)* In a schema the contract stops using, the functions go too, once no table uses them (see [A schema the contract stops using](#a-schema-the-contract-stops-using)).

The hashed name can be computed from the contract, so someone with `CREATE FUNCTION` on the schema could create it first with a body that returns the value unmasked. So after each create, and before any bind, forge-cli reads the function back. Its owner (the identity the run authenticates as), body, parameters and return type must be the expected ones, whitespace aside. A function that is not is never bound, and the run prints what differs.

#### What a restriction means

- **A denied column reads `NULL`.** Unity Catalog has no column-level grant, so `access: deny` becomes a mask that returns `NULL` (cast to the column's type) for the principal. The column stays listed in the table's schema.
- **A mask returns the value masked**: `last_four` is `XXXXX` and the last four characters, `first_four` the first four characters and `XXXXX`, `nullify` is `NULL`. A value of four characters or fewer is its SHA-256 in hex instead, and a `NULL` stays `NULL`, as on AWS. `last_four` and `first_four` need a string column (`string`, `varchar`, `char`); `nullify` takes any.
- **One mask per column**, the Unity Catalog limit, so the function combines every restriction on the column. A rule belongs to the principal that names it, not to the column: one principal may read a column `nullify`ed and another `last_four`ed (GCP and AWS refuse that). The function has one branch per rule, strictest first: deny, `nullify`, `first_four`, `last_four`. A member of several groups gets the strictest that matches, and everyone else reads the value.
- **One row filter per table.** A restricted principal's members read the union of the rows its principals' predicates select. A reader no filter names reads every row.
- **Identities are tested both ways.** Logical principals resolve through `binding.principals`, and every resolved identity is tested as a group and as the current user, `(is_account_group_member('<name>') OR current_user() = '<name>')`, whatever the principal's prefix. A `group:` principal may be mapped to a service principal's application id or a user's email, and a test of the wrong kind would match no one while the grant to that identity still applied. A name that is both a group and a user is restricted either way, which errs closed.

#### Row filter predicates

A predicate is contract text that becomes a function body, so it is never spliced in. It is parsed as one boolean expression (sqlglot, Databricks dialect), checked node by node against an allowlist, and written back from the tree with its columns re-quoted.

| Allowed | |
| --- | --- |
| Operators | comparisons, `AND`, `OR`, `NOT`, `IS [NOT] NULL`, `IN`, `BETWEEN`, `LIKE`, `ILIKE`, `+`, `-`, `*` |
| Values | literals, `CAST`, and the table's columns |
| Functions | `lower`, `upper`, `length`, `trim`, `coalesce`, `abs` |

Anything else is refused as `databricks-row-filter-invalid`: a `;`, a comment, a subquery, a session function such as `current_user()`, a column the table does not have, and a predicate that reads no column.

#### If a bind fails

A mask or filter that cannot be bound must not leave the table readable. After a failed bind, including a failed read of the table, forge-cli closes it in order:

1. **A deny-all row filter** is bound for the restricted identities (a zero-column function, `RETURN NOT <any restricted identity>`, content-hashed and checked like the others). It blocks them whatever grant path gives them the table: a group they are also in, a schema or catalog grant.
2. **If that cannot be bound**, or would replace a row filter this module did not create, `SELECT` (and `ALL PRIVILEGES`) on the table is revoked from every grantee but its owner, listed through the permissions API.
3. **Paths it cannot close are named.** A grant inherited from the schema or the catalog is not one a table-level `REVOKE` reaches. The run lists each with the statement to run.

The lock leaves the table's owner and the identity of the run alone: revoking from the run's own identity would lock it out of the table it has to repair. When the owner is unreadable the message says so. When the contract restricts the owner or the run's identity, the message names that as an open path, with the `ALTER TABLE … OWNER TO` statement to run, since an owner reads its table whatever is revoked ([forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), since 0.27.0).

The message says exactly what was done, and the run exits non-zero (`databricks-enforcement-failed`). Fix the cause and run `fluid apply` again: it binds first, replacing a deny-all filter, and grants again afterwards.

#### A job that writes a table not yet protected

A dbt job that writes a restricted table must not fill it before it is bound. When the table is missing, a binding is missing or differs, a bound function is not the expected one, or the live state cannot be read, the job is created with `pause_status: PAUSED` on its schedule or continuous block, and the apply says so:

```text
job 'fluid sales.orders_dbx transform' is created paused (pause_status PAUSED): it writes main.sales.orders, whose masks and row filter are not bound yet, and a run before that would fill an unprotected table. The next fluid apply, once they are bound, starts its schedule; an explicit run-now works meanwhile.
```

The next `fluid apply`, once the bindings match, unpauses it in place, with no drift from unpausing it by hand. A manual job has no trigger to pause. `fluid validate` and the pure compile never read the workspace.

*(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* Under `--mode amend-and-build`, the run the apply starts (see [Running the job from `fluid apply`](#running-the-job-from-fluid-apply)) comes after the bindings, so it fills a protected table. It leaves the job paused: the next `fluid apply` unpauses the schedule, as above.

#### What masks and filters refuse

Refused rather than dropped, since a table applied without them would be readable without what the contract promises:

| Refusal | Why |
| --- | --- |
| `databricks-column-allow-unmapped`: `access: allow` | An allow list would hide the column from every reader it does not name, the owner and the pipelines included, and Unity Catalog has no column grant to express it. Use `deny` for the principals who must not read it, or `mask`. |
| `databricks-mask-type`: `last_four` or `first_four` on a non-string column | Those rules mask text. Mask a string column, or use `nullify`. |
| `databricks-principal-kind`: a principal with no prefix, or a `domain:` one | There is no Unity Catalog identity to test for. Write `group:<name>`, `user:<email>` or `serviceAccount:<name>` and map it in `binding.principals`. |
| `databricks-row-filter-invalid` | A predicate outside the allowlist above. |
| `databricks-enforcement-outside-module` | `fluid generate iac` (above). |
| `databricks-lakeflow-enforcement`: column restrictions or row filters on a table a lakeflow build writes | Lakeflow binds masks and row filters only in the pipeline's definition, which forge-cli does not write yet (see [Next to the pipeline's table](#next-to-the-pipeline-s-table)). |
| `databricks-governance-unmapped`: `policy.privacy.rowLevelPolicy`, `binding.governance` | Not mapped. ABAC policies are not; enforce access with grants and with `columnRestrictions` and `rowFilters`. |
| `databricks-governance-unmapped`: `policy.privacy.masking` on an expose that a DuckDB acquisition does not alone write | Landing-time masking is applied only by the acquisition runner, so an expose written by a dbt build or by no build would hold the unmasked values. Write it with a DuckDB acquisition build (see [Landing a DuckDB acquisition](#landing-a-duckdb-acquisition)), or remove the masking and use `columnRestrictions`. |

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* `fluid validate` and `fluid plan` give a note, not a refusal, for a masked expose on AWS, GCP and Snowflake. Databricks keeps refusing the declaration, as the `databricks-governance-unmapped` row above says.

`fluid verify` reads the bindings back into a `row_filter_masks` dimension (see [`fluid verify`](#fluid-verify)).

::: warning Not proven live
Proven against the in-process stand-in with a real `tofu` apply, with the function bodies evaluated in DuckDB. Not run against a live workspace: that `CREATE FUNCTION IF NOT EXISTS`, `SET ROW FILTER` (with `ON ()` as well) and `SET MASK` behave as the stand-in models them; that `SET` replaces a binding already on the table (if it does not, a changed predicate or the interim filter fails closed with the old binding in place); that a function's `routine_definition` is its body as written; that `current_user()` is a service principal's application id; and what a warehouse of each type enforces.
:::

### Retention

*(since 0.27.0, [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801))*

Nothing on Databricks deletes rows by age. What can make a retention promise true is the table's shape: a table rebuilt in full on every run holds no row older than the last run, except in its Delta history, the old data files Delta keeps for time travel. `VACUUM` removes those once they are older than the table's retention, and predictive optimization runs `VACUUM` on Unity Catalog managed tables. So `lifecycle.expire: true` is accepted when:

- **Every build that writes the expose rewrites the whole table.** That is a dbt build whose model for the table resolves to `materialized: table` and whose selection includes the model, or a DuckDB acquisition with `properties.source.mode: full_refresh`. forge-cli reads the dbt project to resolve the materialization as dbt does: the model's `config()` call beats its `config:` in a properties YAML, which beats `dbt_project.yml` by the most specific path, and the default is `view`. A value forge-cli cannot read statically (`var()`, a conditional `config()`) is refused, not guessed.
- **`lifecycle.retention` covers the Delta history.** It must be at least the larger of `delta.logRetentionDuration` (30 days by default) and `delta.deletedFileRetentionDuration` (7 days by default), so at least `P30D` unless the dbt model declares shorter values in its `tblproperties`. A year counts as 365 days and a month as 28, so a retention is never read as longer than it is.

forge-cli does not set those table properties, since dbt owns a dbt-written table's definition, and it does not check that the build runs often enough to stay inside the retention. That cadence is yours to keep.

| Refusal | Why |
| --- | --- |
| `databricks-retention-period` | No `lifecycle.retention`, or one that is not an ISO 8601 duration. |
| `databricks-retention-unmapped` | No build writes the expose, a build is neither dbt nor a DuckDB acquisition, or an acquisition sets no `properties.source.mode`: nothing says the table is rebuilt in full. |
| `databricks-retention-incremental` | A dbt model materialized `incremental` or `snapshot`, or an acquisition whose source mode is not `full_refresh`: earlier rows stay, and a Delta history limit cannot expire them. |
| `databricks-retention-not-table` | A dbt model materialized as anything but `table` (dbt's default is `view`). |
| `databricks-retention-dbt-unresolved` | The dbt project is a Git URL, cannot be found, or the model's materialization or `tblproperties` cannot be read. Point `repository` at a local project. |
| `databricks-retention-not-selected` | The build's `properties.model` or `properties.select` does not include the model, or selects it only through graph operators, tags, configs or state that forge-cli cannot evaluate. Select it by name. |
| `databricks-retention-too-short` | `lifecycle.retention` is shorter than the history. The message names the whole day count that covers it. |

`fluid verify` is the gate on the live table, in a `retention` dimension (see [`fluid verify`](#fluid-verify)).

## Data quality monitoring

*(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))*

An expose that states a freshness or completeness SLO turns on Databricks data quality monitoring (formerly anomaly detection) for the schema the product owns. Databricks then scans the schema's tables on serverless compute, shows each table's result as its Quality indicator in Catalog Explorer, and writes every scan to `system.data_quality_monitoring.table_results` ([Databricks' docs](https://docs.databricks.com/aws/en/data-quality-monitoring/anomaly-detection/)). There is no new contract field: the SLO fields turn it on, and one field turns it off.

### What turns it on

Any one of these on a Databricks expose:

| Field | Turns it on when |
| --- | --- |
| `qos.freshnessSLO` | It is set. |
| `qos.completenessTarget` | It is set, `0` included. |
| `observability.defaultSLIs.freshness` or `observability.defaultSLIs.completeness` | The block is there, and neither it nor `defaultSLIs` says `enabled: false`. A `latency` block does not count. |
| `contract.dq.rules[]` | An entry's `type` is `freshness`, `completeness` or `anomaly_detection`. |

`contract.dq.monitoring.enabled: false` turns it off for that expose, whatever SLOs it states. `enabled: true` on its own turns nothing on. A table a [Lakeflow pipeline](#lakeflow-pipelines) publishes is not monitored, and `fluid validate` warns when its expose asks through `qos` or `observability`.

```yaml
exposes:
  - exposeId: orders
    # binding and contract.schema as in the minimal contract
    qos:
      freshnessSLO: PT6H
      completenessTarget: 0.98
  - exposeId: refunds
    # bound to main.sales.refunds, in the same schema, and states no SLO
```

To keep an expose unwatched, whatever it states:

```yaml
    contract:
      # schema as above
      dq:
        monitoring:
          enabled: false
```

**The SLO values are not thresholds.** Databricks learns each table's bounds from the table's own history. Freshness flags a commit that comes unusually late for that table, and completeness flags fewer rows in the last 24 hours than its history predicts. The monitor takes no threshold: in the pinned provider (`databricks/databricks` 1.140.0), its anomaly detection settings hold only the list of tables it excludes. So `PT6H` and `0.98` choose which tables are watched, and are not the bounds Databricks checks. The apply says so (below). On a watched expose, a `contract.dq.monitoring.window` other than one day (`P1D`, or `PT24H`) is not applied either, and `fluid validate` warns about it. With `window: PT1H` on `orders`:

```text
✅ Valid FLUID contract (schema v0.7.5)
⚠️  1 warning(s)
Validation completed in 0.171s

Validation Warnings:
====================
 1. exposes[0] (orders): contract.dq.monitoring.window PT1H is not applied. Databricks data quality monitoring counts a table's rows over the last 24 hours and judges its freshness against the table's own commit history. Set it to P1D, or remove it.
```

### What `fluid apply` creates

One `databricks_data_quality_monitor` on each schema the product owns, when at least one of the product's tables in it asks:

- **It is on the schema** (`object_type = "schema"`), which it names by the schema's `schema_id`. The product's tables in the schema that do not ask (no SLO, or `enabled: false`) are excluded by name. A table in the schema that the contract does not declare is not excluded, so it is scanned too.
- **It comes after the schema's tables.** Turning it on starts a scan, and Databricks documents that a table the first scan skips can wait up to two weeks for its indicator.
- **No table that asks, no monitor.** A contract that states no such SLO gets the module it always did.

For the two exposes above, the module `fluid generate iac` writes holds this resource:

```json
"databricks_data_quality_monitor": {
  "sales_orders_dbx_main_sales": {
    "anomaly_detection_config": {
      "excluded_table_full_names": [
        "main.sales.refunds"
      ]
    },
    "depends_on": [
      "databricks_sql_table.sales_orders_dbx_main_sales_orders",
      "databricks_sql_table.sales_orders_dbx_main_sales_refunds"
    ],
    "object_id": "${databricks_schema.sales_orders_dbx_main_sales.schema_id}",
    "object_type": "schema"
  }
}
```

The apply engine prints a note after the `tofu plan` summary, on a dry run too:

```text
  note: data quality monitoring is on for schema main.sales (watched: main.sales.orders; excluded: main.sales.refunds). Databricks learns each table's freshness and completeness bounds from its history, not from the contract's SLO values; it scans on serverless compute billed as DATA_QUALITY_MONITORING and shows the result as the table's Quality indicator in Catalog Explorer. system.data_quality_monitoring.table_results holds every scan (account admins only, unless they grant SELECT). contract.dq.monitoring.enabled: false turns it off for an expose.
```

The text is the plugin's `plan_notices` output for the example contract, captured offline; the engine adds the `note: ` prefix and the indent.

### Where the results show

- **Catalog Explorer.** The table's Overview shows its Quality indicator, which Databricks' docs call the health indicator. A newly watched table shows `Training` until Databricks has learned enough of its history, then `Healthy` or `Unhealthy`. An excluded table shows `Excluded`, with the reason `User Configured`. The docs also list `Error` and `Not enabled`. Seeing the indicator takes `SELECT` on the table or `BROWSE` on its catalog.
- **`system.data_quality_monitoring.table_results`.** One row per table and scan. By default only account admins can read it, and they can grant others access.

On a live Free Edition workspace on 2026-11-12, a monitor's first scan took about 8 minutes. After the apply, `table_results` held the watched table as `Training`, with freshness and completeness `Unknown` (`RECENTLY_CREATED`), and no row for the excluded one. A result past `Training` was not reached in that run.

The monitor itself notifies no one: the pinned provider's anomaly detection settings have no alerts (the resource's `notification_settings` belong to data profiling, a separate feature forge-cli does not use). *(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* forge-cli adds an alert of its own that emails the contract's owner: see [Emailing the owner](#emailing-the-owner). `fluid verify` does not check the monitor, and checks that alert.

### Emailing the owner

*(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* Each expose that turns monitoring on, in a contract with `metadata.owner.email`, gets one `databricks_alert_v2`, a Databricks SQL alert. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* Its name is `fluid <catalog>.<schema>.<table> data quality`. Through 0.45.0 it was `fluid <product id>: <exposeId> data quality` (see [Object names and two deployments](#object-names-and-two-deployments)). No contract field is added: whatever turns the monitor on ([above](#what-turns-it-on)) turns the alert on, and `contract.dq.monitoring.enabled: false` turns both off.

- **What it reads.** Every hour (UTC) it reads the table's latest verdict in `system.data_quality_monitoring.table_results` and counts it when it is `Unhealthy`. An expose that asks for freshness only watches `freshness.status`, one that asks for completeness only watches `completeness.status`, and any other watches the table's `status`. The query selects names and verdicts only, never the sample values that table also holds, so no data goes out in an email.
- **Who it tells.** Only `metadata.owner.email`, as the alert's one user recipient. It emails when the verdict turns `Unhealthy`, again once a day while the table stays so, and once more on recovery.
- **An empty result is an error.** The query is a `count(*)`, which always returns one row, so an empty result means the query is broken. The alert is set to `empty_result_state: ERROR` on purpose, so it reports an error and never counts as healthy.

For an `orders` expose that states `qos.freshnessSLO: PT6H` and no `completenessTarget`, in a contract whose `metadata.owner.email` is a workspace user, `fluid generate iac` writes this resource. (With a completeness target as well, the query reads `status` instead of `freshness.status`, and the summary says `data quality is unhealthy`.)

```json
"databricks_alert_v2": {
  "sales_orders_dbx_main_sales_orders": {
    "custom_summary": "sales.orders_dbx orders: main.sales.orders freshness is unhealthy",
    "display_name": "fluid main.sales.orders data quality",
    "evaluation": {
      "comparison_operator": "GREATER_THAN",
      "empty_result_state": "ERROR",
      "notification": {
        "notify_on_ok": true,
        "retrigger_seconds": 86400,
        "subscriptions": [{ "user_email": "owner@example.com" }]
      },
      "source": { "name": "unhealthy" },
      "threshold": { "value": { "double_value": 0 } }
    },
    "query_text": "SELECT count(*) AS unhealthy FROM (\n  SELECT freshness.status AS verdict,\n    ROW_NUMBER() OVER (PARTITION BY table_id ORDER BY event_time DESC) AS latest\n  FROM system.data_quality_monitoring.table_results\n  WHERE catalog_name = 'main' AND schema_name = 'sales' AND table_name = 'orders'\n) WHERE latest = 1 AND verdict = 'Unhealthy'",
    "schedule": {
      "pause_status": "UNPAUSED",
      "quartz_cron_schedule": "0 0 * * * ?",
      "timezone_id": "UTC"
    },
    "warehouse_id": "<DATABRICKS_WAREHOUSE_ID>"
  }
}
```

**The alert runs as the identity that applies it.** `system.data_quality_monitoring.table_results` is readable by account admins until they grant it, and forge-cli never grants on `system`. So the identity needs, from an account admin, `USE CATALOG` on the catalog `system`, `USE SCHEMA` on `system.data_quality_monitoring` and `SELECT` on the results table. The apply prints the statements after the plan summary:

```text
  note: owner breach alerts for orders: every hour each reads its table's latest verdict in system.data_quality_monitoring.table_results and emails metadata.owner.email when it is Unhealthy (again daily while it stays so, and on recovery). The alerts run as this apply's identity, which needs, from an account admin: GRANT USE CATALOG ON CATALOG system TO `<identity>`; GRANT USE SCHEMA ON SCHEMA system.data_quality_monitoring TO `<identity>`; GRANT SELECT ON TABLE system.data_quality_monitoring.table_results TO `<identity>`. forge-cli never grants on system. metadata.owner.email must be a user of this workspace, or Databricks refuses the alert. fluid verify reports an alert that cannot evaluate.
```

**The owner address must be a user of the workspace.** When Databricks refuses the alert because it is not, `fluid apply` fails with `opentofu_apply_failed` and these two suggestions, among the engine's own:

```text
Databricks refused the owner breach alert. Its recipient must be a user of this workspace (Settings > Identity and access > Users): add metadata.owner.email there, or set it to an address that is one.
Or turn monitoring and its alert off for the expose: set contract.dq.monitoring.enabled: false, then re-run fluid apply.
```

An address that cannot receive mail (a control character, or not one address) is refused at `fluid validate` and apply as `databricks-alert-owner-email`, and the message never shows the address. It is refused only where something would send to it: an expose that turns monitoring on, or a dbt job build with no `notifications`. `fluid generate iac` refuses a product id or `exposeId` with a control character as `databricks-alert-name`, since both reach the alert's name and the email's subject; `fluid apply` and `fluid validate` refuse it earlier, as an id the schema does not allow. With monitoring on and no `metadata.owner.email`, `fluid validate` warns and no alert is made:

```text
 1. exposes[0] (orders): data quality monitoring is on, and metadata.owner.email is not set, so no one is emailed when Databricks judges the table unhealthy. Set it to an address that is a user of this workspace.
```

**`observability.onBreach`.** Before, an entry on a Databricks expose validated and did nothing. Now an entry that emails `metadata.owner.email` is mapped onto the alert, and its `severity` goes into the alert's summary (`[critical] ...`, the highest one wins). Every other entry is refused as `databricks-alert-recipient`, naming its index, so nothing is dropped:

| An `onBreach` entry | Result |
| --- | --- |
| `type: email`, `target` is `metadata.owner.email` (any case) | Mapped. |
| `type: email` to another address | Refused: `exposes[0] (orders) observability.onBreach[0] emails an address that is not metadata.owner.email. On Databricks a breach alert goes to the product's owner only.` The fix: set the target to `metadata.owner.email`, or remove the entry. |
| `slack`, `webhook`, `pagerduty` or `custom` | Refused: `exposes[0] (orders) observability.onBreach[1] is a slack alert. On Databricks the owner is emailed (metadata.owner.email); a channel such as Slack, a webhook or PagerDuty would need a notification destination a workspace admin creates, which the contract cannot name.` The fix: remove the entry, since the owner alert needs no `onBreach` entry. |
| An expose nothing watches (monitoring is not on for it, or `contract.dq.monitoring.enabled: false`) | Refused, even when the entry emails the owner: `observability.onBreach[0] asks for a breach email, and nothing on the expose is watched: it sets no freshness or completeness SLO, or turns monitoring off.` Turn monitoring on, for example with `qos.freshnessSLO`, or remove the entry. |
| An expose a Lakeflow pipeline creates | Refused, whatever the entry says: the pipeline creates the table after the apply, so monitoring and its alert leave it out. |

**Removing it** (the expose stops asking for monitoring, or the owner address goes) deletes the alert's definition and no data, so it needs no `--allow-data-loss`. The provider moves the alert to Databricks' trash, which keeps it for 30 days.

**An alert in the workspace trash.** *(since 0.45.0, [forge-cli #1175](https://github.com/Agenticstiger/forge-cli/pull/1175))* An owner alert someone deleted in the workspace goes to the trash, where Databricks keeps it for 30 days and still returns it. Before each plan, `fluid apply` and `fluid plan --tofu` read each owner alert in the state as the apply's identity and drop a trashed one from the OpenTofu state, with a line that names its address:

```text
  trashed:     databricks_alert_v2.<name> is in the trash: dropped from the state, so this plan creates it again
```

When the contract no longer asks for the alert, the line ends `; the contract no longer asks for it`.

The plan then creates the alert again, or leaves it in the trash when the contract no longer asks for it. The trashed copy stays in the trash. Three things follow:

- `fluid plan --tofu` writes the state before it saves its plan.
- `--mode dry-run` writes no state. It says what the apply will drop (`fluid apply drops it from the state and creates it again`, or `fluid apply drops it from the state instead of deleting it` when the contract no longer asks for the alert) and the plan still counts the trashed alert.
- A state that refuses the write stops the run before anything is planned, with the `tofu state rm` command to run. Without `databricks-sdk`, or when the read fails, the alert is left as it was, with a note. An alert Databricks no longer finds at all is left to the provider's own refresh.

`fluid apply` of a plan made with `fluid plan --tofu` applies the saved plan and makes no plan of its own, so it drops nothing. If an alert was trashed after the plan was saved and the plan changes or removes it, that apply fails, and its hint ends: `For a saved plan, run fluid plan --tofu again.` Make the plan again with `fluid plan --tofu` and apply that.

Do not restore the trashed copy after the apply has created the alert again. That leaves two alerts of the same name, and `fluid verify` fails it: `Keep the one in the apply's state and delete the others`.

**Known issue in 0.44.0: an alert in the workspace trash blocks `fluid apply`.** The Databricks Terraform provider still reads a trashed `databricks_alert_v2` as present. `fluid verify --strict` then reports the alert missing, while `fluid apply` does not recreate it and cannot change or remove it: the apply fails with `failed to delete alert_v2` (`Alert <id> is already trashed`) or `failed to update alert_v2`. Delete the alert permanently with `DELETE /api/2.0/alerts/<id>?purge=true` (the id is in the error), then run `fluid apply`, which recreates it. *(since 0.45.0, [forge-cli #1175](https://github.com/Agenticstiger/forge-cli/pull/1175))* 0.45.0 fixes it. The workaround stays valid for 0.44.0.

### What it costs

The scans run on serverless compute, billed as `DATA_QUALITY_MONITORING`, as often as each table is updated, starting with a first scan when monitoring is turned on. Databricks Free Edition runs it, and the scans use the workspace's serverless compute, so expect them to count toward its daily compute quota. A Free Edition workspace over the quota stops all compute for the rest of the day, so on Free Edition, opt out the products you do not need watched. What the scans cost was not measured: `system.billing.usage` showed no `DATA_QUALITY_MONITORING` row within the live session, and its rows can lag the scans by hours.

### Adopting, removing and refusing

- **An existing monitor is adopted, not created over.** A monitor already on the schema, turned on in Catalog Explorer or through the API, would make a second create fail (`RESOURCE_ALREADY_EXISTS`). So `fluid apply` imports it by `schema,<schema_id>`, once the schema itself is in state, and prints `brownfield:  adopted N pre-existing resource(s) into state`. From then on the contract decides what it excludes: the same apply updates the list in place when it differs. The module `fluid generate iac` writes holds no import for it, since that id is known only from the schema's state.
- **Removing it is not gated.** When no table in the schema asks any more (an opt-out, dropped SLOs, a removed expose), the apply deletes the monitor. Its hidden scan job and what it has learned go with it, never table data, so it needs no `--allow-data-loss`. The apply prints it after the plan summary, with any job or file it removes. (When the plan's output does not name every removal, the gate fails closed: every removal counts, and the line is not printed.) Captured against the in-process stand-in, after `enabled: false` on the only watched expose:

  ```text
    tofu plan: +0 ~0 -1
    1 job(s), workspace file(s), folder(s) or data quality monitor(s) removed (no table data lost; not gated; a job's run history and what a monitor has learned go with them): databricks_data_quality_monitor.dbx_fake_orders_main_sales
  ```

  When the schema goes as well, the monitor is deleted first.
- **A refused monitor fails the apply, after the tables.** Databricks documents that monitoring needs serverless compute in the workspace and `MANAGE` on the schema or its catalog (the schema's owner has it). When Databricks refuses the create, the tables are already in place, since they come first: fix the cause or opt out, and run `fluid apply` again. The run fails with `opentofu_apply_failed`, and the suggestions say what monitoring needs and how to turn it off. *(since 0.48.0)* When forge-cli chose the OpenTofu data directory, the `tofu state list` suggestion below ends with `(with TF_DATA_DIR=<that directory> set)`. Captured against the stand-in, which refused the create with `feature not enabled`:

  ```text
  ❌ opentofu_apply_failed  [ERR_OPENTOFU_APPLY_FAILED]
    error: failed to create data_quality_monitor (databricks_data_quality_monitor.dbx_fake_orders_main_sales)
    resource: databricks_data_quality_monitor.dbx_fake_orders_main_sales
    detail: feature not enabled

  💡 Suggestions:
    • OpenTofu records state as it goes, so resources created before the failure are normally tracked
    • Fix the cause named above, then re-run 'fluid apply' to continue
    • Re-run with --debug to see the raw tofu output
    • Databricks refused the data quality monitor on this schema; the schema's tables are in place (they come first). Monitoring needs a Unity Catalog workspace with serverless compute, and MANAGE on the schema for this identity (its owner has it).
    • Or turn it off for the expose: set contract.dq.monitoring.enabled: false, then re-run fluid apply.
    • To see what exists, run 'tofu state list' in .fluid/iac/databricks/dbx_fake_orders
  ```

::: warning Proven live on one run
Proven against the in-process stand-in with a real `tofu` and provider 1.140.0, and on a live Free Edition workspace on 2026-11-12 (`HONESTLY_TESTED.md`, the 2026-11-12 data quality monitoring row), in a scratch catalog dropped afterwards. Live, a two-table product applied with its monitor and a second plan was empty, and Catalog Explorer showed `Training` on the watched table and `Excluded` on the other. A monitor made through the REST API was adopted. When the excluded table started to ask too, the monitor was updated in place and its exclusion list emptied. Opting out deleted the monitor without the gate. Not tried live: a result past `Training`, the cost, a workspace or identity Databricks refuses (proven against the stand-in only), and alerts.
:::

## Metric views

*([forge-cli #865](https://github.com/Agenticstiger/forge-cli/pull/865), since 0.30.0)*

An expose with a `semantics` block gets a Unity Catalog [metric view](https://docs.databricks.com/aws/en/metric-views/) beside its table, named `<catalog>.<schema>.<table>_semantic_model`. Genie, AI/BI dashboards and SQL then read the contract's measures and metrics as Databricks' own, defined once:

```sql
SELECT region, MEASURE(revenue), MEASURE(revenue_per_order)
FROM main.sales.orders_semantic_model
GROUP BY ALL
```

The view takes its table's name, not `semantics.name`, and stays in the table's schema, which the product owns.

*(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* A table a [Lakeflow pipeline](#lakeflow-pipelines) publishes gets no metric view yet, and `fluid validate` warns when its expose has `semantics` (see [Next to the pipeline's table](#next-to-the-pipeline-s-table)).

The [minimal contract](#a-minimal-contract), with a `region` column and a semantics block:

```yaml
exposes:
  - exposeId: orders
    # binding and policy as above
    contract:
      schema:
        # order_id, amount and ordered_at as above, then:
        - name: region
          type: string
          businessName: Sales region
          labels:
            synonyms: territory; market
    semantics:
      name: orders
      description: Orders, as the shop counts them.
      entities:
        - name: order
          type: primary
          expr: order_id
      dimensions:
        - name: region
          type: categorical
        - name: order_day
          type: time
          expr: ordered_at
          typeParams:
            timeGranularity: day
      measures:
        - name: revenue
          agg: sum
          expr: amount
        - name: order_count
          agg: count_distinct
          expr: order_id
      metrics:
        - name: emea_revenue
          type: simple
          measure: revenue
          filter: "region = 'EMEA'"
        - name: revenue_per_order
          type: ratio
          numerator: revenue
          denominator: order_count
      labels:
        ai-synonyms: sales; bookings
```

`fluid apply` creates the view with this definition, which is what forge-cli writes for the block above:

```yaml
version: 1.1
comment: |-
  Orders, as the shop counts them.

  Synonyms: sales; bookings.
source: main.sales.orders
dimensions:
- name: order_id
  expr: source.order_id
- name: region
  expr: source.region
  display_name: Sales region
  synonyms:
  - territory
  - market
- name: order_day
  expr: DATE_TRUNC('DAY', source.ordered_at)
measures:
- name: revenue
  expr: SUM(source.amount)
- name: order_count
  expr: COUNT(DISTINCT source.order_id)
- name: emea_revenue
  expr: SUM(source.amount) FILTER (WHERE source.region = 'EMEA')
- name: revenue_per_order
  expr: MEASURE(revenue) / NULLIF(MEASURE(order_count), 0)
```

### What maps to what

| In `semantics` | In the metric view |
| --- | --- |
| `entities[]` | A dimension. It takes its key column's name when the key is a column (`order_id` above), and the entity's own name when the key is an expression. An entity whose key is a single name that is no column of the table is left out, with a `fluid validate` warning: an entity is a join key, and a metric view holds no join. |
| `dimensions[]`, categorical | A dimension. |
| `dimensions[]`, time | A dimension at its `typeParams.timeGranularity`. A `DATE` at `day` stays as it is, a coarser grain on a `DATE` becomes `TRUNC(<column>, '<GRAIN>')`, and anything else becomes `DATE_TRUNC('<GRAIN>', <column>)`. |
| `measures[]` | A measure: `SUM`, `AVG`, `COUNT`, `MIN`, `MAX` or `MEDIAN` by its `agg`, `count_distinct` as `COUNT(DISTINCT ...)`, and `percentile` as `PERCENTILE_CONT(<p>) WITHIN GROUP (ORDER BY ...)`, or `PERCENTILE_DISC` with `aggParams.useDiscretePercentile`. `<p>` is `aggParams.percentile`, 0.5 by default. |
| `measures[].nonAdditiveDimension` | A window measure, ordered by that time dimension with `range: current`: `semiadditive: last` for `windowChoice: max`, and `first` for `min`, the default. |
| `metrics[]`, simple | Its measure's aggregate, with the metric's `filter` as `FILTER (WHERE ...)`. Over a non-additive measure, it keeps the measure's window. One with its measure's name and no filter is that measure. |
| `metrics[]`, ratio | `MEASURE(<numerator>) / NULLIF(MEASURE(<denominator>), 0)`, so a zero denominator reads `NULL`. Without `numerator` and `denominator`, the first two `inputMetrics` are used. |
| `description` | The view's comment is `semantics.description`, else the expose's. A dimension's comment is its own description, else its column's. A measure's or a metric's comment is its own description. |
| A column's `businessName` and `labels.synonyms` | The `display_name` and `synonyms` of the dimension over that column. Synonyms are `;`-separated, at most 10. |
| `labels.ai-synonyms`, `labels.ai-instructions` | Added to the view's comment, as `Synonyms: ...` and `Instructions: ...`. |

Every column an expression names, bare or as `<table>.<column>`, is written `source.<column>`. A metric view reads a bare name as one of its own fields or measures before a column (measured on Databricks SQL 2026.45), so a dimension named like a column would otherwise change the measures that read it. A name that is no column stays as written. An entity and a dimension with the same name and the same expression are one field.

Not carried: `aggTimeDimension` and `defaultAggTimeDimension` (MetricFlow's `metric_time`, which a metric view has no counterpart for), `createMetric`, a metric's `owner`, the model's `tags`, and `labels.ai-example-questions`, which the product's Genie space reads as its sample questions.

### Who can read it

- **Exactly the table's readers.** `SELECT` on the view goes to each principal the contract lets read the table. `SELECT` and `ALL PRIVILEGES` are revoked from anyone else, except the view's owner and the deploying identity.
- **Revokes come first.** They run before `tofu apply`, and first again after it, so no failure leaves a removed reader able to read.
- **The table's row filter still applies.** A query through the view was filtered by it, measured on Free Edition with the deploying user's token, not as a reader. Masks through a view were not measured.
- **A view reads its table with its owner's rights.** So when a restricted table's masks or row filter cannot be bound after `tofu apply`, `SELECT` and `ALL PRIVILEGES` on the views over every table with masks or a row filter are revoked before the run fails, from everyone but the view's owner and the deploying identity, its readers included.

### Why `fluid apply` creates it, outside OpenTofu

The `databricks/databricks` provider has no metric view resource ([terraform-provider-databricks #4827](https://github.com/databricks/terraform-provider-databricks/issues/4827)). So the view's statements run on the SQL warehouse `DATABRICKS_WAREHOUSE_ID` names, in the same two hooks around `tofu apply` as the [masks and row filters](#column-masks-and-row-filters):

| Hook | Does |
| --- | --- |
| Before `tofu apply` | Stops the run when an object this module did not create holds a view's name: a table, a view without this product's `fluid.product_id` property, or a view another identity owns. Revokes the readers the contract no longer names. Drops this product's views that the contract no longer declares, in the schemas its tables are in: a view named `*_semantic_model` that carries this product's `fluid.product_id` and that the deploying identity owns. Any other is left, with a `left metric view <name>: ...` line. In a schema the saved plan destroys, it drops this product's views over the tables the plan destroys or that no longer exist (see [A schema the contract stops using](#a-schema-the-contract-stops-using)). |
| After `tofu apply` | `CREATE VIEW ... WITH METRICS LANGUAGE YAML` when the view is missing, or `ALTER VIEW ... AS` when its definition changed. Then the grants. |

- **Only what differs runs.** The view carries `fluid.product_id`, `fluid.expose_id` and a digest of its definition as table properties. When the digest and the stored definition match, nothing runs, so a second apply executes no statement.
- **Never `CREATE OR REPLACE`.** Measured live, a replace drops the view's grants and makes the replacer its owner. `ALTER VIEW ... AS` keeps both.
- **Another environment keeps its own view.** A view is dropped only in the schemas this contract's tables are in, and in those the saved plan destroys, which this environment's own OpenTofu state holds. A staging copy of the product, with the same id in another schema of the catalog, keeps its view: its schema is in neither. The run prints `dropped metric view <name>` for a view dropped in a schema the contract still names, and `done: drop metric view <name>: <why>` in one the plan destroys.
- **`--mode dry-run` prints what would run, and runs none of it.** The `CREATE VIEW`, or the `ALTER VIEW` and the digest it records, is printed under an `after apply:` line. Each revoke and each drop is a `before apply:` line, and each grant an `after apply:` line, naming the principal or the view without the SQL. It says `unchanged` for a definition that would not change and `REFUSED before the apply: <why>` for a name another object holds. Without `databricks-sdk`, or when the client cannot be created, it cannot read the live state: it marks each view `(live state not read)` and lists no drops.
- **`fluid diff` reports it.** The report it writes (`--out`) lists the view as a `databricks_metric_view` action. Its terminal output and `fluid plan` do not show the view.
- **`fluid generate iac` writes no view.** The module holds none, so a module applied by hand creates no metric view.
- **The `[databricks]` extra is needed at apply**, as for masks: `pip install 'data-product-forge[databricks]'`. Without it, a contract that declares a view is refused before `tofu apply`.
- **The product's Genie space lists it.** *([forge-cli #863](https://github.com/Agenticstiger/forge-cli/pull/863), since 0.30.0)* With `extensions.databricksGenie`, the space is converged after the metric views, so the first apply already shows the view beside its table.

### If a statement fails

A statement that fails after `tofu apply` fails the run with `databricks-metric-view-failed` (event `opentofu_access_enforcement_failed`), naming the view and what failed. The tables and grants the apply made stay, and the next apply converges the view. The deploying identity needs `CREATE TABLE` and `USE SCHEMA` on the schema, `SELECT` on the table and `CAN USE` on the warehouse.

### What metric views refuse

`fluid validate` refuses, for a Databricks binding, what metric view YAML cannot express, rather than approximate it. Among others:

- a derived metric (its `expr` names other metrics, which a metric view reads only through `MEASURE()`), a ratio with a `filter`, and a metric type other than `simple` or `ratio`;
- a `nonAdditiveDimension` that is not a time dimension of the model, and an `hour` or `minute` grain on a `DATE`;
- two fields or measures with one name (they share one namespace, case aside), and a dimension, measure or metric named `source`;
- a dimension or measure whose `expr` is a single name that is no column of the table, and a bare name that is no column but names one of the model's dimensions or measures;
- a dimension, measure or metric name that is not a plain identifier, a simple metric over a measure the model does not declare, a ratio over an unknown or circular input, and an invalid `aggParams.percentile`;
- an expression outside the SQL allowlist (a statement keyword, a comment, `;` or `$`), an unclosed quote, and unbalanced parentheses;
- a call that would lend the view owner's rights to its readers: `secret()`, `http_request()`, `ai_*()`, `read_*()`, reflection, identity functions such as `current_user()` and `is_member()`, `IDENTIFIER()`, and a function named with quotes or a qualifier;
- more than 10 distinct synonyms on a field (case aside), and a synonym or display name over 255 characters;
- `$$` or `${` in a description, a synonym, a display name or an `ai-*` label, and `$$`, `${` or a control character in the contract id or an `exposeId`;
- a table named like another table's view (`<table>_semantic_model`).

A derived metric, for example:

```text
 1. exposes[0] (orders) semantics.metrics[2] (revenue_growth) is a derived metric: its expr names other metrics, which a metric view reads only through MEASURE(), and forge-cli does not rewrite the expression, so it is refused rather than approximated. Express it as a ratio of two metrics, or remove it for Databricks.
```

A `semantics` block with nothing to compile, such as labels alone, makes no view, and `fluid validate` warns that it does not.

A misspelt column inside a longer expression or a filter (`amountt * 2`, say) is not caught here. Databricks refuses it when it creates the view, after `tofu apply`, and the run fails (see [If a statement fails](#if-a-statement-fails)).

## Genie spaces

*(since 0.30.0, [forge-cli #863](https://github.com/Agenticstiger/forge-cli/pull/863))*

A contract opts in to a Databricks AI/BI [Genie](https://docs.databricks.com/aws/en/genie/) space with `extensions.databricksGenie`, an empty mapping or one with a `title` and a `parentPath`:

```yaml
extensions:
  databricksGenie:
    title: Library books
```

`fluid apply` then gives the product one space, where people ask its example questions in natural language. It holds the product's Databricks tables and every [metric view](#metric-views) whose source is one of those tables. The metric views are read from Unity Catalog at apply time, so one is used as soon as it exists, whoever made it. The space is made after the metric views. For several products in one space, see [`fluid genie`](../cli/genie.md).

What the space holds, from the contract:

- **Sample questions:** each expose's `semantics.labels.ai-example-questions`, separated by `|`.
- **The tables:** each with its description and, for each column, its description, business definition, allowed values (an `enum` validation rule), range, example (left out for a column that is not public, internal or none, which gets its sensitivity instead) and synonyms (`businessName`, `labels.synonyms`). Genie learns the values from the contract, and does not sample the data.
- **One instruction:** the expose's `semantics.labels.ai-instructions` and `ai-synonyms`, the grain, the key, the time dimension, the non-additive rule of the measures, each metric as the product defines it, the products it is built from (`consumes`), the expose's `policy.agentPolicy`, its classification and how access works.
- **Measures:** each simple metric as SQL, when the space holds one table.

### Who can ask

Genie runs each query as the person asking, under that person's own Unity Catalog grants, so column masks and row filters apply. A space never widens access:

- Prompt matching (format assistance and entity matching) is never turned on, because it samples column values with the author's permission and shows them to everyone in the space.
- The space is shared with `CAN_RUN` only with the principals that hold `SELECT` (or `ALL_PRIVILEGES`) on one of its tables. An apply also takes the share away from a principal that no longer qualifies. The apply prints them: `shared: CAN_RUN for analysts, librarians`.
- A product whose expose's `policy.agentPolicy` denies `qa` or `analysis`, allows neither of them, or sets `allowedModels: []` is refused.

### Running it

The Databricks provider has no resource for a Genie space, so the space is made through the Genie API, outside OpenTofu, after the apply, like the masks. It needs the `[databricks]` extra. Run on a local stand-in for the Databricks API, on 0.43.1, the first apply prints:

```text
  Databricks Genie space (Genie API, not OpenTofu):
    created 'Library books': 1 table(s), 1 sample question(s) (<space id>)
    shared: CAN_RUN for analysts, librarians
```

A second apply prints `'Library books': no change (<space id>)`. The space is updated only when what the contract asks differs from what it holds. Dropping the block trashes the space, when it is in the identity's own folder:

```text
  Databricks Genie space: trashed 'Library books' (<space id>), which extensions.databricksGenie no longer asks for.
```

### Finding the space again

There is no local record. The space's description ends with `[fluid-genie:<product id>]`. Each apply adopts the space that carries it in the deploying identity's own folder, so a fresh CI runner finds the same space. A space with the marker anywhere else is left alone with a note, so a copy someone plants is never filled, shared or trashed. Two spaces in the adopted folder that carry one product's marker stop the apply.

When the product is deployed from more than one identity (a laptop and CI), each would make its own space in its own folder. Set `parentPath` to one workspace folder instead. A space inherits its folder's permissions, so that folder is the trust boundary, and the apply refuses a folder in which the `users` or `account users` group holds `CAN_EDIT` or `CAN_MANAGE`. `/Shared` is such a folder, and `fluid validate` refuses it before any apply:

```text
 1. extensions.databricksGenie.parentPath is '/Shared/library', in /Shared, where every workspace user holds CAN_MANAGE (the users group, granted on /Shared itself and inherited by every folder in it). Each of them could then edit the Genie space's instructions, read every reader's conversations, and make a space there that the apply takes for the product's. Use a folder outside /Shared that a workspace admin creates (/genie/<domain> at the workspace root, say, which only admins can write) and gives CAN_MANAGE only to the identities that deploy the product.
```

A space that an earlier apply made in the identity's own folder is moved into the named one, which keeps its conversations. The folder must exist, and the apply adopts only a space directly in it. A space in a `parentPath` folder is not trashed when the whole block is dropped, since the apply looks only in the identity's own folder then: it says so, and you trash the space there by hand.

A Lakeflow pipeline's table is left out of the space, and a product whose tables are all a pipeline's gets none yet: see [Next to the pipeline's table](#next-to-the-pipeline-s-table).

*Not run on a live workspace for this page.* That Genie runs each query as the person asking rests on Databricks' documentation. Which behaviours of the Genie API this rests on (the service keeping a space as sent, a new space showing in the list some seconds after it is made, a taken title coming back with a timestamp, a space inheriting its folder's permissions) are forge-cli's own measurements on a Free Edition workspace on 2026-11-12, not repeated here.

## Object names and two deployments

*(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* One module builds every name forge-cli gives a Databricks object, and each name carries what the object serves. A product deployed twice into one workspace, such as a team's own schema, a blue and green copy, or a test schema beside a dev one, now gets two of each object named below. Through 0.45.0 the owner alert, the dbt job and the Lakeflow pipeline were named after the product alone, and every deployment of a product uploaded its dbt project and pipeline source into one folder. The second apply then failed on the alert's name, `fluid verify` reported two jobs of one name, and the second upload overwrote the first one's models.

| Object | Name through 0.45.0 | Name since 0.46.0 |
| --- | --- | --- |
| Owner alert | `fluid <product id>: <exposeId> data quality` | `fluid <catalog>.<schema>.<table> data quality` |
| dbt job | `fluid <product> <build>` | `fluid <product> <build> (<catalog>.<schema>)` |
| Lakeflow pipeline | `fluid <product> <build>` | `fluid <product> <build> (<catalog>.<schema>.<table>)` |
| Upload folder of a dbt job | `.fluid/<product>/<build>/files` | `.fluid/<product>/<target>/<build>/files` |
| Source folder of a pipeline | `.fluid/<product>/<build>/pipeline` | `.fluid/<product>/<target>/<build>/pipeline` |
| Results alert of `fluid test --results-alert` | `fluid <product id>: failed checks` | `fluid <product id>: failed checks (<catalog>.<schema>.<table>)`, the results table |

The folders sit below the applying identity's home, and each part of the path is replaced by a digest. The target is a job's catalog and schema, because a dbt job runs dbt in one schema, so reordering exposes never renames it, and a pipeline's catalog, schema and table, because a pipeline owns one table. The resource addresses in the module are unchanged.

`fluid generate iac` shows the names without a workspace. One contract with two overlays, `branch_a` and `branch_b`, each changing `location.schema` of the `loans` expose, was generated once per overlay (the folder's digests are shortened to `<digest>`):

```text
Through 0.45.0
--env branch_a
   alert | fluid library.loans_dbx: loans data quality
   job   | fluid library.loans_dbx transform
   folder| <home>/.fluid/library_loans_dbx_<digest>/transform_<digest>/files
--env branch_b
   alert | fluid library.loans_dbx: loans data quality
   job   | fluid library.loans_dbx transform
   folder| <home>/.fluid/library_loans_dbx_<digest>/transform_<digest>/files

Since 0.46.0
--env branch_a
   alert | fluid main.branch_a.loans data quality
   job   | fluid library.loans_dbx transform (main.branch_a)
   folder| <home>/.fluid/library_loans_dbx_<digest>/main_branch_a_<digest>/transform_<digest>/files
--env branch_b
   alert | fluid main.branch_b.loans data quality
   job   | fluid library.loans_dbx transform (main.branch_b)
   folder| <home>/.fluid/library_loans_dbx_<digest>/main_branch_b_<digest>/transform_<digest>/files
```

The Genie space is the exception: it is found by the product id alone, so a second deployment of the product under the same identity, or the same `parentPath`, shares that space and rewrites it. Metric views and keys build their own names.

The state of an apply is kept per product id and `--env`: each `--env` has its own workdir and state. Two deployments that live side by side with the same `--env`, or none, need a workdir each (`--workspace-dir`, see [OpenTofu state](../concepts/state.md)).

**From an older apply.** The next `fluid apply` from state that an older forge-cli wrote renames each alert, job and pipeline in place, and replaces each upload folder, since the provider's folder path cannot change in place: the files are deleted and uploaded again. No table data is touched, so the data-loss gate does not count it and `--allow-data-loss` is not asked for. The empty `.fluid/<product>/<build>` folder that an older apply made stays and can be deleted. Until that apply, `fluid verify` reports the alert and the job as missing, and nothing else that finds them by name has a fallback for the old names.

**The results alert.** `fluid test --results-alert` keeps its alert in no state, so it finds it by name in the folder. When the new name is missing, it renames the alert that an earlier forge-cli made under the product's name in the same folder, in place, and points it at the results table it is given, so one alert is left. When both exist, the run keeps the one under the new name in step, leaves the earlier one as it is, and names it so it can be moved to the trash. Two under the earlier name are refused as a duplicate. This was not run against a workspace here: it is read from forge-cli's changelog and its tests.

A name another alert already holds in the folder gets its own hint, where the old hint blamed the recipient. The new names, which hold dots and parentheses, were checked on `fluid generate iac` and not on a live workspace.

## dbt builds as jobs

A build with an `engine` of `dbt` or `dbt-databricks` and `execution.runtime.platform: databricks` runs in the workspace, not on the machine that applies. `fluid apply` provisions one serverless job per build with a dbt task. Databricks runs it on the SQL warehouse `DATABRICKS_WAREHOUSE_ID` names, in the catalog and schema of the first Databricks expose the build writes (`builds[].outputs`). *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The job is named `fluid <product> <build> (<catalog>.<schema>)`. Through 0.45.0 it was `fluid <product> <build>`.

The job runs `dbt deps`, then `dbt build` with the selectors and vars a local run uses. It runs in a serverless environment (version 2) with `dbt-databricks>=1.8.0,<2.0.0`.

```yaml
builds:
  - id: transform
    pattern: hybrid-reference
    engine: dbt
    repository: ./dbt                  # a local project, or an https:// Git URL
    properties:
      model: orders
    execution:
      trigger:
        type: schedule
        cron: "0 6 * * 1-5"
        timezone: Europe/Zurich
      retries:
        maxAttempts: 3
        initialDelay: 5m
      notifications:
        - type: email
          target: data-engineering@company.example.com
          condition: failure
      runtime:
        platform: databricks
        timeout: 1h
    outputs:
      - orders
```

### Setting where a dbt build runs

*(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* A dbt build that writes a Databricks table must set `execution.runtime.platform`:

- `databricks` runs it as the job above.
- `local` keeps it on the machine that runs `fluid apply`. With the engine `dbt`, the project `fluid generate transformation` writes then targets DuckDB, so its models are typed for DuckDB and not for the Databricks table.

Through 0.44.0 a build that set none was not a job. `fluid apply` ran it on the applying machine, on DuckDB unless forge-cli found a `profiles.yml` (one named by `DBT_PROFILES_DIR`, then one in the dbt project, in `config/dbt/` or at its root), while `fluid generate transformation` typed its models from the platform of the first expose's binding, which can be Databricks, and nothing said so. `fluid validate` and `fluid generate transformation` now refuse such a build when its `engine` is `dbt` or `dbt-<adapter>`, and name the build and the field:

```text
 1. build 'transform' is a dbt build for a Databricks expose with no execution.runtime.platform, so it runs on this machine: on DuckDB unless the dbt project's own profiles.yml names another target. Set builds[0].execution.runtime.platform to databricks to run it as a Databricks job, or to local to keep running it on this machine.
```

The finding's code is `ERR_CONTRACT_DBT_RUNTIME_PLATFORM`. It is judged for the exposes the build writes: those its `outputs` name, or every expose when it declares none. A build whose `outputs` are all on another platform is not refused, and neither is one with `outputs: []`.

[`fluid import dbt`](../cli/import.md#importing-a-dbt-project) writes `local` on the build it makes for a Databricks project and says so in its report. To run that build as a Databricks job, set the field to `databricks` and set the build's `repository` to the dbt project, which the importer does not write (see [Where the dbt project comes from](#where-the-dbt-project-comes-from)).

### Where the dbt project comes from

`repository` is one of two things.

**A local project** is uploaded to the workspace as files, under the applying identity's home folder: `.fluid/<product>/<build>/files`, with each id replaced by a digest so no two products share a folder. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The folder is `.fluid/<product>/<target>/<build>/files`, with the job's catalog and schema as its target, so two deployments of one product share none either. Only what dbt reads goes up:

- `dbt_project.yml`, `packages.yml`, `dependencies.yml`, `package-lock.yml` and `selectors.yml`;
- the directories the `*-paths` keys of `dbt_project.yml` name (by default `models`, `macros`, `seeds`, `snapshots`, `tests` and `analyses`).

*(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))* The upload takes the same selection of files that `fluid bundle` packs for the project, except that a model in a hidden directory, which `fluid bundle` refuses, is left out of the upload. So it also takes `.dbtignore` and the `function-paths` directories (`functions` by default), and it reads the deprecated `source-paths` and `data-paths` keys where dbt does.

Never uploaded: `profiles.yml`, `target/`, a hidden file or directory (`.dbtignore` is the exception since 0.33.0), a symbolic link. A path key that names the project root, a hidden directory or a place outside the project is refused. The upload takes at most 1000 files and 20 MiB, and a file may be 2 MiB. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The upload takes each file's size from its directory entry, without following a link, before it reads the file. A file over 2 MiB is refused (`databricks-job-file-size`) without being opened. The walk stops at the first file that would take the project past 1000 files or 20 MiB, with one `databricks-job-project-size` refusal and no files of the project, and a file whose size or content cannot be read gets `databricks-job-project-unreadable`. The size refusal reads `the dbt project uploads more than 1000 files` (or `more than 20971520 bytes`). Through 0.44.0 the upload read every selected file, up to 64 MiB each, and then compared the totals, so the refusal named what it had counted (`uploads 1005 files, 2167 bytes`). The apply uploads the project as it is when the apply runs, as a local dbt run reads it when it runs. Apart from what follows, a plan's `planDigest` and `bundleDigest` bind the contract, not the project's files. *(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))* A plan made from a bundle binds the project's files too, and `fluid apply` refuses a checkout whose files differ: see [The dbt project](../cli/apply.md#the-dbt-project). Through 0.44.0 a plan made from a contract file bound no project. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan contract.fluid.yaml` binds the project of a build with a local `repository` too, whatever the build's `pattern`, and `fluid apply plan.json` refuses a project whose files differ, in every apply mode. The upload reads the project again when it builds the module and refuses bytes that are not the bound ones (`databricks-job-project-changed`), so a file edited after the check is not uploaded, and it refuses a project the plan or bundle in force does not bind (`databricks-job-project-unbound`). A hidden file the upload leaves out is left out of what the plan binds. *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* When an expose the build writes states `dq.rules`, the upload also holds a generated test file for each test those rules make (one or several per rule), and they count toward the 1000 files above (the byte limits apply to your own files). Your own files go up unchanged (see [Contract rules as dbt tests](#contract-rules-as-dbt-tests)).

A local project the upload cannot take is refused, with a fix. The project may be over the limits above, or hold a symbolic link, a file that cannot be read, a file over 2 MiB, or a `*-paths` entry outside the project. Through 0.44.0 the fix for each of these said to use a Git source (an unreadable `dbt_project.yml` is told to repair it instead), even when the build runs contract rules as dbt tests, which a Git source cannot take (`databricks-job-dq-git-source`), so following it led into the next refusal. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* With rules, the fix ends with using a Git source and removing the contract rules from the tables the build writes, since a Git source cannot take their tests, and a project over the limits is told to upload fewer files first. A build without rules keeps the Git source advice, and an unreadable `dbt_project.yml` is still told to repair it.

**A Git URL** is cloned by Databricks, and nothing is uploaded. It must be `https://` with no user or password in it, on `github.com`, `gitlab.com`, `bitbucket.org` or Azure DevOps (`dev.azure.com`, or a `*.visualstudio.com` organisation). Name exactly one ref, once: `?branch=`, `?tag=` or `?commit=`. Add `&path=` for a project below the repository root. A private repository needs a Git credential in Databricks. *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* A build that writes an expose with `dq.rules` cannot use a Git URL: forge-cli adds the rules' tests to the project it uploads, and no file can be added to a checkout (see [What the rules refuse](#what-the-rules-refuse)).

```yaml
    repository: https://github.com/acme/orders-dbt?tag=v1.2.0&path=dbt
```

### Triggers, retries, notifications, timeout, run-as

| Contract | Job |
| --- | --- |
| `trigger.type: schedule` (or no type) with `cron` | A Quartz `schedule`, days of the week by name. `trigger.timezone` is an IANA name, spelled exactly as the tz database does (`Europe/Zurich`); the default is `UTC`. *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* A name Databricks would not read, such as `europe/zurich`, is refused. |
| `trigger.type: continuous` | Databricks' `continuous` trigger. *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* With `retries` of `maxAttempts` 2 or more, the job also sets `task_retry_mode: ON_FAILURE`, which Databricks needs to retry the task at all. Databricks then keeps the count and the backoff, so `maxAttempts` and `initialDelay` are not applied as written, and `fluid validate` warns. |
| `trigger.type: manual`, or no trigger | No trigger. Start a run from the job's page or with `databricks jobs run-now`. *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* Or apply with `--mode amend-and-build`, which starts one and waits for it (see [Running the job from `fluid apply`](#running-the-job-from-fluid-apply)). |
| `retries.maxAttempts` | The first run counts, so `3` is two retries. |
| `retries.initialDelay` | The fixed interval between attempts. *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* It needs `maxAttempts` of 2 or more. |
| `notifications` of `type: email` | The job's email notifications, `condition` of `success`, `failure` or `always` (default `failure`). *(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* A build that sets no `notifications` emails `metadata.owner.email` when a run fails, as `on_failure`; `notifications: []` opts out, and any list you write replaces it. |
| `runtime.timeout` | The task timeout. |
| `runtime.serviceAccount` | `run_as`, for a service principal only (below). |

A job runs as the identity that applies it. A contract can name a service principal's application id in `runtime.serviceAccount`, and the job runs as it only if that id is listed in `FLUID_DATABRICKS_RUN_AS_ALLOWLIST` (comma-separated) where `fluid apply` runs. A contract alone never picks the identity. A user is never accepted.

### What is refused

`fluid validate` and `fluid generate iac` refuse what the job would take and not honour:

- a trigger of any type but `schedule`, `continuous` or `manual`, or a cron and a `schedule` that disagree;
- a backoff that is not fixed, or a `maxDelay`;
- a notification of any type but `email`, or an email target that is not an address;
- *(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* an `observability.onBreach[]` entry on a Databricks expose that does not email `metadata.owner.email`, or that sits on an expose nothing watches, naming its index. This holds with or without a dbt build (see [Emailing the owner](#emailing-the-owner));
- `runtime.image`, `environment`, `executor`, or `resources.cpu`, `memory`, `disk`;
- a `vars` value holding an `{{ env.* }}` template, which the job settings would store in clear. *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* `fluid generate iac`, `fluid plan --tofu` and `fluid apply` refuse it as `fluid validate` does. Before, they rendered the template first, so a value whose variable name did not look like a credential (`DB_PASS`) reached `main.tf.json`, the OpenTofu state and the job's settings in clear. A dbt run on your own machine still renders its own vars;
- a `serviceAccount` that is not an application id, or is not in the allowlist;
- a Git URL that breaks the rules above, and a Git host outside those;
- *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* a contract data-quality rule that no dbt test can run as written, and a Git URL on a build that writes an expose with rules (see [What the rules refuse](#what-the-rules-refuse));
- *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* a cron step above what Quartz takes (`*/60` in the minute field, `*/24` in the hour field), and a time zone that is not an exact zone id (`europe/zurich`);
- *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* `retries.initialDelay` with no second attempt (`maxAttempts` below 2), since the job never retries and the interval would not apply;
- *(since 0.44.0, [forge-cli #1156](https://github.com/Agenticstiger/forge-cli/pull/1156))* a build whose Databricks outputs sit in two schemas, since the job runs dbt in one catalog and schema: split it in two builds, one per schema;
- a dbt build with another adapter (`engine: dbt-snowflake`, for example) and `runtime.platform: databricks`: a Databricks job runs dbt with the dbt-databricks adapter only.

Each refusal names the build and the fix. These are from `fluid validate` on a contract with one build, each with the one setting named:

```text
 1. builds[0] (transform) execution.trigger: minute field '*/60' has a step of 60; Quartz takes a step of 59 at most there. Write a five-field cron (minute hour day-of-month month day-of-week) or a nickname such as @daily; to run on both some dates and some weekdays, split the build in two.
 1. builds[0] (transform) execution.trigger.timezone 'europe/zurich' is not a time zone name. Databricks reads it as a Java zone id, which is exact and case-sensitive. Use an IANA name, spelled as the tz database does: UTC or Europe/Zurich.
 1. builds[0] (transform) execution.retries sets initialDelay '5m' and maxAttempts 1; with no second attempt the job never retries, so the interval would not apply. Set maxAttempts to 2 or more (it counts the first run), or remove initialDelay.
 1. builds[0] (transform) writes Databricks exposes in main.finance, main.sales; the job runs dbt in one catalog and schema (main.finance first), so the others would be built there. Split the build in two, one per schema, each listing its own outputs.
```

### Applying and removing

`fluid apply` never runs such a build's dbt on the applying machine: the build runs as its job. A dbt build with `runtime.platform: local` runs on the applying machine. *(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* A dbt build that sets no platform and writes a Databricks table is refused (see [Setting where a dbt build runs](#setting-where-a-dbt-build-runs)). Through 0.44.0 it ran on the applying machine too, with the `profiles.yml` forge-cli found (see [Setting where a dbt build runs](#setting-where-a-dbt-build-runs)) and, when there was none, a DuckDB profile. forge-cli's own schedules (`fluid generate schedule`, the Airflow DAG `fluid apply` writes) give a Databricks job build no task: Databricks starts its runs. In 0.29.0, `--mode amend-and-build` provisions the job, then prints its name and how to start a run now.

*(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* `--mode amend-and-build` and `--mode replace-and-build` start a run of the job and wait for it, as the next section says.

Removing a job, an uploaded file or a folder from the contract needs no `--allow-data-loss`, since no table data is lost. The job's run history goes with the job, and the apply says so.

### An apply without its earlier state

*(since 0.59.0)* A schema, a table, a grant or a tag has a name the contract gives, so a new
checkout or a rebuilt CI agent adopts it. A job and an alert have an id that the workspace gave, and
only the state held it. `fluid apply` and `fluid plan --tofu` now look for both by their
[names](#object-names-and-two-deployments), but only for what the state does not hold. An apply
that has its state looks for neither.

| In the workspace | What the apply does |
| --- | --- |
| No job or alert of that name | Creates it. |
| One, made by the identity of this run | Takes it over and says so. The plan shows what the contract changes on it. A job also has to carry the tags `fluid_product` and `fluid_build` of this product and build. An alert has to name this product in its summary. |
| Several that this identity made | Stops. |
| Only one or more that another identity made | Stops. |
| The list cannot be read | Stops. |

A stop comes before anything is imported or changed. The line for an object taken over is
`found again: job '<name>' (id <id>), made by an earlier apply`. Jobs or alerts of the same name
that another identity made, beside your own, are left as they are, and the run names their ids.

The messages, with made-up names and ids. The alert messages have the same form as the job
messages.

`databricks-job-several`:

```text
the workspace has 2 jobs named 'fluid gold.garden.orders_summary orders_summary_dbt (main.garden)' that this identity made (ids 1001, 1002), and the state of this run holds none of them, so nothing says which one is this contract's. Nothing was changed.
```

Way out: delete the jobs you do not need in the workspace, keep one, and run `fluid apply` again.
Or run it with the state that made one of them.

`databricks-job-of-another-identity`:

```text
the workspace has the job 'fluid gold.garden.orders_summary orders_summary_dbt (main.garden)' already, made by another identity (id 1001 of ci@garden.example.com), and this run is dana@garden.example.com. Whoever made it can go on changing it, so it is not taken over, and a second job of that name could not be told from it. Nothing was changed.
```

Way out: run `fluid apply` as the identity that made it, or with the state that holds it. Or delete
that job and run `fluid apply` again. Its run history goes with it. A hand-over from one identity
to another needs the state.

`databricks-job-of-another`:

```text
the workspace has a job named 'fluid gold.garden.orders_summary orders_summary_dbt (main.garden)' (id 1001) that is not this build's: it does not carry its tags fluid_product and fluid_build. A second job of that name could not be told from it. Nothing was changed.
```

Way out: rename or delete that job, then run `fluid apply` again.

`databricks-alert-of-another`, when two products watch one table:

```text
the workspace has the alert 'fluid main.garden.orders_summary data quality' (id 9b2c) already, and it was made for the product 'gold.garden.orders_daily', not for 'gold.garden.orders_summary'. Two products that watch one table would take it from each other at every apply. Nothing was changed.
```

Way out: let one product watch the table: set `contract.dq.monitoring.enabled: false` on the expose
of the other, and apply that one first. Or, if no product needs the alert any more, delete it in
the workspace and run `fluid apply` again.

`databricks-lookup-failed`:

```text
could not look in the workspace for job 'fluid gold.garden.orders_summary orders_summary_dbt (main.garden)': PERMISSION_DENIED: not allowed. An earlier apply may have made it, and applying now could make a second one. Nothing was changed.
```

Way out: let the identity of the run list the jobs and alerts of the workspace, then run
`fluid apply` again.

**Old tests of rules.** A test of a rule that the contract no longer has was only in the lost
state, and `dbt build` went on running it. After every apply, each file in
`<test path>/fluid_dq/` of the uploaded project that the contract does not write is deleted, and
the run names it. forge-cli makes that folder, so a file that somebody put there by hand in the
workspace goes too. Files that the dbt project itself brings along stay. `--mode dry-run` names the
files and deletes none. A project from a Git URL is not touched.

The look-up by name and the removal of old test files need `data-product-forge[databricks]`. Without
it, a run that would look for a job or an alert says so and goes on as before, and no file is
deleted.

### The keys task

*(since 0.30.0, [forge-cli #860](https://github.com/Agenticstiger/forge-cli/pull/860))*

A contract declares Unity Catalog keys on a column's `tags` and `labels`:

- `tags: [primary-key]` on each key column makes the table's primary key. Each such column must be `required: true`, since Unity Catalog declares a key only on `NOT NULL` columns. Without it, `fluid validate` warns and the table gets no key.
- `tags: [foreign-key]` with `labels.references: <product id>.<column>` makes a foreign key to the table of that product whose primary key is that column.

The keys are informational: Unity Catalog does not enforce them, and no query is rewritten on their word. They are declared with `ALTER TABLE ... ADD CONSTRAINT` on the SQL warehouse, outside OpenTofu, and are named `fluid_pk_<table>` and `fluid_fk_<table>__<column>` (a composite key lists each column, and an unusual name gets a short digest).

A dbt `table` build replaces its table with `CREATE OR REPLACE`, which drops the table's keys and the foreign keys of other tables that reference it. So a dbt job that writes a table with keys gets a second task, `fluid_keys`, that declares them again after each run.

For a product whose one dbt-built table `books` has a primary key:

```text
$ fluid generate iac contract.fluid.yaml --out out
Wrote OpenTofu module: out/main.tf.json  (provider: databricks, 14 resources)
```

In `main.tf.json` the job then holds two tasks:

- `dbt` runs `dbt deps` and `dbt build`, as above.
- `fluid_keys` depends on `dbt`, runs on the same warehouse with a 600-second timeout, and has `run_if: ALL_DONE`. It runs when dbt ends, failed or not: a data-quality test that fails the run does so after the model's `CREATE OR REPLACE`, and the run that finds bad data must not also leave the table without its keys.

The task runs `fluid_keys.sql`, a file `fluid apply` uploads to the job's workspace folder (`.fluid/<product>/<build>/files`, and since 0.46.0 `.fluid/<product>/<target>/<build>/files`), beside the dbt project when that is a local one, and rewrites on every apply. For a product with a `books` table and a `loans` table that points at it, the file reads:

```sql
BEGIN
  DECLARE CONTINUE HANDLER FOR SQLEXCEPTION BEGIN END;
  ALTER TABLE `lib`.`catalog`.`books` ADD CONSTRAINT `fluid_pk_books` PRIMARY KEY (`book_id`);
  ALTER TABLE `lib`.`catalog`.`loans` ADD CONSTRAINT `fluid_pk_loans` PRIMARY KEY (`loan_id`);
  ALTER TABLE `lib`.`catalog`.`loans` ADD CONSTRAINT `fluid_fk_loans__book_id` FOREIGN KEY (`book_id`) REFERENCES `lib`.`catalog`.`books` (`book_id`);
END;
```

(The file also starts with comment lines, left out here.) The handler passes over a statement that fails, so a key never fails the run. A statement can fail when the key is still in place, when a parent's own key is not back yet, or when the dbt model leaves a key column nullable. A key column that the model leaves nullable is reported only by the next `fluid apply`. To keep it `NOT NULL`, declare `not_null` on the column in the model, with the model contract enforced, as in [Tables a dbt build writes](#tables-a-dbt-build-writes).

- **A parent's rebuild also drops other contracts' foreign keys into it.** Such a child gets them back from its own job's task after its next build, or from its next `fluid apply`.
- **The script is SQL scripting** (a `BEGIN ... END` block). A current Databricks SQL warehouse runs it; on one that cannot, the task fails, and so does the job's run.
- **A build that runs on the applying machine** (a dbt build without `runtime.platform: databricks`, under `--mode amend-and-build` or `--mode replace-and-build`) is followed by the same re-declaration.
- **A job that writes no table with keys** gets no `fluid_keys` task: the same contract without its `primary-key` tag compiles to 13 resources instead of 14, with no keys task and no `fluid_keys.sql`.

*Not run for this page:* these Databricks behaviours, which come from forge-cli's measurements on a serverless warehouse on 2026-11-12: `CREATE OR REPLACE` dropping a table's keys, the handler script running as a SQL file task, and a warehouse without SQL scripting failing the task. The generated module and file above were run on 0.43.1.

### Running the job from `fluid apply`

*(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))*

Under `--mode amend-and-build` and `--mode replace-and-build`, `fluid apply` starts a run of each such build's job and waits for it to end. The run starts once `tofu apply` has succeeded and the [masks and row filters](#column-masks-and-row-filters) are bound, so it writes tables that are already protected. A run that fails fails the apply.

| `--mode` | The job |
| --- | --- |
| `amend-and-build` | Provisioned, then one run starts now, and the apply waits for it. |
| `replace-and-build` | The same, and that run adds `--full-refresh` to the job's `dbt build`. |
| `amend`, `create-only`, `replace` | Provisioned only. It runs on its trigger. |

`--build-id <id>` starts only that build's job. A continuous job (`trigger.type: continuous`) is never started: Databricks keeps it running, so a run of it never ends. The apply says so and goes on.

- **The job is the one this apply provisioned.** The apply finds it in its own OpenTofu state by the job's `fluid_product` and `fluid_build` tags, never by its name, which two jobs in one workspace can share. When the state holds no such job, or more than one, no run starts and the build fails.
- **The run changes nothing on the job.** The apply starts the run and, at the time limit or on an interrupt (below), cancels it. It writes nothing else. The job's settings, schedule and pause state stay as they are, so a scheduled job keeps its schedule and a job [created paused](#a-job-that-writes-a-table-not-yet-protected) stays paused. The `--full-refresh` of `replace-and-build` goes with that run only, and the job's own commands keep none.
- **A busy job queues the run.** The run waits in the job's queue, instead of being skipped, when the job is busy (it runs one run at a time, and a scheduled run may be going) or the workspace is at its limit. The start request carries an idempotency token and is retried with the same token, so a retry never starts a second run.

*(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The job name in these lines, the dry run's included, ends with `(<catalog>.<schema>)`. The captures below are older.

What a run prints, captured live on Databricks Free Edition on 2026-11-12 for a one-model dbt product, with the workspace host and id replaced:

```text
🚀 Build 'summarize' - started run 864120962919474 of Databricks job 'fluid iactest.build.sites_summary summarize' (711974842827325)
   run page: https://<workspace>/?o=<workspace-id>#job/711974842827325/run/864120962919474
   0:00 RUNNING
   0:57 TERMINATED SUCCESS
   task 'dbt': Done. PASS=1 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=1
✅ Build 'summarize' - Databricks run 864120962919474 succeeded in 57s
```

- The run's page comes first. Then each state the run enters gets a line, with the time since the run started, and a `still <state>` line follows each minute while nothing changes.
- A queued run says why. Databricks' own reason is used when it gives one. It usually gives none (seen live), so the line names one of two causes, or none when the job's runs cannot be listed:

  ```text
     0:00 QUEUED - behind run <run id> of this job, which runs one at a time
     0:00 QUEUED - waiting for the workspace's limit on runs or tasks at once (Databricks Free Edition runs at most 5 job tasks at a time)
  ```

- On success, dbt's own `Done. PASS=...` line is printed for each task that has one.
- Every credential value in the environment is masked in what is printed, and terminal escape sequences are removed.

**When the run fails.** A run that ends in anything but `SUCCESS` fails its build, and the apply exits `1`. The apply prints the run's end state and message. For each task that did not succeed, it prints the task's error and up to the last 30 lines of its output, then the run page again. A live run of a model that names a column its source does not have (abridged, with the wrapped error line joined):

```text
   0:00 RUNNING
   1:08 still RUNNING
   1:18 TERMINATED RUN_EXECUTION_ERROR
❌ Build 'summarize' - Databricks run 973093456770242 ended RUN_EXECUTION_ERROR after 1m18s: Task dbt failed with message: Workload failed, see run output for details.
   task 'dbt': Command 'dbt build --select +sites_summary+' … returned non-zero exit status 1.
   dbt output:
     + dbt deps
     …
     19:59:14    Database Error in model sites_summary (models/sites_summary.sql)
       [UNRESOLVED_COLUMN.WITH_SUGGESTION] A column, variable, or function parameter with name `height_meters` cannot be resolved. Did you mean one of the following? [`height_m`, `site_id`, `kind`]. SQLSTATE: 42703; line 19 pos 47
     …
     19:59:14  Done. PASS=0 WARN=0 ERROR=1 SKIP=0 NO-OP=0 REUSED=0 TOTAL=1
   run page: https://<workspace>/?o=<workspace-id>#job/711974842827325/run/973093456770242
```

**How long it waits.** `FLUID_DATABRICKS_RUN_TIMEOUT_SECONDS` caps the wait for each run, in whole seconds. Unset, the cap is an hour, or the job's own limit plus 15 minutes when that is longer, so a contract's `runtime.timeout` is never cut short. The job's own limit is its timeout when it has one (a job forge-cli emits has none), else each task's timeout times its attempts, plus the intervals between them. The build in the example under [dbt builds as jobs](#dbt-builds-as-jobs) (`timeout: 1h`, `maxAttempts: 3`, `initialDelay: 5m`) is waited for up to 3 h 25 min: three attempts of an hour, two 5-minute intervals and the 15 minutes. A task with no timeout leaves the cap at an hour. A value that is not a whole number of seconds above 0, in at most nine digits, is not used: the apply says so, and names the cap it waits for instead.

**Stopping it.** At the cap, the run is cancelled and the build fails, and the message names the variable to raise. Ctrl-C while the run is waited on cancels it too, and so do SIGTERM and SIGHUP (a cancelled CI job, a closed terminal); the apply then stops as Ctrl-C stops it. A signal that is ignored stays ignored, so under `nohup` the apply and the run outlive the terminal. A cancel that fails is said: `could not cancel run <run id>: <why>`.

**A run it cannot read.** A failed read of the run is tried again, and the first failure is said. After five failed reads in a row, the apply stops waiting and the build fails. The run is left as it is, since it may still be going, and its page is printed when an earlier read returned it. Failed reads alone never cancel a run.

**It needs `databricks-sdk`.** The run is started through it. Without the `[databricks]` extra, an apply that would start a run is refused before anything is applied:

```text
❌ apply_databricks_sdk_missing  [ERR_APPLY_DATABRICKS_SDK_MISSING]
  error: a dbt or lakeflow build runs on Databricks, and the build phase starts it through databricks-sdk, which is not installed; nothing was applied
  hint: pip install 'data-product-forge[databricks]', or apply with --mode amend to provision it without starting it
```

`--dry-run` is not refused. It runs `tofu plan`, applies and starts nothing, and names the run it would start:

```text
🔍 [DRY RUN] Build 'summarize' - would start a run of Databricks job 'fluid iactest.build.sites_summary summarize' and wait for it.
```

Under `replace-and-build` the line ends `with dbt build --full-refresh and wait for it.`

**Several products, in lineage order.** Each apply starts its own product's jobs only. To build an estate whose products read each other, provision every product first, in parallel, with `--mode amend`. Then run `--mode amend-and-build` one lineage level at a time, upstream first. For a product that has not changed since, the second apply plans no change (live: `tofu plan: +0 ~0 -0`, about 30 seconds for some 75 resources), except to unpause a job [created paused](#a-job-that-writes-a-table-not-yet-protected). Then it starts the runs and waits for them.

### Contract rules as dbt tests

*(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))*

The rules in `exposes[].contract.dq.rules` of an expose a Databricks dbt build writes run as dbt tests in that build's job. There is no new contract field and no flag: the rules turn it on. The tests are part of the job's `dbt build`, so they run on every run of the job, whether its trigger, a person or `fluid apply` started it. `dbt build` runs each test right after the model it tests. The dbt task's output, which the job's run page shows, lists every rule's test by name as passed, warned or failed, and `fluid apply --mode amend-and-build` prints that list when the run ends (see [What `fluid apply` prints for each rule](#what-fluid-apply-prints-for-each-rule)).

A rule that no test can run as written is refused, not skipped (see [What the rules refuse](#what-the-rules-refuse)). [`fluid test`](../cli/test.md) checks the same rules on demand against the deployed table.

```yaml
exposes:
  - exposeId: orders
    # binding as in the minimal contract
    contract:
      schema:
        - name: order_id
          type: string
          required: true
        - name: status
          type: string
          validationRules:
            - type: enum
              constraint: "NEW | SHIPPED | CANCELLED"
        - name: amount
          type: decimal(18,2)
          validationRules:
            - type: range
              constraint: ">= 0"
        - name: ordered_at
          type: timestamp
      dq:
        rules:
          - id: order_id_unique
            type: uniqueness
            selector: order_id
            severity: critical
          - id: status_valid
            type: valid_values
            selector: status
            severity: error
          - id: amount_nonnegative
            type: valid_values
            selector: amount
            severity: warn
          - id: orders_fresh
            type: freshness
            selector: ordered_at
            window: PT6H
            severity: warn
```

With the build in [dbt builds as jobs](#dbt-builds-as-jobs), the job's upload gains four files:

```text
tests/fluid_dq/orders/order_id_unique.sql
tests/fluid_dq/orders/status_valid.sql
tests/fluid_dq/orders/amount_nonnegative.sql
tests/fluid_dq/orders/orders_fresh.sql
```

#### Where the tests go

A rule makes one singular dbt test, or several (see `<name>` below). Each test is a `.sql` file in the copy of the project that `fluid apply` uploads, at `<test path>/fluid_dq/<model>/<name>.sql`.

- `<test path>` is the first entry of `test-paths` in `dbt_project.yml`, or `tests` when the key is absent.
- `<model>` is the dbt model that writes the expose: the build's `properties.model` when the build writes one table, otherwise the model named after the expose's table (`binding.location.table`).
- `<name>` is the rule's `id`, lower-cased, with each run of characters other than ASCII letters, digits and `_` turned into one `_`, and any leading or trailing `_` removed. It is the test's name in dbt and in the run's output. If two rules would get the same name, the later one gets `__<expose>` added. A `selector` that lists several columns makes one test per column, named `<name>__<column>` (the column lower-cased and cleaned the same way). *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `uniqueness` rule is the exception: its columns are one key and one test, named `<name>`. A `valid_values` rule whose column makes several declarations (see [What a `valid_values` rule allows](#what-a-valid-values-rule-allows)) makes one test per declaration, named `<name>__<kind>`, where `<kind>` is `accepted_values`, `regex`, `bounds` or `reference`.

A dbt test passes when its query returns no row. Two of the four files above:

```sql
-- Contract rule order_id_unique (uniqueness): written by fluid apply from the contract. Change the contract, not this file.
{{ config(severity="error", enabled=true, tags=["fluid_dq"], meta={'fluid_rule_id': "order_id_unique", 'fluid_expose_id': "orders"}) }}
{{ adapter.dispatch('test_unique', 'dbt')(ref("orders"), "`order_id`") }}
```

```sql
-- Contract rule amount_nonnegative (valid_values): written by fluid apply from the contract. Change the contract, not this file.
{{ config(severity="warn", enabled=true, tags=["fluid_dq"], meta={'fluid_rule_id': "amount_nonnegative", 'fluid_expose_id': "orders"}) }}
select `amount` as failing_value
from {{ ref("orders") }}
where `amount` is not null and not (`amount` >= 0)
```

To read the tests before an apply, run `fluid generate iac`: each file is a `databricks_workspace_file` in `main.tf.json`, with its text in `content_base64`.

- **Your files upload unchanged.** The project's own files go up byte for byte. dbt takes one properties entry per model (a second entry fails the parse), and that entry is yours, so the tests are files of their own and nothing is merged into your YAML. Nothing is written to the project on your machine either: only the uploaded copy holds the tests.
- **Only the job runs them.** A dbt build that runs on your machine, without `runtime.platform: databricks`, runs the project as it is.
- **Change the contract, not the files.** Each file starts with a comment that says so. The next apply uploads the set of tests the contract describes.
- **They count toward the upload limit.** The generated files count toward the 1000 files in [Where the dbt project comes from](#where-the-dbt-project-comes-from).
- **No dbt package is installed.** `dbt deps` installs what your `packages.yml` names and nothing more, and nothing is merged into that file. The tests for `unique`, `not_null`, `accepted_values` and `relationships` call dbt's own test SQL, as a YAML test of that name calls it. The regex, range, freshness, schema, share, composite key and declared rule tests are SQL of forge-cli's own, because a serverless job's `dbt deps` may not reach hub.getdbt.com: Databricks Free Edition limits outbound traffic to trusted domains.
- **Each file carries its severity and a tag.** `config()` sets `severity`, which wins over `dbt_project.yml`, and the tag `fluid_dq`, so `dbt build --select tag:fluid_dq` selects the rules' tests alone.

#### What each rule runs

| Rule `type` | The test |
| --- | --- |
| `uniqueness` | dbt's `unique` on the selected column. Through 0.45.0 a `selector` that lists several columns is refused: it could mean each column or their combination. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* It is one composite key: a singular test that returns each combination of the columns that appears more than once, among the rows with no NULL in any key column (below). |
| `completeness` | dbt's `not_null` on each selected column. A `selector` of `a,b,c` makes three tests. |
| `valid_values` | The values the rule allows, read as `fluid test` reads them (below). |
| `accuracy` | Every non-null value of each selected column meets `<operator> <threshold>`, with `>=` when the rule has no `operator`. The `threshold` is the bound, not a share. *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* A column the schema declares as text, date, time, timestamp, boolean or binary is refused, at any severity: see [What the rules refuse](#what-the-rules-refuse). |
| `freshness` | The newest value of the one selected date or timestamp column is no older than `window`, an ISO 8601 duration with a fixed length (`PT15M`, `PT2H`, `P1D`; not months or years). `operator: "<"` asks for younger than the window, and the default `<=` allows exactly its age. A table with no row fails. |
| `schema` | Every contract column, or each selected one, exists in the table dbt built, with its declared type as Databricks reports it (`bigint`, `string`, `decimal(18,2)`). Columns the contract does not declare are left alone. |
| `anomaly_detection` | No test. Databricks data quality monitoring runs it (below). |
| `drift_detection` | Refused: it is judged against the table's history. |
| `condition` | *(since 0.49.0)* A check every covered row must satisfy. It runs as a declared rule test named `fluid_dq_<id>` (see [Declared rules about valid data](#declared-rules-about-valid-data)). |

A `threshold` other than `1.0` with `>=` or `==` turns `uniqueness`, `completeness` and `valid_values` into share tests (see [Severity and thresholds](#severity-and-thresholds)).

#### A uniqueness rule over several columns

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `selector` such as `book_id,loaned_at` is one key, checked as a combination: a row with a NULL in any key column leaves both counts, as in `fluid test`. A column named twice, an empty column name and a column the schema does not declare are refused (`databricks-job-dq-rule` for a dbt job, `databricks-lakeflow-rule-unexpressible` for a pipeline), with `List each column of the key once.`, `Write each column once, comma-separated, with none missing: 'site_id,changed_at'.` or `Name columns of exposes[].contract.schema, or declare the column there.` as the fix. For a dbt job, `fluid generate iac` writes this test file for a rule `loan_key_unique` at severity `error`:

```sql
-- Contract rule loan_key_unique (uniqueness): written by fluid apply from the contract. Change the contract, not this file.
{{ config(severity="error", enabled=true, tags=["fluid_dq"], meta={'fluid_rule_id': "loan_key_unique", 'fluid_expose_id': "loans"}) }}
select `book_id`, `loaned_at`, count(*) as n
from {{ ref("loans") }}
where `book_id` is not null and `loaned_at` is not null
group by `book_id`, `loaned_at`
having count(*) > 1
```

With a share `threshold` such as `0.9`, the test measures the distinct combinations over the rows with a full key, as `fluid test` does. For a Lakeflow pipeline, the source file holds a check view over the same key:

```sql
CREATE OR REFRESH PRIVATE MATERIALIZED VIEW `loans__loan_key_unique` (
  CONSTRAINT `loan_key_unique` EXPECT (_fluid_rows = 1)
)
AS SELECT `book_id`, `loaned_at`, count(*) AS _fluid_rows FROM `loans`
 WHERE `book_id` IS NOT NULL AND `loaned_at` IS NOT NULL GROUP BY `book_id`, `loaned_at`;
```

Both came from `fluid generate iac` for the change released in 0.46.0, for a `loans` table with a `book_id` and a `loaned_at` column. They were not run in a workspace.

#### Severity and thresholds

`critical` and `error` become dbt severity `error`. `warn` and `info` become `warn`. A failing `error` test fails the dbt task, so the run and `fluid apply` fail, and dbt skips the models below it. A failing `warn` test is reported and the run goes on. The tests run after the model, which has already replaced its table, so a failing rule does not undo the write: the table keeps what the model wrote.

A `threshold` of `1.0` with `>=` or `==`, or no `threshold`, means every row must pass. Any other `threshold` (below `1.0`, or `1.0` with another `operator`) is the share of rows that must pass, computed as `fluid test` computes it:

- the non-null share of the rows for `completeness`;
- the distinct share of the non-null values for `uniqueness`;
- the share of the non-null values that are allowed for `valid_values`.

The test fails when the measured share does not meet `<operator> <threshold>`, with `>=` when the rule has no `operator`. A table with no row to measure passes. A share is a fraction from 0 to 1: write `0.99`, not `99`. `accuracy` reads its `threshold` as a bound instead, and `freshness` and `schema` take none.

#### What a `valid_values` rule allows

A rule has no field for its allowed values, so a `valid_values` test reads them where `fluid test` does (`quality_engine.value_domain`). The values the rule lists come first: its `description` holds `status valid values: NEW, SHIPPED.`, with the values separated by commas and ending at the first full stop. Otherwise the selected column's own declarations decide. Every one of them must hold, and each is a test of its own:

- the first `enum` validationRule, written `A | B` or `A,B`: dbt's `accepted_values`;
- the first `regex` validationRule: forge-cli's regex test. The value, cast to a string, must match the pattern with Spark's `rlike`, which looks for the pattern anywhere in the value. Write `^` and `$` to require the whole value to match;
- the first `range` validationRule, written `>= 0`, `>= 0 and <= 100` or `between 0 and 100`: a bounds test;
- `labels.references: <product id>[.<expose id>].<column>`: dbt's `relationships` against the dbt source table the project declares for that product. *(since 0.48.0)* The reference may name the expose.

*(since 0.57.0)* A column with no `enum`, `regex` or `range` rule and no `labels.references` gives the levels of its type, such as `enum('bike','car')`, as `accepted_values`.

A `custom` validationRule declares no allowed values. A rule that lists none, on a column that declares none, is refused. A null never fails these tests: `completeness` is the rule for nulls.

A reference is found through `consumes[]`. List the product there with the `exposeId` of its table, and declare exactly one dbt source table of that name in the project:

```yaml
consumes:
  - productId: crm.customers_v1
    exposeId: customers
```

```yaml
sources:
  - name: crm
    tables:
      - name: customers
```

With `labels.references: crm.customers_v1.id` on `customer_id`, the test checks that every non-null `customer_id` of the model exists in `id` of `source('crm', 'customers')`.

*(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* [`fluid test`](../cli/test.md) on a Databricks table reads a referenced product's table only when the product is in the contract's scope. That is the contract's own product, a product its `consumes[]` lists, or one the operator names in `FLUID_QUALITY_REFERENCE_ALLOWLIST` (comma-separated product ids, set in the shell, never in a project `.env`). It takes the whole text before the column name as the product id and checks it before any query. For any other product the rule fails at its own severity and says nothing was checked, and `fluid validate` warns (`contract_reference_outside_scope`). See [Reference rules on the local provider](../cli/test.md#reference-rules-on-the-local-provider) for the message and the exit codes. Through 0.50.1 `fluid test` looked up any product's table that its identity could see.

#### `anomaly_detection` and data quality monitoring

No test runs an `anomaly_detection` rule, because an anomaly is judged against the table's history. Databricks data quality monitoring learns those bounds itself (see [Data quality monitoring](#data-quality-monitoring)), and such a rule is one of the things that turn it on. So `fluid validate` accepts the rule and writes no test for it. Monitoring takes no threshold from the contract, so the rule's `threshold` is not applied. *(since 0.50.0, [forge-cli #1291](https://github.com/Agenticstiger/forge-cli/pull/1291))* A rule that names a `window` is left to the monitor in the same way: `fluid validate` does not report the window as not applied on such an expose, because the monitor judges the table against its own history. See [A rule that names a window](../cli/test.md#a-rule-that-names-a-window).

On an expose with `contract.dq.monitoring.enabled: false`, nothing would run the rule, so it is refused. Turn the monitoring back on, check the rule with `fluid test`, or remove it. A rule that monitoring could not read either, one with a bad `severity`, say, is refused like any other rule.

A `freshness` or `completeness` rule also turns monitoring on. That is separate from its dbt test: monitoring learns its own bounds, and the test checks the limit the rule states.

#### What the rules refuse

`fluid validate`, `fluid generate iac` and `fluid apply` refuse a contract whose rules cannot all run, with the fix. Through 0.44.0, `fluid plan` did not run this check and wrote a plan for such a contract. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan` refuses it too, with the error `fluid apply` gives and no `plan.json` (see [What `fluid plan` refuses](../cli/plan.md#what-fluid-plan-refuses)). `fluid apply` refuses the contract before anything is applied, with or without a saved plan. With a `drift_detection` rule added to the rules above, `fluid validate` says:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.5)
Validation completed in 0.013s

Validation Errors:
==================
 1. builds[0] (transform) expose 'orders': rule 'orders_drift' (drift_detection) has no check of the table as it stands here: an anomaly or a drift is judged against the table's history. Check it with fluid test against the deployed table (it reads an anomaly_detection threshold as a row count, and runs no rule that names a window), or remove it from this expose.
```

`fluid generate iac` and `fluid apply` stop with `unsupported_binding`, and the code of the refusal is the `kind`:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: databricks-job-dq-rule
  error: builds[0] (transform) expose 'orders': rule 'orders_drift' (drift_detection) has no check of the table as it stands here: an anomaly or a drift is judged against the table's history.
  remediation: ['Check it with fluid test against the deployed table (it reads an anomaly_detection threshold as a row count, and runs no rule that names a window), or remove it from this expose.']
```

**A rule no test can run as written** is `databricks-job-dq-rule`. Each message names the build, the expose and the rule:

| The rule | The fix |
| --- | --- |
| is `drift_detection`, or `anomaly_detection` on an expose that turns monitoring off | Check it with `fluid test` against the deployed table, or remove it. For an anomaly rule, turn the monitoring back on instead. |
| is `valid_values`, lists no values, and its column declares no `enum`, `regex` or `range` validationRule and no `labels.references` | Declare the allowed values on the column. |
| is `valid_values` on a column whose `range` is not one or more bounds (`>=`, `>`, `<=` or `<` and a number, joined by `and`) or `between A and B`, or is one no value meets (`between 100 and 0`) | Write the range in one of those forms, lower bound first. |
| selects no column (only `schema` takes `*`), or a column that `contract.schema` does not declare | Name a column of the expose's schema, or several, comma-separated. |
| *(through 0.45.0)* is `uniqueness` and selects several columns | Write one uniqueness rule per column. |
| *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* is `uniqueness` and lists a column twice, leaves a column name empty (`a,`), or lists a column the expose's schema does not declare | List each column of the key once, comma-separated, and only columns of the schema. |
| is `freshness` and selects several columns, or one that is not a date or timestamp | Select the one `DATE` or `TIMESTAMP` column the age is measured on. |
| is `freshness` with a `window` that is not a fixed ISO 8601 duration (`P1M`) | Set `window` to a duration such as `PT15M`, `PT2H` or `P1D`. |
| is `freshness` or `schema` and has a `threshold` | Remove it. A freshness rule's limit is its `window`. |
| has a `threshold` that is not a number, or, unless the rule is `accuracy`, is outside 0 to 1 (`99`) | Write the share as a fraction: `0.99`. |
| is `accuracy` with no numeric `threshold` | Set `threshold` to the bound and `operator` to the comparison. |
| *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* is `accuracy` over a column the schema declares as text, date, time, timestamp, boolean or binary, whatever the rule's severity | Select numeric columns only. |
| has an `operator` outside `>=`, `>`, `<=`, `<`, `==` and `!=` (the schema refuses it first), or is a `freshness` rule with an `operator` other than `<=` or `<` | Use one of the six; a freshness rule takes `<=` or `<`. |
| has a `severity` other than `critical`, `error`, `warn` or `info` | Set one of the four. |
| has `labels.references` that is not `<product id>[.<expose id>].<column>`, that names its own product, that names a product `consumes[]` lists by several exposes without naming one, or that names an expose `consumes[]` does not list for a product it lists | Reference another product and list it in `consumes[]`; name the expose (`<product id>.<expose id>.<column>`) when it is listed by several. |
| has an `id`, or allowed values, holding a control character or an unpaired surrogate | Write it in plain text. |

*(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* An `accuracy` rule over a column the schema declares as text, date, time, timestamp, boolean or binary is refused at every severity, because these checks refuse every rule they cannot lower, and `fluid validate` reports it as an error, beside the finding that `fluid test` reports it as not executed (a note for `warn` and `info`, a warning for `error` and `critical`; see [Rules that are not executed](../cli/test.md#rules-that-are-not-executed)). For a `warn` rule on `book_id`, a string column, `fluid generate iac` and `fluid apply` stop with:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: databricks-job-dq-rule
  error: builds[0] (transform) expose 'loans': rule 'book_bound' (accuracy) bounds 'book_id' (text), which is not numeric (a bound compares numbers).
  remediation: ['Select numeric columns only.']
```

A Lakeflow build gets the same refusal as `databricks-lakeflow-rule-unexpressible`, with the message `rule 'book_bound' (accuracy) bounds 'book_id' (text), which is not numeric (a bound compares numbers)`. Through 0.46.0 `fluid generate iac` accepted both contracts. An `anomaly_detection` rule stays refused as needing the table's history, and a monitored expose still skips it, as [above](#anomaly-detection-and-data-quality-monitoring). The messages came from the change released in 0.47.0, on a dbt job and a Lakeflow pipeline for a `library.loans` table, with `fluid generate iac` and a placeholder `DATABRICKS_WAREHOUSE_ID`; nothing ran in a workspace.

**The build or the project** is refused with these:

| Refusal | Refused when | The fix |
| --- | --- | --- |
| `databricks-job-dq-git-source` | The build's `repository` is a Git URL, and an expose it writes has rules. *(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))* Declared rules count too. | Point `repository` at the local dbt project. |
| `databricks-job-dq-model` | The model that writes the expose is not in the project's `model-paths`. | Name the model in `properties.model` (one output per build), or name it after the expose's `binding.location.table`. |
| `databricks-job-dq-not-selected` | The build's selection leaves the model out, so dbt would never run its tests. | *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* Add the model to `properties.select`, or drop `properties.select`. The message names the model. When the build sets no `properties.model`, it also says to set it. Through 0.44.0 the fix said to select the model, or to set `properties.model`; a hybrid-reference build has to set `properties.model` anyway. |
| `databricks-job-dq-reference` | A `labels.references` product is not in `consumes[]`, or the project does not declare exactly one dbt source table named like the consumed expose. | List the product in `consumes[]` with the `exposeId` of its table, and declare that one table as a dbt source. |
| `databricks-job-dq-name` | The project has a singular test with the name of a rule's test. dbt names a test once per project, so the whole job would fail to parse. | Rename the rule's `id`, or the project's test. |
| `databricks-job-dq-path` | The project already holds a file at the path of a generated test. | Move it out of `<test path>/fluid_dq/`, the generated tests' folder. |
| `databricks-job-dq-test-path` | `test-paths` is an empty list, so dbt reads no test file, or its first entry holds an unpaired surrogate. | Leave `test-paths` out (dbt reads `tests/`), or name a directory in plain text. |
| `databricks-job-project-size` | The project is more than 1000 files or 20 MiB. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* Also when the project is within 1000 files and its generated tests take it over. | Take files out of the project. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* For a project over the limit by itself, a build without rules is told to use a Git source, and a build with rules is told to upload fewer files, or to use a Git source and remove the contract rules from the tables the build writes. A project that fits without its tests is told so, and to upload fewer files or remove the contract rules. Through 0.44.0 the message suggested a Git source alone, which a build with rules cannot use, and a project of more than 1000 files by itself, in a build with rules, was refused twice. |

A selection that forge-cli cannot evaluate (by tag, config or state) is not refused. The run's report then says which tests dbt did not run.

#### Declared rules about valid data

*(since 0.33.0, [forge-cli #997](https://github.com/Agenticstiger/forge-cli/pull/997))*

A `fluidVersion: 0.7.7` contract can declare rules about valid data: invariants, identifier formats, bounded placeholder declarations, shared columns and shared attributes (see [Rules about valid data](../concepts/data-rules.md)). Each one that sits on an expose the build writes becomes one more singular test in the uploaded project, at `<test path>/fluid_dq/<model>/fluid_dq_<id>.sql`, next to the tests of `dq.rules`. *(since 0.49.0)* A `dq.rules[]` entry of `type: condition` becomes such a test too:

```text
tests/fluid_dq/orders/fluid_dq_amount_positive.sql
tests/fluid_dq/orders/fluid_dq_status_known.sql
```

- **The name** is `fluid_dq_` plus the rule's id in lower case, with each run of characters outside ASCII letters, digits and `_` turned into one `_`, and leading and trailing `_` dropped (`rule` when nothing is left). A name already taken gets `_2`, `_3` and so on. It differs from the `fluid_<id>` name that [`fluid generate dbt-tests`](../cli/generate.md#declared-rules-as-dbt-tests) gives the same rule, so both can sit in one project, because dbt takes a test name once.
- **The SQL** is Databricks SQL printed from the parsed rule. Every piece of contract text is a Jinja string literal, and each table is a `ref()`. A rule with `unit: percent` compares `100 * violating` with `value * covered`.
- **The severity** is the rule's: `error` fails the test, and `warning` and `info` give `warn`. The file also sets the tag `fluid_dq` and a `meta` with the rule's id and expose.

```sql
-- Declared rule fluid_dq_status_known: written by fluid apply from the contract. Change the contract, not this file.
{{ config(severity="warn", enabled=true, tags=["fluid_dq"], meta={'fluid_rule_id': "status_known", 'fluid_expose_id': "orders"}) }}
select fluid_counts.*
from ({{ "SELECT COUNT(*) AS `covered`, COUNT(CASE WHEN (NOT COALESCE((`t`.`status` IN ('NEW', 'SHIPPED')), FALSE)) THEN 1 END) AS `violating` FROM " }}{{ ref("orders") }}{{ " AS `t`" }}) as fluid_counts
where not ({{ "`violating` = 0" }})
```

The run's report names each one by that name, with the rule's own text, as it does for the rules above:

```text
   contract rules as dbt tests: 1 pass, 1 warn
     ✓ fluid_dq_amount_positive: PASS - amount >= 0 holds, severity error
     ! fluid_dq_status_known: WARN 3 rows - status IN ('NEW', 'SHIPPED') holds, severity warn
```

*(since 0.51.0)* A `0.7.7` expose with a validity window also gets the `validity.*` rules without declaring them, and they run as job tests. A history with a gap between versions fails `validity.chain` until the window declares `chain: none`, and a job build of a timestamp window with an `openEnd` literal is refused.

Four things are refused when the build is planned, as any rule the job cannot run is:

- A rule with no exact Databricks SQL (`databricks-job-dq-rule`). The message names the build, the expose and the rule, and gives the reason, such as `FLUID SQL/1 has no pattern matching`. Restate the rule in FLUID SQL/1 that Databricks runs, or remove it.
- A rule that reads an expose the build does not write (`databricks-job-dq-rule`), for example through a relationship. The dbt project has no model for it. Write those exposes in the same build, or test the rule with `fluid generate dbt-tests` in a project that holds every model it reads.

- A build whose `repository` is a Git URL, when the contract declares such a rule on an expose it writes (`databricks-job-dq-git-source`), as for `dq.rules`.
- A project that already has a test of the same name, or a file at that path (`databricks-job-dq-name`, where the tests of `dq.rules` give `databricks-job-dq-path` for a file). A rule on a contract below 0.7.7 writes no test, and a placeholder declaration with no bound has nothing to test.

The tests above were rendered and their SQL parsed as Databricks SQL by forge-cli's own tests. They were not run in a Databricks workspace.

#### What `fluid apply` prints for each rule

Under `--mode amend-and-build` and `--mode replace-and-build`, `fluid apply` waits for the run (see [Running the job from `fluid apply`](#running-the-job-from-fluid-apply)). When the run has ended, it reads the dbt task's output once and, when it can read it, prints one line for each rule's test, in the contract's order, whether the run succeeded or not. On a failed run the lines come after the task's error and before the tail of dbt's output. They come from the contract alone, so a test that dbt never ran is listed too.

```text
     ✗ orders_required_complete__status: FAIL 1 row - completeness status, severity error
     ✓ orders_customer_id_mostly_set: PASS - completeness customer_id (share >= 0.75), severity error
```

A line is a mark, the test's name, what dbt printed for it, the rule's type and column, and the dbt level it maps to, `error` or `warn`. A share rule shows its limit.

| Mark | dbt printed | Meaning |
| --- | --- | --- |
| `✓` | `PASS` | The test found no row. |
| `!` | `WARN 1 row` | A `warn` test found rows. The count is dbt's. |
| `✗` | `FAIL 3 rows`, or `ERROR` | An `error` test found rows, or a test failed to run (a SQL error, say). |
| `-` | `SKIP` | dbt did not run the test (its model failed, say). |
| `?` | `not in the task's output` | dbt printed no result line for the test. |

A summary line above them counts the outcomes, such as `contract rules as dbt tests: 6 pass, 2 warn, 2 fail, 1 not reported`. When none of the tests appears in the output, one line says so instead: `contract rules as dbt tests: none of the 11 reported in the task's output; dbt stopped before running them, or the run page has the rest`. Databricks keeps only the end of a very long output, and the lines then add `(Databricks kept only its end)`. A build run with `--mode amend`, `create-only` or `replace` starts no run, so nothing is printed, and the tests run on the job's trigger.

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* A rule gets its result from a dbt test line only: the test's name followed by dbt's padding, a run of dots or the bracketed status. A line about a model, a seed, a snapshot, a skipped relation or a source freshness check is not read, so `ERROR creating sql table model main.orders` gives no status to a test named `creating`. Through 0.44.0 any line of the form `N of M <STATUS> <word>` was read as a test's, so a model line could give a status to a test it was not about.

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* When the dbt task's output cannot be read, after a run that succeeded or after the dbt task passed and a later task failed, the report says so instead of listing the rules. The error is cut to one short line with credential values removed (the error class and message here are an example):

```text
   task 'dbt': its output could not be read (ConnectionError: connection reset); the run page lists each rule
```

Through 0.44.0 the report listed the rules from empty output, so it said `none of the 11 reported in the task's output; dbt stopped before running them`, which blamed dbt for a read that failed. When the dbt task itself failed, the line is `task 'dbt': its output could not be read (...)`, without the last clause, and the run page line follows. A build with no contract rules gets no rule line. A failed dbt task whose output cannot be read still gets the `task 'dbt': its output could not be read (...)` line.

Captured live on Databricks Free Edition on 2026-11-12, with a bad row seeded into the table, with the workspace host and the ids replaced. Nine rules became eleven tests. The wrapped error line is joined, and dbt's output is abridged:

```text
🚀 Build 'transform' - started run <run-id> of Databricks job 'fluid fluid_iactest.dq_orders_v1 transform' (<job-id>)
   run page: https://<workspace>/?o=<workspace-id>#job/<job-id>/run/<run-id>
   0:00 RUNNING
   1:08 still RUNNING
   1:59 TERMINATED RUN_EXECUTION_ERROR
❌ Build 'transform' - Databricks run <run-id> ended RUN_EXECUTION_ERROR after 1m59s: Task dbt failed with message: Workload failed, see run output for details.
   task 'dbt': Command 'dbt build --select +orders+' else exit 1 fi returned non-zero exit status 1.
   contract rules as dbt tests: 6 pass, 2 warn, 2 fail, 1 not reported
     ✓ orders_order_id_unique: PASS - uniqueness order_id, severity error
     ✓ orders_required_complete__order_id: PASS - completeness order_id, severity error
     ✗ orders_required_complete__status: FAIL 1 row - completeness status, severity error
     ✓ orders_required_complete__loaded_at: PASS - completeness loaded_at, severity error
     ✓ orders_status_valid: PASS - valid_values status, severity error
     ! orders_country_code_valid: WARN 1 row - valid_values country_code, severity warn
     ✗ orders_amount_nonnegative: FAIL 1 row - valid_values amount, severity error
     ! orders_customer_id_ref: WARN 1 row - valid_values customer_id, severity warn
     ✓ orders_customer_id_mostly_set: PASS - completeness customer_id (share >= 0.75), severity error
     ✓ orders_freshness: PASS - freshness loaded_at, severity warn
     ? orders_schema_conformance: not in the task's output - schema, severity error
   dbt last 30 of 60 lines:
     …
     21:35:32  [ERROR]: in test orders_amount_nonnegative (tests/fluid_dq/orders/orders_amount_nonnegative.sql)
     21:35:32    Got 1 result, configured to fail if != 0
     …
     21:35:32  [WARNING]: in test orders_customer_id_ref (tests/fluid_dq/orders/orders_customer_id_ref.sql)
     21:35:32  [WARNING]: Got 1 result, configured to warn if != 0
     …
     21:35:32  Done. PASS=7 WARN=2 ERROR=2 SKIP=0 NO-OP=0 REUSED=0 TOTAL=11
   run page: https://<workspace>/?o=<workspace-id>#job/<job-id>/run/<run-id>
```

The last rule line, `?`, is the schema rule's test. This run came before a fix that made dbt select that test: dbt found eleven tests and ran ten, and `fluid apply` showed the one it never ran. The two `error` rules failed the run, so `fluid apply` exited `1`. The two `warn` rules did not fail it by themselves.

A second run, on clean data, succeeded, and `fluid apply` exited `0`. The model and all eleven tests passed. Abridged:

```text
🚀 Build 'transform' - started run <run-id> of Databricks job 'fluid fluid_iactest.dq_orders_v1 transform' (<job-id>)
   run page: https://<workspace>/?o=<workspace-id>#job/<job-id>/run/<run-id>
   0:00 RUNNING
   0:57 TERMINATED SUCCESS
   task 'dbt': Done. PASS=12 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=12
   contract rules as dbt tests: 11 pass
     ✓ orders_order_id_unique: PASS - uniqueness order_id, severity error
     ✓ orders_required_complete__order_id: PASS - completeness order_id, severity error
     …
     ✓ orders_schema_conformance: PASS - schema, severity error
✅ Build 'transform' - Databricks run <run-id> succeeded in 57s
```

::: warning Proven live on one run
Each test is rendered in a stand-in for dbt's Jinja context, and a real dbt-core with dbt-duckdb parses the upload and lists every rule's test. The tests also ran on a live Free Edition workspace on 2026-11-12 (`HONESTLY_TESTED.md`, the row for contract DQ rules as dbt tests), in a scratch catalog dropped afterwards. The two runs above are that run: nine rules as eleven tests, a bad row that failed the first, and clean data for the second. The plan after the second run was empty (`+0 ~0 -0`). Not run live: a share below `1.0` that fails, a reference share, and a regex or bounds share (only a passing completeness share was). A Git source with rules is refused by design. Not handled: a versioned dbt model, and a `dbt_project.yml` that sets `+where` or `+limit` on tests, which would change these tests too. dbt's result lines are read from the task's output, so lines that Databricks cut from a long output are reported as not in it. The run page was read through the Jobs API, not in a browser.
:::

## Tables a dbt build writes

dbt's `table` materialization rebuilds a table with `CREATE OR REPLACE`. So after the apply creates a table that a dbt build writes (locally or as a job), the module leaves its definition to dbt. It ignores the table's columns, partitions, clustering, properties and comment, and sets no column mapping. Each apply reports the column drift it no longer reconciles, and `fluid verify` is the gate. *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* The comment is left to dbt too, so the contract's descriptions are not written there; `fluid validate` says so in a note (see [Comments on a dbt-written table](#comments-on-a-dbt-written-table)). The tags are still set.

*(since 0.56.0)* **A generated model takes the table name of its binding.** dbt names a table after its model, and forge names the model after the expose. Where `binding.location.table` has another name, or the expose has a `contract.version`, dbt built a second table beside the one with the grants and tags. The model now has the declared table as its `alias`. The catalog and schema stay those of the dbt profile, or of the Databricks job. The generated profile names those of the first Databricks expose, unless `execution.runtime.resources` of the build names them. A warning, and no alias, so the model keeps its own name (for a table with a row filter or a column mask `generate` [stops instead](#dbt-protected-table-0-56-0)), for: a name that is not plain, such as one with `{{ env.NAME }}`; a name that another expose, model, seed or snapshot uses; a table name that another Databricks expose has in another catalog or schema; a table in another catalog or schema than the profile names; and a table of a build whose models are not named after its exposes (a dimensional or Data Vault layout).

To move a project generated earlier: save your changes to the dbt project, run `fluid generate transformation --overwrite` and build. An incremental model starts in the declared table with an empty table, and a full refresh brings back only what the sources still hold, so copy the rows of the old table first if you need them. Drop the old table when the declared one has the rows and nothing reads the old one.

*(since 0.56.0)* **In a project generated with 0.56.0, a model whose SQL is not written yet no longer replaces a table that exists.** The placeholder that `fluid generate transformation` writes for a table the contract says nothing about now asks first, and stops with one sentence when its table holds a row or is no table. On Databricks a table with a row filter is never filled by a placeholder, so a new contract with a row filter stops until the SQL is written. The role dbt runs with may not see every row, so run dbt as a role that does. A project generated by an earlier version does not have this check: do not run dbt in it while a model has no SQL of its own (a `TODO` line, `cast(null as ...)` for each column, or only `select 1`). Generate it again into an empty folder, or write the SQL first. If dbt already replaced a table, stop and ask who runs the warehouse for the table's history or the last snapshot, then see the [upgrade guide](../upgrading.md).

::: warning Known limitation since 0.26.0: the rebuild drops NOT NULL
The rebuild drops a contract's `required: true`, so `fluid verify` reports the column as a nullability mismatch. The column stays `NOT NULL` only if the dbt model declares it: an enforced model contract with a `not_null` constraint.

```yaml
models:
  - name: orders
    config:
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: string
        constraints:
          - type: not_null
```
:::

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid verify` says why and what to write. For a table a dbt build writes, a column the contract marks `required: true` that the live table holds nullable is a constraints finding, graded as before. The finding now carries a fix: it says that dbt rebuilds the table from the model's SELECT, names the dbt model, and prints the model properties that keep the constraint, an enforced model contract that lists every column with its `data_type` and a `not_null` constraint on each required one:

```text
         Fix: a dbt build writes this table, and dbt rebuilds the table from the model's SELECT, so the NOT NULL on order_id holds only when dbt model 'orders' declares it under an enforced contract (https://docs.getdbt.com/reference/resource-properties/constraints):
           models:
             - name: orders
               config:
                 contract:
                   enforced: true
               columns:
                 - name: order_id
                   data_type: string
                   constraints:
                     - type: not_null
                 - name: amount
                   data_type: decimal(18,2)
                 - name: ordered_at
                   data_type: timestamp
```

The model is the build's `properties.model` when that build writes only this table, and otherwise the model named after the table, as the job's rule tests find it. When a build sets both `properties.select` and `properties.model`, the hint names `properties.model`, even if the selection names another model. `data_type` is the contract's type for the column in the form `fluid verify` compares (lower case, `integer` written as `int`), and the snippet has not been run against dbt-databricks. A table no dbt build writes (one only `fluid apply` creates, or one a Lakeflow pipeline or another engine writes), a dbt-written table with only a nullable mismatch (the contract allows null where the table has NOT NULL), and a type mismatch alone get no hint. See [`fluid verify`](../cli/verify.md#databricks).

<a id="dbt-protected-table-0-56-0"></a>

## A dbt build and a table with a row filter or a column mask

*(since 0.56.0)* The row filter and the column masks are on the table of `binding.location`. A dbt build that would write those rows to another table stops.

- `fluid generate transformation` stops where it cannot give the model the name of the table: a name with `{{ env.NAME }}`, a name that another Databricks expose has in another catalog or schema, or a table in another catalog or schema than the generated profile names. A model that has the name already is left to the check of `fluid apply`. `fluid validate` says so for a name with a placeholder, but not for a project that forge did not generate.
- `fluid apply` asks dbt which tables the run builds (`dbt ls`) before a build on this machine, and stops when the model of such a table builds another one, or a view in its place. This holds for a project that forge generated and that runs with a Databricks profile, also with `engine: dbt` unless the `target` in `profiles.yml` is a template. It does not look at the table of a build with another `repository`. It checks the tables a build names in `outputs`, or, for a build whose `outputs` name no expose, all that no other build names. For a filled-in model of any other table it only warns.
- A build that runs as a Databricks job from an uploaded project is refused when the generated `schema.yml` gives the model another name than the table has. This is not checked when another file of the project names an alias, when the project has snapshots, when the model's entry is in another file, or when another model has the name of the table.
- `fluid generate transformation` also refuses a dbt build that writes Databricks tables in more than one catalog or schema: dbt runs in one. Nothing is compared while a name holds a placeholder.

Ways on:

- dbt would build in another catalog or schema: name the declared ones as `catalog` and `schema` in the build's `execution.runtime.resources` and generate again, or name them in a profile of your own.
- Tables in different schemas: list in `builds[].outputs` what each build writes, or split the build, one for each schema, each with its own `repository` and `execution.runtime.resources`. Generate each into a folder of its own, and take another build's model out of a folder where it already is.
- A name: write `binding.location.table` without a placeholder, with a name no other Databricks expose has in another catalog or schema. Keep your SQL, run `fluid generate transformation --overwrite`, and put the SQL back.

With two builds with a `repository` each, generated into one folder with `-o`, `fluid` does not stop the run of the build that does not own the protected table, so the rows can land in another table. This happens with a new folder too, where `generate` only warns, and not for a table named like its expose. Give each build a folder of its own.

## Lakeflow pipelines

*(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))*

A build with `engine: lakeflow` is a [Lakeflow Declarative Pipeline](https://docs.databricks.com/aws/en/ldp/), and the expose's data-quality rules are its [expectations](https://docs.databricks.com/aws/en/ldp/expectations). You write the SELECT. forge-cli writes the pipeline's source around it: a materialized view with the expose's columns, types and comments, and one expectation per rule in `exposes[].contract.dq.rules`. `fluid apply` provisions one serverless pipeline per build, in the expose's own catalog and schema. Lakeflow records each rule's passed and failed records in the pipeline's event log, the source of the pipeline graph's Data quality tab, and `fluid apply --mode amend-and-build` prints them.

### Opting in

The engine is new in schema 0.7.7, so the contract declares `fluidVersion: "0.7.7"`. The build, from the [worked example](#worked-example-two-products):

```yaml
builds:
  - id: build-capacity
    pattern: embedded-logic
    engine: lakeflow
    outputs: [capacity]
    execution:
      trigger:
        type: manual
      runtime:
        platform: databricks
    properties:
      sql: |
        SELECT s.site_id, CAST(s.tower_height_m * 100 AS DECIMAL(10,2)) AS load_kg,
               CASE WHEN s.tower_height_m > 30 THEN 'A' ELSE 'Z' END AS method,
               current_timestamp() AS _ingested_at
          FROM fluid_iactest_ldp.bronze_sites.sites s
```

- **`pattern: embedded-logic` and `properties.sql`.** The SQL is one query, such as a `SELECT` or a `WITH`, and its result is the table. Read an upstream by its Unity Catalog name, `catalog.schema.table`. A comment before the query and a trailing `;` are fine. A second statement is refused, and so is a string, a backtick name or a `/*` comment left open at the end.
- **`outputs`.** Exactly one expose, bound to a Databricks table (`platform: databricks`, `format: delta_table`). It may be left out when the contract has only that expose.
- **`execution.trigger.type`.** `manual`, or no trigger, makes a triggered pipeline: `fluid apply --mode amend-and-build` starts an update, and so does the pipeline's page. `continuous` keeps the pipeline running. A cron schedule is refused for now. To schedule a triggered pipeline, give a Databricks job a pipeline task.
- **`execution.runtime.platform`.** `databricks`, or leave it out.

A lakeflow build also takes its `id`, `description`, `tags` and `labels`, and in `properties` a `language` (`sql`, the default), `tags` and `labels`. Any other setting, such as retries, notifications, `runtime.timeout`, `runtime.serviceAccount` or a `repository`, is refused, since the pipeline would not honour it.

With `fluidVersion: "0.7.6"`, `fluid validate` refuses the engine:

```text
 1. builds[0].engine: 'lakeflow' (a Databricks Lakeflow Declarative Pipeline) is an engine of the 0.7.7 schema: set the contract's fluidVersion to 0.7.7 to use it
```

### What `fluid apply` provisions for it

| Contract | Databricks object |
| --- | --- |
| The build | A serverless `databricks_pipeline` named `fluid <product> <build>` (*(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* `fluid <product> <build> (<catalog>.<schema>.<table>)`), tagged `fluid_product` and `fluid_build`, that publishes into the expose's catalog and schema. It runs on the `CURRENT` channel, not in development mode. A triggered one does not retry a failed update: `pipelines.numUpdateRetryAttempts` is `0`, where Lakeflow's default is five, since the same rows would fail the same rule. |
| The pipeline's source | A `databricks_workspace_file`, `<table>.sql`, in a folder under the applying identity's home: `.fluid/<product>/<build>/pipeline/`, each id with a digest, so no two products share a folder. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The folder is `.fluid/<product>/<target>/<build>/pipeline/`, with the pipeline's table as its target. |
| `location.schema` | The `databricks_schema`, as for any table, with the contract's tags. |
| `location.table`, `contract.schema` | No table resource. The pipeline creates the table at its first update, as its source defines it. |
| `accessPolicy.grants`, `policy.authz.readers` | `SELECT` and `USE_SCHEMA` on the schema for each reader. The table does not exist yet when they are granted. |

The table's own tags wait for the table too: `fluid apply` sets them after each update it runs that completes (see [Tags on the pipeline's table](#tags-on-the-pipeline-s-table)).

`fluid generate iac` shows the source before an apply. It is the `databricks_workspace_file` in `main.tf.json`, with its text in `content_base64`. For the worked example it reads:

```sql
-- Generated by forge-cli from silver.test.capacity_v1, build build-capacity. Do not edit: change the contract and run fluid apply.

CREATE OR REFRESH PRIVATE MATERIALIZED VIEW `capacity__capacity_key_unique` (
  CONSTRAINT `capacity_key_unique` EXPECT (_fluid_rows = 1) ON VIOLATION FAIL UPDATE
)
COMMENT 'Business key (site_id) must be unique per record.'
AS SELECT `site_id`, count(*) AS _fluid_rows FROM `capacity`
 WHERE `site_id` IS NOT NULL GROUP BY `site_id`;

CREATE OR REFRESH PRIVATE MATERIALIZED VIEW `capacity__capacity_freshness` (
  CONSTRAINT `capacity_freshness` EXPECT (_fluid_newest IS NOT NULL AND _fluid_newest >= current_timestamp() - INTERVAL 93600 SECONDS)
)
AS SELECT max(`_ingested_at`) AS _fluid_newest FROM `capacity`;

CREATE OR REFRESH PRIVATE MATERIALIZED VIEW `capacity__capacity_site_ref` (
  CONSTRAINT `capacity_site_ref` EXPECT (_fluid_found)
)
COMMENT 'Every non-null site_id must exist in Sites.'
AS SELECT c.`site_id` AS _fluid_value, r._fluid_key IS NOT NULL AS _fluid_found
  FROM `capacity` c
  LEFT JOIN (SELECT DISTINCT `site_id` AS _fluid_key FROM `fluid_iactest_ldp`.`bronze_sites`.`sites`) r
    ON c.`site_id` = r._fluid_key
 WHERE c.`site_id` IS NOT NULL;

CREATE OR REFRESH MATERIALIZED VIEW `capacity` (
  `site_id` string NOT NULL COMMENT 'The site\'s id',
  `load_kg` decimal(10,2) NOT NULL,
  `method` string,
  `_ingested_at` timestamp,
  CONSTRAINT `capacity_required_complete` EXPECT (`load_kg` IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT `capacity_method_valid` EXPECT ((`method` IS NULL OR `method` IN ('A', 'B', 'C')))
)
COMMENT 'Each site\'s structural load; it\'s the engineer\'s view.'
TBLPROPERTIES (
  'fluid.product_id' = 'silver.test.capacity_v1',
  'fluid.build_id' = 'build-capacity'
)
AS
SELECT s.site_id, CAST(s.tower_height_m * 100 AS DECIMAL(10,2)) AS load_kg,
       CASE WHEN s.tower_height_m > 30 THEN 'A' ELSE 'Z' END AS method,
       current_timestamp() AS _ingested_at
  FROM fluid_iactest_ldp.bronze_sites.sites s
;
```

- **The check views come first, and the table last.** Your query is the last text in the file, so nothing forge-cli writes can follow it. The order in the file does not order the pipeline: each check view reads the table, so Lakeflow runs it after the table.
- **The columns are the contract's.** Each column has its type, `NOT NULL` where it is `required`, and its `description` as its comment. The expose's `description` is the table's comment. These declared columns are the table's definition. A query whose columns or types do not match them was not tried live.
- **Change the contract, not the file.** Its first line says so. The next apply uploads the source the contract describes.

### Rules as expectations

A rule that one row decides is an expectation on the table, `CONSTRAINT <rule id> EXPECT (...)`. A rule that needs the whole table is checked by a private materialized view in the same pipeline, which is never published to the catalog. The view is named `<table>__<rule id>`, with the id in lower case. Its one expectation carries the rule id as written, so the counts name the rule either way.

| Rule `type` | Where it runs | It passes when |
| --- | --- | --- |
| `completeness` | The table | Each selected column is not null. |
| `valid_values` | The table | Each non-null value meets every declaration the rule reads: it is in the `enum`, matches the `regex` (Spark's `RLIKE`) and is within the `range`. Values the rule lists itself replace the column's declarations, as for the dbt tests (see [What a `valid_values` rule allows](#what-a-valid-values-rule-allows)). |
| `accuracy` | The table | Each non-null value meets `<operator> <threshold>`. *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* A column the schema declares as text, date, time, timestamp, boolean or binary is refused. |
| `uniqueness` | A check view | Each non-null value of the column appears once. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `selector` that lists several columns is one key: each combination of them, among the rows with no NULL in any of them, appears once (below). Through 0.45.0 such a selector was refused as `databricks-lakeflow-rule-unexpressible`. |
| `freshness` | A check view | The newest value is no older than `window`, or younger than it with `operator: "<"`. A table with no row fails. |
| `valid_values` on a column with `labels.references` | A check view | Each non-null value exists in the referenced product's column (see [References to another product](#references-to-another-product)). When the column also declares an `enum`, `regex` or `range`, those run on the table under the same rule id, and the view is `<table>__<rule id>__reference`. |
| `schema` | The column list | The table has the contract's columns and types (above). It adds no expectation. |
| `anomaly_detection`, `drift_detection` | Refused | They are judged against the table's history. |

A null passes the value checks. `completeness` is the rule for nulls.

**Severity** decides what a failing row does:

| `severity` | On the table | On a check view |
| --- | --- | --- |
| `info`, `warn` | `EXPECT`: the row is kept and counted. | Counted. |
| `error` | `ON VIOLATION DROP ROW`: the row is not written, and the drop is counted. | Counted only. A check view has no row of the product to drop. |
| `critical` | `ON VIOLATION FAIL UPDATE`: the update fails, and Databricks rolls back its write to the table. | `ON VIOLATION FAIL UPDATE`, after the table is written: the update fails, and the table keeps what it wrote. |

Of the rules, only a `critical` one can make an update fail, and a failed update fails `fluid apply`. The build also fails when a tag cannot be set (see [Tags on the pipeline's table](#tags-on-the-pipeline-s-table)), when the update cannot be started or read, when it ends `FAILED` or `CANCELED` for another reason, or when the wait reaches its cap. An `error` rule's dropped rows are counted, and the apply goes on. There is no quarantine table, since the dropped rows would sit in a table outside the contract's access policy.

**Thresholds.** The `threshold` of a `completeness`, `uniqueness` or `valid_values` rule is a share. An `error` or `critical` rule of those types must hold for every row: no `threshold`, or `1.0` with `>=` or `==`. Any other share is refused there, because `DROP ROW` and `FAIL UPDATE` act on every failing row. An `info` or `warn` rule may keep its share: its expectation only counts the failing rows, and nothing compares them with the share. An `accuracy` rule's `threshold` is its bound, as for the dbt tests, so a rule of any severity takes it.

**Rule ids** name the expectations and the check views. Each must be a plain identifier (letters, digits and `_`, not starting with a digit), and unique on its expose regardless of case. A check view's name holds at most 255 characters.

#### References to another product

A `valid_values` rule on a column with `labels.references: <product id>[.<expose id>].<column>` checks that each non-null value exists in that product's column. forge-cli finds the product's table through the workspace, as an embedded-SQL build resolves `consumes[]`:

- The product's contract is the one that declares its id, found from the nearest `fluid.workspace.yaml` above the contract and in the roots `FLUID_UPSTREAM_CONTRACTS` lists. Exactly one contract may declare it.
- *(since 0.50.3)* The referenced product must be listed in `consumes[]`, or the operator must name it in `FLUID_QUALITY_REFERENCE_ALLOWLIST`. Otherwise the rule is refused as `databricks-lakeflow-reference-outside-scope`.
- The table is the expose the reference names (only for a product `consumes[]` lists), else the one that `consumes[]` names for the product (`exposeId`). With neither, it is the product's one Databricks table that has the column.
- The upstream contract is read without an `--env` overlay, so an overlay that moves its table is not followed.

A reference that does not resolve this way is refused as `databricks-lakeflow-reference-unresolved`, with the reason. Unlike a dbt job, a pipeline needs no dbt source to check one.

### Running it from `fluid apply`

| `--mode` | The pipeline |
| --- | --- |
| `amend-and-build` | Provisioned, then one update starts now, and the apply waits for it. |
| `replace-and-build` | The same, and the update is a full refresh. |
| `amend`, `create-only`, `replace` | Provisioned only. Start an update from the pipeline's page. Until the first update, the table does not exist. |

The update starts once `tofu apply` has succeeded. `--build-id <id>` starts only that build's update. The pipeline is the one this apply provisioned: the apply finds it in its own OpenTofu state by its `fluid_product` and `fluid_build` tags, as it finds a dbt job. A continuous pipeline is not started, since Databricks keeps it running. Its table's tags are still set, once the table exists. Until then, the apply says the next apply sets them.

What an update prints, captured live on Databricks Free Edition on 2026-11-13 for the [worked example](#worked-example-two-products), with the workspace host and the ids replaced:

```text
🚀 Build 'build-capacity' - started update <update-id> of Lakeflow pipeline 'fluid silver.test.capacity_v1 build-capacity' (<pipeline-id>)
   pipeline page: https://<workspace>/#joblist/pipelines/<pipeline-id>
   0:00 CREATED
   0:01 WAITING_FOR_RESOURCES
   0:17 INITIALIZING
   0:24 SETTING_UP_TABLES
   0:31 RUNNING
   0:49 COMPLETED
   data quality (the pipeline graph's Data quality tab):
     ✗ capacity_required_complete  error    capacity: passed 3, failed 1 (dropped 1)
     ⚠ capacity_method_valid       warn     capacity: passed 2, failed 2
     ✓ capacity_key_unique         critical capacity__capacity_key_unique: passed 3, failed 0
     ✓ capacity_freshness          warn     capacity__capacity_freshness: passed 1, failed 0
     ✓ capacity_site_ref           warn     capacity__capacity_site_ref: passed 3, failed 0
   tags: 8 on fluid_iactest_ldp.silver_capacity.capacity, 1 on its columns
✅ Build 'build-capacity' - update <update-id> completed in 54s
```

- The pipeline's page comes first. Then each state the update enters gets a line, with the time since it started, and a `still <state>` line follows each minute while nothing changes.
- When the update ends, one line per rule gives its counts from the update's event log. The table's expectations come first, then the check views'. A line is a mark, the rule id, its severity, the dataset (the table, or the rule's check view) and the counts. An `error` rule on the table adds the rows it dropped.
- Then come the tags the apply set, and the time the build took.

| Mark | Meaning |
| --- | --- |
| `✓` | No row failed. |
| `⚠` | Rows failed an `info` or `warn` rule, which only counts them. |
| `✗` | Rows failed an `error` or `critical` rule. |
| `?` | No counts: a `critical` rule that failed (Lakeflow may record nothing for it), or a dataset the update did not refresh. |

In this run, the `error` rule dropped the site that has no height, and the `warn` rule counted the two sites whose `method` is `Z`. The update completed, so the apply exited `0`.

**When the update fails.** An update that ends `FAILED` or `CANCELED` fails its build, and the apply exits `1`. The apply prints the rule counts, then up to three of the update's errors. A failed expectation's error quotes the record that failed it (Databricks' `Input data:` and `Output record:`), a row of the table or of what its query read. That part is cut, because a terminal or a CI log has more readers than the table. The update's event log on the pipeline's page shows it.

Live on 2026-11-12, a duplicate `site_id` seeded into the upstream failed the update. That run came before two changes to this output, so it is shown here as forge-cli 0.30.0 prints it: the record is cut, and the `warn` rule is marked `⚠`. Abridged, with the ids replaced and the wrapped line joined:

```text
   1:00 FAILED
   data quality (the pipeline graph's Data quality tab):
     ✗ capacity_required_complete  error    capacity: passed 4, failed 1 (dropped 1)
     ⚠ capacity_method_valid       warn     capacity: passed 3, failed 2
     ✗ capacity_key_unique         critical capacity__capacity_key_unique: passed 0, failed 1
     ✓ capacity_freshness          warn     capacity__capacity_freshness: passed 1, failed 0
     ✓ capacity_site_ref           warn     capacity__capacity_site_ref: passed 4, failed 0
❌ Build 'build-capacity' - update <update-id> of Lakeflow pipeline 'fluid silver.test.capacity_v1 build-capacity' (<pipeline-id>) ended FAILED.
   Update <update-id> is FAILED since flow fluid_iactest_ldp.silver_capacity.capacity__capacity_key_unique failed an expectation check. - [EXPECTATION_VIOLATION.VERBOSITY_ALL] Flow 'fluid_iactest_ldp.silver_capacity.capacity__capacity_key_unique' failed to meet the expectation. Violated expectations: 'capacity_key_unique'. (the record is not printed here: the update's event log on the pipeline's page shows it)
```

The `critical` uniqueness rule failed the update, and the table kept the duplicate: a check view runs after the table is written. Lakeflow recorded the check's failure but no passed count, so the line reads `passed 0`.

**How long it waits.** `FLUID_DATABRICKS_RUN_TIMEOUT_SECONDS` caps the wait, in whole seconds, as for a dbt job. Unset, the cap is an hour. At the cap, the pipeline is stopped and the build fails. Ctrl-C, SIGTERM and SIGHUP stop it too, also while the start request is in flight. After five failed reads of the update in a row, the apply stops waiting and leaves the update as it is.

**It needs `databricks-sdk`.** Without the `[databricks]` extra, an apply that would start an update, or set a continuous pipeline's tags, is refused before anything is applied, as for a dbt job (see [Running the job from `fluid apply`](#running-the-job-from-fluid-apply)). `--dry-run` is not refused. It names what it would do. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The pipeline name ends with `(<catalog>.<schema>.<table>)`, which the line below, an older capture, does not show:

```text
🔍 [DRY RUN] Build 'build-capacity' - would start an update of Lakeflow pipeline 'fluid silver.test.capacity_v1 build-capacity' and wait for it.
```

Under `replace-and-build` it reads `would start an update (full refresh) of`, and for a continuous pipeline `would set the tags of continuous Lakeflow pipeline`.

#### Tags on the pipeline's table

A pipeline's table gets the same tags as a table forge-cli owns: the product's tags, and each column's `sensitivity` (see [Comments and product tags](#comments-and-product-tags)). OpenTofu cannot set them, because the table does not exist when it runs. So `fluid apply` sets them after each update it runs that completes, and on a continuous pipeline's table once it exists. A failed update sets none. Each time it sets them:

- A declared tag is set, and a changed value is replaced.
- A tag the contract no longer declares is removed when the deploying identity set it (the tag's `updated_by`). So a label the contract dropped goes, whatever ran the updates since. A tag a steward set stays, and so does a tag the table inherits.
- When the deploying identity cannot be read, nothing is removed, and the apply says so.
- A tag that cannot be set or removed fails the build. Re-run `fluid apply --mode amend-and-build`.

Tags on a pipeline's table survive later updates and full refreshes (measured on Free Edition). An update started in Databricks, from the pipeline's page or a job, sets no tags. Live, after `site_id` lost its `sensitivity` in the contract, the second apply planned `+0 ~0 -0`, ran an update in 52 s and removed the column's tag. The 8 table tags stayed:

```text
   tags: 8 on fluid_iactest_ldp.silver_capacity.capacity, 0 on its columns
```

### Next to the pipeline's table

The pipeline owns its table. Only the pipeline writes it, and the table's comments are the definition's: a `COMMENT ON` run from outside is reset by the next update. What would compete with the pipeline is refused:

| Refusal | Refused when | The fix |
| --- | --- | --- |
| `databricks-lakeflow-enforcement` | The expose has `policy.authz.columnRestrictions` or `rowFilters`. Lakeflow binds masks and row filters only in the pipeline's definition, which forge-cli does not write yet. | Remove them, or write the expose with a dbt build. |
| `databricks-lakeflow-write-grant` | A principal would get more than read access, `MODIFY` say. | Grant `read`, `select` or `query` only. |
| `databricks-lakeflow-partitions` | The binding declares partitions. | Remove them. |
| `databricks-retention-unmapped` | The expose sets `lifecycle.expire`. | Remove it. |
| `databricks-lakeflow-writers` | Another build writes the expose. Two lakeflow builds that publish one table are `databricks-lakeflow-table-shared`. | Write the expose with one lakeflow build only. |
| `databricks-lakeflow-schema-shared` | Another expose of the contract is in the same schema. Readers get `SELECT` on the schema, so they would read it too. | Give the lakeflow-built expose a schema of its own. |
| `databricks-lakeflow-schema-not-owned` | A reader would get `SELECT` on the schema, and at plan the schema already holds a table or view the contract does not declare. Nothing is applied. | Bind the expose to a schema of its own, or move those tables out of it. |
| `databricks-alert-recipient` | The expose has an `observability.onBreach` entry. No data quality monitoring or owner alert covers a pipeline's table. | Remove the entry. |

Some things are set up at or right after `tofu apply`, before the pipeline's first update creates the table. They leave a pipeline's table out for now, and `fluid validate` warns about each one the contract asks for:

- **Unity Catalog primary and foreign keys** ([forge-cli #860](https://github.com/Agenticstiger/forge-cli/pull/860)). A pipeline's table takes them only in its definition, which forge-cli does not write yet.
- **Data quality monitoring** (see [Data quality monitoring](#data-quality-monitoring)). A freshness or completeness SLO on the expose turns on no monitor. The `dq.rules` are the pipeline's expectations, counted on each update. To say so in the contract, set `contract.dq.monitoring.enabled: false`.
- **A metric view** from `semantics` (see [Metric views](#metric-views)).
- **The Genie space** of `extensions.databricksGenie` ([forge-cli #863](https://github.com/Agenticstiger/forge-cli/pull/863)). The space leaves the table out. A product whose tables are all a pipeline's gets no space, and a space an earlier apply made for it is left as it is.

With a `qos.freshnessSLO` on the expose, for example:

```text
✅ Valid FLUID contract (schema v0.7.7)
⚠️  1 warning(s)
Validation Warnings:
====================
 1. exposes[0] (capacity) is published by a Lakeflow pipeline: fluid apply turns on no data quality monitoring for its table, so qos.freshnessSLO is not monitored. Its contract.dq.rules are the pipeline's expectations, counted on each update. Set contract.dq.monitoring.enabled to false to say so in the contract.
```

### What a lakeflow build refuses

`fluid validate`, `fluid generate iac` and `fluid apply` refuse what the pipeline would take and not honour, with the fix. Through 0.44.0, `fluid plan` did not run these checks and wrote a plan for such a contract. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan` refuses it too, with the error `fluid apply` gives (see [What `fluid plan` refuses](../cli/plan.md#what-fluid-plan-refuses)). `fluid apply` refuses before anything is applied. With a cron trigger, `fluid validate` says:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.7)

Validation Errors:
==================
 1. builds[0] (build-capacity) has execution.trigger.type 'schedule'; a lakeflow build is triggered (manual: fluid apply --mode amend-and-build starts an update, and so does the pipeline's page) or continuous. Use trigger type manual or continuous, and schedule a triggered pipeline in Databricks (a job with a pipeline task) until forge-cli does.
```

`fluid generate iac` and `fluid apply` stop with `unsupported_binding`, and the `kind` is the code of the refusal:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: databricks-lakeflow-trigger-unsupported
  error: builds[0] (build-capacity) has execution.trigger.type 'schedule'; a lakeflow build is triggered (manual: fluid apply --mode amend-and-build starts an update, and so does the pipeline's page) or continuous.
  remediation: ['Use trigger type manual or continuous, and schedule a triggered pipeline in Databricks (a job with a pipeline task) until forge-cli does.']
```

The refusals of the build and its rules (those of the table are [above](#next-to-the-pipeline-s-table)):

| Refusal | Refused when |
| --- | --- |
| `databricks-lakeflow-pattern` | The build is not `pattern: embedded-logic` with SQL in `properties.sql`. |
| `databricks-lakeflow-query` | `properties.sql` is not one query: a second statement, a `;` inside it, or a string, backtick name or `/*` comment left open. |
| `databricks-lakeflow-trigger-unsupported` | The trigger is not `manual` or `continuous`. |
| `databricks-lakeflow-setting-unsupported` | The build sets anything else (see [Opting in](#opting-in)). |
| `databricks-lakeflow-platform` | `execution.runtime.platform` is not `databricks`. |
| `databricks-lakeflow-outputs` | The build does not write exactly one expose bound to a Databricks table. |
| `databricks-lakeflow-rule-unexpressible` | A rule no expectation can express: `anomaly_detection` (whatever the monitoring says), *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* an `accuracy` rule over a column the schema declares as text, date, time, timestamp, boolean or binary, `drift_detection`, or a rule the rule reader refuses, such as a `valid_values` rule with no allowed values. The dbt tests read rules with the same reader, so the rule checks in [What the rules refuse](#what-the-rules-refuse) apply here too, as this refusal. |
| `databricks-lakeflow-rule-id` | A rule id that is not a plain identifier, two rules of one expose with the same id regardless of case, or a check view name over 255 characters. |
| `databricks-lakeflow-rule-threshold` | An `error` or `critical` rule with a share. |
| `databricks-lakeflow-reference-unresolved` | A `labels.references` product that the workspace does not resolve to one Databricks table with that column. |
| `databricks-lakeflow-reference-outside-scope` | *(since 0.50.3)* A `labels.references` product that `consumes[]` does not list and `FLUID_QUALITY_REFERENCE_ALLOWLIST` does not name. |
| `databricks-lakeflow-rule-column` | A rule checks a column the table does not have, because the column's name was refused. |
| `databricks-lakeflow-range` | A `range` bound that is not a finite number. |
| `databricks-lakeflow-literal-unsafe` | An allowed value or a regex that holds `${`, or a table or column comment that holds a control character or a line break. A Lakeflow source file substitutes `${name}` from the pipeline's settings, so `${` would not stay literal. A comment with `${` is refused for every Databricks table, as `databricks-comment-unsafe`. |

Removing a pipeline from the contract needs `--allow-data-loss`, since deleting a pipeline can delete its table. Its source file and folder go without it.

### `fluid verify` on a pipeline's table

`fluid verify` checks a pipeline's table as it checks any Databricks table (see [`fluid verify`](#fluid-verify)), with these differences:

- **Before the first update,** the table does not exist, which is `CRITICAL`. The fix is the pipeline's: `Its Lakeflow pipeline creates it on its first update: run fluid apply --mode amend-and-build, or start an update from the pipeline's page`.
- **The columns** are checked against the definition, which keeps `required` as `NOT NULL`.
- **The tags and comments** are checked as on a table forge-cli owns. A missing tag's fix is `fluid apply --mode amend-and-build`, since an update run from Databricks sets none.
- **Masks, row filters and retention** are skipped. A pipeline's table cannot declare them.
- **The pipeline itself** is not checked. The jobs check covers dbt builds only.

Live, after the first update, `fluid verify` passed the columns, types, constraints and location, and all 10 tags and 2 comments: 8 table tags, the column's tag and the schema's `data_classification`. Its `USE CATALOG` check failed, as it should: the scratch catalog's owner had not granted it to `account users` (see [`USE CATALOG` is the owner's to grant](#use-catalog-is-the-owner-s-to-grant)).

### Worked example: two products

The live runs used two products in one workspace: a table of sites, and a lakeflow product that reads it and states six rules. The catalog was a scratch one, `fluid_iactest_ldp`, dropped afterwards. Use an existing catalog of yours, as in [A minimal contract](#a-minimal-contract).

```text
fluid.workspace.yaml            # version: 1
sites/contract.fluid.yaml
capacity/contract.fluid.yaml
```

`sites/contract.fluid.yaml` is a plain Databricks table:

```yaml
fluidVersion: "0.7.7"
kind: DataProduct
id: bronze.test.sites_v1
name: Sites
domain: test
metadata:
  layer: Bronze
  owner:
    team: test-team
exposes:
  - exposeId: sites
    kind: table
    binding:
      platform: databricks
      format: delta_table
      location:
        database: fluid_iactest_ldp
        schema: bronze_sites
        table: sites
    contract:
      schema:
        - name: site_id
          type: STRING
          required: true
        - name: tower_height_m
          type: DOUBLE
```

`capacity/contract.fluid.yaml` builds its table with a pipeline:

```yaml
fluidVersion: "0.7.7"
kind: DataProduct
id: silver.test.capacity_v1
name: Capacity
description: The tower's capacity, one row per site.
domain: test
labels:
  data-classification: internal
metadata:
  layer: Silver
  owner:
    team: test-team
consumes:
  - productId: bronze.test.sites_v1
    exposeId: sites
exposes:
  - exposeId: capacity
    kind: table
    version: 1.0.0
    description: Each site's structural load; it's the engineer's view.
    binding:
      platform: databricks
      format: delta_table
      location:
        database: fluid_iactest_ldp
        schema: silver_capacity
        table: capacity
      principals:
        group:analysts: account users
    contract:
      schema:
        - name: site_id
          type: STRING
          required: true
          description: The site's id
          sensitivity: internal
          labels:
            references: bronze.test.sites_v1.site_id
        - name: load_kg
          type: DECIMAL(10,2)
          required: true
        - name: method
          type: STRING
          validationRules:
            - type: enum
              constraint: A,B,C
        - name: _ingested_at
          type: TIMESTAMP
      dq:
        rules:
          - id: capacity_key_unique
            type: uniqueness
            selector: site_id
            threshold: 1.0
            operator: ">="
            severity: critical
            description: Business key (site_id) must be unique per record.
          - id: capacity_required_complete
            type: completeness
            selector: load_kg
            threshold: 1.0
            operator: ">="
            severity: error
          - id: capacity_method_valid
            type: valid_values
            selector: method
            threshold: 1.0
            operator: ">="
            severity: warn
          - id: capacity_freshness
            type: freshness
            selector: _ingested_at
            window: PT26H
            operator: "<="
            severity: warn
          - id: capacity_schema
            type: schema
            selector: "*"
            severity: error
          - id: capacity_site_ref
            type: valid_values
            selector: site_id
            threshold: 1.0
            operator: ">="
            severity: warn
            description: Every non-null site_id must exist in Sites.
accessPolicy:
  grants:
    - principal: group:analysts
      permissions: [read]
      resources: ["$.exposes[?(@.exposeId=='capacity')]"]
builds:
  - id: build-capacity
    pattern: embedded-logic
    engine: lakeflow
    outputs: [capacity]
    execution:
      trigger:
        type: manual
      runtime:
        platform: databricks
    properties:
      sql: |
        SELECT s.site_id, CAST(s.tower_height_m * 100 AS DECIMAL(10,2)) AS load_kg,
               CASE WHEN s.tower_height_m > 30 THEN 'A' ELSE 'Z' END AS method,
               current_timestamp() AS _ingested_at
          FROM fluid_iactest_ldp.bronze_sites.sites s
```

- `binding.principals` maps `group:analysts` to `account users`, a group every workspace has, which stood in for a real one.
- `capacity_site_ref` checks `site_id` against the upstream through `labels.references`, and `consumes[]` names the upstream's expose.
- `capacity_schema` adds no expectation: the column list is the check.

Apply the upstream, load it, then build the product:

```bash
export DATABRICKS_HOST=https://<workspace>.cloud.databricks.com
export DATABRICKS_TOKEN=<token>
export DATABRICKS_WAREHOUSE_ID=<your-warehouse-id>
fluid validate capacity/contract.fluid.yaml
fluid apply sites/contract.fluid.yaml --yes
fluid apply capacity/contract.fluid.yaml --mode amend-and-build --yes
fluid verify capacity/contract.fluid.yaml
```

`DATABRICKS_WAREHOUSE_ID` is needed for a product whose only table is a pipeline's too: `fluid plan` and `fluid apply` refuse any Databricks contract without it, and `fluid validate` warns *(since 0.59.0; through 0.58.0 it refused too)*. Between the two applies, the live run loaded four sites into the upstream, two of them bad:

```sql
INSERT INTO fluid_iactest_ldp.bronze_sites.sites VALUES
  ('S1', 40.0), ('S2', 25.0), ('S3', NULL), ('S4', 35.0);
```

`S3` has no height, so its `load_kg` is null and the `error` completeness rule drops it. `S2` is not over 30 m and `S3` has no height, so both get the `method` `Z`, which the `warn` rule counts. The table holds three sites.

The product's apply planned and applied six resources: the schema, its `data_classification` tag, the readers' grant, the pipeline, its source file and its folder. Then it ran the update shown in [Running it from `fluid apply`](#running-it-from-fluid-apply). A second apply with nothing changed planned no change.

::: warning Proven live on two runs
The emitter and the build phase have unit tests against a stubbed Pipelines and tag API, and the module passes `tofu validate` against provider 1.140.0. There is no stand-in workspace tier for pipelines. The worked example ran on a live Free Edition workspace twice (`HONESTLY_TESTED.md`, the Lakeflow rows of 2026-11-12 and 2026-11-13), each time in a scratch catalog dropped afterwards. The update took 44 s on the first run and 54 s on the second, and the event log's counts were what the rules promise. A seeded duplicate failed the update with Lakeflow's `EXPECTATION_VIOLATION` error, and the apply exited `1`. That run also found that Lakeflow retried the failed update by itself, which is why a triggered pipeline now retries nothing. The second run removed a dropped label's tag. Measured too: an outside `COMMENT ON` is reset by the next update, tags survive a refresh and a full refresh, and two pipelines can update at once on Free Edition. Not run live: `replace-and-build`, a continuous pipeline, a table that exists outside its pipeline, a grant to a real group, a steward's tag, a tag list longer than one page, a failing `critical` rule with today's output (one ran live on 2026-11-12, before the record was cut), and a `critical` rule on the table itself. No live run looked at the Data quality tab: the counts above are the event log's.
:::

## Landing a DuckDB acquisition

*(since 0.27.0, [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801))*

A DuckDB acquisition build (`pattern: acquisition`, `engine: duckdb`) whose expose is on Databricks used to write a local file and report success with nothing in Databricks. It now lands the data in the table `fluid apply` created, in three steps:

1. **Mask and stage.** The runner applies `policy.privacy.masking` (hash, tokenize, encrypt or mask columns) and writes Parquet under `.fluid/staging`, so masked values are all that leaves the machine.
2. **Upload.** The file goes through the Files API, in one `PUT` (5 GiB limit), to `<volume>/<product>/<build>/<run id>/<file>.parquet`. The volume is `DATABRICKS_STAGING_VOLUME`, `/Volumes/<catalog>/<schema>/<volume>` with three plain identifiers, read from the environment only: a contract that named a path could aim the upload anywhere the credential reaches. Give staging a volume of its own.
3. **Load.** One statement runs on `DATABRICKS_WAREHOUSE_ID`: `INSERT OVERWRITE c.s.t (cols) SELECT cols FROM read_files('<the staged file>', format => 'parquet')`. It is a full refresh by column name that reads only this run's file, and it keeps the table's definition, grants, tags, row filter and masks. The run fails when the rows loaded differ from the rows in the file.

The staged files are always deleted: after success, after a failure, after a short load and on Ctrl-C (an `INSERT` the warehouse has answered for is cancelled first). A file that cannot be deleted fails the run and is named first. Each load also deletes what earlier runs of the same build left under `<volume>/<product>/<build>/`, but only run-id-named directories holding nothing but Parquet files, all more than an hour old; this runs under the deploy credential, which is why the volume should be its own. The run record carries `facets.databricks_load`: the table, the rows, where the count came from, the staging path, whether the staged files were deleted and how many earlier runs' leftovers were swept.

*(since 0.28.0, [forge-cli #835](https://github.com/Agenticstiger/forge-cli/pull/835))* After a load that finishes, the landing leaves nothing behind:

- **Volume directories.** After the load, it removes the build's directory `<volume>/<product>/<build>/` and then the product's `<volume>/<product>/`, each only once it lists empty. The Files API deletes only an empty directory, so a directory another run or build still uses stays. On Ctrl-C the empty volume directories are not pruned. The volume itself is never removed. A failure here is logged and does not fail the run, since an empty directory holds no data.
- **The local copy.** The masked Parquet file under `.fluid/staging/<build>/` is deleted after the load attempt, whether it succeeded or failed, and the build's directory with it once empty. On a load that completed, `facets.databricks_load.local_staging_deleted` says whether it went. After a failed load there is no facet, and the stream's error says so.
- **When the delete fails.** A local file that cannot be deleted fails the run. The error reads `databricks load: could not delete the local staged copy, which holds the landed data; delete it: <path> (<ExcName>: <reason>)`, after the load's own error if the load failed. The file holds the landed data, so delete it by hand.

From the code and tests at v0.28.0, against the in-process stand-in. The load itself ran live on 2026-11-04; the clean-up above did not.

The runner never creates or alters a table. A missing table fails the run and names `fluid apply`. A build with more than one stream is refused when it runs. *(since 0.56.0)* So is a build with several streams whose later output is a Databricks table. Through 0.55.0 only the first output was looked at. Write one build per stream.

::: warning Proven live on one run
Proven against an in-process stand-in, and on a live Free Edition workspace on 2026-11-04 (`HONESTLY_TESTED.md`, the 2026-11-04 row): 5 rows loaded, the email column hashed, the staged files deleted from the volume, a second run overwrote the table, and the column masks, the row filter and a scoped grant were enforced after the `INSERT OVERWRITE`. That run also showed the empty volume directories and the local masked copy left behind, which the landing now removes; that clean-up was not re-run live. Not recorded as tried live: the Files API's limits.
:::

What is refused, before the table exists where `fluid validate` or `fluid apply` can tell:

| Refusal | Why |
| --- | --- |
| `databricks-landing-unsupported` | An acquisition writing a Databricks expose with a source mode other than `full_refresh`, or a sink format other than `parquet`. A `{{ env.X }}` placeholder there is skipped only by `fluid validate`; at apply one still unresolved is refused. |
| `databricks-masking-invalid` | A `policy.privacy.masking` rule the runner cannot apply, such as `k_anonymity`, an unknown strategy, or `masking` that is not a list. |
| `databricks-governance-unmapped` | `policy.privacy.masking` on an expose that is not written only by DuckDB acquisitions (see [What masks and filters refuse](#what-masks-and-filters-refuse)). |

## What validate refuses

*(from 0.55.0, [forge-cli #1517](https://github.com/Agenticstiger/forge-cli/pull/1517))* `fluid verify` reports a table that `fluid apply` refuses as an error, with or without `--strict`. It used to skip the expose.

`fluid validate` refuses what would apply with exit 0 and not be enforced:

- a host in the contract, on a binding or a build;
- Iceberg and a `packaging` block;
- the governance fields that are not mapped (`policy.privacy.rowLevelPolicy`, `binding.governance`, and `policy.privacy.masking` on an expose a DuckDB acquisition does not alone write), a `lifecycle.expire` the table's shape cannot keep (see [Retention](#retention)), an acquisition the landing cannot run (see [Landing a DuckDB acquisition](#landing-a-duckdb-acquisition)), an `accessPolicy` grant whose `resources` forge-cli cannot evaluate (see [Scoping a grant to an expose](#scoping-a-grant-to-an-expose)), a column restriction or row filter Unity Catalog cannot express, and a label set that collides or exceeds 50 tags (see [Column masks and row filters](#what-masks-and-filters-refuse) and [Governance tags](#governance-tags));
- a `binding.location.region` that is not a plain lower-case region name, two exposes that declare different regions, and, with a `sovereignty` block, a placement the policy refuses (see [Residency](#residency));
- a `binding.location` key the module would drop (`path` and others). `region` is read: see [Residency](#residency);
- *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* a contract data-quality rule, on an expose a dbt job writes, that no dbt test can run as written (see [What the rules refuse](#what-the-rules-refuse));
- *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* a lakeflow build setting the pipeline would not honour, a rule no expectation can express, and what would compete with the pipeline for its table (see [What a lakeflow build refuses](#what-a-lakeflow-build-refuses) and [Next to the pipeline's table](#next-to-the-pipeline-s-table));
- a description with a backslash or `${`, a label set that becomes one of the product's own tag keys, a tag value over 256 characters, more than 1,000 column tags on a table, and a `certification` label other than `certified` *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* (see [Comments and product tags](#comments-and-product-tags) and [Certification](#certification));
- duplicate partitions;
- `binding.encryption`, two exposes bound to one table, and an `observability.onBreach` entry that cannot be mapped to the owner alert (see [Emailing the owner](#emailing-the-owner));
- a column type Databricks has no mapping for (it would be created as `string`), or would reject. *(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* The dialect spellings `int64`, `float64`, `datetime2` and `uniqueidentifier` are mapped now, to `BIGINT`, `DOUBLE`, `TIMESTAMP_NTZ` and `STRING`; through 0.44.0 each was refused as `databricks-column-type`. A type with no Databricks type, such as `bit`, is still refused, and when a dbt build that runs as a job writes the table, `fluid validate` reports it for the table and again for the dbt project, next to a message that the build writes no Databricks expose;
- *(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* a column type of a dbt build's exposes that the build's adapter has no native type for, and a dbt build that writes a Databricks table and sets no `execution.runtime.platform` (see [Column types in a dbt project](../cli/generate.md#column-types-in-a-dbt-project) and [Setting where a dbt build runs](#setting-where-a-dbt-build-runs));
- a `semantics` block a metric view cannot hold *([forge-cli #865](https://github.com/Agenticstiger/forge-cli/pull/865), since 0.30.0)* (see [What metric views refuse](#what-metric-views-refuse)).

It warns when a `DECIMAL` has no scale, because it would keep no fractional digits. *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* It also warns about a `contract.dq.monitoring.window` other than one day on an expose that turns on data quality monitoring, since the window is not applied (see [Data quality monitoring](#data-quality-monitoring)). *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* It warns when a Lakeflow pipeline's table asks for Unity Catalog keys, data quality monitoring, a metric view or a Genie space, which `fluid apply` does not set up on such a table yet (see [Next to the pipeline's table](#next-to-the-pipeline-s-table)).

## CLI commands

```bash
fluid validate contract.fluid.yaml
fluid generate iac contract.fluid.yaml --out iac
fluid plan contract.fluid.yaml --out plans/plan.json
fluid apply contract.fluid.yaml --yes
fluid verify contract.fluid.yaml
fluid test contract.fluid.yaml
fluid genie apply products/ --estate <id>
fluid diff contract.fluid.yaml
fluid publish contract.fluid.yaml
fluid doctor --verbose
fluid auth logout databricks <profile>
```

`fluid apply` routes through OpenTofu automatically for `platform: databricks`, as for the other clouds; there is no flag. It verifies `bundleDigest` and `planDigest` before any `tofu apply`.

### `fluid verify`

Install the extra first: `pip install 'data-product-forge[databricks]'`. Verify reads the live Unity Catalog table and checks these:

1. **Columns** against the contract. A missing column or a changed type is `CRITICAL`; an extra column is `INFO`; a nullability mismatch is graded as for the other warehouses. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* On a table a dbt build writes, a required column that is nullable also gets the dbt model properties that keep its NOT NULL (see [Tables a dbt build writes](#tables-a-dbt-build-writes)).
2. **`USE CATALOG`** for every reader (or `ALL PRIVILEGES`), read from the catalog's effective permissions. A reader without it is `CRITICAL`, and the finding carries the `GRANT` its owner runs. A privilege a group conveys counts ([forge-cli #775](https://github.com/Agenticstiger/forge-cli/pull/775)).
3. **Residency** (`residency`): the workspace's metastore region against `binding.location.region`. Skipped when the contract declares none. See [Residency](#residency).
4. **Governance tags** (`governance_tags`): every tag the contract implies is on the table and its schema, with its value. Skipped when the module sets no tag and no comment, which a table now seldom satisfies, since it carries the product's tags. See [Governance tags](#governance-tags). *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* It also checks the product's tags on the table, the column tags and the comments (the table's and each described column's must equal the contract's, except on a table a dbt build writes), and reads each tag list to its last page.
5. **Column masks and row filter** (`row_filter_masks`): the expected, content-hashed function names against the table's live `row_filter` and each column's `mask`, and each bound function read back for its owner (this verify's identity or the table's owner), body, parameters and return type. A missing or different binding is `CRITICAL`, with `fluid apply` as the fix. Skipped when the contract restricts nothing. See [Column masks and row filters](#column-masks-and-row-filters).
6. **Jobs**: each dbt build with `execution.runtime.platform: databricks` that writes the expose has exactly one job of its name. None means `fluid apply` did not run or the job was deleted. Several mean an apply without its state created a duplicate. A job that is `PAUSED` while its table's masks or row filter are not in place also fails, with `fluid apply` as the fix.
7. **Retention** (`retention`, [forge-cli #801](https://github.com/Agenticstiger/forge-cli/pull/801), since 0.27.0): skipped when the contract sets no `lifecycle.expire`. It reads the live table's `delta.logRetentionDuration` and `delta.deletedFileRetentionDuration` (Delta's defaults when unset). `fail`, `CRITICAL`, when the longer of the two exceeds `lifecycle.retention` or one is not an interval; the fix is the `ALTER TABLE … SET TBLPROPERTIES` that sets both, or a longer retention. `warn` when predictive optimization is off for the table (enable it, or schedule `VACUUM`), or when Unity Catalog returned no table properties and Delta's defaults were assumed (check `SHOW TBLPROPERTIES`). See [Retention](#retention).

8. **Owner alerts** (`owner_alerts`): *(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* the owner breach alert of each expose that turns monitoring on, in a contract with `metadata.owner.email` (see [Emailing the owner](#emailing-the-owner)). Skipped when no alert is expected: `no owner breach alert is expected: the expose sets no SLO, or the contract no metadata.owner.email`. The owner's address never appears in the report.

   | Outcome | Result |
   | --- | --- |
   | The alert is there once, running, emailing the owner alone, and its last evaluation is not an error | `pass`: `1 owner alert(s) present, one each, emailing the owner` |
   | No alert of that name | `fail`: `no alert named '<name>'`. Fix: run `fluid apply`; if the alert exists, share it with the identity that runs verify. |
   | Two or more of that name | `fail`: `2 alerts are named '<name>' (ids ...)`. Fix: keep the one in the apply's state and delete the others. |
   | Paused | `fail`: `alert '<name>' is paused, so no one is told of a breach`. Fix: `fluid apply` starts it again. |
   | It emails anyone but the owner, or more than the owner | `fail`: `alert '<name>' does not email metadata.owner.email alone`. Fix: `fluid apply` sets the owner as its one recipient. |
   | Its evaluation state is `ERROR` | `fail`: `alert '<name>' cannot evaluate its query (state ERROR), most likely because its identity cannot read system.data_quality_monitoring.table_results`. Fix: an account admin grants `USE CATALOG` on `system`, `USE SCHEMA` on `system.data_quality_monitoring` and `SELECT` on the results table to the alert's identity. |
   | Its state is `TRIGGERED` | `warn`: `<table> is in breach: Databricks judged it Unhealthy (last evaluated <time>), and the owner was emailed. See the table's Quality indicator in Catalog Explorer, and fix what made it late or short`. A breach is the data's state, not drift. |
   | It runs another query than the contract's | `warn`: `alert '<name>' runs another query than the contract's: fluid apply resets it`. |
   | It has not evaluated yet | `pass`, with the note `alert '<name>' has not evaluated yet` in the JSON report's `warnings`; the console report shows only the pass line. |

   A failing dimension raises the table's severity to `CRITICAL`.

`USE CATALOG` is checked per table, so a [scoped grant's](#scoping-a-grant-to-an-expose) principal is checked only where it was granted.

A missing table is `CRITICAL` ("run `fluid apply`"). A failure to reach the workspace is reported as a result, not a traceback, and no message carries a token.

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* Verify reads the workspace with a 10 second timeout on each HTTP attempt, and starts no retry after 10 seconds, as `fluid doctor --live` does. Through 0.44.0 it used the SDK's defaults, 60 seconds on each attempt and 300 seconds of retries, which the SDK's probe of the host's metadata used too, so a host that did not answer held verify for about five minutes before its first read. The timeout bounds each HTTP attempt, not the whole call: the SDK sends its OAuth token requests without a timeout and waits out a server's whole `Retry-After`. The SDK also probes the host's metadata before its first read: [The Databricks identity](../cli/doctor.md#the-databricks-identity) says what that costs against a host that never answers. The calls `fluid apply` makes to the workspace (binding [column masks and row filters](#column-masks-and-row-filters), keys, metric views, Genie, loads, and job and pipeline runs), and the calls `fluid test` makes (its reads, its results table and its dashboard), keep 60 seconds on each HTTP attempt and the SDK's 300 seconds of retries, so a long throttle while a mask or row filter is bound is waited out. The one exception is the check of whether an owner alert is in the trash, which `fluid apply` and `fluid plan --tofu` make before the plan: it times out after 10 seconds.

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* When the contract is one `fluid apply` refuses, verify cannot work out what apply provisions, and the table's result is an error that names only the refusal kind. Run `fluid validate` on the contract for the reason:

```text
fluid apply refuses this contract (<kind>); run fluid validate on it for the reason
```

Through 0.44.0 the error repeated the refusal's message and its fix, which can hold values read from `{{ env.X }}`. `fluid validate` reads the contract before `{{ env.X }}` is substituted, so a refusal that comes from a variable's value may not show there.

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* Text from a workspace error reaches the terminal with each character that is not printable replaced by `?`, so a terminal escape sequence in it does not act on your terminal. That covers the message of an SDK or HTTP error that verify reports and the SDK's own warnings. Names and values that verify reads from the workspace and quotes in a finding, such as a column name, a tag or a comment, are not changed by this. A traceback, and the few debug lines the SDK writes on the root logger (shown only at `FLUID_LOG_LEVEL=DEBUG`), are not filtered.

*(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* A Lakeflow pipeline's table is checked the same way, with a few differences (see [`fluid verify` on a pipeline's table](#fluid-verify-on-a-pipeline-s-table)).

### `fluid diff`

`fluid diff` initialises OpenTofu with the committed lock and checks the state.

*(since 0.45.0, [forge-cli #1171](https://github.com/Agenticstiger/forge-cli/pull/1171))* Its live comparison reads the Unity Catalog table that `fluid apply` provisions for each expose and compares the table's columns with the contract, as it does for BigQuery and Glue. It reads the table with the credential `fluid apply` uses, and each HTTP attempt times out after 10 seconds, with no retry after that. This does not cap the whole call: a slow answer is still waited for, and the SDK's OAuth token requests have no timeout. Through 0.44.0 the live comparison had no Databricks inspector, and it reported every Databricks expose as not checked (`no live inspector for platform 'databricks'`).

| The table | Status |
| --- | --- |
| Has the declared columns | `match` |
| Has a column added, removed or retyped outside the contract (a table no dbt build or Lakeflow pipeline writes) | `drift` |
| Does not exist yet | `absent` (the console prints `absent (to be created)`; the report's `detail` says `table does not exist yet; apply will create it`, or `table does not exist yet; its pipeline creates it`) |
| Is written by a dbt build or a Lakeflow pipeline | Judged by the expose's `schemaPolicy`, so a change the policy allows is `evolved` |
| Cannot be read | `error`, with the error class and the API error code only (for example `PermissionDenied PERMISSION_DENIED`), never the message, which can name the principal. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The code is repeated only when it is upper-case letters, digits and `_`, starting with a letter, up to 64 characters; any other code leaves the class alone |

A credential `fluid apply` refuses, such as an unset `DATABRICKS_HOST`, is also `error`, with the class and the refusal's own text as the detail (for example `UnsupportedBindingError: DATABRICKS_HOST is not set. ...`). When the plan did not refuse the contract (for example with `--provider` naming another provider) but `fluid apply` does, the expose is `error`: `fluid apply refuses this contract, so it names no table for this expose; run fluid validate for the reason`. An expose for which `fluid apply` manages no Unity Catalog table stays `not_checked`. Without `databricks-sdk` the expose is `error` with the hint to install the `databricks` extra, not `absent`. When `fluid apply` refuses the contract while `fluid diff` plans it, `fluid diff` exits 1 with `diff_failed`, names only the kind of refusal, and gives the fix `Run fluid validate on the contract for the reason.`. Through 0.44.0 it repeated the refusal message, which can hold values resolved from the environment.

The statuses, exit codes and report are the ones on the [`fluid diff`](../cli/diff.md#live-targets) page. `fluid verify` checks more of the table than its columns (see [`fluid verify`](#fluid-verify)).

### `fluid doctor` and the welcome scan

`fluid doctor --verbose` shows a **Databricks Provider** row in its provider table:

- `⚪ Not configured` when none of `DATABRICKS_HOST`, `DATABRICKS_TOKEN`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET`, `DATABRICKS_CONFIG_PROFILE` and `DATABRICKS_WAREHOUSE_ID` is set;
- `✅ Configured` when the credential resolves (it shows the workspace and auth method) and the warehouse id is set;
- `⚠️ Needs attention` when the credential is refused (with the reason and the fix) or the warehouse id is missing.

The row also says whether `databricks-sdk` is installed, and gives the install command when it is not.

It never opens a connection, never prints a token, and never fails `fluid doctor`. The `fluid forge` welcome scan lists Databricks among the detected clouds when `DATABRICKS_HOST` is set with a token, an OAuth pair or a profile name.

### `fluid publish`

*(since 0.27.0, [forge-cli #780](https://github.com/Agenticstiger/forge-cli/pull/780))*

The Command Center cannot link a Databricks table to its workspace unless it is told which workspace holds it. For a product on `platform: databricks`, `fluid publish` adds `metadata.workspace_host` to the asset it sends to the [Command Center](../concepts/command-center.md#what-fluid-publish-sends), so the Command Center can build a console link.

- **Source**: `DATABRICKS_HOST`, never the contract. A contract cannot name a host (see [Credentials](#credentials)). The value is normalised and checked as the provider checks it: `https://`, or plain `http://` only to a loopback host.
- **Value**: scheme and host only, `https://<host>[:port]`. A path, query or fragment is dropped.
- **Left out, not an error**, when:
  - `DATABRICKS_HOST` is unset, not acceptable (plain `http://` to a host that is not loopback) or malformed;
  - it carries user-info (`https://user:password@host`), which would otherwise travel with the link;
  - the product's platform is not Databricks;
  - the checkout's project config named the Command Center endpoint. The runner's environment is not the checkout's to send, the rule publish already follows for `{{ env.* }}` placeholders and the operator's credential.

The console link itself is built on the Command Center side.

### `fluid auth logout databricks`

`~/.databrickscfg` belongs to the Databricks CLI, SDK, dbt and terraform and holds every profile. Logout removes only the profile you name ([forge-cli #772](https://github.com/Agenticstiger/forge-cli/pull/772)):

```bash
fluid auth logout databricks dev
```

```text
Removed profile 'dev' from /path/to/.databrickscfg (kept: DEFAULT). The token or secret it held stays valid until it is revoked in the Databricks workspace.
```

It keeps every other profile, writes the file back owner-only (`0600`) and never deletes it. With no profile named, a file that holds profiles is left alone and the command exits `1`, listing them. `DATABRICKS_CONFIG_PROFILE` is quoted in that hint, never acted on. `DATABRICKS_CONFIG_FILE` moves the file, and `fluid auth login` and `fluid auth status databricks` read it too. An OAuth profile (`auth_type = databricks-cli`) is left to `databricks auth logout --profile=<name> --delete`, which clears its cached tokens. Every logout also removes the host and token `fluid auth login` saved in the OS keyring.

## Limitations

- **No live drift check in `fluid diff` through 0.44.0.** *(since 0.45.0, [forge-cli #1171](https://github.com/Agenticstiger/forge-cli/pull/1171))* `fluid diff` now reads the table's columns. Use `fluid verify` for the rest of what the table must hold, such as its nullability, governance tags, masks and retention.
- **Jobs and alerts are taken over by name, and only by the identity that made them.** *(since 0.59.0)* Through 0.58.0 an apply that lost its state made a second job. See [An apply without its earlier state](#an-apply-without-its-earlier-state).
- **Shared schemas.** A schema shared between products needs the packaging modes, which are refused for Databricks for now.
- **dbt rebuild drops `NOT NULL`** unless the model declares it (above).
- *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* **A failing rule does not stop the write.** The contract rules run as dbt tests after the model has replaced its table. A rule of severity `critical` or `error` fails the run and skips the models below it, and the table keeps what the model wrote. A build run from a Git URL cannot run the rules at all (see [Contract rules as dbt tests](#contract-rules-as-dbt-tests)).
- **The catalog is never created or granted.** Create it and grant `USE CATALOG` yourself.
- **A denied column is still listed.** Unity Catalog has no column-level grant, so a denied column is a mask that reads `NULL` (see [Column masks and row filters](#column-masks-and-row-filters)).
- **Masks and row filters come from `fluid apply` alone.** `fluid generate iac` refuses a contract that has them, and a module applied by hand would have none.
- **Landing-time masking needs a DuckDB acquisition.** `policy.privacy.masking` is applied by the acquisition runner before the data leaves the machine, so an expose written by anything else is refused (see [Landing a DuckDB acquisition](#landing-a-duckdb-acquisition)).
- **Retention is a Delta history limit.** It holds only for a table rebuilt in full. forge-cli does not set the table's retention properties and does not check that the build runs within the retention (see [Retention](#retention)).
- *([forge-cli #873](https://github.com/Agenticstiger/forge-cli/pull/873), since 0.30.0)* **A schema the contract stops using is cleared only of this product's own objects.** `fluid apply` drops the metric views and the mask and row filter functions this product made there, when the deploy identity owns them. Anything else keeps the schema, and its destroy fails until that is moved or dropped (see [A schema the contract stops using](#a-schema-the-contract-stops-using)).
- **Empty folders stay.** The `.fluid/<product>/<target>/<build>` folders above `files/` are not managed; only `files/` and below are. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The folder `.fluid/<product>/<build>` that an apply before the target was part of the path made stays too.
- *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* **A Lakeflow pipeline's table takes no masks, row filters or partitions yet**, and gets no Unity Catalog keys, data quality monitor, metric view or Genie space. forge-cli does not write them into the pipeline's definition, and the rest is set up before the pipeline creates its table (see [Next to the pipeline's table](#next-to-the-pipeline-s-table)).
- *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* **A Lakeflow pipeline gets no schedule from the contract.** A cron trigger is refused. Start updates with `fluid apply --mode amend-and-build`, from the pipeline's page, or with a Databricks job's pipeline task.
- *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* **A failing whole-table check does not stop the write.** A `critical` uniqueness, freshness or reference rule runs in a check view after the table is written, so the failed update leaves the table with its rows (see [Rules as expectations](#rules-as-expectations)).
- *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* **Data quality monitoring takes no threshold from the contract.** Databricks learns each table's bounds itself. The one alert is a separate `databricks_alert_v2` that emails `metadata.owner.email` *(since 0.44.0, [forge-cli #1160](https://github.com/Agenticstiger/forge-cli/pull/1160))* (see [Emailing the owner](#emailing-the-owner)).

## How it is tested

The full matrix is in `HONESTLY_TESTED.md` in forge-cli. In short:

| Tier | What it covers |
| --- | --- |
| Unit | Tests across the emitter, jobs, credentials, engine hooks, cron conversion, the dbt runner, verify, doctor and the welcome scan, against a stubbed SDK client. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* Also for Lakeflow pipelines: the generated source and module, every refusal, and the build phase against a stubbed Pipelines and tag API. |
| `tofu validate` | Both job modules (Git and workspace upload) and the dbt-written table's `ignore_changes` list validate against provider 1.140.0's schema. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* So do a Lakeflow pipeline, its source file and folder, and the schema grant. |
| Stand-in workspace | The real `fluid` CLI, `tofu` and provider 1.140.0 against an in-process stand-in for the Unity Catalog, SQL statement, permissions and jobs APIs: plan, apply, an empty second plan, the data-loss gate, adoption, job and file removal. The stand-in does not check SQL dialect or privilege names. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* It has no pipelines API, so Lakeflow pipelines skip this tier. |
| Live, Databricks Free Edition | One manual run on 2026-11-01 with the real `fluid` CLI: validate, plan, dry-run and apply, an empty second plan, one job run that succeeded and built the table, `fluid verify` with the real SDK, a model change, and removal of the job and its files. Everything the run created was swept afterwards. *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* A second manual run on 2026-11-12, in a scratch catalog dropped afterwards, ran the job from `fluid apply`: `amend-and-build` started a run, waited for it and exited 0; a broken model exited 1 with the task's error and dbt's output; `replace-and-build` on a scheduled job ran `--full-refresh`, and the job kept its schedule and its commands; a run queued behind another run of the job; a missing `databricks-sdk` was refused before `tofu`; `--dry-run` and `--mode amend` started no run. *(since 0.30.0, [forge-cli #864](https://github.com/Agenticstiger/forge-cli/pull/864))* Another manual run on 2026-11-12, in a scratch catalog dropped afterwards, turned data quality monitoring on, adopted a monitor made through the API, changed what it excludes and turned it off (see [Data quality monitoring](#data-quality-monitoring)). *(since 0.30.0, [forge-cli #871](https://github.com/Agenticstiger/forge-cli/pull/871))* One more manual run on 2026-11-12, in a scratch catalog dropped afterwards, ran a dbt product's nine contract rules as eleven tests with `amend-and-build`: with a bad row seeded the run failed and `fluid apply` printed each rule's result, and on clean data the run succeeded (see [Contract rules as dbt tests](#contract-rules-as-dbt-tests)). *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* Two more manual runs, on 2026-11-12 and 2026-11-13, each in a scratch catalog dropped afterwards, built a product as a Lakeflow pipeline with `amend-and-build`: each update printed the counts its rules promise, `fluid verify` passed the table's columns and tags, a seeded duplicate failed an update, and a dropped label's tag was removed (see [Lakeflow pipelines](#lakeflow-pipelines)). |
| Emulator (nightly, not gating) | First run on 2026-10-30 passed 1 of 4: creates and the replace gate work, but a second plan is not empty against the emulator. |

*([forge-cli #865](https://github.com/Agenticstiger/forge-cli/pull/865), since 0.30.0)* Metric views: 91 unit tests (the YAML, 39 refusals and 3 near misses that must still compile, and the hooks against the stand-in) and 5 stand-in tests through the real `fluid` CLI and `tofu`, one of them with the Genie space. One manual run on Free Edition on 2026-11-12, in a scratch catalog dropped afterwards, applied the semantics block of an industry-model gold product verbatim (13 dimensions, 3 non-additive measures, 4 filtered metrics) on a table shaped like it. The apply created the view and granted `SELECT` to its 3 readers, `MEASURE()` returned each market at its latest snapshot, and a second apply ran no statement. Not proven live for metric views: Genie and AI/BI dashboards reading the view, and a query sent as one of its readers.

*([forge-cli #873](https://github.com/Agenticstiger/forge-cli/pull/873), since 0.30.0)* A schema the contract stops using: 14 tests of the rules against the stand-in, 24 of the engine with `tofu` stubbed, and 2 through the real `fluid` CLI and `tofu` against the stand-in, in which a table with a metric view, a mask and a row filter moves to another schema, and a schema's last expose is removed. Not proven live: that the provider destroys the table before its schema and Unity Catalog then deletes the schema once its functions are dropped. A live run on 2026-11-03 measured only that Unity Catalog does not delete a schema that holds a function.

*(since 0.59.0)* An apply without its earlier state: 59 unit tests, 9 tests through the real `fluid` CLI and `tofu` against the stand-in, and one manual run on a real workspace on 2027-01-01, with six cases: the state lost with a rule changed and with nothing changed, two jobs of one name, a job made by hand, a second product that watches the same table, and a dry run. Where the apply went through, the second plan was empty. The apply also took over the schema, the table, the grants and the tags that were there. Everything the run created was removed afterwards.

Not proven live: a Git source, profile or OAuth auth, a run-as service principal, and a larger project. *(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* Nor are the reason line of a queued run and a run queued for the workspace's limit. *(since 0.30.0, [forge-cli #872](https://github.com/Agenticstiger/forge-cli/pull/872))* Nor, for a Lakeflow pipeline, are `replace-and-build`, a continuous pipeline, a table that exists outside its pipeline, a grant to a real group, a steward's tag, a tag list longer than one page, and a failing `critical` rule with today's output (one ran live on 2026-11-12, before the record was cut).
