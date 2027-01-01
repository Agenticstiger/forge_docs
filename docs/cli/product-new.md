# `fluid product-new`

Bootstrap a new FLUID data-product skeleton with a minimal sample contract.

## Syntax

```bash
fluid product-new --id PRODUCT_ID [--out-dir DIR] [--force]
```

## Key options

| Option | Description |
| --- | --- |
| `--id` | Product ID, e.g. `gold.customer360_v1`. Required. |
| `--out-dir` | Where to create the product files. Default `products`. |
| `--force` | *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* Overwrite a contract file that holds something else. Without it, the command stops, exits `1` and writes nothing. |

## Examples

```bash
fluid product-new --id gold.customer360_v1
fluid product-new --id silver.orders_v1 --out-dir services
```

## What it writes

```bash
fluid product-new --id gold.customer360_v1
```

```text
products/
└── gold_customer360_v1/
    └── contract.fluid.json
```

```json
{
  "fluidVersion": "0.7.7",
  "kind": "DataProduct",
  "id": "gold.customer360_v1",
  "name": "customer360_v1",
  "domain": "Customer",
  "metadata": {
    "layer": "Gold",
    "productType": "CDP",
    "owner": { "team": "Data" }
  },
  "consumes": [],
  "builds": [
    {
      "id": "main_build",
      "pattern": "hybrid-reference",
      "engine": "dbt",
      "repository": "./models",
      "properties": { "model": "customer360_v1" },
      "execution": { "trigger": { "type": "schedule", "cron": "15 2 * * *" } }
    }
  ],
  "exposes": [
    {
      "exposeId": "customer360",
      "kind": "table",
      "version": "1.0.0",
      "binding": {
        "platform": "local",
        "format": "csv",
        "location": { "path": "runtime/customer360.csv" }
      },
      "contract": {
        "schema": [
          { "name": "customer_id", "type": "string", "required": true }
        ]
      }
    }
  ]
}
```

For this id, the `gold.` prefix produced `layer: Gold` and `productType: CDP`. The owner, domain, cron and the expose are placeholders: replace them.

*(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* The skeleton has one expose, so `fluid validate` accepts it as written. Through 0.55.0 it had none, and validation failed.

```bash
fluid validate products/gold_customer360_v1/contract.fluid.json
```

To add another expose, use [`fluid product-add`](./product-add.md#examples).

## Notes

- The file is JSON (`contract.fluid.json`), in `<out-dir>/<id-with-underscores>/`. The skeleton has one `dbt` build with a 02:15 daily cron, an empty `consumes` and one `local` expose.
- `fluid product-new` writes `fluidVersion: 0.7.7`, the latest stable version. An older version still validates; to move a contract up, change the line and run `fluid validate`. See [which `fluidVersion` each scaffolder writes](./init.md#which-fluidversion-each-path-writes) for the other paths.
- For a fuller scaffold (with sample data, overlays and CI), use [`fluid init`](./init.md) or [`fluid demo`](./demo.md). For AI-guided creation, use [`fluid forge`](./forge.md).
- To extend an existing product contract with sources, exposures, or DQ checks, use [`fluid product-add`](./product-add.md).
