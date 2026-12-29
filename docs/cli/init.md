# `fluid init`

Create a new project: a working example, an empty skeleton, a bundled blueprint, or Bronze contracts discovered from an existing source.

## Syntax

```bash
fluid init [NAME] [OPTIONS]
```

With no mode flag, `fluid init NAME` starts the AI-assisted path (the same copilot as [`fluid forge`](./forge.md)), which needs `pip install "data-product-forge[litellm]"` for an API-key provider. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* Every example below picks a mode explicitly, so none of them needs an AI key.

## Examples

```bash
# A working example with sample data
fluid init my-project --quickstart

# An empty skeleton
fluid init my-project --blank

# A bundled blueprint, with no network and no AI key
fluid init orders --blueprint fluid.starter --domain sales --owner-team growth

# A provider starter: a Bronze product bound to a BigQuery or Snowflake table
fluid init my-project --quickstart --provider gcp
fluid init my-project --quickstart --provider snowflake

# A named template, and the templates `--list-templates` shows
fluid init my-project --template first-dag
fluid init --list-templates

# Bronze contracts from an existing source (see below)
fluid init shop --discover file:///data/csvs
```

*(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* The Snowflake starter reads its account from `SNOWFLAKE_ACCOUNT`; set it before you validate. Before, it wrote the placeholder `your_account`, which `fluid validate` refuses.

After `--quickstart` the CLI prints (trimmed):

```text
Created fluid.workspace.yaml — workspace my-project
...
✅ Created project from customer-360 template

╭─────────────────────────────── ✅ Next steps ────────────────────────────────╮
│    fluid status                                see what you have             │
│    fluid validate                              check the contract            │
│    fluid plan --env dev                        preview a run                 │
│    fluid forge --ci github_actions             add CI                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

The next-steps panel stops at `plan`. To run a scaffold, `cd` into it and `fluid apply contract.fluid.yaml`; what a local apply writes depends on the contract (see [Run what you scaffolded](#run-what-you-scaffolded)).

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* The `customer-360` product that `--quickstart` writes passes `fluid test` as generated. Its two pattern rules now declare their patterns, so `fluid apply` followed by `fluid test contract.fluid.yaml` exits `0` with `Data-quality rules: 5/5 passed`.

## What `fluid init` writes

`fluid init my-project --quickstart` writes into two directories. The directory you run it from becomes the workspace root, and `my-project/` is the product.

```text
.                                  # workspace root: the directory you ran init in
├── fluid.workspace.yaml           # kind: WorkspaceConfig
├── .gitignore                     # a managed block; see below
├── .fluid/
│   ├── init-receipt.json          # what init produced; ignored by the generated .gitignore
│   └── team-memory.yaml           # team conventions the copilot reads
└── my-project/
    ├── contract.fluid.yaml
    ├── README.md
    ├── data/                      # sample CSVs (customers, orders, interactions)
    └── .fluid/
        └── forge-receipt.json     # provenance record; ignored by the generated .gitignore
```

*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `fluid init` no longer writes `.fluid/team-memory.yaml`: the copilot that read it is removed.

Commit `fluid.workspace.yaml`, `.gitignore`, `.fluid/team-memory.yaml` and everything in `my-project/` except the receipt. The generated `.gitignore` block excludes `.fluid/init-receipt.json`, `.fluid/forge-receipt.json`, `.fluid/copilot-memory.json`, `.fluid/logs/`, `**/.fluid/debezium/`, `**/.fluid/meltano/` and `runtime/` ([what to commit](./split.md)).

`--blank`, `--blueprint` and the provider starters write the same workspace files, and a product directory that holds `contract.fluid.yaml` and `.fluid/forge-receipt.json` only. Directory templates add their `README.md` and sample data.

*(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* `--template`, `--quickstart` and `--yes` without an LLM refuse a product folder that is not empty, as `--blank` and `--blueprint` do; before, they wrote over the files in it. A folder that holds only `.git` is fine for all of them and for `fluid demo`.

## Options

| Option | Description |
| --- | --- |
| `NAME` | Project name. Default: auto-generated. |
| `--quickstart` | The recommended first project. With the default provider it scaffolds the `customer-360` template. With `--provider gcp` or `--provider snowflake` it scaffolds a provider starter from a bundled blueprint. |
| `--blank` | An empty project skeleton. |
| `--template NAME` | Create from a named template. See [Templates](#templates). |
| `--blueprint ID` | Create from a bundled marketplace blueprint: `fluid.starter`, `fluid.analytics-daily`, `fluid.starter-gcp` or `fluid.starter-snowflake`. See [Blueprints](../advanced/blueprints.md). |
| `--list-templates` | Show the code templates and exit. See [Templates](#templates) for why this list is shorter than what `--template` accepts. |
| `--discover URI` | Introspect a source and emit one Bronze acquisition contract per discovered stream. See [`--discover`](#discover-—-introspect-a-source-into-a-bronze-contract). |
| `--provider` | Infrastructure provider. Default: `local` (DuckDB, no cloud). With `--quickstart`, `gcp` or `snowflake` selects a provider starter. |
| `--domain`, `--owner-team`, `--owner-email` | Values written into the contract by `--blueprint` and `--discover`. |
| `--data-product-type` | `SDP`, `ADP` or `CDP` (or `Bronze`, `Silver`, `Gold`) for the first product. Carried into the init-to-forge handoff of the AI-assisted path. `--blank` writes Bronze/SDP regardless. |
| `--workspace-lock SDP\|ADP\|CDP` | Lock the workspace to one product type. Recorded as `workspace.data_product_type_lock` in `fluid.workspace.yaml`; later `fluid forge` runs default to it and reject a conflicting `--data-product-type`. |
| `--show-work` | *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* Removed. Stream the agent's reasoning and tool calls during the init-to-forge handoff. Also saved under `.fluid/agents/<run-id>/`. |
| `--agent NAME` | *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* Removed. Scaffold a custom domain agent spec in `.fluid/agents/`. See [Custom domain agents](./agents.md#custom-domain-agents). |
| `--yes`, `-y` | Skip confirmation prompts. |
| `--dry-run` | Preview what would be created. *(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* It writes nothing, whatever the mode. |
| `--force` | *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* With `--discover` only: overwrite a contract file that holds something else. Refused with the other modes, which start a new project. |
| `--dir`, `-C` | Directory to initialize, or, with `--discover`, where the contracts are written. |
| `--quiet`, `-q` | Suppress the next-steps panel. |

## Which `fluidVersion` each path writes

Each contract declares its own `fluidVersion`, and `fluid validate` checks it against that version's schema, so an older version keeps validating. 0.7.6 is the latest stable version; 0.7.7 is a preview you opt into by hand.

| Path | `fluidVersion` |
| --- | --- |
| `--quickstart`, `--template` with a directory template such as `customer-360` | `0.7.5` |
| `--quickstart --provider gcp\|snowflake`, `--blueprint` (`fluid.starter`, `fluid.analytics-daily`) | `0.7.4` |
| `--blank`, `--template` with a code template (`analytics`, `etl_pipeline`, `ml_pipeline`, `starter`, `streaming`), `--discover` | `0.7.6` |

A blueprint writes the version its own file declares. The GCP starter's placeholder project and missing region are described on the [GCP provider](../providers/gcp.md) page. [`fluid product-new`](./product-new.md) and [`fluid import`](./import.md) also write `0.7.6`; `fluid import schema-registry`, and a dbt import that carries relationships or a validity window, write `0.7.7`. To move an older contract up, change the `fluidVersion` line and run [`fluid validate`](./validate.md); [Contracts do not need a new `fluidVersion`](../upgrading.md#contracts-do-not-need-a-new-fluidversion) says what moving to `0.7.6` changes for overlays. The fields each version adds are listed in the [contract concept page](../concepts/contract.md).

## Templates

`--template` accepts two families of names. Both write a project; they differ in how they are stored, which is why `--list-templates` shows only one of them.

**Directory templates** are folders of contract, README and sample data. They write `fluidVersion: 0.7.5`. `--list-templates` does not show them.

| Template | What it demonstrates |
| --- | --- |
| `hello-world` | A minimal Hello World contract. |
| `csv-basics` | Transforming a raw customer CSV into a validated product. |
| `multi-source` | Joining customers and orders into revenue metrics. |
| `external-sql-files` | Keeping SQL in separate files. |
| `data-quality-validation` | Quality checks on a product catalog. |
| `testing-your-contract` | An orders contract with quality tests. |
| `contract-documentation` | A contract with inline documentation. |
| `environment-configuration` | An environment-aware pipeline. |
| `incremental-processing` | Watermark-based incremental updates. |
| `multiple-outputs` | Bronze, Silver and Gold outputs from one contract. |
| `pipeline-orchestration` | Parallel stages and dependencies. |
| `first-dag` | A sales analytics pipeline with a generated Airflow DAG. |
| `customer-360` | RFM analysis, lifetime value and churn. This is the `--quickstart` template. |

**Code templates** are what `fluid init --list-templates` prints, and what [`fluid forge --template`](./forge.md) uses. They write `fluidVersion: 0.7.3`.

| Template | Description |
| --- | --- |
| `analytics` | Business intelligence and reporting products with SQL transforms. |
| `etl_pipeline` | Extract, transform, load workflows with error handling. |
| `ml_pipeline` | Machine learning workflows with feature engineering. |
| `starter` | A minimal template for a quick setup. |
| `streaming` | Real-time processing with an event-driven design. |

*(since 0.56.0, [forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522))* `etl_pipeline` and `ml_pipeline` declare a Python build whose script is `src/main.py`, which you write. Until the script is there, `--mode amend-and-build` exits `1` and names the path. In a project made from either template before, the build is `language: python` beside SQL text, and an apply that would run it now exits `1`: change it to `pattern: hybrid-reference`, `repository: ./src` and `properties: {model: main}`, and write `src/main.py`. If the text in `properties.sql` is SQL, remove `properties.language` instead.

An unknown name fails and lists the names the code templates know. The `--template ml-features` example in `fluid init --help` is such a name: as of 0.18.1 it fails with `Available templates: ...`.

## Run what you scaffolded

Scaffolds differ in what `fluid apply` produces locally. These were measured on 0.54.0:

- `fluid.starter` (`--blueprint`): one embedded-SQL build with a local CSV output. `fluid apply contract.fluid.yaml --yes` writes a CSV under `runtime/out/` with a row of data.
- `customer-360` (`--quickstart`): `fluid apply contract.fluid.yaml --yes` runs the SQL and writes two Parquet files, of 10 and 3 rows.

## `--discover` — introspect a source into a Bronze contract

Instead of writing the acquisition block by hand, point `fluid init` at a source URI. It emits one Bronze (SDP) contract per discovered stream:

```bash
fluid init shop --discover file:///data/csvs --dir found
```

```text
🔍 Discovering streams at file:///data/csvs…
  ✓ contract.orders.fluid.yaml  (2 cols)
  ✓ contract.payments.fluid.yaml  (2 cols)

✓ Emitted 2 contract(s). Next: `fluid validate <file>`.
```

```text
found/
├── contract.orders.fluid.yaml
└── contract.payments.fluid.yaml
```

What it does:

- Writes the contracts to the current directory, or to `--dir`. It does not create a `NAME/` directory.
- Names each file `contract.<stream>.fluid.yaml` and each product `bronze.<NAME>.<stream>` (`bronze.shop.orders` above). Without `NAME`, the name is derived from the URI path, which gives long ids for deep paths.
- *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* When a contract file already exists and holds something else, the command stops, exits `1` and writes nothing. `--force` overwrites it, and `--dir` names another folder. A file that already holds the same content stops nothing and is marked `[unchanged]`.
- *(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* When two table names give the same file name, the second gets a number. A table or column whose name holds a `{{ ... }}` placeholder is left out and named.
- Sets `metadata.layer: Bronze` and `metadata.productType: SDP` (both vocabularies; see [Product Types](/forge_docs/data-products/product-type.html)).
- Picks `engine: duckdb` for embedded ingestion, with no Airbyte cluster.
- Writes `fluidVersion: 0.7.6`. The file validates; bump it by hand if you need a later version's fields.
- Takes `--domain`, `--owner-team` and `--owner-email` for the contract's `domain` and `metadata.owner`. Without them it writes `data` and `data-platform`, and on 0.31.0 ([forge-cli #928](https://github.com/Agenticstiger/forge-cli/pull/928)) leaves the email out. Releases up to 0.30.1 write `data-platform@example.com` instead, which `fluid validate --strict` refuses: replace it with the team's real address or delete it.

The CLI registers discoverers for the file schemes `file`, `http`, `https`, `s3`, `gs` and `gcs`, and for the database schemes `postgres`, `postgresql`, `mysql`, `mariadb` and `sqlite`. *(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* `sqlite` works, with the file opened read-only and never created, and a table whose name is no plain identifier is left out and named, because `fluid apply` cannot read it. Postgres and MySQL discovery connect again; before, it stopped with `Unknown secret storage found: 'local_file'`. Any other scheme fails with `unsupported source scheme`. A discovered source is read again by the build that `apply` runs, and that build runs inside the [DuckDB sandbox](../advanced/duckdb-sandbox.md), which does not read `http(s)://` or `gs://` URLs from contract SQL. This page did not run an apply against a discovered `https://`, `gs://` or `gcs://` source.

::: warning A password in the URI is not written into the contract
For `postgres://` and `mysql://` URIs, the contract holds no password. A URI with a password becomes a `secretRef` that names the variable the database's own client reads, `env://PGPASSWORD` for Postgres and `env://MYSQL_PWD` for MySQL, and the command says so. Export that variable before `fluid apply`:

```yaml
connection:
  host: db.example.com
  port: 5432
  database: shop
  user: ingest
  secretRef: env://PGPASSWORD
```

The command masks the password where it prints the URI. A URI typed on the command line still lands in your shell history, and in the process list (`ps`) while the command runs. To keep the password out of both, leave it out of the URI. This page did not test discovery against a live server.

The build resolves the `secretRef` when it runs. *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* `db.example.com` is a remote host, so `fluid validate` refuses this block on the default policy until the operator sets `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST=PGPASSWORD@db.example.com`; see [the allowlist](./secrets.md#fluid-acquisition-secret-ref-allowlist). Importers behave differently: [`fluid import`](./import.md) writes `{{ env.<NAME> }}` placeholders for the secrets of the tools that carry them.
:::

### Run a discovered contract

A default `fluid apply` does not run the acquisition build: it writes nothing and exits 0. Data lands with `--mode amend-and-build`:

```bash
fluid apply contract.orders.fluid.yaml --mode amend-and-build --yes
```

In a directory holding one CSV (`orders.csv` with `id,name` and two rows), the run wrote `out/orders.parquet` with those two rows. Two limits apply as of 0.29.0:

- **The source must sit inside the contract's directory tree.** Contract SQL is limited to the contract directory, its workspace, `./runtime` and the locations the contract declares inside those. Discovering `file:///data/csvs` into `--dir found` and applying from `found/` failed with `file system operations are disabled by configuration`, because `csvs/` is outside `found/`. Run `fluid init --discover` from the directory that holds the data, or see the [DuckDB sandbox](../advanced/duckdb-sandbox.md) for how to widen the roots.
- **The build reads the whole directory.** *(seen on 0.18.1; not re-checked on 0.29.0)* Each emitted contract points `source.connection.uri` at the directory, so a directory whose CSVs have different columns fails the build with `Schema mismatch between globbed files`. Discover from a directory of files that share one schema, or edit `source.connection.uri` to a single file.

See [Source-Aligned Acquisition](/forge_docs/advanced/source-aligned-acquisition.html) for the full framework, or [the Postgres → DuckDB walkthrough](/forge_docs/walkthrough/source-aligned-postgres-duckdb.html) for an end-to-end example.

## Known issues (as of 0.29.0)

- `--provider azure` is rejected with `Unknown provider 'azure'`, and the run exits 2. The built-in providers in 0.29.0 are `aws`, `databricks`, `gcp`, `local` and `snowflake`; `redshift` and `datamesh_manager` are retired and name their replacement when you pass them.
- Any `--provider gcp` run logs `Provider 'gcp' requires --project to be specified` unless the global `--project` is set. The scaffold is still written.
- *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `fluid init --agent` is removed. In 0.29.0, `fluid init --agent NAME` still looks for `custom.yaml.template` in the package, and the package-data globs ship only the `*.yaml` files of `cli/agent_specs`, so the template is likely missing from the installed wheel (read from source; the wheel was not run). The workaround is in [Custom domain agents](./agents.md#custom-domain-agents).

## Notes

- The promoted newcomer path is `fluid init ... --quickstart`, then `validate`, `plan` and `apply`.
- For AI-assisted scaffolding, use [`fluid forge`](./forge.md).
- To see a local project without creating your own first, use [`fluid demo`](./demo.md).
