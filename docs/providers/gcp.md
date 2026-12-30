# GCP Provider

**Status:** ✅ Production Ready  
**Docs Baseline:** CLI `0.54.0`, released on 23 December 2026. A part marked *(since …)* names the release that added it, and a part marked *on forge-cli `main`* is not in a release yet.<br>  <!-- cli-version: historical -->
**Services:** BigQuery, Cloud Storage, Pub/Sub, IAM, Data Catalog policy tags, Cloud KMS

> **Why it matters**
> Ship the same contract to BigQuery without a GCP-specific rewrite.
> Set `binding.platform: gcp` and `fluid apply` compiles the contract to an OpenTofu module for the `hashicorp/google` provider and runs it; with `--mode amend-and-build` it also lands the build's rows in the table it created.

A GCP binding goes through three stages, each driven by the contract:

1. **Provision.** `fluid apply` emits an OpenTofu module (`fluid generate iac` writes the same module for review) and runs `tofu`. These come from that module: datasets, tables, buckets, grants, policy tags, keys and partition expiry.
2. **Land.** In `--mode amend-and-build`, a build whose output is a BigQuery table stages its result as Parquet and loads it with one BigQuery load job.
3. **Check.** `fluid verify` reads the live table and compares it with the contract: schema, location, row count, masking, and the governance the module emitted.

---

## Quick start

### Prerequisites

```bash
# The CLI with the BigQuery client. Add `local` when builds run SQL on DuckDB
# and land the result in BigQuery (see "Loading data").
pip install "data-product-forge[gcp,local]"

# OpenTofu 1.12 or later on PATH: `fluid apply` delegates to it.
tofu version

# Application Default Credentials, read by both OpenTofu and fluid's own BigQuery client.
gcloud auth application-default login

gcloud services enable bigquery.googleapis.com
# Only when the contract uses them:
gcloud services enable storage.googleapis.com      # Cloud Storage bindings
gcloud services enable pubsub.googleapis.com       # Pub/Sub bindings
gcloud services enable datacatalog.googleapis.com  # column restrictions (policy tags)
gcloud services enable bigquerydatapolicy.googleapis.com  # column restrictions with access: mask
gcloud services enable cloudkms.googleapis.com     # binding.encryption.kms (0.7.6)
```

*(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* OpenTofu 1.12 is the floor; earlier releases took 1.6.

### A minimal contract

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: analytics.customers_v1
name: Customer Analytics
domain: analytics

metadata:
  layer: Gold
  owner:
    team: data-engineering
    email: data-engineering@company.example.com

accessPolicy:
  grants:
    - principal: "group:data-analysts@company.example.com"
      permissions: [read, select]

exposes:
  - exposeId: customers
    kind: table
    binding:
      platform: gcp
      format: bigquery_table
      location:
        project: my-project-id
        dataset: analytics
        table: customers
        region: europe-west3      # set it: an omitted region means BigQuery's US multi-region
    contract:
      schema:
        - name: id
          type: INTEGER
          required: true
        - name: email
          type: STRING
```

Review the module, then apply it:

```bash
fluid validate contract.fluid.yaml
fluid generate iac contract.fluid.yaml --out infra
fluid apply contract.fluid.yaml --yes
```

*(since 0.56.0)* `fluid generate iac` checks the contract against the schema first, as `fluid plan` and `fluid apply` do. A misspelled field such as `polcy` ends with `generate_iac_contract_invalid` and writes no module; earlier releases left the field out without a word. If you applied a module that an earlier release wrote for such a contract, read `tofu plan` before you apply the new one.

`fluid generate iac` prints what it wrote:

```text
Wrote OpenTofu module: infra/main.tf.json  (provider: gcp, 4 resources)

Review and apply with OpenTofu:
  tofu -chdir=infra init
  tofu -chdir=infra plan
```

The four resources are the dataset (`location: europe-west3`, `project: my-project-id`), the table with its schema (`INTEGER` becomes `INT64`), one `google_bigquery_dataset_iam_member` granting `roles/bigquery.dataViewer` to the group, and the contract's [decimal marker](#decimal-precision-and-scale), a `terraform_data`. `--provider gcp` is optional: the provider is read from `binding.platform`.

::: tip A starter contract
`fluid init <name> --quickstart --provider gcp` writes a GCP starter from the bundled `fluid.starter-gcp` blueprint, offline. It declares `fluidVersion: 0.7.6`, a placeholder `project: your-gcp-project` and no region; set both before you apply.
:::

---

## Authentication

fluid's BigQuery and Data Catalog clients and OpenTofu's `hashicorp/google` provider authenticate with Application Default Credentials. ADC sources such as `gcloud auth application-default login`, a service-account key file, an attached service account or workload identity federation work, with no key handling in fluid:

| Where you run | What ADC finds |
|---|---|
| A laptop | `gcloud auth application-default login` |
| A GCE VM, GKE pod or Cloud Build step | the attached service account |
| Another cloud or CI system | a Workload Identity Federation `external_account` file named by `GOOGLE_APPLICATION_CREDENTIALS` |

::: warning A project `.env` sets fewer Google names
*(since 0.54.0)* `GOOGLE_OAUTH_ACCESS_TOKEN`, `GOOGLE_IMPERSONATE_SERVICE_ACCOUNT` and other names that steer the cloud tools are ignored in a project's `.env`, with a notice. Without them a run signs in with whatever other Google login it finds, which may be your own. Export them in the shell or in CI. The list is in [What a project's `.env` may set](../advanced/project-dotenv-trust.md#more-names-since-0-54-0).
:::

### Keyless from AWS (Workload Identity Federation)

A pipeline that runs on an EC2 instance with an IAM role can deploy to GCP without a service-account key. `fluid apply` hands `tofu` no `AWS_*` variable for a GCP module, unless the state backend or its encryption key is on AWS, so an identity that reaches Google's library only through `AWS_*` variables is not used. Create a workload identity pool with an AWS provider, let the AWS role impersonate a deploy service account, then write the credential configuration:

```bash
gcloud iam workload-identity-pools create-cred-config \
  projects/<project-number>/locations/global/workloadIdentityPools/<pool>/providers/<provider> \
  --service-account=<deploy-sa>@<project>.iam.gserviceaccount.com \
  --aws --enable-imdsv2 \
  --output-file=gcp-wif.json

export GOOGLE_APPLICATION_CREDENTIALS="$PWD/gcp-wif.json"
fluid apply contract.fluid.yaml --env gcp --yes
```

The file holds no secret: it tells the Google auth library to exchange the instance's AWS credentials for a short-lived GCP token. To scope the pool to one AWS role, map `attribute.aws_role` from `assertion.arn.extract('assumed-role/{role}/')` in the pool provider and grant `roles/iam.workloadIdentityUser` on the deploy service account to that attribute.

---

## Where the resources go

### Project and region are binding fields

`binding.location.project` and `binding.location.region` decide where a BigQuery expose is provisioned, whatever project `gcloud` is set to. The project is written onto the dataset, the table, their IAM members, the key ring and the taxonomy, and the build's load job runs in it, so two BigQuery exposes can target two projects from one contract. A Cloud Storage bucket, an Iceberg warehouse bucket and a Pub/Sub topic take no project from the binding: they go to the provider's project.

| Field | When it is omitted |
|---|---|
| `location.project` | `tofu` uses the provider's project (`GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT`, `CLOUDSDK_CORE_PROJECT`). The build's load job reads the same variables. *(since 0.56.0)* When none of them is set, a DuckDB or inline-SQL build stops before it reads its source: the project of your credentials is not used. dlt also reads `GCP_PROJECT`, `BIGQUERY_PROJECT` and `PROJECT_ID`, and dbt reads `FLUID_PROJECT` and `GCP_PROJECT`. |
| `location.region` | The dataset is created in BigQuery's `US` multi-region. With a `sovereignty` block the contract is refused instead (below). |

*(since 0.56.0)* `fluid diff`, `fluid export`, `fluid generate schedule` and the planner behind `fluid apply` do not use the project of your Application Default Credentials either. `fluid diff` takes `--project` first, whose default is `FLUID_PROJECT`, then the contract, then the four variables above. `fluid export` and `fluid generate schedule` take a `--project` that you type, then the contract, the four variables, then `FLUID_PROJECT`. The planner behind `fluid apply` takes the contract, then the variables. `fluid diff` and `fluid export` stop when nothing names a project. With none named, the module of `fluid generate iac` and `fluid apply` leaves out what `execution.trigger` adds, such as a Cloud Scheduler job, and warns.

::: warning Before 0.16.2
`binding.location.project` was ignored by the GCP module, so resources went to the ambient project. If you applied a contract that names a project with an earlier release, check where its datasets live before the next apply.
:::

### Sovereignty fails closed

With a [`sovereignty`](../concepts/sovereignty.md) block in `strict` mode (the default), a GCP binding that names no region is refused, because the platform would choose where the data lives. Under `advisory` it is a warning, and under `audit` it is only logged. `fluid validate` reports it:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.5)
...
 1. ❌  Binding declares no region, so where its data lives cannot be checked
against the sovereignty policy (the platform would choose)
   💡 Set binding.location.region to one of: europe-west3
```

`fluid generate iac` (`ERR_GENERATE_IAC_FAILED`) and `fluid apply` refuse the same binding with "GCP placement refused by the sovereignty policy". BigQuery's `EU` and `US` multi-regions count as the EU and US jurisdictions.

### One project per environment

Keep the base contract cloud-neutral and put the project in an overlay, or in an environment variable:

```yaml
binding:
  platform: gcp
  format: bigquery_table
  location:
    project: "{{ env.FLUID_GCP_PROJECT }}"
    dataset: analytics
    table: customers
    region: europe-west3
```

`fluid apply`, `fluid plan`, `fluid verify` and, since 0.18.1, `fluid diff`'s live check resolve the placeholder before they touch BigQuery. On 0.18.0, `fluid diff` read the unresolved value and refused the binding as "not a valid id", so a generated pipeline's `--exit-on-drift` stage failed on every run. `fluid generate iac` and `fluid apply` stop on a variable that is unset or empty, naming it and the field, and write no module. See [per-environment overlays](../recipes/per-environment-overlays.md).

### State

See [OpenTofu state](../concepts/state.md) for the key and the one-time move from the pre-0.17.0 key.

`fluid apply` keeps OpenTofu state locally unless you name a backend. `--state-backend gcs://<bucket>/<prefix>` (or `FLUID_STATE_BACKEND`) puts it in Cloud Storage. A bucket with no prefix gets the prefix `fluid/<id>/gcp` when the spec comes from `FLUID_STATE_BACKEND` or the contract has a `packaging` block, so a contract applied to AWS and GCP through overlays keeps two states. Without `--env`, a bucket-only `--state-backend` on any other contract keeps the state at the bucket's root, which every such contract shares: name a prefix, or use `FLUID_STATE_BACKEND`. An earlier per-contract default is migrated with `tofu init -migrate-state`; a state at that key that belongs to another provider is left in place and logged.

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* With `--env` the state is [that environment's own](../concepts/state.md#one-state-per-environment): a per-contract prefix becomes `fluid/<id>/gcp/<env>`, and local state moves into `.fluid/iac/gcp/<id>/<env>/`. State written before is [asked about once](../concepts/state.md#state-kept-without-an-environment). *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* A bucket-only `--state-backend gcs://<bucket>` on a contract without a `packaging` block takes the environment too, with the prefix `fluid/<id>/gcp/<env>` and the id as written. State at the bucket's root, which every such contract shared, is [asked about once and checked before it is copied](../concepts/state.md#the-shared-key).

### After the state was lost

*(since 0.56.0)* `fluid apply` and `fluid plan --tofu` keep a live BigQuery table that is partitioned, or that has a decimal with a precision, when the state is gone. Earlier releases planned to delete it and make it again, which the data-loss check stopped. The table is kept when all of this holds:

- its labels name this product, and it is at the declared place;
- it has the declared partitioning, and the same columns with the same types and modes;
- the contract gives it no new or shorter expiry.

Labels, descriptions and clustering are brought to the contract in place. Row access policies and policy tags that the table has are not taken back into the state. When a table is not kept, the data-loss check names each difference. For a protected table of this product, or one that names no product, it also gives the command that deletes it, since `--allow-data-loss` does not. For a table of another product it says to name another table in the contract.

---

## What `fluid apply` creates

| Contract | Emitted resource |
|---|---|
| An expose that resolves to a BigQuery table | `google_bigquery_dataset` + `google_bigquery_table` with the contract schema |
| An expose that resolves to Cloud Storage | `google_storage_bucket` |
| An expose that resolves to Pub/Sub | `google_pubsub_topic`, and a `google_pubsub_subscription` for `location.subscription` |
| An Iceberg expose | the warehouse bucket (see [Iceberg](#iceberg-on-bigquery-via-dbt-since-0-14-0)) |
| `labels` on the contract and the expose, and the classification and sovereignty fields | resource labels, next to `managed_by: fluid`, `fluid_contract: <id>` and the attribution keys such as `fluid_product_id`. `binding.labels` is accepted and not read |
| `accessPolicy.grants` | `google_bigquery_dataset_iam_member` / `google_storage_bucket_iam_member`; `google_bigquery_table_iam_member` for a grant that names only some exposes of a dataset, or on a pooled dataset ([Access grants](#access-grants-accesspolicy)) |
| `policy.authz.columnRestrictions` | Data Catalog taxonomy, policy tags and reader grants; with `access: mask` a `google_bigquery_datapolicy_data_policy` and its masked readers ([Column restrictions](#column-restrictions-policy-tags)) |
| `policy.authz.rowFilters` *(0.7.6)* | A `google_bigquery_row_access_policy` per filter, and one that selects every row for the other readers ([Row filters](#row-filters)) |
| `exposes[].lifecycle.expire` *(0.7.6)* | DAY partitions with `expiration_ms` ([Retention](#retention-0-7-6)) |
| `binding.encryption.kms` *(0.7.6)* | Cloud KMS key ring and key, used by the dataset and table, and the BigQuery service agent's role on the key ([Encryption](#encryption-at-rest-cmek-0-7-6)) |
| Any BigQuery table | One `terraform_data` marker per contract ([Decimal precision and scale](#decimal-precision-and-scale)) |

::: warning forge-cli 0.55.0 and earlier: builds that could lose rows of a BigQuery table
After a failed `incremental_append` load, the next run skipped its rows. A generated dbt model could also get the name of a table that another build fills. 0.56.0 repairs both, but check the tables that an earlier release built: read [who is affected and what to do](../cli/apply.md#apply-mode).
:::

::: warning A column that the contract does not name
*(since 0.56.0)* `fluid apply` stops when a live BigQuery table has a column that the contract does not name, and names the table and its columns. This covers a column you took out of the contract and one that something else added, such as a dbt model that writes more columns than the contract declares.

- `fluid apply --mode dry-run` names the table and the columns without changing anything. Run it before the first apply after an upgrade.
- `fluid plan --tofu` says that the apply will stop, without the names.
- To keep the column, name it in the contract. To drop it with its values, take it out of the model's SQL too and pass `--allow-data-loss` once. BigQuery itself refuses to drop a partitioning, clustering or key column, or any column of a table with row access policies.
- A contract that names no columns for the table is not stopped, since nothing is dropped.
- The second apply that follows a dbt build ([Governance after a dbt build](#governance-after-a-dbt-build)) is not stopped by a column added since the run's first apply. It drops that column and its values, and warns.

To move values into a new column, add the new column to the contract and apply, copy the values, then take the old column out and apply with `--allow-data-loss`. Do not rename a column in place: a rename would delete the table with all its rows and create it again, so the data-loss check stops it, and `--allow-data-loss` is not the way on.

With forge-cli 0.55.0 and earlier, `fluid apply` deletes a top-level column that the contract does not name, with its data, and does not ask. This happens in the default mode and with `--mode create-only`. `fluid plan --tofu` shows it only as one change (`+0 ~1 -0`), and `--mode dry-run` does not stop on it.

If a column is already gone, BigQuery can restore it with time travel ([DROP COLUMN](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/data-definition-language#alter_table_drop_column_statement)). Time travel covers the past seven days by default, and a dataset can set as few as two ([time travel](https://docs.cloud.google.com/bigquery/docs/time-travel)), so act soon.
:::

### Two tables of one name

*(since 0.56.0)* Two BigQuery tables of one name in two datasets are both created, and so are names in one dataset that differ only in `-` and `_`. Through 0.55.0 the module held one resource for both, and the last expose in the contract won: the other table was missing.

- Such tables have a new address in the OpenTofu state, with the dataset in it, and so have their row access policies and partition triggers. `fluid apply` reads which table the state holds and moves it. All other addresses are unchanged.
- A dataset or table that has one name in two projects got one access member for both, so the readers of one had no access. Each project now gets its own, at a new address. `fluid apply` moves the one the state holds and grants the missing one: look at the grants of both exposes before you apply.
- A missing table is created. One that exists already is adopted and gets the contract's row access policies, so check who could read it. A partitioned table, or one with a decimal that has a precision, is adopted only under the conditions of [After the state was lost](#after-the-state-was-lost).
- If you apply the module of `fluid generate iac` yourself, run the `tofu state mv` commands it prints before you plan. When one of the two tables later leaves the contract, the other one's address changes back, and a plain `tofu apply` of the new module plans to destroy the table that stays: use `fluid apply`, or move its state first. This applies to unattended pipelines too.
- Upgrade every runner that shares a state together, and make saved plans again.

For Cloud Storage buckets, Pub/Sub topics and subscriptions, *(since 0.56.0)* two different names that would share one OpenTofu address are refused by `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac`, which name both.

### One cloud per apply

*(since 0.56.0)* `fluid plan` and `fluid apply` refuse a contract with a GCP expose beside a `local` one, with `apply_mixed_providers`: one apply uses one provider, and the local one would write the BigQuery table as a file on your machine. Pass `--provider gcp` to plan and apply what is on GCP, and move the local exposes to a contract of their own. `--mode amend-and-build` and `replace-and-build` are not refused.

### Column types

Contract types are written as BigQuery types:

| Contract type | BigQuery type |
|---|---|
| `string`, `text`, `varchar`, `char`, `uuid` | `STRING` |
| `integer`, `int`, `bigint`, `smallint` | `INT64` |
| `float`, `double`, `double precision` | `FLOAT64` |
| `numeric`, `decimal(p,s)` | `NUMERIC`. *(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))* `NUMERIC(p,s)` or `BIGNUMERIC(p,s)`: see [Decimal precision and scale](#decimal-precision-and-scale) |
| `boolean` | `BOOL` |
| `timestamp`, `timestamptz`, `timestamp with time zone` | `TIMESTAMP` |
| `datetime` | `DATETIME` |
| `date`, `time`, `json`, `bytes` (`blob`) | `DATE`, `TIME`, `JSON`, `BYTES` |

Through 0.26.0 a bare `array` was written as `ARRAY`, which is not a BigQuery column type, and a `struct` as a `STRUCT` with no fields, which BigQuery rejects at apply, after it created the dataset. The element type of `array(string)` was dropped. `fluid verify` treats BigQuery's legacy names (`INTEGER`, `FLOAT`, `BOOLEAN`, `RECORD`) as equal to `INT64`, `FLOAT64`, `BOOL` and `STRUCT`; see [`fluid verify`](../cli/verify.md#bigquery).

#### Exact, warned and refused types

*(since 0.27.0, [forge-cli #793](https://github.com/Agenticstiger/forge-cli/pull/793))*

Every contract type is classified once, as one of three:

- **Exact.** The BigQuery type holds every value the declared type does.
- **Warned.** A fallback is written and `fluid validate` warns, so `--strict` fails.
- **Refused.** There is no faithful form. `fluid validate`, `fluid generate iac` and `fluid apply` refuse with an `unsupported_binding` error of kind `column-type`.

One function decides for those three commands, so a contract that passes `fluid validate` cannot fail `fluid generate iac` on a type. The type name is matched in lower case, and a parenthesised length is ignored, so `varchar(255)` is `varchar`. A BigQuery view carries no schema and is not checked. The mapping, with every spelling it recognises:

| Contract type | BigQuery type |
|---|---|
| `string`, `str`, `text`, `varchar`, `varchar2`, `nvarchar`, `char`, `nchar`, `character`, `clob`, `uuid`, `uniqueidentifier`, `guid`, `enum` | `STRING` |
| `integer`, `int`, `int2`, `int4`, `int8`, `int16`, `int32`, `int64`, `tinyint`, `smallint`, `mediumint`, `bigint`, `long`, `longint`, `serial`, `bigserial`, `year` | `INT64` |
| `float`, `float4`, `float8`, `float32`, `float64`, `double`, `double precision`, `real` | `FLOAT64` |
| `numeric`, `decimal`, `dec`, `number`, `money` | `NUMERIC` |
| `bignumeric` | `BIGNUMERIC` |
| `boolean`, `bool`, `bit` (`bit(1)`) | `BOOL` |
| `timestamp`, `timestamptz`, `timestamp_tz`, `timestamp_ltz`, `timestamp with time zone`, `timestamp without time zone` | `TIMESTAMP` |
| `datetime`, `datetime2`, `smalldatetime`, `timestamp_ntz`, `timestampntz` | `DATETIME` |
| `date` | `DATE` |
| `time` | `TIME` |
| `interval` | `INTERVAL` |
| `bytes`, `binary`, `varbinary`, `blob`, `bytea`, `raw`, `hll` | `BYTES` |
| `json`, `jsonb`, `variant`, `super` | `JSON` |
| `geography`, `point` | `GEOGRAPHY` |

Through 0.32.0, BigQuery decimal precision and scale were not emitted: `decimal(p,s)` was `NUMERIC` whatever it declared. *(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))* They are: see [Decimal precision and scale](#decimal-precision-and-scale).

**Warned.** `fluid validate` warns, and the column is written as shown:

- `geometry` and `geom` become `GEOGRAPHY`. They are planar and `GEOGRAPHY` is spherical, so the same coordinates mean other shapes and distances. Declare `geography` if the coordinates are on the sphere.
- A `decimal(p,s)`, `numeric(p,s)`, `dec(p,s)` or `number(p,s)` wider than a `BIGNUMERIC` holds is written as a bare `BIGNUMERIC`, with a warning that advises a decimal within that range, or `string`. *(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))* A decimal wider than a `NUMERIC` holds (29 integer and 9 fractional digits) that a `BIGNUMERIC` holds becomes `BIGNUMERIC(p,s)` with no warning.

```text
expose '<exposeId>': column '<column>' is declared 'geometry', which is planar, and BigQuery has only the spherical GEOGRAPHY; it is written as 'GEOGRAPHY'. Declare geography if the coordinates are on the sphere.
```

**Refused.**

- `array`, `struct`, `map`, `object`, `record` and `row`, and `array(string)` and the like, when the column declares no `fields`, `element`, or `key` and `value`. BigQuery holds them only as a REPEATED column of an element type or a RECORD with fields. From contract 0.7.7 a column can declare that shape, and then it is written: see [Nested columns](#nested-columns). `object` is refused either way.
- `bit(n)` with n over 1, which is a bit string, and BigQuery has none.
- A type no table maps, and a type whose parameters are not ASCII.

One refusal names the expose, every column it cannot hold with its declared type and why, and the fix:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: column-type
  error: expose '<exposeId>': BigQuery cannot hold its columns as declared: '<column>' is declared 'array', which BigQuery holds only with its element or field types, and none is declared (fields, element, or key and value need contract 0.7.7 or later).
  remediation: ["Column '<column>': Declare the type's fields, element, or key and value (contract 0.7.7 or later), or declare json or string."]
```

A bare `array` or `struct` column fails with `column-type`. Declare its shape *(contract 0.7.7, since 0.33.0, [forge-cli #968](https://github.com/Agenticstiger/forge-cli/pull/968))*, see [Nested columns](#nested-columns), or declare the column `json`, which BigQuery stores as its JSON type, or `string`.

#### Nested columns

*(since 0.33.0, [forge-cli #968](https://github.com/Agenticstiger/forge-cli/pull/968))*

A column in a `fluidVersion: "0.7.7"` contract can declare what it holds: `element` for an array, `fields` for a struct, `key` and `value` for a map. The BigQuery emitter writes each as BigQuery stores it:

| You declare | BigQuery gets |
|---|---|
| An array with an `element` | A REPEATED column of the element's type |
| A struct with `fields` | A RECORD with those fields, nested up to 15 levels |
| An array whose `element` is a struct | A REPEATED RECORD |
| A map with a `key` and a `value` | A REPEATED RECORD with a `key` field and a `value` field |

```yaml
- name: tags
  type: array
  required: true
  element: {type: string, required: true}
- name: address
  type: struct
  fields:
    - {name: street, type: string}
    - {name: zip, type: string, required: true}
- name: items
  type: array
  required: true
  element:
    type: struct
    required: true
    fields:
      - {name: sku, type: string, required: true}
      - {name: qty, type: integer}
```

`fluid generate iac` writes these as the table's `schema` (one field per line here; the module holds it as one JSON string):

```text
{"description": "", "mode": "REPEATED", "name": "tags", "type": "STRING"}
{"description": "", "fields": [{"description": "", "mode": "NULLABLE", "name": "street", "type": "STRING"}, {"description": "", "mode": "REQUIRED", "name": "zip", "type": "STRING"}], "mode": "NULLABLE", "name": "address", "type": "RECORD"}
{"description": "", "fields": [{"description": "", "mode": "REQUIRED", "name": "sku", "type": "STRING"}, {"description": "", "mode": "NULLABLE", "name": "qty", "type": "INT64"}], "mode": "REPEATED", "name": "items", "type": "RECORD"}
```

The Glue emitter reads the shape of a declaration through the same parser, so a malformed shape, such as a map key that is not a required string, is refused on both clouds. The limits below are BigQuery's own: Glue accepts an array of arrays, for example.

**What BigQuery holds differently.** Three cases are written, but BigQuery cannot keep what the contract says, so `fluid validate` warns and `--strict` fails:

| Declaration | What differs |
|---|---|
| A nullable array | BigQuery stores a NULL array as an empty one. |
| A nullable `element` | A BigQuery array holds no NULL element. |
| A map | A map is held as an array of key and value records, and BigQuery does not keep its keys unique. A map's `key` must be a required string. |

`required: true` on the array and on its `element` holds the first two exactly. To hold a map exactly, declare an array of structs with a required `key` field and a `value` field instead. The warning names the column and what to set:

```text
expose 'orders': column 'scores' is declared 'array', where scores may be NULL, which BigQuery stores as an empty array; and an element of scores may be NULL, which BigQuery cannot hold in an array; it is written as 'REPEATED INT64'. Set required: true on scores if it is never NULL. Set required: true on scores.element if no element is NULL.
```

**What is refused**, naming the field: an array of arrays or of maps, a map whose `key` is not a required string, a struct nested more than 15 levels deep, a leaf type BigQuery cannot hold, and a column restriction on a RECORD column (BigQuery puts policy tags on leaf fields only). A bare `array`, `struct` or `map` is still refused; its fix now says to declare the shape (`element`, `fields`, or `key` and `value`), or to declare `json` or `string`.

`fluid verify` compares a nested column with the type and mode `fluid apply` wrote, and `fluid diff` reads a map as it reads an array and every spelling of a struct (`struct`, `record`, `row`) as the RECORD BigQuery reports.

#### Decimal precision and scale

*(since 0.33.0, [forge-cli #988](https://github.com/Agenticstiger/forge-cli/pull/988))*

`decimal(p,s)` (and `numeric(p,s)`, `dec(p,s)` and `number(p,s)`) is written with its precision and scale, so the table matches what dbt writes as `numeric(p,s)`. Through 0.32.0 it was a bare `NUMERIC`, which BigQuery reads as `NUMERIC(38,9)`, and each dbt rebuild and each apply changed the column back.

| Contract type | BigQuery type |
| --- | --- |
| `decimal(12,2)` | `NUMERIC(12,2)` |
| `decimal(12,0)` | `NUMERIC(12)`, a scale of 0 left out |
| `decimal(40,20)` | `BIGNUMERIC(40,20)`, because only a `BIGNUMERIC` holds that range |
| `decimal(70,10)` | `BIGNUMERIC`, with a warning: it is wider than a `BIGNUMERIC` holds |
| `decimal`, `numeric` | `NUMERIC` |
| `bignumeric` | `BIGNUMERIC` |

A `BIGNUMERIC(p,s)` is written where the scale is at most 38 and the precision at most the scale plus 38. The precision and the scale reach the API as strings, as it returns them, in a `RECORD` field and in a policy-tagged schema too. `fluid validate`, `fluid generate iac` and `fluid apply` refuse a decimal with a precision of 0, a scale above its precision, or arguments that are not digits, as an `unsupported_binding` error of kind `column-type`:

```text
expose 'orders': BigQuery cannot hold its columns as declared: 'd' is declared 'decimal(0,0)', whose precision and scale are not a decimal's; 'e' is declared 'decimal(5,9)', whose precision and scale are not a decimal's; 'f' is declared 'decimal(1;drop table x)', whose arguments are not a precision and an optional scale in digits.
Columns 'd', 'e': Declare decimal(p,s) with p of at least 1 and s no larger than p. Column 'f': Declare decimal(p) or decimal(p,s) in digits, for example decimal(18,4).
```

**The first plan replaces live tables.** BigQuery cannot give an existing `NUMERIC` column a precision, and the provider plans that change as an update in place, which BigQuery refuses at apply. So forge makes the plan a replacement instead: the first plan after this change replaces each live table that declares a decimal with a precision, once. `fluid apply` refuses it without `--allow-data-loss`, as for any plan that destroys a data-bearing resource. To keep a table as it is, declare the column `decimal` with no arguments. For a table taken into an empty state, see [After the state was lost](#after-the-state-was-lost).

Each contract with a BigQuery table gains one `terraform_data` resource, named after the product id, as `gold_shop_orders_decimal_parameters` for `gold.shop.orders`, with `_decimal_parameters` added, that records this, so that plan adds one more resource. Every table that declares a parameterised decimal names it in `replace_triggered_by`. After it, a new decimal column, a changed precision and a decimal made bare are planned in place, and a move from `NUMERIC` to `BIGNUMERIC` is planned as a replacement, which `fluid apply` refuses without `--allow-data-loss`.

### Not emitted

These are not produced by the GCP module. A contract key for them is either absent from the schema or accepted and ignored:

- VPC Service Controls.
- Views of any kind, and table expiration. `binding.properties` passes validation, and the module ignores the keys `partitioning`, `clustering`, `materialized` and `authorized`. Partitioning comes from `binding.location.partitionBy` and [retention](#retention-0-7-6), and clustering from `binding.properties.cluster_by`; see [Partitioning and clustering](#partitioning-and-clustering).
- Service accounts, routines, external tables and Cloud Run services.

BigQuery row-level security and data-policy masking are not in this list, because 0.19.0 added both. A contract's [row filters](#row-filters) become BigQuery row access policies, and a column restriction with `access: mask` becomes a BigQuery data policy; see [Data Masking](#data-masking).

---

## Configuration

### Provider Settings

The GCP provider needs no contract-level provider block. It is selected from each expose's `binding.platform`, so `--provider gcp` is optional for `plan` and `apply`; `verify` takes no `--provider`. What you configure per output is the `binding`: the `format`, the `location` coordinates and, on 0.7.6, `encryption` and `principals`.

BI Engine reservations, query cost limits (`max_bytes_billed`) and networking have no contract field. Manage them with `gcloud` or your platform's own configuration.

### BigQuery names

*(since 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* [`fluid diff`](../cli/diff.md), [`fluid rollback`](../cli/rollback.md) and the live quality checks take the names BigQuery documents:

| Part | Accepted |
|---|---|
| Table | Unicode letters, marks, numbers, connectors (such as `_`), dashes and spaces, up to 1,024 bytes. `loan-events` and a name in another script are accepted |
| Project | A project id of 6 to 30 letters, digits and hyphens that starts with a letter and does not end in a hyphen, also domain-scoped, such as `example.com:my-project` |

`fluid rollback` and the live quality checks refuse any other table name, for example one with a backtick, a quote, a backslash, a dot, a control or format character, `*` or `$`. Through 0.54.0, `fluid diff` failed on a contract with inline SQL into a table with a hyphen, a space or another script in its name, `fluid rollback` refused to restore it, and the live quality checks did not run on it. The SQL for names that were accepted before is unchanged.

### How a GCP expose resolves to a target (since 0.15.0)

`binding.format` refines the target; it is no longer the whole answer. Since
`0.15.0` one resolver decides what a GCP expose is provisioned as, and
`fluid generate iac`, `fluid apply`, `fluid validate` and `fluid verify` all route
through it, so the stages cannot disagree about what an expose *is*:

| Step | What is read | Outcome |
|------|--------------|---------|
| 1 | An explicit GCP `binding.format` | `bigquery_table` → BigQuery, `pubsub_topic` → Pub/Sub, an Iceberg format with a derivable bucket → the Iceberg warehouse bucket. Name a Cloud Storage expose with `gcs_file` and `location.bucket` (step 2) |
| 2 | Otherwise, the shape of `binding.location` on a GCP-platform binding | a `dataset` key → BigQuery, `bucket` → Cloud Storage, `topic` → Pub/Sub |
| 3 | Neither matched | the expose resolves to no GCP resource, and `fluid validate` reports it |

*(since 0.56.0)* The platform is read before the format. An expose on `local`, `aws` or another platform gets no Google Cloud resource, even with a format such as `iceberg` or `bigquery_table`; earlier releases made one. An expose that names no platform is unchanged. If an earlier apply made such a resource, the next plan removes it and `fluid apply` stops without `--allow-data-loss`. With the flag a bucket is removed with everything in it, unless its binding has a `location.path`: such a bucket has to be empty first. To keep a resource, take it out of the state with `tofu state rm` before the apply, a table together with its dataset.

Step 2 is what stops a `platform: gcp` expose whose `format` is absent, or is the
schema-valid `gcs_file`, from emitting nothing. The platform token goes through the
same alias table the provider detector uses, so `google`, `gcs` and `bigquery` are
read as GCP for both questions: "which plugin runs?" and "which exposures are
mine?".

Formats that name no `hashicorp/google` resource by design stay silent rather than
being reported as a no-op: `http_api`, `grpc_api`, `kafka_topic`, and stores on
another platform (`snowflake_table`, `s3_file`, `athena_table`, `redshift_table`,
`postgres_table` and friends). Iceberg exposes are left to the
[Iceberg prerequisite checks](../cli/validate.md#iceberg-prerequisite-checks-since-0-14-0),
which name the specific missing input instead of reporting the same cause twice.

::: warning Before `0.15.0`
The emitter dispatched on `binding.format` alone, so a schema-valid expose such as
`platform: gcp`, `format: gcs_file`, `location.bucket: acme-raw` validated clean and
emitted **nothing**. As of `0.15.0` that expose emits its bucket, and a GCP expose that
still resolves to nothing is reported at validate time: an **error** for `gcs_file`
without `location.bucket`, a **warning** otherwise. A `bigquery_table` with no
`location.dataset` goes to a dataset named `default`, and a `pubsub_topic` with no
`location.topic` to a topic named `<contract id>-topic`, where every character of the id
but a letter, a digit and `_` is written as `_`. A resource-free module is a hard `generate_iac_empty_module`
failure unless you pass `--allow-empty`.
:::

`fluid verify` asks the same resolver. A BigQuery table or view goes to the BigQuery
verifier and is addressed by the name the emitter used (an expose with no
`location.table` is named for its `exposeId`). A GCS bucket, Pub/Sub topic or Iceberg
warehouse reports `unsupported`, which means "not checked" rather than "check failed".

---

### Iceberg on BigQuery via dbt (since 0.14.0)

An Iceberg expose on a GCP binding (`binding.format: iceberg`) makes
`fluid generate transformation` emit dbt's `catalogs.yml` with
`catalog_type: biglake_metastore`, and `fluid apply` provisions the one
prerequisite dbt names and refuses to create: the GCS warehouse bucket. The
BigLake metastore itself needs no setup; it is built into BigQuery.

```yaml
exposes:
  - exposeId: events
    kind: table
    binding:
      platform: gcp
      format: iceberg              # or iceberg_table
      location:
        project: my-project-id
        dataset: analytics
        table: events
        bucket: my-lake            # or a full URI: warehouse: gs://my-lake/products/events
        path: products/events      # this product's prefix of a shared warehouse root
    contract:
      schema:
        - name: id
          type: INTEGER
          required: true
```

- **One bucket, both halves.** The IaC bucket name is derived from the same
  warehouse URI the dbt emitter writes into `external_volume`, so the bucket dbt
  loads into is the bucket `fluid apply` creates.
- **Shared warehouse roots are destroy-safe.** When the binding declares a
  `location.path` (the product owns only a prefix of a shared warehouse root), the
  bucket's `force_destroy` is dropped, so one product's destroy cannot take another
  product's data with it.

Retention, keys, column restrictions and row filters are refused on an Iceberg binding: they apply only to a BigQuery table.

*(since 0.56.0)* `location.bucket` is the name of a bucket alone. An address or a folder, such as `gs://my-lake`, `my-lake/` or `my-lake/raw`, is refused by `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac` (`bucket_is_an_address`), and the message gives the name to write. Put a folder in `location.path`. A BigQuery Iceberg table that already exists under an address with a slash in it, such as `gs://my-lake//orders`, would move: to keep it there, also write that address in `location.warehouse`.

**A table in another catalog.** *(forge-cli [#707](https://github.com/Agenticstiger/forge-cli/pull/707), since 0.20.0)* BigLake metastore is the catalog this section describes, and the one an Iceberg expose gets with no `location.catalog` or with `catalog: bigquery`. An expose that names another catalog (`lakekeeper`, `rest`, `nessie`, ...) is not a BigLake table: `catalogs.yml` leaves it out, with a warning, instead of having dbt write a second table under the name that catalog owns. `fluid validate` accepts that catalog's warehouse name (`warehouse: analytics`), and refuses a warehouse in another object store (`s3://`, `abfss://`), since a `platform: gcp` table cannot live there. *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* When a Kafka Connect or embedded Debezium Server build writes a `lakekeeper`, `polaris` or `unity` expose, a `gs://` warehouse is refused too, because those catalogs address a warehouse by name; see [What a Lakekeeper, Polaris or Unity sink needs](../advanced/source-aligned-acquisition.md#what-a-lakekeeper-polaris-or-unity-sink-needs). A streaming sink with no `location.catalog` on GCP writes through a REST catalog, not BigLake. See [Iceberg catalogs](../advanced/source-aligned-acquisition.md#iceberg-catalogs-location-catalog). On 0.19.0 and earlier, an expose naming another catalog became a BigLake table, and a warehouse name failed validation.

**A streaming sink must name the catalog.** *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* An Iceberg expose that a Kafka Connect build or an embedded Debezium Server build writes must set `location.catalog`: `bigquery` for BigLake metastore, or the REST kind your catalog is. Without it, `fluid validate` fails when a catalog other than BigLake reaches the worker, and so does the run, before it creates anything. By default that catalog is REST:

```text
 1. iceberg sink (build 'stream_events'): the GCP Iceberg expose sets no binding.location.catalog, so it is read two ways: the sink would write through a REST catalog (the 'gcp' platform default) while dbt-bigquery and the GCP IaC, which read only binding.location.catalog, create a BigLake metastore table. Set binding.location.catalog: bigquery, or the REST kind your catalog is (e.g. rest, lakekeeper)
```

The check reads the catalog a `type` or a `catalog-impl` class selects, so a Glue catalog is refused too, from `sink.catalog: glue` or from a hand-written `iceberg.catalog.catalog-impl: org.apache.iceberg.aws.glue.GlueCatalog`. For `sink.catalog: glue`:

```text
 1. iceberg sink (build 'stream_events'): the GCP Iceberg expose sets no binding.location.catalog, so it is read two ways: the sink would write through a glue catalog (sink.catalog 'glue') while dbt-bigquery and the GCP IaC, which read only binding.location.catalog, create a BigLake metastore table. Set binding.location.catalog: bigquery, or the REST kind your catalog is (e.g. rest, lakekeeper)
```

Once the expose names its catalog, a hand-written sink config must select that same catalog: a `sink_connector_config` that keeps `iceberg.catalog.type: rest` for a `catalog: bigquery` expose is an error. See [Iceberg catalog checks](../cli/validate.md#iceberg-catalog-checks).

An expose that no streaming sink writes may still leave `location.catalog` out; it is a BigLake table. With `catalog: bigquery`, a Kafka Connect build whose sink config sends `iceberg.catalog.type=bigquery` (the derived config does) draws a warning, since the published Apache Iceberg Kafka Connect sink (1.9.2) cannot load that type, which Iceberg adds in 1.10:

```text
 1. iceberg sink (build 'stream_events'): the sink config sets iceberg.catalog.type=bigquery, which the published Apache Iceberg Kafka Connect sink (1.9.2 on Confluent Hub) cannot load: Iceberg's CatalogUtil gains the bigquery type in 1.10, so on that sink the connector fails at start. Run a sink built from Iceberg >= 1.10
```

**What a streaming sink into BigLake needs.** *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* Iceberg's `BigQueryMetastoreCatalog` refuses to start without `gcp.bigquery.project-id`, so a `catalog: bigquery` expose that a streaming sink writes needs `location.project`, which becomes that property. Without it, or with only whitespace, `fluid validate` and the run refuse the build, unless an override sets the property. `location.region` becomes `gcp.bigquery.location`, and the derived config sets no `client.region`. The warehouse is the `gs://` storage dbt-bigquery and this module use: a `gs://` `location.warehouse`, else `gs://<bucket>` plus `location.path` when it is set. For the `events` binding above with `catalog: bigquery` and `region: europe-west1` added, the derived Kafka Connect config carries these catalog keys:

```json
{
  "iceberg.catalog.type": "bigquery",
  "iceberg.catalog.warehouse": "gs://my-lake/products/events",
  "iceberg.catalog.io-impl": "org.apache.iceberg.gcp.gcs.GCSFileIO",
  "iceberg.catalog.gcp.bigquery.project-id": "my-project-id",
  "iceberg.catalog.gcp.bigquery.location": "europe-west1"
}
```

With no warehouse to derive, the config sets none and `fluid validate` warns: a Kafka Connect sink with auto-create on cannot create tables, and embedded Debezium Server does not boot without `debezium.sink.iceberg.warehouse`. For a bucket written as a `{{ env.* }}` template, a variable that is unset or empty where `fluid validate` runs draws a warning. One that is unset or empty where the sink config is derived makes the run refuse the build, except on a Kafka Connect sink without auto-create, which reads the warehouse only to create tables: it warns and pushes no warehouse. See [What a DynamoDB, JDBC or BigQuery sink needs](../advanced/source-aligned-acquisition.md#what-a-dynamodb-jdbc-or-bigquery-sink-needs).

---

## Loading data

Rows reach BigQuery through a build run in `--mode amend-and-build` or `replace-and-build` (a plain `fluid apply` provisions only). Two kinds of build load a BigQuery table through the same load job, and a dbt build writes BigQuery tables through dbt-bigquery.

### SQL on DuckDB, landed in BigQuery

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: sales.orders_daily
name: Orders Daily
domain: sales
metadata:
  layer: Silver
  owner:
    team: sales-data
    email: sales-data@company.example.com
builds:
  - id: orders_daily
    pattern: embedded-logic
    engine: duckdb
    properties:
      sql: |
        SELECT CAST(ordered_at AS DATE) AS order_date,
               COUNT(*)                 AS orders,
               SUM(amount)              AS revenue
        FROM orders
        GROUP BY 1
      parameters:
        inputs:
          - name: orders
            path: data/orders.csv
            format: csv
    outputs:
      - orders_daily
exposes:
  - exposeId: orders_daily
    kind: table
    binding:
      platform: gcp
      format: bigquery_table
      location:
        project: my-project-id
        dataset: sales
        table: orders_daily
        region: europe-west3
    contract:
      schema:
        - name: order_date
          type: DATE
          required: true
        - name: orders
          type: INTEGER
        - name: revenue
          type: NUMERIC
```

```bash
fluid apply contract.fluid.yaml --mode amend-and-build --yes
```

The SQL runs on the local DuckDB engine, inside the [DuckDB sandbox](../advanced/duckdb-sandbox.md). The result is written as Parquet under `.fluid/staging/<build>/` and one load job moves it into the table `tofu` created: `WRITE_TRUNCATE_DATA` (`WRITE_TRUNCATE` against an emulator), `CREATE_NEVER`, with the table's own schema. A `TIMESTAMP` column holding DuckDB's zone-less timestamp is loaded as UTC. A failed load, a missing table or a short load fails the build, and the run is recorded under `.fluid/runs/` so `fluid verify` holds the table to the rows it landed. Add `.fluid/` to `.gitignore`.

The SQL can also read an upstream product's BigQuery table. Name it in `consumes[]` and refer to it by its `exposeId`; the upstream contract is found under the nearest `fluid.workspace.yaml` or in `FLUID_UPSTREAM_CONTRACTS`, and read with the same `--env` overlay as this run. The table is read through the BigQuery API into a staged Parquet file, which the view reads. [`fluid apply`](../cli/apply.md) documents the discovery rules.

Refused before the SQL runs (`EmbeddedSqlLandingError`):

- a landing on GCS, `gs://`, Azure, Snowflake or Databricks;
- a second expose in `outputs` bound to a cloud store or warehouse (this path lands only the first), and *(since 0.56.0)* to `postgres`, `kubernetes` or another platform the build cannot write;
- a landing that is one of the build's own inputs;
- an expose with `policy.privacy.masking` (`MaskingNotAppliedError`): this path does not apply masking, so a masked gold table must be built another way.

With a `sovereignty` block, the table the build loads is checked against `allowedRegions`, `deniedRegions` and `jurisdiction`, and a BigQuery table it reads for a missing region and for a transfer to another jurisdiction (not checked when `crossBorderTransfer` is `true` or `dataResidency` is `false`). In `strict` mode (the default) a finding stops the build (`EmbeddedSqlSovereigntyError`), `advisory` warns and `audit` logs; a load into a region in `deniedRegions` is stopped in every mode.

### Acquisition into BigQuery

A source-aligned acquisition build on the DuckDB engine lands one stream in a BigQuery table through the same load:

```yaml
builds:
  - id: ingest_orders
    pattern: acquisition
    engine: duckdb
    properties:
      source:
        kind: postgres
        connection:
          host: "{{ env.PGHOST }}"
          port: "{{ env.PGPORT }}"
          database: "{{ env.PGDATABASE }}"
          user: "{{ env.PGUSER }}"
          password: "{{ env.PGPASSWORD }}"
        mode: full_refresh          # WRITE_TRUNCATE_DATA; incremental_append is WRITE_APPEND
        streams:
          - public.orders
      sink:
        format: parquet
    outputs:
      - orders_raw
exposes:
  - exposeId: orders_raw
    kind: table
    binding:
      platform: gcp
      format: bigquery_table
      location:
        project: my-project-id
        dataset: crm_bronze
        table: orders
        region: europe-west3
    contract:
      schema:
        - name: id
          type: INTEGER
          required: true
        - name: status
          type: STRING
```

Refused before any work runs: more than one stream, a sink format other than `parquet`, a source mode other than `full_refresh` or `incremental_append`, and an install without the `gcp` extra (`loading into BigQuery needs the gcp extra: pip install 'data-product-forge[gcp]'`). *(since 0.56.0)* The build also stops when nothing names the project ([Project and region](#project-and-region-are-binding-fields)), and two acquisition builds without an `id` are refused: give each an `id`. Masking in `policy.privacy.masking` is applied before the file is staged. See [source-aligned acquisition](../advanced/source-aligned-acquisition.md#masking-at-landing). A downstream product that reads this table through `consumes[]` is shown in [the same chain on S3 and BigQuery](../recipes/consumes-contract-to-contract.md#the-same-chain-on-s3-and-bigquery).

*(since 0.56.0, [forge-cli #1616](https://github.com/Agenticstiger/forge-cli/pull/1616))* The position of an `incremental_append` build moves after the load, so the rows of a failed or stopped load are read again. When BigQuery finishes a load but its answer does not arrive, rows can be there twice. Rows that an earlier release left out do not come back by themselves: see [Incremental builds](../upgrading.md#incremental-append-0-56-0).

### dlt and Meltano into BigQuery

A dlt build (`properties.dlt.destination: bigquery`) and a Meltano build create their BigQuery dataset themselves when it does not exist. dlt can also create a `<dataset>_staging` dataset for some loads. Set dlt's dataset with `properties.dlt.dataset_name`.

*(since 0.56.0)*

- **Region.** The dataset is created in the region of the binding (`location.region`). A location in dlt's own settings or in `properties.meltano.target_config` wins over it. When neither the binding nor the engine's settings name one, it is `US`.
- **Project (dlt).** The build writes to the binding's `location.project`, then `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT`, `CLOUDSDK_CORE_PROJECT`, `GCP_PROJECT`, `BIGQUERY_PROJECT` or `PROJECT_ID`. A project that dlt's own settings name wins over the binding. When none names one, it stops before it opens its source. The project of your credentials is not used.
- **One place per build.** A build whose BigQuery outputs are in different projects or regions is refused. A project or region that the build's own settings name is not compared.
- **A local store is no success.** A dlt build without `properties.dlt.destination`, and an Airbyte build in embedded mode for which forge finds no PyAirbyte cache (BigQuery is one such case), fail before they read a row.

Through 0.55.0 forge did not pass the binding's region to these engines, so the dataset was created in `US` unless the engine was told otherwise, and a dlt build with `destination: bigquery` did not read the binding's project.

::: warning Check where your datasets are
If your data must stay in a region, look at each dataset that a dlt or Meltano build loads:

```bash
bq show --format=prettyjson <project>:<dataset>
```

BigQuery cannot move a dataset, and it runs a load only where the dataset is, so a build whose binding names another region fails on an old dataset. Either load into a new one (a new `properties.dlt.dataset_name` for dlt; for Meltano another `location.dataset` with the platform `bigquery`, or another `dataset` in `properties.meltano.target_config` with `gcp`), or keep the old place with `DESTINATION__BIGQUERY__LOCATION` for dlt, or `location` in `properties.meltano.target_config`, which wins over `BIGQUERY_LOCATION`.
:::

When you upgrade a dlt build:

- It can write into another project than before. To stay, set `DESTINATION__BIGQUERY__PROJECT_ID`, or `project_id` under `[destination.bigquery]` in dlt's own files. For a destination with a name of its own, that name replaces `BIGQUERY` in the variables. An Airflow DAG from `fluid generate schedule` does not pass `DESTINATION__...` variables to the build: name them in `FLUID_DAG_ENV_PASSTHROUGH` on the worker, or use dlt's files.
- dlt's working folder is now `.fluid/dlt/<product>/<build>/bigquery-<id>`, one for each project, region and dataset. An incremental load goes on where it was when all three stay the same, because dlt reads its position from `_dlt_pipeline_state` and `_dlt_loads` in the dataset. If those tables were deleted, or the place changes, the first run loads all rows.
- When an earlier run left rows that it did not load, the build stops and says which folder to move or delete. With `restore_from_destination` switched off, or a `DLT_DATA_DIR` of your own, the build stays in its folder; set a new `properties.dlt.pipeline_name` there when the project, region or dataset changes, or only newer rows arrive.

### dbt on BigQuery

*(since 0.56.0)* The `profiles.yml` that forge writes takes the project and location from the contract:

| Setting | Order |
|---|---|
| Project | `execution.runtime.resources.project`, then the project of the build's tables, then `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT`, `CLOUDSDK_CORE_PROJECT`, `FLUID_PROJECT`, `GCP_PROJECT` |
| Location | `execution.runtime.resources.location`, then the region of the build's datasets, then `GCP_REGION`, then `US` |

With no project at all the build stops. It also stops when the build's datasets are in several locations, or when two exposes of one dataset name different regions. `fluid apply` passes the project and location of the contract it applies, `--env` overlay included, in `FLUID_DBT_PROJECT` and `FLUID_DBT_LOCATION`; set them yourself when you run dbt on your own for another environment. A dbt project generated before keeps its old `profiles.yml`: save your changes and run `fluid generate transformation --overwrite`.

**Layout.** A generated model whose name is the declared table's name also names `partition_by`, `cluster_by` and the product's labels, and gets an enforced dbt model contract when the table has a required column. So dbt stops a build whose columns or types differ from the contract. Some models get no model contract, such as those of the modelling techniques `dimensional` and `data_vault_2`; the command names them. `fluid generate transformation` warns when a model does not get the layout. For a table that a generated model fills, it refuses `lifecycle.expire: true` without `location.partitionBy`, and a partition or cluster column whose name needs quotes, such as `order`.

If dbt already rebuilt such a table with an earlier release, it may have lost its partitions, which `fluid apply` cannot give back. Copy the table first, into a dataset without a default expiry, then generate the project again, rebuild only that model (`dbt build --select <model>`, with `--full-refresh` when it is incremental), run `fluid apply`, and keep the copy until you have checked the new table. Do not use `--allow-data-loss` for this.

**Tables no model builds.** A generated model is named after the expose or the build. When `location.table` is another name, dbt fills a second table and the declared one stays as it is. `fluid generate transformation` says so, and `fluid validate` gives the same as a note for what it can read from the contract. For a build with a `repository` whose SQL does not stand in the contract, `fluid validate` says nothing: run `fluid generate transformation` to see it.

**Models without SQL.** A placeholder model in a project generated with 0.56.0 stops when its table holds a row or is not a table. A project generated earlier has no such check: do not run dbt in it while a model has no SQL of its own.

<a id="dbt-governed-table-0-56-0"></a>

**Tables with row filters or column restrictions.** *(since 0.56.0)* dbt takes `alias`, `schema`, `dataset`, `database` and `project` of a `config()` in a model's SQL before the names that forge writes. For a table with `rowFilters` or `columnRestrictions`, the rows would then land in a table without its row access policies and policy tags.

- `fluid generate transformation` refuses such SQL where it can read it in the contract, unless it repeats the declared name or project as they stand there. `fluid validate` does not look at it.
- `fluid apply` asks dbt which table each of these models builds before it starts a build in a generated project. It stops when that is another table, or when the model is a view. Where the binding has a variable that is not set, or not written as `{{ env.NAME }}`, it warns and does not ask dbt. It checks the tables a build names in `outputs`, or, for a build whose `outputs` name no expose, all that no other build names; for a filled-in model of any other table it only warns.
- The generated model of such a table is a table, also when the name of its stage reads like a staging or intermediate one.

Ways on: take those settings out of the SQL, since the contract names the table in `binding.location`. The table dbt filled before stays, without the policies: look who can read it, and delete it when you no longer need it. Name `project` in `binding.location`: without it the build takes `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT` or `CLOUDSDK_CORE_PROJECT`, and stops when none is set. A dbt build fills one dataset: give such tables in different datasets a build each, with its own `repository` and its `dataset` in `execution.runtime.resources`.

**Known issue: one folder for two dbt builds.** With two builds with a `repository` each, generated into one folder with `-o`, `fluid generate transformation` writes the second build without a word. The profile then names the dataset of the second build, so in its run dbt builds the first build's table in that other dataset, without its row access policies and policy tags, and `fluid apply` does not stop it. Give each build a folder of its own.

### Load location and emulators

A load job runs where the table is. A binding with no region gives the job no location, so BigQuery runs it in the table's location instead of a guessed `US`. Pinning `location.region` remains the recommendation.

With `BIGQUERY_EMULATOR_HOST` set, loads, reads and `fluid verify` go to that host with anonymous credentials, so no real token is sent to the emulator. A load job that reports no row count is checked by counting the table afterwards.

---

## Security & Governance

[Governance parity](../concepts/governance-parity.md) sets these fields beside their AWS equivalents and records what has been measured against a real account.

### Access grants (`accessPolicy`)

```yaml
accessPolicy:
  grants:
    - principal: "group:data-analysts@company.example.com"
      permissions: [read, select]
    - principal: "serviceAccount:etl@my-project-id.iam.gserviceaccount.com"
      permissions: [write, insert]
```

Each grant becomes one non-authoritative `google_bigquery_dataset_iam_member` per role and member, on every dataset the contract creates. A grant with `resources` goes only where it names (see [Scoping a grant to an expose](#scoping-a-grant-to-an-expose)):

```text
google_bigquery_dataset_iam_member  ..._roles_bigquery_dataViewer_group_data_analysts_company_example_com_4451af44f1
    member: group:data-analysts@company.example.com   role: roles/bigquery.dataViewer
google_bigquery_dataset_iam_member  ..._roles_bigquery_dataEditor_serviceAccount_etl_my_project_id_iam_gserviceaccount_com_ef975625fb
    member: serviceAccount:etl@my-project-id.iam.gserviceaccount.com   role: roles/bigquery.dataEditor
```

| Permission | BigQuery dataset role | Cloud Storage bucket role |
|---|---|---|
| `read`, `select`, `query` | `roles/bigquery.dataViewer` | `roles/storage.objectViewer` (`read`) |
| `write`, `insert`, `update`, `delete` | `roles/bigquery.dataEditor` | `roles/storage.objectCreator` (`write`), `roles/storage.objectAdmin` (`delete`) |
| `admin` | `roles/bigquery.dataOwner` | `roles/storage.admin` |
| `create` | none | `roles/storage.objectCreator` |
| `manage` | none | none |

A principal is `<type>:<identity>` (`user:`, `group:`, `serviceAccount:`, `domain:`), and the member resource name carries a hash of role and member, so `data.eng`, `data-eng` and `data_eng` keep one grant each.

Because the grants are members, not the dataset's whole access list:

- BigQuery's default entries (the project's owners, writers and readers) stay on the dataset. Keep basic project roles away from projects that hold restricted data; [policy tags](#column-restrictions-policy-tags) still protect restricted columns.
- A grant made outside the contract is not removed by the next apply.
- `fluid verify` does not compare dataset grants with the contract. With `--state-drift` it reports a grant the apply made that was removed since, but not a grant added outside the contract.

To grant a consumer in another project, name its identity:

```yaml
accessPolicy:
  grants:
    - principal: "serviceAccount:consumer@other-project.iam.gserviceaccount.com"
      permissions: [read, select, query]
```

#### Scoping a grant to an expose

*(since 0.50.0, [forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296))*

A grant binds to the exposes its `resources` name. `fluid generate iac`, `fluid plan`, `fluid apply` and `fluid validate` read the scope as [`fluid policy compile`](../cli/policy-compile.md#scoping-a-grant-to-exposes) and the [Databricks emitter](./databricks.md#scoping-a-grant-to-an-expose) do:

```yaml
accessPolicy:
  grants:
    - principal: "group:loan-readers@example.com"
      permissions: [read]
      resources:
        - "$.exposes[?(@.exposeId=='loans')]"
```

| `resources` entry | Grant goes on |
| --- | --- |
| `$.exposes[?(@.exposeId=='<id>')]` (either quote, spaces allowed) | That expose. Repeat the entry for several exposes. |
| `$.exposes[*]` or `$.exposes` | Every expose. |
| No `resources` | Every expose. |
| An empty list, `[]`. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* | None: it is refused as `gcp-grant-scope-unmapped`, by `fluid validate` too. Through 0.50.1 it went on every expose. Drop `resources` to cover every expose. |

A scope written as one string is that one resource, though `fluid validate` still refuses it: write a list. Where the grant lands depends on what the named exposes share:

- **A BigQuery dataset.** A dataset member reaches every table of its dataset. A grant that names only some of the exposes sharing a dataset is written as `google_bigquery_table_iam_member` resources on the tables it names, and no dataset member. An Iceberg expose counts as sharing every dataset of the contract, since its table is built into one of them.
- **A Cloud Storage bucket.** A bucket member reaches every object of its bucket, so a grant that names only some of the exposes sharing a bucket is refused, when its permissions map to a Cloud Storage role (`read`, `write` and so on; a grant of `select` alone writes nothing on a bucket).
- **A shared pool bucket.** In a [shared pool](../cli/generate-iac.md#packaging-modes) the exposes share one bucket, and each member carries an IAM condition titled `fluid-pool-path`, so a grant that names an expose reaches the objects at that expose's `location.path` and nowhere else in the bucket. A path that ends with `/` is a folder: the condition holds for every object whose name starts with it. Any other path is that object and what is below `<path>/`, so `t1` matches `t1` and `t1/x` and not `t10/x` or `t1.csv`. Each path of a pool has its own member, so two exposes of one principal and role keep both. A path that is empty once its control characters are dropped counts as no path: a grant that covers such an expose stops `fluid generate iac` and `fluid apply` with a "no usable `location.path`" error, and `fluid validate` and `fluid plan` without `--tofu` do not report it.

For a grant on the expose with the path `books/`, `fluid generate iac` writes:

```json
{
  "google_storage_bucket_iam_member": {
    "library_scans_v1_library_shared_roles_storage_objectViewer_group_scan_readers_example_com_efd4422833": {
      "bucket": "${data.google_storage_bucket.library_scans_v1_library_shared.name}",
      "condition": {
        "description": "Limit access to objects under books/",
        "expression": "resource.name.startsWith(\"projects/_/buckets/library-shared/objects/books/\")",
        "title": "fluid-pool-path"
      },
      "member": "group:scan-readers@example.com",
      "role": "roles/storage.objectViewer"
    }
  }
}
```

A row access policy and a column restriction count only the grants that cover their expose. A principal that one expose's `binding.principals` does not map stops only the grants that cover that expose. A column restriction whose only readers are grants scoped to other exposes is refused (`column-restriction-no-readers`).

**A grant with `conditions` is refused** (`gcp-grant-conditions-unmapped`) when it covers a BigQuery table or view, a Cloud Storage bucket or an Iceberg table on GCP, because forge-cli writes no IAM condition from it: `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` stop on it. Remove `conditions` if the access may hold without them; otherwise give that access outside the contract, in a way that holds the condition, and remove the grant. An expose whose `binding.principals` maps the principal to `[]` does not count: nothing is granted there. *(since 0.55.0)*

**What is refused.** A grant that cannot be placed on the exposes it names is refused, rather than written on more resources than the contract names. `fluid validate` reports each as `ERR_CONTRACT_GOVERNANCE`, and `fluid generate iac`, `fluid plan` and `fluid apply` stop with an `unsupported_binding` error of the kind in the first column. These are kinds of that error, not entries of the [error catalog](../advanced/error-codes.md):

| Kind | When | Fix |
| --- | --- | --- |
| `gcp-grant-scope-unmapped` | A `resources` entry the emitter cannot read, such as `$.exposes[?(@.kind=='table')]`, the schema's own example, or an `exposeId` that no expose has. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* Also an empty `resources` list. | Name each expose by id, or drop `resources`. |
| `gcp-grant-scope-shared-bucket` | A grant with a Cloud Storage permission names only some of the exposes that share a bucket. In a shared pool: its path overlaps the path of an expose it does not name, whichever of the two the grant names. `t1` overlaps another `t1`, `t1/` and `t1/sub`; `t1` beside `t10` or `t1.csv` is not refused. | Name every expose that shares the bucket, give the exposes in a pool paths that do not overlap (a folder path can end with `/`), or give each expose its own bucket. |
| `gcp-grant-scope-shared-table` | A scoped grant that would be written as a member of a BigQuery table that several exposes share: table names that fold to one table, such as `loans-x` and `loans_x`, or one table that the grant does not name every expose of. | Give each expose its own table, name every expose of the table, or drop `resources`. |
| `gcp-pool-path-control-character` | A grant covers an expose whose shared pool path holds a control character. | Remove the control character from the path. |

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A grant with `resources: []` prints this from `fluid generate iac`, and the same text from `fluid validate`:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: gcp-grant-scope-unmapped
  error: accessPolicy grant to 'group:loan-readers@example.com' is scoped by '[]', which the GCP emitter cannot evaluate, so it cannot tell which datasets and buckets the grant is for. forge-cli refuses a grant it cannot place on the exposes it names.
  remediation: ["Scope the grant with $.exposes[?(@.exposeId=='<id>')] for one expose (repeat it for several) or $.exposes[*] for every expose, or drop resources (every expose of the product)."]
```

*(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* `fluid validate` prints the warning that every platform gets for such a grant beside this error: see [Governance binding checks](../cli/validate.md#governance-binding-checks-since-0-17-0).

[`fluid policy compile`](../cli/policy-compile.md#scoping-a-grant-to-exposes) warns, naming the grant. *(since 0.56.0)* It lists no Google Cloud access at all for a contract that `fluid apply` refuses, since nothing of it is deployed, and a second warning gives the reason. Its Google Cloud entries are now read from the module itself, so they name the identities and roles that are deployed.

Two of them as they print. `fluid validate` for a grant scoped to an `exposeId` that no expose has, and `fluid generate iac` for a grant that names `books` in a bucket that also holds `maps`:

```text
 1. accessPolicy grant to 'group:loan-readers@example.com' is scoped to exposeId 'nope', which no expose of this contract has. forge-cli refuses a grant it cannot place on the exposes it names. Correct the exposeId in resources, or remove that resource. Scope the grant with $.exposes[?(@.exposeId=='<id>')] for one expose (repeat it for several) or $.exposes[*] for every expose, or drop resources (every expose of the product).
```

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: gcp-grant-scope-shared-bucket
  error: accessPolicy grant to 'group:scan-readers@example.com' names 'books' but bucket 'library-shared' also holds 'maps', which it does not name. A Cloud Storage grant is made on the bucket, so it would reach the objects of the exposes it does not name too.
  remediation: ["Name every expose that shares the bucket in the grant's resources, or drop resources to grant it on every expose.", 'Or give each expose its own bucket.']
```

#### First apply after upgrading to 0.50.0

*(since 0.50.0, [forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296))* The first `fluid apply` plans the removal of the IAM members that a scoped grant's `resources` do not name. The plan lists them as destroys, and the [data-loss gate](../cli/apply.md#opentofu-data-loss-gate) does not count a member's removal. A dataset member that gives way to table members is a separate resource in the same apply, so the principal's access can lapse briefly while it runs. *(since 0.50.0, [forge-cli #1298](https://github.com/Agenticstiger/forge-cli/pull/1298))* The members of a shared pool bucket are replaced too: each now has its own condition title and a key that includes its path, so the plan lists the old member as a destroy and the new one as a create. Run [`fluid plan`](../cli/plan.md) first. A table's all-rows policy that loses its last grantee because of a scope is removed, and the data-loss gate counts that removal.

#### Placeholder principals are refused

On GCP, a principal in a reserved top-level domain (`.example`, `.test`, `.invalid`, `.localhost`) or one that is not an IAM member at all (`group:data-platform` with no domain, a bare `analysts`, `role:analyst`) is refused by `fluid validate`, `fluid generate iac` and `fluid apply`:

```text
 1. exposes[orders] accessPolicy: principal 'group:data-analysts@company.example' resolves to 'group:data-analysts@company.example', a placeholder: .example is a reserved top-level domain (RFC 2606), so no real identity has it, and BigQuery refuses an access entry for an identity that does not exist. ...
```

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* The message names the expose, `exposes[orders]`. 0.19.0 and earlier print `exposes accessPolicy: ...`, without it.

Map such a logical principal to a real identity in [`binding.principals`](#logical-principals-binding-principals-0-7-6), or to `[]` when it has no identity on GCP.

#### First apply after upgrading from 0.16.x or earlier

Before 0.17.0 the grants were the dataset's authoritative `access` list. The first `fluid apply` on a dataset whose state still holds that list sets `access`, for that one apply, to the list minus the entries no member resource covers, which revokes them; the apply prints the dataset and the revoked entries. Entries added to the dataset by hand since the last apply are removed too, as the old module removed them. Special groups, views and routines are kept. `fluid diff` shows the same change, so run it first to preview the revocation. Later applies leave `access` alone once the dataset has a dataset member. A dataset with none (no grants, or only grants scoped to some exposes) keeps the old list, and each apply revokes an entry added to it by hand.

*(since 0.50.0, [forge-cli #1299](https://github.com/Agenticstiger/forge-cli/pull/1299))* The revocation never removes an OWNER entry: the state does not say which one belongs to the identity that applies, and BigQuery refuses a dataset access list with no owner. It revokes the reader and writer entries that no grant of the contract makes on the whole dataset, and, when it revokes a reader or writer entry, the notice names the stale owner entries it kept:

```text
  dataset circulation: its access list was written by an older forge-cli; this apply revokes the entries no grant of the contract gives on the whole dataset: <entries>; it keeps <owner entry>, because a dataset needs an owner (remove it by hand if it should go)
```

A dataset whose access list holds a special group (the project owners, writers and readers that BigQuery puts on every dataset it creates) is left alone, since the old emitter never wrote one: it is a dataset created with BigQuery's default list, or one adopted with entries granted by hand. A dataset adopted from outside forge-cli whose list holds no special group cannot be told from an old list, and is read as one: its user, group and domain entries that no grant names are revoked by the second apply, the owner entries aside, so add them to `accessPolicy` first. A list that holds no owner entry is refused with `opentofu_dataset_access_unreconciled`. Through 0.49.0 that refusal also stopped a dataset whose every entry was a grant the contract no longer makes.

Removing a grant or a policy tag deletes no data, so it applies without `--allow-data-loss`; removing a row access policy, a data policy of `access: mask` or a masked reader does need the flag; the [OpenTofu data-loss gate](../cli/apply.md#opentofu-data-loss-gate) lists what that flag does cover. The role table is also in [`fluid generate iac`](../cli/generate-iac.md#access-grants-on-gcp-0-17-0). For the AWS side of the same fields, see [`accessPolicy` on AWS](./aws.md#accesspolicy-on-aws).

#### `metadata.policies` is deprecated

The legacy `metadata.policies` mapping has never been schema-valid. Migrate to
`accessPolicy`. See
[Release Notes `0.13.0`](../RELEASE_NOTES_0.13.0.md#accesspolicy-is-now-the-iac-access-grant-surface).

*([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)*
`fluid apply` validates the contract before it plans, so a contract that still
carries `metadata.policies` stops with `apply_contract_invalid`
(`metadata: Additional properties are not allowed ('policies' was unexpected)`).
*(since 0.56.0)* `fluid generate iac` refuses it too; through 0.55.0 it still emitted
the grants. See [Contract validation](../cli/apply.md#contract-validation).

### Shared vs. isolated containers

By default the product **owns** the BigQuery dataset and GCS bucket it creates. A
[`packaging` block](../cli/generate-iac.md#packaging-modes) (`fluidVersion: "0.7.6"`)
can declare them `shared` instead: a pre-existing, platform-owned pool the product
writes into but cannot destroy. A shared dataset and bucket become OpenTofu data
sources, the grants become per-table `google_bigquery_table_iam_member` resources,
and a shared bucket's IAM members gain a condition limited to the paths the grant names (see [Scoping a grant to an expose](#scoping-a-grant-to-an-expose)).

### Column restrictions (policy tags)

```yaml
exposes:
  - exposeId: customers
    kind: table
    binding:
      platform: gcp
      format: bigquery_table
      location:
        project: my-project-id
        dataset: analytics
        table: customers
        region: europe-west3
    policy:
      authz:
        columnRestrictions:
          - principal: "group:interns@company.example.com"
            columns: [email]
            access: deny
    contract:
      schema:
        - name: id
          type: INTEGER
        - name: email
          type: STRING
          sensitivity: pii
```

With the `accessPolicy` above, `fluid apply` emits, for any `fluidVersion`:

| Resource | What it holds |
|---|---|
| `google_data_catalog_taxonomy` | one per product and dataset, `activated_policy_types: [FINE_GRAINED_ACCESS_CONTROL]`, in the binding's region |
| `google_data_catalog_policy_tag` | one per set of restricted columns that share their readers, attached through the table schema's `policyTags` |
| `google_data_catalog_policy_tag_iam_member` | `roles/datacatalog.categoryFineGrainedReader` for each allowed reader (here `group:data-analysts@company.example.com`) |

Semantics:

- `deny`: the principal may not read the columns. `allow`: only the principals an `allow` names may read them. A deny beats an allow.
- A restriction never grants access. The readers are the `accessPolicy` read grantees and the expose's `policy.authz.readers`; an allowed principal that is not a reader is logged, not added.
- An expose with a restriction and no reader is refused (`column-restriction-no-readers`): the tag would lock the columns for everyone.
- The restriction's `tags` and `labels` go into the policy tag's description.

*(since 0.54.0, `fluidVersion: "0.7.7"`)* An entry of `columnRestrictions[]` may write `tag` instead of `columns`, exactly one of the two: it covers every column of the expose's schema whose `tags` hold that word, and a column tagged later is covered at the next `fluid apply`. An entry with both or neither, a tag that no column carries or only a nested field carries, and a `tags` value that is not a list of words are refused.

A denied principal gets an error on the restricted columns, and `SELECT * EXCEPT (email)` still works for it. Measured against real Google Cloud on 4 October 2026, on 0.18.0, the refusal reads:

```text
User has neither fine-grained reader nor masked get permission to get data protected by policy tag "<taxonomy> : <tag>" on column <project>.<dataset>.<table>.<column>.
```

*(since 0.56.0)* Two tables of one contract whose dataset, table and column names join to the same text, such as `loans` in dataset `a_b` and `b_loans` in dataset `a`, are refused: they would share one policy tag, and a tag has one list of readers. `fluid validate` prints:

```text
 1. exposes[b] and exposes[a] restrict the column 'email' of two tables, 'my-project-id.a.b_loans' and 'my-project-id.a_b.loans', whose names give one BigQuery policy tag, and a tag has one list of readers. Rename one of the tables or datasets, so that the names differ in more than '-', '.' and '_'. Or, for one table name in two projects, put them in datasets with different names.
```

`fluid plan` and `fluid apply` refuse it too. Through 0.55.0 (from 0.17.0) the two tables got one tag, so the readers of one could read the other's column. After you rename and apply, look in the Google Cloud console, under the policy tag's permissions, at who could read it until then. Two exposes that name the same dataset and table are one table, unless they name two different projects.

`fluid policy-apply` is a different path, and it changes nothing on GCP: it reports the compiled bindings and returns `applied: 0`. Both the dataset IAM and the policy tags that enforce column restrictions are provisioned by `fluid apply`. See [`fluid policy apply`](../cli/policy-apply.md#what-each-provider-does).

### Row filters

*(since 0.19.0, `fluidVersion: "0.7.6"`)* `exposes[].policy.authz.rowFilters[]` lets a principal read only the rows a predicate selects. Each entry is `{principal, where, name?}`, and a principal has at most one filter per expose. A reader that no filter names reads every row.

```yaml
policy:
  authz:
    rowFilters:
      - principal: "group:analysts@company.example.com"
        where: "region = 'EU'"        # region is a column of contract.schema
```

For each filter, `fluid apply` emits a `google_bigquery_row_access_policy` whose `filter_predicate` is the predicate and whose grantees are every identity of the principal. It emits one more, `fluid_all_rows` with the predicate `TRUE`, for every other principal that has an `accessPolicy` grant on the expose or is in `policy.authz.readers`, because BigQuery shows a principal that no row access policy names no row at all. An identity a filter names is never in that policy: BigQuery shows a principal the union of the policies that name it. *(since 0.42.0, [forge-cli #1117](https://github.com/Agenticstiger/forge-cli/pull/1117))* The identities are compared with the case folded, so a grant or a reader spelled in another case than a filter's principal does not make that principal a grantee of `fluid_all_rows`. Before this, `fluid apply` could add it, and the principal then read every row. That was present since 0.19.0.

- **The predicate is parsed**, not trusted. A statement separator, a comment, a subquery, or a column the expose's schema does not declare is refused with kind `row-filter`, so the text written into the policy is the predicate and nothing else.
- **A filter on a view is refused** (`row-filter-view`): row access policies attach to tables, so filter the table the view reads. A filter on a GCP binding that is not a BigQuery table is refused too, as `gcp-governance-unsupported-target`. A principal filtered twice in one expose is refused as `row-filter`: combine the two predicates with `AND`.
- **Builds keep the policies.** A full-refresh load into BigQuery is `WRITE_TRUNCATE_DATA`, which replaces the rows and keeps the table's row access policies, policy tags and partitioning. `WRITE_TRUNCATE` would remove every row access policy of the table.

#### Governance after a dbt build

dbt-bigquery builds a `table` model, and an `incremental` model under `--full-refresh`, with `CREATE OR REPLACE TABLE`. BigQuery drops every row access policy of a replaced table, and the new table takes its schema from the `SELECT`, so its policy tags go too. Through 0.50.1 a filtered or restricted reader then read every row and column of that table until the next `fluid apply`.

*(since 0.50.2, [forge-cli #1323](https://github.com/Agenticstiger/forge-cli/pull/1323))* After the builds, `fluid apply --mode amend-and-build` and `--mode replace-and-build` apply the module a second time. `tofu` finds the policies gone, creates them and puts the policy tags back on the schema. It runs when all three hold:

- The run uses the OpenTofu engine with the GCP module.
- The selected builds include a dbt project that the run builds itself.
- The contract governs a BigQuery table with [row filters](#row-filters) or [column restrictions](#column-restrictions-policy-tags), or *(since 0.56.0)* a BigQuery table whose partitions expire ([Retention](#retention-0-7-6)).

The second apply also runs after a failed build, because a build that failed part way may already have rebuilt a table. A dry run, a `--build-id` that names another build, inline `properties.sql` and a dbt job that runs in a Databricks workspace apply nothing again. Inline SQL runs as forge's own build, whose load keeps the policies.

You see it as a second `tofu` run. `fluid apply` prints this line before it:

```text
  A dbt build can recreate a governed BigQuery table, which drops its row access policies and policy tags: applying them again.
```

- **Partition expiry comes back.** *(since 0.56.0)* A full dbt build leaves a table without the expiry, which the generated project does not name. The second apply sets it again on a table that dbt built with its partitions. For a table that is not governed, `fluid apply` says `A dbt build can recreate a BigQuery table, which drops its partition expiry`. If you run dbt without `fluid apply`, run `fluid apply` after each full build.
- **The data-loss gate stays on.** The second apply ignores `--allow-data-loss`. A change that would replace the table is refused, not run, and the run fails with `apply_governance_after_build_refused`. It says the governed table the build rebuilt stays without its policies and that `--allow-data-loss` does not apply to this step. For a table that only has an expiry, the message says instead that its old rows do not expire.
- **What to change.** The dbt model does not build the contract's schema, for example a `NULLABLE` column where the contract marks it required. Make the model build the same column types and modes, and the contract's partitions (`partition_by`), then run `fluid apply` again.
- **A saved plan.** With a plan from `fluid plan --tofu`, the second apply plans afresh from the plan's verified contract, because the saved plan was made before the build.
- **A window remains.** Between the build and the second apply the table is readable without its policies. An `incremental` model with the `merge` or `insert_overwrite` strategy, run without `--full-refresh`, keeps them throughout.

### Governance GCP does not apply

*(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* Two governance fields that an expose can declare on a GCP binding write no resource:

- **`policy.privacy.rowLevelPolicy` is refused.** No GCP emitter reads it, so through 0.51.x the module was applied with exit `0` and the table was readable without the row-level restriction the contract promised. `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` now refuse it, with kind `gcp-governance-unmapped`, and the fix names `policy.authz.rowFilters`, which BigQuery enforces as [row access policies](#row-filters).
- **`policy.authz.readers` and `writers` grant no table access.** Access comes from `accessPolicy.grants`. `readers` are read only to narrow a [column restriction](#column-restrictions-policy-tags) or a row filter, so `readers` beside one of those draw no note. Declared alone, or with `writers`, they draw a note from `fluid validate`, which `fluid plan` and `fluid apply` print too. It is a note and not a warning, so `--strict` passes: `exposes[members]: GCP grants no table access from policy.authz.readers. accessPolicy.grants give access; readers only narrow a column restriction or a row filter on this cloud.`

### Data Masking

Masking reaches a BigQuery column in two ways, and a third is not emitted:

- **Masking at landing (applied).** A DuckDB acquisition build applies `policy.privacy.masking` while it writes the staged Parquet file, so BigQuery receives treated values. Since 0.17.0, `fluid verify` fails (CRITICAL) a masked BigQuery column whose values lack the strategy's shape.
- **A column restriction with `access: mask` (applied, since 0.19.0, `fluidVersion: "0.7.6"`).** The masked columns get a policy tag of their own, a BigQuery data policy (`LAST_FOUR_CHARACTERS`, `FIRST_FOUR_CHARACTERS` or `ALWAYS_NULL`, for `mask: last_four`, `first_four` or `nullify`) and `roles/bigquerydatapolicy.maskedReader` for the masked principals. A masked principal reads the same column, masked; a fine-grained reader of the tag reads it raw. The grant can take a minute or two to apply.
- **BigQuery dynamic data masking from `policy.privacy.masking` (not emitted).** That field creates no BigQuery data policy, so a reader with table access sees the stored value. Use [column restrictions](#column-restrictions-policy-tags) to keep a column from a principal, or to mask it. The AWS side is [masking at landing](./aws.md#masking-at-landing); what the platform enforces overall is on [Governance](../advanced/governance.md#what-the-platform-enforces).

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* `fluid validate` notes, and `fluid plan` prints, a GCP expose that declares `policy.privacy.masking` which nothing applies. When a build writes the expose, the note says: `exposes[members]: gcp does not apply the declared policy.privacy.masking (phone). The build that writes this expose must treat these columns; fluid verify checks the landed values. An acquisition build on DuckDB applies it at landing.` When no build in the contract writes it, it says that whatever lands the rows must treat the columns. It is a note, so `--strict` and `fluid ship` still pass. *(since 0.57.0)* It is an error when the build that writes the expose is an acquisition build on `dlt`, `meltano`, `airbyte`, `debezium` or `kafka-connect` that cannot treat the columns. Both variants and their fixes are in [Validation notes](../cli/validate.md#masking-that-nothing-applies).

```yaml
policy:
  privacy:
    masking:
      - column: email
        strategy: mask             # keeps keepFirst (default 0) and keepLast (default 4) characters
        params:
          keepFirst: 1
          keepLast: 4
      - column: credit_card
        strategy: hash             # salted SHA-256; salt from $FLUID_PII_HASH_SECRET (16 bytes or more)
```

| Strategy | Output | Params | Secret |
|---|---|---|---|
| `hash` | 64 lowercase hex characters (SHA-256 of salt and value) | `saltEnv` | `FLUID_PII_HASH_SECRET` by default, 16 bytes or more |
| `mask` | `*` except the first `keepFirst` and last `keepLast` characters | `keepFirst`, `keepLast` | none |
| `tokenize` | 32 lowercase hex characters (HMAC-SHA256) | `keyEnv` | `FLUID_PII_TOKENIZATION_KEY` by default, 32 bytes or more |
| `encrypt` | `aesgcm:v1:` and base64url (AES-GCM, reversible with the key) | `keyEnv` | `FLUID_PII_ENCRYPTION_SECRET_KEY` by default |

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A rule's `saltEnv` or `keyEnv` must name a variable that starts with `FLUID_PII_`, and a project `.env` cannot set one: export it in the shell or CI environment.

A column treated by `hash`, `mask`, `tokenize` or `encrypt` lands as a string. With `fluidVersion: "0.7.7"` (preview), `scale`, `shift` and `permute` also apply at landing and keep the column's type; see [Masking that keeps a column's type](../concepts/masking-distortions.md), including what `fluid verify` cannot check for them. `k_anonymity` is refused at landing, as are unknown params (`algorithm` among them), a literal salt or key in `params`, an unset secret, and a non-string column under one of those four strategies. An embedded-SQL build refuses a masked expose. The params are typed in `fluidVersion: "0.7.6"` and accepted untyped on 0.7.5.

### Retention (0.7.6)

```yaml
fluidVersion: "0.7.6"
...
exposes:
  - exposeId: candidates
    kind: table
    lifecycle:
      retention: P90D
      expire: true
    binding:
      platform: gcp
      format: bigquery_table
      location:
        project: northwind-demo
        dataset: telco_gold
        table: churn_candidates
        region: europe-west3
        partitionBy: [scored_at]      # optional: one DATE, TIMESTAMP or DATETIME column
```

The table gets `time_partitioning: {type: DAY, field: scored_at, expiration_ms: 7776000000}`, so each daily partition is deleted 90 days after its date. Without `partitionBy` it is partitioned by ingestion time and a row lives at least `retention` after it landed. With `partitionBy`, retention counts from the column's date: a backfill of rows older than `retention` lands in expired partitions and is deleted at once (`fluid apply` logs `bigquery_retention_event_time`). Retention does not set a table-level expiration.

BigQuery cannot partition an existing table. Adding `expire: true` to a live table that is not partitioned plans the table's replacement, which `fluid apply` refuses without `--allow-data-loss`; the next build lands the data again. On a table forge already partitions on the same column, and when `retention` changes later, it is an in-place update. `partitionBy` must be a list; a scalar fails validation.

### Partitioning and clustering

*(since 0.33.0, [forge-cli #973](https://github.com/Agenticstiger/forge-cli/pull/973))*

A BigQuery table is partitioned and clustered as its binding declares. Through 0.32.0 `binding.location.partitionBy` was read only together with [retention](#retention-0-7-6), and `binding.properties.cluster_by` (which Snowflake honours) was read by nobody on BigQuery. Both were dropped without a word, and `fluid validate --strict` passed.

```yaml
binding:
  platform: gcp
  format: bigquery_table
  location:
    project: acme
    dataset: demo
    table: orders
    partitionBy: [placed_at]      # one DATE, TIMESTAMP or DATETIME column
  properties:
    cluster_by: [customer_id]     # a list, or one column as a string
```

`fluid generate iac` writes, for that binding:

```json
"time_partitioning": {"field": "placed_at", "type": "DAY"},
"clustering": ["customer_id"]
```

- **`partitionBy`** names one DATE, TIMESTAMP or DATETIME column, and the table is partitioned by day on it, with or without retention. Retention adds only the partitions' expiry: `expiration_ms` appears in `time_partitioning` when the expose also sets `lifecycle.expire`.
- **`cluster_by`** becomes the table's `clustering`, in the declared order: at most four top-level, non-repeated columns of a type BigQuery clusters by (BIGNUMERIC, BOOL, DATE, DATETIME, GEOGRAPHY, INT64, NUMERIC, STRING or TIMESTAMP), each named once. The provider changes clustering in place.

**What is refused.** Before, a layout BigQuery could not honour was ignored. `fluid validate`, `fluid generate iac` and `fluid apply` now refuse it, naming the field:

- A `partitionBy` with more than one column, or one that is not a DATE, TIMESTAMP or DATETIME column of the expose's schema.
- A `cluster_by` that names more than four columns, a column the schema does not declare, or a column BigQuery cannot cluster by (a repeated column or a RECORD).
- Either key on a BigQuery view, which stores no rows to partition or cluster.

```text
exposes[orders].binding.location.partitionBy is ['placed_at', 'id']; a BigQuery table is partitioned by at most one column. Name one DATE, TIMESTAMP or DATETIME column, and cluster by the others (binding.properties.cluster_by).
```

**A live table.** BigQuery cannot partition an existing table. A live table whose contract already declared `partitionBy` without retention now plans a replacement, which `fluid apply` refuses without `--allow-data-loss`. Adding retention later on the same column is an in-place change.

### Encryption at rest (CMEK, 0.7.6)

```yaml
binding:
  platform: gcp
  format: bigquery_table
  location: { project: northwind-demo, dataset: telco_gold, table: churn_candidates, region: europe-west3 }
  encryption:
    kms: product
```

| `kms` value | Result |
|---|---|
| `product` | `google_kms_key_ring` `fluid-<id>-<dataset>` and `google_kms_crypto_key` `bigquery` (`rotation_period: 7776000s`, 90 days) in the dataset's location; `roles/cloudkms.cryptoKeyEncrypterDecrypter` for the BigQuery service agent; the key as the table's `encryption_configuration`, and as the dataset's default when the product owns the dataset |
| `projects/<p>/locations/<l>/keyRings/<r>/cryptoKeys/<k>` | that existing key |
| `none` | Google-managed keys |

An AWS key (`alias/...`, an ARN) is refused on GCP. Tables of one dataset that declare different keys are refused (`encryption-kms-mixed-dataset`). Adding a key to a live table plans its replacement and needs `--allow-data-loss`. A key ring cannot be deleted on GCP: `tofu destroy` schedules the key's versions for destruction and the next apply adopts the same names.

### Logical principals (`binding.principals`, 0.7.6)

The base contract names principals as the business knows them; each environment's overlay maps them to real identities on that cloud:

```yaml
# overlays/gcp.yaml
exposes:
  - binding:
      platform: gcp
      principals:
        group:data-platform@northwind.example: group:data-platform@<your-domain>
        group:analysts@northwind.example: group:analysts@<your-domain>
```

Replace `<your-domain>` with the domain of your own groups before `--env gcp` validates. A value is one identity, a list, or `[]` (no identity on this cloud, nothing granted). With `binding.principals` present, every principal GCP acts on must be mapped (`principal-unmapped`): those of the grants, column restrictions and row filters that cover the expose, and `readers` when column restrictions or row filters are declared. The same mapping drives dataset grants and policy-tag readers.

### Prerequisites for governed resources

| Feature | API | Role for the identity running `fluid apply` |
|---|---|---|
| Dataset grants | BigQuery | `bigquery.datasets.update` on the datasets |
| Column restrictions | `datacatalog.googleapis.com` | `roles/datacatalog.categoryAdmin` |
| Column restrictions with `access: mask` | `bigquerydatapolicy.googleapis.com` | `bigquery.dataPolicies.*`, which `roles/bigquery.dataOwner` on the project carries |
| Row filters | BigQuery | `bigquery.rowAccessPolicies.*`, which `roles/bigquery.dataOwner` on the project carries |
| `encryption.kms: product` | `cloudkms.googleapis.com` | `roles/cloudkms.admin` |

`fluid verify`'s policy-tag check needs `datacatalog.taxonomies.get` and `datacatalog.taxonomies.getIamPolicy`; its row-count query needs `roles/bigquery.jobUser`.

---

## What `fluid verify` checks on BigQuery

```bash
fluid verify contract.fluid.yaml --env gcp --strict
```

| Check | Fails as |
|---|---|
| The table exists | error |
| Columns and types match the contract | CRITICAL (missing column or changed type); a nullable or required mismatch is a warning, an extra column information |
| The dataset's location matches `location.region` | CRITICAL |
| Row count equals the last recorded load (`full_refresh`), or is at least what the runs landed since the last full load (`incremental_append`) | CRITICAL |
| The table is not empty | CRITICAL |
| Masked columns hold treated values | CRITICAL |
| Partition type, field and expiry; no table expiration *(retention)* | CRITICAL |
| The table's and the owned dataset's `kmsKeyName` *(encryption)* | CRITICAL |
| Each restricted column carries a tag whose fine-grained readers are exactly the derived set | CRITICAL |

Row access policies, the data policies of `access: mask` and their masked readers are not checked. The table is addressed as the load addresses it, with `{{ env.* }}` resolved. A GCS bucket, Pub/Sub topic or Iceberg warehouse reports `unsupported`. See [`fluid verify`](../cli/verify.md).

### What `fluid test` finds on BigQuery

*(since 0.50.2, [forge-cli #1318](https://github.com/Agenticstiger/forge-cli/pull/1318))* `fluid test` reads the table at the flat `binding.location` that the 0.7 schemas define (`project`, `dataset`, `table`), as `fluid verify` and `fluid apply` read it. `{{ env.* }}` is resolved.

Through 0.50.1 `fluid test` read only a `location.properties` block, which the schemas forbid. No schema-valid BigQuery contract reached its live check.

Two more changes arrive with it. A column's `required` is compared with the table's mode. With `BIGQUERY_EMULATOR_HOST` set, the check sends no credentials, as `fluid verify` does. When no table is reached, the `Resource exists`, `Schema fields` and `Row count / SLA` rows read `not checked`: see [When no live table was reached](../cli/test.md#when-no-live-table-was-reached).

::: tip Proven against real BigQuery
forge-cli's own tests prove the governed module against `tofu validate` and an in-process BigQuery stand-in. Measured against real Google Cloud on 4 October 2026, on 0.18.0: two lineage chains of eleven products were applied from shared base contracts with `fluid apply --env gcp`, each apply created its dataset, key ring and key, its table with daily partitions that expire after the retention, its dataset IAM members and a policy tag on each restricted column, and every `fluid verify` passed against the live platform. Querying as each persona, a denied column was refused by its policy tag. See [Governance parity](../concepts/governance-parity.md#what-has-been-proven).
:::

---

## Troubleshooting

### "Access Denied" during apply

The identity running `fluid apply` needs permission to create and update datasets, tables and dataset IAM in the target project. Grant it `roles/bigquery.dataOwner` and `roles/bigquery.jobUser` on that project, not `roles/bigquery.admin`, which carries project-wide BigQuery administration that an apply does not need. Add the roles in [Prerequisites for governed resources](#prerequisites-for-governed-resources) for the features the contract uses: `roles/datacatalog.categoryAdmin` for column restrictions and `roles/cloudkms.admin` for `encryption.kms: product`.

### A placeholder grant is refused

See [Placeholder principals are refused](#placeholder-principals-are-refused): map the principal in `binding.principals`.

### The dataset landed in `US`

The binding names no region. Set `location.region`; a dataset's location cannot be changed in place.

---

## Next Steps

- [GCP Walkthrough](../walkthrough/gcp.md): a hands-on deployment
- [`fluid apply`](../cli/apply.md): modes, embedded-SQL reads and landings
- [`fluid generate iac`](../cli/generate-iac.md): the emitted module and packaging modes
- [Governance & policy](../concepts/governance-policy.md)
- [Governance parity](../concepts/governance-parity.md)
- [One contract, two clouds](../recipes/one-contract-two-clouds.md)
- [DuckDB sandbox](../advanced/duckdb-sandbox.md): what build SQL may read
