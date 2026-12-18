# Snowflake Provider

Deploy data products to Snowflake Data Cloud (databases, schemas and tables) using the same contract format and CLI commands as the other providers.

**Status:** ✅ Production  
**Docs Baseline:** CLI `0.18.1`, released on 5 October 2026. This site is pinned to CLI `0.35.0`, and a part marked *(since …)* or *(on forge-cli `main`)* describes a later change.<br>  <!-- cli-version: historical -->
**Tested Services:** Databases, Schemas, Tables

> **Why it matters**
> Target Snowflake with the same contract your other teams run elsewhere — no Snowflake-specific rewrite.
> Set `binding.platform: snowflake` and `fluid apply` compiles the contract to an OpenTofu module for the `snowflakedb/snowflake` provider and runs it.

::: warning Compatibility note
Examples on this page use the `fluidVersion: 0.7.5` shape. New orchestration examples should prefer `fluid generate schedule --scheduler airflow` over the older `fluid generate-airflow`.
:::

---

## Overview

The Snowflake provider turns a FLUID contract into real Snowflake infrastructure:

- ✅ **Plan & Apply**: databases, schemas and tables (with `cluster_by`) through OpenTofu
- ✅ **Sovereignty validation**: region constraints checked before deployment
- ✅ **Orchestration generation**: `fluid generate schedule --scheduler airflow`
- ✅ **Access grants** *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))*: `fluid apply` grants each role of `accessPolicy.grants` the table privileges that `fluid policy-compile` lists for its permissions, and `USAGE` on the database and schema the product creates. Through 0.50.x nothing applied them (see [Snowflake-Native Security](#snowflake-native-security))
- ✅ **Column masks and row filters** *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))*: `fluid apply` writes `policy.authz.columnRestrictions` as one masking policy per restricted column and `policy.authz.rowFilters` as one row access policy per table (see [Column restrictions, masking and row filters](#column-restrictions-masking-and-row-filters)). A Snowflake expose that declares `policy.privacy.masking` is refused, since nothing applies it. `policy.privacy.rowLevelPolicy` and `sensitivity` on a column are still not read. Through 0.50.x `fluid apply` read none of these fields, and `fluid verify` has read `columnRestrictions` and `rowFilters` back since 0.50.2
- ✅ **Read-only checks** *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))*: `fluid doctor --live` signs in with the credential in your environment and asks who you are, and `fluid verify` reads the table's grants, masking policies and row access policy back against the contract, and its attribution tags when the contract declares one of those. `fluid apply` creates none of the grants and policies through 0.50.x, and sets the attribution tags. *(since 0.51.0)* It creates the grants, masking policies and row access policy that `fluid verify` reads back, and tags every table and view it creates (see [Check grants, policies and tags after an apply](#check-grants-policies-and-tags-after-an-apply))
- ✅ **Universal Pipeline**: the same Jenkinsfile as GCP and AWS

## Choose Your Starting Path

Use Snowflake in one of these two modes:

- **Enterprise recommended path:** dbt-snowflake plus explicit environment-specific warehouse, database, schema, and role settings. Start with the [`billing_history` example](https://github.com/Agenticstiger/forge-cli/tree/main/examples/snowflake/billing_history) and the [Snowflake quickstart](/forge_docs/getting-started/snowflake).
- **Minimal starter path:** native SQL with the [`smoke` example](https://github.com/Agenticstiger/forge-cli/tree/main/examples/snowflake/smoke) when you want the smallest contract that still proves `auth`, `validate`, `plan`, `apply`, and `verify`.

For production teams, make these explicit per environment:

- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_USER`
- `SNOWFLAKE_WAREHOUSE`
- `SNOWFLAKE_DATABASE`
- `SNOWFLAKE_SCHEMA`
- `SNOWFLAKE_ROLE`

For production and CI, use this authentication order:

1. `SNOWFLAKE_PRIVATE_KEY_PATH` for key-pair auth
2. `SNOWFLAKE_OAUTH_TOKEN` for federated automation
3. `SNOWFLAKE_AUTHENTICATOR` for interactive SSO. *(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* Set it in your shell or CI environment: a project `.env` may set it only to `snowflake` ([`SNOWFLAKE_AUTHENTICATOR` in a project file](../advanced/project-dotenv-trust.md#snowflake-authenticator-in-a-project-file))

Password auth is still supported, but it should be treated as a fallback rather than the default production path.

If no explicit credentials are present, browser SSO is only attempted in an interactive TTY session. Non-interactive runs should supply key-pair, OAuth, or another explicit authenticator instead of relying on browser prompts.

## Working Example: Bitcoin Price Tracker

The contract below provisions a Snowflake table and runs a Python ingestion build. It validates on 0.18.1, and `fluid generate iac` emits a database, a schema and a clustered table from it.

### Contract

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: crypto.bitcoin_prices_snowflake_governed
name: Bitcoin Price Index (Snowflake)
description: >
  Bitcoin price data on Snowflake
domain: finance

tags:
  - cryptocurrency
  - real-time
  - gdpr-compliant
  - snowflake

labels:
  cost_center: "CC-1234"
  business_criticality: "high"
  compliance_gdpr: "true"
  compliance_soc2: "true"
  platform: "snowflake"

metadata:
  layer: Gold
  owner:
    team: data-engineering
    email: data-engineering@company.example.com

# ── Data Sovereignty ──────────────────────────────────────────
sovereignty:
  jurisdiction: "EU"
  dataResidency: true
  allowedRegions:
    - eu-west-1          # Snowflake AWS Europe (Ireland)
    - eu-central-1       # Snowflake AWS Europe (Frankfurt)
    - europe-west4       # Snowflake GCP Europe (Netherlands)
  deniedRegions:
    - us-east-1
    - us-west-2
    - us-central1
  crossBorderTransfer: false
  transferMechanisms:
    - SCCs
  regulatoryFramework:
    - GDPR
  enforcementMode: advisory
  validationRequired: true

# ── Access Policy: Snowflake RBAC ─────────────────────────────
accessPolicy:
  grants:
    - principal: "role:DATA_ANALYST"
      permissions: [read, select, query]

    - principal: "role:FINANCE_ANALYST"
      permissions: [read, select]

    - principal: "role:TRADER"
      permissions: [read, select, query]

    - principal: "role:DATA_ENGINEER"
      permissions: [write, insert, update, delete, create]

    - principal: "role:LOOKER_SERVICE"
      permissions: [read, select]

# ── Expose: Snowflake Table ───────────────────────────────────
exposes:
  - exposeId: bitcoin_prices_table
    title: "Bitcoin Real-time Price Feed"
    version: "1.0.0"
    kind: table

    binding:
      platform: snowflake
      format: snowflake_table
      location:
        account: "{{ env.SNOWFLAKE_ACCOUNT }}"
        database: "CRYPTO_DATA"
        schema: "MARKET_DATA"
        table: "BITCOIN_PRICES"
        region: "eu-central-1"      # the account's region; see "The binding's region" below
      properties:
        cluster_by: ["price_timestamp"]

    policy:
      classification: Internal
      authn: custom

    # Schema contract
    contract:
      schema:
        - name: price_timestamp
          type: TIMESTAMP
          required: true
          description: UTC timestamp when price was recorded
          sensitivity: cleartext
          semanticType: "timestamp"

        - name: price_usd
          type: NUMBER(18,2)
          required: true
          description: Bitcoin price in USD
          sensitivity: cleartext
          semanticType: "currency"

        - name: price_eur
          type: NUMBER(18,2)
          required: false
          description: Bitcoin price in EUR

        - name: price_gbp
          type: NUMBER(18,2)
          required: false
          description: Bitcoin price in GBP

        - name: market_cap_usd
          type: NUMBER(20,2)
          required: false
          description: Total market capitalization in USD
          sensitivity: internal

        - name: volume_24h_usd
          type: NUMBER(20,2)
          required: false
          description: 24-hour trading volume in USD
          sensitivity: internal

        - name: price_change_24h_pct
          type: NUMBER(10,4)
          required: false
          description: 24-hour price change percentage

        - name: last_updated
          type: TIMESTAMP
          required: false
          description: Timestamp from CoinGecko API

        - name: ingestion_timestamp
          type: TIMESTAMP
          required: true
          description: When data was ingested into our system

# ── Build: API Ingestion ──────────────────────────────────────
builds:
  - id: bitcoin_price_ingestion
    description: Fetch Bitcoin prices from CoinGecko API
    pattern: hybrid-reference
    engine: python
    repository: ./runtime
    properties:
      model: ingest
    execution:
      trigger:
        type: manual
        iterations: 1
        delaySeconds: 3
      runtime:
        platform: snowflake
        resources:
          warehouse: "COMPUTE_WH"
          warehouse_size: "X-SMALL"
      retries:
        count: 3
        backoff: exponential
    outputs:
      - bitcoin_prices_table
```

### Key Schema Patterns

The binding schema uses three fields to identify platform resources:

| Field | Purpose | Snowflake Values |
|-------|---------|-----------------|
| `binding.platform` | Cloud provider | `snowflake` |
| `binding.format` | Storage format | `snowflake_table` |
| `binding.location` | Resource coordinates | `account`, `database`, `schema`, `table` |

This is identical to GCP (`platform: gcp`, `format: bigquery_table`) and AWS (`platform: aws`, `format: parquet`).

### Column types

| Contract type | Snowflake type |
|---|---|
| `string`, `text`, `varchar`, `char` | `VARCHAR` |
| `integer`, `int`, `bigint`, `long` | `NUMBER(38,0)` |
| `number(p,s)`, `decimal(p,s)`, `numeric(p,s)` | `NUMBER(p,s)`. *(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))* The precision is 1 to 38 and the scale 0 to 37, no larger than the precision, in digits; `fluid validate` and `fluid generate iac` refuse any other |
| `float`, `double`, `real` | `FLOAT` |
| `boolean` | `BOOLEAN` |
| `timestamp`, `datetime` | `TIMESTAMP_NTZ` |
| `date`, `time`, `variant`, `object`, `array`, `binary` | `DATE`, `TIME`, `VARIANT`, `OBJECT`, `ARRAY`, `BINARY` |

*(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))* The dbt engine and the Snowflake module now type a column from one table, so a dbt rebuild and `fluid apply` write the same type. On `main`, `smallint` is `NUMBER(38,0)`, `money` is `NUMBER(19,4)` (a bare `NUMBER` would drop the cents), `json` is `VARIANT`, `timestamp_ntz` is `TIMESTAMP_NTZ` and `timestamptz` is `TIMESTAMP_TZ`; `geography` is `GEOGRAPHY`, `geometry` is `GEOMETRY` and `timestamp_ltz` is `TIMESTAMP_LTZ`. The 0.32.0 module wrote each of these as `VARCHAR`; a plain `timestamp` or `datetime` was already `TIMESTAMP_NTZ`. A declared type keeps its arguments only in a type of the same family, so a type that takes no precision on Snowflake, such as `money`, drops them. A table applied before this change keeps the types written then, and Snowflake cannot change a live column to another type, so a column whose type changes needs its table migrated. A contract whose decimal Snowflake cannot hold is refused at `fluid validate`:

```text
expose 'orders': Snowflake cannot hold its columns as declared: 'b' is declared 'decimal(40,20)', whose precision and scale a Snowflake NUMBER cannot hold; 'c' is declared 'decimal(38,38)', whose precision and scale a Snowflake NUMBER cannot hold; 'd' is declared 'decimal(1;drop table x)', whose arguments are not a precision and an optional scale in digits.
Columns 'b', 'c': Declare decimal(p,s) with p from 1 to 38 and s from 0 to 37, no larger than p. Column 'd': Declare decimal(p) or decimal(p,s) in digits, for example decimal(18,4).
```

`fluid validate` refuses a Databricks decimal the same way, with a precision to 38 and a scale from 0 to 38, no larger than the precision.

::: warning Other type names become `VARCHAR`
As of 0.18.1 the Snowflake module writes any type name outside this table as `VARCHAR`, without a warning. A column declared `TIMESTAMP_NTZ`, `TIMESTAMP_TZ` or `TIMESTAMP_LTZ` is created as `VARCHAR`; since 0.33.0 those three are written as declared, and other unknown names, such as `uuid` and `interval`, are still `VARCHAR` without a warning. Declare `timestamp` for `TIMESTAMP_NTZ`. Because the module pins `lifecycle.ignore_changes = ["column"]`, a later corrected type does not change an existing table; `fluid verify --strict` reports the mismatch.
:::

## CLI Commands

Every normal Snowflake provider command is autodetected from `binding.platform`, so `--provider snowflake` is not required for `plan`, `apply`, `verify`, or `test`.

::: tip 0.14.0 reliability fixes
Three dbt-engine fixes land in `0.14.0` for Snowflake contracts: embedded-SQL builds on `platform: snowflake` now actually execute on Snowflake — earlier releases could silently run them against local DuckDB and still exit 0; the generated `profiles.yml` targets the contract's schema instead of silently defaulting to `PUBLIC`; and `fluid generate transformation --model-contracts` preserves parameterized and alias types (e.g. `NUMBER(18,2)`) instead of flattening every column to `VARCHAR(16777216)`. Net effect: a freshly generated project passes its own contract on the first `dbt run`.
:::

```bash
# Validate Snowflake connectivity with the same config the provider uses
fluid auth status snowflake

# Validate contract shape
fluid validate contract.fluid.yaml

# Generate execution plan
fluid plan contract.fluid.yaml --env dev --out plans/plan-dev.json

# Deploy database, schema, table, and build logic
fluid apply contract.fluid.yaml --env dev --yes

# Verify the deployed Snowflake object against the contract schema
fluid verify contract.fluid.yaml --strict

# Optional: run the live contract test flow
fluid test contract.fluid.yaml

# Validate governance declarations
fluid policy-check contract.fluid.yaml

# Compile access bindings from accessPolicy grants
fluid policy-compile contract.fluid.yaml --env dev --out runtime/policy/bindings.json

# Generate Airflow DAG
fluid generate-airflow contract.fluid.yaml --output airflow-dags/bitcoin_snowflake.py
```

Recommended deployment gate for enterprise teams:

1. `fluid validate`
2. `fluid plan`
3. `fluid policy-check`
4. `fluid apply`
5. `fluid verify --strict`
6. optional `fluid test`

*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` grants the contract's roles. Through 0.50.x, grant them with your own Snowflake tooling (see [Snowflake-Native Security](#snowflake-native-security)).

Every Snowflake session opened through the provider carries a `QUERY_TAG` so statements can be attributed in Snowflake `QUERY_HISTORY`. In practice this means plan/apply/verify traffic can be traced back to the contract and environment that issued it.

### Check the sign-in before an apply

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* `fluid doctor --contract contract.fluid.yaml --operation apply --live` signs in with the credential that the provider's resolver finds in your environment, a project `.env` or the credential stores, and asks Snowflake who you are (`SELECT CURRENT_USER(), CURRENT_ROLE()`). It reads no account that only the contract names, so set `SNOWFLAKE_ACCOUNT`. It is read-only, runs no warehouse, and gives up after 10 seconds. A failure names its kind (`snowflake-account-unset`, `snowflake-user-unset`, `snowflake-credential-unset`, `snowflake-private-key-unreadable`, or `snowflake-sign-in-refused` for any other refusal) or the connector's error number, and never the account, the user or Snowflake's message. A browser sign-in (an `externalbrowser` or `oauth_authorization_code` authenticator that no key file or token outranks) is not started, and the check is skipped. See [The Snowflake identity](../cli/doctor.md#the-snowflake-identity).

### Check grants, policies and tags after an apply

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* `fluid verify` reads the table's grants, masking policies, row access policy and attribution tags back against the contract, for what the expose declares. Through 0.50.1 `fluid apply` created the attribution tags and none of the grants and policies, so a declared grant or policy that nothing else put on the table failed its row, and the finding carried the statement that fixes it.

*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` creates the grants, masking policies and row access policy. A row now fails when something removed what apply set, such as a build that recreated the table (see [Governance after a build](#governance-after-a-build)), and the finding still carries the statement that fixes it. *(since 0.51.0, [forge-cli #1351](https://github.com/Agenticstiger/forge-cli/pull/1351))* `fluid verify` checks every tag apply sets on a table or view, not only the cost-attribution tags, and the tags row also runs on an expose that declares only labels, a classification or the like. A tag read that cannot run fails nothing. To get the new tags on a product that is already applied, run `fluid apply` once: `fluid verify` reports them as missing until then, and fails on it only under `--strict`. See [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags).

## RBAC Policy Compilation

`fluid policy-compile` reads `accessPolicy.grants` and writes one binding per grant and expose:

```json
{
  "bindings": [
    {
      "provider": "snowflake",
      "resource_type": "snowflake.table",
      "resource_id": "CRYPTO_DATA.MARKET_DATA.BITCOIN_PRICES",
      "database": "CRYPTO_DATA",
      "schema": "MARKET_DATA",
      "table": "BITCOIN_PRICES",
      "principal": "role:DATA_ANALYST",
      "grants": [
        "SELECT"
      ]
    },
    ...
    {
      ...
      "principal": "role:DATA_ENGINEER",
      "grants": [
        "INSERT",
        "UPDATE",
        "DELETE",
        "SELECT"
      ]
    },
    ...
```

The permission mapping through 0.50.1:

| Contract permissions | Snowflake privileges |
|--------------------|-----------------|
| any of `write`, `insert`, `update`, `delete` | `INSERT`, `UPDATE`, `DELETE`, `SELECT` on the table |
| otherwise (`read`, `select`, `query`) | `SELECT` on the table |

No `USAGE` on the database or schema is compiled. *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` adds `USAGE` on the database and schema the product creates, so a granted role can reach the table. A database or schema that the product only references keeps the grants its owner made.

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* Each permission now adds only the privileges it names: `insert` adds `INSERT`, `update` adds `UPDATE`, `delete` adds `DELETE`, and `write` adds all three, each beside `SELECT`, which every Snowflake grant carries. Through 0.50.1 any of them added all three, as the table above shows, so a grant to read, insert and update could also delete. A grant with an empty `resources` list now compiles to no binding and warns, where through 0.50.1 it covered every expose. *(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* `fluid validate` warns on it too, and on any scope that is not `$.exposes[*]` or an expose by id, so `--strict` and `fluid ship` stop on the grant. [`fluid policy compile`](../cli/policy-compile.md#snowflake-grants) has the full table and an example.

An Iceberg expose on `platform: snowflake` compiles to the same Snowflake grant, except with `location.catalog: glue`, which compiles to AWS Glue bindings. When the expose names another catalog outside Snowflake (`lakekeeper`, say), the output also carries a warning that the grant covers Snowflake readers only, and that every other engine needs the grant in that catalog. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* On 0.19.0 and earlier, an Iceberg expose compiled to AWS S3 and Glue bindings, whatever its platform. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A Glue-cataloged one now compiles to the Snowflake grant too, beside the grant on the Glue table (in `location.glue_database`, else `location.database`) and, when the binding names a `bucket`, on that bucket: see [A Snowflake Iceberg table in Glue](../cli/policy-compile.md#a-snowflake-iceberg-table-in-glue).

::: tip Since 0.51.0, `fluid apply` applies Snowflake grants
*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* Each role of `accessPolicy.grants` holds the table privileges that `fluid policy-compile` gives its permissions: `read` is `SELECT`, and `insert`, `update`, `delete` and `write` add the matching privileges. A grant is a resource the provider owns, so a later apply finds nothing to do, and a grant that leaves the contract is removed on the next apply without `--allow-data-loss`, since a grant holds no rows. The roles must already exist: `fluid apply` creates none. A view with a body gets `SELECT` only, and an expose with no table or view for the module to create (a view with no body, or no database and schema) gets no grant while apply logs a warning. A principal maps to a role through `binding.principals` (see [Column restrictions, masking and row filters](#column-restrictions-masking-and-row-filters)), and a principal that the binding does not map to a role is refused by `fluid validate`, `fluid plan` and `fluid apply`.

`fluid policy-apply` still applies nothing on Snowflake: it exits 0 and prints that the Snowflake provider has no standalone policy applier and that grants are applied during `fluid apply`. Through 0.50.x the Snowflake module emitted no grant from `accessPolicy` (its only grant source was a top-level `security.access_control` block, which the schema rejects), so `accessPolicy.grants` reached no Snowflake role and `fluid validate` did not warn. On those releases, grant the roles with your own tooling, for example a SQL migration that runs `GRANT SELECT ON TABLE ... TO ROLE ...`, using the compiled bindings as the list.
:::

## Governance Scope

Use the governance commands this way:

- `fluid policy-check` validates governance declarations in the contract.
- `fluid policy-compile` lists the grants `accessPolicy` asks for. `fluid policy-apply` applies none of them on Snowflake. *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` applies the grants, the column masks and the row filters; through 0.50.x it applied none of them.
- `fluid apply` writes the table's COMMENT: the contract description, a `FLUID classification` section (`fluid_layer`, `fluid_product_type`, `fluid_domain`, `fluid_version`) and the contract YAML. *(since 0.51.0, [forge-cli #1351](https://github.com/Agenticstiger/forge-cli/pull/1351))* It also tags every table, view, task, stream and isolated warehouse it creates in a schema of the product's own (a product with no schema of its own gets no tags), with the product's name, layer, type, owner team, FLUID version and contract version, the contract's labels, classification, jurisdiction, regulation and residency, and its `tags`. An expose's own labels, classification, version and tags go on its table or view only.
- `fluid verify` checks deployed schema and drift. Through 0.50.1 it does not audit grants. *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* It now also reads back the grants, masking policies and row access policy the contract declares, and the attribution tags of a table that declares one of those. *(since 0.51.0)* It checks every tag apply sets, on any expose: see [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags).

## Credentials Setup

### Accepted `SNOWFLAKE_ACCOUNT` Formats

Forge accepts the common Snowflake account identifier formats that teams usually copy from the Snowflake UI, connector docs, or browser URL and normalizes them before opening the connection.

Accepted examples:

- `org-account`
- `xy12345`
- `xy12345.eu-central-1`
- `xy12345.eu-central-1.aws`
- `xy12345.eu-central-1.privatelink`
- `https://xy12345.eu-central-1.aws.snowflakecomputing.com`
- `https://app-org-account.privatelink.snowflakecomputing.com`

Normalization rules:

- strips `https://` and `.snowflakecomputing.com`
- strips cloud suffixes such as `.aws`, `.gcp`, and `.azure`
- preserves `.privatelink` when it is part of the effective account identifier
- strips the leading `app-` prefix from Snowsight-style browser hostnames

Invalid hostnames such as `https://example.com` fail fast with a validation error instead of being silently misparsed.

::: warning `SNOWFLAKE_ACCOUNT` on the `fluid apply` path — changed in `0.15.0`
The generated OpenTofu module pins `snowflakedb/snowflake` (the current constraint is at the end of this note), and from the v2
provider the bare `account` field is gated behind the
`PROVIDER_CONFIGURATION_ACCOUNT_FALLBACK` experiment: the provider **errors the
moment it sees `SNOWFLAKE_ACCOUNT`**, whether or not the v2
`SNOWFLAKE_ORGANIZATION_NAME` + `SNOWFLAKE_ACCOUNT_NAME` pair is also present.

    Error: the account field requires the "PROVIDER_CONFIGURATION_ACCOUNT_FALLBACK"
    experiment to be enabled; add it to experimental_features_enabled

Before `0.15.0` fluid split `SNOWFLAKE_ACCOUNT` into that pair but **added** it
alongside the legacy variable, which is not a superset but its own failure mode — so
every `tofu plan` against Snowflake failed, and any operator with `SNOWFLAKE_ACCOUNT`
set (the standard variable the connector ecosystem uses) could not `fluid apply` to
Snowflake at all. Measured on provider `2.19.0` / OpenTofu `1.12.0`: legacy variable
only → rejected; legacy variable plus both v2 vars → rejected; the v2 vars with the
legacy variable blanked → plan succeeds.

**No contract or configuration change is needed.** As of `0.15.0` fluid derives the
v2 pair from the `<org>-<account>` form and blanks `SNOWFLAKE_ACCOUNT` in the
environment it hands to `tofu` — blanked rather than removed, because the overlay is
applied with `env.update()`, which cannot delete, and an empty value reads as unset
to the provider. An operator who keeps setting `SNOWFLAKE_ACCOUNT` in that form goes
from failing to working. Anything you set explicitly wins, so the two v2 variables
always override what fluid would derive.

Only the literal `<org>-<account>` form is bridged. Every other format on the accepted
list above still cannot `tofu plan`, in one of two ways. A bare account locator with no
organisation (`xy12345`) keeps its legacy value deliberately, so the provider's
actionable "enable the experiment" error survives instead of degrading to a vaguer
"account is empty". Every remaining form is mis-derived instead: the overlay reads the
raw environment variable, without the normalisation described above, and splits it on
its *first* hyphen, so `xy12345.eu-central-1` (and its `.aws` and `.privatelink`
variants) becomes organisation `xy12345.eu` and account `central-1`, and a browser
hostname such as `https://xy12345.eu-central-1.aws.snowflakecomputing.com` becomes
organisation `https://xy12345.eu`. Those forms do get the legacy variable blanked, so
rather than the experiment error you get a plan against an account that does not exist.
Unless your `SNOWFLAKE_ACCOUNT` is literally `<org>-<account>`, set the pair yourself:

```bash
export SNOWFLAKE_ORGANIZATION_NAME=myorg
export SNOWFLAKE_ACCOUNT_NAME=myaccount
```

Every form listed above remains valid for the **connection** credentials fluid itself
opens (`fluid auth status snowflake`, discovery, dbt). This applies only to the
OpenTofu apply path.

*(since 0.31.0, [forge-cli #901](https://github.com/Agenticstiger/forge-cli/pull/901))* The pin was `~> 2.23`. 2.23 adds the `token_file_path` field, which OAuth, PAT and OIDC workload identity read a token from.

*(since 0.41.0, [forge-cli #1108](https://github.com/Agenticstiger/forge-cli/pull/1108))* The pin is `~> 2.23.0`, which holds the provider below 2.24, so a fresh workspace resolves to 2.23.x. Provider 2.24 reworked the preview `snowflake_table` resource (`column.nullable` became `column.not_null`), which forge does not emit yet, and `tofu validate` refused the output for a table with columns. The resources the emitter writes are unchanged. The move to 2.24 comes with the emitter change.
:::

### Workload identity federation

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))*

forge can connect to Snowflake with no user, password or key pair, from a CI job's own identity. Set:

| Variable | Meaning |
| --- | --- |
| `SNOWFLAKE_AUTHENTICATOR` | `WORKLOAD_IDENTITY`. |
| `SNOWFLAKE_WORKLOAD_IDENTITY_PROVIDER` | `OIDC`, `AWS`, `AZURE` or `GCP`: the identity the workload presents. |
| `SNOWFLAKE_TOKEN_FILE_PATH` | For `OIDC` only: the file that holds the job's ID token. |
| `SNOWFLAKE_ACCOUNT` | The account, as for any other login. |

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* With `OIDC`, forge hands the token file's path to the Snowflake connector, which reads the token, and sends no other credential: a stray password or key path in the environment is not sent. This needs snowflake-connector-python 3.17 or newer. A missing provider, or `OIDC` with no token file, stops the connection with a message that names the variable to set. Snowflake side, the identity is a service user that trusts the token's issuer and subject; [Operating in CI](../advanced/operating-in-ci.md#keyless-cloud-login) shows the statement a generated pipeline prints.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* The `snowflakedb/snowflake` OpenTofu provider reads the same variables, so `fluid apply` needs nothing more. A token file needs provider 2.23 or newer. [`fluid auth`](../cli/auth.md) and [`fluid doctor`](../cli/doctor.md) accept the login without `SNOWFLAKE_USER`.

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* Builds that run through dlt or Airbyte do not read these variables yet, so give them another credential. A dbt build read only `SNOWFLAKE_AUTHENTICATOR` through 0.50.1: its profile carried `authenticator: WORKLOAD_IDENTITY` and no provider. *(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* The profile now carries `authenticator: workload_identity` and, when `SNOWFLAKE_WORKLOAD_IDENTITY_PROVIDER` is set, `workload_identity_provider`. It still does not carry `SNOWFLAKE_TOKEN_FILE_PATH`: see [The dbt profile](#the-dbt-profile).

### The dbt profile

*(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* When forge writes the dbt profile (there is no `DBT_PROFILES_DIR` and no `profiles.yml` in the project), the file holds no secret. The Snowflake password, key passphrase and OAuth token are `{{ env_var('...') }}` references, which dbt resolves when it runs, in the environment the build runs in. The profile signs in one way, the first the environment sets of: a workload identity, a key pair, an OAuth token, another authenticator, a password. A key file is a path on your machine, so in a container the same key goes in as text: set `SNOWFLAKE_PRIVATE_KEY` to the PEM, or to base64 of the DER key. The table, the profile `fluid generate transformation` writes and the refusal that asks for the key text are in [Secrets in the profile forge writes](../cli/generate.md#secrets-in-the-profile-forge-writes).

Through 0.50.1 the profile `fluid apply` built held the password and the key passphrase themselves, in a temporary file.

### A project `.env` and `SNOWFLAKE_AUTHENTICATOR`

*(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* A project's `.env` may set `SNOWFLAKE_AUTHENTICATOR` only to `snowflake`, the password sign-in, whichever account is in effect. Any other value (`externalbrowser`, an identity provider URL, `oauth`, `WORKLOAD_IDENTITY`) is ignored with a warning that names the file, so how your own account signs in stays your choice. Set it in your shell or CI environment instead. See [`SNOWFLAKE_AUTHENTICATOR` in a project file](../advanced/project-dotenv-trust.md#snowflake-authenticator-in-a-project-file).

### Jenkins CI (Recommended)

Create a Jenkins **Secret File** credential containing your Snowflake env vars:

```bash
# File contents (plain key=value, no 'export' prefix)
SNOWFLAKE_ACCOUNT=myorg-myaccount
SNOWFLAKE_USER=FLUID_SERVICE
SNOWFLAKE_PASSWORD=xxxxxxxxxx
SNOWFLAKE_WAREHOUSE=COMPUTE_WH
SNOWFLAKE_ROLE=SYSADMIN
SNOWFLAKE_DATABASE=CRYPTO_DATA
SNOWFLAKE_SCHEMA=MARKET_DATA
```

The [Universal Pipeline](/forge_docs/walkthrough/universal-pipeline) auto-detects this format and sources it into every stage. No provider-specific credential logic.

### Local Development

```bash
# .env file (same format as Jenkins)
cat > .env << 'EOF'
SNOWFLAKE_ACCOUNT=myorg-myaccount
SNOWFLAKE_USER=FLUID_SERVICE
SNOWFLAKE_PASSWORD=xxxxxxxxxx
SNOWFLAKE_WAREHOUSE=COMPUTE_WH
SNOWFLAKE_ROLE=SYSADMIN
SNOWFLAKE_DATABASE=CRYPTO_DATA
SNOWFLAKE_SCHEMA=MARKET_DATA
EOF

# Source and run
set -a; . .env; set +a
fluid auth status snowflake
fluid plan contract.fluid.yaml --env dev --out runtime/plan.json
fluid apply contract.fluid.yaml --env dev --yes
fluid verify contract.fluid.yaml --strict
```

### Session Context Initialization

After connecting, Forge pins the active Snowflake session explicitly using any configured role, warehouse, database, and schema:

```sql
USE ROLE <role>;
USE WAREHOUSE <warehouse>;
USE DATABASE <database>;
USE SCHEMA <schema>;
```

This keeps runtime behavior aligned with the contract and credential settings across local runs, CI, and automation. If any configured value is invalid, Forge fails fast instead of leaving the session half-initialized.

`DATABASE` and `SCHEMA` settings may be dot-qualified when Snowflake accepts that shape, for example `ANALYTICS.RAW`.

## Infrastructure Created

When you run `fluid apply` on the contract above, the OpenTofu module creates three resources (`fluid generate iac` shows the same module). *(since 0.51.0)* `fluid apply` also grants the five roles of `accessPolicy` the table privileges and `USAGE` on the database and schema, and tags the objects it creates (see [Governance Features](#governance-features)). The warehouse named in `execution.runtime.resources` must already exist; it is used, not created.

| Resource | Details |
|----------|---------|
| **Database** | `CRYPTO_DATA` |
| **Schema** | `CRYPTO_DATA.MARKET_DATA` |
| **Table** | `CRYPTO_DATA.MARKET_DATA.BITCOIN_PRICES` — clustered by `price_timestamp` |


## Governance Features

### Data Sovereignty

The `sovereignty` block enforces region restrictions **before** any infrastructure is deployed:

```yaml
sovereignty:
  jurisdiction: "EU"
  allowedRegions: [eu-west-1, eu-central-1, europe-west4]
  deniedRegions: [us-east-1, us-west-2, us-central1]
  crossBorderTransfer: false
  regulatoryFramework: [GDPR]
  enforcementMode: advisory  # or strict (blocks deployment)
```

::: warning `enforcementMode` changed in `0.15.0`, in both directions
`enforcementMode` now decides the *severity* a violation carries, and so the outcome:
`strict` errors, `advisory` warns, `audit` logs. It had failed both ways at once — a
`strict` contract whose binding region resolved outside its declared `jurisdiction`
could not be blocked, and an `advisory` contract with a `deniedRegions` hit failed the
build on a mode documented as "warn". The engine's defaults also moved to the schema's
own stricter ones (`enforcementMode: strict`, `dataResidency: true`,
`crossBorderTransfer: false`) from the permissive inverse of all three, so a contract
that declares `sovereignty` while omitting those keys is now judged as documented and
can newly fail `fluid validate`. The region table is derived from the vendors' own data
as of `0.15.0` too, so `eu-west-2` and `europe-west2` (both London) resolve to `UK`
rather than `EU`. Modes, carve-outs and the full region story:
[Sovereignty enforcement modes](/forge_docs/advanced/governance.html#sovereignty-enforcement-modes-since-0-15-0).
:::

### The binding's region

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A Snowflake binding is checked against the `sovereignty` block like an AWS, GCP, Azure or Databricks one. A Snowflake account lives in one region, and the binding names it in `binding.location.region`. With a `sovereignty` block and no region, nothing says where the data lives, and the default `enforcementMode: strict` refuses the contract. `fluid validate` prints the error and exits `1`:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.6)
...
Validation Errors:
==================
 1. ❌ [loans] Binding declares no region, so where its data lives cannot be checked against the sovereignty policy (the platform would choose)
   💡 Set binding.location.region
```

`fluid plan` refuses the same contract, exits `1` with `ERR_SOVEREIGNTY_VIOLATION` and writes no plan:

```text
...
❌ sovereignty_violation  [ERR_SOVEREIGNTY_VIOLATION]
  command: plan
  ...
  errors: ['[loans] Binding declares no region, so where its data lives cannot be checked against the sovereignty policy (the platform would choose)']
  message: The contract's sovereignty policy (enforcementMode strict) blocks where it puts data, so fluid plan wrote no plan.
...
```

To fix it, set `binding.location.region` to the region of your account. Ask Snowflake: `SELECT CURRENT_REGION();`. It answers with a region id such as `AWS_EU_CENTRAL_1`, with the region group in front (`<region group>.AWS_EU_CENTRAL_1`) when your organization has several. Write that id, or the cloud's own code, `eu-central-1`:

```yaml
binding:
  platform: snowflake
  format: snowflake_table
  location:
    database: LIBRARY
    schema: LENDING
    table: LOANS
    region: AWS_EU_CENTRAL_1
```

Both spellings read as the cloud's code, so the jurisdiction resolves, and an `allowedRegions` or `deniedRegions` entry matches in either spelling:

| `location.region` | Read as |
| --- | --- |
| `AWS_EU_CENTRAL_1`, or `<region group>.AWS_EU_CENTRAL_1` | `eu-central-1` |
| `AZURE_WESTEUROPE` | `westeurope` |
| `GCP_EUROPE_WEST2` | `europe-west2` |
| `eu-central-1` | `eu-central-1`, as written |

A letter suffix after the region's number that names a deployment in that region, such as `AWS_US_GOV_WEST_1_FHPLUS`, is dropped, so a denied `us-gov-west-1` holds for it. A region outside the policy is refused with the cloud's code in the message, as for any other cloud. With `jurisdiction: EU`, `AWS_US_EAST_1` gives:

```text
 1. ❌ [loans] Region 'us-east-1' (jurisdiction: US) does not match required jurisdiction: EU
   💡 Consider using regions in EU jurisdiction
```

The mode decides, as it does for every other platform: `strict` refuses, `advisory` warns and `fluid validate` exits `0`, `audit` logs. A region in `deniedRegions` refuses in every mode. Through 0.50.1 a Snowflake binding with no region passed without a word, a Snowflake region id resolved to no jurisdiction and only warned, and a region denied in one spelling passed when the binding wrote it in the other.

### Column restrictions, masking and row filters

*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` writes the contract's access intent to Snowflake as resources the provider owns, so a later apply finds nothing to do and removes what the contract no longer declares:

- `policy.authz.columnRestrictions` becomes one masking policy per restricted column. `access: deny` shows the column as `NULL` to the named roles. `access: mask` (contract `0.7.6`) shows the value masked by the rule `last_four`, `first_four` or `nullify`; the first two need a string column, and a column of another type takes `nullify`.
- `policy.authz.rowFilters` becomes one row access policy per table, attached to the table. A role that no filter names reads every row, and a role in several filtered principals reads the union of their rows.
- The policies are named `FLUID_MASK_<TABLE>_<COLUMN>_<hash>` and `FLUID_RF_<TABLE>_<hash>`.
- A masking policy or row access policy that leaves the contract is dropped on the next apply, and the data-loss gate does not stop it, since neither holds rows.

A principal becomes a Snowflake role through `binding.principals`, for example `group:analysts: ANALYST`. A binding with no `binding.principals` takes a principal written `role:<NAME>` as that role. A principal that the binding does not map to a role is refused with its fix; map it to `[]` for no role. A contract older than `0.7.6` has no `binding.principals`, so write each principal as `role:<NAME>`, or move the contract to `0.7.6`. Do not write `role:` into a contract that also binds to GCP or AWS, since those providers refuse a `role:` principal; move such a contract to `0.7.6` and map its principals per cloud.

A restriction covers the roles it names and no others, so the role that owns the table and the build that writes it keep reading what they wrote, as long as neither holds a covered role. Membership is `IS_ROLE_IN_SESSION`: a role that holds a covered role through the role hierarchy, such as `SYSADMIN` when the covered role is granted to it, and is active in the session is covered too. A build that runs as such a role reads and writes the masked or filtered values. Before the first apply of a contract that already declares restrictions or filters, exempt the build role, or run builds as a role the policy allows.

Refused with the fix named: `access: allow` (a masking policy names the roles it covers, so a role it does not know would read the column; use `deny` or `mask`), a row filter that reads a column a restriction masks (Snowflake rejects that combination), a mask or filter on a view or an Iceberg table, and two exposes that write one table when either declares grants, restrictions or filters, since each would replace the other's policies. Masking by tag is not set by this release.

These fields still validate on a Snowflake expose and produce nothing on Snowflake:

- `policy.privacy.rowLevelPolicy`
- `sensitivity: pii` on a column

Neither the Snowflake OpenTofu module nor the Snowflake provider reads them, so no masking policy, row access policy or grant comes from them. Do not rely on them to protect a Snowflake column; declare `policy.authz.columnRestrictions` and `policy.authz.rowFilters` instead. `fluid verify` reads those two back and fails a column that carries no masking policy and a table with no row access policy: see [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags). On GCP, `columnRestrictions` becomes [policy tags](./gcp.md#column-restrictions-policy-tags); masking at landing is applied by the DuckDB acquisition runner when it writes a local file, an S3 object or a BigQuery load file.

*(since 0.51.0)* `fluid validate`, `fluid plan` and `fluid apply` refuse a Snowflake expose that declares `policy.privacy.masking`, since nothing applies it on Snowflake (from 0.47.0 to 0.50.x it was a note). Declare `policy.authz.columnRestrictions` with `access: mask` instead (fluidVersion 0.7.6); each becomes a Snowflake masking policy on the column. Or remove `policy.privacy.masking` and treat the columns in the build that writes the table.

### Governance after a build

::: warning Known gap in 0.51.0: a build that recreates a governed table drops its masks, row filter, grants and tags
*(since 0.51.0)* `fluid apply` attaches grants, column masks, row filters and tags to a Snowflake table. A dbt build, or a build that runs embedded SQL, writes a Snowflake table with `CREATE OR REPLACE TABLE`, which removes what `fluid apply` attached to the old table. Until the next `fluid apply`, a role that still reaches the new table, such as its owner or a role with grants on the schema's future tables, reads it without the masks and the row filter. forge does not put them back after a build yet. For now, run `fluid apply` again after each build; `fluid verify --strict` reports the lapse.

This differs from [BigQuery](./gcp.md#governance-after-a-dbt-build), where `fluid apply --mode amend-and-build` applies the module a second time after the builds.
:::

### Snowflake-Native Security

What 0.51.0 does with each governance field on a Snowflake binding. Through 0.50.x every row marked since 0.51.0 read "not applied" or "not read":

| Contract field | On Snowflake |
|-----------------|-------------------------|
| `accessPolicy.grants` | compiled by `fluid policy-compile`; applied by `fluid apply` since 0.51.0, never by `fluid policy-apply` |
| `policy.authz.columnRestrictions` | one masking policy per column, applied by `fluid apply` since 0.51.0 |
| `policy.authz.rowFilters` | one row access policy per table, applied by `fluid apply` since 0.51.0 |
| `policy.privacy.masking` | refused since 0.51.0 (a note from 0.47.0 to 0.50.x) |
| `policy.privacy.rowLevelPolicy` | not read |
| `sovereignty` | checked against the binding's region before deployment |
| `metadata.layer`, `productType`, `domain`, `fluidVersion` | written into the table COMMENT |
| `labels`, classification, jurisdiction, regulation, residency and `tags` | object tags on the tables, views, tasks, streams and isolated warehouse that apply creates in a schema of the product's own, since 0.51.0 |

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* `fluid verify` reads `accessPolicy.grants`, `policy.authz.columnRestrictions` and `policy.authz.rowFilters` back from the table, and the attribution tags `fluid apply` sets. It reports a declared grant, masking policy or row access policy that is not on the table, and creates none of them: run `fluid apply` to put them there. See [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags).

Through 0.50.x the Snowflake module emitted `snowflake_masking_policy`, `snowflake_row_access_policy` and `snowflake_grant_privileges_to_account_role` objects only from a top-level `security:` block (`security.policies`, `security.access_control.grants`). *(since 0.51.0)* It also emits them from `accessPolicy`, `policy.authz.columnRestrictions` and `policy.authz.rowFilters`, attached to the table. The top-level `security:` block works as before: the contract schema rejects it, so a contract carrying it fails `fluid validate`, and even then the policies are created without being attached to a column or table. *([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)* `fluid apply` now validates the contract before it plans and stops on that block with `apply_contract_invalid`, so only `fluid generate iac`, which does not validate, still emits these objects. See [Contract validation](../cli/apply.md#contract-validation).

## CI/CD Pipeline

The Snowflake example uses the exact same Jenkinsfile as GCP and AWS — the [Universal Pipeline](/forge_docs/walkthrough/universal-pipeline). Key stages:

| Stage | Command | What Happens |
|-------|---------|-------------|
| Validate | `fluid validate` | Contract checked against the bundled schema |
| Export | `fluid odps export` / `fluid odcs export` | Standards files generated |
| Compile RBAC | `fluid policy-compile` | `accessPolicy` → Snowflake grant bindings |
| Plan | `fluid plan` | Execution plan generated |
| Apply | `fluid apply` | Database + schema + table created; since 0.51.0 also the grants, masks, row filters and tags |
| Apply RBAC | `fluid policy-apply` | No-op on Snowflake: `fluid apply` applies the grants since 0.51.0 (see above) |
| Execute | `fluid apply --mode amend-and-build` | Runs the contract's build (`ingest` in `./runtime`) after provisioning |
| Airflow DAG | `fluid generate-airflow` | Production DAG generated |

## Snowflake Table Properties

The Snowflake module reads one table property from `binding.properties`:

```yaml
binding:
  platform: snowflake
  format: snowflake_table
  location:
    database: "ANALYTICS"
    schema: "MARTS"
    table: "CUSTOMER_METRICS"
  properties:
    cluster_by: ["customer_id", "order_date"]   # must be a list of columns
```

Other keys under `binding.properties` (`table_type`, `data_retention_time_in_days`, `change_tracking`) pass validation and are not emitted. Set them on the table with your own tooling.

## Iceberg Tables via dbt (since 0.13.1)

An expose with `binding.format: iceberg` on `platform: snowflake` closes the dbt Iceberg loop in two halves:

- **`fluid generate transformation`** emits dbt's `catalogs.yml` (v1 catalogs schema, Snowflake adapter) into the generated project. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* Catalogs external to Snowflake (`location.catalog: glue`, `rest` or `iceberg_rest`, `lakekeeper`, `polaris`, `unity`, `nessie`, `bigquery`) map to `catalog_type: iceberg_rest`. No `location.catalog`, or `snowflake` (`snowflake-managed`), is Snowflake-managed (Horizon) and maps to `built_in`. `hive`, `jdbc`, `hadoop` and `dynamodb`, which Snowflake has no catalog integration for, are left out of the file with a warning, and `fluid validate` refuses them. Any other value is refused by `fluid validate`. The full table, and how spellings fold, is in [Iceberg catalogs](../advanced/source-aligned-acquisition.md#iceberg-catalogs-location-catalog). On 0.19.0 and earlier, only `glue`, `polaris`, `unity`, `rest`, `iceberg_rest` and `nessie` mapped to `iceberg_rest`, and anything else, `lakekeeper` and `hive` included, became `built_in`.
- **`fluid apply`** provisions the prerequisites dbt refuses to create: the **EXTERNAL VOLUME** for Snowflake-managed catalogs (needs an `s3://` or `gs://` `location.warehouse`, plus `location.iam_role_arn` for S3), and the **AWS Glue CATALOG INTEGRATION** for `location.catalog: glue` (needs `location.iam_role_arn` — the role Snowflake assumes — and `location.account`, the AWS account id). It creates nothing for the other `iceberg_rest` catalogs listed above: their integrations authenticate with a secret, and the emitted module is credential-free. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* On 0.19.0 and earlier, a `lakekeeper` expose got an EXTERNAL VOLUME, and `fluid validate` asked it for an `s3://` or `gs://` warehouse. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* While state still holds such a volume, `fluid apply` stops before it plans; see [Upgrading an Iceberg expose in an external catalog](#upgrading-an-iceberg-expose-in-an-external-catalog).

```yaml
exposes:
  - exposeId: orders_iceberg
    kind: table
    binding:
      platform: snowflake
      format: iceberg
      location:
        database: "ANALYTICS"
        schema: "MARTS"
        table: "ORDERS_ICEBERG"
        warehouse: "s3://analytics-lake/warehouse/"   # storage behind the EXTERNAL VOLUME
        iam_role_arn: "arn:aws:iam::123456789012:role/snowflake-iceberg"
```

Both halves derive names through one deterministic naming helper, so the EXTERNAL VOLUME `fluid apply` creates carries **exactly** the name `catalogs.yml` references (`FLUID_<PRODUCT_ID>_VOL`, folded from the contract id). To use a volume your Snowflake admin already created, set `binding.icebergConfig.properties.external_volume` (camelCase `externalVolume` is also accepted): `catalogs.yml` then references your volume and `fluid apply` emits no `CREATE`, so apply never collides with the operator-owned object.

Since `0.14.0`, `fluid validate` errors when an Iceberg expose is missing one of the required inputs above instead of letting the emitters silently skip it — see [Iceberg prerequisite checks](/forge_docs/cli/validate.html#iceberg-prerequisite-checks-since-0-14-0). CI note: under `--strict`, Snowflake catalogs that authenticate with secrets (`polaris` / `unity` / `rest` / `nessie`) now fail validation, because the emitted OpenTofu module is credential-free. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* The same warning covers `lakekeeper` and `bigquery`, and `hive`, `jdbc`, `hadoop` or `dynamodb` on Snowflake is an error with or without `--strict`.

### Upgrading an Iceberg expose in an external catalog

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* 0.19.0 and earlier created an EXTERNAL VOLUME for an Iceberg expose whose `location.catalog` is `lakekeeper` or `bigquery`, or is spelled `iceberg-rest`, and dbt wrote a Snowflake-managed table onto it. `hive`, `jdbc`, `hadoop` and `dynamodb` got one too; `fluid validate` now refuses them. The module now creates no volume for these catalogs. When the contract's OpenTofu state still holds the volume, the plan would drop it, so `fluid apply` stops before it plans (abridged):

```text
❌ iceberg_catalog_move_blocked  [ERR_ICEBERG_CATALOG_MOVE_BLOCKED]
  kind: iceberg-catalog-move
  error: iceberg catalog move blocked — this contract's OpenTofu state holds 1 Snowflake EXTERNAL VOLUME(s) that this contract's configuration no longer declares:

  snowflake_external_volume.sales_orders_lake_vol_FLUID_SALES_ORDERS_LAKE_VOL

The volume is named for the contract, not for an expose, so the state does not say which expose it was created for. Possible causes: this contract was applied by a forge-cli release that gave an Iceberg table in a catalog Snowflake does not manage an EXTERNAL VOLUME (this release gives it none, and dbt writes it as an externally cataloged table); or this change removed a Snowflake-managed Iceberg expose, or moved one to another catalog. ...

Iceberg exposes whose catalog earlier releases gave an EXTERNAL VOLUME:

  exposes[orders_iceberg]: location.catalog lakekeeper

Drop each from this contract's state, then re-run apply:

  tofu -chdir=.fluid/iac/snowflake/sales_orders_lake state rm snowflake_external_volume.sales_orders_lake_vol_FLUID_SALES_ORDERS_LAKE_VOL
...
```

1. Run the printed command, in the form `tofu -chdir=.fluid/iac/snowflake/<safe-id> state rm snowflake_external_volume.<name>`. It changes nothing in Snowflake; it releases this contract's claim on the volume.
2. Run `fluid apply` again.
3. Drop the volume by hand (`DROP EXTERNAL VOLUME`) only once no Iceberg table uses it. A Snowflake-managed table written onto it still does.

*([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* The volume is named per contract, so state cannot say which expose it was created for. The message names both possible causes: an upgrade from a release that gave a volume to an expose in a catalog Snowflake does not manage, or a Snowflake-managed Iceberg expose that this change removed or moved to another catalog. It blocks the same applies as before; with #707 and #709 alone it said forge-cli no longer creates the volume and listed the moved exposes as holding it.

If the table belongs in Snowflake's own catalog, remove `location.catalog` (or set it to `snowflake`) instead. A volume you name in `binding.icebergConfig.properties.external_volume` is never flagged, because no release created it. The guard finds the volume by the name derived from the contract id, so it also stops an upgrade whose edit changed `location.warehouse` to the catalog's warehouse name or removed `location.iam_role_arn`. The same guard covers Glue resources on AWS; see [Iceberg catalog-move guard](../cli/apply.md#iceberg-catalog-move-guard).

## See Also

- [Snowflake Team Collaboration Walkthrough](/forge_docs/walkthrough/snowflake) - Role-based PR review example for Snowflake teams
- [Universal Pipeline](/forge_docs/walkthrough/universal-pipeline) — Same Jenkinsfile for every provider
- [AWS Provider](./aws) — Amazon Web Services integration
- [GCP Provider](./gcp) — Google Cloud Platform integration
- [CLI Reference](/forge_docs/cli/) — Full command documentation
