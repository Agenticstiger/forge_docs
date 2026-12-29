---
title: Getting Started
description: Install the CLI, scaffold a data product, and validate, plan, apply, verify and test it on your laptop with DuckDB. Run end to end on CLI 0.53.0.
---

# Getting Started

Build a data product on your laptop: install the CLI, scaffold a contract, then validate, plan, apply, verify and test it on DuckDB. No cloud account and no credentials.

This page was run end to end on CLI `0.53.0`, in an empty directory, with a fresh virtual environment and Python 3.12. Every command is followed by the output it printed, trimmed with `...` and with absolute paths shortened.

**Time:** about 10 minutes · **Needs:** Python 3.11 or newer *(since 0.56.0, [forge-cli #1614](https://github.com/Agenticstiger/forge-cli/pull/1614))* (on Python 3.10, `pip` installs 0.55), `pip`, and access to PyPI for the install

## What you build

One data product, `analytics.my-first-product`. It reads a CSV of orders, totals them per customer, writes the result to a CSV file, and declares a data-quality rule that `fluid test` checks.

## Install the CLI

```bash
pip install "data-product-forge[local]"
fluid version
```

```text
╭───────────────────────────────────── 📦 Version Information ─────────────────────────────────────╮
│ FLUID CLI                                                                                        │
│ Version: 0.56.0                                                                                  │
│ API: v1                                                                                          │
│                                                                                                  │
│ Supported Specifications:                                                                        │
│ • FLUID 0.7.1, 0.7.2, 0.7.3, 0.7.4, 0.7.5, 0.7.6, 0.7.7 (preview)                                │
│ • Default: 0.7.6                                                                                 │
│ • Latest (stable): 0.7.6                                                                         │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
...
```

The package is `data-product-forge` and the command is `fluid`. The older `fluid-forge` package stopped at `0.7.9`; do not install it.

The `local` extra installs DuckDB (`duckdb>=1.5.0`), pandas, numpy, pytz and botocore, which the local engine runs on. Without the extra a local build fails with `duckdb not installed. Install it with: pip install 'duckdb>=1.5,<3'`. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* The DuckDB range is `duckdb>=1.5.0,<3` (through 0.47.0 it was `<2`), and `pytz` comes with the extra: see [Installing next to the FLUX engine](#installing-next-to-the-flux-engine). Add an extra for each place you deploy to:

| Extra | For | Installs |
| --- | --- | --- |
| `local` | Builds on your machine (DuckDB) | `duckdb`, `pandas`, `numpy`, `pytz`, `botocore` |
| `gcp` | BigQuery | Google Cloud client libraries, `dbt-bigquery` |
| `aws` | S3, Glue, Athena | `boto3` |
| `iceberg` | *(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* Publishing a local Iceberg expose to an Iceberg REST catalogue | `pyiceberg`, `pyarrow`, `requests` |
| `snowflake` | Snowflake | `snowflake-connector-python`, `dbt-snowflake` |
| `litellm` (alias `ai`) | *(from 0.27.0)* The AI backend for `fluid forge` with an API-key provider, `fluid forge data-model` with an API-key provider (`--llm-provider openai|anthropic|gemini|ollama`), `fluid ai setup` and the copilot | `litellm` |
| `mcp` | *(from 0.27.0)* The MCP server SDK for `fluid mcp serve`, MCP output ports, `fluid scaffold-ide` and `mcp-sampling` (which runs inside `fluid mcp serve`). *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `--llm-provider mcp-sampling` is removed. | `mcp` |
| `lineage` | *(from 0.27.0)* Emitting OpenLineage events when `OPENLINEAGE_URL` is set | `openlineage-python` |
| `standard` | *(from 0.27.0)* `litellm` and `mcp` together: the AI and MCP packages a 0.27.0 base install has | `litellm`, `mcp` |

The table lists the extras a first project needs. A base install has none of `litellm`, `mcp` and `openlineage-python` (it had them through 0.27.0), so name the extra for any AI, MCP or lineage feature you use, for example `pip install "data-product-forge[local,litellm]"`; it works on 0.27.0 too. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* [Upgrading](../upgrading.md#changes-in-0-28-0) lists every extra, and what changes for a base install in 0.28.0.

```bash
pip install "data-product-forge[local,gcp]"           # several extras at once
pip install "data-product-forge[local]==0.56.0"       # an exact version, for CI
```

A cloud `fluid apply` runs OpenTofu, so it also needs `tofu` 1.12.0 or newer on your `PATH`, or `fluid apply --ensure-opentofu`, which downloads a pinned build (1.13.11) from the OpenTofu release and checks it against a SHA-256 digest (integrity, not a signature). *(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* For production CI, install OpenTofu with a cosign- or gpg-verified install instead, and keep `tofu` on the runner image. The local path in this tutorial does not use OpenTofu.

Coming from an older release? [Upgrading](../upgrading.md) has a checklist for each version you cross.

### Installing next to the FLUX engine

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* forge needs `duckdb>=1.5.0,<3`: the `local` and `profile` extras and the verify image ask for it, and `pytz` is in both extras. DuckDB 2.x needs Python 3.11 or newer. The FLUX engine's `sql` and `calibrate` extras need DuckDB 2.x, and since 0.48.0 `fluid` and `fluxsim` can share one environment. Through 0.47.0 the range was `<2` and they could not. Separate environments still work, for example with `uv tool` or `pipx`:

```bash
uv tool install "data-product-forge[local,profile]"
uv tool install "flux-sim-engine[sql]"
```

The profile is a JSON file, and that file is the handoff: [`fluid profile`](../cli/profile.md#next-flux) writes it and `fluxsim` reads it, so the two CLIs need no shared environment. Through 0.47.0, an install that held DuckDB 2.x moved back to 1.5.x when you installed forge into it: see [Upgrading](../upgrading.md#changes-in-0-48-0).

## Step 1: Scaffold a product

```bash
mkdir fluid-quickstart && cd fluid-quickstart
fluid init my-first-product --blueprint fluid.starter
```

```text
Created fluid.workspace.yaml — workspace my-first-product

╭───────────────────────────────────────── Blueprint Mode ─────────────────────────────────────────╮
│ 📦 Creating from blueprint: Starter Data Product                                                 │
│                                                                                                  │
│ Minimal Bronze data product (embedded SQL → local CSV) — the quickest way to a valid, runnable   │
│ contract.                                                                                        │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯

✅ Created my-first-product/contract.fluid.yaml from blueprint fluid.starter
Next: cd my-first-product && fluid validate
...
```

`fluid init` writes into two directories. The one you ran it in becomes the [workspace](../concepts/workspaces.md) root; `my-first-product/` is the product:

```text
fluid-quickstart/
├── fluid.workspace.yaml
├── .gitignore
├── .fluid/
│   └── init-receipt.json
└── my-first-product/
    ├── contract.fluid.yaml
    └── .fluid/
        └── forge-receipt.json
```

Commit these files except the two receipts. The generated `.gitignore` leaves out `runtime/` (where local builds write) and the receipt beside it. It does not match the product's own `my-first-product/.fluid/forge-receipt.json`, so add the line `**/.fluid/forge-receipt.json` to it. [`fluid init`](../cli/init.md#what-fluid-init-writes) describes each file.

`fluid init my-project --quickstart` scaffolds the larger `customer-360` example, which also runs on the local engine. This page uses the `fluid.starter` blueprint, a single SQL statement that is short enough to read whole.

## Step 2: Read the contract

```bash
cd my-first-product
cat contract.fluid.yaml
```

```yaml
# FLUID Data Product Contract
# Docs: https://agenticstiger.github.io/forge_docs/concepts/contract.html
fluidVersion: 0.7.4
kind: DataProduct
id: analytics.my-first-product
name: my-first-product
description: my-first-product — generated from the fluid.starter blueprint.
domain: analytics
metadata:
  layer: Bronze
  owner:
    team: data-platform
  provenance:
    ...
builds:
- id: my-first-product_build
  pattern: embedded-logic
  engine: sql
  properties:
    sql: "SELECT\n  'Hello from the my-first-product data product' AS message,\n \
      \ CURRENT_TIMESTAMP AS created_at\n"
exposes:
- exposeId: my-first-product_output
  kind: table
  binding:
    platform: local
    format: csv
    location:
      path: runtime/out/my-first-product.csv
  contract:
    schema:
    - name: message
      type: string
    - name: created_at
      type: timestamp
```

Three blocks do the work:

- **`builds[]`** says how the data is produced: here, one SQL statement that DuckDB runs.
- **`exposes[]`** says what the product offers: one table, with a typed schema.
- **`binding`**, inside the expose, says where it lands: a CSV file on this machine. It is the block that changes when the product moves to another platform: `platform`, `format` and `location` together ([Builds, exposes, bindings](../concepts/builds-exposes-bindings.md#moving-a-product-to-another-platform)).

`fluidVersion` is the version of the contract schema the file is written against. The blueprint writes `0.7.4`; `0.7.6` is the latest stable schema, and the CLI accepts both. See [Understand the version numbers](#understand-the-version-numbers).

## Step 3: Validate and plan

```bash
fluid validate contract.fluid.yaml
```

```text
✅ Valid FLUID contract (schema v0.7.4)
Validation completed in 0.156s
```

```bash
fluid plan contract.fluid.yaml
```

```text
============================================================
FLUID Execution Plan
============================================================
Contract: my-first-product
Version: 0.7.4
Total Actions: 2
============================================================

1. provision_my-first-product_output (provisionDataset)
2. schedule_my-first-product_build (scheduleTask)

✅ Plan saved to:
.../my-first-product/plan.json
```

`validate` checks the file against the schema. `plan` lists what an apply would do and writes it to `plan.json`; it changes nothing else.

## Step 4: Apply

```bash
fluid apply contract.fluid.yaml --yes --mode amend-and-build
```

```text
================================================================================
🚀 FLUID Build Runner
================================================================================
...
🔷 Build 'my-first-product_build' (embedded-SQL / local DuckDB)
   ✅ Completed in 0.03s — 1 action(s) executed
   📁 .../my-first-product/runtime/out/my-first-product.csv
...
Total builds: 1
✅ Executed: 1
❌ Failed: 0
```

On Python 3.11 or newer a fresh install gets DuckDB 2.x, and a command that reads or writes local files through it logs a `duckdb_path_check_folds_dotdot` warning, once per run. [The path check on DuckDB 2.0](../advanced/duckdb-sandbox.md#the-path-check-on-duckdb-2-0) says what it means and what you can set.

`--mode amend-and-build` creates the output and runs every build in `builds[]`. It is the mode to name on a cloud target too, where a plain `fluid apply` runs no build. On the local provider a plain `fluid apply` runs this SQL as well, and also writes `runtime/out/preview_0.csv`. The modes are listed in [`fluid apply`](../cli/apply.md).

Look at what landed:

```bash
cat runtime/out/my-first-product.csv
```

```text
message,created_at
Hello from the my-first-product data product,2026-12-23 13:49:50.835569+00
```

## Step 5: Verify

```bash
fluid verify contract.fluid.yaml --strict
```

```text
📋 Verifying: my-first-product_output
   Format: csv
   ...
   📊 Rows: 1

   🔍 Dimension 1: Schema Structure
      ✅ PASS - All 2 declared columns present

   ⚪ Data types, constraints, location: not checked for local files (column names, row count and
masked-value shapes only)
...
✅ Match: 1
⚠️  Mismatch: 0
❌ Error: 0
```

`verify` reads what was deployed and compares it with the contract. For a local file it checks column names and the row count; on a cloud target it also checks types and, where the provider supports it, the governance the contract declares ([`fluid verify`](../cli/verify.md)). With `--strict` it exits 1 when a declared column is missing or the file has columns the contract does not declare; without `--strict` it reports the drift and exits 0. Use `--strict` in CI.

## Step 6: Make it read your data

Create `data/orders.csv` next to the contract:

```csv
order_id,customer_id,amount
1,C001,120.00
2,C002,35.50
3,C001,80.25
4,C003,210.00
5,C002,14.75
```

In `contract.fluid.yaml`, replace everything from `builds:` to the end of the file with:

```yaml
builds:
- id: my-first-product_build
  pattern: embedded-logic
  engine: sql
  properties:
    sql: |
      SELECT
        customer_id,
        COUNT(*) AS orders,
        ROUND(SUM(amount), 2) AS revenue
      FROM read_csv_auto('data/orders.csv')
      GROUP BY customer_id
      ORDER BY customer_id
exposes:
- exposeId: my-first-product_output
  kind: table
  binding:
    platform: local
    format: csv
    location:
      path: runtime/out/my-first-product.csv
  contract:
    schema:
    - name: customer_id
      type: string
    - name: orders
      type: integer
    - name: revenue
      type: decimal
    dq:
      rules:
      - id: customer_id_present
        type: completeness
        selector: customer_id
        severity: error
        description: Every row names a customer.
```

Run the commands from the directory that holds the contract: the path in `read_csv_auto(...)` resolves against your working directory, so `fluid apply` from another directory fails with `No files found that match the pattern "data/orders.csv"`. Contract SQL runs in a sandbox that reads only the contract's directory, its workspace and a few declared locations, so keep source files inside the project ([DuckDB sandbox](../advanced/duckdb-sandbox.md)).

Apply again and look at the result:

```bash
fluid apply contract.fluid.yaml --yes --mode amend-and-build
cat runtime/out/my-first-product.csv
```

```text
customer_id,orders,revenue
C001,2,200.25
C002,2,50.25
C003,1,210.0
```

`fluid verify contract.fluid.yaml --strict` now reports `📊 Rows: 3` and `✅ PASS - All 3 declared columns present`.

## Step 7: Test the data-quality rule

```bash
fluid test contract.fluid.yaml
```

```text
┏━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ #    ┃ Result ┃ Check                  ┃ Details                     ┃
┡━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1    │ ✅     │ Schema syntax          │ Valid                       │
│ 2    │ ✅     │ Provider connection    │ OK                          │
│ 3    │ ✅     │ Binding configuration  │ OK                          │
│ 4    │ ✅     │ Resource exists        │ 1 exposed resource(s) found │
│ 5    │ ✅     │ Schema fields          │ All fields match            │
│ 6    │ ✅     │ Row count / SLA        │ OK                          │
│ 7    │ ✅     │ Quality tests          │ 1 rule(s) passed            │
│ 8    │ ⚠️     │ Metadata / governance  │ 1 info/warning(s)           │
└──────┴────────┴────────────────────────┴─────────────────────────────┘

✅ 7 passed  |  1 warned  |  0 error(s)  |  0 warning(s)  |  0.59s
Data-quality rules: 1/1 passed
```

Row 7 ran the `dq.rules` you declared against the output. The warning in row 8 is informational: the contract has no `metadata.tags`.

Now break the data on purpose. Add a row with no customer, apply, and test again:

```bash
echo "6,,9.99" >> data/orders.csv
fluid apply contract.fluid.yaml --yes --mode amend-and-build
fluid test contract.fluid.yaml
```

```text
│ 7    │ ❌     │ Quality tests          │ Every row names a customer. — completeness for          │
│      │        │                        │ 'customer_id' is 75.00%                                 │
...
❌ 6 passed  |  1 warned  |  1 failed  |  1 error(s)  |  0 warning(s)  |  0.38s
Data-quality rules: 0/1 passed
```

The apply succeeded and wrote the bad row: `fluid apply` does not evaluate `dq.rules`. `fluid test` does, and it exited 1 because the rule's severity is `error`. Put `fluid test` after the apply in CI and a failing rule stops the pipeline. Remove the last line of `data/orders.csv` to go back to a passing product.

## Understand the version numbers

Two numbers, two meanings:

- `fluid version` reports the CLI release you installed.
- `fluidVersion` inside a contract selects the [contract schema](../reference/README.md) it is written against. `0.7.6` is the latest stable schema, and the one a contract that names no `fluidVersion` is tried against first. `fluidVersion` is required, so that contract still fails validation. `0.7.7` is a preview you opt into by writing `fluidVersion: "0.7.7"`; the [0.7.7 preview delta](../reference/contract-0.7.7-preview.md) lists what it adds.

Each scaffolder writes its own version: `--quickstart` (without `--provider gcp|snowflake`) and directory templates write `0.7.5`; the `gcp` and `snowflake` quickstarts and the `fluid.starter` blueprint write `0.7.4`; `--blank`, code templates, `--discover`, `fluid product-new` and `fluid import` write `0.7.6`. `fluid import schema-registry`, and a dbt import that carries relationships or a validity window, write `0.7.7`. The table is in [Which `fluidVersion` each path writes](../cli/init.md#which-fluidversion-each-path-writes). An older version keeps validating; to move a contract up, change the line and run `fluid validate`. The schema itself is published as the [FLUID specification](https://open-data-protocol.github.io/fluid/).

## The AI-assisted path: `fluid forge`

`fluid init` scaffolds from a fixed template or blueprint. `fluid forge` looks at the files in your directory and drafts a contract with the LLM provider you configure with `fluid ai setup`:

```bash
fluid forge
fluid forge --context "orders per customer for the finance team"
```

With no provider configured, `fluid forge` asks whether to continue in a guided mode that uses no AI. An API-key provider, or Ollama, also needs the `litellm` extra.

`fluid forge` writes one contract file. `fluid split` turns it into a root file plus a `fragments/` directory, and `validate`, `plan` and `apply` resolve the fragments ([Contract fragments](../concepts/fragments.md)). See [AI forge and data-model journeys](../walkthrough/ai-forge-data-model.md).

## Where next

The rest of the docs follow one product from here to production. Read in this order, or jump to what you need:

| Next | Page |
| --- | --- |
| Chain two local products, and see the local engine's limits | [Local walkthrough](../walkthrough/local.md) |
| Understand the contract | [What is a contract](../concepts/contract.md), then [Builds, exposes, bindings](../concepts/builds-exposes-bindings.md) |
| Split a large contract into files | [Contract fragments](../concepts/fragments.md) |
| Run one contract in dev, staging and prod, or on two clouds | [Environments and overlays](../concepts/environments-and-overlays.md), [One contract, two clouds](../recipes/one-contract-two-clouds.md) |
| Deploy to a cloud | [BigQuery](../walkthrough/gcp.md), [Snowflake quickstart](./snowflake.md), [AWS provider](../providers/aws.md), [Switch clouds](../recipes/switch-clouds.md) |
| Govern it | [Governance & policy](../concepts/governance-policy.md), [Governance parity](../concepts/governance-parity.md), [Sovereignty](../concepts/sovereignty.md), [Agent policy](../concepts/agent-policy.md) |
| Ship it through CI | [The 11-stage pipeline](../walkthrough/11-stage-pipeline.md), [Declarative Airflow](../walkthrough/airflow-declarative.md), [Command Center](../concepts/command-center.md) |
| Change it once it is live | [Change a live data product](../recipes/evolve-a-live-product.md), [Upgrading](../upgrading.md) |

The full list of tutorials, with what each one needs, is on the [tutorials page](../walkthrough/README.md).

## Troubleshooting

### `fluid: command not found`

The virtual environment that holds the CLI is not on your `PATH`. Activate it, or run the module directly:

```bash
python -m fluid_build.cli --help
```

### A local build fails with `duckdb not installed`

Install the `local` extra: `pip install "data-product-forge[local]"`.

### Check the installation

```bash
fluid doctor
```

`fluid doctor` prints a summary of its checks, the readiness of the LLM provider for `fluid forge`, where Forge keeps its store, and the secrets settings. On a machine with no LLM provider set up it reports `Action needed`; this tutorial does not need one.

---

## Need help?

- **Questions or ideas?** [Start a GitHub Discussion](https://github.com/Agenticstiger/forge-cli/discussions)
- **Bug or unexpected behavior?** [Open an issue](https://github.com/Agenticstiger/forge-cli/issues) with what you ran and what you saw
- **Want to contribute?** See [the contributing guide](../contributing.md)
