# `fluid demo`

Scaffold a customer-360 example project with sample data, then run it locally. No API key and no cloud account.

## Syntax

```bash
fluid demo [NAME] [--dry-run] [--no-run] [--quiet]
```

## Examples

```bash
fluid demo
fluid demo my-customer-360
fluid demo --dry-run
fluid demo my-project --no-run
```

`fluid demo` creates `fluid-demo/` in the current directory (or `NAME/`), from the same `customer-360` template that `fluid init --quickstart` uses:

```text
.
├── .fluid/run-id.txt
└── fluid-demo/
    ├── contract.fluid.yaml
    ├── README.md
    ├── data/
    │   ├── customers.csv
    │   ├── interactions.csv
    │   └── orders.csv
    ├── output/            # written by the pipeline run
    │   ├── customer_360.parquet
    │   └── high_value_customers.parquet
    └── .fluid/
        ├── db.duckdb
        └── init-receipt.json
```

## What the run writes

*(since 0.55.0, [forge-cli #1500](https://github.com/Agenticstiger/forge-cli/pull/1500))* `fluid demo` runs its pipeline. It writes the two tables of the example to `fluid-demo/output/`, `customer_360.parquet` and `high_value_customers.parquet`, and lists them at the end.

When the pipeline fails, the demo shows no success panel, prints the error of `fluid apply` and exits with its code. The run needs DuckDB, and the demo now fails without it: install it with `pip install 'data-product-forge[local]'`, or pass `--no-run` to scaffold only.

A `NAME` with spaces or capitals is turned into a folder name: `fluid demo "My Demo"` makes `my-demo/` and names that folder in its messages.

Through 0.54.0 the step that runs the pipeline failed, and the command still reported success and exited `0`.

## Key options

| Option | Description |
| --- | --- |
| `NAME` | Directory name for the demo project (positional, optional, default: `fluid-demo`). |
| `--dry-run` | Preview what would be created without writing anything. |
| `--no-run` | Scaffold the project but skip the pipeline run. |
| `--quiet`, `-q` | Suppress the next-steps panel and other post-success hints. |

## Notes

- The demo runs against the `local` provider. It has no option to deploy to a cloud account.
- It refuses to write into a symlinked target or a non-empty existing directory. Pick a different name or remove the directory first.
- `--no-run` needs no DuckDB, since it runs no pipeline.
- After it finishes you have a normal project: try [`fluid validate`](./validate.md), [`fluid plan`](./plan.md) and [`fluid apply`](./apply.md) inside it.
- To start your own project, use [`fluid init`](./init.md); for AI-guided creation, [`fluid forge`](./forge.md).
