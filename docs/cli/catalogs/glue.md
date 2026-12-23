# AWS Glue Data Catalog

Source-side catalog adapter for **AWS Glue Data Catalog**. Reads
tables, columns (including partition key columns), comments, table
parameters and Lake Formation tags on tables when present.

It does not read classifiers, lineage, glossaries or column tags.
Relationships are guessed from column names that end in `_id`.

> **Recommended for:** AWS-native teams using Glue as the metadata
> store for S3 / Athena / Redshift Spectrum / EMR.

## Install

```bash
pip install "data-product-forge[aws]"
```

Adds `boto3`. (Note: many users already have `boto3` installed for
unrelated reasons; the dep is harmless if duplicated.)

## Privileges to grant

The adapter is **read-only on metadata**. AWS IAM policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase",
        "glue:GetDatabases",
        "glue:GetTable",
        "glue:GetTables",
        "glue:GetPartitions",
        "glue:GetTableVersions"
      ],
      "Resource": "*"
    }
  ]
}
```

For Lake Formation tag reads (optional):

```json
{
  "Effect": "Allow",
  "Action": [
    "lakeformation:GetResourceLFTags",
    "lakeformation:ListLFTags",
    "lakeformation:GetLFTag"
  ],
  "Resource": "*"
}
```

If LF tag privileges are missing, the adapter soft-fails on tag
reads (forge still works).

## Authentication methods

| Method | When to use | Setup |
|---|---|---|
| **`iam_role`** ★ | Local dev and CI with a named profile | Uses the profile you name, or the default AWS chain. For a role in another account, set `role_arn` and `source_profile` in that profile (`~/.aws/config`) and give the wizard the profile name. |
| `instance_profile` | EC2 / Lambda | Takes the default AWS chain, so keys in the environment or a default profile come before the role attached to the compute. |
| `sso` | Federated SSO | `aws sso login --profile <name>`, then give the profile name. |
| `iam_key` | Legacy | Access key ID, secret access key, optional session token. |

★ `iam_role` is the wizard default.

## Setup

```bash
fluid ai setup --source glue --name glue-prod
# Auth methods for glue:
#   1. IAM Role via STS / profile (recommended) ★
#   2. EC2 / Lambda instance profile
#   3. AWS SSO (aws sso login)
#   4. IAM access key + secret (legacy)
# Pick an auth method [1-4, default=1]:
# AWS region (e.g. us-east-1)
# AWS profile name (optional; defaults to 'default')
# Role ARN to assume (optional)
```

At `Role ARN to assume`, leave it empty, and put the role into the profile as shown
above.

Or env vars:

```bash
export AWS_REGION=us-east-1
export AWS_PROFILE=my-profile     # named profile
# OR
export AWS_ACCESS_KEY_ID=...      # access keys
export AWS_SECRET_ACCESS_KEY=...
```

With only a region set, pass `--allow-metadata-service` to let the AWS default
chain supply the identity.

## End-to-end demo

```bash
fluid ai setup --source glue --name glue-prod

fluid forge data-model from-source \
  --source glue \
  --credential-id glue-prod \
  --database my_db \
  --tables orders customers \
  --technique dimensional \
  -o orders.fluid.yaml

fluid generate transformation orders.fluid.yaml -o ./dbt_orders --dbt-validate
```

`--database` is required for Glue (Glue tables are
database-scoped, not catalog-flat). `--tables` is optional: when
omitted, every table in the database is forged into one model.

## What lands where

::: warning A domain stops the forge in 0.53.0
A `domain` table parameter or Lake Formation tag is written to `metadata.domain`, which the contract schema refuses. The run fails validation and writes no contract.
:::

| Glue source | Forge output |
|---|---|
| Table `Description` | `OSIDataset.description` |
| Column `Comment` | `OSIDataset.fields[].description` |
| Table `Owner` | `metadata.owner.team` (excluded if it looks like a system role); a team or owner parameter or LF tag is used before it |
| Table `Parameters.domain` or LF tag `domain` | `metadata.domain` (see the warning above); the industry hint reads table parameters only |
| Other Lake Formation tags | Not written to a sensitivity policy |
| `PartitionKeys` | Ordinary columns; not carried into dbt `partition_by` |

## Pagination is honored

Glue's `GetTables` API caps at ~100 tables per page. The adapter
walks the `NextToken` to exhaustion: large catalogs return every
table, not just the first page.

## Empty by design: no Glue lineage today

The adapter returns no lineage for Glue.

## Common errors

### `CatalogConfigError: boto3 is not installed`
Run `pip install "data-product-forge[aws]"`.

### `CatalogPermissionError: Catalog denied a metadata read on ...`
The suggestions include a command that attaches a managed policy which AWS's policy
reference does not list. Grant the IAM policy above instead.

### `CatalogConnectionError: Catalog object not found: ...`
Verify the database exists in the configured region. Glue databases
are region-scoped: a `us-east-1` database is invisible from a
`us-west-2` client.

### `CatalogConfigError: Glue CatalogScope requires 'database'`
Pass `--database my_db`.

## See also

- [Catalog index](README.md)
- [AWS provider page](../../providers/aws.md)
