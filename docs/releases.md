---
title: Releases
description: Every forge-cli release, newest first, with what changed and where the details and upgrade steps are.
---

# Releases

These docs are verified against CLI `0.45.0`. Moving to a newer CLI? See [Upgrading](./upgrading.md).
Each version links to its upgrade steps, its release notes, or the forge-cli CHANGELOG.

For what `fluid version`, `fluidVersion` and the schema versions mean, see [Understand the version numbers](./getting-started/README.md#understand-the-version-numbers).

| Version | Date | What changed |
| --- | --- | --- |
| [`0.45.0`](./upgrading.md#changes-in-0-45-0) | 2026-12-07 | A private release splits `--rho` by the class weights of a profile request of format 1-4-0 (`--class-weights` and `--ignore-request-weights` are the owner's), and the release record gains a `weights` block. `fluid profile` writes profile format 1-6-0 where a history holds zeros the contract states, publishes more of a history, counts a foreign key per published key of a public table, and a private release states what its noise covers. A contract can state the owner's privacy rules in a `privacy` block (schema 0.7.7 preview), which `fluid profile` and the new `fluid privacy-audit` enforce. Every billable resource carries `fluid_product_id`, `fluid_product_hash`, `fluid_env` and `fluid_domain`, and `plan.json` and `MANIFEST.json` carry an `attribution` block. Breaking: `fluid apply` refuses an `--env` that differs from the plan's (`apply_env_differs_from_plan`), a plan binds a dbt build's project, `fluid plan` exits 1 for a contract the OpenTofu emitter refuses, a dbt build for a Databricks expose needs `execution.runtime.platform`, a project `.env` no longer steers dbt's profile, and the digest of a contract that holds a decimal changes. `fluid plan --tofu` writes state to drop a trashed Databricks alert. `fluid diff` reads a Databricks expose's live table. The `[profile]` extra needs flux-stats 0.15. |
| [`0.44.0`](./upgrading.md#changes-in-0-44-0) | 2026-12-02 | `fluid profile` writes a release under differential privacy by default (the output-checked profile needs `--allow-non-dp-release`) and refuses a `--rho` above 1. A Databricks product's owner is emailed when Databricks judges a table unhealthy, when a dbt job fails and, with `fluid test --results-alert`, when a run has failed checks, and `fluid doctor --live` checks the Databricks identity. Breaking for Databricks: `{{ env.* }}` in a job build's `vars`, job settings the job would not honour, an `onBreach` entry that does not email the owner, and unusable credential input or project `.env` names are refused. `fluid generate transformation` generates every `dbt-<adapter>` engine, dbt-glue refuses contract text it cannot send, a PostgreSQL value holding a backslash is written as an `E'...'` string, and a Spark or Databricks value holding `${` is split across two literals. Known issue: an owner alert moved to the workspace trash blocks `fluid apply` until it is deleted permanently, see [the upgrade notes](./upgrading.md#known-issue). Fixed in 0.45.0: `fluid apply` and `fluid plan --tofu` drop such an alert from the state, so it is created again. |
| [`0.43.1`](./upgrading.md#changes-in-0-43-1) | 2026-11-28 | A security fix in `fluid profile` ([GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh)): a history publishes a tracked column only when every count of its version table passes the output check, a column that an `endMarker` or `currentFlag` names is always withheld, and `reasons` is published only when every tracked column is. Regenerate exact profiles of tables with a validity window with 0.43.1 before sharing them outside your organization. |
| [`0.43.0`](./upgrading.md#changes-in-0-43-0) | 2026-11-27 | `fluid profile` reads profile request format 1-3-0 and writes profile format 1-5-0 where it needs it: a private release can write a followed table's history, each asked column's null counts and the rate of a consumer query, all with noise, and an exact profile forms the history a request asks for. A history follows a whole-number foreign key into a table published whole, and a key into a table of fewer than three keys is no longer followed. For a followed key the relationship's children per parent are now withheld, decided by the contract. Regenerate a 0.42.0 profile that writes `references` and tracks a foreign key over a small table before sharing it further. The `[profile]` extra needs flux-stats 0.13. |
| [`0.42.0`](./upgrading.md#changes-in-0-42-0) | 2026-11-27 | `fluid ship` can publish a sealed release to S3 write-once, write it as one reproducible archive with `--release-archive`, seal external files and say where each goes, and a release now names its commit and the digest of its code; `fluid runs` gains `verify-release`, `receipt record`, `receipt check` (a release goes on only after an earlier environment's verify receipt) and `deploy` into existing buckets; `fluid bundle --sign` writes one Sigstore bundle and works with cosign 3, and keyless verification names its signer; `fluid profile` rounds date extremes, answers a request's consumer queries, publishes a small public table whole and withholds a history a cell at a time; the MCP `query` tool reads an as-of relationship; and the release path is hardened. Breaking: `fluid verify --release` refuses another environment or contract, `fluid schedule-sync` refuses a `--verify-*` flag without `--verify-signature`, `.sig` and `.pem` files are no longer read, keyless verification no longer defaults to `.*`, and the `aws` extra needs botocore 1.40.61 or later. |
| [`0.41.0`](./upgrading.md#changes-in-0-41-0) | 2026-11-25 | The MCP output port enforces `policy.authz.rowFilters` and holds `query_sql` and `sample` to the declared columns for every caller, `fluid profile` publishes time and structure statistics and the history of a versioned table (format 1-3-0), rules can read a versioned table through a relationship, and an unset `{{ env.NAME }}` or a duplicate key now stops a command. |
| [`0.40.1`](./upgrading.md#changes-in-0-40-1) | 2026-11-24 | The container image is published again after the release scan stopped 0.40.0's; the PyPI package is the same as 0.40.0 apart from five unused names removed. |
| [`0.40.0`](./upgrading.md#changes-in-0-40-0) | 2026-11-24 | `fluid profile` answers rank correlations and clique statistics of a profile request, releases them under differential privacy, and can make a privacy unit follow its child rows; the `[profile]` extra needs flux-stats 0.11. |
| [`0.39.0`](./upgrading.md#changes-in-0-39-0) | 2026-11-23 | Iceberg maintenance for a table forge does not write, with the plan binding each maintenance action, `fluid import --check` and `fluid generate ci --add import-drift`, profile facts checked together against differencing, and command plugins that may add new command names only. |
| [`0.38.0`](./upgrading.md#changes-in-0-38-0) | 2026-11-22 | Per-table Iceberg maintenance that forge runs beside the stream, Airflow alerts and writer pools in generated DAGs, `fluid profile` answers a FLUX profile request and can release a table under differential privacy, and a live Iceberg table in Glue is no longer updated in place. |
| [`0.37.0`](./upgrading.md#changes-in-0-37-0) | 2026-11-22 | A secret may only travel to a host the operator allowed, whichever way a connection names it, and `fluid import airflow` and `fluid import pyspark` read estates whose code builds its commands in loops. |
| [`0.36.0`](./upgrading.md#changes-in-0-36-0) | 2026-11-19 | `fluid profile` publishes default statistics without a bundle and profiles a whole data product in one call; FLUID SQL/1 adds `ADD_DAYS`, `ADD_MONTHS` and `ADD_YEARS`. |
| [`0.35.0`](./upgrading.md#changes-in-0-35-0) | 2026-11-19 | A plan made from a `fluid ship --release-dir` release applies when the contract has a dbt build, and the `[profile]` extra installs flux-stats 0.7. |
| [`0.34.0`](./upgrading.md#changes-in-0-34-0) | 2026-11-19 | A Spark stream that died starts again on its checkpoint, a keepalive DAG keeps it running, and an Iceberg table on Glue plans no change after an engine commits to it. |
| [`0.33.0`](./upgrading.md#changes-in-0-33-0) | 2026-11-19 | `fluid ship` keeps a stage journal, a Spark build can run on the machine that applies it, a Glue table is partitioned as its binding declares, and `fluid policy apply` grants a Lakekeeper table. |
| [`0.32.0`](./upgrading.md#changes-in-0-32-0) | 2026-11-18 | A 0.7.7 `enum` level may hold any character, generated job scripts keep contract values as data, and `fluid_build.testing` is a test kit for plugins. |
| [`0.31.0`](./upgrading.md#changes-in-0-31-0) | 2026-11-17 | Scheduled Spark builds run through `fluid apply`, schema 0.7.7 previews rules about valid data, and OpenTofu state encryption is opt-in. |
| [`0.30.1`](./upgrading.md#changes-in-0-30-1) | 2026-11-13 | `fluid validate --strict` no longer fails a dbt-built Databricks product. |
| [`0.30.0`](./upgrading.md#changes-in-0-30-0) | 2026-11-13 | Databricks Genie spaces for a data product or an estate, Unity Catalog keys, and quality monitoring. |
| [`0.29.0`](./upgrading.md#changes-in-0-29-0) | 2026-11-12 | Agent Skills for coding agents, plus an eval harness for them. |
| [`0.28.0`](./upgrading.md#changes-in-0-28-0) | 2026-11-06 | A Databricks product looks native in Unity Catalog. litellm, mcp and openlineage leave the base install. |
| [`0.27.0`](./upgrading.md#changes-in-0-27-0) | 2026-11-04 | Managed Flink to Iceberg as a 0.7.7 preview, with nested columns and one host rule. |
| [`0.26.0`](./upgrading.md#changes-in-0-25-0-and-0-26-0) | 2026-11-01 | Databricks (Unity Catalog) applies through OpenTofu; dbt builds run in the workspace. |
| [`0.25.0`](./upgrading.md#changes-in-0-25-0-and-0-26-0) | 2026-10-28 | A `$ref` can name any text file, and `fluid split --parts` chooses what moves out. |
| [`0.24.0`](./upgrading.md#changes-in-0-24-0) | 2026-10-27 | Exported ODPS lists each input contract, and ODCS `sql` quality rules become counting queries. |
| [`0.23.0`](./upgrading.md#changes-in-0-23-0) | 2026-10-27 | Exported ODCS and ODPS change shape (a Kafka `bigint` exports as `long`), and two DuckDB 2.x drift defects are fixed. |
| [`0.22.0`](./upgrading.md#changes-in-0-22-0) | 2026-10-22 | Runs on DuckDB 2.x as well as 1.5.x; `--strict` validation covers more. |
| [`0.21.0`](./upgrading.md#changes-in-0-21-0) | 2026-10-19 | Tighter YAML limits and an `engine: flink` preview (0.7.6). |
| [`0.20.0`](./upgrading.md#changes-in-0-20-0) | 2026-10-15 | Six security advisories fixed, each with its own upgrade notes. |
| [`0.19.0`](./upgrading.md#changes-in-0-19-0) | 2026-10-06 | A contract can say a principal reads a column masked, and which rows (schema 0.7.6). |
| [`0.18.2`](./RELEASE_NOTES_0.18.0.md#what-changed-in-0-18-2) | 2026-10-05 | `fluid diff` plans with a project named through an environment variable. |
| [`0.18.1`](./RELEASE_NOTES_0.18.0.md#what-changed-in-0-18-1) | 2026-10-05 | The drift gate reads a target whose binding names its project through an environment variable. |
| [`0.18.0`](./RELEASE_NOTES_0.18.0.md) | 2026-10-03 | A contract's `$ref` and SQL can no longer read outside its directory tree. |
| [`0.17.0`](./RELEASE_NOTES_0.17.0.md) | 2026-09-28 | One contract deploys to AWS and Google Cloud through `--env` overlays, governed the same on both. |
| [`0.16.7`](./RELEASE_NOTES_0.17.0.md) | 2026-09-28 | A Lake Formation grant that hides columns now applies on AWS, not only plans. |
| [`0.16.6`](./RELEASE_NOTES_0.17.0.md) | 2026-09-28 | A Lake Formation grant that hides columns now plans. |
| [`0.16.5`](./RELEASE_NOTES_0.17.0.md) | 2026-09-28 | AWS policies reach AWS, a chained product reads its `consumes[]`, and the drift gate reads OpenTofu state. |
| [`0.16.4`](./RELEASE_NOTES_0.17.0.md) | 2026-09-27 | A local data path named through an environment variable means the same file at every stage. |
| [`0.16.3`](./RELEASE_NOTES_0.17.0.md) | 2026-09-26 | The generated 11-stage pipeline runs as generated, and its gates check what they claim. |
| [`0.16.2`](./RELEASE_NOTES_0.16.0.md) | 2026-09-23 | Applying one contract to AWS and Google Cloud does what it says on both. |
| [`0.16.1`](./RELEASE_NOTES_0.16.0.md) | 2026-09-23 | The Docker image moves to Python 3.14. |
| [`0.16.0`](./RELEASE_NOTES_0.16.0.md) | 2026-09-23 | Generation can no longer write outside the output directory or inject code into Airflow DAGs. |
| [`0.15.3`](./RELEASE_NOTES_0.16.0.md) | 2026-09-15 | Error output stops linking to a documentation domain that belongs to someone else. |
| [`0.15.2`](./RELEASE_NOTES_0.16.0.md) | 2026-09-15 | Every typed error and catalogued event stops linking to a dead documentation domain. |
| [`0.15.1`](./RELEASE_NOTES_0.16.0.md) | 2026-09-15 | A front-door patch for fixes that landed on main after 0.15.0. |
| [`0.15.0`](./RELEASE_NOTES_0.15.0.md) | 2026-09-14 | Sovereignty enforcement: `sovereignty.enforcementMode` blocks, warns or informs as declared. |
| [`0.14.1`](./RELEASE_NOTES_0.15.0.md) | 2026-08-03 | The MCP output port works on both MCP SDK generations, and two authorisation bypasses close. |
| [`0.14.0`](./RELEASE_NOTES_0.14.0.md) | 2026-07-28 | Live-verification hardening: the dbt Iceberg loop reaches all three cloud warehouses. |
| [`0.13.1`](./RELEASE_NOTES_0.14.0.md) | 2026-07-26 | Two path-confinement security fixes and the dbt importer's product-boundary split. |
| [`0.13.0`](./RELEASE_NOTES_0.13.0.md) | 2026-07-18 | Verifiable autonomy and declarative packaging, with a wave of semantics fixes. |
| [`0.12.0`](./RELEASE_NOTES_0.12.0.md) | 2026-07-18 | dbt integration and schema 0.7.5 promoted to stable. |
| [`0.11.0`](./RELEASE_NOTES_0.11.0.md) | 2026-07-13 | The AI-ready and RAG surface: vector output port, semantic-drift guard, `ai_ready` agent. |
| [`0.10.2`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2026-06-27 | A polish and internal-quality release; no breaking changes. |
| [`0.10.1`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2026-06-27 | A bug-fix and security release on top of 0.10.0. |
| [`0.10.0`](./RELEASE_NOTES_0.10.0.md) | 2026-06-27 | Plugin governance: an operator trust boundary over plugins and a real plugin version gate. |
| [`0.9.0`](./RELEASE_NOTES_0.9.0.md) | 2026-06-25 | The streaming Kafka to Iceberg sink. |
| [`0.8.11`](./RELEASE_NOTES_0.8.11.md) | 2026-06-16 | Pluggable metadata sources and modeling techniques for `fluid forge data-model`. |
| [`0.8.10`](./RELEASE_NOTES_0.8.10.md) | 2026-06-08 | `fluid describe --self`, opt-in usage telemetry and diffs before refine writes. |
| [`0.8.9`](./RELEASE_NOTES_0.8.9.md) | 2026-06-01 | Keyless contract authoring through local AI coding agents. |
| [`0.8.8`](./RELEASE_NOTES_0.8.8.md) | 2026-05-31 | On-demand OpenTofu with `--ensure-opentofu`, and real catalog discovery in `fluid market`. |
| [`0.8.7`](./RELEASE_NOTES_0.8.7.md) | 2026-05-30 | Schema 0.7.4 made backward-compatible with 0.7.3, and stale version fallbacks fixed. |
| [`0.8.6`](./RELEASE_NOTES_0.8.6.md) | 2026-05-29 | The `fluid mcp` gateway enforces `agentPolicy` at runtime with JWT-bearer identity. |
| [`0.8.5`](./RELEASE_NOTES_0.8.5.md) | 2026-05-28 | Agentic uplift: LiteLLM fallback, a judge gate, a PII classifier and `fluid agents`. |
| [`0.8.4`](./RELEASE_NOTES_0.8.4.md) | 2026-05-26 | A fuller `fluid dmm` command surface and better lineage. |
| [`0.8.3`](./RELEASE_NOTES_0.8.3.md) | 2026-05-25 | ODCS and Bitol ODPS provider, unified catalog registry and the OpenTofu autogenerator. Also: [Catalog integration](./advanced/v1.5-release-notes.md). |
| [`0.8.3rc1`](./RELEASE_NOTES_0.8.3.md#what-was-already-in-v0-8-3rc1-graduates-to-stable-here) | 2026-05-12 | Pre-release of 0.8.3: plugin extension points and the acquisition-pattern engine. |
| [`0.8.2`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2026-05-10 | Beta of the acquisition-pattern engine runners and the EngineRuntime registry. |
| [`0.8.0`](./RELEASE_NOTES_0.8.0.md) | 2026-04-25 | `fluid compile` becomes `fluid bundle --format yaml`; policy commands move under `fluid policy`. |
| [`0.7.11`](./RELEASE_NOTES_0.7.11.md) | 2026-04-16 | Tooling release: a refactored release pipeline and packaging fixes. |
| [`0.7.9`](./RELEASE_NOTES_0.7.9.md) | 2026-04-06 | Smart first-run recovery in `fluid forge`, and a self-contained `fluid doctor`. |
| [`0.7.8`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2026-04-03 | A Windows timeout fix and a version-consistency fix. |
| [`0.7.7`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2026-04-01 | A modular Forge copilot with declarative domain agents and project memory. |
| [`0.7.6`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2026-03-31 | Data Mesh Manager payload conformance fixes and ODCS v3.1.0 support. |
| [`0.7.1`](./RELEASE_NOTES_0.7.1.md) | 2026-01-30 | Multi-provider Airflow, Dagster and Prefect generators. |
| [`0.5.7`](https://github.com/Agenticstiger/forge-cli/blob/main/CHANGELOG.md) | 2025-08-15 | The initial public release: `validate`, `plan`, `apply` and the BigQuery provider. |
