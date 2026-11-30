# Cost attribution keys

Forge stamps one product key on every billable resource it creates, so a cloud bill can be split by data product. It also records what it stamped and what it could not stamp, so you can check the result against the bill.

::: warning Draft, waits for the forge-cli release that ships the keys
Everything below describes the release that introduces the keys. Do not rely on it with an earlier CLI.
:::

## Examples

Plan a product, then read the `attribution` block that `plan.json` records:

```bash
fluid plan contract.fluid.yaml --env prod --out plan.json
jq '.attribution.product' plan.json
```

```json
{
  "fluid_product_id": "gold.garden_plots",
  "fluid_product_hash": "a13894704acb",
  "fluid_env": "prod",
  "fluid_domain": "gardens"
}
```

List what forge tagged and what it could not:

```bash
jq '.attribution.resources[] | {provider, type, address, tags}' plan.json
jq '.attribution.uncarried' plan.json
```

On AWS the keys are ordinary resource tags, so the AWS CLI shows them:

```bash
aws s3api get-bucket-tagging --bucket my-garden-plots-bucket
```

Ask the CLI what it stamps and which resources can carry the keys on each cloud:

```bash
fluid describe --self --json | jq '.attribution'
```

## What forge stamps on each provider

| Provider | Mechanism |
| --- | --- |
| AWS | Resource tags |
| GCP | Labels |
| Snowflake | Object tags |
| Databricks | Custom tags, including job tags |

`fluid describe --self --json` lists, for each cloud, the resource types that carry the keys (`carries`) and those that cannot (`cannotCarry`).

## The key set

| Key | Value |
| --- | --- |
| `fluid_product_id` | The contract `id` exactly as written |
| `fluid_product_hash` | The first 12 lowercase hex characters of the SHA-256 of the UTF-8 bytes of the exact id |
| `fluid_env` | The environment that chose the overlay: `--env`, or a bundle's own environment. Omitted when none was resolved |
| `fluid_domain` | The contract's root `domain`, else `metadata.domain`. Omitted when neither exists |

Forge does not read `$FLUID_ENV` to fill `fluid_env`.

`fluid_product_hash` exists because GCP label values cannot hold dots, and contract ids usually do. Two ids can also collapse into one GCP label, so join on the hash when you need an exact match. Compute it yourself to check a bill row:

```bash
printf %s 'Gold.Garden_Plots' | shasum -a 256 | cut -c1-12
# 80723522bedc
```

### Value rules per cloud

Each cloud accepts different characters, so forge rewrites the value to fit.

| Cloud | Rule | Example |
| --- | --- | --- |
| AWS tags | The value as written. Characters other than Unicode letters and digits, `_`, space and `. : / = + - @` become `_`. Cut to 256 characters | `gold.garden_plots` stays as it is |
| Databricks custom and job tags | The same rule as AWS | `gold.garden_plots` stays as it is |
| GCP labels | Lowercased, `[^a-z0-9_-]` becomes `_`, cut to 63 characters | `Gold.Garden_Plots` becomes `gold_garden_plots` |
| Snowflake tags | The tag name is the key in upper case, such as `FLUID_PRODUCT_ID`. The value is as written, cut to 256 characters | `FLUID_PRODUCT_ID = 'gold.garden_plots'` |

## Legacy spellings

Earlier releases wrote the product id under other keys. Forge keeps writing them for two minor releases after the release that adds the new keys, then stops. Move any report or policy that reads an old spelling to `fluid_product_id` (or `fluid_product_hash` on GCP) within that window.

| Cloud | Legacy keys | Notes |
| --- | --- | --- |
| AWS | `fluid_contract`, `fluid:contract:id`, `fluid:contract_id` | `fluid_contract` holds the id as an identifier: non-alphanumeric characters become `_`, with an `r_` prefix when it starts with a digit |
| GCP | `fluid_contract`, `fluid_contract_id`, `fluid-contract-id` | `fluid-contract-id` turns `.` into `-` |
| Snowflake | `FLUID_CONTRACT_ID` | |
| Databricks | `fluid_product` | |

The attribution block lists these under `deprecated`, with how long they are kept.

## Activate the keys on your bill

Forge tags resources. Your cloud reports a tag on the bill only after you switch it on, and that step belongs to your cloud admin.

### AWS

1. Deploy once, so a resource that carries the keys has been billed. AWS lists a user-defined tag key only after it has billed a resource with that key.
2. In the management account, open Billing and Cost Management, then Cost allocation tags.
3. Under User-defined cost allocation tags, activate `fluid_product_id`, `fluid_product_hash`, `fluid_env` and `fluid_domain`.
4. Choose Backfill tags to cover up to the previous 12 months.

### Google Cloud

Labels on resources reach the billing export on their own. Label jobs that forge does not submit, such as queries your own tools run, with `fluid_product_hash` yourself, so their cost joins the same product.

## What `plan.json` and `MANIFEST.json` record

Both files carry a versioned `attribution` block. Its `$schema` is `https://agenticstiger.github.io/forge_docs/schemas/attribution-1.json`, which this site hosts. In `plan.json` the block is covered by the plan digest. In `MANIFEST.json` it sits outside the file digest.

| Field | Content |
| --- | --- |
| `$schema` | The schema URL, which is also the schema's `$id` |
| `version` | The block version, `"1.0"` |
| `keys` | The key names |
| `product` | `fluid_product_id`, `fluid_product_hash`, and `fluid_env` and `fluid_domain` when present |
| `deprecated` | A `note`, `keptFor`, and the legacy `keys` per cloud |
| `clouds` | Per cloud, either `status: "emitted"` with the `values` written and the `legacy` values, or `status: "unavailable"` with a `reason` |
| `resources` | The billable resources: `provider`, `type`, `address`, `carrier` (`tags`, `labels`, `custom_tags`, `parameters` or `association`), `tags`, and `missing` |
| `uncarried` | The resources that cannot carry the key: `provider`, `type`, `address`, and the `reason` |

A resource in `uncarried` appears on the bill as unallocated cost, so check that list first when a product's cost looks low. A cloud with `status: "unavailable"` is stamped nowhere, and its `reason` says why.

The schema only gains fields, so read `version` before you parse and ignore fields you do not know.

## `--estimate-cost`

`fluid plan --estimate-cost` stays accepted but is hidden from help. It prints "Cost estimation is not available: this provider does not implement it." Measure cost from your bill with the keys above.
