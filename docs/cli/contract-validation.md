# `fluid contract-validation`

Validate that exposed data products match their FLUID contract specifications by inspecting actual deployed resources.

## Syntax

```bash
fluid contract-validation CONTRACT [--env ENV] [--provider NAME] [--project ID] [...]
```

## Key options

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to `contract.fluid.(yaml|json)` (positional, required). |
| `--env` | Environment overlay (dev/test/prod). |
| `--provider` | Override the provider platform. See [Provider values](#provider-values). |
| `--project` | Override project/account ID. For `--provider gcp`, set it or `FLUID_PROJECT`; without one the command logs `requires --project` and carries on. |
| `--region` | Override region/location. |
| `--strict` | Treat warnings as errors. |
| `--no-data` | Skip data validation checks (structure only). |
| `--output-format {text,json}` | Output format for the validation report (default `text`). |
| `--output-file PATH` | Write the validation report to a file. |
| `--cache` / `--no-cache` | *(since 0.50.3, [forge-cli #1339](https://github.com/Agenticstiger/forge-cli/pull/1339))* `--cache` reuses a resource schema read in the last `--cache-ttl` seconds, and the report says which checks a cached schema answered. `--no-cache` reads every schema live. Reading live is the default, and `--no-cache` is still accepted. Through 0.50.2 the cache was on by default. |
| `--cache-ttl SECONDS` | With `--cache`, how old a cached schema may be, in seconds (default: 3600). |
| `--cache-clear` | Clear the validation cache before running. It empties the cache whether or not the run uses it. |
| `--cache-stats` | Show cache statistics and exit. |
| `--track-history` | Track validation history for drift detection (default: enabled). |
| `--check-drift` | Check for validation drift compared to historical results. |

## Examples

```bash
fluid contract-validation contract.fluid.yaml
fluid contract-validation contract.fluid.yaml --env prod --strict
fluid contract-validation contract.fluid.yaml --provider gcp --project my-project
fluid contract-validation contract.fluid.yaml --output-format json --output-file report.json
```

## Notes

- *(since 0.59.0)* When what a `{{ env.NAME }}` holds does not fit the schema, or is no known platform, layer or column type, the message quotes `{{ env.NAME }}` and not the value, as in [`fluid test`](./test.md).
- Connects to the live resource for the contract's provider (BigQuery, Snowflake, AWS, or local DuckDB) and verifies schema, bindings, quality specs, and metadata.
- Returns exit code `1` if any errors are found, or if `--strict` is set and any warnings are present. *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* With `--env`, an overlay patch that lands on another entry is such a warning (category `overlay`); see [`fluid validate`](./validate.md#env-and-environment-overlays). *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* So is an `--env` that is none of the contract's environments, when the contract has overlay files or an `environments` block, so `--env <name> --strict` stops for it. `dev` and the name of a platform the base contract binds to still pass.
- *(since 0.56.0, [forge-cli #1546](https://github.com/Agenticstiger/forge-cli/pull/1546))* A run that fails prints the error without a Python traceback. `fluid --debug contract-validation ...` prints the traceback.
- *(since 0.46.0)* The report names the contract's own `version` (a root `version` on schema 0.7.7, see [Versioning](../concepts/contract.md#versioning-the-schema-and-the-product-evolve-separately)). A contract that states none is reported as `0.0.0`.
- Provider is auto-detected from `exposes[].binding.platform` (or `builds[].execution.runtime.platform`) — the `--provider`, `--project`, and `--region` flags only override the detected values.
- Each table's schema is read live. With `--cache`, a schema read in the last `--cache-ttl` seconds is reused (cached per `(table, provider)`), and `--cache-clear` empties the cache. *(since 0.50.3, [forge-cli #1339](https://github.com/Agenticstiger/forge-cli/pull/1339))* Through 0.50.2 the cache was used unless you passed `--no-cache`, so a column dropped after a passing run still matched. A schema the cache answered is reported with its age, and a Databricks table is always read live.
- *(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))* On the local provider the cache keys a file by the file it resolves to (with its size, inode and times), so two projects that bind the same relative name do not read each other's columns, and a rewritten file is read again. The command judges time in UTC, as [`fluid test`](./test.md#quality-rules-the-native-engine-runs) does.
- With `--check-drift`, results are compared against the recorded validation history for the same contract and resource.
- *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* On the local provider a reference rule (`valid_values` on a column with `labels.references`) reads the referenced product's file, where through 0.45.0 it always reported that nothing was checked: see [Reference rules on the local provider](./test.md#reference-rules-on-the-local-provider).
- *(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* A reference rule reads only the contract's own product, a product its `consumes[]` lists, or one the operator names in `FLUID_QUALITY_REFERENCE_ALLOWLIST`. Any other product is refused: the rule fails at its own severity and says nothing was checked (see [Reference rules on the local provider](./test.md#reference-rules-on-the-local-provider)).
- Complementary to [`fluid contract-tests`](./contract-tests.md) (schema comparison against a baseline) and [`fluid validate`](./validate.md) (contract syntax).

## Provider values

`--provider` is checked against the providers registered in your install before the command runs. The test install for 0.18.1 registered `aws`, `datamesh_manager`, `gcp`, `local`, `redshift` and `snowflake`. A value outside that list exits `2`:

```text
⚠️ Unknown provider 'databricks' — installed providers: aws, datamesh_manager, gcp, local, redshift, snowflake (see `fluid providers`)
```

The option's help text still lists `databricks` and `azure`. As of 0.18.1 both are rejected this way, so leave `--provider` off and let the command detect the provider from `exposes[].binding.platform`. `--provider gcp` without `--project` (or `FLUID_PROJECT`) prints `Provider 'gcp' requires --project to be specified` and still runs.
