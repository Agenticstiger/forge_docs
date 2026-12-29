# Provider Roadmap

What each provider does today, and what is not built yet. This page records status; it does not promise dates.

## Current status

| Provider | Plan / Apply | Orchestration generation | Availability |
|----------|-------------|-----------------|--------------|
| **GCP** | ✅ OpenTofu (`hashicorp/google`) | ✅ Airflow; Dagster and Prefect for some BigQuery, Cloud Storage and Pub/Sub actions | Available |
| **AWS** | ✅ OpenTofu (`hashicorp/aws`) | ✅ Airflow; Dagster and Prefect for some actions | Available |
| **Snowflake** | ✅ OpenTofu (`snowflakedb/snowflake`) | ✅ Airflow; Dagster and Prefect for SQL | Available |
| **Local (DuckDB)** | ✅ Native | N/A | Available |
| **Azure** | Not built | Not built | Not available |
| **Databricks** | ✅ OpenTofu (`databricks/databricks`) | dbt builds run as Databricks jobs; `fluid generate schedule` gives such a build no task | Available since 0.26.0 ([Databricks](./databricks.md)) |

**Legend:**
- **Plan / Apply**: `fluid plan` + `fluid apply` provision the platform's resources.
- **Orchestration generation**: `fluid generate schedule --scheduler airflow|dagster|prefect` writes a DAG, pipeline or flow. *(since 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* *(since 0.56.0)* Dagster and Prefect files also run AWS and Snowflake actions; a task that forge has no code for is refused (see [`fluid generate schedule`](../cli/generate.md#fluid-generate-schedule)).

ODPS and ODCS are spec exporters, not providers ([`fluid exporters`](../cli/exporters.md)). Data Mesh Manager and the FLUID Command Center are catalog targets reached with [`fluid publish`](../cli/publish.md).

## Governance by provider

"Available" covers provisioning and builds. Governance is not the same on every cloud. In 0.54.0:

| Contract field | GCP | AWS | Snowflake | Databricks (from 0.27.0) |
|---|---|---|---|---|
| `accessPolicy.grants` | dataset IAM members | not emitted; access is `binding.governance.lakeFormation.grants` | privileges on the table or view, granted to account roles *(0.51.0)* | one `databricks_grant` per principal, scoped by `resources` to the tables it names |
| `policy.authz.columnRestrictions` | Data Catalog policy tags; with `access: mask`, a BigQuery data policy *(0.19.0)* | Lake Formation excluded columns; with `access: mask`, a protected Glue view *(0.19.0)* | a masking policy per restricted column; `deny` reads as `NULL` *(0.51.0)* | Unity Catalog column masks; a denied column reads `NULL` |
| `policy.privacy.masking` | applied at landing by the DuckDB acquisition runner; checked by `fluid verify` | applied at landing by the DuckDB acquisition runner; checked by `fluid verify` | refused; nothing applies it on Snowflake *(0.51.0)* | applied at landing by the DuckDB acquisition runner; refused on an expose another build writes |
| `exposes[].lifecycle.expire` *(0.7.6)* | expiring DAY partitions | S3 lifecycle rule | a storage lifecycle policy that deletes rows *(0.56.0, [Row expiry](./snowflake.md#row-expiry))* | a Delta history limit, for a table rebuilt in full (`databricks-retention-*` otherwise) |
| `binding.encryption.kms` *(0.7.6)* | Cloud KMS key ring and key | KMS key as the bucket default | refused; Snowflake keys are an account setting *(0.51.0)* | refused |
| `policy.authz.rowFilters` *(0.7.6)* | a `google_bigquery_row_access_policy` per filter *(0.19.0)* | a Lake Formation data cells filter per filter *(0.19.0)* | one row access policy per table *(0.51.0)* | a Unity Catalog row filter |
| Governance labels | labels on the dataset, table and key *(0.19.0)* | tags on the bucket and key, parameters on the Glue table *(0.19.0)* | object tags *(0.51.0)*, column tags *(0.52.0)*, and `FLUID_CERTIFICATION` for a certification *(0.55.0, [Certification](./snowflake.md#certification))* | Unity Catalog tags |

`policy.privacy.masking` is applied when the data lands; no cloud receives a dynamic masking policy from it. A column restriction with `access: mask` is served by a BigQuery data policy on GCP and a protected Glue view on AWS *(both 0.19.0)*, a column mask on Databricks *(0.27.0)* and a masking policy on Snowflake *(0.51.0)*. [Governance parity](../concepts/governance-parity.md) compares AWS and GCP in full. The [GCP](./gcp.md#security-governance), [AWS](./aws.md) and [Snowflake](./snowflake.md#snowflake-native-security) pages give the detail.

## Not built yet

Not emitted in 0.54.0 (checked against the GCP and Snowflake emitters):

- **GCP:** BigQuery dynamic data masking from `policy.privacy.masking`, and VPC Service Controls. Row-level security, a data policy for a column restriction with `access: mask` *(0.19.0)*, and partitioning and clustering *(0.33.0, [Partitioning and clustering](./gcp.md#partitioning-and-clustering))* are built.
- **Snowflake:** anything from `policy.privacy.masking`, `policy.privacy.rowLevelPolicy`, `binding.encryption` or `binding.governance`, which are refused. Grants, column masks, row access policies and tags are built ([Snowflake](./snowflake.md#snowflake-native-security)).
- **Azure** as a `fluid apply` target.

## Orchestration code

```bash
fluid generate schedule contract.fluid.yaml --scheduler airflow
fluid generate schedule contract.fluid.yaml --scheduler dagster
fluid generate schedule contract.fluid.yaml --scheduler prefect
```

*(since 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* The `dagster` and `prefect` commands work only for BigQuery operations; *(since 0.56.0)* also for Cloud Storage buckets, Pub/Sub topics, and AWS and Snowflake actions.

`fluid generate-airflow` still exists; the docs use `fluid generate schedule`.

## One contract, several clouds

Keep one base contract and put each cloud's `binding` in an overlay ([per-environment overlays](../recipes/per-environment-overlays.md)), then apply with `--env`:

```bash
fluid apply contract.fluid.yaml --env aws --yes
fluid apply contract.fluid.yaml --env gcp --yes
```

Each provider keeps its own OpenTofu state (`fluid/<id>/<provider>/terraform.tfstate` under a remote backend), so the two applies do not plan to destroy each other's resources. The [switch-clouds recipe](../recipes/switch-clouds.md) shows the binding diff, and [One contract, two clouds](../recipes/one-contract-two-clouds.md) walks the whole deployment.

## Community providers

A provider is a Python package registered under the `fluid_build.providers` entry-point group. See [Creating Custom Providers](./custom-providers.md).

## Request a provider

- [Provider feature requests](https://github.com/Agenticstiger/forge-cli/issues?q=is%3Aissue+is%3Aopen+label%3Aprovider)
- [GitHub Discussions](https://github.com/Agenticstiger/forge-cli/discussions)
- [Open a provider request issue](https://github.com/Agenticstiger/forge-cli/issues/new?labels=provider-request)
