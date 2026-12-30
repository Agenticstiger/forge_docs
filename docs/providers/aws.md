# AWS Provider

Deploy data products to Amazon Web Services (S3, Glue, Athena, Lake Formation) with the same contract and CLI commands you use for the other providers.

**Docs Baseline:** CLI `0.54.0`, released on 23 December 2026. A part marked *(since …)* names the release that added it, and a part marked *on forge-cli `main`* is not in a release yet.<br>  <!-- cli-version: historical -->
**`fluid apply` creates:** S3 buckets and bucket policies, Glue databases and tables, protected views for masked columns, Lake Formation registrations, grants, tags and data cells filters, KMS keys and S3 lifecycle rules. Depending on the contract it also creates Kinesis streams, Redshift Serverless compute and external schemas, Glue Schema Registry subjects, Glue table optimizers, the jobs of [Spark builds](../advanced/spark-iceberg-aws.md), and the Lambda, Step Functions, EventBridge and S3 notification resources that `orchestration.tasks` names<br>
**`fluid verify` reads:** Glue, Athena, S3, KMS, Lake Formation

> **Why it matters**
> Set `binding.platform: aws` with a `format` and a `location`, and `fluid apply` emits an OpenTofu module for S3, Glue and Lake Formation. Athena queries the Glue table it creates.

<CliCast
  src="/forge_docs/demos/aws-quickstart.svg"
  title="AWS quickstart — S3 + Glue + Athena"
  caption="Same Customer 360 contract as the local quickstart, with its binding edited for aws. S3 bucket provisioned, Glue catalog created, Athena able to query it, from one fluid apply."
  width="920"
  insight="One contract, S3 + Glue + Athena, no console clicks in the recording. | The S3 bucket, Glue database, and Glue table are provisioned by fluid apply from the contract. | The same contract retargets to GCP or Snowflake by editing only its binding."
/>

::: warning Which schema version
Examples on this page use `fluidVersion: "0.7.5"`, a stable schema. The fields marked **0.7.6** (`binding.encryption`, `exposes[].lifecycle.expire`, `lakeFormation.bucketPolicy`, `binding.principals`) exist only in the 0.7.6 schema and later, so a contract that uses them declares `fluidVersion: "0.7.6"`. Under `0.7.5`, `fluid validate` rejects each of them with `Additional properties are not allowed`.

Orchestration guidance prefers `fluid generate schedule --scheduler airflow` over the older `fluid generate-airflow`.
:::

---

## Overview

The AWS provider turns a FLUID contract into cloud resources.

*(from 0.27.0)* Redshift is part of this provider, not a provider of its own: a contract whose `builds[].execution.runtime.platform` is `redshift` is served by `aws`, and `--provider redshift` exits 2 with `Provider 'redshift' was retired: Redshift is part of the aws provider; use --provider aws`. `binding.platform: redshift` was never valid in any schema; bind to `aws`.

- **Plan and apply**: S3 buckets, Glue databases and Glue tables. No Athena workgroup is created: Athena queries run in a workgroup you already have, and `fluid verify` uses `primary` unless you pass `--athena-workgroup` or set `FLUID_ATHENA_WORKGROUP`.
- **Lake Formation governance** — location registration, principal grants, column-limited grants, LF-tags (TBAC), row filters and the bucket policy that goes with the grants. See [Lake Formation](#lake-formation).
- **Column restrictions**: in `policy.authz.columnRestrictions`, `access: deny` becomes each Lake Formation grant's excluded columns, and `access: mask` *(0.7.6)* a protected Glue view that returns the column masked. See [Column restrictions](#column-restrictions).
- **Encryption and retention** *(0.7.6)*: SSE-KMS as the bucket default, with a key forge creates (`kms: product`) or one you name, and an S3 lifecycle rule. See [Encryption at rest and retention](#encryption-at-rest-and-retention).
- **Masking at landing** — the DuckDB runner treats `policy.privacy.masking` columns before they reach S3. See [Masking at landing](#masking-at-landing).
- **Verification** — `fluid verify` reads Glue, runs an Athena `COUNT(*)` and checks the governance above on the live account. See [Verify on AWS](#verify-on-aws).
- **Sovereignty validation** — region allow and deny lists are enforced before deployment. See [Data Sovereignty](#data-sovereignty).
- **IAM policy compilation** — `fluid policy-compile` writes IAM bindings from `accessPolicy`, as advisory output only. See [accessPolicy on AWS](#accesspolicy-on-aws).
- **Scheduling** *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* `fluid apply` creates no AWS schedule that runs a product's builds. (An always-on streaming [Spark build](../advanced/spark-iceberg-aws.md) is different: `fluid apply` starts its job, and `fluid apply --mode reconcile` keeps it running.) Schedule the product with an engine that runs it: `airflow` for an Airflow you run, through `fluid generate schedule`, or `dagster` or `prefect`, with a job of yours that runs `fluid apply --mode amend-and-build`. *(since 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* `fluid generate schedule` writes no Dagster or Prefect code for AWS builds; *(since 0.56.0)* for AWS `orchestration.tasks` it does, see [Scheduling without Airflow](#scheduling-without-airflow). With `airflow`, leave `orchestration.schedule` out of the contract and let `builds[].execution.trigger` drive the DAGs, because `orchestration.schedule` asks AWS for an MWAA environment and is refused. You can also run `fluid apply --mode amend-and-build` on that cadence from CI. A schedule or trigger that would need AWS to run the product is refused. See [Scheduling on AWS](#scheduling-on-aws).

## Working example: Bitcoin price tracker

This contract passes `fluid validate --strict` on CLI `0.53.0`. Its read access is Lake Formation grants on the binding, and one of the two grantees has two columns restricted from it.

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: crypto.market_data.bitcoin_prices_aws_v1
name: Bitcoin Price Tracker (AWS Athena)
description: >
  Bitcoin price data on S3, cataloged in Glue and queried through Athena.
domain: Market Data

metadata:
  layer: Gold
  owner:
    team: data-engineering

# The binding's region must be one of these. With enforcementMode: strict,
# a region written as an {{ env.* }} placeholder fails `fluid validate`.
sovereignty:
  jurisdiction: "EU"
  dataResidency: true
  allowedRegions:
    - eu-central-1
    - eu-west-1
  enforcementMode: strict

exposes:
  - exposeId: bitcoin_prices_table
    title: Bitcoin Price Feed
    version: "1.0.0"
    kind: table

    binding:
      platform: aws
      format: parquet
      location:
        database: crypto_data
        table: bitcoin_prices
        bucket: "{{ env.S3_BUCKET }}"
        path: data/bitcoin/prices/
        region: eu-west-1

      # On AWS, who may read the table is declared here, as Lake Formation
      # grants. accessPolicy is not written to AWS.
      governance:
        lakeFormation:
          registerLocation: true
          grants:
            - principal: "arn:aws:iam::{{ env.AWS_ACCOUNT_ID }}:role/data-analyst"
              permissions: [SELECT]
            - principal: "arn:aws:iam::{{ env.AWS_ACCOUNT_ID }}:role/intern"
              permissions: [SELECT]

    policy:
      classification: Internal
      authn: iam
      authz:
        readers:
          - "arn:aws:iam::{{ env.AWS_ACCOUNT_ID }}:role/data-analyst"
          - "arn:aws:iam::{{ env.AWS_ACCOUNT_ID }}:role/intern"
        columnRestrictions:
          - principal: "arn:aws:iam::{{ env.AWS_ACCOUNT_ID }}:role/intern"
            columns: [market_cap_usd, volume_24h_usd]
            access: deny

    contract:
      schema:
        - name: price_timestamp
          type: timestamp
          required: true
          description: UTC timestamp when the price was recorded
        - name: price_usd
          type: decimal(18,2)
          required: true
          description: Bitcoin price in USD
        - name: market_cap_usd
          type: decimal(20,2)
          required: false
          description: Total market capitalization in USD
          sensitivity: internal
        - name: volume_24h_usd
          type: decimal(20,2)
          required: false
          description: 24-hour trading volume in USD
          sensitivity: internal

# A placeholder for your own ingest code in ./runtime. This page does not
# ship that script.
builds:
  - id: bitcoin_price_ingestion
    description: Fetch Bitcoin prices from the CoinGecko API
    pattern: hybrid-reference
    engine: python
    repository: ./runtime
    properties:
      model: ingest
    execution:
      trigger:
        type: manual
      runtime:
        image: python:3.11-slim
        dependencies: [boto3, requests, pyarrow]
        env: [AWS_REGION, S3_BUCKET]
    outputs:
      - bitcoin_prices_table
```

Set the two placeholders, validate, and review the module `fluid apply` would run:

```bash
export S3_BUCKET=my-fluid-data-bucket AWS_ACCOUNT_ID=123456789012

fluid validate contract.fluid.yaml --strict
fluid generate iac contract.fluid.yaml --provider aws --out ./review
```

```text
✅ Valid FLUID contract (schema v0.7.5)
...
Wrote OpenTofu module: ./review/main.tf.json  (provider: aws, 7 resources)
```

`fluid validate` keeps `{{ env.* }}` placeholders literal. `fluid generate iac` and `fluid apply` resolve them before they write the module. A variable that is unset or empty is an error: both commands stop and name each such variable and the fields that use it, so set both before you generate or apply.

### Infrastructure created

The seven resources the example above produces:

| Resource | Comes from | Details |
|----------|------------|---------|
| `aws_s3_bucket` | `location.bucket` | Created with `force_destroy = true`, so destroying it deletes the objects in it. |
| `aws_glue_catalog_database` | `location.database` | The Data Catalog database. |
| `aws_glue_catalog_table` | `location.table`, `contract.schema` | An external table over `s3://<bucket>/<path>`. A `parquet` table declares the Parquet input and output formats and `ParquetHiveSerDe`, which is what lets Athena read it. |
| `aws_lakeformation_resource` | `registerLocation: true` | Registers `arn:aws:s3:::<bucket>/<path>` with the Lake Formation service-linked role. |
| `aws_lakeformation_permissions` (two) | `grants[]` | One for each of the two principals. The `intern` grant is `table_with_columns` with the two restricted columns excluded. |
| `aws_s3_bucket_policy` | `grants[]` with an `arn:` principal | Plan-time `count`: zero unless a grantee is in another AWS account. See [Bucket policy](#bucket-policy). |

Declaring more fields adds resources: the [Lake Formation](#lake-formation) fields add `aws_lakeformation_lf_tag`, `aws_lakeformation_resource_lf_tags` and `aws_lakeformation_data_cells_filter`, and the [0.7.6 fields](#encryption-at-rest-and-retention) add `aws_kms_key`, `aws_kms_alias`, `aws_s3_bucket_server_side_encryption_configuration` and `aws_s3_bucket_lifecycle_configuration`.

The module also looks up the caller's account (`data.aws_caller_identity`) whenever a Lake Formation, KMS or `{account}-fluid-data` bucket reference, a Spark build, Glue table maintenance or a custom AWS endpoint needs it.

*(since 0.56.0)* A table that forge only maintains is looked up, not declared: its bucket, database and table stay with the team that owns them. See [A table forge does not write](../advanced/spark-iceberg-aws.md#a-table-forge-does-not-write).

::: tip Athena can read the table
Since `0.16.2`, a `parquet` Glue table carries `MapredParquetInputFormat`, `MapredParquetOutputFormat` and `ParquetHiveSerDe`. Before that, the table had no storage classes and Athena queries on it failed with `HIVE_UNSUPPORTED_FORMAT`. A table created by `0.16.1` or earlier declares them after a re-apply with a current CLI. Iceberg and the other formats are emitted without these classes.
:::

After the build lands data under the table's prefix, query it in Athena:

```sql
SELECT price_timestamp, price_usd
FROM crypto_data.bitcoin_prices
ORDER BY price_timestamp DESC
LIMIT 5;
```

The Glue table exists, empty, as soon as `fluid apply` finishes; it has rows once a build has written objects under `data/bitcoin/prices/`.

### Column types

*(since 0.27.0, [forge-cli #793](https://github.com/Agenticstiger/forge-cli/pull/793))*

Each column of `contract.schema` is written to the Glue table as a Hive type. Every contract type is classified once, as one of three:

- **Exact.** The Hive type holds every value the declared type does.
- **Warned.** Glue has no such type, so the column is written as `string` and `fluid validate` warns. `--strict` turns the warning into a failure.
- **Refused.** There is no faithful form. `fluid validate`, `fluid generate iac` and `fluid apply` refuse with an `unsupported_binding` error of kind `column-type`.

One function decides for `fluid validate`, `fluid generate iac` and `fluid apply`, so a contract that passes `fluid validate` cannot fail `fluid generate iac` on a type. The type name is matched in lower case, and a parenthesised length is ignored, so `varchar(255)` is `varchar`. A binding that gets no Glue table is not checked: one with no `location.database` and `location.table`, or an Iceberg table that lives in another catalog.

| Contract type | Glue (Hive) type |
|---|---|
| `string`, `str`, `text`, `varchar`, `varchar2`, `nvarchar`, `char`, `nchar`, `character`, `clob`, `uuid`, `uniqueidentifier`, `guid`, `enum` | `string` |
| `tinyint` | `tinyint` |
| `smallint`, `int2`, `int16`, `year` | `smallint` |
| `int`, `integer`, `int4`, `int32`, `mediumint`, `serial` | `int` |
| `bigint`, `int8`, `int64`, `long`, `longint`, `bigserial` | `bigint` |
| `float`, `float4`, `float32`, `real` | `float`; `float(n)` with n over 24 is `double` |
| `double`, `double precision`, `float8`, `float64` | `double` |
| `boolean`, `bool`, `bit` (`bit(1)`) | `boolean` |
| `date` | `date` |
| `timestamp`, `datetime`, `datetime2`, `smalldatetime`, `timestamptz`, `timestamp_tz`, `timestamp_ltz`, `timestamp_ntz`, `timestampntz`, `timestamp with time zone`, `timestamp without time zone` | `timestamp`. Hive has no zone-aware timestamp, so the zone-aware types keep the UTC instant and not the offset |
| `binary`, `bytes`, `varbinary`, `blob`, `bytea`, `raw` | `binary` |
| `money` | `decimal(19,4)` |
| `decimal(p,s)`, `numeric(p,s)`, `dec(p,s)`, `number(p,s)` | `decimal(p,s)`, written without spaces, for p from 1 to 38 and s no larger than p. A bare `decimal`, `numeric`, `dec` or `number` is `decimal(38,9)` |
| `struct` with `fields` (0.7.7) | `struct<a:string,b:int>`; a nested field takes the types listed under [Nested columns](#nested-columns) |
| `array` with `element` (0.7.7) | `array<string>` |
| `map` with `key` and `value` (0.7.7) | `map<string,string>`. The key must be a required string |

**Warned.** `json`, `jsonb`, `variant`, `super`, `time`, `interval` and `bignumeric` have no Hive form but keep their value as text, so they are written as `string` and `fluid validate` warns:

```text
expose '<exposeId>': column '<column>' is declared 'json', which Hive has no json type for; it is written as 'string'. Declare string to store the text on purpose; this warning then goes away.
```

**Refused.**

- `array`, `struct`, `map`, `object`, `record` and `row`, and `array(string)` and the like, written bare. Glue holds them only with element or field types, and a contract before 0.7.7 cannot declare those. On a 0.7.7 contract, a column that declares its `fields`, `element`, or `key` and `value` is exact (see [Nested columns](#nested-columns)); one that declares none is still refused, and `object` is refused either way.
- `bit(n)` with n over 1, which is a bit string, and Hive has none.
- `geography`, `geometry`, `geom` and `point`. Which encoding a spatial value takes, WKT text or WKB bytes, is the writer's to say; declare `string` (WKT) or `binary` (WKB), whichever the data holds.
- `hll`, an engine-specific sketch with no Hive column type. Declare `binary` to store its bytes.
- A decimal Hive rejects: a precision over 38 or 0, or a scale over the precision.
- A type no table maps, and a type whose parameters are not ASCII.

One refusal names the expose, every column it cannot hold with its declared type and why, and the fix:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: column-type
  error: expose '<exposeId>': AWS Glue cannot hold its columns as declared: '<column>' is declared 'array', which Glue holds only with its element or field types, and none is declared (fields, element, or key and value need contract 0.7.7 or later).
  remediation: ["Column '<column>': Declare the type's fields, element, or key and value (contract 0.7.7 or later), or declare json or string."]
```

### Nested columns

*(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* A 0.7.7 contract declares a nested column with `fields` (a `struct`), `element` (an `array`), or `key` and `value` (a `map`), up to 32 levels deep. Glue holds the declared column as a Hive nested type:

```yaml
fluidVersion: "0.7.7"
# ...
    contract:
      schema:
        - name: customer
          type: struct
          fields:
            - name: name
              type: string
            - name: age
              type: integer
        - name: tags
          type: array
          element:
            type: string
        - name: attrs
          type: map
          key: {type: string, required: true}
          value: {type: string}
```

`fluid generate iac` writes these columns into the table's `storage_descriptor`:

```json
{"name": "customer", "type": "struct<name:string,age:int>"}
{"name": "tags", "type": "array<string>"}
{"name": "attrs", "type": "map<string,string>"}
```

A nested field takes a smaller set of types than a top-level column: `string` (or `str`, `text`, `varchar`), `int` (`integer`, `int32`), `long` (`int64`, `bigint`), `float` (`float32`), `double` (`float64`), `boolean` (`bool`), `binary` (`bytes`), `date`, `timestamp` (`datetime`, `timestamptz`, `timestamp_ltz`, and `timestamp(p)` or `timestamp_ltz(p)` with p from 0 to 6), `decimal(p,s)`, `struct` (`record`, `row`), `array` and `map`. Any other nested type, such as `smallint`, `json` or `varchar(255)`, is refused.

A map key that is not a required string is refused with kind `column-type`, as are other nested types Glue cannot hold. On a `gcp` BigQuery table the declared shape is written too, with limits of its own: see [Nested columns](./gcp.md#nested-columns). Without `fluidVersion: "0.7.7"` the schema rejects the `fields`, `element`, `key` and `value` keys.

::: warning A table an earlier release applied changes in place
Through 0.26.0 the Glue emitter mapped 22 type names and wrote every other one as `string`. That was 47 of the 79 types the schema admits, among them `smallint`, `tinyint`, `int2`, `int4`, `int8`, `real`, `money`, `bit`, `year`, `datetime2`, `timestamptz`, `varbinary` and `blob`, and every array, struct, map, object, record and row. A table an earlier release applied has `string` columns where the table above now has a Hive type, so the next `fluid apply` changes those column types in place, for example `string` to `smallint`.

Parquet files written under the old schema, by an Athena `INSERT` or `CTAS` or by dbt, hold strings. After `string` to `smallint`, Athena fails every read of them until they are rewritten. Reverting the column type in the contract restores reads. An in-place type change is an update and not a delete, so the data-loss gate used to let it through. It now holds `fluid apply`, and its `--dry-run`, until you pass `--allow-data-loss`, and it names each table and each `column: old -> new`; see the [OpenTofu data-loss gate](../cli/apply.md#opentofu-data-loss-gate). A difference in spacing alone, such as `decimal(10, 2)` and `decimal(10,2)`, is no change, and an added or removed column does not trip the gate.

Until that apply, `fluid verify` and `fluid diff` compare the live table with the new mapping and report the mismatch on those columns: CRITICAL from `verify`, drift from `diff`. `verify`'s "require table recreation" wording is wrong for them, because a re-apply updates the column in place. A consumer that compares these columns as strings (`small = '5'`) may need changes.
:::

### Partitioned Glue tables

*(since 0.33.0, [forge-cli #996](https://github.com/Agenticstiger/forge-cli/pull/996))*

`binding.location.partitionBy` partitions the Glue table that the emitter writes for a Hive file format (`parquet`, `csv` or `json`). Through 0.32.0 the key never reached the table, and `binding.properties.cluster_by` was read by nobody on AWS: both passed `fluid validate --strict` and were dropped. In 0.33.0:

```yaml
binding:
  platform: aws
  format: parquet
  location:
    database: shop
    table: events
    bucket: my-bucket
    path: data/events/
    partitionBy: [event_date, country, shard]
```

The columns of this example are `event_date` (a `date`), `country` (a `string` with an `enum` rule of `DE | FR | IT`) and `shard` (an `integer` with a `range` rule of `between 0 and 7`), each `required: true`.

- **Partition keys.** The `partitionBy` columns become the table's `partition_keys`, in order, and leave its `columns`, because Glue refuses a column in both. Each key is a declared, top-level column of a string, integer, date or boolean type, named in lower case, because Hive keeps partition names in lower case and Athena looks for `<name>=<value>/` paths. A key may not be named twice, and a table may not partition by every column.
- **Athena partition projection.** It is written when the contract gives every key's values, and the key is `required: true`, because a writer puts null keys under `__HIVE_DEFAULT_PARTITION__`, which a projection never reads.

  | Key | Projected as |
  | --- | --- |
  | A string key with an enum type, or a `validationRules` entry of type `enum` | `enum` of the values. They may hold letters, digits, `_`, `.` and `-` only: a writer escapes any other character in a path |
  | An integer with a `range` rule that has both bounds and whole numbers, such as `between 0 and 7` or `> 0 and < 8` (read as 1 to 7) | `integer` over the range. A one-sided or fractional range leaves the table unprojected |
  | A boolean | `enum` of `true,false` |
  | A date | `date`, by day, from `1970-01-01` to `NOW` |

  For the keys above, the table gets `projection.enabled`, `projection.country.type: enum` with `values: DE,FR,IT`, `projection.shard.type: integer` with `range: 0,7`, and the date projection. No `storage.location.template` is written: without one, Athena projects the Hive `<name>=<value>/` paths under `location`. A date key is read up to today (UTC), and `fluid validate` notes that a row dated later is not read until its day comes.
- **Without projection.** One key with no known values leaves the whole table unprojected, and `fluid validate` and `fluid apply` note why and that the partitions need registering:

  ```text
  exposes[events]: Glue table shop.events is partitioned by (event_id) without Athena partition projection, because event_id may be null (declare required: true). Its partitions need registering: Athena INSERT INTO and CTAS and Spark's saveAsTable/insertInto register theirs, and a duckdb build registers every partition under the table's location after it writes (facets.partition_registration of its run record says whether it did); after files written another way run MSCK REPAIR TABLE or ALTER TABLE ADD PARTITION, or declare the values to have Athena project them. A projection already on the live table may be kept, and the apply then names it: Athena uses it, not the registered partitions.
  ```
- **Changing the keys replaces the table.** Files laid out under other keys no longer read, so forge does not change partition keys on a live table in place. A `terraform_data` resource, named `<product id>_<database>_<table>_partitioning` with `_` for each other character (here `gold_shop_events_shop_events_partitioning`), holds the keys and the projection, and the table names it in `replace_triggered_by`. *(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476))* The resource ignores changes to the projection (`ignore_changes = ["input.projection"]`), so only the keys replace the table. A live table whose keys change, or that is partitioned for the first time, is replaced, and `fluid apply` refuses that without `--allow-data-loss`. Through 0.53.0 a change of the projection, such as a new `enum` value, replaces the table too. Dropping the keys is an update in place, which the data-loss gate also holds. Lake Formation grants on a replaced table are recreated with it.
- **A dropped `partitionBy` takes its projection with it.** *(since 0.56.0)* The `projection.*` parameters forge wrote are removed from the Glue table when the contract drops the partition keys, which still needs `--allow-data-loss`. Where the OpenTofu state does not show that forge wrote them, they are kept and named, and you delete them by hand. One set by hand in a form forge writes itself, on the same keys, cannot be told from forge's while the state records a projection, and is removed too. A plan that would remove anything else is refused (`table_projection_not_removed`). A `projection.*` left on a table whose keys an earlier release already dropped is not removed: set `projection.enabled` to `false` on the table.
- **A changed projection updates the table in place.** *(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476))* The table and its grants stay, and Athena reads the new partitions after the apply. More `enum` values, their order, and an integer range that holds the old one pass without a flag. Every other change can hide rows, so the [data-loss gate](../cli/apply.md#opentofu-data-loss-gate) holds it: a dropped value, a narrower range, a range written with leading zeros, another type, or projection turned on or off. The files stay in S3; Athena does not read those the new projection does not reach. A projection the contract stops declaring is kept in the first case below, and then nothing changes and the gate does not hold it.

  A table partitioned by an earlier release is not replaced by the upgrade. Where the contract declares its projection, `projection.*` parameters edited by hand are put back to it, and the apply waits for `--allow-data-loss` where that can hide rows, as removing an added value does, so a value added by hand belongs in the contract. Do not apply such a table with 0.53.0 or earlier after its projection changed in place: that release plans to replace it.
- **Parameters someone else set are kept.** *(since 0.54.0, [forge-cli #1476](https://github.com/Agenticstiger/forge-cli/pull/1476))* A partitioned table ignores, by key, the parameters forge writes and the ones AWS sets, such as a crawler's, except the projection's `projection.*` parameters, which follow the contract where it declares a projection. Any other parameter forge does not know, such as an `owner_team` that a person added, stays as well: when the plan would remove one, forge makes the plan again with that key in the table's `ignore_changes`. `fluid apply` and `fluid plan --tofu` name what they keep:

  ```text
    parameters:  kept as they are, not written by the contract: owner_team on shop.events
  ```

  *(since 0.54.0, [forge-cli #1482](https://github.com/Agenticstiger/forge-cli/pull/1482))* An Athena projection set by hand is kept and named the same way where the contract declares none, such as one of type `injected`, which a contract cannot declare. forge tells it from its own by the projection it has on record for the table, and is wrong in two cases:

  - **A projection forge wrote is kept, and the data-loss gate does not hold it**, when forge has no record of one: the table had none when 0.53.0 or earlier last made it, or when a later release first partitioned it, or the names of its keys changed since. Athena goes on reading the partitions it projects, but none outside them, even registered ones. To turn it off, set `projection.enabled` to `false` on the table.
  - **A projection set by hand waits for `--allow-data-loss`, which removes it**, when forge has a record of one and every key of this one is in the form forge writes: an `enum` of path-safe values on a string key, a `range` without leading zeros on an integer key, or forge's own settings on a date or boolean key. To keep it, declare every key's values in the contract, with `required: true`.

  `fluid diff` and `fluid verify --state-drift` plan the same way, so they do not report the removal of anything the apply keeps. A plan that would still remove one stops with `table_parameters_not_kept`, and nothing is applied. A saved plan holds the parameters as they were when `fluid plan --tofu` made it: one set after that is lost if the plan updates the table.

  When you run `tofu` yourself on a module from `fluid generate iac`, nothing makes the second plan. Add `parameters["owner_team"]` to the table's `ignore_changes` to keep that parameter.

**Landing.** A `pattern: acquisition` build with `engine: duckdb` that writes a partitioned table lands its rows in the Hive layout, `<location>/<key>=<value>/`, with `COPY ... PARTITION_BY` and the key columns kept in the paths. A full refresh replaces the partitions it writes and keeps the others, and `incremental_append` adds files and reads its cursor across them. Before it writes anything, it refuses a late-arrival split, a dedup or merge mode, a sink that is not `parquet` or `csv`, a stream that lands outside the location, a file where a partition's directory goes, and a full refresh where files that another run wrote would be read beside the new ones. A null in a `required` partition key fails the stream after it has written, naming the key.

*(since 0.56.0, [forge-cli #1616](https://github.com/Agenticstiger/forge-cli/pull/1616))* Without `partitionBy`, an `incremental_append` run that would replace the object of an earlier run is refused: a store replaces an object whole. See [Incremental builds](../upgrading.md#incremental-append-0-56-0).

*(since 0.56.0)* **Registration.** After it writes a table without partition projection, the build registers every `<key>=<value>/` folder under the table's location, those of earlier runs too, so Athena returns all of those rows. Through 0.55.0 it registered none. The run record says what happened in `facets.partition_registration`, and an apply that reports its run to `FLUID_CC_ENDPOINT` sends it too.

- The build's identity needs `glue:GetTable`, `glue:GetPartitions`, `glue:BatchCreatePartition` and `s3:ListBucket`, and the Lake Formation permissions of the table where Lake Formation governs it. Without them the build still succeeds and warns.
- A folder whose value Athena cannot read as the key's type is left out and counted in `skipped_folders`. So is one that an earlier run wrote in another spelling of the key.
- A partition that is registered at another folder than the one of its value is left as it is, with a warning and `PartitionLocationMismatch` in the record.
- Registration makes one list call for each folder above the last partition level, plus one page for each 1,000 partitions. Beyond 2,000 list calls nothing is registered.

*(since 0.56.0)* **Key spelling.** Every partitioned write spells a partition key column as the contract does, so a source column `Region` under the key `region` lands as `region=<value>/`.

*(since 0.56.0)* **A projected table.** A duckdb build refuses rows that Athena would never read: a partition key outside the declared `enum` or integer range, or a date before 1970-01-01 or not written as `yyyy-MM-dd` (a timestamp column, say). The stream fails before anything is written. If the source changes between that check and the write, it fails after it: remove that run's files before you run again. The check reads the source once more, which takes time on a large table. `fluid verify` warns about partition folders a projected table never reads, and about projection parameters on a table with no partition keys.

**Refused.** `fluid validate`, `fluid generate iac` and `fluid apply` refuse these, naming the field:

| Declared | Why |
| --- | --- |
| A key of another type, such as `timestamp` or `decimal(10,2)` | A timestamp or a decimal makes one partition per distinct value. Partition by a coarser column the writer derives, such as `event_date` |
| A key that is not a declared top-level column, or whose name is not lower-case letters, digits and underscores, or starts with a digit | Hive keeps partition names in lower case, and Athena looks for `<name>=<value>/` |
| A key named twice, or every column as a key | |
| `partitionBy` on an Iceberg table in Glue | Its partition spec lives in the table's own metadata, and the provider sets an Iceberg spec only when it creates the table, so forge would create it unpartitioned and never change it. Drop `partitionBy` and set the spec with an Iceberg engine once the table exists, for example Spark `ALTER TABLE <database>.<table> ADD PARTITION FIELD <column>` |
| `cluster_by` on any Glue table | Glue has no clustering. Hive bucketing is a different layout. Partition by a low-cardinality column or sort the files in the writer |

An Iceberg-in-Glue contract that set `partitionBy` for a Kafka Connect or Debezium sink now fails `fluid validate`: the sink's default partitioning applies only to a table it creates, and `fluid apply` had already created this one unpartitioned.

*(since 0.56.0)* A `binding.location.bucket` written as an address is refused, on every platform: `s3://lake`, `arn:aws:s3:::lake`, `lake/raw`, `lake/` and a name with a space at an end. `fluid validate` reports it, and `fluid plan`, `fluid apply` and `fluid generate iac` stop (`bucket_is_an_address`). A `{{ env.NAME }}` is judged by its value where the variable is set, and `fluid validate` leaves it alone. Write the name alone and put a folder at the start of `location.path`. A table without a `path` is in `<database>/<table>/`, so `bucket: lake/raw` becomes `bucket: lake` and `path: raw/<database>/<table>/`.

```text
 1. exposes[loans].binding.location.bucket is 's3://library-lake', not the name of a bucket. Write bucket: library-lake.
```

*(since 0.56.0)* Two objects of one contract that would share an OpenTofu address are refused, such as two Glue tables whose database and table names differ only in punctuation or in where the `_` falls. `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac` name both objects and stop before anything is planned. If one of them is new, rename it or give it a product of its own. If the contract has had both for longer, only one was created: see the [upgrade guide](../upgrading.md).

### Iceberg tables in Glue

*(since 0.31.0, [forge-cli #915](https://github.com/Agenticstiger/forge-cli/pull/915))* A `format: iceberg` expose in the Glue catalog gets a table that has a first metadata file. Up to 0.30.1 the table was registered without one, and Athena refused it with `Detected Iceberg type table without metadata location` until an engine wrote one.

The `aws_glue_catalog_table` now carries `open_table_format_input` with `iceberg_input` set to `metadata_operation = "CREATE"` and `version = "2"`, so Glue writes the table's first v2 metadata file when it creates the table. The module sets `lifecycle.ignore_changes` on `parameters` and `open_table_format_input`, and the table depends on the bucket when the module owns the bucket, because Glue writes the metadata into it with the applier's credentials. Parquet tables, and Iceberg tables in another catalog, are unchanged. The module never passes `table_type=ICEBERG`: Glue sets it itself and refuses a create that passes it.

An existing table is never replaced. Its state holds no `open_table_format_input`, the ignore keeps that value, and the plan shows no change. An engine's commits change `metadata_location` in `parameters`, which is ignored too.

*(since 0.34.0, [forge-cli #1012](https://github.com/Agenticstiger/forge-cli/pull/1012))* The table's `location` is emitted as Iceberg keeps it: without a trailing slash, as `s3://<bucket>/<path>`, and as `s3://<bucket>` for a table at a bucket's root. Iceberg strips the trailing slash from a table's location and writes the location back into the Glue table with every commit. With the slash that forge emitted before, each plan after a commit planned an update of the table, one for each table an engine had written to, and `fluid apply` sent an `UpdateTable` beside the commits of a stream that kept running. This is the plan that follows an Iceberg-style commit, run as forge-cli's own test of it plays it (the real OpenTofu against a local mock of AWS): the first line on the code before this change, the second after it:

```text
tofu plan: +0 ~1 -0
tofu plan: +0 ~0 -0
```

The first `fluid apply` after the upgrade updates once, in place, the location of each Iceberg table that Glue still holds with the trailing slash. A table that an engine has committed to since the last apply has none already, and the plan shows no change for it. A table in a Hive format, such as Parquet, keeps its trailing slash.

**A table created before this change** has no metadata, so Athena still refuses it. Give it metadata only once you know it is empty:

1. Check that no engine has written to it. Its Glue parameters must have no `metadata_location`, and its prefix must hold no data files:

   ```bash
   aws glue get-table --database-name <db> --name <table> --query 'Table.Parameters.metadata_location'
   aws s3 ls s3://<bucket>/<path>/ --recursive
   ```

   The first command prints `None`, and the second lists nothing.
2. Replace the table: run `tofu taint aws_glue_catalog_table.<address>` in the module directory the apply prints, before the next apply. `fluid apply --mode replace` does not recreate it.

A table that already has a `metadata_location` has its metadata, written by an engine, so leave it alone.

### Shared vs. isolated containers

::: tip New in `0.13.0` (`0.7.6`, stable since `0.26.0`)
By default this product **owns** the S3 bucket and Glue database it creates. A
[`packaging` block](../cli/generate-iac.md#packaging-modes) can instead declare them `shared` — a
pre-existing, platform-owned pool that the product writes into but **cannot destroy**. A shared
bucket becomes `data.aws_s3_bucket` with no `force_destroy`; a shared Glue database is addressed by
literal name; Lake Formation `registerLocation` scopes to `location.path`, and a pooled bucket with no
path is refused (`shared-bucket-requires-path`). Contracts with no `packaging` block emit exactly as before.
:::

### Key schema patterns

The binding schema uses three fields to identify platform resources:

| Field | Purpose | AWS Values |
|-------|---------|-----------|
| `binding.platform` | Cloud provider | `aws` |
| `binding.format` | Storage format | `parquet`, `csv`, `json` and `iceberg` get a Glue table. `delta_table`, `glue_table` and `athena_table` get none, and the schema accepts no `avro`, `orc` or `delta`. An `iceberg` expose whose `location.catalog` names another catalog gets none either *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)*; see [Iceberg catalogs](../advanced/source-aligned-acquisition.md#on-aws-a-table-in-another-catalog) |
| `binding.location` | Resource coordinates | `bucket`, `path`, `region`, `database`, `table` |

GCP uses `platform: gcp` with `format: bigquery_table`, and Snowflake `platform: snowflake` with `format: snowflake_table`. Retargeting a contract changes `platform`, `format` and `location` together; see [Switch clouds](../recipes/switch-clouds.md).

## Region

How `--env` picks the overlay that carries the region is in [Environments and overlays](../concepts/environments-and-overlays.md).

Name a real region code in the binding:

```yaml
location:
  region: eu-west-1
```

When every AWS binding in the contract names the same region code, the emitted module pins it on the provider, and it wins over `AWS_REGION` in your shell:

```json
"provider": { "aws": { "region": "eu-west-1" } }
```

That is also what keeps the sovereignty check and the placement of the resources in agreement. What the module does not pin:

| Binding region | Provider region |
|----------------|-----------------|
| One region code across all AWS bindings | That region |
| Two or more region codes | The environment's (`AWS_REGION`), with the warning `aws_bindings_span_regions regions=eu-west-1,us-east-1: the provider region comes from the environment` |
| A jurisdiction (`EU`) or a Google region | The environment's |

`fluid generate iac` and `fluid apply` resolve a placeholder such as `{{ env.AWS_REGION }}` first, so it is pinned when it resolves to a region code. `fluid validate` and `fluid plan` keep it literal. Under `enforcementMode: strict` (the schema default) a literal placeholder fails `fluid validate` with two errors, a region outside `allowedRegions` and a region that does not match the jurisdiction; under `advisory` the same findings are warnings, and `--strict` turns warnings into exit 1. Put the real region in the binding, in an overlay per environment if the environments differ ([per-environment overlays](../recipes/per-environment-overlays.md)).

### Moving a contract between regions

Before planning, `fluid apply` reads the regions its existing state records. If they differ from the pinned region, it stops. This is what a contract first applied from a shell in another region meets: without the guard, `tofu` would plan the resources as new in the pinned region, plan no destroy, and leave the originals unmanaged. `fluid diff` runs the same check. The guard is described in [`fluid apply`](../cli/apply.md#region-move-guard).

```text
CLI command error
❌ opentofu_region_moved  [ERR_OPENTOFU_REGION_MOVED]
  error: state holds this contract's resources in us-east-1, but its bindings
name eu-west-1. Applying would create them again in eu-west-1 and leave the
originals unmanaged
  state: .fluid/iac/aws/crypto_market_data_bitcoin_prices_aws_v1

💡 Suggestions:
  • If the resources should stay where they are, set the binding's
location.region to the region the error names
  • If they should move, empty and remove them there first (tofu destroy in the
state directory the error names, with AWS_REGION set to the old region), then
apply again
```

To keep the resources, set `location.region` to the region the error names (`us-east-1` here). To move them, run `tofu destroy` in the state directory the error prints, with `AWS_REGION` set to the old region, then apply again. The bucket this product owns is created with `force_destroy`, so that destroy deletes its objects.

That output comes from the real apply path with the state read replaced by one that records `us-east-1`; it was not produced against an AWS account.

## State

[OpenTofu state](../concepts/state.md) covers the keys, backends and the commands that read state; [One contract, two clouds](../recipes/one-contract-two-clouds.md) deploys one contract to both clouds.

`fluid apply` keeps OpenTofu state per provider, so one contract deployed to AWS and to GCP through two `--env` overlays has two states and neither plan reads the other cloud's resources as orphans.

- **Local state** (the default) is in `.fluid/iac/aws/<id>/` under the workspace directory (`--workspace-dir`, default the current directory), where `<id>` is the contract id with `.` and `-` written as `_`. The apply prints the module's path and a `state:` line.
- **Remote state** takes `--state-backend s3://<bucket>/<key>` or the `FLUID_STATE_BACKEND` variable. A key you write is used as written. A bucket with no key gets `fluid/<contract id>/aws/terraform.tfstate` when the spec comes from `FLUID_STATE_BACKEND` or the contract has a `packaging` block.
- **A bucket-only `--state-backend` on a contract with no `packaging` block** gets the shared key `fluid/terraform.tfstate`, which every such contract on that bucket uses. Name a key, or use `FLUID_STATE_BACKEND`, so two products do not share a state. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* With `--env` it gets `fluid/<contract id>/aws/<env>/terraform.tfstate` instead, the key the variable gives, and state already at the shared key is [asked about once and checked before it is copied](../concepts/state.md#the-shared-key).
- **Locking.** *(since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787))* With OpenTofu 1.10 or newer, `tofu init` locks S3 state through a `<key>.tflock` object beside the state object. `tofu plan` takes the lock too, so every role that runs `fluid apply` (a `--dry-run` included), `fluid diff` or `fluid verify --state-drift` needs `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on `<key>.tflock`, or must set `FLUID_TOFU_S3_LOCKFILE=0`. Through 0.26.0 S3 state is not locked. See [Locking](../concepts/state.md#locking).

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* A run with `--env` keeps [that environment's own state](../concepts/state.md#one-state-per-environment): `.fluid/iac/aws/<id>/<env>/` locally, and `fluid/<contract id>/aws/<env>/terraform.tfstate` for a per-contract key. State written before is [asked about once](../concepts/state.md#state-kept-without-an-environment).

*(since 0.56.0)* A partitioned Glue table is taken back after the OpenTofu state was lost. Where the live table has the partition keys the contract declares (by name, type and order), the declared location and this product's marker, `fluid apply` keeps it, with its versions, registered partitions, parameters set by hand and Lake Formation permissions, and records the keys. `fluid plan --tofu` plans the same. An apply that ended half way is taken up the same way. A plan that does not show the table kept is refused (`table_layout_not_kept`). Lake Formation grants are given again, not imported: a grant the contract dropped meanwhile stays, and you revoke it by hand. Where the data-loss gate would replace a partitioned table, it now names the table, both sets of keys or locations and what goes with the old table.

State that a release before the per-provider key wrote at `fluid/<contract id>/terraform.tfstate` is moved to the new key by the first apply, with OpenTofu's own `init -migrate-state`. When the old key holds another provider's state (a gcp apply that finds the aws state there), the apply leaves it and logs that the old key holds the other provider's state. A key that names no provider and holds another cloud's resources is refused with `state_shared_with_another_provider`.

## CLI commands

The CLI reads the provider from the contract's `binding.platform`; no `--provider` flag is needed.

`--provider` disambiguates a contract that spans clouds or declares none; it is not
a retargeting switch, and *since 0.15.0* a `--provider` that contradicts every cloud
the contract declares is rejected before anything is written, on both
`fluid generate iac` and `fluid apply`. Retarget by editing `binding` — see the
[switch-clouds recipe](../recipes/switch-clouds.md).

*(since 0.56.0)* Outside the two build modes (`amend-and-build`, `replace-and-build`), `fluid plan` and `fluid apply` refuse a contract with a cloud expose beside a `local` one, because one apply uses one provider. Through 0.55.0 the local provider could write the cloud table as a file on your machine and exit 0. Apply the cloud part with `--provider aws` and move the local exposes to a contract of their own. A `data_profile` expose can stay.

```text
❌ apply_mixed_providers  [ERR_APPLY_MIXED_PROVIDERS]
  error: the contract has expose 'loans_cloud' on aws beside expose 'loans' on local, and one apply uses one provider: the local one would write what belongs on aws as files on this machine
  hint: pass --provider aws to plan and apply what is on aws; move expose 'loans' to a contract of its own, which applies without a provider
```

The aliases the provider detector accepts — `platform: s3`, `glue`, `athena`,
`redshift` as well as `aws` — are now also what the AWS emitter filters `exposes[]`
with *(since 0.15.0)*. The contract schema accepts only `aws`, so `fluid validate`, `fluid plan` and `fluid apply` refuse the other spellings, and *(since 0.56.0)* so does `fluid generate iac`. They used to disagree: one of those aliases auto-detected as
AWS and was then skipped by every AWS filter, so a correctly detected provider
emitted an empty module.

```bash
# Validate against the bundled schema; --strict also fails on warnings
fluid validate contract.fluid.yaml --strict

# Review the module apply would run
fluid generate iac contract.fluid.yaml --provider aws --out ./review

# Generate execution plan
fluid plan contract.fluid.yaml --env dev --out plans/plan-dev.json

# Drift gate: compare the deployed Glue table with the contract
fluid diff contract.fluid.yaml --env dev --exit-on-drift

# Deploy S3 bucket, Glue DB and table, Lake Formation resources
fluid apply contract.fluid.yaml --env dev --yes

# Run the build
fluid apply contract.fluid.yaml --mode amend-and-build

# Check the deployment: Glue columns, Athena row count, governance
fluid verify contract.fluid.yaml --env dev --strict

# Compile advisory IAM bindings from accessPolicy
fluid policy-compile contract.fluid.yaml --env dev --out runtime/policy/bindings.json

# Generate Airflow DAG
fluid generate schedule contract.fluid.yaml --scheduler airflow --output airflow-dags/

# Export standards
fluid odps export contract.fluid.yaml --out standards/product.odps.json --format json
fluid odcs export contract.fluid.yaml --output standards/product.odcs.yaml
```

`fluid diff` reads the Glue table in the region `fluid apply` uses and compares its columns and types with the contract. Since `0.18.1` its live check resolves `{{ env.* }}` placeholders in the binding before it reads the target.

AWS reads go through boto3; install it with `pip install 'data-product-forge[aws]'`. Builds that land data with DuckDB need the `local` extra (`duckdb>=1.5.0`; *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `duckdb>=1.5.0,<3`). boto3 used to arrive through litellm, so a base install no longer has it: `fluid plan`, `fluid validate` and `fluid generate iac` run without it; install `[aws]` before a command that calls AWS. A native AWS plan that cannot resolve the account id is refused, but only for a contract with an `orchestration.schedule` that Airflow runs or with `orchestration.tasks`; other contracts skip the native plan. `fluid apply` without boto3 warns that the Glue catalog import blocks are omitted. Setting `AWS_ACCOUNT_ID` avoids the account lookup. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))*

## Where a build lands data

A `pattern: acquisition` build with `engine: duckdb` that reads one stream (`source.streams` lists one stream or none) writes to the destination of the expose its `outputs` list names. The first rule that matches decides. For a file format the build writes a file under the prefix; a table-format sink keeps the URI unchanged:

| The expose's binding | The build writes |
|----------------------|------------------|
| A BigQuery table | A staging file, then a load job (see the [GCP provider](./gcp.md)) |
| `platform: aws`, `location.bucket` and `location.path` | `s3://<bucket>/<path>/<location.table>.<ext>`, or `<stream>.<ext>` when `location.table` is not set |
| `location.path` alone | The path, relative to the contract directory (an absolute path must lie inside the [sandbox's allowed directories](../advanced/duckdb-sandbox.md)) |
| No `location.path`, and a `local` binding, one without a platform, or an `aws` binding that names no `bucket`, `database` or `table` | `out/<stream>.<ext>` under the contract directory |

*(since 0.56.0)* An `aws` binding that names a `location.bucket`, `database` or `table` and no `location.path` is refused before anything connects, with what to add. So are a Kinesis stream or Redshift on `aws`, and a `location.bucket` from a variable that is not set. Through 0.55.0 such a build wrote `out/<stream>.parquet` on your machine and exited 0. A build that wrote `out/` on purpose needs `platform: local`. If one ran before, its rows are in `out/` beside the contract: add the path and run it again.

The path is bucket-relative and always treated as a prefix, with or without a trailing slash, and it is the same prefix the Glue table's `location` uses, so the data and the catalog agree. A `path` that is already a full `s3://` URI is used as written. The extension follows `sink.format` (`parquet`, `csv`, or `ndjson` for `json`), and the credentials come from the ambient AWS credential chain, signed for the binding's `location.region`.

These rules apply to a build that reads one stream (`source.streams` lists one stream or none). A build with several streams writes each to `out/<stream>.<ext>` on local exposes. *(since 0.56.0)* Several streams with an `s3://` location or a bucket are refused: write one build per stream.

The bucket value has to resolve when the build runs. A `{{ env.S3_BUCKET }}` that is unset or empty stops the build with an error that names the variable, for acquisition and embedded-SQL builds alike.

An embedded-SQL build (`engine: sql`) lands its result the same way when the first expose its `outputs` name is an S3 binding: in `s3://<bucket>/<path>/<location.table or exposeId>.<ext>`, inside the Glue table's location. It writes `parquet`, `csv` or `json`, and refuses another format on an S3 binding, as well as a partitioned Glue table.

*(since 0.56.0)* Under `amend-and-build` and `replace-and-build`, an embedded-SQL build also refuses an `aws` binding that names a `bucket`, `database` or `table` and no `location.path`, which wrote a file under `runtime/out` before, and a further output in `builds[].outputs` on a platform it cannot write. An output on `pgvector`, `kafka` or `confluent` stays a warning, because another stage delivers it.

Contract SQL on the DuckDB engine can read and write only the contract's own directory and the locations the contract declares. For S3 that means the declared `s3://` locations: an `s3://` URL in SQL that the contract does not declare is refused, and `http(s)://`, `gs://` and Azure URLs cannot be read from contract SQL at all. Land remote data with an acquisition build first. The rules are in [DuckDB sandbox for contract SQL](../advanced/duckdb-sandbox.md); `$ref` composition is confined the same way, see [Contract references](../concepts/contract-refs.md). On DuckDB 2.x, see [the path check](../advanced/duckdb-sandbox.md#the-path-check-on-duckdb-2-0).

For acquisition build properties, see [Source-aligned acquisition](../advanced/source-aligned-acquisition.md); the same landing rules are in [where the build lands data](../advanced/source-aligned-acquisition.md#where-the-build-lands-data).

<a id="default-bucket-0-56-0"></a>

### The `<account>-fluid-data` bucket named elsewhere

*(since 0.56.0)* `fluid apply` asks S3 whose an `<account>-fluid-data` is in more fields than `binding.location.bucket`: an address in any field of a binding, such as `location.path` or `location.warehouse`, the bucket that Confluent, Snowflake or a local Spark stream writes to, and its name or address in a build (a stream's checkpoint, dbt's `s3_data_dir`, the settings of a connector). A bucket that is missing or somebody else's stops the run. If the owner cannot be told, a run that writes there stops, others warn. You meet this with your own account's name, and with any account's where the apply is not signed in to AWS. Creating a Tableflow topic, or a Snowflake Iceberg table on a volume forge makes, counts as writing. Create the bucket in your account or name another one, and sign in with an identity that has `s3:ListBucket` on it. An address inside longer text such as SQL, and what a build reads, are yours to check:

```bash
aws s3api head-bucket --bucket <name> --expected-bucket-owner <your account id>
```

## Scheduling on AWS

*(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* forge creates no AWS schedule or event trigger that runs a product's builds, so a contract that asks for one is refused: the MWAA case below, and `orchestration.schedule` with `engine: none` or `orchestration.triggers` as [Scheduling without Airflow](#scheduling-without-airflow) describes. `fluid plan`, `fluid generate iac`, `fluid diff` and `fluid apply` all refuse it. Through 0.51.x, `fluid plan` turned a refusal from the AWS schedule planner into a warning (`plan_emitter_check_skipped` or `schedule_planner_failed`) and wrote the plan, while `fluid generate iac` and `fluid apply` refused. A schedule that `dagster`, `prefect`, `kubeflow` or `custom` runs is not refused: AWS plans nothing for it, and the plan needs no AWS account.

*([forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715), since 0.20.0)* An `aws` contract with `orchestration.engine: airflow` and an `orchestration.schedule` asks for an Amazon MWAA environment, and `fluid apply` and `fluid generate iac` refuse it:

```yaml
orchestration:
  engine: airflow
  schedule: "cron(0 6 * * ? *)"
```

```bash
fluid generate iac contract.fluid.yaml --out ./review
```

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: mwaa-environment-not-emitted
  error: The contract asks for the MWAA environment 'mwaa-sales_orders_daily' (orchestration.engine airflow or mwaa with orchestration.schedule), but the OpenTofu engine cannot create an aws_mwaa_environment: it needs a VPC network_configuration (subnets and security groups) that the contract does not carry. Applying would report success with no Airflow environment, so nothing was applied.
  remediation: ["To schedule without an MWAA environment from forge, run the product from a scheduler you run (`fluid generate schedule` writes it for Airflow; Dagster, Prefect or CI can run `fluid apply --mode amend-and-build` on that cadence), and remove orchestration.schedule from what AWS is asked to do.", "To keep Airflow, create the MWAA environment 'mwaa-sales_orders_daily' yourself (it needs your VPC), then push this contract's DAG to it with `fluid generate schedule --scheduler airflow --output dags/sales_orders_daily` and `fluid schedule-sync --scheduler mwaa --dags-dir dags --destination s3://<the environment's DAG bucket>/dags/`. fluid apply still plans the environment while the contract has orchestration.schedule, so apply a copy of the contract without it."]
```

`fluid apply contract.fluid.yaml` prints the same refusal before `tofu init` and writes no module, and `fluid generate iac` writes no output directory. Before this change the module had no `aws_mwaa_environment`, `fluid apply` reported success, and no Airflow environment existed. The OpenTofu engine cannot create one: `aws_mwaa_environment` needs a VPC `network_configuration` (private subnets and security groups), and a contract carries no network.

The environment is named `mwaa-<contract id>` (a character MWAA does not allow, such as a dot, becomes `-` and a short hash is appended), or `orchestration.mwaa.environmentName` when the contract sets it. The DAG is generated into `dags/<contract id>/`, because `fluid schedule-sync` mirrors one directory per product and refuses loose files; a contract id that is not a valid directory name prints `dags/<product-id>` for you to fill in. A contract that names one is told to push to that environment rather than create it, with `--destination` filled in from `orchestration.mwaa.dagS3Path`:

```text
  remediation: [..., "Your contract names the existing MWAA environment 'shared-airflow': push this contract's DAG to it with `fluid generate schedule --scheduler airflow --output dags/sales_orders_daily` and `fluid schedule-sync --scheduler mwaa --dags-dir dags --destination s3://acme-airflow-dags/dags/`. fluid apply still plans the environment while the contract has orchestration.schedule, so apply a copy of the contract without it."]
```

What `orchestration` makes `fluid apply` do on AWS:

| `orchestration` | What the module gets |
|---|---|
| `engine: airflow` and a `schedule` | Nothing: the contract is refused with `mwaa-environment-not-emitted` |
| `engine: dagster`, `prefect`, `kubeflow` or `custom` and a `schedule` | No AWS schedule resource: that engine's scheduler runs the schedule (you run the scheduler; for `dagster` and `prefect` it runs `fluid apply --mode amend-and-build` itself for your builds; *(since 0.56.0)* `fluid generate schedule` writes AWS code for `orchestration.tasks` only, see [Scheduling without Airflow](#scheduling-without-airflow)) |
| `engine: none` and a `schedule` | Nothing: the contract is refused with `AwsScheduleRunsNoBuildError` |
| `orchestration.triggers`, with any engine | Nothing: the contract is refused with `AwsScheduleRunsNoBuildError` |
| `engine: airflow` and no `schedule` | No schedule resource. Builds scheduled with `builds[].execution.trigger` run from the DAGs `fluid generate schedule` writes; see [MWAA on AWS](../advanced/airflow.md#mwaa-on-aws) |

Edge cases:

- **`fluid validate` passes the contract.** `airflow` is a valid engine, and the refusal comes from the module emitter. Run `fluid generate iac` to see it without touching AWS; it needs no `AWS_ACCOUNT_ID` to refuse. Through 0.44.0 `fluid plan` passed the contract too. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan` refuses it with `mwaa-environment-not-emitted`, as `fluid apply` does, and writes no `plan.json`.
- **The refusal follows the contract, not the plan.** It holds when the AWS planner fails on another field (a Glue table name it rejects, `orchestration.tasks` that depend on each other), and under `--provider aws` on a multi-cloud contract whose first expose is on GCP or Snowflake, where that cloud's planner runs instead and never plans the environment.
- **`engine: mwaa`** asks for the environment too, but `mwaa` is not one of the schema's `orchestration.engine` values: `fluid validate` rejects it, and with [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714) `fluid apply` stops on it with `apply_contract_invalid` first. *(since 0.56.0)* `fluid generate iac` checks the schema too and stops with `generate_iac_contract_invalid`.
- **`orchestration.triggers`.** Through 0.51.x, triggers with no `schedule` were not refused and became logging-only Lambda functions. *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* They are refused with `AwsScheduleRunsNoBuildError` whatever the engine and whether or not there is a `schedule`; see [Scheduling without Airflow](#scheduling-without-airflow).
- **`--shadow`.** `fluid generate iac --shadow` stops at the refusal. The shadow comparison now counts a planned `mwaa.ensure_environment` as an `environment` resource, so an environment the module lacked would show as a native-only gap.

### Scheduling without Airflow

*(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* Through 0.51.x, `orchestration.engine: none` with an `orchestration.schedule` created an EventBridge Scheduler schedule and a Lambda function named `fluid-workflow-<contract id>`. That function only logged each task: it ran no build, and the two IAM roles it named (`fluid-workflow-execution`, `EventBridgeSchedulerRole`) were never created. `fluid apply` reported success for a schedule that fired and did nothing. `orchestration.triggers` (S3, DynamoDB, EventBridge or SQS events) deployed logging-only functions the same way, and `orchestration.engine: step-functions` named a state machine that invoked functions nothing created.

forge now refuses such a contract, in `fluid plan`, `fluid generate iac`, `fluid diff` and `fluid apply` alike. `fluid generate iac` and `fluid plan` on a contract with `orchestration.schedule` and `engine: none` print:

```text
✗ AwsScheduleRunsNoBuildError
The contract asks AWS to run this product on a schedule or event (orchestration.schedule; orchestration.engine: none), and forge deploys nothing on AWS that runs a product's builds.
in   orchestration
why  A generated AWS schedule would fire and run no build, so a green apply would stand for a pipeline that does nothing.
fix  Run the product from a scheduler that runs it: set orchestration.engine to dagster or prefect and have it run `fluid apply --mode amend-and-build` on that cadence, or run the same command from CI. For Airflow, `fluid generate schedule --scheduler airflow` writes a DAG for an Airflow you run; on AWS, apply the contract without orchestration.schedule (see mwaa-environment-not-emitted).
doc  https://agenticstiger.github.io/forge_docs/advanced/production-troubleshooting.html
```

The error names the field it refused and the engine as the contract writes it. For `orchestration.triggers` the fix is to remove them: nothing forge deploys or generates acts on them, so run `fluid apply --mode amend-and-build` from CI or your scheduler when the event happens. An engine that the schema does not accept, such as `step-functions`, stops at the schema check in `fluid plan`, `fluid apply` and, *(since 0.56.0)*, `fluid generate iac`.

The refusal comes before the AWS account is looked up, so it needs no account and no credentials.

To schedule the product:

- **With a scheduler that runs it.** Set `orchestration.engine` to `dagster` or `prefect` and have that scheduler run `fluid apply --mode amend-and-build`; *(since 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* for builds, `fluid generate schedule` writes no Dagster or Prefect code. *(since 0.56.0)* For AWS `orchestration.tasks` of type `provider_action` it writes a Dagster job or a Prefect 3 flow that runs these actions: `aws.s3.create_bucket`, `aws.s3.ensure_bucket`, `aws.glue.create_database`, `aws.glue.ensure_database`, `aws.athena.query`, `aws.athena.run_query` and `aws.athena.execute_query` (with `params.output_location`), and `aws.lambda.invoke`. A Prefect flow also runs `aws.redshift.execute_sql` (with `params.sql`, `params.cluster` and `params.database`). A task with another action is refused by its id. On AWS, an Airflow you already run (MWAA included) takes the DAG through `fluid schedule-sync`; see [MWAA on AWS](../advanced/airflow.md#mwaa-on-aws). With `dagster`, `prefect`, `kubeflow` or `custom`, AWS plans nothing for the schedule, so a plan needs no AWS account for it either.
- **From CI.** Remove the schedule and run `fluid apply --mode amend-and-build` on that cadence from your CI system.

#### Schedule names and refusals

*(since 0.27.0, [forge-cli #794](https://github.com/Agenticstiger/forge-cli/pull/794))*

- **A dotted or long contract id gets a valid name.** The names the schedule planner derives from an id go through one helper. It replaces each character the service refuses with `-`, and cuts the name to the service's limit. A name that had to change at all ends in `-` and eight hex digits of a SHA-256 of the whole id, so `a.b` and `a-b` cannot share a name, and two long ids with the same start stay apart. A name the service already accepts is left as written. *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* The names it used to derive for the generated workflow and trigger Lambda functions, their permissions, the schedule, the event rules and the state machine no longer exist, since forge creates none of those; the MWAA environment name is the one that remains.
- **A refusal is no longer swallowed.** A plan the AWS plan validator rejects, an orchestration task the planner rejects and a failure of the schedule planner raise a `PlanValidationError`. `fluid generate iac` exits non-zero and `fluid apply` stops. Both used to write the Glue and S3 resources without a schedule and exit 0. A planner that could not run at all (no SDK, no credentials) stays best-effort. *(since 0.54.0, [forge-cli #1483](https://github.com/Agenticstiger/forge-cli/pull/1483))* That covers a provider that is not installed or not allowed, and an account that does not resolve. An error inside the planner stops the command. *(since 0.56.0)* `fluid generate iac` refuses `platform: glue`, `athena` and `s3` at its schema check, before the planner. This holds for every validator refusal: a contract with no schedule that the validator refuses, for a bad Glue name say, fails `generate iac` and `apply` too. `fluid plan` already refused these, so the [11-stage pipeline](../walkthrough/11-stage-pipeline.md) is unaffected.
- **The shape of `orchestration.tasks`.** *(since 0.54.0, [forge-cli #1483](https://github.com/Agenticstiger/forge-cli/pull/1483))* It is a list whose entries are tasks or names. A name alone, as in `tasks: [load, publish]`, asks AWS for nothing. A mapping, a single name or an empty entry in its place is refused, and a `provider_action` task may depend only on another `provider_action` task.
- **No placeholder Lambda to announce.** Through 0.51.x, every plan that emitted the scheduled Lambda logged a WARNING with the event `schedule_placeholder_lambda`. *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* The Lambda and the warning are gone: see above.
- **Dotted S3 bucket names are accepted.** The plan validator's bucket rule allows dots: lowercase letters, digits, dots and hyphens, 3 to 63 characters, a letter or digit at each end, no `..`, `.-`, `-.` or `--`, and not shaped like an IP address.
- **An account that cannot be resolved is named.** When no AWS account can be resolved (no `AWS_ACCOUNT_ID`, and no credentials for `sts:GetCallerIdentity`), a contract whose orchestration AWS plans is refused by name, before any name is derived from it. *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* That is a contract with an Airflow `orchestration.schedule` (the MWAA environment) or with `orchestration.tasks`. A schedule that `dagster`, `prefect`, `kubeflow` or `custom` runs plans nothing on AWS and needs no account, and a schedule or trigger AWS cannot run is refused first, with `AwsScheduleRunsNoBuildError`. Before, the account reached a bucket name as `None-fluid-staging`, and the validator refused that name without naming the cause. A contract without orchestration needs no native plan and applies its exposes as before. The sovereignty check runs first either way. `fluid generate iac` reaches no cloud and passes a placeholder account instead.

  ```text
  The AWS account id could not be resolved. Set AWS_ACCOUNT_ID, or configure AWS credentials (environment, profile or role) so that sts:GetCallerIdentity succeeds.
  ```

  When the cause is a missing boto3, the message says so, because blaming credentials would send you to the wrong place:

  ```text
  The AWS account id could not be resolved: boto3 is not installed, so sts:GetCallerIdentity cannot be called. Install it with pip install 'data-product-forge[aws]', or set AWS_ACCOUNT_ID.
  ```
- **The same contract emits the same module on every run.** The AWS planner keeps the order it planned its actions in, so a module is byte-identical from one run to the next.
- **A planned op that lacks a field is named.** *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* `lambda.ensure_function`, `lambda.add_permission`, `lambda.create_event_source_mapping`, `eventbridge.ensure_schedule`, `eventbridge.ensure_rule` and `s3.ensure_notification` wrote no resource and raised nothing when a field they need was missing, so an apply could report success without it. Each now refuses with `aws-op-missing-fields`, which names the op and every missing field. A plan that sets every field emits the same module as before. The refusal reads:

  ```text
  kind: aws-op-missing-fields
  error: The AWS plan lists <op> without <field>, <field>, so the OpenTofu engine cannot create it. Applying would report success without that resource, so nothing was applied.
  remediation: ['Give <op> a value for: <field>, <field>.']
  ```

  The text is the code's own, with `<op>` and `<field>` standing for the op and the missing fields it names.

forge does not run a product on an AWS-native schedule: use a scheduler that runs it, or CI.

To keep Airflow, run the DAGs on an MWAA environment you create in your own VPC, or one you already run: [MWAA on AWS](../advanced/airflow.md#mwaa-on-aws) has the steps.

### Planned operations the module does not create

*(since 0.31.0, [forge-cli #900](https://github.com/Agenticstiger/forge-cli/pull/900))* The AWS planner can plan six operations the OpenTofu module has no resource for. A contract that plans any of them is refused with `aws-op-not-emitted` by the AWS planner's guard (`fluid generate iac` and `fluid apply`; `fluid validate` and `fluid plan` stop earlier on the schema). Up to 0.30.1 the module was written without them, `fluid apply` exited 0, and the access policy, view or schedule the contract declared did not exist. The refusal names every operation at once, with the contract field that planned it:

| Operation | Planned by | What to do instead |
|---|---|---|
| `iam.bind_glue_database` | `metadata.policies` on an expose whose aws binding names `binding.database` | Declare who reads the table as `governance.lakeFormation.grants` on the aws binding, and drop `metadata.policies` from the aws overlay |
| `iam.bind_s3_bucket` | `metadata.policies` on an expose bound to platform `s3` | Grant bucket access outside the contract, in an IAM policy your platform team owns, and drop `metadata.policies` from the s3 overlay |
| `athena.create_view` | A view expose (`kind: view`) with `binding.query` | Create the view in a build step (an Athena `CREATE VIEW` in your dbt project), and remove `binding.query` |
| `redshift.ensure_schema` | An expose bound to platform `redshift` with `binding.schema` | Create the schema and table in a build step (dbt on Redshift) |
| `redshift.ensure_table` | A table expose bound to platform `redshift` with `binding.table` | The same |
| `events.ensure_schedule` | `execution.trigger` of type `schedule` | Remove `execution.trigger`. Run the product from a scheduler that runs it (`fluid generate schedule` for airflow), or run `fluid apply --mode amend-and-build` on that cadence from Dagster, Prefect or CI |

`format: redshift_serverless` provisions Redshift Serverless compute only: a namespace and a workgroup. It never creates a schema or a table, so those come from a build step. `format: redshift_external_schema` does create one thing inside Redshift: an external schema over a Glue database, from `location.external_schema`, `workgroup`, `glue_database` and `iam_role_arn`.

*(since 0.56.0)* An expose whose location has a `namespace` and a `workgroup` no longer gets an empty Glue database and table beside it. `fluid diff` and `fluid test` say that the table is in Redshift, and `fluid policy compile` names a grant on it, which nothing applies in Redshift. A contract that means the Glue table keeps it: one with a `bucket`, a `path` or `partitionBy` in the location, the format `iceberg`, `governance.lakeFormation`, a Redshift external schema over that database, or a build that may write files to S3.

- A `type: schema` rule on such a table now fails `fluid test` at the rule's severity, since forge-cli does not read the columns in Redshift. Set `severity: warn`, or take the rule out.
- The Glue database and table an earlier release made are forgotten, not deleted: the next apply takes them out of the OpenTofu state, prints their addresses and needs no flag. To remove the empty table: `aws glue delete-table --database-name <database> --name <table>`. Delete the database only when nothing else is in it.
- Apply once before you remove or rename such an expose, or run `tofu destroy` yourself: until then the state holds the two, and a plan without the expose destroys them.

Seen through 0.55.0 on `fluid generate iac` for a contract with `execution.trigger` of type `schedule` (*since 0.56.0* the command checks the schema first):

```text
❌ generate_iac_failed  [ERR_GENERATE_IAC_FAILED]
  error: The AWS plan for this contract lists events.ensure_schedule (from execution.trigger of type schedule). The OpenTofu engine does not create these yet, so fluid apply would report success without them. Remove execution.trigger. To run the product on a schedule, use a scheduler that runs it (`fluid generate schedule` for airflow), or run `fluid apply --mode amend-and-build` on that cadence from Dagster, Prefect or CI.
```

No bundled schema (0.7.1 to 0.7.7) admits the fields that plan these operations, and `fluid plan` and `fluid apply` check the schema first. So the paths that were affected are the ones that skip it: `fluid generate iac` through 0.55.0, and code that calls the planner directly. *(since 0.56.0)* `fluid generate iac` checks the contract against the schema first, stops, names the field and writes nothing for a field the schema does not know (a misspelled `polcy` for `policy`, say), and refuses a contract written for a version before 0.7. If an earlier version wrote a module for such a contract and you applied it, read the [upgrade guide](../upgrading.md) before the next apply: on AWS the refused keys are settings of a Redshift Serverless workgroup and its private endpoint, and once those keys are gone from the contract, the next `tofu apply` deletes the endpoint.

Two kinds of planned operation are still only warned about, and the apply goes on:

| Warning | What it names |
|---|---|
| `aws_orchestration_task_not_emitted` | An `orchestration.tasks` entry the module has no resource for. Tasks run in the scheduler, and the module provisions nothing for such a one. It does create what these actions name: `aws.glue.ensure_job`, `aws.stepfunctions.ensure_state_machine`, `aws.lambda.ensure_function`, `aws.lambda.add_permission`, `aws.lambda.create_event_source_mapping`, `aws.eventbridge.ensure_schedule`, `aws.eventbridge.ensure_rule` and `aws.s3.ensure_notification` |
| `planned_op_not_emitted` | An operation the AWS module does not know, such as another cloud's under `--provider aws` on a multi-cloud contract |

```text
aws_orchestration_task_not_emitted op='athena.execute_query' id='refresh_orders': orchestration tasks run in the scheduler, and fluid apply provisions nothing for them
```

The operations the module builds from `exposes[]` (the bucket, the Glue database and tables) and the build steps the build runner executes pass without a warning.

## Credentials setup

### Jenkins CI (recommended)

Create a Jenkins **Secret File** credential containing your AWS env vars:

```bash
# File contents (plain key=value, no 'export' prefix)
AWS_ACCESS_KEY_ID=AKIAxxxxxxxxxxxx
AWS_SECRET_ACCESS_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
AWS_REGION=eu-central-1
AWS_ACCOUNT_ID=123456789012
S3_BUCKET=my-fluid-data-bucket
```

The [Universal Pipeline](../walkthrough/universal-pipeline.md) auto-detects this format and sources it into the pipeline's stages. No provider-specific credential logic.

### Local development

```bash
# Option 1: AWS CLI profile
aws configure --profile fluid-dev

# Option 2: .env file (same format as Jenkins)
cat > .env << 'EOF'
AWS_ACCESS_KEY_ID=AKIAxxxxxxxxxxxx
AWS_SECRET_ACCESS_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
AWS_REGION=eu-central-1
AWS_ACCOUNT_ID=123456789012
S3_BUCKET=my-fluid-data-bucket
EOF

# Source and run
set -a; . .env; set +a
fluid apply contract.fluid.yaml --env dev --yes
```

### Local testing against emulators (LocalStack / moto / MinIO)

::: tip Available in `0.11.0`; extended to builds in `0.16.5`
When a **custom AWS endpoint** is set, the AWS IaC emitter adds an emulator-compatible
`provider "aws"` block so `fluid apply` (and `fluid generate iac`) run against
[LocalStack](https://www.localstack.cloud/) or moto instead of real AWS. Since `0.16.5` the same
variables point DuckDB's S3 access at the emulator, so builds read and write it too.
:::

Set the standard AWS SDK endpoint override — global or per-service:

```bash
export AWS_ENDPOINT_URL=http://localhost:4566        # global (LocalStack default port)
# …or per-service:
export AWS_ENDPOINT_URL_S3=http://localhost:4566
export AWS_ENDPOINT_URL_GLUE=http://localhost:4566

# LocalStack accepts any non-empty test credentials
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_REGION=us-east-1

fluid generate iac contract.fluid.yaml --provider aws --out ./review
tofu -chdir=./review init && tofu -chdir=./review apply
```

When `AWS_ENDPOINT_URL*` is set, the emitted module includes:

| Provider setting | Why emulators need it |
|---|---|
| `s3_use_path_style = true` | Emulators serve buckets as `host/bucket`, not `bucket.host` virtual-host style. |
| `skip_credentials_validation` / `skip_requesting_account_id` | No real STS to call. |
| `skip_metadata_api_check` | No EC2 instance-metadata endpoint. |
| `skip_region_validation` | Emulators accept any region string. |

On **real AWS** (no `AWS_ENDPOINT_URL*` set) the provider block holds only the region, and only when the [bindings pin one](#region). The provider reads credentials from the standard credential chain.

For DuckDB builds:

- `AWS_ENDPOINT_URL_S3` is used first, then `AWS_ENDPOINT_URL`. A value that is not an `http(s)://` URL naming a host, or that carries a user name or password, is ignored with a warning, and the build then reaches AWS itself.
- The store is addressed path-style unless its host ends in `.amazonaws.com`.
- `AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true` turns the override off.
- *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* The same variables name an S3-compatible store for OpenTofu state: see [State on an S3-compatible store](../concepts/state.md#state-on-an-s3-compatible-store).
- With an override set, a DuckDB `CREATE SECRET` that fails (for example because the `httpfs` extension cannot load) fails the run with `ObjectStoreEndpointError`. Without that, the build would read and write real AWS while the infrastructure was in the emulator. Make the DuckDB `httpfs` extension loadable, or unset the variable.

## Governance on AWS

[Governance parity](../concepts/governance-parity.md) sets these fields beside their GCP equivalents.

| Contract field | What `fluid apply` writes on AWS | What `fluid verify` checks | Schema |
|----------------|----------------------------------|----------------------------|--------|
| `binding.governance.lakeFormation.grants` | `aws_lakeformation_permissions`: one for each principal on a table *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))*, see [One grant for each principal](#one-grant-for-each-principal) | Not checked on their own; see the column-restrictions check | `0.7.5` |
| `exposes[].policy.authz.columnRestrictions` | Excluded columns on each read grant | No principal reaches a restricted column through Lake Formation | `0.7.5` |
| `binding.governance.lakeFormation.rowFilter` | `aws_lakeformation_data_cells_filter`, granted to nobody | Not checked | `0.7.5` |
| `exposes[].policy.authz.rowFilters` | A data cells filter per filter, and `SELECT` on it for the read grants of the principal it names | Not checked on its own | `0.7.6` |
| `exposes[].policy.authz.columnRestrictions` with `access: mask` | A protected Glue view `<table>_masked` and its grants | The restricted columns, as above | `0.7.6` |
| `binding.governance.lakeFormation.bucketPolicy` | Which grantees get an S3 bucket-policy statement | *(since 0.56.0)* The live policy, for [restricted readers](#restricted-readers-0-56-0) | `0.7.6` |
| `exposes[].lifecycle {retention, expire: true}` | An S3 lifecycle rule on the binding's prefix | The enabled rule and its days | `0.7.6` |
| `binding.encryption.kms` | SSE-KMS as the bucket default, and the key for `product` | The key is `Enabled`, and the objects use it | `0.7.6` |
| `binding.principals` | Maps logical principals to IAM ARNs | Used by the checks above | `0.7.6` |
| `policy.privacy.masking` | Nothing: the DuckDB runner treats the values at landing | Landed values have the strategy's shape | `0.7.5` |
| `accessPolicy.grants` | Nothing | Not checked | `0.7.5` |
| `policy.privacy.rowLevelPolicy` | Nothing: refused (*(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))*), see below | Not checked | `0.7.5` |

AWS has no dynamic data masking for Glue tables: a column restriction with `access: mask` is served by a protected view instead (see [Column restrictions](#column-restrictions)). *(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* `policy.privacy.rowLevelPolicy` is a declaration the AWS emitter does not read, so an expose that declares it is refused, with kind `aws-governance-unmapped`, by `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply`: applied anyway, the table would be readable without the row-level restriction the contract promises. Through 0.51.x the module was applied with exit `0`. Write the rule as `policy.authz.rowFilters`, which AWS Glue tables enforce as Lake Formation data cells filters (they need `governance.lakeFormation` grants). An Iceberg table that Lakekeeper catalogs is left out, since a query engine enforces the policy there.

A policy the binding cannot apply is refused rather than dropped: `fluid validate`, `fluid generate iac` and `fluid apply` refuse a column restriction on an aws binding that has no Lake Formation grants or no Glue table. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* An Iceberg expose whose table lives in a catalog other than Glue (`location.catalog: lakekeeper`, say) has its `governance.lakeFormation`, column restrictions and row filters refused by catalog name, because Lake Formation governs only Glue tables; see [On AWS: a table in another catalog](../advanced/source-aligned-acquisition.md#on-aws-a-table-in-another-catalog).

### Lake Formation

On AWS, access and row- and column-level governance are implemented through **Lake Formation**, declared under `binding.governance.lakeFormation` (and, under the top-level `governance.lakeFormation` block, account-wide tag definitions, which a contract may own only by an explicit opt-in). On the OpenTofu apply path Forge emits:

| Contract field | AWS resource emitted |
|----------------|----------------------|
| `governance.lakeFormation.admins` | Nothing: refused. See [Account-wide Lake Formation objects](#account-wide-lake-formation-objects) |
| `governance.lakeFormation.tagDefinitions` | `aws_lakeformation_lf_tag`, only with `packaging.containers.lfTagVocabulary: isolated`. See [Account-wide Lake Formation objects](#account-wide-lake-formation-objects) |
| `binding.governance.lakeFormation.registerLocation` | `aws_lakeformation_resource` |
| `binding.governance.lakeFormation.grants` | `aws_lakeformation_permissions` (column-limited grants use `table_with_columns`; see [One grant for each principal](#one-grant-for-each-principal)) |
| `binding.governance.lakeFormation.bucketPolicy` | Controls the `aws_s3_bucket_policy` written beside the grants *(0.7.6)* |
| `binding.governance.lakeFormation.tags` | `aws_lakeformation_resource_lf_tags` (TBAC) |
| `binding.governance.lakeFormation.rowFilter` | `aws_lakeformation_data_cells_filter` (row filter and optional column projection), with no grant |
| `exposes[].policy.authz.rowFilters` | `aws_lakeformation_data_cells_filter`, and `SELECT` on it for each read grant of the principal the filter names *(0.7.6)* |
| `binding.governance.lakeFormation.maskedViews` | The `definer` and validation connection of the views that serve `access: mask` *(0.7.6)* |

The grants are on the Glue table, or on the database when the binding names no `location.table`. A grant's `principal` is an IAM principal ARN.

```yaml
exposes:
  - exposeId: bitcoin_prices_table
    binding:
      platform: aws
      format: parquet
      governance:
        lakeFormation:
          registerLocation: true
          grants:
            - principal: "arn:aws:iam::123456789012:role/data-analyst"
              permissions: [SELECT]
              columns: [price_timestamp, price_usd]   # column-limited grant
          rowFilter:
            name: recent_only
            rowExpression: "price_usd > 0"
```

`rowFilter` takes a `name` and a `rowExpression`, both required. `expression` is not a field and fails validation. Optional `columnNames`, `excludedColumnNames` or `allColumns` set which columns the filter shows; with none of them every column is visible.

::: warning `lakeFormation.rowFilter` is not granted to anyone
Forge writes the data cells filter and no grant on it: `grants[]` entries are grants on the table, and a table-level `SELECT` reads every row. A principal reads through this filter only after a grant on the filter that you make outside the contract. Use `policy.authz.rowFilters` to have the grant written.
:::

#### Account-wide Lake Formation objects

*(since 0.31.0, [forge-cli #907](https://github.com/Agenticstiger/forge-cli/pull/907))* Two Lake Formation objects belong to the account, not to one product. A product's OpenTofu state must not own them, because destroying the product would destroy them for everyone. `fluid validate`, `fluid generate iac` and `fluid apply` refuse both.

- **`governance.lakeFormation.admins` is refused in every contract** (`lakeformation-admins-not-in-a-product`). It used to emit `aws_lakeformation_data_lake_settings`, the account's one Lake Formation settings object per region. That resource is authoritative: apply replaces the admin list and clears the default permissions it does not set, and destroying the product empties the list, which leaves the account with no Lake Formation admin. Manage the admins in your platform's bootstrap state, in one `aws_lakeformation_data_lake_settings` that lists every admin and keeps the account's other settings. To add one admin without touching the rest, read `aws lakeformation get-data-lake-settings`, append the principal to `DataLakeAdmins`, and send the whole object back with `aws lakeformation put-data-lake-settings`.
- **`governance.lakeFormation.tagDefinitions` is refused unless the contract declares `packaging.containers.lfTagVocabulary: isolated`** at the top level (`lakeformation-tag-vocabulary-not-owned`). A tag key is one object per account, shared by every product that associates it. Define the tags in the domain's or the platform's state instead, and keep only the associations in the product: `binding.governance.lakeFormation.tags` names a tag defined outside the contract by its key, with no definition. The contract that owns the vocabulary for a domain declares it:

  ```yaml
  fluidVersion: "0.7.7"   # preview
  packaging:
    containers:
      lfTagVocabulary: isolated
  governance:
    lakeFormation:
      tagDefinitions:
        domain: [web, sales]
  ```

  `lfTagVocabulary` is one of the container kinds of the 0.7.7 preview (see [Schema 0.7.7 preview](../reference/contract-0.7.7-preview.md)). The declaration must be explicit: a blanket `packaging.mode: isolated` does not count. Declaring the kind makes the contract a packaging contract, so its other containers follow `mode` (isolated by default). A contract with a Kafka or Confluent expose then also needs `containers.cluster: shared` and a pool.

On `fluid generate iac`, a contract with `admins` fails with this:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: lakeformation-admins-not-in-a-product
  error: governance.lakeFormation.admins would make this product's OpenTofu state own aws_lakeformation_data_lake_settings, the account's Lake Formation admin list. That resource is authoritative: apply replaces the list and clears the default permissions it does not set, and destroying the product empties it, leaving the account with no Lake Formation admin.
```

`fluid validate` checks the account-level block only when an expose is bound to AWS. The emit refuses it always.

#### Who a grant, a row filter and a column restriction name

*(since 0.31.0, [forge-cli #897](https://github.com/Agenticstiger/forge-cli/pull/897))* Lake Formation unions every grant a principal holds. A grant written another way for the same role can therefore undo a row filter or a column restriction. forge compares principals by identity, not by the text of the ARN:

- An IAM role or user is one identity per partition, account and name. The path is dropped and the name is compared in lower case, because IAM keeps one role per name in an account and does not tell names apart by case. So `role/Analyst` and `role/data/analyst` are the same role. An account ID and an account's `:root` ARN are one identity, the account.
- A grant reads the table when `SELECT` or `ALL` is in `permissions` or in `permissionsWithGrantOption`. `SELECT` held only with the grant option still lets the principal grant the table to itself, so it counts as a read.

A row filter (`policy.authz.rowFilters`, schema 0.7.6 or later) is refused with `row-filter-unenforceable`, by `fluid validate`, `fluid generate iac` and `fluid apply`, when:

- the filtered role holds `SELECT` or `ALL` in `permissionsWithGrantOption`. Before, the option was dropped without a word. The role reads through a data cells filter granted `SELECT` only. Remove `SELECT` from the option, or give the option to a principal no filter names;
- a read grant names a set that may hold the filtered role: `IAM_ALLOWED_PRINCIPALS`, the filtered role's account or its `:root` ARN, an organization or an organizational unit. Grant each reader by its own role or user ARN;
- two filters resolve to one role. Combine their predicates into one filter;
- no read grant carries the filter, so the filter would narrow nothing. Grant the principal `SELECT`, or remove the filter.

A column restriction is refused with `column-restriction-unenforceable` when the restricted principal's grant puts `SELECT` or `ALL` in `permissionsWithGrantOption` while columns are withheld from it. On the table, the option would let the principal grant itself the withheld columns. Remove `SELECT` from the option, or name the columns it may read in the grant's `columns`, which keeps the option. A second grant for the same role in another spelling beside a column limit is refused for the same reason as before: see [Column-limited grants](#column-limited-grants).

A grant whose principal Lake Formation checks against IAM can still fail at `GrantPermissions`: it refused a pathed role's ARN written without its path ("Invalid path for user") and a role name in another case ("Invalid principal"), measured on a live account. The comparison by identity moves those mistakes to `fluid validate`.

Two changes in the module follow from this:

- **Every data cells filter without a column list writes `excluded_column_names`**, an empty list when nothing is excluded. Without it `tofu apply` failed on real AWS with `Provider produced inconsistent result after apply`, so a filter that only restricted rows could not be applied before.
- **A masked view is built only for a grant that reads and is emitted.** A `DESCRIBE`-only grant no longer gets one, so a contract that had one sees the later `<table>_masked_N` names renumber. The next apply then changes those addresses in state.

<a id="sets-of-readers-0-56-0"></a>

#### Grants to sets of principals

*(since 0.56.0)* Lake Formation adds grants together: a role whose own grant excludes a column can read it through a read grant to its whole account or to a SAML group. `fluid validate`, `fluid generate iac` and `fluid apply` now refuse such a contract (`column-restriction-unenforceable`, or `row-filter-unenforceable` for row filters), and name the grant, the principal and the column. The same goes for a column denied to a whole account, or rows filtered for it, beside a role of that account that reads them, and for an account with another row filter than a role of it.

Where only the identity provider knows, one SAML group denied or filtered and another group or a role of the account reading, the contract applies with a warning and `--strict` fails. A role that reads every row beside a filtered group is a note.

Ways on: grant each reader by its own role; name every reader of the column with `access: allow` in `policy.authz.columnRestrictions` (a closed list, on every cloud the contract is for, and its people then read the column also where they are denied it elsewhere); or give a filtered group a row filter of its own. A table applied before stays as it is until the next good apply. `fluid verify` ends in an error for such a contract. For a table with column restrictions it sees such grants on the live table, also ones made outside the contract and permissions held only with the grant option. It knows a denied or masked role by any spelling of its ARN, so a grant that passed before can fail now. A grant it cannot judge (to an organization or an Identity Center group, or to a set with a condition) is a note. For grants by Lake Formation tag and for row filters, look with `aws lakeformation list-permissions`.

#### One grant for each principal

*(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* Lake Formation keeps one grant for each principal on each table or database, and the module declares it the same way:

- A principal has one `aws_lakeformation_permissions` resource on a table, or on the database when the binding names no `location.table`. It holds the permissions and grant options of every `grants[]` entry that writes the principal the same way, and what a forge Spark job or a masked view's definer needs there.
- A grant through a row filter has its own resource. So has the whole-table grant of a Spark job or a definer whose `grants[]` entry limits the columns.
- A role that forge creates for a Spark job, and that `grants[]` also names by its ARN, has two resources. Give such a role no grant option.
- The addresses of grants, LF-tag associations, data cells filters and view grants name the database and the table, so two tables of one name in two Glue databases keep both. Through 0.54.0 an address named the table and not its database, so the two shared one address and the module kept only the last one's resources. A grant's address also went by its place in `grants[]`.
- Each grant on a table, database or data cells filter writes `permissions_with_grant_option`, as an empty list when there is none. The exception is a column-limited grant whose principal also has a whole-table grant with a grant option. A grant option that the contract does not name is revoked at the next apply, also one that was added by hand.
- A changed permission or grant option replaces the principal's grant: the old one is revoked and then the new one is made, so for that moment the principal has none.

For how a state from an earlier release follows the new addresses, see [Lake Formation resources with a new address](../cli/apply.md#lake-formation-resources-with-a-new-address).

#### Two exposes on one table

*(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* Where `binding.governance.lakeFormation` is on one of the two exposes or both, `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` refuse:

- two exposes on the same Glue database and table (`lakeformation-shared-table`). A masked view counts as a table: with a mask on `orders`, no other expose can be on `orders_masked` in that database;
- two names that fold to one key of the module, such as the databases `sales-eu` and `sales_eu` (`lakeformation-name-collision`).

The module held only one of the two. Declare the table in one expose, or rename one of them.

#### Column-limited grants

A grant limits columns in one of two ways. Both emit `SELECT` only.

```yaml
grants:
  # An allow-list: the principal reads these columns.
  - principal: "arn:aws:iam::123456789012:role/data-analyst"
    permissions: [SELECT]
    columns: [price_timestamp, price_usd]

  # An exclusion list: the principal reads every column except these.
  - principal: "arn:aws:iam::123456789012:role/intern"
    permissions: [SELECT]
    excludedColumns: [market_cap_usd]
```

`columns` becomes `table_with_columns.column_names`. `excludedColumns` becomes `wildcard = true` with `excluded_column_names`; without the wildcard the provider's `tofu plan` fails, which was the module Forge wrote before `0.16.6`.

The emitter refuses these, with the error kind `lakeformation-grant-columns`:

| What the grant does | Why it is refused |
|---------------------|-------------------|
| Names both `columns` and `excludedColumns` | Lake Formation takes a column list or a wildcard, not both. |
| Lists `columns` for a principal that a `policy.authz.rowFilters` entry names | A data cells filter takes excluded columns, not a column list. |
| Names a column the expose's `contract.schema` does not declare | A misspelt `excludedColumns` entry would leave the real column readable. |
| Excludes every column | The grant would give nothing to read. |
| Limits columns on a binding with no `location.table` | The grant would be on the database and the limit would be dropped. |
| Asks for `ALTER`, `DROP`, `DELETE`, `INSERT` or `ALL` beside a column limit, or has no `SELECT` | Lake Formation takes only `SELECT` on a column-limited grant and refuses the others beside a partial `SELECT`. `DESCRIBE` is dropped, because Lake Formation implies it with the `SELECT`. |
| Gives the principal a second grant on the table beside a column-limited grant | Lake Formation refuses `DESCRIBE`, `ALTER`, `DROP`, `DELETE` and `INSERT` to a principal holding a partial `SELECT`, and a table-level `SELECT` would read the withheld columns. |
| Puts `SELECT` in `permissionsWithGrantOption` beside `excludedColumns` | Lake Formation takes the grant option on a column-limited `SELECT` only with an allow-list. |
| Puts `DESCRIBE` in `permissionsWithGrantOption` beside a column limit | Lake Formation will not grant `DESCRIBE` to a principal holding a partial `SELECT`, so no grant can carry its grant option. |

These refusals come from `fluid generate iac` and `fluid apply`, and, *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* from `fluid plan`. In 0.53.0, `fluid validate` does not run them, so a contract with a misspelt `excludedColumns` entry passes `fluid validate --strict` and fails when the module is emitted:

```text
CLI command error
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: lakeformation-grant-columns
  error: governance.lakeFormation.grants[1] names the columns ['market_cap'],
which the expose's contract.schema does not declare, so the Glue table has no
such column. A misspelt excludedColumns entry would leave the real column
readable.
```

Review with `tofu plan`, not only `tofu validate`. `tofu validate` accepts an `excluded_column_names` block that `tofu plan` rejects, because the table name is not known until plan time.

#### Column restrictions

`policy.authz.columnRestrictions` is the cloud-neutral way to say who may not read which columns. On AWS each Lake Formation `SELECT` or `ALL` grant excludes the restricted columns its principal may not read. The example at the top of the page produces, for the `intern` grant:

```json
"table_with_columns": [
  {
    "excluded_column_names": ["market_cap_usd", "volume_24h_usd"],
    "wildcard": true
  }
]
```

and a plain table grant for `data-analyst`. The rules:

- `deny` hides the columns from the principal. `allow` makes the columns readable only by the principals an `allow` names. A deny beats an allow.
- `mask` *(0.7.6)*, with `mask: last_four`, `first_four` or `nullify`, returns the column masked through a protected Glue view named `<table>_masked`. It needs `governance.lakeFormation.maskedViews` with a `definer` and a `validationConnection`; without them the contract is refused (`column-mask-unenforceable`).
- A restriction never grants access. The readers are the principals with a Lake Formation `SELECT` or `ALL` grant on the binding. An allowed principal with no read grant is logged, not added.
- A restriction needs Lake Formation grants. On an aws binding with none, `fluid validate`, `fluid generate iac` and `fluid apply` refuse it, because nothing would enforce it:

  ```text
   1. exposes[bitcoin_prices_table].policy.authz.columnRestrictions restricts columns, but this aws
  binding declares no governance.lakeFormation.grants, the only column-level
  control the AWS emitter writes. Nothing would enforce the restriction. Add
  governance.lakeFormation to the aws overlay's binding: registerLocation: true
  and a grant for each reader; forge-cli then writes the restricted columns into
  each grant's excluded columns.
  ```

  The same error kind, `column-restriction-unenforceable`, covers a binding whose format has no Glue table. Through 0.44.0, `fluid plan` wrote a plan for a contract whose aws binding has no Lake Formation grants without an error; the refusal came at validate, generate and apply. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan` refuses it too.
- A grant that already carries `excludedColumns` must agree with the restrictions, or the emit is refused with `column-restriction-conflict`. A grant's hand-written `columns` must not include a restricted column the principal may not read. Either way, remove the hand-written list and let the restrictions write it.
- A restriction on a column the schema does not declare is refused, and so is one that leaves a read grant with no column to read (`lakeformation-grant-columns`).
- A restriction's principal must be an IAM principal ARN. A logical principal such as `role:intern` fails validation unless [`binding.principals`](#logical-principals-and-binding-principals) maps it:

  ```text
  exposes[bitcoin_prices_table].policy.authz.columnRestrictions: principal 'role:intern' resolves to
  'role:intern', which is not an IAM principal ARN
  (arn:aws:iam::<account>:role/<name> or :user/<name>). Map it in
  binding.principals to the IAM role or user ARN it stands for.
  ```

*(since 0.54.0, `fluidVersion: "0.7.7"`)* An entry of `columnRestrictions[]` may write `tag` instead of `columns`, exactly one of the two: it covers every column of the expose's schema whose `tags` hold that word, and a column tagged later is covered at the next `fluid apply`. An entry with both or neither, a tag that no column carries or only a nested field carries, and a `tags` value that is not a list of words are refused.

A table that still grants `IAM_ALLOWED_PRINCIPALS`, which Lake Formation's default settings give new tables, lets any IAM principal with S3 access read every column whatever the grants say. `fluid verify` holds `IAM_ALLOWED_PRINCIPALS` to every restricted column and fails when it can read one; see [Verify on AWS](#verify-on-aws).

#### Logical principals and `binding.principals`

*0.7.6.* The base contract can name principals as the business knows them, and each environment's binding maps them to the IAM identities they are on that cloud:

```yaml
fluidVersion: "0.7.6"
exposes:
  - exposeId: bitcoin_prices_table
    binding:
      platform: aws
      principals:
        group:analysts@example.com: "arn:aws:iam::123456789012:role/data-analyst"
        group:interns@example.com: "arn:aws:iam::123456789012:role/intern"
    policy:
      authz:
        columnRestrictions:
          - principal: group:interns@example.com
            columns: [market_cap_usd, volume_24h_usd]
            access: deny
```

A value is one ARN, a list of them, or `[]` for no identity on this cloud. With `binding.principals` present, every principal named in `columnRestrictions` and `rowFilters` for the expose must be mapped; an unmapped one is refused. AWS does not read the principals of `accessPolicy.grants`. `lakeFormation.grants[].principal` stays an ARN.

#### Bucket policy

*0.7.6.* A grant with an `arn:` principal can also get a statement in an `aws_s3_bucket_policy` (`s3:ListBucket` and `s3:GetBucketLocation` on the bucket, `s3:GetObject` under the table's place). *(since 0.56.0)* [A reader the contract restricts gets none](#restricted-readers-0-56-0). That statement lets the principal read the objects straight from S3, which skips Lake Formation's column filters, row filters and revocations. `bucketPolicy` chooses who gets one:

```yaml
governance:
  lakeFormation:
    registerLocation: true
    bucketPolicy: none
```

| `bucketPolicy` | Statements for |
|----------------|----------------|
| `cross-account` (the default) | Only grantees whose ARN names an AWS account other than the one running the apply. Decided at plan time against the caller's identity. Same-account grantees get no statement; on a registered location they read through Lake Formation. |
| `none` | No bucket policy. Use it when the location is registered and every reader goes through a Lake Formation integrated engine. |
| `all-grantees` | Every `arn:` grantee, same-account ones included. Reopens the direct S3 read path. *(since 0.56.0)* Refused beside a restricted reader. |

The emitted bucket policy is **authoritative**: it replaces every other statement on the bucket. When no grantee is left in `cross-account` mode, the resource gets a plan-time `count` of zero, so the bucket's own policy is untouched. Exposes on one bucket that each add statements must use the same `bucketPolicy` value, and their statements are merged into the bucket's one policy. An expose set to `none` adds none and does not block the others.

`bucketPolicy` exists in schema `0.7.6` and later. A `0.7.5` contract gets the `cross-account` behaviour and cannot opt back.

<a id="restricted-readers-0-56-0"></a>

*(since 0.56.0)* **A reader the contract restricts gets no statement:** one with a denied or masked column, a row filter, `excludedColumns` or a `columns` list, a grantee without `SELECT` or `ALL`, and nobody gets one through another expose over the same files that the restricted table keeps something from. Every reader of a table with `governance.lakeFormation.rowFilter` counts as restricted. `bucketPolicy: all-grantees` beside such a reader is refused (`lakeformation-bucket-policy`). The statement names the place the Glue table has, so a grant opens the files of its own table only: without `location.path`, `<database>/<table>/`; a grant on a database without `location.table` opens no files.

::: warning Before the first apply after the upgrade
- **A bucket whose policy forge-cli has not written yet:** the first `fluid apply` that writes one replaces the bucket's whole policy, a `Deny` in it included, and the data-loss gate does not see that. To keep it, set `bucketPolicy: none` on every expose whose files are in that bucket.
- **A bucket whose policy an earlier version has written:** `none` does not keep it, the next apply removes it. Save it first. To keep rules that other people added, follow the data-loss gate below before that apply.
- **Who loses direct access to the files,** for the whole table, and the right to decrypt with `kms: product`: readers in another account that the contract restricts; grantees there without `SELECT` or `ALL`, such as one with `DESCRIBE` or `INSERT` alone; an account granted as a whole that a restricted role belongs to, with its other roles; and a reader of another expose over the same files that the restricted table keeps something from, or that a column's allow list does not name.
- **A reader in another account who read more of the bucket than its tables** loses the rest. Grant it the other tables it needs.
- If a build keeps a table's files elsewhere than `<database>/<table>/`, name that place in `location.path`. `fluid verify` shows where the Glue table is.
:::

The way back for a restricted reader is Lake Formation: set `registerLocation: true`, and the reader comes in through Athena, EMR, Glue or Redshift, which apply the restrictions. `governance.lakeFormation.rowFilter` alone does not filter what a reader gets through Lake Formation: forge-cli creates that filter and grants it to nobody. Use `policy.authz.rowFilters`, which grants each named reader the filtered rows only. With `kms: product`, `bucketPolicy: none` also ends the right of readers in other accounts to decrypt.

**Locations that are not registered.** `fluid validate`, `plan` and `apply` warn of a restriction on a location that is not registered with Lake Formation: whoever has S3 rights on the files reads every column and row. Register the location and take those rights away. `registerLocation: true` without a `location.bucket` warns too. Written out, `registerLocation: false` says that somebody else registers the location, and the warning becomes a note. `fluid validate --strict` fails for a restricted reader where `registerLocation` is left out, and for `registerLocation: true` without a `location.bucket`. A contract that has `false` only because it is the default should leave it out: otherwise `--strict` does not stop for a restriction that nothing protects. With `registerLocation: true`, `fluid destroy` of the product takes the registration away, whoever made it. Where a Spark job of forge writes the table, the location is registered with that job's role: before `fluid destroy`, ask whoever registered it first.

**`fluid verify`** reads the live bucket policy (`s3:GetBucketPolicy`) and fails where it lets a restricted reader read the objects, until the next apply. Where the policy may not be read, or a condition or `Deny` may keep the reader out, it warns and the exit code stays 0. It warns too of a statement for the whole account that owns the bucket.

**The data-loss gate** judges a bucket policy by its statements: taking out one that only lets readers in needs no `--allow-data-loss`. Anything else does, a rewrite that loses a `Deny` that forge did not write too. To keep such a policy, take it out of the state (`tofu state rm`, the message names the address), set `bucketPolicy: none` on every expose of that bucket before the next apply, and take the `FluidLfBucketList` and `FluidLfBucketGet` statements of restricted readers out by hand.

::: warning Upgrading from before 0.16.3
Grants used to put every grantee, same-account ones included, into the bucket policy. The default is now `cross-account`, so a same-account principal that read the objects directly from S3 (not through Athena or another Lake Formation engine) loses that access on the next apply. Set `bucketPolicy: all-grantees` under `fluidVersion: "0.7.6"` to restore the old policy; since 0.56.0 that is refused beside a restricted reader.
:::

### Masking at landing

`policy.privacy.masking` is applied by the DuckDB acquisition runner, inside the `COPY` and after the quality gates, so the S3 object and the dead-letter queue hold treated values, not cleartext. It is not applied by other engines (a `python` build, for example), and no AWS resource is emitted for it.

```yaml
exposes:
  - exposeId: subscribers
    policy:
      privacy:
        masking:
          - column: msisdn
            strategy: hash
    contract:
      schema:
        - name: msisdn
          type: string
```

| Strategy | What lands | Secret, from the environment |
|----------|------------|------------------------------|
| `hash` | 64 lowercase hex characters: SHA-256 of salt and value | `params.saltEnv` names the variable; default `FLUID_PII_HASH_SECRET`, at least 16 bytes |
| `mask` | The value with every character but the first `keepFirst` (default 0) and last `keepLast` (default 4) replaced by `*` | None |
| `tokenize` | 32 lowercase hex characters: HMAC-SHA256 of the value | `params.keyEnv`; default `FLUID_PII_TOKENIZATION_KEY`, at least 32 bytes |
| `encrypt` | `aesgcm:v1:` and the base64url ciphertext (AES-GCM) | `params.keyEnv`; default `FLUID_PII_ENCRYPTION_SECRET_KEY`, the base64 of 16, 24 or 32 bytes |

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A rule's `params.saltEnv` or `params.keyEnv` must name a variable that starts with `FLUID_PII_` (for example `FLUID_PII_MEMBERS_SALT`), and a project `.env` cannot set one: export it in the shell or CI environment.

The build is refused, before any rows move, for `k_anonymity` (a property of a whole table, not of one value), for parameters the strategy does not take, for a literal `salt` or `key` in `params`, for an unset or too-short secret, and for a column whose declared type is not a string, because `hash`, `mask`, `tokenize` and `encrypt` land a string. Set the secret in the environment that runs the build, never in the contract. Quality gates run on the source values, before the rewrite.

With `fluidVersion: "0.7.7"` (preview), `scale`, `shift` and `permute` also apply at landing and keep the column's type; see [Masking that keeps a column's type](../concepts/masking-distortions.md), including what `fluid verify` cannot check for them.

`fluid verify` fails (CRITICAL) a masked column whose landed values lack the strategy's shape, so a table that declares masking but holds cleartext in that column, loaded by a `python` build or by hand, fails the check. See [Verify on AWS](#verify-on-aws). For the strategies in full, see [masking at landing](../advanced/source-aligned-acquisition.md#masking-at-landing) and [tag PII](../recipes/tag-pii.md). What the platform enforces across clouds is on [Governance](../advanced/governance.md#what-the-platform-enforces).

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* `fluid validate` notes, and `fluid plan` prints, an AWS expose that declares `policy.privacy.masking` which nothing applies. When a build writes the expose, the note says: `exposes[members]: aws does not apply the declared policy.privacy.masking (phone). The build that writes this expose must treat these columns; fluid verify checks the landed values. An acquisition build on DuckDB applies it at landing.` When no build in the contract writes it, it says that whatever lands the rows must treat the columns. It is a note, so `--strict` and `fluid ship` still pass. *(since 0.57.0)* It is an error when the build that writes the expose is an acquisition build on `dlt`, `meltano`, `airbyte`, `debezium` or `kafka-connect` that cannot treat the columns. Both variants and their fixes are in [Validation notes](../cli/validate.md#masking-that-nothing-applies).

### Encryption at rest and retention

*0.7.6.* Both fields need `fluidVersion: "0.7.6"` or later and apply to a bucket this product owns.

```yaml
fluidVersion: "0.7.6"
exposes:
  - exposeId: bitcoin_prices_table
    lifecycle:
      retention: P90D
      expire: true
    binding:
      platform: aws
      format: parquet
      location:
        database: crypto_data
        table: bitcoin_prices
        bucket: "{{ env.S3_BUCKET }}"
        path: data/bitcoin/prices/
        region: eu-west-1
      encryption:
        kms: product
```

Added to the example's module: `aws_kms_key`, `aws_kms_alias`, `aws_s3_bucket_server_side_encryption_configuration` and `aws_s3_bucket_lifecycle_configuration`.

**Encryption.** `binding.encryption.kms` takes:

| Value | Result |
|-------|--------|
| `product` (the default when the block is present) | A customer managed key for each bucket this product owns, with rotation on, the alias `alias/fluid/<contract id>/<bucket>` (every character of the id but a letter, a digit and `_` written as `_`, dots of the bucket as `-`) and a seven-day deletion window, as the bucket's default SSE-KMS with an S3 Bucket Key. |
| `alias/<name>`, or a key or alias ARN | An existing key. It is looked up at plan time, so the applying identity needs `kms:DescribeKey` on it, and the plan fails unless the key is `Enabled` and a symmetric encryption key. With `registerLocation` it must be customer managed: `alias/aws/s3` is refused. |
| `none` | Nothing is emitted; S3 uses its default SSE-S3. |

The key policy of a `product` key lets the account's IAM policies decide who uses it. When the binding has `governance.lakeFormation`, it also lets the Lake Formation service-linked role use the key, so a principal querying through Athena with credentials Lake Formation vends needs no KMS permission of its own. A grantee that the bucket policy lets read objects directly gets `kms:Decrypt`, through S3 only. The identity that writes the data needs `kms:GenerateDataKey` and `kms:Decrypt` from IAM. A key on a shared (pool) bucket is the pool owner's: `product` is refused there, and a named key is only checked.

::: warning Dropping `encryption` keeps the data under a key that is deleted
Removing the block, or naming another key, removes the product key while the bucket keeps the objects encrypted with it. They become unreadable when the seven-day deletion window ends, unless you rewrite them or cancel the deletion (`kms:CancelKeyDeletion`). `fluid apply` refuses that plan without `--allow-data-loss`.
:::

**Retention.** `lifecycle.retention` is an ISO-8601 duration. It stays a declaration until `expire: true` turns it into a rule:

- One rule per expose in the bucket's lifecycle configuration, filtered to the binding's prefix (`location.path`, else `<database>/<table>/`). A binding with neither is refused, so no rule expires a whole bucket.
- It expires current objects `retention` after they are written. Years count as 365 days and months as 30; a part of a day rounds up to a whole one.
- It removes a noncurrent version one day after it stops being current and aborts an incomplete multipart upload after seven days, or after the retention period if that is shorter.
- A rule for `fluid verify`'s own result prefix, `.fluid/athena-results/`, is added at the shortest retention declared on the bucket.
- Two exposes whose prefixes contain each other, with different schedules, are refused (`retention-overlap`).

The lifecycle configuration is **authoritative for the whole bucket**: S3 keeps one, so rules Forge did not write are replaced. Forge therefore writes it only on a bucket the product owns. On a shared pool bucket nothing is written, the pool's owner holds the rule, and `fluid verify` checks it. An existing bucket's rules and default encryption are imported with the bucket, so the plan shows them changing in place.

Removing the last `expire` on a bucket, or the key, removes a resource that holds policy. `fluid apply` refuses that plan without `--allow-data-loss`; removing a Lake Formation grant is a revocation and is not gated.

`exposes[].lifecycle.retention` is separate from the top-level `retention:` block that sweeps run state and logs; see [`fluid retention`](../cli/retention.md).

### accessPolicy on AWS

`accessPolicy.grants` is the cloud-neutral statement of who may read. It is a top-level block of the contract, not a field of an expose; under `exposes[]` it is a schema error. The AWS emitter does not write it: on AWS, access is the binding's `governance.lakeFormation.grants`. A contract with `accessPolicy.grants` and an aws binding that has no Lake Formation grants gets a validate warning, and `--strict` turns it into exit 1:

```text
⚠️  1 warning(s)

Validation Warnings:
====================
 1. accessPolicy.grants are not enforced on aws binding(s) bitcoin_prices_table:
the AWS emitter does not write accessPolicy, and these bindings declare no
governance.lakeFormation.grants, the AWS form of who may read the table. Add
them to the aws overlay's binding (column restrictions then narrow them).
```

A pipeline that runs `fluid validate --strict` fails on it; stage 2 of the [11-stage pipeline](../walkthrough/11-stage-pipeline.md) does. Without `--strict` it is a warning. Add `lakeFormation` grants to the aws binding, for example in the aws overlay of a contract that also targets GCP (see [per-environment overlays](../recipes/per-environment-overlays.md)). The warning is raised only when no grant exists; a binding with Lake Formation grants does not trigger it.

*(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* `fluid plan` and `fluid apply` print the same warning, on a line that starts `Warning: `, and write nothing of it to `plan.json`. `policy.authz.readers` and `policy.authz.writers` on an AWS expose grant no table access either: `fluid validate` adds a note (never a warning, so `--strict` passes), and `fluid plan` and `fluid apply` print it, that `governance.lakeFormation.grants` give access.

*(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* An Iceberg expose in a catalog other than Glue cannot take Lake Formation grants, so its warning asks you to grant access in that catalog instead:

```text
 1. accessPolicy.grants are not enforced on aws binding(s) orders (lakekeeper): their Iceberg tables live in a catalog other than Glue, and the AWS emitter writes access only as Lake Formation grants on a Glue table. Grant access in that catalog.
```

*(since 0.33.0, [forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993))* `fluid generate iac` and `fluid apply` still write no grant in that catalog. For a Lakekeeper table, `fluid policy compile` writes a Lakekeeper binding, and [`fluid policy apply`](../cli/policy-apply.md#lakekeeper-tables) applies it in Lakekeeper itself.

`fluid policy-compile` still reads `accessPolicy.grants` and writes IAM bindings, which you can use as a starting point for IAM policies. Nothing applies those IAM bindings:

```bash
fluid policy-compile contract.fluid.yaml --out runtime/policy/bindings.json
```

```json
{
  "bindings": [
    {
      "provider": "aws",
      "resource_type": "s3.bucket",
      "resource_id": "{{ env.S3_BUCKET }}",
      "bucket": "{{ env.S3_BUCKET }}",
      "region": "eu-west-1",
      "principal": "role:data-analyst",
      "actions": ["s3:GetObject", "s3:ListBucket"]
    },
    {
      "provider": "aws",
      "resource_type": "glue.table",
      "resource_id": "crypto_data.bitcoin_prices",
      "database": "crypto_data",
      "table": "bitcoin_prices",
      "region": "eu-west-1",
      "principal": "role:data-analyst",
      "actions": [
        "glue:GetTable",
        "glue:GetDatabase",
        "athena:StartQueryExecution",
        "athena:GetQueryResults"
      ]
    },
    ...
  ],
  "warnings": []
}
```

Each principal gets one entry for the bucket and one for the Glue table. *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* An Iceberg expose in a catalog other than Glue gets the bucket entry only, and a warning (`Iceberg expose 'orders' is cataloged in 'lakekeeper', not AWS Glue, so no table grant was compiled ...`). *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* The command also prints the warning, at WARNING level; see [Warnings](../cli/policy-compile.md#warnings). *(since 0.33.0, [forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993))* A table that Lakekeeper catalogs also gets a Lakekeeper binding, and that warning is no longer printed. When the binding lacks a location key, a different warning names the missing keys; see [Lakekeeper tables](../cli/policy-compile.md#lakekeeper-tables). The permissions map to two action sets: any of `write`, `insert`, `update` or `delete` selects the write set (`s3:PutObject`, `s3:DeleteObject`, `s3:GetObject`, `s3:ListBucket`, and `glue:CreateTable`, `glue:UpdateTable`, `glue:DeleteTable`); every other permission selects the read set shown above. Placeholders in the bucket stay literal, and the principals are written as the contract names them.

`fluid policy-apply` enforces nothing for AWS tables: the aws provider has no standalone policy applier, and the command exits 0. (Bindings for a table that Lakekeeper catalogs are applied to Lakekeeper.)

```console
$ fluid policy-apply runtime/policy/bindings.json --mode enforce
...
⚠️  No policy bindings were enforced: the 'aws' provider has no standalone policy applier. `fluid apply` (stage 7) writes access on AWS only as the binding's governance.lakeFormation grants (and the column restrictions and row filters that narrow them); accessPolicy grants on a binding with no Lake Formation grants are applied by neither command.
```

### Data Sovereignty

The `sovereignty` block enforces region restrictions **before** any infrastructure is deployed:

```yaml
sovereignty:
  jurisdiction: "EU"
  dataResidency: true        # a boolean — "must this data stay in the jurisdiction?"
  allowedRegions: [eu-central-1, eu-west-1]
  deniedRegions: [us-east-1, us-west-2]
  crossBorderTransfer: false
  regulatoryFramework: [GDPR]
  enforcementMode: strict   # advisory and audit do not soften the check of the module's region below
```

*(since 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* `fluid generate iac` and `fluid apply` also check every AWS expose. That check follows `enforcementMode`: `advisory` and `audit` warn, except for a denied region. When the exposes name several regions, or none, the module goes to the shell's region: `AWS_REGION`, then `AWS_DEFAULT_REGION`, then the profile. That region is checked too. When both variables are set to different regions, the refusal names both. It does not show the value of the shell's region.

#### Which key holds what (since 0.15.0)

| Key | Type | What AWS does with it |
|-----|------|-----------------------|
| `allowedRegions` | list of regions | The residency allow-list. A binding region outside it is refused *(since 0.15.0 — this is the key the list is read from)* |
| `deniedRegions` | list of regions | Refused outright, and deny beats allow *(since 0.15.0 — it was never consulted before)* |
| `dataResidency` | boolean | "Must this data stay inside the declared jurisdiction?" It is **not** a region list, and it does not gate `allowedRegions` |
| `jurisdiction` | e.g. `EU`, `UK`, `US` | Checked against the jurisdiction the binding region resolves to |
| `enforcementMode` | `strict` / `advisory` / `audit` | Decides the severity in the checks `fluid validate` runs, see [Sovereignty enforcement modes](../advanced/governance.md#sovereignty-enforcement-modes-since-0-15-0). The check of the module's region by `fluid plan`, `fluid generate iac` and `fluid apply` blocks in every mode, and refuses `jurisdiction: Global` too |

::: warning Newly blocking in `0.15.0`
The AWS util read the region allow-list *out of* `dataResidency`, which every
bundled schema from `0.7.1` to `0.7.6` types as a **boolean**. So
`dataResidency: true` — the schema default — raised `TypeError: argument of type 'bool' is not a container or
iterable`, while `dataResidency: false` skipped the check in silence. The strict
setting was the one that broke and the permissive one was the one that worked,
which is exactly backwards for a governance control.

**An AWS contract binding outside its own `allowedRegions` now exits 1, where the
module was previously written to disk with exit 0.** A contract declaring
`allowedRegions: [eu-west-1]` and binding to `eu-south-1` is the measured case.
`allowedRegions` is enforced whatever `dataResidency` says, deliberately: gating it
on the boolean would make the AWS provider quietly more permissive than the
`fluid validate` stage before it, and an omitted key reads as falsy in Python, so
"unspecified" would have meant "opt out" for the field whose schema default is the
strict setting.

Two non-schema shapes that exist in the wild — a list under `dataResidency`, and
the dict `fluid import` used to emit — are still read as a fallback **only when
`allowedRegions` is absent**, with a warning naming the right key. They are never
merged into a present `allowedRegions`: every region an invalid key could
contribute is by construction one the valid allow-list deliberately excluded.
:::

`fluid generate iac` also stopped writing a module after the provider refused the
contract *(since 0.15.0)*. The native planner ran inside a best-effort
`except Exception` that logged at DEBUG and returned no actions, and that check is
the only place AWS enforces jurisdiction and residency — so a contract bound outside
its declared jurisdiction logged the violation and then emitted `main.tf.json`
anyway, exit 0. An EU-jurisdiction contract bound to `us-east-1` now exits 1 and
writes no module. The provider's handler also caught only the jurisdiction error and
not its residency sibling, so every residency refusal skipped the
`sovereignty_violation` audit event — the one refusal an operator most needs in the
log was the one missing from it.

#### Sovereignty tags

An S3 bucket and a KMS key that the product owns carry the tags `fluid_jurisdiction`,
`fluid_residency` (`true` or `false`) and `fluid_regulation` from the `sovereignty` block, with
values in lower case. No tag lists the allowed regions. Key AWS Config rules and tag-based SCPs
on these names.

#### Region → jurisdiction *(since 0.15.0)*

AWS regions now resolve through botocore's shipped `endpoints.json` — the partitions
it lists, GovCloud and the EU Sovereign Cloud (`eusc-de-east-1`) included — instead
of a hand-kept table, so a new AWS region arrives by upgrading `boto3` rather than by
waiting for a FLUID release. **Verdicts change on contracts nobody edited:**
`eu-west-2` (London) resolves to `UK` rather than `EU`, and `ap-southeast-1`
(Singapore) and `ap-northeast-2` (Seoul) resolve to `SG` and `KR` rather than a
pass-anything `Global`. An EU-pinned contract bound to any of the three passed
`0.14.1` silently and now fails; a `UK`-pinned contract bound to `eu-west-2` stops
being a false positive. The AWS provider had kept a second table that disagreed with
the canonical engine and now delegates to the one table — full detail in
[Sovereignty enforcement modes](../advanced/governance.md#sovereignty-enforcement-modes-since-0-15-0),
under "The region → jurisdiction table is derived".

## Verify on AWS

*(since 0.54.0)* The `fluid_contract` parameter of a Glue table holds the contract as its author wrote it: `{{ env.NAME }}` placeholders stay, and a credential that forge recognises is masked. `fluid apply` leaves the record of an existing table as it is, and `fluid verify` warns, without failing, when an earlier record may hold a credential or the value of a variable. See [the upgrade notes](../upgrading.md#changes-in-0-54-0). What is and is not masked: [What forge recognises as a credential](../concepts/governance-policy.md#what-forge-recognises-as-a-credential-in-the-texts-it-publishes).

The checks, the Athena flags, the result-location order and the IAM list are in [`fluid verify`](../cli/verify.md#s3-and-glue-athena). `fluid verify` checks a binding with `platform: aws`, a `format` of `parquet` or an Iceberg table in the Glue catalog, and `location.database`, `location.table` and `location.bucket`. It runs in the binding's region and checks the live account against the contract. Another binding is reported as having no verifier. That fails the run when nothing at all was verified under `--strict` or `--fail-on-warning` (unless `--warn-only` is set), and always under `--require-every-port`.

```bash
fluid verify contract.fluid.yaml --env dev --strict --out runtime/verify-report.json
```

| Check | How | When it fails |
|-------|-----|---------------|
| The table exists | `glue:GetTable` | Error, exit 1. In a reference-only contract (a build with `pattern: reference`, `hybrid-reference` or `external-reference`) it is INFO. |
| Columns match | Glue columns and partition keys against `contract.schema` | A missing column or a changed type is CRITICAL; an extra column is INFO. |
| The table reads the binding's prefix | Glue `StorageDescriptor.Location` against `s3://<bucket>/<path>` | CRITICAL |
| Athena can read it | `SELECT COUNT(*)`, polled until it finishes or times out | A failed, cancelled or timed-out query is an error, exit 1. |
| It holds what the build landed | The count against the run records of the acquisition build that writes the expose | CRITICAL, by the rule below. |
| It is fresh | Iceberg only, `qos.freshnessSLO` against the age of the newest write in `$snapshots` | CRITICAL, or a warning with `--warn-only`. |
| It is not empty | The same count | CRITICAL. INFO with no run of its own to compare with, where the contract writes down a reference pattern. |
| Masked columns landed treated | For `policy.privacy.masking`: counts of values that lack the strategy's shape; no value leaves the query | One such value is CRITICAL. |
| Retention | For `lifecycle {retention, expire: true}`: `s3:GetLifecycleConfiguration`, the earliest `Expiration.Days` of the enabled rules covering the prefix, against `retention` | No such rule, another number of days, or a rule that expires some objects sooner: CRITICAL. |
| Encryption | For `binding.encryption`: `kms:DescribeKey` must answer `Enabled`, then `s3:HeadObject` on up to 1000 objects under the prefix | A key that is not `Enabled`, or an object that is not `aws:kms` with that key: CRITICAL. No object yet: INFO. |
| Column restrictions | For `columnRestrictions`: `lakeformation:ListPermissions` on tables. No `SELECT` of a read grantee, of a denied principal or of `IAM_ALLOWED_PRINCIPALS` reaches a column it may not read, including grants made outside the contract | CRITICAL. |

CRITICAL fails `--strict`. `--fail-on-warning` also fails a mismatch that is not critical, such as an extra column. A check that only reports that there was nothing to compare, such as no object yet, does not fail the run. An error fails the command with or without `--strict`.

The column-restrictions check lists the permissions the caller can see, so **it must run as a Lake Formation administrator**. When the contract's own grants are missing from the listing, it reports an error, not a pass, because a partial listing cannot be trusted.

A partitioned table without Athena partition projection is counted over the partitions registered in Glue only. When that count is 0, verify says so and names the command, `MSCK REPAIR TABLE <table>`. A table with only some of its partitions registered gets a low count and no hint.

**Which run the count is held to.** A build writes a run record under `.fluid/runs/<contract id>/<build id>/runs/<run id>.json` in the contract directory. A CI pipeline that runs verify on another machine must carry over that directory and the trust folder under `FLUID_USER_HOME` (default `~/.fluid`): a record that this machine did not sign is not used, so the count is then reported without a comparison and only an empty table fails. Verify takes the newest run that landed in this table and compares by the mode that run recorded:

| Recorded mode | Rule |
|---------------|------|
| `full_refresh` | The count equals that run's row count. For a partitioned Parquet table it is at least that count. |
| `incremental_append` | The count is at least the sum of the runs back to and including the last `full_refresh`. |
| Anything else | Reported, never gated: a merge, dedup, CDC or streaming load can update or delete rows. Only an empty table fails. |

**Options.**

| Flag | Env var | Default |
|------|---------|---------|
| `--athena-output-location S3_URI` | `FLUID_ATHENA_OUTPUT_LOCATION` | The workgroup's location, else `s3://<binding bucket>/.fluid/athena-results/` |
| `--athena-workgroup NAME` | `FLUID_ATHENA_WORKGROUP` | `primary` |
| `--athena-timeout SECONDS` | `FLUID_ATHENA_TIMEOUT_SECONDS` | `300` |

The flag wins over the variable. A workgroup that enforces its own output location always wins, and a location inside the table's own prefix is refused. Each run leaves Athena's small result objects at the location used; the lifecycle rule `fluid apply` writes for the default prefix expires them when retention is declared, and otherwise you expire them with a rule of your own.

**IAM the verifying identity needs:**

- `glue:GetTable` and `glue:GetDatabase`, plus `glue:GetPartitions` for a partitioned table.
- `athena:GetWorkGroup` (optional), `athena:StartQueryExecution`, `athena:GetQueryExecution`, `athena:GetQueryResults` and `athena:StopQueryExecution`.
- `s3:GetObject` on the table's prefix, and read and write on the results prefix.
- `s3:ListBucket`, `s3:GetBucketLocation` and `s3:ListBucketMultipartUploads` on the bucket.
- With a registered location: `lakeformation:GetDataAccess` and a Lake Formation `SELECT` grant on the table.
- With declared retention: `s3:GetLifecycleConfiguration`. With a declared key: `kms:DescribeKey`, and `kms:GenerateDataKey` and `kms:Decrypt` on it for the result file.
- For the column check: `lakeformation:ListPermissions`, as a Lake Formation administrator, and `lakeformation:GetDataCellsFilter` when a grant goes through a data cells filter.

## Upgrading an existing AWS contract

The release notes for [`0.16.0`](../RELEASE_NOTES_0.16.0.md) and [`0.17.0`](../RELEASE_NOTES_0.17.0.md) and the [upgrade guide](../upgrading.md) have the full lists.

- **`0.16.2`:** a Parquet Glue table gets Athena's storage classes on re-apply. The module pins the binding's region, and `fluid apply` refuses a move between regions; see [Region](#region).
- **`0.16.3`:** the default `bucketPolicy` no longer gives same-account grantees a direct S3 read; see [Bucket policy](#bucket-policy). `governance.lakeFormation.admins` was always authoritative, and the bundled schemas now say so.
- **`0.16.5`:** DuckDB builds treat masked columns at landing, and `fluid verify` fails a cleartext one. `AWS_ENDPOINT_URL[_S3]` reaches DuckDB.
- **`0.17.0`:** a column restriction on an aws binding with no Lake Formation grants is refused, and `accessPolicy.grants` on an aws binding with no Lake Formation grants warns; see [Column restrictions](#column-restrictions) and [accessPolicy on AWS](#accesspolicy-on-aws).
- **`0.18.0`:** contract SQL runs in a DuckDB sandbox and `$ref` stays inside the contract's directory tree; see [Where a build lands data](#where-a-build-lands-data).
- **since 0.20.0, [forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707):** an Iceberg expose whose `location.catalog` is not `glue` keeps its S3 bucket and loses its Glue database and table. On a contract an earlier release applied, `fluid apply` stops with `iceberg_catalog_move_blocked` and prints the `tofu state rm` commands that release them; see [Upgrading an AWS contract that names another catalog](../advanced/source-aligned-acquisition.md#upgrading-an-aws-contract-that-names-another-catalog). A Kafka Connect sink on Glue starts, where it failed at startup before.
- **since 0.20.0, [forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709):** the `iceberg_catalog_move_blocked` guard flags an expose's Glue database and table when that expose's own Glue table is in state, so a Glue database left by a removed expose no longer blocks the apply. An expose that names a `location.database` and no `location.table` has no Glue table, so its Glue database is flagged when state holds it and the module no longer declares it. When the guard cannot read the state, it logs an `iceberg_catalog_move_probe_skipped` WARNING. `fluid diff` refuses an Iceberg `location.catalog` value FLUID does not know, as `fluid validate` and `fluid apply` do, and a typo no longer also draws a Lake Formation refusal. See [Upgrading an AWS contract that names another catalog](../advanced/source-aligned-acquisition.md#upgrading-an-aws-contract-that-names-another-catalog).
- **since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714):** `fluid apply` validates the contract against its schema before it plans, in every mode. A contract `fluid validate` rejects used to reach `tofu` and could apply with exit 0; it now stops with `apply_contract_invalid`. Run `fluid validate contract.fluid.yaml --env <env>` before you upgrade. See [Contract validation](../cli/apply.md#contract-validation).
- **since 0.20.0, [forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715):** a contract with `orchestration.engine: airflow` and an `orchestration.schedule` fails `fluid apply` and `fluid generate iac` with `unsupported_binding`, kind `mwaa-environment-not-emitted`. It used to apply with exit 0 and create no MWAA environment. Through 0.51.x the fix was `orchestration.engine: none`, which scheduled through EventBridge Scheduler; since 0.52.0 that is refused too. Run the DAGs on an MWAA environment you own, or use a scheduler or CI; see [Scheduling on AWS](#scheduling-on-aws). Planned operations the module does not create are now named in a WARNING line.
- **Since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787):** S3 state is locked on OpenTofu 1.10 or newer. Every role that plans or applies needs `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on `<key>.tflock`, or `FLUID_TOFU_S3_LOCKFILE=0`; see [Locking](../concepts/state.md#locking).
- **Since 0.27.0, [forge-cli #793](https://github.com/Agenticstiger/forge-cli/pull/793):** column types reach Glue faithfully or are refused. A bare `array`, `struct`, `map`, `object`, `record` or `row` column fails `fluid validate`, `fluid generate iac` and `fluid apply` with `column-type`, where it validated and was written as `string`; from contract 0.7.7 a `struct`, `record`, `row`, `array` or `map` column that declares its `fields`, `element`, or `key` and `value` is written as the nested type. The first apply on a table an earlier release created changes the types of columns that were `string`, and needs `--allow-data-loss`. See [Column types](#column-types).
- **Since 0.27.0, [forge-cli #794](https://github.com/Agenticstiger/forge-cli/pull/794):** a schedule is never dropped silently. A dotted or long contract id gets a valid, hashed name; an AWS plan the validator refuses now fails `fluid generate iac` and `fluid apply` even without a schedule; a plan that emitted the scheduled Lambda warned `schedule_placeholder_lambda` (the Lambda and the warning are gone since 0.52.0). See [Schedule names and refusals](#schedule-names-and-refusals).

- *(since 0.31.0, [forge-cli #897](https://github.com/Agenticstiger/forge-cli/pull/897))* *(since 0.31.0, [forge-cli #900](https://github.com/Agenticstiger/forge-cli/pull/900))* *(since 0.31.0, [forge-cli #907](https://github.com/Agenticstiger/forge-cli/pull/907))* Three kinds of contract that used to be accepted are refused. A row filter or column restriction with a read grant that could undo it fails with `row-filter-unenforceable` or `column-restriction-unenforceable`; a contract that plans `iam.bind_glue_database`, `iam.bind_s3_bucket`, `athena.create_view`, `redshift.ensure_schema`, `redshift.ensure_table` or `events.ensure_schedule` fails with `aws-op-not-emitted`; and `governance.lakeFormation.admins`, or `tagDefinitions` without `packaging.containers.lfTagVocabulary: isolated`, fails with `lakeformation-admins-not-in-a-product` or `lakeformation-tag-vocabulary-not-owned`. See [Who a grant, a row filter and a column restriction name](#who-a-grant-a-row-filter-and-a-column-restriction-name), [Planned operations the module does not create](#planned-operations-the-module-does-not-create) and [Account-wide Lake Formation objects](#account-wide-lake-formation-objects).
- **`0.56.0`:** a table that forge only maintains is forgotten from the OpenTofu state, not destroyed (read [A table forge does not write](../advanced/spark-iceberg-aws.md#a-table-forge-does-not-write) before you remove or move such an expose); a `duckdb` build registers the partitions of an unprojected table; a bucket written as an address, an `aws` binding with a bucket and no `location.path` under a build, two objects at one OpenTofu address and a cloud expose beside a local one are refused; `fluid generate iac` checks the schema. See the [upgrade guide](../upgrading.md).
- **`0.54.0`:** a contract that the AWS planner cannot read is refused by `fluid generate iac`, `fluid plan` and `fluid apply`, with the exceptions the upgrade notes list, and can make `fluid validate`, `fluid diff --exit-on-drift` and `fluid verify --state-drift` fail. A project `.env` also sets fewer names. See [Changes in 0.54.0](../upgrading.md#changes-in-0-54-0).

## How far this has been exercised

The forge-cli release notes record how each part was checked. The `parquet` SerDe fix was measured against a real AWS account, as was landing a build's rows in S3 through the Glue table (`0.16.0`). The region pin and the region-move guard were exercised against an emulator. The `0.16.5` retention, encryption, masking and endpoint changes ran against moto and DuckDB writing to a moto S3 server; moto enforces neither key policies nor Lake Formation.

The column-restriction grants and `fluid verify`'s Lake Formation check were tested against moto's stored grants. A grant of the shape `0.17.0` emits (excluded columns beside `wildcard`) was applied and enforced on a real account from `0.16.6`, written by hand in the overlay. What is not proven is the Lake Formation half against a real account as `0.17.0` derives it from `columnRestrictions`. Confirm that behaviour on your own account with `fluid verify` before you rely on it. The GCP half was measured against real Google Cloud on 4 October 2026; see [Governance parity](../concepts/governance-parity.md#what-has-been-proven).

## CI/CD pipeline

The AWS example uses the same Jenkinsfile as GCP and Snowflake, the [Universal Pipeline](../walkthrough/universal-pipeline.md). The stages that touch AWS:

| Stage | Command | What happens on AWS |
|-------|---------|---------------------|
| 2 Validate | `fluid validate --strict` | Contract checked against the bundled schema; an aws binding with `accessPolicy` and no Lake Formation grants is a warning, so `--strict` fails |
| 3 Generate artifacts | `fluid generate artifacts` | Writes `policy/bindings.json`, which is advisory on AWS |
| 5 Drift gate | `fluid diff --env aws --exit-on-drift` | Compares the deployed Glue table's columns with the contract and, when the apply state is reachable, reports resources changed outside the apply |
| 6 Plan | `fluid plan` | Execution plan generated |
| 7 Apply | `fluid apply` | S3 bucket, Glue database and table, Lake Formation, KMS and lifecycle resources; with `--mode amend-and-build`, the build then runs and writes its output to S3 |
| 8 Policy apply | `fluid policy-apply` | No-op for AWS tables (Lakekeeper tables are granted); exits 0 |
| 9 Verify | `fluid verify --env aws --strict` | Glue columns, Athena count, masking, retention, encryption, column restrictions |
| Orchestration | `fluid generate schedule --scheduler airflow` | Airflow DAG generated |

See the [11-stage pipeline](../walkthrough/11-stage-pipeline.md) for what each stage does.

## See also

- [Universal Pipeline](../walkthrough/universal-pipeline.md) — The Jenkinsfile the providers share
- [Snowflake Provider](./snowflake.md) — Snowflake Data Cloud integration
- [GCP Provider](./gcp.md) — Google Cloud Platform integration
- [Governance parity](../concepts/governance-parity.md) — one contract, AWS and GCP
- [One contract, two clouds](../recipes/one-contract-two-clouds.md) — deploy the same product to both
- [`fluid verify`](../cli/verify.md) and [`fluid apply`](../cli/apply.md) — Command reference
- [DuckDB sandbox for contract SQL](../advanced/duckdb-sandbox.md) — What a build's SQL can read
- [CLI Reference](../cli/README.md) — Full command documentation
