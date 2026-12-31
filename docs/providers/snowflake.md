# Snowflake Provider

Deploy data products to Snowflake Data Cloud (databases, schemas and tables) using the same contract format and CLI commands as the other providers.

**Status:** ✅ Production  
**Docs Baseline:** CLI `0.18.1`, released on 5 October 2026. The site follows newer releases, and a part marked *(since …)* or *(on forge-cli `main`)* describes a later change.<br>  <!-- cli-version: historical -->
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
- ✅ **Orchestration generation**: `fluid generate schedule --scheduler airflow`; *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554), [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* `generate schedule` also writes Dagster jobs and Prefect flows that run Snowflake SQL, and Prefect files are for Prefect 3 (see [Dagster jobs and Prefect flows](#dagster-jobs-and-prefect-flows))
- ✅ **Access grants** *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))*: `fluid apply` grants each role of `accessPolicy.grants` the table privileges that `fluid policy-compile` lists for its permissions, and `USAGE` on the database and schema the product creates. Through 0.50.x nothing applied them (see [Snowflake-Native Security](#snowflake-native-security))
- ✅ **Column masks and row filters** *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))*: `fluid apply` writes `policy.authz.columnRestrictions` as one masking policy per restricted column and `policy.authz.rowFilters` as one row access policy per table (see [Column restrictions, masking and row filters](#column-restrictions-masking-and-row-filters)). A Snowflake expose that declares `policy.privacy.masking` is refused, since nothing applies it. `policy.privacy.rowLevelPolicy` and `sensitivity` on a column are still not read. Through 0.50.x `fluid apply` read none of these fields, and `fluid verify` has read `columnRestrictions` and `rowFilters` back since 0.50.2
- ✅ **Grants as written** *(since 0.52.0, [forge-cli #1378](https://github.com/Agenticstiger/forge-cli/pull/1378))*: `insert` grants `INSERT` only, `policy.authz.readers` and `writers` are granted, and a grant that would apply wider than written, or not at all, is refused (see [What each permission grants](#what-each-permission-grants))
- ✅ **Column tags** *(since 0.52.0, [forge-cli #1397](https://github.com/Agenticstiger/forge-cli/pull/1397))*: `fluid apply` sets a column's `sensitivity`, `labels` and `tags` as Snowflake column tags, and `fluid verify` reads them back (see [Column tags](#column-tags))
- ✅ **Column descriptions** *(since 0.56.0, [forge-cli #1537](https://github.com/Agenticstiger/forge-cli/pull/1537))*: a changed column `description` reaches a table that already exists, as the column's comment (see [Column comments](#column-comments))
- ✅ **Certification tag** *(from 0.55.0, [forge-cli #1503](https://github.com/Agenticstiger/forge-cli/pull/1503))*: `certification: certified` and a deprecated `lifecycle.state` set the tag `FLUID_CERTIFICATION` (see [Certification](#certification))
- ✅ **Region check** *(since 0.52.0, [forge-cli #1400](https://github.com/Agenticstiger/forge-cli/pull/1400))*: the plan stops, before any change, when the account is in another region than `binding.location.region` (see [The region is checked against the account](#the-region-is-checked-against-the-account))
- ✅ **Account check** *(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))*: `fluid apply` stops when the account the settings name is not the one the binding names (see [The binding's account](#the-binding-s-account))
- ✅ **Governance after a build** *(since 0.52.0, [forge-cli #1391](https://github.com/Agenticstiger/forge-cli/pull/1391))*: `fluid apply --mode amend-and-build` and `replace-and-build` apply the module again after a build that recreates a table (see [Governance after a build](#governance-after-a-build))
- ✅ **Column names in upper case** *(since 0.53.0, [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))*: the module writes a plain column name in upper case, as a build creates it, so masks, row filters and column tags keep working after a build recreates the table. A table the module created earlier with lower case columns needs one rename (see [Column names](#column-names))
- ✅ **Roles must exist** *(since 0.53.0, [forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404))*: the plan stops, before any change, when a role that a grant, a column restriction or a row filter names does not exist (see [A role the contract names must exist](#a-role-the-contract-names-must-exist))
- ✅ **Dialect column types** *(since 0.53.0, [forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405))*: each type name of the contract schema maps to the Snowflake type it names, and a type that Snowflake has no column type for is refused (see [Column types](#column-types))
- ✅ **Build role check** *(since 0.53.0, [forge-cli #1413](https://github.com/Agenticstiger/forge-cli/pull/1413), [forge-cli #1417](https://github.com/Agenticstiger/forge-cli/pull/1417))*: `fluid apply --mode amend-and-build` and `replace-and-build` warn, before a build runs, when the role it runs as holds a role that a column restriction or row filter covers, and `fluid verify` says whether its own session does. The check signs in only with a key pair, an OAuth token or workload identity, and notes any other sign-in without starting it (see [A build that runs as a covered role](#a-build-that-runs-as-a-covered-role))
- ✅ **Read-only checks** *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))*: `fluid doctor --live` signs in with the credential in your environment and asks who you are, and `fluid verify` reads the table's grants, masking policies and row access policy back against the contract, and its attribution tags when the contract declares one of those. `fluid apply` creates none of the grants and policies through 0.50.x, and sets the attribution tags. *(since 0.51.0)* It creates the grants, masking policies and row access policy that `fluid verify` reads back, and tags every table and view it creates (see [Check grants, policies and tags after an apply](#check-grants-policies-and-tags-after-an-apply))
- ✅ **Quality rules as data metric functions** *(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))*: `fluid apply` attaches each `contract.dq.rules` entry that a Snowflake system data metric function measures the way `fluid test` judges it, so Snowflake checks the table itself, and `fluid verify` reads them back. Every rule still runs as a dbt test and in `fluid test` (see [Quality rules as data metric functions](#quality-rules-as-data-metric-functions))
- ✅ **A reason when an apply stops on an object forge does not adopt** *(since 0.54.0, [forge-cli #1452](https://github.com/Agenticstiger/forge-cli/pull/1452))*: an apply that fails because a stream, masking policy, procedure, function, warehouse, external volume, AWS Glue catalog integration or column masking policy application already exists says why forge does not adopt that type and what to do next (see [When an object already exists](#when-an-object-already-exists))
- ✅ **Time Travel retention** *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))*: `binding.properties.data_retention_time_in_days` sets the days of Time Travel a table keeps, from 0 to 90, and `fluid verify` reads it back. A table that a dbt build left transient keeps 1 day until a build makes it permanent, and the plan says so (see [Time Travel retention](#time-travel-retention)). Through 0.53.0 no release applied the key
- ✅ **One suggestion for each object that failed to apply** *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))*: a failed `tofu apply` on Snowflake is read error by error, not at its first error only, and each error that one of the suggestions knows gets it: an object forge does not adopt, a Time Travel retention Snowflake refused, an object the applying role cannot see (`003041`) or a data metric function step that failed (see [When an object already exists](#when-an-object-already-exists))
- ✅ **Only marked objects are taken over** *(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))*: forge writes `FLUID product: <contract id>` as the first line of the comment of what it creates, and takes over an existing database, schema, table, Iceberg table, task or row access policy only when that line names the product, or with `--adopt-tables` (see [Taking over an existing object](#taking-over-an-existing-object))
- ✅ **Tasks and row access policies that already exist** *(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))*: `fluid apply` imports a task of `orchestration.tasks` and a row access policy that already exist, in a database and a schema the product creates, so an apply after a lost state does not stop on "already exists" for the ones marked for the product *(since 0.54.0, [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))*. A policy name that cannot be quoted is refused (see [A task or a row access policy that already exists](#a-task-or-a-row-access-policy-that-already-exists))
- ✅ **Names Snowflake cannot take** *(since 0.54.0, [forge-cli #1422](https://github.com/Agenticstiger/forge-cli/pull/1422))*: a name with a double quote, a control or format character, or more than 255 characters is refused before anything is written, and `fluid plan --tofu` and `fluid apply` note a name that Snowflake reads differently quoted and unquoted (see [Names Snowflake cannot take](#names-snowflake-cannot-take))
- ✅ **Tasks from `orchestration.tasks`, as declared or refused** *(since 0.54.0, [forge-cli #1424](https://github.com/Agenticstiger/forge-cli/pull/1424))*: an entry with a `name` and `sql` becomes a Snowflake task, and a schedule that cannot be written, an entry that would be two tasks or a task with nowhere to be created is refused (see [Tasks from `orchestration.tasks`](#tasks-from-orchestration-tasks))
- ✅ **Columns selected by tag** *(since 0.54.0, [forge-cli #1425](https://github.com/Agenticstiger/forge-cli/pull/1425))*: a column restriction can write `tag: pii` instead of `columns`, and a restriction whose columns cannot be told is refused (see [Columns selected by tag](#columns-selected-by-tag))
- ✅ **dbt models that build the declared table** *(since 0.54.0, [forge-cli #1428](https://github.com/Agenticstiger/forge-cli/pull/1428))*: the model forge generates for a Snowflake table takes its declared database, schema and table, so the rows land in the table that carries the grants and policies (see [A dbt model builds the table the module declares](#a-dbt-model-builds-the-table-the-module-declares))
- ✅ **Semantic views** *(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))*: an expose's `semantics` become a Snowflake semantic view beside its table, readable by the roles that read every table it names. A table whose semantics do not fit a view gets none and a note *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* (see [Semantic views](#semantic-views))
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

The contract below provisions a Snowflake table and runs a Python ingestion build. It validates on 0.18.1, and `fluid generate iac` emits a database, a schema and a clustered table from it, with tags and *(since 0.51.0)* grants.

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
      permissions: [write, insert, update, delete]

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

*(since 0.53.0, [forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405))* The contract schema admits dialect spellings of column types (`mediumint`, `datetime2`, `bytea`, `super` and others). Through 0.52.x `mediumint`, `longint`, `bigserial`, `year`, `datetime2`, `smalldatetime`, `timestampntz`, `row`, `super`, `bytea`, `raw`, `blob`, `geom` and `point` were written as `VARCHAR`, though Snowflake has a type for each, in the module `fluid apply` runs and in a dbt project generated for Snowflake alike. Each of the 79 type names of schema 0.7.7 now maps to the Snowflake type it names, or is refused, in both:

| Snowflake type | Declared as |
| --- | --- |
| `VARCHAR` | `string`, `text`, `varchar`, `varchar2`, `nvarchar`, `char`, `nchar`, `character`, `clob`, `uuid`, `uniqueidentifier`, `guid`, `enum` |
| `NUMBER(38,0)` | `int`, `integer`, `int2`, `int4`, `int8`, `int16`, `int32`, `int64`, `tinyint`, `smallint`, `mediumint`, `bigint`, `long`, `longint`, `serial`, `bigserial`, `year`, and `decimal`, `dec`, `numeric`, `number` with no precision |
| `NUMBER(19,4)` | `money` |
| `FLOAT` | `float`, `float4`, `float8`, `float32`, `float64`, `double`, `real` |
| `BOOLEAN` | `boolean`, `bool` |
| `DATE`, `TIME` | `date`, `time` |
| `TIMESTAMP_NTZ` | `datetime`, `datetime2`, `smalldatetime`, `timestamp`, `timestamp_ntz`, `timestampntz` |
| `TIMESTAMP_TZ`, `TIMESTAMP_LTZ` | `timestamptz` and `timestamp_tz`; `timestamp_ltz` |
| `VARIANT` | `variant`, `json`, `jsonb`, `super` |
| `OBJECT` | `object`, `struct`, `map`, `record`, `row` |
| `ARRAY` | `array` |
| `BINARY`, `VARBINARY` | `binary`, `bytes`, `blob`, `bytea`, `raw`; `varbinary` |
| `GEOGRAPHY`, `GEOMETRY` | `geography`; `geometry`, `geom`, `point` |

Arguments carry over: `datetime2(7)` is `TIMESTAMP_NTZ(7)` and `raw(16)` is `BINARY(16)`.

A type that Snowflake has no column type for is refused, where it was written as `VARCHAR` before: `bignumeric`, `bit`, `interval` and `hll`. `fluid validate`, `fluid generate iac` and `fluid apply` refuse such a Snowflake table, and `fluid validate` refuses a dbt build on Snowflake. The message names a type that holds the values:

```text
expose 'loans': Snowflake cannot hold its columns as declared: 'issue_flag' is declared 'bit', which Snowflake has no column type for; 'loan_period' is declared 'interval', which Snowflake has no column type for. Column 'issue_flag': Declare boolean for a true or false value, or binary for a string of bits. Column 'loan_period': Declare two columns that hold its start and end, or a number of seconds.
```

For `bignumeric` it says `decimal(38,s)` when every value fits in 38 digits, or `string`, and for `hll` it says `binary`, which holds a sketch's bytes.

A length or a number of fractional-second digits that a Snowflake type cannot take is refused too. Through 0.52.x a longer length went into the table's DDL and failed at apply, and `time(12)` and `varchar(0)` were written as `TIME` and `VARCHAR` without a word.

| Type | Takes |
| --- | --- |
| `VARCHAR` | a length from 1 to 134217728 |
| `BINARY`, `VARBINARY` | a length from 1 to 67108864 |
| `TIME`, `TIMESTAMP_NTZ`, `TIMESTAMP_TZ`, `TIMESTAMP_LTZ` | 0 to 9 fractional-second digits |

An argument must be written in digits (`varchar(abc)` is refused), and `varchar(max)` is still the bare `VARCHAR`. A refusal names the limit, for example `Declare a length from 1 to 134217728 in digits, for example varchar(255).`

`fluid verify` and the column drift report of `fluid apply` compare a declared type as the Snowflake type forge writes for it. Through 0.52.x a table that forge made from `int64`, `uuid`, `struct` or another alias spelling was reported as a type mismatch. On a Snowflake Iceberg table in Snowflake's own catalog, `super`, `row`, `geom` and `point` are refused, as `variant`, `object` and `geometry` are. Through 0.52.x they were written as text columns.

::: warning forge does not convert an existing column
A table made before 0.53.0, by the module or by a dbt build that forge generated, holds a `VARCHAR` column where the contract declares `mediumint`, `longint`, `bigserial`, `year`, `datetime2`, `smalldatetime`, `timestampntz`, `row`, `super`, `bytea`, `raw`, `blob`, `geom` or `point`. The module leaves a table's columns to what builds into it, so `fluid apply` plans no change for such a column, keeps it and its rows, and names it as column drift. `fluid verify` reports a type mismatch, and `fluid verify --strict` fails on it. To give the column its new type, recreate it as a data migration that you run: add a column of the new type, copy the values into it, drop the old column and rename the new one, or recreate the table.
:::

::: warning A corrected type does not change an existing table
Through 0.52.x the Snowflake module wrote a type name that its table did not know as `VARCHAR`, without a warning. Because the module lists `column` in `lifecycle.ignore_changes`, a type that you correct in the contract later does not change a table that exists; `fluid verify --strict` reports the mismatch.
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

### What an apply no longer accepts

*(since 0.56.0, [forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522), [forge-cli #1583](https://github.com/Agenticstiger/forge-cli/pull/1583))* Each of these ended with success before, or ran something else than the contract says:

- **A Snowflake expose beside a `local` one.** One apply uses one provider for every expose. `fluid plan` and `fluid apply` exit `1` with `apply_mixed_providers` and name the exposes on each side. Apply what is on Snowflake with `--provider snowflake`, and move the local exposes to a contract of their own. A `data_profile` expose can stay. `--mode amend-and-build` and `replace-and-build` are not refused.
- **A build whose `properties.language` is `python`, `pyspark`, `scala` or `r`, with its code in `properties.sql`.** It is not run as SQL: an apply that would run it exits `1` and says how to declare the job.
- **A DuckDB acquisition build bound to a Snowflake expose.** [forge-cli #1586](https://github.com/Agenticstiger/forge-cli/pull/1586) It wrote a file on this machine. It is refused before anything connects: use an engine that loads Snowflake, such as dlt.
- **A dlt build with no `properties.dlt.destination`, on a Snowflake expose.** [forge-cli #1559](https://github.com/Agenticstiger/forge-cli/pull/1559) It filled a local DuckDB file. It now fails before it reads a row; set the destination. `fluid validate`, `fluid plan` and `fluid apply --dry-run` do not report it yet.

### Preview copies for a pull request

*(since 0.56.0, [forge-cli #1562](https://github.com/Agenticstiger/forge-cli/pull/1562))* `fluid preview create` clones the schemas a product owns into a private TRANSIENT database for one pull request, and lets a reviewer role read the objects it can read on the source. See [`fluid preview`](../cli/preview.md). A reviewer gets no SELECT on a copy that `create` cannot confirm to match its source as it is now: see [when a reviewer gets no SELECT](../cli/preview.md#when-a-reviewer-gets-no-select).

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

No `USAGE` on the database or schema is compiled. *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` adds `USAGE` on the database and schema the product creates, and on a [schema `PUBLIC`](#schema-public) the product has as its own, so a granted role can reach the table. A database or schema that the product only references keeps the grants its owner made.

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* Each permission now adds only the privileges it names: `insert` adds `INSERT`, `update` adds `UPDATE`, `delete` adds `DELETE`, and `write` adds all three, each beside `SELECT`, which every Snowflake grant carried until 0.52.0, when `insert` stopped carrying it (see [What each permission grants](#what-each-permission-grants)). Through 0.50.1 any of them added all three, as the table above shows, so a grant to read, insert and update could also delete. A grant with an empty `resources` list now compiles to no binding and warns, where through 0.50.1 it covered every expose. *(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* `fluid validate` warns on it too, and on any scope that is not `$.exposes[*]` or an expose by id, so `--strict` and `fluid ship` stop on the grant. [`fluid policy compile`](../cli/policy-compile.md#snowflake-grants) has the full table and an example.

An Iceberg expose on `platform: snowflake` compiles to the same Snowflake grant, except with `location.catalog: glue`, which compiles to AWS Glue bindings. When the expose names another catalog outside Snowflake (`lakekeeper`, say), the output also carries a warning that the grant covers Snowflake readers only, and that every other engine needs the grant in that catalog. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* On 0.19.0 and earlier, an Iceberg expose compiled to AWS S3 and Glue bindings, whatever its platform. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A Glue-cataloged one now compiles to the Snowflake grant too, beside the grant on the Glue table (in `location.glue_database`, else `location.database`) and, when the binding names a `bucket`, on that bucket: see [A Snowflake Iceberg table in Glue](../cli/policy-compile.md#a-snowflake-iceberg-table-in-glue).

::: tip Since 0.51.0, `fluid apply` applies Snowflake grants
*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* Each role of `accessPolicy.grants` holds the table privileges that `fluid policy-compile` gives its permissions: `read` is `SELECT`, and `insert`, `update`, `delete` and `write` add the matching privileges. A grant is a resource the provider owns, so a later apply finds nothing to do, and a grant that leaves the contract is removed on the next apply without `--allow-data-loss`, since a grant holds no rows. The roles must already exist: `fluid apply` creates none. A grant that covers a view with no body is refused, as is an expose with no database and schema (see [Declarations Snowflake refuses](#declarations-snowflake-refuses)). A principal maps to a role through `binding.principals` (see [Column restrictions, masking and row filters](#column-restrictions-masking-and-row-filters)), and a principal that the binding does not map to a role is refused by `fluid validate`, `fluid plan` and `fluid apply`.

`fluid policy-apply` still applies nothing on Snowflake: it exits 0 and prints that the Snowflake provider has no standalone policy applier and that grants are applied during `fluid apply`. *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* The message now says what `fluid apply` writes on Snowflake (grants from `accessPolicy` and from `policy.authz` readers and writers, masking policies from column restrictions, and a row access policy from row filters) and points to `fluid verify --strict` to check them. Through 0.50.x the Snowflake module emitted no grant from `accessPolicy` (its only grant source was a top-level `security.access_control` block, which the schema rejects), so `accessPolicy.grants` reached no Snowflake role and `fluid validate` did not warn. On those releases, grant the roles with your own tooling, for example a SQL migration that runs `GRANT SELECT ON TABLE ... TO ROLE ...`, using the compiled bindings as the list.
:::

### What each permission grants

*(since 0.52.0, [forge-cli #1378](https://github.com/Agenticstiger/forge-cli/pull/1378))* One map turns a grant's permissions into Snowflake table privileges. `fluid policy compile` writes it, `fluid apply` grants it and `fluid verify` expects it. The contract schema lists the permissions in lower case:

| Permission | Privileges on a table |
| --- | --- |
| `read`, `select`, `query` | `SELECT` |
| `insert` | `INSERT` |
| `update` | `UPDATE`, `SELECT` |
| `delete` | `DELETE`, `SELECT` |
| `write` | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |

`insert` grants `INSERT` and nothing else: Snowflake runs an insert without `SELECT`, so a role that only loads rows no longer reads the table. Through 0.51.x `insert` carried `SELECT`. `update` and `delete` keep `SELECT`, because Snowflake refuses them without it, with or without a `WHERE` clause. An Iceberg table takes `SELECT` only.

`policy.authz.readers` and `writers` of a Snowflake expose are granted now, as on Databricks. A reader gets `SELECT`, and a writer gets `INSERT`, `UPDATE`, `DELETE` and `SELECT`, or `SELECT` only on an Iceberg table. Each principal maps to a role through `binding.principals`, like an `accessPolicy` grant, or is written `role:<NAME>`, and `fluid verify` checks them. Until 0.52.0 nothing granted them on Snowflake.

A grant that would apply wider than written, or not at all, is refused by `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply`, each with the fix. `fluid policy compile` exits `1` on the first of these as well:

- A permission that no Snowflake table privilege expresses: `admin`, `manage` and `create` (they compiled to `SELECT`), a word the schema does not know, and a grant that lists no permissions (policy compile read it as `read`, and apply granted nothing). List the permissions the role needs, and grant ownership, schema privileges and administration in Snowflake itself.
- `conditions` on a grant that covers a Snowflake expose. A Snowflake grant has none, so the grant would have been unconditional.
- A grant scoped to an `exposeId` that the contract does not have.
- A principal of `policy.authz.readers` or `writers` that the binding does not map to a role: add it to `binding.principals`, or write it `role:<NAME>`. On `fluidVersion` 0.7.5 or older, which has no `binding.principals`, write it `role:<NAME>`.
- `policy.authz.readers` or `writers` on an Iceberg expose in a Glue or REST catalog, as its `accessPolicy` grants already are: the module creates no table for it to grant on.
- An `insert`-only grant on a Snowflake Iceberg table, which takes `SELECT` only here: it would grant nothing. Scope it to the table exposes, or add `read`.
- Through 0.55.0, in `security.access_control.grants`, which only `fluid generate iac` read (the contract schema has no `security` block, so `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac` now [refuse it](#a-top-level-security-block)): a grant that names an object type without the object, or the object without its type (it became a grant on the whole account; write `object_type: ACCOUNT` for an account privilege), and a privilege that the contract's access declarations already grant the role on the same table, view, schema or database (two resources would hold it, and removing either would revoke it).

A refusal names a permission only when it reads as a permission word. Any other value, such as a connection string, is described and never shown.

`fluid policy compile` explains the two Snowflake grants it compiles nothing for: an expose with no `location.database` (it names the privileges the grant would have given), and a Snowflake-managed Iceberg table bound to another platform (no grant on its bucket either). *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* A grant that the compiler refuses is reported as `policy_compile_refused` (`ERR_POLICY_COMPILE_REFUSED`) with the fix. Before 0.52.0 it was reported as a crash, `policy_compiler_crashed`, which is now kept for a real crash.

### A role the contract names must exist

*(since 0.53.0, [forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404))* Every role that a grant, a column restriction or a row filter names must exist before anything is applied. Through 0.52.x a grant to a missing role failed half way through `fluid apply`, after the tables and policies before it were created. A column restriction or row filter that named a missing role applied without error and covered nobody, because its policy asks `IS_ROLE_IN_SESSION` for a role that no session can hold: the column or the rows stayed readable to the readers the contract meant to restrict.

The module now reads each of those roles at plan time, with one `snowflake_account_roles` data source per role, and the plan stops before any change when `SHOW ROLES` returns no role of that exact name. The check is part of the module that `fluid generate iac` writes, so a `tofu plan` that you run by hand on it stops the same way. `fluid apply` prints the role and the fix, and creates nothing:

```text
A grant, column restriction or row filter in the contract names the Snowflake role KEEPER, and SHOW ROLES returns no role of that exact name: the role does not exist, or the role running fluid apply cannot see it. Create the role, or correct its name in the contract (an unquoted name is stored upper case; a quoted one keeps its case), and run fluid apply again.
```

- **Which roles.** Each role of the compiled governance of a Snowflake expose: the grants of `accessPolicy`, the `policy.authz` readers and writers, the column restrictions and the row filters, as `binding.principals` maps their principals or as they are written `role:<NAME>`. Through 0.55.0, `fluid generate iac` also checked each role of a `security.access_control.grants` entry, read as the provider reads it (quotes off, case kept).
- **The name is compared exactly.** `SHOW ROLES LIKE` ignores case and reads `%` and `_` as wildcards, so the module uses it only to narrow the read, then compares the name of each row it returns. A role that differs from the declared one only by case, or that a `%` or `_` would match, does not count. An unquoted contract name (`role:keeper`) is stored upper case by Snowflake and is `KEEPER` in the grant, in the policy bodies and in the check. A quoted one (`role:"Seed_Bank"`) keeps its case in all three.
- **The check needs `SHOW ROLES` to list the role.** A role that does not exist and a role that the role running the plan cannot see fail the same way, and the message says both. On the test account, a role with no administrative privilege saw every account role, so what the check asks is that the role exists.
- **The message is shown whole when the role check is the only error of the plan.** A plan that also failed for another reason, such as a refused sign-in, shows the end of the raw output with its secrets masked, so no error is hidden behind the roles.

A contract that named a role which does not exist applied before, with the grant failing or the policy covering nobody. It now stops: create the role first, or correct its name in the contract.

## Governance Scope

Use the governance commands this way:

- `fluid policy-check` validates governance declarations in the contract.
- `fluid policy-compile` lists the grants `accessPolicy` asks for. `fluid policy-apply` applies none of them on Snowflake. *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` applies the grants, the column masks and the row filters; through 0.50.x it applied none of them.
- `fluid apply` writes the table's COMMENT: the contract description, a `FLUID classification` section (`fluid_layer`, `fluid_product_type`, `fluid_domain`, `fluid_version`) and the contract YAML. *(since 0.54.0)* That contract YAML is the one its author wrote: every `{{ env.NAME }}` placeholder stays in it. Texts that are made to be read on their own, such as a description, a domain, a label or the text of a column, still show the value of a variable, and forge masks only the credentials it recognises, so keep credentials out of the contract ([GHSA-qqfq-f8xp-gr3p](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-qqfq-f8xp-gr3p)). *(since 0.51.0, [forge-cli #1351](https://github.com/Agenticstiger/forge-cli/pull/1351))* It also tags every table, view, task, stream and isolated warehouse it creates in a schema of the product's own (a product with no schema of its own gets no tags), with the product's name, layer, type, owner team, FLUID version and contract version, the contract's labels, classification, jurisdiction, regulation and residency, and its `tags`. An expose's own labels, classification, version and tags go on its table or view only. *(from 0.55.0, [forge-cli #1503](https://github.com/Agenticstiger/forge-cli/pull/1503))* The label `certification` of a product or an expose is not a tag of its own: see [Certification](#certification). *(since 0.53.0, [forge-cli #1416](https://github.com/Agenticstiger/forge-cli/pull/1416))* A `{{ env.NAME }}` placeholder whose variable name reads as a credential's (it holds a word such as password, secret, token or key) is not filled in where the rendered contract is written, in this comment or in the files of the generated module: it stays as written, with a warning that names it. `PAT` is now one of those words as a whole word of the name (`SNOWFLAKE_PAT`, `GITHUB_PAT`, `AZURE_DEVOPS_EXT_PAT`), as `PASS`, `PW` and `SALT` are, while `PATH` and `PATTERN` are not read so. Through 0.52.x a `{{ env.SNOWFLAKE_PAT }}` was filled in. Write such a value where the provider reads its credentials, or name the variable outside the credential words. The value of an environment variable whose name ends in `_PAT` is also masked wherever it appears in output, as one that ends in `_TOKEN` or `_PASSWORD` is. *(since 0.53.0, [forge-cli #1411](https://github.com/Agenticstiger/forge-cli/pull/1411), [forge-cli #1418](https://github.com/Agenticstiger/forge-cli/pull/1418))* The comment keeps the words of a contract's authentication mode. Before 0.53.0 a `policy.authn: custom`, as in the working example above, made forge mask `custom` wherever its letters appear, so the word `customer` in the description and in the contract the comment keeps read `***REDACTED***er`. A value under a key that names a mode (`authn`, `authz`, `authenticator`, `auth_type`, `auth_mode`, `oauth_flow` and the like) is left readable only when it is a mode word: a `policy.authn` value of the contract schema (`api_key`, `custom`, `iam`, `jwt`, `none`, `oauth2`, `oidc`), an `authenticator` value of the Snowflake connector (`snowflake`, `externalbrowser`, `oauth`, `snowflake_jwt` and the like), or `basic`, `bearer`, `digest` or `pat`. Any other value under such a key is masked in the comment and in the files of the generated module.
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

*(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* `fluid apply` compares these settings with the account the contract names: see [The binding's account](#the-binding-s-account).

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

The pair is derived from `<org>-<account>`, from a locator with its region (`xy12345.eu-central-1`) and from the host form of those (`<org>-<account>.snowflakecomputing.com`). *(since 0.52.0, [forge-cli #1403](https://github.com/Agenticstiger/forge-cli/pull/1403))* A cloud suffix (`xy12345.eu-central-2.aws`, and the `.azure` and `.gcp` forms) and a `.privatelink` label (`org-acct.privatelink`) are kept, in the host forms too. The split is lossless: the provider joins the organisation and the account name back with `-`, so the pair rebuilds the account as typed, minus the host. Through 0.51.x the suffix and the label were cut, and against an account whose host needs them the sign-in failed on the server certificate.

Two forms still cannot be bridged. A bare account locator with no organisation (`xy12345`, or its host form `xy12345.snowflakecomputing.com`) keeps its legacy value deliberately, so the provider's actionable "enable the experiment" error survives instead of degrading to a vaguer "account is empty". A URL with a scheme (`https://xy12345.eu-central-1.aws.snowflakecomputing.com`) is split with the scheme in the organisation (`https://xy12345.eu`), since the overlay reads the raw environment variable without the normalisation described above, and you get a plan against an account that does not exist. For those two, or when your `SNOWFLAKE_ACCOUNT` is in none of the forms above, set the pair yourself:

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

### Settings a project file cannot set

*(since 0.52.0, [forge-cli #1403](https://github.com/Agenticstiger/forge-cli/pull/1403))* A project's `.env` travels with the project and may be written by someone else, and the Snowflake provider and connector read these names from the environment. These names are added to the Snowflake settings that a project file already could not set. They are protected like `AWS_CONFIG_FILE` and `DATABRICKS_CONFIG_FILE`: a project file that sets one is ignored with a warning that names the file, and the shell still sets them, as does the file `FLUID_SECRETS_FILE` names for the commands that read it (`fluid apply`, `fluid publish` and `fluid verify`). Move the ones you use there.

| What the setting chooses | Names |
| --- | --- |
| Where configuration, profiles, a token file or a browser sign-in are read from, written to or sent to | `SNOWFLAKE_CONFIG_PATH`, `SNOWFLAKE_PROFILE`, `SNOWFLAKE_HOME`, `SNOWFLAKE_CONNECTIONS`, `SNOWFLAKE_DEFAULT_CONNECTION_NAME`, `SNOWFLAKE_CONNECTION_NAME`, `SNOWFLAKE_USE_LEGACY_TOML_FILE`, `SNOWFLAKE_SKIP_TOML_FILE_PERMISSION_VERIFICATION`, `SNOWFLAKE_TOKEN_FILE_PATH`, `SNOWFLAKE_OAUTH_AUTHORIZATION_URL`, `SNOWFLAKE_OAUTH_REDIRECT_URI`, `SNOWFLAKE_OKTA_URL`, `SNOWFLAKE_TOKEN_ACCESSOR_TOKEN_ENDPOINT`, `SNOWFLAKE_TOKEN_ACCESSOR_REDIRECT_URI`, and every name that starts with `SF_TEMPORARY_CREDENTIAL_` |
| How the server's certificate and its revocation are checked, the TLS floor and ciphers, and the SAML URL check | `SNOWFLAKE_INSECURE_MODE`, `SNOWFLAKE_DISABLE_OCSP_CHECKS`, `SNOWFLAKE_CERT_REVOCATION_CHECK_MODE`, `SNOWFLAKE_MIN_TLS_VERSION`, `SNOWFLAKE_TOKEN_ACCESSOR_MIN_TLS_VERSION`, `SNOWFLAKE_TLS_CIPHERS`, `SNOWFLAKE_DISABLE_SAML_URL_CHECK`, and every name that starts with `SNOWFLAKE_OCSP_`, `SF_OCSP_` or `SNOWFLAKE_CRL_` |
| The proxy, and where files are written | `SNOWFLAKE_NO_PROXY`, `SNOWFLAKE_TMP_DIRECTORY_PATH`, `SNOWFLAKE_TROUBLESHOOTING_ENABLED`, `SNOWFLAKE_TROUBLESHOOTING_REPORT_PATH`, and every name that starts with `SNOWFLAKE_PROXY_` |
| The connector's workload identity and platform switches, where a workload identity may be sent, the program it opens a browser with, and the check of the configuration file's permissions | `SNOWFLAKE_WIF_ALLOWED_HOST_SUFFIXES`, `SNOWFLAKE_ENABLE_AWS_WIF_OUTBOUND_TOKEN`, `SNOWFLAKE_RUNNING_INSIDE_XP`, `SNOWFLAKE_RUNNING_INSIDE_SPCS`, `SF_TEST_BROWSER_OPENER`, `SF_SKIP_WARNING_FOR_READ_PERMISSIONS_ON_CONFIG_FILE` |

The sign-in names a project may bring along with its own credential still load: user, role, warehouse, database, schema, the credentials, and an account that pairs with a project credential. The sign-in token file's path is read only from the operator's sources (the environment, the keyring and the operator's secret store), under any spelling of its name: no project file supplies it to forge.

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

When you run `fluid apply` on the contract above, the OpenTofu module creates a database, a schema and a table. *(since 0.51.0)* It also grants the five roles of `accessPolicy` the table privileges and `USAGE` on the database and schema, and tags the objects it creates (see [Governance Features](#governance-features)). `fluid generate iac` shows the same module: 63 resources on 0.54.0. The warehouse named in `execution.runtime.resources` must already exist; it is used, not created.

| Resource | Details |
|----------|---------|
| **Database** | `CRYPTO_DATA` |
| **Schema** | `CRYPTO_DATA.MARKET_DATA` |
| **Table** | `CRYPTO_DATA.MARKET_DATA.BITCOIN_PRICES` — clustered by `price_timestamp` |

*(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* A table whose `contract.dq.rules` a Snowflake data metric function can measure also gets those functions, attached with one `snowflake_execute` step each (see [Quality rules as data metric functions](#quality-rules-as-data-metric-functions)).

*(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* A table that declares `data_retention_time_in_days` gets that Time Travel retention on the table resource itself (see [Time Travel retention](#time-travel-retention)).

*(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* A table expose whose `semantics` hold a dimension, a measure or a metric also gets a semantic view, when its semantics fit one *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* (see [Semantic views](#semantic-views)).

*(since 0.54.0, [forge-cli #1424](https://github.com/Agenticstiger/forge-cli/pull/1424))* An isolated warehouse that the module creates (`containers.warehouse: isolated`) is written as a `STANDARD` warehouse. An account's default type can be adaptive, which ignores a warehouse's size and auto-suspend. The provider already creates a standard one, so a warehouse created earlier plans no change.

### Schema `PUBLIC`

*(since 0.56.0, [forge-cli #1613](https://github.com/Agenticstiger/forge-cli/pull/1613))* Snowflake creates a schema `PUBLIC` with every database. A contract may bind it, and an ordinary deploy role is enough: forge only names the schema, so the role needs no account privileges for it. Through 0.55.0 the module declared `PUBLIC` as a schema of its own, and the apply failed for a role without them.

Only the exact name `PUBLIC` counts. A schema `public`, in lower case, is another schema, which forge creates and manages like any other.

What forge does not do with `PUBLIC`:

- It does not create, alter or drop it: the module declares no `snowflake_schema` for it. Its managed access setting and its comment stay as they are.
- It does not bring back a `PUBLIC` that was dropped. The apply stops with Snowflake's error and says to run `CREATE SCHEMA "<database>"."PUBLIC";`, or to bind a schema with another name.
- In a database the product only references, it takes over no tag that already exists in `PUBLIC`. The apply stops on such a tag and says how to go on. A tag already in the state stays managed.

The product's objects are still created in it. When `PUBLIC` is the product's own (not `schema: shared`), the roles that read them get `USAGE` on it and it can hold the product's tags. A task or a row access policy that already exists in it is then taken over, on the [usual terms](#taking-over-an-existing-object), when the product also creates the database. A product bound to `PUBLIC` cannot be [previewed](../cli/preview.md#limits). If you have applied such a product before, read [the upgrade note](../upgrading.md#changes-in-0-56-0) before you move it or destroy it.

**Moving a product out of `PUBLIC`.** Its data does not move with it. The apply destroys the tables forge holds in `PUBLIC` and creates empty ones in the new schema, and the [data-loss gate](../cli/apply.md#opentofu-data-loss-gate) stops it until you pass `--allow-data-loss`. Keep a copy of the data before you do. If the contract has a `packaging` block and the product has no other schema of its own, the apply that first binds a new schema of its own is refused once with `shared-adoption-requires-flag`. The refusal itself destroys nothing. When no other product has the new schema, run that apply once with [`--adopt-shared-container`](../cli/apply.md#packaging-modes). This is a known issue.

**A second product in the same database.** The product that does not create the database declares its containers as shared, so that forge neither creates them nor takes them over:

```yaml
packaging:
  pool: library-platform
  containers:
    database: shared
    schema: shared
    warehouse: shared
```

Give `database`, `schema` and `warehouse` an entry each, because one without an entry is isolated unless `packaging.mode` is `shared`. *(since 0.56.0, [forge-cli #1607](https://github.com/Agenticstiger/forge-cli/pull/1607))* The name of a shared database or schema may hold `$` or `-`. The database and the warehouse must already exist, and with `schema: shared` the product has no tags. forge grants no `USAGE` on a shared database or schema, so the roles that read the product's tables need that from their owner. The block needs `fluidVersion: "0.7.6"` or later: see [Packaging modes](../cli/generate-iac.md#packaging-modes).

### Tasks from `orchestration.tasks`

*(since 0.54.0, [forge-cli #1424](https://github.com/Agenticstiger/forge-cli/pull/1424))* A Snowflake product's planner makes a Snowflake task of each `orchestration.tasks` entry that has a `name` and `sql`, and `fluid apply` creates it with the module.

```yaml
orchestration:
  engine: none
  tasks:
    - name: ROLLUP_LOANS
      sql: INSERT INTO LENDING.LOAN_COUNTS SELECT COUNT(*) FROM LENDING.LOANS
      schedule: 3 HOURS
      warehouse: SHELF_WH
    - name: PURGE_LOANS
      sql: DELETE FROM LENDING.LOANS WHERE RETURNED_ON < DATEADD(year, -2, CURRENT_DATE)
      schedule: 0 9 * * MON-FRI Europe/Zurich
      enabled: false
```

| Key | What it does |
| --- | --- |
| `name`, `sql` | The task and its statement. An entry without `sql` makes no Snowflake task |
| `schedule` | When it runs, in one of the forms below |
| `warehouse` | The warehouse that runs it |
| `enabled` | `false` leaves the task suspended. A task is started otherwise |
| `after` | The tasks it runs after, each by its full name, `DATABASE.SCHEMA.NAME` |

*(since 0.54.0, [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* Tasks that run after one another are created and changed one at a time, each after the tasks it runs after. Tasks of different graphs wait for each other too.

The task is created in the database and schema of the run's Snowflake settings (`SNOWFLAKE_DATABASE` and `SNOWFLAKE_SCHEMA`, or the connection profile), not in an expose's. With no schema set it goes to `PUBLIC`. With no database set, `fluid plan`, `fluid apply` and `fluid generate iac` stop and name the settings to set. Through 0.53.0 the task was left out of the module without a word.

**Schedule forms.**

- `<n> MINUTE[S]` or `<n> HOUR[S]`, from 1 to 11520 minutes. Hours are written as minutes, so `3 HOURS` is 180 minutes. Through 0.53.0 an hour schedule was written as a cron expression, which Snowflake refuses at apply.
- A cron expression of five fields and a time zone, with or without `USING CRON`, such as `0 9 * * MON-FRI Europe/Zurich`. The time zone is spelled as IANA spells it, and `L` (day of month) and `<weekday>L` (day of week) work.

**What is refused.** `fluid validate` lists each of these, and `fluid plan`, `fluid apply` and `fluid generate iac` stop on them with the kind `snowflake-task`:

- On an entry with `sql`, a schedule in any other form: a schedule in seconds, a cron expression with no time zone, `?`, `#` or `W` in a field, a weekday of 7, a range that runs backwards, a day that no listed month has (when the day of week is `*`), a value out of its field's range, a time zone not spelled as IANA spells it, or more than 11520 minutes.
- An entry with `sql` and an Airflow `operator` or `type`. The planner would make a Snowflake task of its `sql` and the Airflow export would read the operator, so one entry would be two tasks. Keep one, or split the entry.
- An entry with `sql` and no `name`, which made no task.
- `tasks` that is not a list, or an entry that is not a mapping. The planner stopped on each, and the run then planned none of the product's tasks, views or streams.

*(since 0.54.0, [forge-cli #1486](https://github.com/Agenticstiger/forge-cli/pull/1486))* `fluid validate` reads the contract as written, so it leaves a schedule that holds a `{{ env.NAME }}` placeholder to `fluid apply`, which reads it filled in and refuses the same forms.

```text
 1. orchestration.tasks[A_TASK] has sql and an Airflow operator: the Snowflake planner makes a Snowflake task of its sql, and the Airflow export reads the operator, so one entry would be two tasks. Keep sql (a Snowflake task) or the operator (an Airflow task), not both; split the entry in two to have both.
```

A contract that was accepted before can now be refused: write the schedule in one of the forms above, keep `sql` or the operator, and set the database. *(since 0.54.0, [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* A task that already exists in a database and a schema the product creates is imported before the plan when it is marked for the product, or with `--adopt-tables`: see [A task or a row access policy that already exists](#a-task-or-a-row-access-policy-that-already-exists).

### Dagster jobs and Prefect flows

*(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554), [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* `fluid generate schedule --scheduler dagster` (or `prefect`) and `fluid export --engine dagster` (or `prefect`) write a file that runs Snowflake SQL. `fluid export --engine dagster` did this before; new are `generate schedule`, which also finds the provider by itself, and Prefect 3 files. These are the `orchestration.tasks` entries of type `provider_action`, not the [Snowflake tasks](#tasks-from-orchestration-tasks) above:

```yaml
orchestration:
  engine: airflow
  schedule: "0 6 * * *"
  tasks:
    - taskId: rollup
      type: provider_action
      action: snowflake.sql.query
      params:
        sql: SELECT 1
```

- **Actions.** Three parts: `snowflake`, then `sql`, `query` or `snowflake`, then `query`, `run_query`, `execute_sql`, `execute` or `run`, with the statement in `params.sql`. A task with no code in the engine is refused by its id and action.
- **Account.** `fluid generate schedule` takes it from `SNOWFLAKE_ACCOUNT` in your environment and writes it into the file. An expose bound to another account is refused, and so is an account from the project's own `.env` file. `fluid export` writes the account that your provider settings give and compares nothing. To run the file against another account, make it again.
- **Database and warehouse.** From the bindings, else from the environment. The command stops and asks for one that nobody named.
- **Sign-in.** A Dagster job reads `SNOWFLAKE_USER` and `SNOWFLAKE_PASSWORD` when it runs. A Prefect flow reads two Prefect `Secret` blocks, `snowflake-user` and `snowflake-password`, and needs Prefect 3.2 or later.

Make every Prefect file again: one from an earlier release does not load in Prefect 3. Make a Dagster job for Snowflake again too, so that a failed task no longer logs its SQL.

### Names Snowflake cannot take

*(since 0.54.0, [forge-cli #1422](https://github.com/Agenticstiger/forge-cli/pull/1422))* The module writes each name between double quotes. Snowflake takes any text there, up to 255 characters, but a double quote would end the name early, and a control, format, surrogate, line separator or paragraph separator character can make one name read as another. A name with one of those, or a longer one, is refused before anything is written:

- the database, schema, table or view of a Snowflake expose, the warehouse the module creates and an external volume the binding names: `fluid validate` reports these, and `fluid plan`, `fluid apply` and `fluid generate iac` stop on them;
- the name of an `orchestration.tasks` task and of the warehouse it names: `fluid plan`, `fluid apply` and `fluid generate iac` stop on them, and `fluid validate` does not read them;
- the name of a masking or row access policy in the top-level `security.policies` block: the schema rejects that block, so `fluid plan`, `fluid apply` and, *(since 0.56.0, [forge-cli #1550](https://github.com/Agenticstiger/forge-cli/pull/1550))*, `fluid generate iac` stop on the schema error first, and `fluid validate` lists the name beside it. Through 0.55.0 `fluid generate iac` stopped on the name.

The message says where the name is: a part of the contract, or for a task the planned action that holds it, such as `actions[3] (sf.task.ensure).name`:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: snowflake-identifier-invalid
  error: exposes[0].binding.location.table cannot be written as a quoted Snowflake name: it has a double quote.
  remediation: ['Remove the double quote, control or format character from the name, or shorten it to 255 characters or fewer.']
```

The format characters include the zero-width joiner and non-joiner that some scripts use inside a word. A space, a dot or a `$` passes. Through 0.53.0 such a name was written into the module as it stood.

**Lower-case names.** A name that Snowflake reads as a different object quoted and unquoted, such as `loans`, is legal, and accounts hold such objects, so `fluid apply` does not refuse it and nothing is renamed. `fluid plan --tofu` and `fluid apply` print a note that names the part of the contract, not the name:

```text
  note: expose loans: the table name is a different object quoted and unquoted (it has lower-case letters). The module creates it quoted, as written, so a dbt build or an unquoted client reaches the upper-case name, another object, or none when the name cannot be written unquoted.
```

*(since 0.54.0, [forge-cli #1428](https://github.com/Agenticstiger/forge-cli/pull/1428))* For a table with grants, masks or row filters that a dbt build on Snowflake writes, generating the dbt project refuses such a name, and the note says so instead: see [A dbt model builds the table the module declares](#a-dbt-model-builds-the-table-the-module-declares).

A column name is a different case: see [Column names](#column-names).

### Two objects at one OpenTofu address

*(since 0.56.0, [forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))* The module names each object by joining the parts of its name with `_`, and writes every other sign as `_` too. So the tables `SHELF.LENDING.RAW_LOANS` and `SHELF.LENDING_RAW.LOANS` were one resource, as were `RAW_LOANS` and `RAW-LOANS` in one schema, and the module held only one of the two. `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac` now name both and stop before anything is planned (`snowflake-name-collision`):

```text
The tables SHELF.LENDING.RAW_LOANS and SHELF.LENDING_RAW.LOANS both resolve to the OpenTofu address snowflake_table.library_loans_SHELF_LENDING_RAW_LOANS, so one would silently replace the other. Rename the one that is new so the joined names differ, or give it a product of its own. If the contract has had both for longer, look which of the two exists and rename the one that does not. When both exist, keep the name the OpenTofu state holds at that address (tofu state show).
```

If the contract has had both for longer, look in the warehouse first (`SHOW TABLES` in both schemas): the module created only one of them, and in one schema the table that exists can be the other expose's table under a new name, with its rows. For two databases or two schemas at one address, keep the name that exists in both exposes: any other name makes the next plan replace the tables.

### A dbt model builds the table the module declares

*(since 0.54.0, [forge-cli #1428](https://github.com/Agenticstiger/forge-cli/pull/1428))* The model that `fluid generate transformation` writes for a Snowflake table takes the `database`, `schema` and `table` of `binding.location` as its dbt config: in the generated `schema.yml`, or, for the dimensional and Data Vault layouts, in `dbt_project.yml`. It is built as a table whatever its stage name reads as. Through 0.53.0 the model was not given the declared table as its config, so where its name, or the database or schema that the dbt profile builds in, differed from `binding.location`, its rows went into another table than the one that carries the grants and policies.

- The project carries a `generate_schema_name` macro (`macros/fluid_generate_schema_name.sql`) that builds these models in their schema as written; every other node keeps dbt's own schema name. A project that defines its own `generate_schema_name` macro beside it does not parse: keep one of the two.
- *(since 0.54.0, [forge-cli #1486](https://github.com/Agenticstiger/forge-cli/pull/1486))* A generated model names the declared database, schema and table, so a run with another dbt target, such as a developer's own profile, writes the declared table too. To keep a development run apart, write the names in `binding.location` as `{{ env.NAME }}` placeholders, generate the project again, and set the variables for that run.
- A name written as `{{ env.NAME }}` is filled in only when dbt runs. When a part of the relation is then not written with upper-case letters, digits, `_` and `$`, starting with a letter or `_`, the run stops before the model builds: as dbt parses the project for the schema, and through a pre-hook (`macros/fluid_check_declared_relation.sql`) for the database and the table. The message names the part, not its value.
- A known issue: a database name that dbt fills in as another object unquoted is stopped by the pre-hook, after dbt has created the run's schemas, so an empty schema can be left in the database Snowflake reads that name as. No rows are written.

**Generating the project refuses a governed table it cannot address.** For a table the module puts grants, masking policies or row filters on, and that the build writes, generating the dbt project refuses:

- a database, schema or table name that is a different object quoted and unquoted. Write it with upper-case letters, digits, `_` and `$`, starting with a letter or `_`;
- a table that no generated model is built for. Where forge writes the `schema.yml`, a model must be named after the expose id (embedded SQL is written to a model named after the build's id, a multi-stage build's to its stages, so the last stage's output takes the expose id). In a dimensional or Data Vault layout a model must be named after the declared table;
- a name dbt cannot be given, such as a `{{ env.NAME }}` placeholder for a variable whose name reads as a credential's.

A table without grants or policies keeps dbt's own names in these cases. `fluid plan --tofu` and `fluid apply` show a note for each name the first rule refuses, since a project generated before builds another table.

#### A model without SQL

*(since 0.56.0, [forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))* `fluid generate transformation` writes a placeholder for a table the contract has no SQL for. Before, dbt replaced a table that existed with rows of NULLs or with none. In a project generated with 0.56.0, the placeholder stops when its table holds a row or is no table:

```text
<relation> exists already and holds rows. This model is a placeholder: dbt would replace them. Write the model's SQL and delete the line with fluid_placeholder, or give the expose a schema of its own in binding.location and generate the project again.
```

It also asks Snowflake for its own row count, but that is no proof that a table is empty: run dbt as a role that sees the rows. The command names the models that have no SQL yet.

::: warning A project generated by an earlier release has no such check
Do not run dbt in it while a model has no SQL of its own (a line with `TODO`, `cast(null as ...)` for each column, or only `select 1`). Generate it again into an empty folder, or write the SQL first. If dbt already replaced a table, get it back before you run anything else. Snowflake keeps a replaced table in Time Travel, for 1 day unless you set another time: `SHOW TABLES HISTORY`, then `ALTER TABLE books RENAME TO books_new`, then `UNDROP TABLE books`. If the table you get back is a placeholder too, give it another name and repeat the `UNDROP`.
:::

#### A table that another build writes

*(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552), [forge-cli #1610](https://github.com/Agenticstiger/forge-cli/pull/1610))* A dbt build with `outputs` gets models only for what it writes, and a model is no longer given the name of a table that only another build writes. `fluid generate transformation` names the tables a model would still replace (another build writes it, two builds write it, or the model's own SQL reads it), and `fluid validate` gives the same as a note when the SQL stands in the contract. Nothing is refused for these, unless the table has grants or policies (see [below](#dbt-declared-table-0-56-0)):

```text
exposes[loans]: the dbt build 'model_loans' and the build 'fill_loans' write the same table, SHELF.LENDING.LOANS. dbt replaces it with its own rows at every full build.
```

Generation deletes no file. A model file an earlier release wrote for another build's table stays, and dbt builds it: delete it, as the command says.

<a id="dbt-declared-table-0-56-0"></a>

#### Grants and policies stay on the declared table

*(since 0.56.0)* A generated model takes the `database`, `schema` and `table` of `binding.location` in more cases: also when the build's `outputs` are empty or name the table instead of the `exposeId`, and, with several dbt builds that share one `repository` and are generated into its folder, for the models of all of them, unless one uses a modelling technique.

`fluid generate transformation` stops before it writes the files of a build when a model of a table with grants or policies would lose those names or not get them: a model the build writes for a table that, by the contract, it does not write; a model of another build in the folder whose names cannot be written again; a model that had the names and that no build writes any more; or a model file whose name differs from the model's only in upper and lower case. The message says what to do. For a model it cannot match with a build it prints a warning.

`fluid apply` stops before a dbt build, in a project that `fluid generate` wrote, when dbt would put the rows of such a table into another table, or a view or dynamic table in its place. Where the files do not show that the model has the declared names, it asks dbt with `dbt ls`, which opens no connection; the message names both tables. When dbt gives no answer the build stops too. `FLUID_DBT_PROBE_SECONDS` above 300 gives dbt more time. A dry run starts no dbt and only warns. A name written as `{{ env.NAME }}` is compared by its value where `fluid apply` runs, so an `--env` overlay that names another database stops too. Whether it is a Snowflake run is read from the dbt profile it uses, not from the build's `engine`. It checks the tables a build names in `outputs`, or, for a build whose `outputs` name no expose, all that no other build names or writes. For a filled-in model of any other table that no build names it only warns: name the expose in the `outputs` of the build that writes it.

::: warning The first apply after the upgrade can stop a dbt build that ran before
A scheduled run too, most likely in a project generated before 0.54.0. Generate the project again also without a stop when a build's `outputs` are empty or name no `exposeId`, or when several dbt builds use one folder. Do it right after the upgrade, before the next scheduled run. Way on:

1. Keep your own SQL. `--overwrite` replaces the model files.
2. Run `fluid generate transformation --overwrite`. With several builds in one folder, or with a `repository` each, generate every one of them: the command generates the first build of the contract, `--build-index` names another (the first is 0).
3. Put your SQL back and run the build.
4. Look for a table with the name of the model, or of the declared table, in the database of the dbt profile, in its schema and in `<that schema>_<declared schema>`, and drop it. An earlier build may have written it there.

When the command stops for a model of another build, give each of the two builds a folder of its own (`builds[].repository`, or `-o`), take the model file out of the first one, generate both again and put the SQL into the new model. With several builds and one forged model (`*.model.json`), use one build when one of its tables has grants or policies.
:::

With two builds with a `repository` each, generated into one folder with `-o` before the upgrade, `fluid` does not stop the run of the build that does not own the protected table, so the rows can land in another table. A new folder of that kind is refused at `generate`. Give each build a folder of its own.

### Taking over an existing object

*(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* `fluid apply` and `fluid plan --tofu` take over an object that already exists, and that the OpenTofu state does not hold, only when it is marked for the product. The mark is the first line of the object's comment:

```text
FLUID product: library.loans
```

forge writes it on every database, schema, table, Iceberg table, task and row access policy it creates, with the contract's `id`. A database and a schema get it when forge creates them and keep their comment after that, so one that exists is never changed. A table holds it ahead of its description. A table made before the mark is recognised by the contract its comment records. A contract over 50 KB is not recorded, so a table made from one needs the statement or `--adopt-tables`.

| The object | What `fluid apply` does |
| --- | --- |
| Its comment names this product | Takes it over. No flag |
| It has no mark, or its mark names another product | Refuses before anything is applied, unless the run passes `--adopt-tables` |
| It does not exist | Creates it |

A task or a row access policy is taken over only in a database and a schema the product creates, and the [`PUBLIC`](#schema-public) of such a database counts. In one the product only references, the apply stops on it instead.

The refusal names each object, says which product its comment names when that is another one, and prints a statement that marks it:

```text
2 object(s) the contract names already exist, and this OpenTofu state does not manage them: "SHELF_DB"."LENDING"."LOANS", "SHELF_DB"."LENDING"."ROLLUP_LOANS". forge could not find this product's marker in the comment of any of them, and takes over an existing object only when asked
```

```sql
ALTER TABLE "SHELF_DB"."LENDING"."LOANS" SET COMMENT = 'FLUID product: library.loans';
ALTER TASK "SHELF_DB"."LENDING"."ROLLUP_LOANS" SET COMMENT = 'FLUID product: library.loans';
```

The ways on:

- **Mark it**, when it is this product's: run the statement once, as a role that owns the object or may change its comment (Snowflake lists ownership, `MODIFY` and `APPLY COMMENT`). The statement replaces the object's comment.
- **Take it over** with `--adopt-tables`, on `fluid apply`, `fluid plan --tofu` or `fluid ship`. An object is adopted only when the plan imports it without replacing it. Nothing of it is compared with the contract first, and the apply then changes it to the contract. The run prints what changes in place, and names the other product when the comment names one. A database or a schema taken over keeps its comment, and a tag the contract declares in it goes with it.
- **Keep the state**, or point `--state-backend` at the one that manages the object.
- **Give the contract's object another name**, when the object is another product's.
- **Declare the database or the schema as referenced**, when the product writes into one it does not own: set `packaging.containers.database` or `packaging.containers.schema` to `shared`, with `packaging.pool`. forge then neither creates it nor takes it over. Give `database`, `schema` and `warehouse` an entry each, because one without an entry is isolated unless `packaging.mode` is `shared`.
- **Leave it out**, by removing it from the contract's `exposes`.

**Upgrading.** The next `fluid apply` that has state writes the mark on each table, task and row access policy it manages, as an update of the comment in place: nothing is created again, and a task keeps the run state the contract declares. The comment of a database or a schema that exists is not changed. A run that keeps no state (a fresh workspace each time) therefore stops on a database or a schema that an earlier release made, and on a task or a row access policy without the mark, naming each with the statement that marks it. Run the statements once. `--adopt-tables` does not mark a database or a schema, so a run that keeps no state would need the flag every time. An object made by hand, by another tool or by the earlier Snowflake provider carries no mark either. Taking ownership of a container with `--adopt-shared-container` now also needs `--adopt-tables`.

**Limits of the mark.**

- It is a comment line. It tells products apart and does not prove who wrote it: a role that can create or comment on an object can write it.
- A tag is adopted when the database and the schema around it are this product's. It is not reviewed itself.
- A build that creates a table again drops its comment, and the mark with it. A run that keeps no state then needs the statement or `--adopt-tables` until an apply that has the state writes the mark again.
- Changing the contract's `id` makes the objects marked with the old one another product's.
- If another role clears the comment of a database or a schema forge made, an apply does not restore it.
- For an Iceberg table, reading the mark back on import has not been checked: if it is not read, the table needs the statement or the flag.

### When an object already exists

*(since 0.54.0, [forge-cli #1452](https://github.com/Agenticstiger/forge-cli/pull/1452))* An apply that stops at `tofu apply` with Snowflake's `002002 (42710): ... already exists` on an object of a type listed below now carries a suggestion that names the object, says why forge does not adopt its type and gives the way on. The suggestion comes ahead of the `tofu state list` one (see [A failed OpenTofu apply](../cli/apply.md#a-failed-opentofu-apply)), and forge changes nothing itself. Through 0.53.0 the failure carried the provider's text and no such suggestion.

For a stream, the suggestion reads:

```text
💡 Suggestions:
  • The stream SHELF_DB.LENDING.LOANS_EVENTS already exists, and forge does not adopt a stream: the provider re-creates a stream after an import, which drops the changes it has not delivered yet. To go on, once its changes are consumed, drop or rename the object in Snowflake, then run 'fluid apply' again; or, where the contract can declare it as referenced, leave it to whoever owns it. Forge changes nothing itself.
```

The suggestion is produced for these types of resource, named in the failure's `resource:` line:

| Object (provider resource) | Why forge does not adopt it | The way on |
| --- | --- | --- |
| Stream (`snowflake_stream_on_table`) | The provider re-creates a stream after an import, which drops the changes it has not delivered yet. | Once its changes are consumed, drop or rename it in Snowflake, then run `fluid apply` again. |
| Masking policy (`snowflake_masking_policy`) | The provider replaces a masking policy after an import. | Unset it from the columns that use it (`ALTER TABLE ... MODIFY COLUMN ... UNSET MASKING POLICY`), since a policy that is still attached to a column cannot be dropped, then drop or rename it and run `fluid apply` again. Those columns are unmasked until that apply. |
| Procedure (`snowflake_procedure_sql`), function (`snowflake_function_sql`) | The provider imports it by an id that carries its argument signature, and Snowflake does not return every attribute, so most of its settings would force a re-create after an import. | Drop or rename it in Snowflake, then run `fluid apply` again. |
| External volume (`snowflake_external_volume`), catalog integration (`snowflake_catalog_integration_aws_glue`) | It is an account level object, and what the plan does after an import of one has not been checked. | Drop or rename it in Snowflake, then run `fluid apply` again. |
| Warehouse (`snowflake_warehouse`) | Adopting a warehouse is not supported yet. | Once nothing uses it, drop or rename it in Snowflake, then run `fluid apply` again. |
| Column masking policy application (`snowflake_table_column_masking_policy_application`) | The provider has no import for it. | Unset the masking policy from the column (`ALTER TABLE ... MODIFY COLUMN ... UNSET MASKING POLICY`), then run `fluid apply` again. |

For every type but the procedure, the function and the column masking policy application, the suggestion adds that, where the contract can declare the object as referenced, you can leave it to whoever owns it.

- **An object the applying role cannot see has a suggestion of its own.** *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458), [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472))* Snowflake's `003041`, "already exists, but current role has no privileges on it", comes when another role or a build made the object and the applying role neither owns it nor inherits its owner. For a resource the module manages, the suggestion names the object as Snowflake's message does, asks you first whose it is, and says that the whole module stops on that object until then:

  ```text
  💡 Suggestions:
    • The table BOOK_LOANS already exists, and the role fluid apply runs as cannot see it: a build, or someone, made it as another role. First make sure it is this product's: if it is another product's, give the contract's table another name. If it is this product's, grant that role to the role fluid apply runs as, then run fluid apply again. To find that role, run SHOW TABLES as a role that can see the table and read its owner column. Until then the whole module stops on it, not only this table.
  ```

  The sentence on finding the owner comes for a table only, and the suggestion never names the owner, because Snowflake's error does not. A view or a schema is named the same way (`The view LOANS_V`, `The schema CIRC`), and any other kind of object reads `The object`. A failure that names no resource, as a delete's does not, gets none. See [The role that runs the apply](#the-role-that-runs-the-apply).
- **A policy that a table or a view uses cannot be replaced.** *(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))* The plan replaces a row access policy that exists with another signature than the contract declares, and Snowflake refuses to drop or replace a policy that a table or a view still uses: `003531`. The refusal comes with the drop that starts the replace, whose diagnostic names no resource, so the suggestion reads the policy's name from Snowflake's message. It says that the policy cannot be dropped or replaced because a table or a view uses it, and that forge changes nothing itself. If the contract declares the policy with another signature than the one that exists, it says to declare the existing signature, and it says to check first that the contract declares what uses the policy. It begins `The row access policy <name>` when the diagnostic names the policy's resource, and `The policy <name>` when it does not. The policy and the table's use of it stay as they were: a live run checked both after the failure. Another error on a row access policy gets no suggestion, except `003041`, which has its own (see above), and neither does `003531` on a resource of another type.
- **A failure that no suggestion knows gets none.** That covers a type that is not in the table, an error other than the ones named on this page, and a diagnostic that names no resource. The failure then carries the provider's text, as before. *(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))* The one diagnostic with no resource that gets a suggestion is `003531`, which is read by its message.
- **Each failed object gets its own suggestion.** *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* When `tofu apply` fails on several objects, each is read on its own: the suggestion comes from the first entry that knows its error and names its object, the suggestions follow the order of the errors, and an exact duplicate is given once. An error that none knows gets none and takes nothing from the others. What the failure shows is unchanged: the first error, with its detail cut at 800 characters, and `more_errors` counting the others. An apply where many tables fail prints one suggestion for each, with no cap. The other suggestions of the chain are on their own pages: a Time Travel retention that Snowflake refused (see [Transient tables](#transient-tables)) and a data metric function step that failed (see [When a step fails](#when-a-step-fails)).
- **A name that does not print is made visible.** The object's name comes from the provider's text, so a character such as a right-to-left override is written out (`\u202e`) in the suggestion, and a line break stays one with the next line indented, so the name cannot pose as the next line of the message. When the provider's text does not name the object, the suggestion names the resource address instead.

The suggestion was checked live against a Snowflake test account for a warehouse, a stream, a masking policy, a procedure and a function: for each, a re-apply from lost state failed and its suggestions named the object. The other types in the table are covered by offline tests of the text only. *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* The errors behind the retention and ownership suggestions were measured on a Snowflake Enterprise Edition test account (`001008` on a transient table, `003041` on a table that another role owned), and the text of those suggestions is covered by offline tests only.

### A task or a row access policy that already exists

*(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))* An apply that lost its state, or a product whose objects were made by hand or by an earlier release, stopped at `tofu apply` with Snowflake's "already exists" for a task or a row access policy that the module creates. Before it plans, `fluid apply` now imports each task and each row access policy that exists, in a database and a schema the product creates, and leaves one that does not exist for the apply to create, so a first apply is unchanged. *(since 0.54.0, [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* One whose comment names this product is taken over, and any other is refused unless the run passes `--adopt-tables` (see [Taking over an existing object](#taking-over-an-existing-object)). That holds also when the database and the schema around it are already in the state. `fluid plan --tofu` lists each import in the plan (see [Snowflake: what the plan reads from the account](../cli/plan.md#snowflake-what-the-plan-reads-from-the-account)). `fluid apply` prints one line that counts everything it imported, of any type:

```text
  brownfield:  adopted 2 pre-existing resource(s) into state
```

`fluid plan --tofu` prints the same line, then says that it released the imported resources and that the saved plan adopts them.

| Object (provider resource) | Declared by | Import id |
| --- | --- | --- |
| Task (`snowflake_task`) | An entry of `orchestration.tasks` that has a `name` and `sql` (see [Tasks from `orchestration.tasks`](#tasks-from-orchestration-tasks)) | `"SHELF_DB"."LENDING"."REFRESH_LOAN_COUNTS"` |
| Row access policy (`snowflake_row_access_policy`) | `policy.authz.rowFilters`, which makes one policy for each table, named `FLUID_RF_<TABLE>_<hash>`. A policy of the top-level `security.policies` block is read the same way, but `fluid apply` stops on that block | `"SHELF_DB"."LENDING"."FLUID_RF_LOANS_E3C62804"` |

The import id is the quoted database, schema and name. A row access policy sits in the database and schema of its table. A task sits in the database and schema of the run's Snowflake settings (for example `SNOWFLAKE_DATABASE` and `SNOWFLAKE_SCHEMA`), not in an expose's, so it is imported when those settings name the database and the schema that the module creates for an expose. The names are compared as written: with `SNOWFLAKE_SCHEMA=lending` and an expose in `LENDING`, the task is not imported.

- **A task takes the run state the contract declares.** It is started unless its entry sets `enabled: false`. After the import, the plan therefore starts a task that is suspended, and suspends a task that is running when the contract disables it.
- **An imported object is updated in place.** An imported object whose attributes differ from the contract's is updated in place, and you review that like any plan. An object that this module made comes back as no change once it carries the mark. A live run against a Snowflake test account imported a row access policy after a lost state, and a task through the module's import block: each kept its `created_on`, and the plan after the import showed no change.
- **A row access policy with another signature is not replaced while it is used.** A policy that exists with another signature than the contract declares is replaced by the plan, and Snowflake refuses to replace one that a table or a view uses. The apply then fails, and the policy and its use stay as they were, as a live run showed. The failure carries a suggestion (see [When an object already exists](#when-an-object-already-exists)).

A warehouse, a stream, a masking policy, a procedure, a function, an external volume and an AWS Glue catalog integration are not adopted. The table in [When an object already exists](#when-an-object-already-exists) gives the reason for each.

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

*(since 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* `fluid generate iac` and `fluid apply` check the policy too. Name the same region, the account's, on every Snowflake expose. Naming it turns on the module's [check of the account](#the-region-is-checked-against-the-account). For a Glue catalog, write the cloud's spelling (`eu-central-1`). The check does not cover where a bucket or an external volume is.

#### The region is checked against the account

*(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* When the contract names objects that already exist, this check and the [account check](#the-binding-s-account) run before any of them is imported, so a session in the wrong region is reported as that, and not as a refusal to take over an object.

*(since 0.52.0, [forge-cli #1400](https://github.com/Agenticstiger/forge-cli/pull/1400))* `binding.location.region` names the region the account is in, and the sovereignty policy is evaluated on it. Through 0.51.x nothing compared it with the account `fluid apply` signed in to, so a contract that declared an EU region applied to an account in any region. The module now reads the account's region (`CURRENT_REGION()`, through the provider's `snowflake_current_account` data source, which the module enables itself), and the plan stops before any change when the account is in another region, with one line that names both:

```text
the contract declares binding.location.region eu-west-1, but the Snowflake account is in AWS_EU_CENTRAL_2 (eu-central-2). Nothing was applied.
```

The check runs at plan time, so `fluid apply`, `fluid apply --dry-run` and a module from `fluid generate iac` that you run with `tofu` all stop there, whatever the exposes are (a table, a view or an Iceberg table). It reads the region with `SELECT` statements and needs no account-level privilege. `fluid verify` reports a `region` dimension for the same comparison: a mismatch is a `CRITICAL` mismatch, and a region it cannot read or compare is an error, never a silent skip.

The region may be written as Snowflake's region id (`AWS_EU_CENTRAL_1`, in any case, with or without its region group) or as the cloud's code (`eu-central-1`, `westeurope`). An account outside the `PUBLIC` region group reports `<region group>.<region>`, and the comparison uses the part after the last dot. A qualified deployment of the declared region passes (`us-gov-west-1` accepts `AWS_US_GOV_WEST_1_FHPLUS`); write the qualifier to require it.

*(since 0.53.0, [forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415))* A region may come from the environment (`{{ env.NAME }}`), so the module's check and the message the plan prints when the account is in another region show a region only when the region tables know it, and then in its canonical spelling: a Snowflake region id in upper case without its region group (`AWS_EU_CENTRAL_1`), with a qualifier only as Snowflake writes one (`_FHPLUS`), or the cloud's code as written (`eu-central-1`). Any other region is named as a region the region tables do not know in the module's check and in the plan's message, and by its field, `exposes[<id>].binding.location.region`, in the plan's note and in a refusal. `fluid validate` shows a value that is no region name as written. The module compares such a region with the account's by the SHA-256 digests of its region ids, so the check, and what `tofu` prints when it fails, hold none of its text, and the verdict is the one a known region gets. `fluid verify` shows the region as the contract writes it, and a value filled in from the environment only as a region the tables know.

::: warning Upgrading to 0.52.0: a region that does not match the account now stops the plan
A Snowflake contract with `binding.location.region` now needs an account in that region. `fluid apply`, `fluid apply --dry-run` and a `fluid generate iac` module run with `tofu` stop at the plan, before any change, when the account is in another region. Set the region to the account's region (`SELECT CURRENT_REGION()` shows it), remove it, or point `SNOWFLAKE_ACCOUNT` at an account in that region.
:::

`fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` refuse these values, which applied before without being checked:

- a multi-region or dual-region (`EU`, `US`, `ASIA`, `EUR4`, `NAM4`): no account is in one. Write the account's own region; a sovereignty policy that requires the EU jurisdiction is still met by any region in the EU
- a Snowflake region id written with `-` for `_` (`AWS-EU-CENTRAL-1`): write `AWS_EU_CENTRAL_1`, or the cloud's code `eu-central-1`
- text with a dot that is not a region group before a region id (`PUBLIC.eu-central-1`, `eu.central`, `AWS_EU_CENTRAL_1.`): write `PUBLIC.AWS_EU_CENTRAL_1`, `AWS_EU_CENTRAL_1` or `eu-central-1`
- anything else that is neither a region id nor a cloud code, and a value that is not text
- two Snowflake exposes that declare different regions, since one account is in one region

*(since 0.53.0, [forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415))* A region that the AWS, Azure and GCP region tables do not know is a note at the plan, and the plan still compares it with the account's. `fluid apply` and its dry run print the note on a line that starts `note:`. It names the field, never the region, since the region may come from the environment:

```text
  note: exposes[loans].binding.location.region names a region the AWS, Azure and GCP region tables do not know (its text is not shown here, since it may come from the environment), so no jurisdiction is read from it. The plan still stops unless the Snowflake account's region (SELECT CURRENT_REGION()) is this one.
```

`fluid validate` no longer warns about such a region, so `fluid validate --strict` and `fluid ship`, which validates strictly, pass on it again. A sovereignty policy that requires a jurisdiction still refuses a region it cannot place, as before. Through 0.52.x such a region was a `fluid validate` warning that `--strict` turned into a failure, and the way round it was to leave out `--strict` for `fluid validate`, pass `--no-strict` to `fluid ship`, or leave the region out: none of that is needed now. A blank region declares none, as before, and spaces around a region are dropped by the check and by the sovereignty policy alike.

*(since 0.53.0, [forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415))* A region written as `{{ env.NAME }}` whose variable name reads as a secret's (`{{ env.SHELF_TOKEN }}`) is refused by `fluid validate` and by the emitter, by its placeholder. Such a variable is never filled in, so the region could never be compared. Through 0.52.x `fluid validate` passed it, and `fluid apply` and `fluid generate iac` refused it with a message that said the region was still `{{ env.NAME }}` when the module was written. Write the region, or name a variable outside the credential words.

Sovereignty findings name a Snowflake region as the contract writes it, with the code it is checked as: a finding for `AWS_EU_CENTRAL_1` reads `'AWS_EU_CENTRAL_1' (eu-central-1)`. A denied region with no `allowedRegions` is told to use a region the policy does not deny, where it used to be told to use "one of the allowed regions: none specified". `mexicocentral` (Azure, Mexico Central) resolves to the `MX` jurisdiction.

*(since 0.53.0, [forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415))* The region tables know the Azure regions below. A sovereignty policy places them in their jurisdiction, for a Snowflake binding (`AZURE_USGOVVIRGINIA` and the like) and for an Azure binding. Before, each read as a region the tables do not know.

| Region | Jurisdiction |
| --- | --- |
| `usgovvirginia`, `usgovarizona` | `US-GOV`, as the AWS GovCloud regions |
| `qatarcentral` | `QA` |
| `italynorth`, `polandcentral`, `spaincentral` | `EU` |

::: warning Upgrading to 0.53.0: two Azure government regions are not in the `US` jurisdiction
A contract whose `sovereignty.jurisdiction` is `US` and whose Snowflake or Azure binding is in `usgovvirginia` or `usgovarizona` (`AZURE_USGOVVIRGINIA`, `AZURE_USGOVARIZONA`) now fails the jurisdiction check, or warns under `enforcementMode: advisory`, as one in an AWS GovCloud region does. Those regions are in the `US-GOV` jurisdiction, and naming them in `sovereignty.allowedRegions` no longer turns the finding into a warning. Through 0.52.x the region read as unknown: with it named in `allowedRegions` the check only warned, and without it the check already failed. With `AZURE_USGOVVIRGINIA` it now says:

```text
 1. ❌ [loans] Region 'AZURE_USGOVVIRGINIA' (usgovvirginia, jurisdiction: US-GOV) does not match required jurisdiction: US
   💡 Consider using regions in US jurisdiction
```

Move the binding to a region in the jurisdiction the contract requires, or change the jurisdiction it requires.
:::

### The binding's account

*(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* `binding.location.account` (or `binding.properties.account`) names the account a binding's objects live in. Through 0.55.0 the module apply did not read it (`fluid verify`, `fluid test` and an embedded SQL build sign in to it), so a contract that named one account could have its objects applied to another. `fluid apply` now checks it against the account the settings name, and stops before anything is imported or created when they differ. `fluid plan --tofu`, `fluid apply --dry-run` and an apply of a saved plan check it too. A saved plan is checked against the settings of the apply, which may not be those of the plan.

How the account is compared depends on how the contract writes it:

| The contract writes | Compared |
| --- | --- |
| an organization and account name, `cityorg-library` | before `tofu` starts, with the organization and account name of the settings: `SNOWFLAKE_ORGANIZATION_NAME` and `SNOWFLAKE_ACCOUNT_NAME`, or `SNOWFLAKE_ACCOUNT` written `<organization>-<account>`, else those of the profile the provider reads |
| a locator: `xy12345`, `xy12345.eu-central-1` or `xy12345.us-east-2.aws` | in the plan, with the account the session is connected to (`CURRENT_ACCOUNT()`, and its region and cloud when the locator names them) |

A module from `fluid generate iac` that you run with `tofu` checks a locator, and does not check an organization and account name.

*(since 0.56.0, [forge-cli #1608](https://github.com/Agenticstiger/forge-cli/pull/1608))* `fluid diff` and `fluid verify --state-drift` compare an organization and account name with the settings too, before they read the apply's state. With another name they say that the state was not compared, and `fluid diff --exit-on-drift` exits `2`. A name that cannot be compared is noted, and the state is read.

The profile is `SNOWFLAKE_CONFIG_PATH`, else `~/.snowflake/config`, in the section `SNOWFLAKE_PROFILE`, else `default`, with the keys `organization_name` and `account_name`. The file must be readable by you only. A variable in the environment wins over the profile, field by field.

A name that differs stops the run before `tofu` starts:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: snowflake-account
  error: exposes[loans].binding.location.account names a different account from the one the Snowflake settings (SNOWFLAKE_ACCOUNT, SNOWFLAKE_ORGANIZATION_NAME and SNOWFLAKE_ACCOUNT_NAME) name. Nothing was applied.
```

A locator that differs stops the plan:

```text
❌ opentofu_plan_failed  [ERR_OPENTOFU_PLAN_FAILED]
  kind: snowflake-account
  error: the contract declares a binding.location.account, but the Snowflake session is connected to a different account. Nothing was applied.
```

Neither message shows an account: the declared one is at that field of the contract. Point the settings at it, or correct the contract.

When the settings and the profile give no readable organization and account name, one line says so and the run goes on:

```text
  Note: exposes[loans].binding.location.account names an account that was not checked against the account the provider is given: the provider is given no organization and account name: set SNOWFLAKE_ORGANIZATION_NAME and SNOWFLAKE_ACCOUNT_NAME, or keep them in a profile only you can read.
```

The line is printed once in a run. The apply after a build leaves it out, and still refuses a name that differs.

#### Which spellings are one account

- Case does not matter.
- In an organization and account name, the organization holds letters and digits, and the account name letters, digits and `_`. In the account name `_` and `-` are one, since Snowflake writes the URL form with `-`.
- A host, an `https://` URL, an `app-` prefix and a `.privatelink` suffix in the contract name the same account as the bare identifier. A cloud or region written after an organization and account name is not read. The China domain is refused.
- A locator is letters and digits. A cloud segment selects the cloud of its region (`west-europe.azure` is `AZURE_WESTEUROPE`, `us-central1.gcp` is `GCP_US_CENTRAL1`), and a region with no cloud segment is an AWS region. A locator with no region is compared by the locator alone.

`fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` refuse, as `snowflake-account`:

- an account that is no identifier, such as a locator with `_` or a cloud with no region;
- two different organization and account names, or two different locators (or one locator in two regions), since one product applies to one account. A name on one expose and a locator on another pass, and each is compared as above.

An account written `{{ env.NAME }}` is judged once it is filled in, by `fluid plan`, `fluid generate iac` and `fluid apply`; `fluid validate` passes it. A variable whose name reads as a secret's is refused too: by `fluid validate` as `snowflake-account`, by the other three as a credential variable in a name or a location.

The `location.account` of a Glue or REST Iceberg binding is the AWS account id, and is not read as a Snowflake account.

::: warning Upgrading: a contract that names another account now stops
From 0.56.0, a `binding.location.account` that names another account than the one the settings name stops the run. The provider reads an `app-` prefix in `SNOWFLAKE_ACCOUNT` as the organization name, so there it is another account than the same name without it: remove the prefix.
:::

Known limits:

- `fluid apply` and `fluid plan --tofu` can move forge's own state to its new location before a locator or region check stops the run. The old copy stays, and nothing changes in Snowflake.
- A module run by hand with `tofu plan` prints tofu's own diagnostic when the check fails, with the account the session is in.
- The target line of `fluid plan --tofu` and forge's INFO log show the account the settings name. Other `tofu` failures still print tofu's own output, which can name the account's host.

### Column restrictions, masking and row filters

*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid apply` writes the contract's access intent to Snowflake as resources the provider owns, so a later apply finds nothing to do and removes what the contract no longer declares:

- `policy.authz.columnRestrictions` becomes one masking policy per restricted column. `access: deny` shows the column as `NULL` to the named roles. `access: mask` (contract `0.7.6`) shows the value masked by the rule `last_four`, `first_four` or `nullify`; the first two need a string column, and a column of another type takes `nullify`.
- `policy.authz.rowFilters` becomes one row access policy per table, attached to the table. A role that no filter names reads every row, and a role in several filtered principals reads the union of their rows.
- The policies are named `FLUID_MASK_<TABLE>_<COLUMN>_<hash>` and `FLUID_RF_<TABLE>_<hash>`.
- A masking policy or row access policy that leaves the contract is dropped on the next apply, and the data-loss gate does not stop it, since neither holds rows. *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* That apply stops first unless it is given `--allow-policy-removal`, and so does one that would take a policy set outside forge off a table (see [Snowflake policy removal gate](../cli/apply.md#snowflake-policy-removal-gate)). A masking policy or a tag set outside the contract on a forge table is left as it is by an apply that does not replace the table.

A principal becomes a Snowflake role through `binding.principals`, for example `group:analysts: ANALYST`. A binding with no `binding.principals` takes a principal written `role:<NAME>` as that role. A principal that the binding does not map to a role is refused with its fix; map it to `[]` for no role. A contract older than `0.7.6` has no `binding.principals`, so write each principal as `role:<NAME>`, or move the contract to `0.7.6`. Do not write `role:` into a contract that also binds to GCP or AWS, since those providers refuse a `role:` principal; move such a contract to `0.7.6` and map its principals per cloud.

A restriction covers the roles it names and no others, so the role that owns the table and the build that writes it keep reading what they wrote, as long as neither holds a covered role. Membership is `IS_ROLE_IN_SESSION`: a role that holds a covered role through the role hierarchy, such as `SYSADMIN` when the covered role is granted to it, and is active in the session is covered too. A build that runs as such a role reads and writes the masked or filtered values. Before the first apply of a contract that already declares restrictions or filters, exempt the build role, or run builds as a role the policy allows. *(since 0.53.0, [forge-cli #1413](https://github.com/Agenticstiger/forge-cli/pull/1413))* `fluid apply` now checks this before a build runs: see [A build that runs as a covered role](#a-build-that-runs-as-a-covered-role).

Refused with the fix named: `access: allow` (a masking policy names the roles it covers, so a role it does not know would read the column; use `deny` or `mask`), a row filter that reads a column a restriction masks (Snowflake rejects that combination), a mask or filter on a view or an Iceberg table, and two exposes that write one table when either declares grants, restrictions or filters, since each would replace the other's policies. Masking by tag is not set by this release. *(since 0.54.0, [forge-cli #1425](https://github.com/Agenticstiger/forge-cli/pull/1425))* A restriction can select its columns by tag: see [Columns selected by tag](#columns-selected-by-tag).

Through 0.51.x two fields validated on a Snowflake expose and produced nothing on Snowflake: `policy.privacy.rowLevelPolicy`, which 0.52.0 refuses (see [Declarations Snowflake refuses](#declarations-snowflake-refuses)), and `sensitivity` on a column, which 0.52.0 sets as a column tag (see [Column tags](#column-tags)). Neither ever produced a masking policy, a row access policy or a grant, and a column tag is a label that protects nothing by itself. Do not rely on a column's `sensitivity` to protect it; declare `policy.authz.columnRestrictions` and `policy.authz.rowFilters` instead. `fluid verify` reads those two back and fails a column that carries no masking policy and a table with no row access policy: see [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags). On GCP, `columnRestrictions` becomes [policy tags](./gcp.md#column-restrictions-policy-tags); masking at landing is applied by the DuckDB acquisition runner when it writes a local file, an S3 object or a BigQuery load file.

*(since 0.51.0)* `fluid validate`, `fluid plan` and `fluid apply` refuse a Snowflake expose that declares `policy.privacy.masking`, since nothing applies it on Snowflake (from 0.47.0 to 0.50.x it was a note). Declare `policy.authz.columnRestrictions` with `access: mask` instead (fluidVersion 0.7.6); each becomes a Snowflake masking policy on the column. Or remove `policy.privacy.masking` and treat the columns in the build that writes the table.

*(since 0.52.0, [forge-cli #1406](https://github.com/Agenticstiger/forge-cli/pull/1406))* A row filter over two or more columns tests each condition against its own column. A row filter becomes one row access policy whose arguments are numbered by position, and the table's `row_access_policy.on` is a set whose order the provider chooses. Through 0.51.x the module numbered the arguments in another order than the one in which the provider lists the columns, so a condition could be tested against the other column: the filter could show rows it should hide and hide rows it should show when the two columns shared a type, and the apply failed with a type error when they did not. The module now numbers the arguments in the provider's order. A filter over one column, and masking policies, are not affected.

- **After the upgrade.** A filter whose columns were bound the wrong way round has its policy replaced once at the next apply: the new policy is created before the old one is dropped, and the table moves from one to the other in a single `ALTER TABLE` statement, so it is never without a policy. From then on the filter reads the right columns, so the rows it shows can change. Check such a filter after the upgrade.
- **A 64-bit OpenTofu.** The provider lists the columns in an order that holds for 64-bit builds only. A row filter over two or more columns is refused, before `tofu init`, when `tofu` is built for a 32-bit platform (`386`, `arm`, `mips` or `mipsle`). Run a 64-bit OpenTofu. When the platform of `tofu` cannot be read, the machine forge runs on decides: a known 64-bit machine is let through, any other is refused. A module that you apply by hand, without forge, is not checked.

#### Columns selected by tag

*(since 0.54.0, [forge-cli #1425](https://github.com/Agenticstiger/forge-cli/pull/1425))* An entry of `policy.authz.columnRestrictions` may write `tag` instead of `columns`. In a `0.7.7` contract, each entry names `columns` or `tag`, exactly one; the schema refuses both and neither. A contract that uses `tag` needs `0.54.0` and `fluidVersion: "0.7.7"`. It covers every column of the expose's schema whose `tags` hold that word, in schema order, with the same `principal`, `access` and `mask` as a list. The columns are selected when the contract is compiled, so `fluid apply` writes the policies for exactly those columns and `fluid verify` checks the same ones. A column tagged later is covered at the next `fluid apply`. Each selected column gets its own masking policy. No policy is attached to the Snowflake tag, which every expose of the product shares, so the selector covers this expose's columns and nothing else.

```yaml
fluidVersion: "0.7.7"
# ... one expose of the contract:
binding:
  platform: snowflake
  principals:
    group:analysts: ANALYST
policy:
  authz:
    columnRestrictions:
      - principal: group:analysts
        access: deny
        tag: pii
contract:
  schema:
    - { name: MEMBER_ID, type: integer }
    - { name: EMAIL, type: string, tags: [pii] }
    - { name: PHONE, type: string, tags: [pii, contact] }
```

This contract gets a masking policy for `EMAIL` and one for `PHONE`, and none for `MEMBER_ID`.

`tag` is a new field of `columnRestrictions` in the `0.7.7` schema. An earlier forge release refuses the unknown key.

**A restriction whose columns cannot be told is refused.** `fluid validate` names what to change, and `fluid plan` and `fluid apply` stop too:

- both `columns` and `tag`, or neither;
- a tag that is not a column tag word (lower-case letters, digits and inner hyphens), or a tag no column of the expose carries;
- a tag that only a nested field carries, since a restriction covers whole top-level columns;
- while a tag selects, a column whose `tags` are not a list of tag words.

```text
 1. exposes[members]: exposes[members].policy.authz.columnRestrictions[0] selects the columns tagged 'secret', and no column of the expose's schema carries that tag, so nothing would be protected. Add 'secret' to the tags of the columns to restrict, or select another tag.
```

The schema already rejects both `columns` and `tag`, neither, and a malformed tag or column `tags`, so `fluid plan` and `fluid apply` stop on the schema error there. A tag that no column carries, or only a nested field, passes the schema, and they stop with the kind `snowflake-column-restriction-invalid`. `fluid verify` fails its Snowflake masking check on these, and checks an entry with both `columns` and `tag` on the columns of both.

#### A build that runs as a covered role

*(since 0.53.0, [forge-cli #1413](https://github.com/Agenticstiger/forge-cli/pull/1413), [forge-cli #1417](https://github.com/Agenticstiger/forge-cli/pull/1417))* A column restriction or row filter covers only the roles it names, and a role that holds a covered role is covered too: as a secondary role, or through the role hierarchy, as `SYSADMIN` holds every custom role granted to it. A build that runs as such a role reads the masked values and only the rows a filter lets through, and writes them that way into what it builds. Its readers then see masked or missing data, with no policy on their table to say why. Through 0.52.x only the documentation said so (the 0.51.0 upgrade notes and the paragraph above), and nothing checked it.

Before the build phase of `fluid apply --mode amend-and-build` or `replace-and-build`, `--dry-run` included, the apply opens the Snowflake session each selected build would run as, with a sign-in that asks no one for anything, reads `CURRENT_ROLE()`, and asks `IS_ROLE_IN_SESSION` for every role the contract's column restrictions and row filters cover. A session that holds one gets a warning, and the apply goes on:

```text
Warning: build refresh_loans runs on Snowflake as LOAN_BUILDER, which holds ANALYST, a role the contract's column restrictions or row filters cover:
  - exposes[loans] column MEMBER_EMAIL (covers ANALYST)
  The build reads those values masked and only the rows the filters let through, and writes them that way into what it builds.
  Fix: run the build as a role no column restriction or row filter covers, or leave LOAN_BUILDER out of the grants of ANALYST (it may hold it through another role).
```

- **Which builds, signed in how.** The ones forge's build runner signs in to Snowflake for, the way it does: inline SQL on Snowflake, with the settings the contract and the environment give and the build's `execution.runtime.resources.role`; and a dbt build on Snowflake, with the profile forge generates, whose role is `resources.role`, else `SNOWFLAKE_ROLE`, else the user's default role. A script, an acquisition, a Spark, Databricks or Flink job, and a dbt build on another platform sign in on their own and are not checked. A dbt project's own `profiles.yml` can name another role, and the warning for a dbt build says so.
- **One session per way of signing in,** each read on its own, so a session that cannot be read does not hide the warning of another. It is reported as `Note: whether build refresh_loans reads masked values on Snowflake was not checked: <reason>.`, where the reason is the class of the exception, or a sign-in that this check does not start (the next item). The session names no database, schema or warehouse (only who the session is matters, and in a dry run the build's objects may not exist yet) and signs in with a 10 second limit, as `fluid doctor --live` does.
- **A sign-in that can ask a person is not started.** The check opens a session only with a key pair (`SNOWFLAKE_PRIVATE_KEY_PATH`), an OAuth token (`SNOWFLAKE_OAUTH_TOKEN`) or workload identity (`SNOWFLAKE_AUTHENTICATOR=WORKLOAD_IDENTITY`, set up as in [Workload identity federation](#workload-identity-federation)), the sign-ins that ask no one for anything. It reads the settings as forge's Snowflake connection signs in with them: workload identity, else a key pair or an OAuth token, else a password, whatever else `SNOWFLAKE_AUTHENTICATOR` names. So a browser (`externalbrowser`, `oauth_authorization_code`), MFA (`username_password_mfa`), a password, and any other setting that reaches the connection as a password (`oauth` with no token, `snowflake_jwt` with no key path, an identity provider's URL) are not started. For a password sign-in Snowflake can send an enrolled user an MFA approval, and the check would ask for it again on every build-mode apply, a dry run included. The note names the sign-in and says which ones the check uses, never a password or an identity provider's address, and the apply goes on. For a password sign-in it reads:

  ```text
  Note: whether build refresh_loans reads masked values on Snowflake was not checked: a password sign-in, for which Snowflake can ask an enrolled user for an MFA approval, which this check does not start: it signs in only with a key pair, an OAuth token or workload identity, which ask no one for anything.
  ```

  The other sign-ins are named `a browser sign-in (externalbrowser)`, `a browser sign-in (oauth_authorization_code)`, `an MFA sign-in (username_password_mfa), which asks for an approval`, and, for any other setting, `a sign-in other than a key pair, an OAuth token or workload identity`. To have the role of a build checked, sign its user in with one of the three.
- **No extra sign-in otherwise.** No session is opened unless a Snowflake expose declares a column restriction or row filter that covers a role and a selected build is one of those above.
- **What it shows.** `CURRENT_ROLE()` and the contract's own build ids, expose ids, columns and role names, and never an account, user, warehouse, credential or server message. The same facts, less the build ids, are logged as the structured event `snowflake_build_role_covered`. *(since 0.54.0, [forge-cli #1430](https://github.com/Agenticstiger/forge-cli/pull/1430))* In the warning, the not-checked note and the `fluid plan` note, each name is shown so that a terminal cannot misread it: a right-to-left override, and every other character a terminal would not show as written, is spelled out (`\u202e`), a line break keeps the next line set deeper, and a lone surrogate, which made the warning fail the apply, is spelled too. The `--log-file` event keeps each name as written.
- **`fluid plan` prints a note** when a restricted Snowflake expose and such a build meet. It needs no session:

  ```text
  Note: a build that runs on Snowflake as a role holding ANALYST (directly, or through another role such as SYSADMIN) reads the masked values and the filtered rows, and writes them that way. fluid apply in a build mode (amend-and-build, replace-and-build) checks the build's role before it runs it.
  ```

What the check does not cover:

- It runs in the build phase of the OpenTofu engine, which every Snowflake apply uses by default. The native engine's build modes are not checked.
- A dbt project's own `profiles.yml` is not read, so its role may differ from the one checked.
- A build that signs in with a browser, MFA, a password or any other sign-in that can ask a person is not checked: it gets the note above, and the apply goes on.
- A build that reads another product's governed table is not checked, since that product's covered roles are not in this contract.
- The Snowflake connection logs the account and role it signs in with at INFO, as it does for every session forge opens. A dry run opens these sessions too, one for each way of signing in, as an apply does.

### Column names

*(since 0.53.0, [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* The module writes a plain column name in upper case, as a build that does not quote its names creates it. A plain name is made of letters, digits, `_` and `$`, and starts with a letter or `_`: `member_email` becomes `MEMBER_EMAIL`, in these places: the columns of the table and of the Iceberg table, the masking policy attachments, the row access policy's `on` list (its arguments are numbered in that order), and the column tags. A clustering key in `binding.properties.cluster_by` is written as declared. A name with a space, a dot, a symbol or a letter outside ASCII exists only quoted in Snowflake, and stays as written. The names of the masking policies do not change.

Through 0.52.x the module wrote the contract's spelling quoted, so a table it created held lower case columns, while a dbt or plain SQL build creates `MEMBER_EMAIL`. Everything that names a column by its exact name (a mask attachment, the row access policy's columns, a column tag) then stopped working once a build recreated the table, and `fluid apply --mode amend-and-build` failed with `invalid identifier`.

Two columns of one expose that differ only by case (`loan_id` and `LOAN_ID`) are one column in Snowflake. `fluid validate` and `fluid apply` refuse them and name both spellings: keep one.

::: warning Upgrading to 0.53.0: a table created earlier with lower case columns has its columns renamed once
A table the module created with lower case columns, and that no build has recreated since, cannot take the new names: the apply would stop half way, because the row access policy update and the mask attachment name an upper case column the table does not have. So the module reads each such table at plan time, with a `snowflake_tables` data source and a postcondition, and the plan stops before anything changes. A module that you run by hand from `fluid generate iac` stops the same way. The refusal names the table and its columns and prints one statement for each column:

```sql
ALTER TABLE "LIBRARY"."LENDING"."LOANS" RENAME COLUMN "member_email" TO "MEMBER_EMAIL";
```

Run the statements once, then apply again. forge never renames a column. A rename keeps what is attached to the column: its masking policy, its row access policy and its column tags follow the new name. For an Iceberg table the statement is `ALTER ICEBERG TABLE`.
:::

- **A table a build already recreated** needs nothing. The guard finds the upper case columns, the module forgets the old attachment of each mask (an OpenTofu `removed` block with `destroy = false`, so nothing is destroyed) and makes the new one on the upper case column.
- **A row filter over two or more columns declared in lower case** is bound to the upper case names, in the order the provider lists those names (see [Column restrictions, masking and row filters](#column-restrictions-masking-and-row-filters)). For some names that order differs from the one before, and the policy is then replaced once at the next apply: the new one is created before the old one is dropped, and the filter reads the same columns before and after.
- **A module for a contract whose names are all upper case** is unchanged, as far as column names go, apart from `snowflake_tables_datasource` in the provider block's preview features, which is the data source the guard reads. The module also reads each role that a grant, a column restriction or a row filter names: see [A role the contract names must exist](#a-role-the-contract-names-must-exist).
- **The guard reads each guarded table once** at plan time, with one `SHOW TABLES` and one `DESCRIBE`. A contract whose column names are all upper case, or exist only quoted, has no guard.
- **A table or a schema that does not exist yet** passes the guard. A database or schema that the product only references and that does not exist makes the data source fail the plan with the provider's own `object does not exist` message. The plan would fail at the table create anyway. A read the plan cannot make yet, because the schema or database it lives in is created or changed by the same apply, is made at apply time.

### Column tags

*(since 0.52.0, [forge-cli #1397](https://github.com/Agenticstiger/forge-cli/pull/1397))* For a Snowflake table, or a Snowflake-cataloged Iceberg table, `fluid apply` sets a column's `sensitivity`, `labels` and `tags` (under `exposes[].contract.schema[]`) as column tags:

| Tag | Comes from |
| --- | --- |
| `FLUID_SENSITIVITY` | the column's `sensitivity` |
| one tag per label | the column's `labels` |
| `FLUID_TAGS` | the column's `tags`, sorted and comma separated |

A column carries only what it declares: nothing is copied from its table or from the contract. `fluid verify` reads the column tags back and names each column whose tag is missing or has another value; a product that declares column tags shows the tags row failing until the next `fluid apply` has set them. The next `fluid apply` creates the tag objects the columns need (`FLUID_SENSITIVITY` and the tags that column labels name) in the product's schema, and setting a column tag needs the same `APPLY` privilege on the tag that the table tags need. A build that recreates the table drops its column tags until the next `fluid apply`, as it drops the table tags (see [Governance after a build](#governance-after-a-build)).

A view, or an Iceberg table in a Glue or REST catalog, belongs to its build, so its columns are not tagged and the plan says so.

*(since 0.53.0, [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* A column with a plain lower case name (`loan_id`, `Title`) is tagged under its upper case name (`LOAN_ID`), as a build creates it, and `fluid verify` reads it back under that name (see [Column names](#column-names)). Through 0.52.x such a column was left untagged: the plan named it and its upper case spelling, and what the column declared was not checked. A name that is not a plain identifier (it holds a space or a dot, for example) is tagged as written.

These are refused, each with what to change, where they were ignored or not checked before:

- a column name that holds a double quote, a control character or more than 255 characters, when the column carries a tag
- a column label that cannot become a tag name, such as a key that is not ASCII or is longer than 63 characters, a column label named `fluid_tags`, and two labels that differ only in case
- a label value or a joined `tags` value that is longer than 256 characters, and a value that is not text
- a table label, an expose label or a column label that becomes the tag `FLUID_SENSITIVITY` (for example `fluid-sensitivity`), because forge writes that tag itself. Rename the label

### Certification

*(from 0.55.0, [forge-cli #1503](https://github.com/Agenticstiger/forge-cli/pull/1503))* `fluid apply` sets the Snowflake tag `FLUID_CERTIFICATION` on each table or view that it creates for the product, from what the contract declares:

| Value | When |
| --- | --- |
| `deprecated` | the `lifecycle.state` of the table or view is `deprecated`. It wins over the label |
| `certified` | the table or view carries the label `certification: certified`, and its state is not `deprecated` |

The state and the label of a table or view are the expose's, else the product's, so an expose that declares `lifecycle.state: active` on a deprecated product is not marked `deprecated`. One with neither gets no tag.

```yaml
labels:
  certification: certified      # the product's tables and views are certified
exposes:
  - exposeId: old_loans
    lifecycle:
      state: deprecated         # except this one, which is deprecated
```

- The label is read ignoring case, so `Certified` passes.
- Any other value of a table's or view's label, or a value that is not text, is refused by `fluid validate` and `fluid apply` (`snowflake-certification-invalid`), with what to change, also for a product with no schema of its own.
- The two spellings `certification` and `Certification` together are refused, as any two labels that make one tag name are.
- When the state is `deprecated`, the label is not read, so neither of these two refusals applies.
- A label (of the product, an expose or a column) that becomes the name `FLUID_CERTIFICATION`, such as `fluid-certification`, is refused, because forge writes that tag itself. Rename it.
- On a product or an expose, the label `certification` does not also become a tag named `CERTIFICATION`. A column's `certification` label stays a column tag.
- The tag goes on tables and views only: a warehouse, a task or a stream carries no certification. It counts toward the 50 tags a Snowflake object takes, so a table it would take past 50 is refused.
- A product with no schema of its own gets no tag. `fluid plan --tofu` and `fluid apply` print a note that names the certification that is not applied.
- `fluid verify` reads the tag back with the others (see [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags)).
- Forge does not set Snowflake's own `SNOWFLAKE.TAGS.CERTIFICATION_STATUS`, which needs the application role `SNOWFLAKE.OOB_TAG_APPLY`.

#### A certification that is already tagged

A later change of the value updates the tag on the table in place. When no table or view of the product declares a certification any more, the plan drops the tag `FLUID_CERTIFICATION`, and the data-loss gate stops that apply.

From 0.51.0 through 0.54.0, the label `certification` on a product or an expose made a tag named `CERTIFICATION`. The first `fluid apply` on 0.55.0 plans to drop that tag and its associations and to set `FLUID_CERTIFICATION`, and the data-loss gate stops it (`opentofu_data_loss_gate`): dropping a tag also removes every assignment of it, including ones a person made. If a column of the product also carries a `certification` label, the tag is still needed for it: the plan then removes only the assignments forge made on the other objects, and nothing stops the apply. Otherwise, review the plan, then either:

- run `fluid apply` again with `--allow-data-loss`; or
- keep the old tag by removing it from the state first. Its address ends in `_tag_certification`. The address and the module's directory carry the contract's `id`, with every character other than a letter, digit or `_` written as `_`, and a run with `--env prod` adds `/prod` to the directory. For the `id` `library.loans`:

  ```bash
  tofu -chdir=.fluid/iac/snowflake/library_loans state rm snowflake_tag.library_loans_tag_certification
  ```

  The assignments forge made are removed. The tag stays in Snowflake, with any that a person made.

### Column comments

*(since 0.56.0, [forge-cli #1537](https://github.com/Agenticstiger/forge-cli/pull/1537))* A column's `description` is its comment on the table. Through 0.55.0 the comment was written only when `fluid apply` created the table, so a changed description never reached a table that already existed. `fluid apply` now compares the comments the tables hold with the contract's descriptions and writes the ones that differ, with one `ALTER TABLE` per table (`ALTER ICEBERG TABLE` for a Snowflake-cataloged Iceberg table) that names only those columns:

```text
  column descriptions updated, 1 column of ANALYTICS.PUBLIC.LOANS: FINE
```

- `fluid plan --tofu` and `fluid apply --dry-run` name the columns an apply would update, up to ten for each table.
- `fluid diff` shows such a table as `pending`, also when nothing else about it changed, and names up to ten of the columns. A table that already reads as `drift` stays `drift`, and its line names those columns too (see [The apply's OpenTofu state](../cli/diff.md#the-apply-s-opentofu-state)).
- A comment edited by hand in Snowflake, on a column the contract describes, is overwritten with the description.
- A column with no description keeps its comment, so removing a description does not remove the comment. A column the table does not have yet is skipped.
- The apply after a build writes the descriptions too, so a table the build created again gets its comments back when the apply's role owns the new table. A build that runs as another role can leave that role as the owner. With dbt `persist_docs`, the contract's description wins, and where the two texts differ every run sets them again.
- An apply of a saved plan writes them as well, comparing with the comments as they were when the plan was made. A comment edited after that is left until the next `fluid apply`. The statements are not in the plan file, and the apply names the columns it updated.

Changing a column comment takes `OWNERSHIP` of the table. A description that cannot be written does not fail the run: it warns, names the columns and, when the statement is at most 2000 characters, prints it for a role that owns the table:

```text
  ⚠️  column descriptions NOT updated, 3 columns of ANALYTICS.PUBLIC.LOANS: LOAN_ID, STATUS, FINE. Changing a column comment takes OWNERSHIP of the table, which the apply's role may not have.
      A role that owns the table can run: ALTER TABLE "ANALYTICS"."PUBLIC"."LOANS" ALTER (COLUMN "LOAN_ID" COMMENT 'Loan number.', COLUMN "STATUS" COMMENT 'Open or returned.', COLUMN "FINE" COMMENT 'Fine owed, in cents.');
```

Known limits:

- Views are not covered: their column comments are part of the view statement. Nor are Iceberg tables in a Glue or REST catalog, which their build creates.
- The statements run from a temporary folder that is removed afterwards. With `FLUID_STATE_ENCRYPTION` set, the plan and state in that folder are not encrypted. They hold the new descriptions and the names only, which the module already holds in plain text.

### The contract in a comment

*(since 0.54.0)* The contract recorded in the comment of a table or view is the one its author wrote: `{{ env.NAME }}` placeholders stay, and a credential that forge recognises is masked. The first apply after the upgrade updates the comment of an object whose contract has either. The description, labels, tags, domain and layer of a table still show the value of a variable they use. What is and is not masked: [What forge recognises as a credential](../concepts/governance-policy.md#what-forge-recognises-as-a-credential-in-the-texts-it-publishes).

### Governance after a build

*(since 0.52.0, [forge-cli #1391](https://github.com/Agenticstiger/forge-cli/pull/1391))* A build that recreates a Snowflake table leaves it governed. Snowflake drops everything attached to a table it replaces: its grants, column masking policies, row access policy and tags. A dbt model builds a `table`, and an `incremental` one under a full refresh, with `CREATE OR REPLACE TABLE`, and inline SQL runs as written. `fluid apply --mode amend-and-build` and `replace-and-build` now apply the Snowflake module a second time after a build that ran on Snowflake: the second apply attaches what the build dropped, and a table nothing replaced plans `+0 ~0 -0`. It is the second apply that [BigQuery](./gcp.md#governance-after-a-dbt-build) gets after a dbt build.

- **Which builds count.** Inline SQL that declares `execution.runtime.platform: snowflake`; and, with no platform or `snowflake`, a dbt build whose engine names no other adapter (`dbt`, `dbt-core`, `dbt-snowflake`, not `dbt-bigquery`), a script or an acquisition. A build that declares another platform (local, DuckDB, GCP, AWS, Databricks) runs there and does not count, except a build whose engine is `dbt-snowflake`, which counts whatever platform it declares. A build whose platform is still a `{{ env.* }}` template counts only as it resolves. A Databricks job, a Flink job and a streaming connector (Kafka Connect, Debezium) never count. Only the selected build counts (`--build-id`).
- **The data-loss gate stays on** for the second apply, whatever the run passed. A table the build recreated in a shape the module would replace is refused (`apply_governance_after_build_refused`) with the fix, and `--allow-data-loss` does not apply to this step.
- **A policy removal is not allowed here.** *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* The second apply is not given `--allow-policy-removal`: a build can attach a policy the contract does not declare, and the apply then stops and says that the build ran (see [Snowflake policy removal gate](../cli/apply.md#snowflake-policy-removal-gate)).
- **A failed build too.** A build that failed part way may already have recreated the table, so the second apply runs after it. The run's exit code is the build's when the build failed, and the second apply's otherwise.
- **A grant waits for its masks.** On every apply, a table's grants are attached after its column masking policies and removed before them, so a mask that fails to attach leaves the grant unapplied, and a failed mask no longer leaves a reader on an unmasked column.
- **The Time Travel retention is put back too.** *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* A table created again takes its schema's retention, so when the contract declares one, the second apply sets the declared days again, and the line printed before it names the retention (see [The apply after a build](#the-apply-after-a-build)).
- **The storage lifecycle policy is attached again.** *(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* A table created again has none, so nothing is deleted until the second apply attaches it (see [Row expiry](#row-expiry)).

::: warning What the second apply does not cover
- **The window.** Between the build and the second apply the table is readable without what it lost, since Snowflake commits each DDL statement on its own. No build that recreates a table can close it.
- **A build run another way.** A build that `fluid apply` does not run (a dbt job your scheduler runs, say) still needs a `fluid apply` after it, and a module written by `fluid generate iac` needs a `tofu apply`. `fluid verify --strict` reports the lapse.
:::

*(since 0.53.0, [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* A column that the contract names in plain lower case (`member_email`) is written in upper case (see [Column names](#column-names)), so the second apply finds it after a build that creates it unquoted. Through 0.52.x the module created it quoted, so it kept its case, while a build that runs `CREATE OR REPLACE TABLE` with unquoted names creates `MEMBER_EMAIL`: the second apply then stopped with `invalid identifier` on the mask attachment, and the recreated table stayed without its masks and grants. Column tags skipped such a column for the same reason.

In 0.51.0 this was a known gap: forge did not put the grants, masks, row filter and tags back after a build, and the way round it was to run `fluid apply` again after each build.

### Declarations Snowflake refuses

*(since 0.52.0, [forge-cli #1396](https://github.com/Agenticstiger/forge-cli/pull/1396), [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* A declaration that `fluid apply` would not apply is refused where it used to be ignored, so a contract does not promise a restriction that the account never had. `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` stop with the fix:

- `policy.privacy.rowLevelPolicy` on a Snowflake expose was ignored, and the rows stayed readable to everyone the grants let in. Declare the filter as `policy.authz.rowFilters`, which becomes a Snowflake row access policy.
- `binding.governance` on a Snowflake binding: its keys (the AWS access settings, for instance) are another platform's. Remove it, and use `accessPolicy` grants and `policy.authz`.
- A grant, a reader or a writer that covers a Snowflake view with no body, such as the views `fluid import` writes for dbt models. `fluid apply` does not create such a view (the build that materialises it does), and the grant used to be skipped with a log line while `fluid verify` expected it. Scope the grant with `resources` to the exposes `fluid apply` creates, and grant on the view where it is made (for a dbt model, its `grants` config).

A Snowflake expose with no `location.database` is reported once, by the binding check that names the missing part, and not a second time for the table it leaves unprovisioned.

*(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* `fluid validate` no longer passes a contract whose governance check did not run. The check that refuses the grants, masks and row filters a target cannot apply ran inside a handler that hid a crash, so a contract could be reported valid with none of its governance checked. A crash is now a finding with the code `ERR_CONTRACT_CHECK_FAILED`, which names the exception's class and not its text, and `fluid validate` exits `1`.

### Snowflake-Native Security

What 0.53.0 does with each governance field on a Snowflake binding. Before the release a row names, that row read "not applied" or "not read":

| Contract field | On Snowflake |
|-----------------|-------------------------|
| `accessPolicy.grants` | compiled by `fluid policy-compile`; applied by `fluid apply` since 0.51.0, never by `fluid policy-apply`; refused when it would apply wider than written, or not at all, since 0.52.0 |
| `policy.authz.readers`, `writers` | grants applied by `fluid apply` since 0.52.0 |
| `policy.authz.columnRestrictions` | one masking policy per column, applied by `fluid apply` since 0.51.0 |
| `policy.authz.rowFilters` | one row access policy per table, applied by `fluid apply` since 0.51.0 |
| `policy.privacy.masking` | refused since 0.51.0 (a note from 0.47.0 to 0.50.x) |
| `policy.privacy.rowLevelPolicy` | refused since 0.52.0 (not read before) |
| `binding.governance` | refused since 0.52.0 |
| a column's `sensitivity`, `labels`, `tags` | column tags applied by `fluid apply` since 0.52.0, under the upper case name for a plain lower case column since 0.53.0 |
| `sovereignty` | checked against the binding's region before deployment; the region is checked against the account since 0.52.0 |
| `metadata.layer`, `productType`, `domain`, `fluidVersion` | written into the table COMMENT |
| `labels`, classification, jurisdiction, regulation, residency and `tags` | object tags on the tables, views, tasks, streams and isolated warehouse that apply creates in a schema of the product's own, since 0.51.0 |
| `labels.certification` on a product or an expose, `lifecycle.state` | the tag `FLUID_CERTIFICATION` on the table or view, from 0.55.0; before it, the label was a plain tag and a deprecated state set nothing |

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* `fluid verify` reads `accessPolicy.grants`, `policy.authz.columnRestrictions` and `policy.authz.rowFilters` back from the table, and the attribution tags `fluid apply` sets. It reports a declared grant, masking policy or row access policy that is not on the table, and creates none of them: run `fluid apply` to put them there. See [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags).

Through 0.50.x the Snowflake module emitted `snowflake_masking_policy`, `snowflake_row_access_policy` and `snowflake_grant_privileges_to_account_role` objects only from a top-level `security:` block (`security.policies`, `security.access_control.grants`). *(since 0.51.0)* It also emits them from `accessPolicy`, `policy.authz.columnRestrictions` and `policy.authz.rowFilters`, attached to the table. Through 0.55.0 the contract schema rejected the top-level `security:` block, so a contract carrying it failed `fluid validate`, and the policies it did create were attached to no column or table. *([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)* `fluid apply` now validates the contract before it plans and stops on that block with `apply_contract_invalid`, so through 0.55.0 only `fluid generate iac`, which did not validate, still emitted these objects: see [A top-level security block](#a-top-level-security-block). See also [Contract validation](../cli/apply.md#contract-validation).

*(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))* A masking or row access policy name in that block that Snowflake cannot take quoted is refused, where it used to be written into the module as it stood: a name with a double quote, a control, format, surrogate, line separator or paragraph separator character, or more than 255 characters. `fluid validate` lists it beside the error for the block itself, with the part of the contract, such as `security.policies.row_access[0].name`. *(since 0.56.0, [forge-cli #1550](https://github.com/Agenticstiger/forge-cli/pull/1550))* `fluid generate iac` stops on the schema error. A policy that `policy.authz.columnRestrictions` or `policy.authz.rowFilters` derives has a name that forge makes, so it is never refused. See [A policy name that cannot be quoted](../cli/validate.md#a-policy-name-that-cannot-be-quoted) and, for the rule on every name the module writes, [Names Snowflake cannot take](#names-snowflake-cannot-take).

### A top-level security block

*(since 0.56.0, [forge-cli #1550](https://github.com/Agenticstiger/forge-cli/pull/1550))* `fluid generate iac` checks the contract against the schema first, as `fluid plan` and `fluid apply` do. It ends with exit `1`, names the field and writes nothing (`generate_iac_contract_invalid`):

```text
errors: ["root: Additional properties are not allowed ('security' was unexpected)"]
```

::: warning If you applied a module that holds objects from a refused key
Its state holds what came from the refused keys: the grants, masking policies and row access policies of a `security` block, and views, streams, procedures and functions from other keys. Once the keys are gone from the contract, the next `tofu apply` revokes the grants and drops the rest, and can take a row filter off a table without an error. Before you apply:

1. Declare what people need: grants in `accessPolicy`, readers, masks and row filters in `policy.authz`. Generate the module again.
2. The new module holds each grant at another address. For each grant you declared again, and for the `USAGE` grants on the database and schema, remove the old address from the state (`tofu state list`, then `tofu state rm`, which changes nothing in Snowflake). Without this the apply can revoke a grant after it made it, and still end without an error. An old grant of more than you now declare, such as `ALL PRIVILEGES`, stays in the state; run `tofu apply` again until `tofu plan` shows no change.
3. Keep what has no place in the contract (views, streams, procedures, functions, grants on the account) by removing it from the state and managing it outside forge.
4. Put a row filter that somebody attached by hand from the block into `policy.authz.rowFilters` first (`fluid apply` stops before it takes a filter off; `tofu apply` does not). A masking policy that somebody attached stops the apply until you take it out of the state, or off the column; after you take it off, the column is readable without a mask until the apply has run, so stop its readers for that time.
5. Read `tofu plan`: it must destroy no grant a role still needs, and take no `row_access_policy` off a `snowflake_table` (a change in place, so the count of destroyed objects does not show it).
:::

## Semantic views

*(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* A Snowflake table expose whose `semantics` hold a dimension, a measure or a metric gets a semantic view named `<TABLE>_SEMANTIC_MODEL`, in the table's database and schema, created by `fluid apply`, when its semantics fit one *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* (see [Which tables get no semantic view](#which-tables-get-no-semantic-view)). Cortex Analyst, Snowsight and `SELECT * FROM SEMANTIC_VIEW(...)` then read the contract's model. A plain name is written in upper case and quoted. A name that exists only quoted in Snowflake, such as a column `Due Date`, keeps its case.

```yaml
semantics:
  entities:
    - { name: loan, type: primary, expr: loan_id }
  dimensions:
    - { name: status, type: categorical }
  measures:
    - { name: fine_total, agg: sum, expr: fine }
  metrics:
    - { name: open_fines, type: simple, measure: fine_total, filter: "status = 'open'" }
```

For a table `LOANS` this makes `LOANS_SEMANTIC_MODEL`.

::: warning Upgrading: the first apply creates a view
The first `fluid apply` after the upgrade creates a semantic view for each Snowflake expose whose `semantics` can be written as one *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))*. A table whose semantics cannot gets no view, and nothing else changes for it: see [Which tables get no semantic view](#which-tables-get-no-semantic-view).

Use 0.54.0 or later on every machine that applies a product with `semantics`: an earlier one plans to remove the semantic view and stops. Run `fluid apply` before the next `fluid verify --strict`, and run `fluid verify` as the role that deploys, or as a role the contract names as a reader of every table the semantic view joins. See [Changes in 0.54.0](../upgrading.md#changes-in-0-54-0).
:::

| Contract | In the semantic view |
| --- | --- |
| `entities` over a column, `dimensions` | Dimensions. A time dimension is read at its grain |
| `measures` | Metrics: the aggregate over `expr`. A measure that takes `count` over `*` counts the rows *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* |
| A `simple` metric with a `filter` | The aggregate over the rows the filter keeps |
| A `ratio` metric | `numerator / NULLIF(denominator, 0)` |
| A `derived` metric | Its `expr` over metrics of the same table |
| `relationships` to another Snowflake table of the product | A join: the target joins with its own dimensions, keyed by its primary entity or the relationship's `toColumns`. The table is not altered |
| `description`, `ai-instructions`, `ai-synonyms`, column `description` and `labels.synonyms` | Comments and synonyms |

Each expression is parsed in Snowflake's dialect and held to a closed list: names, literals, operators, `CASE`, a cast to a plain type and pure built-in scalar functions. *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A credential that forge recognises in the text of a semantic view, its comment or its synonyms, is masked.

### What the deploy role needs

*(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* The role that runs `fluid apply` needs `CREATE SEMANTIC VIEW` on each schema that holds a table that gets a semantic view. A role that creates the schema owns it and has the privilege. Grant it to a role that only creates tables in a schema it does not own. Without it the apply stops after the tables.

### Who can query a semantic view

`SELECT` on the view goes to the roles that hold `SELECT` on every table it names, from `accessPolicy` and the expose's readers and writers. A role that reads only some of the tables gets no access to the view. The grant waits for each of those table grants.

### When the definition changes

Snowflake's provider changes only a view's name and comment in place, so a change to the tables, relationships, dimensions or metrics replaces the view and its grants in the same apply. Queries fail and readers have no access until that apply has finished, and the plan says so. A change to the view's comment alone is made in place; a change to a dimension's or a metric's description replaces the view. Neither the replacement nor taking the semantics out needs `--allow-data-loss`: the view holds no data. The module turns on the provider's preview feature `snowflake_semantic_view_resource`.

### Which tables get no semantic view

*(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A table whose semantics cannot be written as a semantic view gets no view, and nothing else changes for it: the table, its grants and the rest of the apply are as without the semantics. The contract still validates, plans and applies. A view that joins such a table is not written either, so no view holds only a part of what the contract says.

You see it in three places:

- `fluid validate` prints a note (`ERR_CONTRACT_SEMANTIC_VIEW` in `--format json`), which `--strict` does not fail on;
- `fluid plan --tofu` and `fluid apply` name the table, the reason and what to change;
- `fluid verify` expects no view for the table, and prints no `semantic_view` row for it.

`fluid generate iac` writes no view for the table. A table gets no view when its semantics:

- **Hold an expression the view does not take:** one outside the plain operators and a closed list of built-in scalar functions (`TO_CHAR`, `TO_NUMBER`, `TO_TIMESTAMP`, `REGEXP_REPLACE`, `LPAD`, `MD5`, `INTERVAL` and a path such as `payload:city` are not on it; neither is a user or system function, a function that asks who is querying, an aggregate in a dimension, a qualified name or a format string), one that reads otherwise than it is written (`IS TRUE`), or one longer than 2000 characters or nested too deeply.
- **Hold what looks like a secret,** or match a credential of the contract or of the environment: the text of a secret as a literal, a token, a number that is a password, or a comparison of a column named like a credential with a value.
- **Read what is not there:** a column that `contract.schema` does not declare, or a metric the model does not have.
- **Take anything but `count` over `*`.**
- **Take `sum`, `avg`, `median` or `percentile` over anything not known to be a number.** A number is a number column or literal, a `CAST` or `TRY_CAST` to a number type, `LENGTH`, `POSITION`, `CHARINDEX`, `EXTRACT`, a date part such as `YEAR`, `DATEDIFF`, `TIMESTAMPDIFF`, a date minus a date, arithmetic and number functions whose operands are all numbers, a `CASE`, `COALESCE`, `IFF`, `NVL2`, `DECODE`, `GREATEST` or `LEAST` whose values all are, or `NULLIF` of one. So `sum` over `status = 'open'` gives no view, and `sum` over `CASE WHEN status = 'open' THEN 1 ELSE 0 END` gives one.
- **Give a time dimension a grain over anything not known to be a date, timestamp or time value that takes it:** a column of such a type, `CAST`, `TRY_CAST` or `::` to one, `TO_DATE`, `LAST_DAY`, `CURRENT_DATE`, `CURRENT_TIMESTAMP`, `DATE_TRUNC`, `DATEADD` or `NULLIF` of one, a date plus a number, or a `CASE`, `COALESCE`, `IFF`, `NVL2`, `DECODE`, `GREATEST` or `LEAST` whose values are all of one such kind. A date takes no `hour` or `minute` grain, also not through a cast, and a time takes no other grain.
- **Use a name the view cannot take:** a name that is not a plain identifier, two different definitions under one name in a table (ignoring case), or a dimension or metric named like a column that another expression, key or relationship reads.
- **Ask for what a semantic view does not hold:** a measure with a `nonAdditiveDimension`, a `filter` on a `ratio` or `derived` metric, or a relationship other than a plain left join to another Snowflake table of the product that has no validity window (so not `joinType: inner`, `asOf`, `sharedColumns` or `minChildren`), on columns both exposes declare.
- **Stand on a table no view is written over:** a Snowflake view or an Iceberg table, a binding that names no database, schema and table, a table with column restrictions or row filters, a table that another expose with `semantics` is bound to as well, or one whose view name or keys cannot be written (a view name another table already takes, two tables whose names differ only in punctuation, a double quote or a control character in the name of a key or relationship column).
- **Hold a backslash or a control character** in a description or a synonym.

### When the apply stops

*(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A table with no view does not stop `fluid apply`, except in two cases, both of which would drop a view that an earlier apply created:

- the semantics of that view's expose no longer fit a view, for one of the reasons above;
- its table, or a table it joins, now has column restrictions or row filters.

The message names the view, says that it and the grants on it would go and that nothing was changed, and gives the reason. No flag passes it. Correct what it names, or take the `semantics` out, which drops the view when no other expose on that table has `semantics`. `fluid plan --tofu` says that the apply will stop. On the plan and apply side the kind begins `snowflake-semantic-view-` (`unsupported`, `invalid` or `collision`).

What the view does not carry is named by `fluid plan --tofu` and `fluid apply`, and does not keep a table from getting a view: `semantics.name` when it is not the table's, `defaultAggTimeDimension`, `aggTimeDimension`, `createMetric: false`, a metric's `owner`, an entity's `lifecycle`, a dimension's `validityParams` (a relationship to a table with a validity window gives no view, as above), `tags`, and labels other than `ai-synonyms` and `ai-instructions`.

### A new column and what reads it

*(from 0.55.0, [forge-cli #1496](https://github.com/Agenticstiger/forge-cli/pull/1496))* The build writes a table's columns, and `fluid apply` applies the module before the build runs. So when one change adds a column to a table that already exists and also a dimension, a measure, a key, a relationship or a quality rule that reads it, Snowflake would refuse the new reader in the middle of `tofu apply`, after it dropped a semantic view that the apply replaces, with its grants, and the build would not run. `fluid apply` stops before `tofu apply` instead, so every table, view, grant and quality rule stays as it is. For a contract that added a column `renewals` together with a dimension and a completeness rule over it, it prints:

```text
❌ opentofu_new_column_gate  [ERR_OPENTOFU_NEW_COLUMN_GATE]
  error: the apply stops before tofu apply, so every table, view, grant and quality rule stays as it is: table ANALYTICS.PUBLIC.LOANS has no column RENEWALS yet, read by exposes[loans] semantics.dimensions[1], quality rule renewals_known. The build adds a column, and it runs after this apply
```

For each such column, the message names the table, the column and every place in the contract that reads it. `fluid plan --tofu` says ahead that the apply will stop. No flag lets the apply go on.

*(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* The age column of a [row expiry](#row-expiry) counts too, also when the table has it with another type than the contract declares. The message then reads `every table, view, grant, quality rule and expiry stays as it is` and ends `Only the build adds a column or changes its type, and it runs after this apply`.

To go on, do one of these:

- Apply the column alone with the build: take out what reads it, keep the column in `contract.schema`, and run `fluid apply --mode amend-and-build`, whose build adds it. Then put back what you took out and run `fluid apply` again.
- If the build can run without `fluid apply`, run it first, then run `fluid apply` on the contract. A plan saved before the build still shows the table without the column.

Two applies name the column and go on, because what they put on a table matters more than the reader that fails:

- the apply that follows a build, which puts grants, masks, row filters and tags back on a table the build created again (see [Governance after a build](#governance-after-a-build));
- an apply whose plan puts a masking policy or a row access policy back on a table of the product, as after something else created the table again or took the policy off it.

In both, creating what reads the column still fails, and so does the run. A semantic view that the apply replaces is then gone, with its grants, until the table has the column and you apply again.

### Known limits

- A week grain (`DATE_TRUNC('WEEK', ...)`) follows the querying session's `WEEK_START`: the contract states no week start.
- *(since 0.54.0, [forge-cli #1486](https://github.com/Agenticstiger/forge-cli/pull/1486))* In 0.54.0, a new column of a table that exists, declared in the same change as a dimension, a measure or a key that reads it, stops `fluid apply` half way: the module is applied before the build adds the column, so Snowflake refuses the new semantic view (`invalid identifier`) after the old one is dropped. The view and the grants on it are then gone, the build has not run, and later runs stop the same way. To go on, take out what reads the column, keep the column and apply with `fluid apply --mode amend-and-build`, which brings the view and its grants back and adds the column. Then add what reads it and apply again. To avoid the stop, declare the column alone, apply with the build, and add what reads it in a second change. From 0.55.0 the apply stops before it changes anything: see [A new column and what reads it](#a-new-column-and-what-reads-it).
- *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* An expression that Snowflake itself refuses, such as `DATE_TRUNC` over a text column in a dimension without a grain, stops the apply: correct it, or take it out.
- *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* Where the OpenTofu state no longer holds a semantic view, `fluid apply` does not adopt it. A view that the module does not write is neither changed nor dropped, so drop it by hand if it is not wanted. A view that the module does write already exists under its name, so the apply fails when it creates it: drop the view by hand and apply again. The masking and row access policies of its tables still apply to whoever reads it.
- `fluid verify` compiles a relationship only when the view has a metric and the joined table gives a dimension, and it does not compare comments or synonyms. See [The `semantic_view` row](../cli/verify.md#the-semantic-view-row).

## Quality rules as data metric functions

*(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* A Snowflake table's `contract.dq.rules` also run inside Snowflake. `fluid apply` attaches each rule that a Snowflake system data metric function (DMF) measures the way `fluid test` judges it, with an expectation, so Snowflake checks the table on its own and reports an expectation that the data violates. Snowflake runs these checks as serverless compute and bills them to the account, and the plan says so. Attaching a rule in Snowflake changes nothing about the dbt tests and `fluid test`, which keep reading the same rules. For a plain table the plan names each rule that is not attached and why, and for a view or an Iceberg table it names the expose. Through 0.53.0 `fluid apply` attached none.

::: warning Before the first apply after upgrading
A Snowflake table whose `contract.dq.rules` hold a rule that a data metric function measures gets data metric functions on the first `fluid apply` after the upgrade, and Snowflake bills their serverless runs to the account. To attach none for an expose, set `contract.dq.monitoring.enabled: false` on it (see [Turning them off](#turning-them-off)). They need Enterprise Edition, and the role that runs `fluid apply` must own the table (see [What the roles need](#what-the-roles-need)).

Use 0.54.0 or later on every machine that applies a product with quality rules: an earlier one plans to remove the data metric functions and stops, and with `--allow-data-loss` it removes them. Run `fluid apply` before the next `fluid verify --strict`. See [Changes in 0.54.0](../upgrading.md#changes-in-0-54-0).
:::

### What becomes a data metric function

| Rule | Attached as | Why it matches `fluid test` |
| --- | --- | --- |
| `completeness` with no threshold, or a threshold of 1 with `>=` or `==` | `NULL_COUNT` = 0, on each listed column | An exact count. |
| `completeness` with a threshold | `NULL_PERCENT` against `100 * (1 - threshold)`, with the operator turned around | The share of NULLs is the complement of the share of values. |
| `uniqueness` on one column, every value unique | `DUPLICATE_PERCENT` = 0 | It leaves NULLs out, as `fluid test` does. `DUPLICATE_COUNT` counts NULL as a value. |
| `uniqueness` on a key of required columns | `DUPLICATE_COUNT` = 0 | A required column holds no NULL. |
| `valid_values` with listed values | `ACCEPTED_VALUES` = 0, written so that a NULL is accepted (`c -> c IS NULL OR c IN (...)`) | `fluid test` skips NULLs. |
| `freshness` with a window | `FRESHNESS` at most the window in seconds, on a `DATE`, `TIMESTAMP_LTZ` or `TIMESTAMP_TZ` column; with no column named, on the table's last change | Both read the latest value that is not NULL. |

*(since 0.54.0, [forge-cli #1486](https://github.com/Agenticstiger/forge-cli/pull/1486))* `completeness`, `uniqueness` and `valid_values` are attached on a `DATE`, `FLOAT`, `NUMBER`, `TIMESTAMP_LTZ`, `TIMESTAMP_NTZ`, `TIMESTAMP_TZ` or `VARCHAR` column, as the contract types it, and `freshness` on the types its own function takes. A rule on a column of another type, a `BOOLEAN` one for example, is not attached.

For a rule `member_known` (`completeness` on `MEMBER_ID`) of the table `SHELF_DB.LENDING.LOANS`, the module runs:

```sql
ALTER TABLE "SHELF_DB"."LENDING"."LOANS" ADD DATA METRIC FUNCTION SNOWFLAKE.CORE.NULL_COUNT ON ("MEMBER_ID") EXPECTATION "MEMBER_KNOWN" (VALUE = 0)
```

- **An expectation is named after its rule id,** in upper case with any character other than a letter, a digit or `_` turned into `_` (`member_known` becomes `MEMBER_KNOWN`), and the name is written quoted. Two rules that map to one name are told apart, and a rule over several columns gets `NAME`, `NAME__2` and on. Several rules on one DMF and the same columns become one association with several expectations, because Snowflake holds one association per DMF and columns.
- **Contract text reaches the SQL as a literal.** A listed value is a Snowflake string literal with the quote and the backslash doubled and every character that is not printable ASCII written as `\uXXXX`, so a line break or a direction mark never reaches the SQL, the module or the plan as it is. A column name that cannot be written safely (for example one with a double quote, a control character or a format character) is not attached, and the plan names it.
- **A rule that names a variable the apply does not fill in is not attached,** and `fluid plan --tofu` says so. That covers a variable named like a credential, which the module leaves as written.

### What is not attached

A rule that no data metric function measures the way `fluid test` does is never refused. It is left out of Snowflake, the dbt tests and `fluid test` read it as before, and `fluid plan --tofu` and `fluid apply` name it with the reason. These are the main cases, not a complete list:

- a `completeness`, `uniqueness` or `valid_values` rule on a column of a type its function does not take;
- a `uniqueness` rule that allows repeated values;
- a `uniqueness` key with a column that is not required, since `DUPLICATE_COUNT` counts NULL as a value where `fluid test` leaves the row out;
- a `valid_values` rule on a column that also declares a pattern, a range or a reference;
- a `freshness` rule with no window, and one on a column that is not a `DATE`, `TIMESTAMP_LTZ` or `TIMESTAMP_TZ` (a `TIMESTAMP_NTZ`, for example), which `FRESHNESS` does not take;
- a rule of any other type, such as `accuracy`, `schema`, `anomaly_detection`, `drift_detection` or `condition`;
- a rule whose column the contract does not declare, and one the plan cannot read (a `valid_values` rule that lists no values, or a threshold that is not a number, for example). The levels of an `enum(...)` type are not read here;
- *(since 0.57.0)* a `valid_values` rule with a threshold below 1. The next `fluid apply` drops the function that an earlier apply attached for it.

A view and an Iceberg table get none at all: Snowflake refuses a schedule on change for a view, and `fluid plan --tofu` says so for both. `fluid apply` prints the same notes, for example:

```text
  note: exposes[0] (loans): 4 quality rule expectation(s) attached as Snowflake data metric functions, run on every change to the table (unless it has a schedule of its own) as serverless compute billed to the account. An empty table violates none of them
  note: exposes[0] (loans): Snowflake measures freshness when the table changes, so a table that stops changing is caught by fluid verify, which evaluates it then, or by a timed DATA_METRIC_SCHEDULE set on the table (fluid apply keeps it)
  note: exposes[0] (loans): rule logged_recently is not attached as a data metric function (its column is a TIMESTAMP_NTZ, and Snowflake's FRESHNESS takes a DATE, TIMESTAMP_LTZ or TIMESTAMP_TZ); it runs as a dbt test and in fluid test
```

Two more notes can follow. A freshness rule that names no column says it checks the table's last change, which `fluid test` does not run. A table with column masks or row filters says that Snowflake runs data metric functions as the table's owner role, so a mask or filter that does not exempt that role makes them measure masked values and filtered rows (Snowflake documents this, and it was not measured here).

### When they run and what they cost

- **On every change to the table.** The module sets `DATA_METRIC_SCHEDULE = 'TRIGGER_ON_CHANGES'` only on a table that has no schedule of its own (the level of `SHOW PARAMETERS ... IN TABLE` is not `TABLE`). A schedule that the table has, or that you set on it by hand, is kept, and the module never unsets one.
- **The contract cannot set a schedule.** `contract.dq.monitoring.window` is not read as one: the schema describes it as no more than an ISO duration.
- **They are serverless compute billed to the account,** and `fluid plan --tofu` says so.

### A build that creates the table again

Snowflake drops every association, and the table's schedule, when a table is created again, which a dbt `table` model does with `CREATE OR REPLACE TABLE`. The provider has no resource for an association, so each one is a `snowflake_execute` step, and OpenTofu never reads one back. A `terraform_data` therefore holds the table's `created_on`, and every step is replaced when it changes. The apply after the build sees the new `created_on` and attaches everything again, and the plan after that is empty.

`fluid apply --mode amend-and-build` and `replace-and-build` run that apply themselves (see [Governance after a build](#governance-after-a-build)). After a build that `fluid apply` does not run, run `fluid apply`. Until that apply, the table has no data metric function.

- **Replacing the steps loses no data.** An association is configuration on the table, which keeps every row. The data-loss gate does not count these steps, and its line names them: `Not gated: <n> resource(s) that hold no data: Snowflake data metric function steps that a rebuilt table replaces: <addresses>`. Removing a rule drops its association the same way, with no `--allow-data-loss`.
- **A drop ignores two Snowflake errors.** `510110` (the table has no such association, as after a rebuild) and `002003` (the table is gone), so a removed expose or `tofu destroy` cannot get stuck. Any other error fails the apply.
- **An add ignores none.** An association that something else attached to the same DMF and columns fails the apply (`510151`), and forge never takes it over.

### What the roles need

- **Enterprise Edition.** On an edition without data metric functions the apply fails with Snowflake's own message.
- **The role that runs `fluid apply` must own the table.** A dbt build runs as `execution.runtime.resources.role`, else `SNOWFLAKE_ROLE`, and a table it creates again is owned by that role, which may not be the apply role. The add then fails with `003001 Insufficient privileges to operate on TABLE ... must have OWNERSHIP granted on TABLE`. Run the build and `fluid apply` as one role.
- **The table's owner role needs `EXECUTE DATA METRIC FUNCTION ON ACCOUNT`** for the checks to run. Attaching one does not need it. Snowflake documents an association without it as suspended (`SUSPENDED_INSUFFICIENT_PRIVILEGE_TO_EXECUTE_DATA_METRIC_FUNCTION`), and `fluid verify` fails on a suspended association that a rule asks for.

### When a step fails

*(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* A failed `tofu apply` on one of these steps carries a suggestion that names the step by its resource address (`snowflake_execute.<name>`) and gives the way on. It covers three errors, and only on a step the module wrote. Each suggestion begins with the address and a colon, and then reads:

| Snowflake's error | The rest of the suggestion |
| --- | --- |
| `510151`, or "already has the data metric function" | something else attached this data metric function to the same columns of the table. Drop that one (ALTER TABLE ... DROP DATA METRIC FUNCTION) or remove the rule, then apply again |
| A `FRESHNESS$` error, from a column type it does not take | the column's type in the table is not one Snowflake's FRESHNESS takes (DATE, TIMESTAMP_LTZ or TIMESTAMP_TZ). Make the build create the type the contract declares, or remove the freshness rule's window |
| `003001`, or "Insufficient privileges to operate on" | the role running fluid apply does not own the table, and attaching data metric functions needs OWNERSHIP of it. A build that creates the table again leaves it owned by the role the build ran as (execution.runtime.resources.role, else SNOWFLAKE_ROLE): run the build and fluid apply as one role, or set contract.dq.monitoring.enabled: false |

Any other error on a step gets no suggestion. The step's suggestion comes with the others of the same failure (see [When an object already exists](#when-an-object-already-exists)).

### What `fluid verify` reads

`snowflake_execute` never reads back, so `fluid verify` is the drift check. A table that gets data metric functions has a `data_metric_functions` row: an association that is missing or suspended, or that holds another value list or an expectation with another condition, fails it, and an expectation that the data violates now is a warning (see [The `data_metric_functions` row](../cli/verify.md#the-data-metric-functions-row)).

### Turning them off

`contract.dq.monitoring.enabled: false` on an expose attaches no data metric function for it, as it already turns off [Databricks data quality monitoring](./databricks.md#data-quality-monitoring). The plan prints no note for such an expose, and its rules still run as dbt tests and in `fluid test`:

```yaml
exposes:
  - exposeId: loans
    contract:
      dq:
        monitoring:
          enabled: false
        rules:
          - id: member_known
            type: completeness
            selector: MEMBER_ID
            severity: error
```

### Known limits

- An empty table, or a freshness column with no value, violates none of these expectations, where `fluid test` fails the rule: Snowflake takes no condition on a NULL value. *(since 0.58.0)* For a contract of FLUID 0.8.0, `fluid test` reports such a rule as [nothing to measure](../cli/test.md#quality-rules-of-0-8-0) instead.
- A table that stops changing is caught by `fluid verify`, which evaluates the expectations when it runs, or by a timed `DATA_METRIC_SCHEDULE` that you set on the table.
- A key over required columns counts a NULL as a value: a table that holds one there, against the contract, violates the expectation where `fluid test` passes.
- A rule is attached by the column type the contract declares. A build that writes the column as a type the function does not take fails the apply after the build, at that step.
- *(since 0.54.0, [forge-cli #1486](https://github.com/Agenticstiger/forge-cli/pull/1486))* In 0.54.0, a rule attached over a new column of a table that exists, declared in the same change, stops `fluid apply` at its step: the module is applied before the build adds the column. The build does not run, later runs stop the same way, and the functions attached before stay. To go on, take the rule out, keep the column and apply with `fluid apply --mode amend-and-build`, then add the rule and apply again. To avoid the stop, declare the column alone, apply with the build, and add the rule in a second change. From 0.55.0 the apply stops before it changes anything: see [A new column and what reads it](#a-new-column-and-what-reads-it).
- A DMF that something else attaches to the same columns after a build creates the table again, and before the next `fluid apply`, is replaced by the module's: a drop names the DMF and its columns only.
- An association dropped by hand comes back when the table is next created, or with `tofu apply -replace` on its step, not on a plain `fluid apply`. `fluid verify` reports it.
- A changed table comment, or another in-place change to the table, replaces the associations once on that apply: they are dropped, then attached.

The attach, the rebuild and the verify row were checked live against a Snowflake test account: a dbt `table` build that creates the table again, the apply after it that puts all the associations back, a plan with no change after that, a table created again outside forge, a schedule set by hand that survives, and an association dropped by hand that `fluid verify` reports.

## Time Travel retention

*(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* `exposes[].binding.properties.data_retention_time_in_days` sets how many days a Snowflake table keeps the rows that a statement changed or deleted, so that they can be read with `AT` or `BEFORE`, cloned, or the table undropped. That is Snowflake's Time Travel, and it deletes no live rows. `fluid apply` writes the value on the table it creates, `fluid validate` refuses a value it cannot apply, and `fluid verify` reads it back. Through 0.53.0 no release applied the key: from 0.51.0 it was refused, and before that it was dropped, so a table kept the retention its schema gave it (see [Snowflake Table Properties](#snowflake-table-properties)).

```yaml
exposes:
  - exposeId: loans
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        database: SHELF_DB
        schema: LENDING
        table: LOANS
      properties:
        data_retention_time_in_days: 7
```

### What it sets

- **A whole number of days from 0 to 90.** Snowflake allows 0 to 90 days on Enterprise Edition or higher, and 0 or 1 on Standard Edition.
- **It is written on the table `fluid apply` creates:** a plain `snowflake_table`, or an Iceberg table in Snowflake's own catalog. A changed value is updated in place, and a contract that declares it on a table that already exists changes that table's retention on the next `fluid apply`. The plan shows the update first.
- **A table that declares nothing keeps what its schema gives it,** and a `null` value declares nothing. Removing the property later leaves the table at the last value set and does not reset it.
- **An account minimum raises it.** An account's `MIN_DATA_RETENTION_TIME_IN_DAYS` above the declared value raises what Snowflake keeps, and `fluid verify` reports the difference.

### What is refused

`fluid validate` refuses the following, and so do `fluid generate iac`, `fluid plan` and `fluid apply`, which stop with the same message and a fix:

- **A value that is no whole number of days from 0 to 90:** a boolean, a decimal number (`7.0` too), text (a number in quotes, or a `{{ env.NAME }}` placeholder, is text here), a list, or a number below 0 or above 90. The message names the field and what the value is. It shows a number or a boolean, never text, since a contract filled in from the environment could carry a secret there:

  ```text
  exposes[loans].binding.properties.data_retention_time_in_days must be a whole number of days from 0 to 90, and it is text (a number in quotes, or a placeholder, is text here). Write data_retention_time_in_days as a number without quotes, for example 7. Snowflake allows 0 to 90 days on Enterprise Edition and higher, and 0 or 1 on Standard Edition.
  ```
- **The property on a view.** A view has no Time Travel retention of its own, so it would be ignored. Set it on the table the view reads.
- **The property on an Iceberg table in a Glue or REST catalog.** The build creates that table through the catalog-linked database, so the module creates no table to set it on. Keep the table in Snowflake's catalog, or remove the property.

### Transient tables

A transient table keeps 1 day of Time Travel at most, and Snowflake refuses a longer retention on one (`001008`). dbt builds a `table` model as a transient table unless the model sets `transient: false`, so a table a build made can be transient, and an apply that asked it for more would be refused before the build, on every run. So for each plain table that declares more than 1 day, the module reads the table's kind with one `SHOW TABLES LIKE '<table>' IN SCHEMA <schema>` (the name's `_` and `%` escaped, and the row matched on its exact name, schema and database), and **writes 1 day while the table is transient**. A table that declares 0 or 1 day needs no read, and neither does an Iceberg table.

`fluid apply` says so for each such table, with the plan's other notes and before it applies:

```text
  note: exposes[loans]: SHELF_DB.LENDING.LOANS is a transient table, which keeps 1 day of Time Travel at most, so the module keeps it at 1 day and the declared 7 days are set once a build makes it a permanent table. To make it one, add +transient: false to the dbt model that builds it (a project fluid generate transformation writes from now on has it on a model it points at the declared table); or declare data_retention_time_in_days of 1 or less.
```

Once a build has made the table permanent, the apply after the build sets the declared days, in the same `fluid apply --mode amend-and-build` (see [The apply after a build](#the-apply-after-a-build)). A build that `fluid apply` did not run still needs a `fluid apply` after it.

When Snowflake refuses the value all the same (an account that is not on Enterprise Edition, for one), the failure says why and names the table by its resource address, since Snowflake's message does not name it:

```text
💡 Suggestions:
  • Snowflake refused a Time Travel retention of 7 days on snowflake_table.library_loans_SHELF_DB_LENDING_LOANS (binding.properties.data_retention_time_in_days). More than 1 day needs Enterprise Edition or higher, and a transient table keeps at most 1 day: dbt builds a table model as a transient table unless the model sets transient: false. Declare data_retention_time_in_days of 0 or 1, or, on Enterprise Edition, make the table permanent: add +transient: false to the dbt model that builds it (a project fluid generate transformation writes from now on has it on a model it points at the declared table).
```

The suggestion is for a retention of more than 1 day on a `snowflake_table` or a `snowflake_iceberg_table` of the module. For an Iceberg table, which is never transient, it names the edition alone and ends `Declare data_retention_time_in_days of 0 or 1 on another edition.` It comes with the other suggestions of the failure (see [When an object already exists](#when-an-object-already-exists)).

### A dbt project that builds a permanent table

`fluid generate transformation` pins `transient: false` on a model it points at a table that declares more than 1 day, in the model's `config` of the `schema.yml` it writes (in the `config` of the model's one version when the expose declares a `contract.version`):

```yaml
models:
- name: loans
  config:
    access: public
    database: SHELF_DB
    schema: LENDING
    alias: LOANS
    pre_hook:
    - '{{ fluid_check_declared_relation(this) }}'
    transient: false
```

It pins only a model it points at the declared table (a name dbt can address unquoted). A project that `fluid generate transformation` wrote before this change does not have the line: add `+transient: false` to the model by hand. Generating the project again into its directory is refused unless you pass `--overwrite`, and `--overwrite` replaces the project's files, edits included, so it is a way to set the line only when nobody edited the project. A permanent table also has Snowflake's 7 days of Fail-safe, which a transient table does not, so it costs more storage.

### What a rebuild costs and reaches

When a dbt build of the contract writes a plain table (not an Iceberg table) that declares more than 1 day with a model (inline SQL does not count), the plan prints a note with what each rebuild costs and how far back `AT` and `BEFORE` reach:

```text
  note: exposes[loans] keeps 7 days of Time Travel, and the dbt build loans_model rebuilds its table with CREATE OR REPLACE: its model must build a permanent table, so add +transient: false to the dbt model that builds it (a project fluid generate transformation writes from now on has it on a model it points at the declared table). Each rebuild keeps the replaced table for 7 days of Time Travel plus 7 days of Fail-safe, which Snowflake bills as storage, and AT or BEFORE reach back only to the last rebuild: an earlier version comes back by renaming the table, then UNDROP TABLE. An incremental model keeps Time Travel across its runs.
```

On a test account, two rebuilds of a permanent model left two dropped versions in `SHOW TABLES HISTORY`, each with the declared retention. `AT` and `BEFORE` to a time before the last rebuild failed with `000707`, and renaming the table, then `UNDROP TABLE`, brought the earlier version back.

### The apply after a build

A build that creates the table again with `CREATE OR REPLACE` gives it its schema's retention, whether the table is transient or not (measured: 7 days before a dbt build, 1 after). So the apply after the build sets the declared days again. `fluid apply --mode amend-and-build` and `replace-and-build` run that apply themselves (see [Governance after a build](#governance-after-a-build)), and when an expose declares a retention, the line printed before it names the retention:

```text
  A build on Snowflake can recreate a table with CREATE OR REPLACE, which drops its grants, masking policies, row access policy, tags and data metric functions and resets its Time Travel retention: applying them again.
```

The data-loss gate still applies to that apply, and when a retention is declared, a refusal names it among what a recreated table loses. A build that `fluid apply` did not run needs a `fluid apply` after it, and until then the `time_travel` row of `fluid verify` fails whenever the table keeps another number of days than the contract declares.

### The role that runs the apply

The role `fluid apply` runs as must own the tables a build recreates, or inherit the role the build ran as. A table owned by a role it neither owns nor inherits cannot be read by the module, so the whole module fails on that table with Snowflake's `003041`, its grants, masks and tags too and not only its retention. The failure carries the suggestion shown under [When an object already exists](#when-an-object-already-exists): grant the role that owns the table to the role `fluid apply` runs as, then run `fluid apply` again. On a test account the change applied once that role was granted.

### Reading it back

`fluid verify` adds a `time_travel` row to an expose that declares the property. It reads the `retention_time` that `SHOW TABLES` gives the table and compares it with the declared days (see [The `time_travel` row](../cli/verify.md#the-time-travel-row)).

### Time Travel limits

- **Standard Edition was not tested.** More than 1 day needs Enterprise Edition or higher. The suggestion for a refused retention answers the `001008` error measured on a transient table, which names the edition as one cause. If Snowflake words the refusal differently on Standard Edition, the failure shows Snowflake's message without the suggestion.
- **A non-owner that holds only `SELECT` was not measured.** The role `fluid apply` runs as must own the table or inherit its owner. Only a role with no privilege on the table was tested.
- **The first apply reads the kind at apply time.** When the module creates the schema, a first apply reads the table's kind once the schema exists, so the plan shows the retention as known after apply.
- **A module applied by hand prints no plan note.** A module from `fluid generate iac` that you apply with `tofu apply` says nothing about a transient table. `fluid verify` still reports it.
- **The read records a table of the same name in another case.** `SHOW TABLES LIKE` ignores case, so the read also records, in the state and the saved plan, a table of the same name in a different case in that schema (its comment, owner and size). The applying role can already see that table.
- **`fluid verify` takes plain names only.** It checks the database, schema and table names before it connects, and a name that is not a letter or an underscore followed by letters, digits and underscores ends the expose with an error and no `time_travel` row. The apply handles such a name: a table named `READER'S_LOANS`, made transient outside forge, was read and left at 1 day, and the plan said so.

The retention, the transient handling and the verify row were checked live against a Snowflake Enterprise Edition test account, through the real `fluid` CLI. A plain table keeping 7 days, one keeping 0 and an Iceberg table in Snowflake's own catalog keeping 3 each read back as declared in `SHOW TABLES`, with a second plan that changed nothing and a passing `fluid verify`. A retention changed outside forge failed `fluid verify`, was planned as one change and was set again by the next apply. A table an earlier build left transient was left alone before the build and set to 7 days after it, in one `--mode amend-and-build` apply. A model that keeps building a transient table kept 1 day, with the plan saying why and `fluid verify` failing with the transient reason. A table that another role owned stopped the apply with `003041`, and the change applied once that role was granted to the applying role.

## Row expiry

*(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* On a Snowflake table, `lifecycle.expire: true` makes Snowflake delete the rows older than `lifecycle.retention`. Through 0.55.0 `expire` did nothing on Snowflake.

::: warning This deletes rows
A contract that already says `lifecycle.expire: true` on a Snowflake table starts deleting rows on the first `fluid apply` that passes `--allow-data-loss`, minutes after the apply. Check your Snowflake contracts for `expire: true`, and your pipelines for `--allow-data-loss` and `ALLOW_DATA_LOSS=true`, before you upgrade. Such a contract also needs `binding.location.partitionBy`, or `fluid validate` now refuses it.

To keep every row, remove both `expire` and `binding.location.partitionBy`. The `--allow-data-loss` check is `fluid apply`'s: a module that `fluid generate iac` writes attaches the policy when you apply it with `tofu`, with no check.
:::

```yaml
exposes:
  - exposeId: loans
    kind: table
    lifecycle:
      retention: P30D
      expire: true
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        database: LIBRARY
        schema: LENDING
        table: LOANS
        partitionBy: [returned_on]
    contract:
      schema:
        - name: loan_id
          type: string
        - name: returned_on
          type: date
```

`fluid apply` writes a storage lifecycle policy named `FLUID_EXPIRY_<TABLE>_<COLUMN>_<hash>` and attaches it to the table. Snowflake runs it first within minutes of the apply that attaches it, then about once a day, on serverless compute billed as `STORAGE_LIFECYCLE_POLICY_EXECUTION`. A large first deletion can take several runs. While a run is active, Snowflake locks `UPDATE`, `DELETE` and `MERGE` on the table, so a build that runs then can be held up. Snowflake's [storage lifecycle policies](https://docs.snowflake.com/en/user-guide/storage-management/storage-lifecycle-policies) page lists its other limits, such as replicated copies, where the policy does not run. `fluid plan --tofu` and `fluid apply` print what each policy deletes, when and at what cost. A plain `fluid plan` does not.

### Which rows are deleted

- **The column.** `binding.location.partitionBy` names one `DATE` or `TIMESTAMP` column of the expose's schema (`TIMESTAMP_NTZ`, `TIMESTAMP_LTZ` or `TIMESTAMP_TZ`), in a list of one, spelled as the schema spells it.
- **The days.** `retention` is counted in whole days as for S3 and BigQuery: a year is 365 days, a month 30, and a part of a day rounds up, so `PT1H` keeps a day and `P1Y` can be a day short of a calendar year.
- **A `DATE` column** loses the rows dated more than that many days before today.
- **A `TIMESTAMP` column** loses the rows older than that many days times 24 hours.
- **A `TIMESTAMP_NTZ` value** is read in the account's time zone, and a `DATE` boundary is the account's date.
- **A row whose column is NULL** is never deleted.

Snowflake does not apply the policy to a clone of the table ([CREATE ... CLONE](https://docs.snowflake.com/en/sql-reference/sql/create-clone)), so a clone keeps the rows the table deletes.

### What needs `--allow-data-loss`

The first attachment, a shorter `retention` and another column delete rows that stayed before, so without the flag the apply is refused before it changes anything:

```text
❌ opentofu_data_loss_gate  [ERR_OPENTOFU_DATA_LOSS_GATE]
  error: plan changes existing data in place ("LIBRARY"."LENDING"."LOANS": a storage lifecycle policy is attached, and it starts deleting the rows it matches on its first run, minutes after the apply); ...
```

`fluid plan --tofu` says ahead that the apply will refuse it. A longer `retention`, or removing `expire`, deletes nothing and needs no flag. To stop deleting, remove both `expire` and `binding.location.partitionBy`, and apply: the policy is taken off the table. Rows are deleted until that apply has succeeded. The apply takes the policy off only when it reads the OpenTofu state that attached it: the same state backend and `--env`, and for local state the same working folder. With another state it can succeed and leave the policy, and `fluid verify` does not look for one on a table that no longer says `expire`. As the table's owner, `ALTER TABLE <database>.<schema>.<table> DROP STORAGE LIFECYCLE POLICY` takes it off by hand. With `partitionBy` left in place `fluid validate` and `fluid apply` refuse the contract, and the policy stays on the table. One limit: a saved plan that makes `retention` longer can shorten a period that someone made longer still on Snowflake after the plan was saved.

### A table built again, or a policy taken off

A build that recreates the table with `CREATE OR REPLACE` drops the policy, and nothing is deleted until it is back.

- The apply after the build (`--mode amend-and-build` or `replace-and-build`) attaches the same policy again without the flag, when the plan shows that the table had it and was made again since. Otherwise it is refused and says to run `fluid apply --allow-data-loss`.
- After a build run outside `fluid apply`, the next `fluid apply` puts the policy back the same way.
- A policy that someone detached by hand does not come back without the flag, since rows may have been kept on purpose since. The exception: when the table is also made again before that apply (a build outside fluid, a restore), the plan looks like a rebuild and the policy comes back without the flag. To keep rows, remove `expire` and `partitionBy`.
- When the apply after a build fails part way, the next `fluid apply` may need `--allow-data-loss`.
- When a build leaves the table without the age column, the apply after it still puts grants, masks and row filters back. Snowflake refuses the policy, no row is deleted, and the run fails naming the column.

### A new age column

When the age column is new, or changes type, in the same change, and the build has not made it so yet, the apply stops before `tofu apply`, with or without the flag:

```text
❌ opentofu_new_column_gate  [ERR_OPENTOFU_NEW_COLUMN_GATE]
  error: the apply stops before tofu apply, so every table, view, grant, quality rule and expiry stays as it is: table LIBRARY.LENDING.LOANS has no column RETURNED_ON yet, read by exposes[loans] binding.location.partitionBy. Only the build adds a column or changes its type, and it runs after this apply
```

Two applies go on past this stop, as for other readers: see [A new column and what reads it](#a-new-column-and-what-reads-it). Otherwise let the build make the column first: run `fluid apply --mode amend-and-build` with `expire` and `partitionBy` left out, then add them. When the expiry moves from one column to another, they may instead keep naming the old column for that run. By default an incremental dbt model keeps a column's type until it is built in full (`--mode replace-and-build`).

### Getting rows back

A deleted row stays readable with `AT` and `BEFORE` for the table's Time Travel retention, which Snowflake sets to 1 day by default, back to the table's last rebuild. For rows deleted before a rebuild, bring the replaced table back first (rename the current one, then `UNDROP TABLE`), as in [What a rebuild costs and reaches](#what-a-rebuild-costs-and-reaches), and copy from it. With a retention of 0 days nothing can be read back. After Time Travel a permanent table still has Snowflake's [Fail-safe](https://docs.snowflake.com/en/user-guide/data-failsafe), which only Snowflake Support can use; getting expired rows from it was not tested.

First copy the table as it was before the rows were deleted. Snowflake applies no storage lifecycle policy to the copy ([CREATE ... CLONE](https://docs.snowflake.com/en/sql-reference/sql/create-clone)), so it holds them after the retention has passed:

```sql
CREATE TRANSIENT TABLE LIBRARY.LENDING.LOANS_EARLIER
  CLONE LIBRARY.LENDING.LOANS AT (TIMESTAMP => '2026-12-24 08:00:00 +00:00'::TIMESTAMP_TZ);
```

Then stop the policy, or its next run deletes the rows again: remove `expire` and `binding.location.partitionBy`, or set a `retention` long enough for the rows, and apply. Last, put back what is missing:

```sql
INSERT INTO LIBRARY.LENDING.LOANS
SELECT * FROM LIBRARY.LENDING.LOANS_EARLIER AS earlier
WHERE NOT EXISTS (SELECT 1 FROM LIBRARY.LENDING.LOANS AS kept WHERE kept.LOAN_ID = earlier.LOAN_ID);
```

- Pick a time just before a run that deleted the rows. `INFORMATION_SCHEMA.STORAGE_LIFECYCLE_POLICY_HISTORY` lists the runs of the last 14 days.
- The copy holds only what the table had at that time. Rows that arrived later and went in a later run need a copy from just before that run.
- When that run is older than the retention, take the earliest time still inside it.
- Rows removed on purpose since the chosen time come back too.
- Match on a key that is unique and never NULL, as `LOAN_ID` must be here. Otherwise a deleted row that shares its key with a kept one is left out, and rows with no key are added twice.
- Run the statements as a role that reads the table without masks or row filters. Otherwise it copies masked values back, or leaves rows out.
- Drop `LOANS_EARLIER` when you are done.

### What `fluid verify` reports

For an expose that says `expire: true`, `fluid verify` checks the table's storage lifecycle policy (`storage_lifecycle`): its name, column, body and status against the contract. A missing or different policy is a CRITICAL mismatch, and a policy that cannot be read is an error. A missing one reads `no storage lifecycle policy is attached to LOANS, so no row older than 30 days is deleted (a build that creates the table again drops it)`. Run it as a role that owns the table and holds `OWNERSHIP` or `APPLY` on the policy, such as the role that ran the apply: `POLICY_REFERENCES` does not show the policy to other roles.

### The role, and failed applies

The role `fluid apply` runs as needs `CREATE STORAGE LIFECYCLE POLICY` on the schema, and `OWNERSHIP` of the table or the account's `APPLY STORAGE LIFECYCLE POLICY`. A failed `tofu apply` on a policy gets a suggestion for what Snowflake refused: another policy already on the table (003549), a column of another type (003554), a temporary table (510803), a policy still in use (003531) or a missing privilege (003001).

### What `fluid validate` refuses

`expire: true` is refused on a view or an Iceberg table; without `retention`, or with a zero period; without `partitionBy`, or with a column that is not one `DATE` or `TIMESTAMP` column of the schema; and on a table that two exposes expire differently, or that one expires and another keeps. For example:

```text
exposes[loans].lifecycle.expire is true and exposes[loans].binding.location.partitionBy names no column, so the policy has no age to read. Name one DATE or TIMESTAMP column of the schema, for example partitionBy: [RETURNED_ON].
```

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

The Snowflake module maps `cluster_by` from `binding.properties` to the table and, since 0.51.0, `comment`. *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* It maps `data_retention_time_in_days` as well (see [Time Travel retention](#time-travel-retention)). `cluster_by` takes a list of columns:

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

*(since 0.51.0, [forge-cli #1357](https://github.com/Agenticstiger/forge-cli/pull/1357))* `fluid validate`, `fluid plan` and `fluid apply` refuse a key under `binding.properties` that forge neither maps nor reads (it reads `table` and the connection settings `account`, `database`, `role`, `schema` and `warehouse`), `table_type`, `data_retention_time_in_days` and `change_tracking` among them, since the table would be created without it. Remove the key or fix its spelling, and set the property on the table with your own tooling. Through 0.50.x those keys passed validation and were not emitted. *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* `data_retention_time_in_days` is no longer one of them: it is applied, and a value that cannot be applied is refused with the reason (see [What is refused](#what-is-refused)). `table_type` and `change_tracking` are still refused.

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

*(since 0.56.0, [forge-cli #1566](https://github.com/Agenticstiger/forge-cli/pull/1566))* `location.bucket` is the name of a bucket, not an address: `s3://lake`, `lake/` or `lake/raw` is refused, with the name to write. A volume that exists with a slash after its bucket would move: to leave it, also write the address the message gives in `location.warehouse`. Where the address had a folder, put it at the start of `location.path`; a bucket written as `lake/` has none.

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
