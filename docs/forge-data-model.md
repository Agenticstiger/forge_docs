# Forge Data Model

`fluid forge data-model` forges a reviewable data-model contract from a business intent file, raw DDL, or a configured metadata source. It writes a Fluid contract plus a logical model sidecar that downstream generation commands consume.

## When to use it

Use `fluid forge data-model` when you want the CLI to create the semantic data-model layer before you generate dbt or other transformation artifacts.

For the full set of user journeys, including AI provider setup, strict hosted-provider smoke tests, Ollama, discovery, memory, DDL, source catalogs, dbt, and scheduling, see [AI Forge And Data-Model Journeys](./walkthrough/ai-forge-data-model.md).

| Input | Command | Best for |
| --- | --- | --- |
| YAML/JSON intent | `fluid forge data-model from-intent` | A business-first description of the data product you want |
| SQL DDL | `fluid forge data-model from-ddl` | Reverse-engineering existing warehouse tables |
| Catalog metadata | `fluid forge data-model from-source` | Forging from Snowflake, Unity, BigQuery, Dataplex, Glue, DataHub, or DMM metadata |

::: tip Don't know where to start? Just run it bare.
Typing `fluid forge data-model` with no subcommand renders an interactive
panel listing every input shape with a one-line description and a
quick-start example. The guide is cwd-aware: if it sees `intent.yaml` it
recommends `from-intent`, if it sees `*.sql` files it recommends
`from-ddl`, and if you have a metadata source configured in
`~/.fluid/sources.yaml` it recommends `from-source`. The same pattern is
also wired into `fluid memory`, `fluid auth`, `fluid mcp`, `fluid policy`,
and `fluid config`. *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `fluid memory` is removed.
:::

## From an intent file

An intent file is a YAML or JSON description of the data product you want. The minimum useful shape is:

```yaml
data_product:
  name: customer_orders
  domain: retail
grain:
  entity: order_line
  time_dimension: order_date
dimensions:
  entities: [customer, product, store]
metrics:
  - name: total_revenue
    description: Sum of order line revenue
```

Forge the model:

```bash
fluid forge data-model from-intent intent.yaml \
  --technique dimensional \
  --output customer_orders.fluid.yaml
```

Required minimum:

- `data_product.name`
- `data_product.domain`
- At least one `grain`, `dimensions.entities`, `metrics`, or `data_sources` entry

Useful optional fields:

- `business_context`
- `grain`
- `dimensions`
- `metrics`
- `data_sources`
- `business_rules`
- `modeling.technique`

## Discover the format

The CLI now teaches the intent format directly:

```bash
fluid forge data-model from-intent --example
fluid forge data-model from-intent --example retail
fluid forge data-model from-intent --example telco
fluid forge data-model from-intent --example finance
fluid forge data-model from-intent --schema
fluid forge data-model from-intent --validate intent.yaml
```

`--example` prints parseable YAML to stdout. `--schema` prints the `BusinessIntent` JSON Schema for editors and automation. `--validate` checks the input file only and does not write contract artifacts.

Bundled examples live in the CLI repo under `examples/intents/`:

- `customer_orders.intent.yaml`
- `telco_service.intent.yaml`
- `finance_risk.intent.yaml`

## Field mapping

| Intent field | Forged model meaning |
| --- | --- |
| `data_product` | Contract identity, domain, owner, and description |
| `grain` | Fact grain for dimensional models or the central entity for Data Vault 2.0 |
| `dimensions.entities` | Dimensions in a star model or hubs in Data Vault 2.0 |
| `metrics` | Semantic measures and metrics |
| `data_sources` | Source hints used in model docs and transformation generation |
| `business_rules` | Assumptions and logic notes preserved for reviewers |
| `modeling.technique` | Default modeling technique unless the CLI `--technique` flag overrides it |

## Output artifacts

A successful forge writes:

```text
customer_orders.fluid.yaml
customer_orders.fluid.yaml.model.json
customer_orders.fluid.yaml.model.md
customer_orders.fluid.yaml.semantics.osi.yaml
```

| Artifact | Purpose |
| --- | --- |
| `.fluid.yaml` | Fluid contract with OSI semantic metadata |
| `.model.json` | Canonical logical model sidecar used by downstream generators |
| `.model.md` | Human review document with Mermaid diagram, inventory, grain, metrics, dimensions, source hints, and assumptions |
| `.semantics.osi.yaml` | Standalone OSI semantic sidecar for BI and semantic tooling |

The Markdown model document is on by default. Suppress only that human-readable document with:

```bash
fluid forge data-model from-intent intent.yaml \
  -o customer_orders.fluid.yaml \
  --no-emit-model-doc
```

The `.model.json` machine sidecar is still written.

*(since 0.56.0, [forge-cli #1551](https://github.com/Agenticstiger/forge-cli/pull/1551))* The contract's `labels.provenance` and `labels.agenticStageManifest` say it in a few words, such as `12 claims, 3 of low confidence`, so that they fit a tag on Snowflake and Databricks. They are no longer JSON. The full record is in the `.model.json` file under `source_summary.forge_record`: `provenance`, `stages`, `fallbacks` and `repairs`. The MCP tool `read_logical_model` leaves it out.

### Running a forge again

*(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* `from-intent`, `from-ddl` and `from-source` no longer write over a contract, or a file beside it, that holds something else. They stop, exit `1`, name the files and write nothing. `--force` overwrites them. Without a model or a metadata catalog, files that already hold what the command would write stop nothing and are reported `Unchanged`. With one (`--llm-provider`, `--llm-model`, `--llm-endpoint`, `--require-llm` or a catalog source), any existing contract or file beside it stops the run, also an identical one.

The examples on this page reuse `-o customer_orders.fluid.yaml`. To try more than one, give each its own `--output` name, or add `--force`. After you edit the `.model.json` and make the contract from it again into the same file, add `--force`. With a model or a metadata catalog, the command stops before it asks when the contract or a file beside it is there. A file in the way in the folder of `--emit-ddl-dir` or `--emit-dimensional-variants` is found only after the answer. A directory as `--output` is refused before anything is written, and so is a symbolic link where the command writes, with `--force` too.

*(since 0.56.0, [forge-cli #1564](https://github.com/Agenticstiger/forge-cli/pull/1564))* `from-ddl`, `from-intent` and `from-source` with a catalog stop with `output_path_leads_outside` before they start when `.fluid` or `.fluid/agents` is a link to a folder outside the project. Remove the link and move the runs into the project's own `.fluid/agents`, point the link at a folder inside the project, or set `FLUID_WORKSPACE_ROOT` to the folder whose `.fluid` should hold them.

## From DDL

```bash
fluid forge data-model from-ddl \
  --ddl legacy/orders.sql legacy/customers.sql \
  --source-type snowflake \
  --technique data-vault-2 \
  --output customer_orders.fluid.yaml
```

For live Snowflake schemas, first dump the DDL:

```bash
fluid forge data-model dump-ddl \
  --database BIZ_LAB \
  --schema SEEDED \
  -o /tmp/biz_lab.sql
```

Then feed the dump to `from-ddl`. Snowflake `GET_DDL` output such as `create or replace TABLE` is parsed by the current DDL path.

*(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* `from-ddl` and `from-source` leave out a table or column whose name holds a `{{ ... }}` placeholder, and name it. A logical model of your own (`--technique custom`) is used as it is.

## From a metadata source

```bash
fluid ai setup --source snowflake --name snowflake-prod

fluid forge data-model from-source \
  --source snowflake \
  --credential-id snowflake-prod \
  --database BIZ_LAB \
  --schema SEEDED \
  --technique data-vault-2 \
  -o biz_lab.fluid.yaml
```

See [Source catalogs](./cli/catalogs/README.md) for the full Snowflake, Unity, BigQuery, Dataplex, Glue, DataHub, and Data Mesh Manager setup.

What changes in 0.56.0:

- *(since 0.56.0, [forge-cli #1590](https://github.com/Agenticstiger/forge-cli/pull/1590))* The foreign keys a catalog declares are used first, also on a column of another name and with all their columns. Only the other columns are still guessed, and the run names those. A column keeps its catalog classification as the label `catalogClassification`, which describes the column and restricts nothing. A contract forged again from BigQuery or Snowflake can have other relationships and primary key columns. To keep a relationship that was guessed before, write it under `semantics.relationships` of the expose.
- *(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* A domain, upstream tables or several freshness targets no longer stop the run. The domain is the contract's `domain`; the upstream tables and freshness targets are the labels `catalogLineageUpstream` and `freshnessSlaSet`.
- *(since 0.56.0, [forge-cli #1542](https://github.com/Agenticstiger/forge-cli/pull/1542))* `--source dataplex` starts. When the catalog lists no columns for a table, the command stops and names the table; name the other tables with `--tables`, or add the schema in the catalog. Before, it wrote a model without columns.
- *(since 0.56.0, [forge-cli #1607](https://github.com/Agenticstiger/forge-cli/pull/1607))* With `data_vault_2` or `dimensional`, each expose names a table of its own (`hub_...`, `lnk_...`, `sat_...`, or the model's name), which gets another name when the source holds a table of that name already, and the forge says which. The source's database, schema or dataset is marked `shared` under `packaging`, so `fluid apply` looks it up and never creates or changes it; on Databricks, the tables go into a schema of the product's own. For BigQuery the contract names the project and the dataset. A contract you already have does not change.
- *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* `from-source --dry-run` writes nothing, also when the source is a database.

If you forged such a model before 0.56.0 and the source's schema or dataset held a table of one of those names, do not run dbt in the generated project: forge the model again and generate the project into an empty folder. See the [upgrade notes](./upgrading.md).

## Generate dbt after forging

::: warning Write the SQL of a model before you run dbt
With forge-cli 0.55.0 and earlier, some generated dbt models are placeholders, and a run can replace a table that exists. Read [the warning under `fluid generate transformation`](./cli/generate.md#fluid-generate-transformation) first.
:::

The transformation generator auto-loads the logical sidecar referenced by `labels.modelSidecar` and writes deterministic dbt SQL from the forged model:

```bash
fluid generate transformation customer_orders.fluid.yaml \
  -o ./dbt_customer_orders \
  --dbt-validate
```

*(since 0.56.0, [forge-cli #1599](https://github.com/Agenticstiger/forge-cli/pull/1599))* In a project generated with 0.56.0, a model that has no SQL yet no longer replaces a table that exists. Its placeholder stops with one sentence when its table holds a row or is no table. A project generated by an earlier version does not have this check: generate it again into an empty folder, or write the SQL, before you run dbt. After a `flat` forge from a warehouse, do not run the project at all. `fluid generate transformation` also refuses a model that would build the table it was forged from, as for a `flat` contract of `from-source`: give the exposes a schema of the product's own in `binding.location`.

For dbt output, the generator fails clearly if it produces zero `models/**/*.sql` files. A normal dbt project includes `dbt_project.yml`, `profiles.yml`, `models/sources.yml` when applicable, and non-empty SQL model files under `models/`.

`fluid generate speed-transformation` and `fluid generate dbt` remain aliases, but docs lead with `fluid generate transformation`.

*(since 0.56.0)* `--emit-ddl-dir` writes a name that is not plain in double quotes, such as a column `plant name`. Snowflake, Postgres, Redshift and DuckDB read it; for BigQuery and Databricks change the quotes to backticks. A table is left out when one of its names cannot be quoted, when a data type is more than a type (such as `INT DEFAULT 0`), or when the model already has a table of that name. The command names each at the end, writes everything else and exits 1.

## AI provider runs

A run that calls a provider with an API key needs the `litellm` extra: `pip install 'data-product-forge[litellm]'`. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* Without it the command prints that line and exits 1 before it does any work. `--llm-provider claude-code`, `codex`, `cursor` and `kiro` use that agent's own login instead.

Provider keys are never part of the intent file or contract. Export one provider key for the shell session or run `fluid ai setup`:

```bash
export GOOGLE_API_KEY="<your-gemini-key>"

fluid forge data-model from-intent intent.yaml \
  -o customer_orders.gemini.fluid.yaml \
  --llm-provider gemini \
  --tiered \
  --require-llm
```

Use `--require-llm` when you need to prove a hosted provider actually ran. For CI and repeatable production pipelines, commit the forged artifacts and use deterministic `validate`, `generate`, `plan`, and `apply` steps rather than live LLM calls.

## Deterministic and strict modes

```bash
fluid forge data-model from-intent intent.yaml \
  -o customer_orders.fluid.yaml \
  --deterministic
```

`--deterministic` disables cache and tiering for byte-stable replay. For provider validation, use `--require-llm`; it fails loudly if the configured LLM cannot run instead of falling back to heuristics.

```bash
fluid forge data-model from-intent intent.yaml \
  -o customer_orders.fluid.yaml \
  --llm-provider ollama \
  --llm-model gemma4:latest \
  --require-llm
```

## Shape the output

```bash
fluid forge data-model from-intent intent.yaml \
  --technique dimensional \
  -o customer_orders.fluid.yaml \
  --emit-ddl-dir ddl \
  --emit-dimensional-variants variants \
  --osi-sidecar-format json
```

With a dimensional model this also writes the DDL files under `ddl/` and four alternative shapes of the model under `variants/`:

```text
variants/customer_orders.flat.model.json
variants/customer_orders.galaxy.model.json
variants/customer_orders.snowflake.model.json
variants/customer_orders.star.model.json
```

As of 0.18.1, `--emit-dimensional-variants` on a Data Vault 2.0 model creates the directory, prints `Wrote dimensional variants`, and writes no file.

## Flag reference

`from-intent`, `from-ddl` and `from-source` share these flags; `from-ddl` and `from-source` require `--output`.

| Flag | Default | What it does |
| --- | --- | --- |
| `--modeling-technique`, `--technique` | the intent's `modeling.technique`, else the modeler picks (the example intent above gets `data_vault_2` on 0.18.1) | `dimensional`, `data_vault_2`, `flat` (source-aligned, 1:1) or `custom`. Aliases such as `data-vault-2` and `kimball` are accepted |
| `--logical-model <path>` | — | With `--technique custom`, a `.model.json` used verbatim. `custom` without it is refused |
| `--transformation-engine`, `--engine` | `dbt` | `dbt`, `sql`, `python`, `spark` or `custom`, stamped into the emitted contract's build |
| `--output`, `-o` | — | Contract path; the sidecars are written next to it |
| `--dry-run` | off | Preview without writing files |
| `--review` | off | Open the logical sidecar in `$EDITOR` before the contract is finalised |
| `--emit-ddl-dir <dir>` | — | Write DDL files for the logical model |
| `--emit-dimensional-variants <dir>` | — | Write star, snowflake, galaxy and flat sidecars of a dimensional model |
| `--emit-model-doc` / `--no-emit-model-doc` | on | The Mermaid and Markdown model document |
| `--osi-sidecar-format` | `yaml` | `json` writes the shape dbt Core 1.12+ reads natively from its OSI directory |
| `--industry <id>` | — | Lint the model against an industry pack's canonical skeleton (for example `telecommunications`, `retail`, `healthcare`, `finance`) and report coverage |
| `--allow-semantic-warnings` | off | Write the artifacts even when industry coverage still has warnings |
| `--deterministic` | off | Cache and tiering off, audit metadata on |
| `--require-llm` | off | Fail when the configured LLM cannot run, instead of falling back to heuristics |
| `--llm-provider`, `--llm-model`, `--llm-endpoint` | configured provider | Override the provider, model and endpoint for the staged modeler |
| `--llm-routing-model`, `--llm-routing-endpoint` | — | A faster model for clarification and self-evaluation |
| `--llm-timeout-seconds` | `120` | HTTP timeout for each staged LLM call |
| `--tiered`, `--no-cache` | off | Per-stage model tiers; disable the staged LLM cache |

`from-ddl` also takes `--ddl <file>...` and `--source-type` (`snowflake`, `bigquery`, `postgres`, `postgresql`, `oracle`, `mysql`). `from-source` also takes `--source`, `--uri`, `--credential-id`, `--database`, `--schema`, `--catalog`, `--tables`, `--name` and `--allow-metadata-service`. `--emit-osi-sidecar` writes the OSI interchange document next to the contract. The same table is in [`fluid forge`](./cli/forge.md#data-model-flags).

Run `fluid forge data-model from-intent -h` for the full list on your version.

## Review and iteration

Use `--review` to open the logical sidecar in `$EDITOR` before the contract is finalized:

```bash
fluid forge data-model from-intent intent.yaml \
  -o customer_orders.fluid.yaml \
  --review
```

Compare sidecars after edits:

```bash
fluid forge data-model diff old.model.json new.model.json
```

Validate a forged contract or sidecar:

```bash
fluid forge data-model validate customer_orders.fluid.yaml
```

For agent-driven edits, use the MCP server. It exposes `read_logical_model`, `update_entity`, `add_relationship`, and `regenerate_physical` with path and namespace policy controls.
