# `fluid export`

Export a FLUID contract as executable orchestration code (Airflow DAG, Dagster pipeline, or Prefect flow).

## Syntax

```bash
fluid export CONTRACT [--engine ENGINE] [--output-dir DIR] [--provider PROVIDER] [--env ENV] [-v]
```

## Key options

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to FLUID contract file (YAML or JSON). |
| `--engine` | Orchestration engine: `airflow`, `mwaa`, `dagster`, or `prefect`. Default `airflow`. |
| `--output-dir`, `-o` | Output directory for generated files. Default `.` (current directory). |
| `--provider` | Override provider. *(since 0.27.0)* The flag has no fixed list of choices: a name is checked against the providers registered in your install, and one that is not, such as `azure`, is rejected with `Unknown provider 'azure'` and exit 2 (see [`fluid providers`](./providers.md#when-a-provider-cannot-be-found)). Default auto-detected from the contract: a top-level `provider`, else the cloud of `exposes[].binding` *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))*. |
| `--env` | Environment overlay to apply (e.g. `dev`, `test`, `prod`). |
| `--verbose`, `-v` | Verbose output, including file stats and next-step hints. |

## Examples

```bash
fluid export contract.yaml --engine airflow -o dags/
fluid export contract.yaml --engine dagster -o pipelines/
fluid export contract.yaml --provider aws --engine airflow -o dags/
fluid --project <gcp-project> export contract.yaml --provider gcp --engine airflow -o dags/
fluid export contract.yaml --engine airflow --env prod -o dags/prod/
```

## Where the project and region come from

*(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554))* The global `--project` and `--region` come first. After them come the bindings, then the environment (`FLUID_PROJECT` and `FLUID_REGION` included). For a contract with a top-level `provider`, the environment comes before the bindings. On AWS `--project` is the account id, which no binding names. On Snowflake it is the database. *(since 0.56.0, [forge-cli #1543](https://github.com/Agenticstiger/forge-cli/pull/1543))* The GCP project of your credentials is never used.

A Dagster or Prefect export stops when no AWS region is named, or no GCP region for a task that makes a dataset or a bucket without `params.location`. On Snowflake, a Dagster or Prefect export also stops when no account, database or warehouse is named. An Airflow export on AWS uses `us-east-1` when no region is named.

## Refusals

- *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* A contract with a task that asks for an approval is not exported: see [A task that asks for an approval](../advanced/airflow.md#a-task-that-asks-for-an-approval).
- *(since 0.56.0, [forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554) and [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* The Dagster and Prefect exports stop with exit 1 for a task they have no code for, and name it. Generate for Airflow if it has an operator for the action.
- *(since 0.56.0, [forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560))* A schedule or timezone that cannot be read stops the export, and no file is written. `orchestration.schedule: manual` or `none` means no schedule.
- *(since 0.56.0, [forge-cli #1565](https://github.com/Agenticstiger/forge-cli/pull/1565))* A file that does not say it was generated for the same contract is not replaced. Move it, or export to another folder.
- *(since 0.56.0, [forge-cli #1556](https://github.com/Agenticstiger/forge-cli/pull/1556))* A Prefect export is a Prefect 3 flow (3.2 or later). Make files from earlier releases again.

## Notes

- The contract must contain an `orchestration.tasks` section; otherwise the command fails with `missing_orchestration` and exit 1. The quickstart contract has none.
- Code generation is delegated to the active provider's `export()` method. Providers that lack `export()` (commonly local-only providers) will fail with `export_not_supported`.
- Step Functions output is reserved for a future release and is not currently selectable.
- For exporting the contract itself in standards-compliant formats, see [`fluid odps`](./odps.md), [`fluid odps-bitol`](./odps-bitol.md), [`fluid odcs`](./odcs.md), and [`fluid export-odps`](./export-odps.md).

*(from 0.55.0, [forge-cli #1519](https://github.com/Agenticstiger/forge-cli/pull/1519))* An `aws.glue.ensure_table` task gives Glue the table the contract declares, and on a table that exists it changes only what it names. A task with no columns, no location, a column or partition key without a name and a type, a format other than `parquet`, `orc`, `json` or `csv`, or an Airflow template in the location is refused by its id, as is `{{account_id}}` when the account id is not known (set `AWS_ACCOUNT_ID`). DAGs written by earlier releases must be generated again: see [Upgrading](../upgrading.md#airflow-dags-with-a-glue-table-task).

*(from 0.55.0, [forge-cli #1504](https://github.com/Agenticstiger/forge-cli/pull/1504))* `fluid export` for Dagster and Prefect on AWS stops when an Athena task names no location for its results (`params.output_location` or `params.outputLocation`). On GCP, a task that creates a dataset, a bucket or a topic has to name it.
