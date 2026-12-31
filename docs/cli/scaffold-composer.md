# `fluid scaffold-composer`

Generate a Cloud Composer (Airflow) DAG from a contract.

For a DAG that runs a scheduled build through `fluid apply` with its env and contract path fixed in the file, use [`fluid generate schedule`](./generate.md#fluid-generate-schedule). `scaffold-composer` writes a validate, plan, apply chain against the GCP provider.

## Syntax

```bash
fluid scaffold-composer CONTRACT [--env ENV] [--out-dir DIR] [--force]
```

## Key options

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to `contract.fluid.yaml` (positional, required). |
| `--env` | Overlay env to apply before reading the contract. |
| `--out-dir` | DAGs output directory (default `runtime/composer/dags`). |
| `--force` | *(since 0.56.0, [forge-cli #1540](https://github.com/Agenticstiger/forge-cli/pull/1540))* Replace a file at the DAG's name that this command did not write. |

## Examples

```bash
fluid scaffold-composer contract.fluid.yaml
fluid scaffold-composer contract.fluid.yaml --env prod
fluid scaffold-composer contract.fluid.yaml --out-dir dags/
```

The first command writes `runtime/composer/dags/<dag_id>.py` for a contract whose build has a schedule trigger, or no trigger at all, which gets the default schedule below. *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* A contract whose builds all declare `trigger.type: manual`, `event` or `timetable` gets no file, as the notes say.

The file:

```python
with DAG(
    dag_id='gold_customer_analytics_360_v1',
    start_date=datetime(2024,1,1),
    schedule='0 2 * * *',
    catchup=False,
    default_args={"retries": 1},
    tags=["FLUID"]
) as dag:
    validate = BashOperator(
        task_id="validate",
        bash_command='python -m fluid_build.cli validate contract.fluid.yaml'
    )
    plan = BashOperator(
        task_id="plan",
        bash_command='python -m fluid_build.cli --provider gcp plan contract.fluid.yaml --out /tmp/plan.json'
    )
    apply = BashOperator(
        task_id="apply",
        bash_command='python -m fluid_build.cli --provider gcp apply /tmp/plan.json --yes'
    )
    validate >> plan >> apply
```

## Notes

- *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* The command writes nothing for a contract with a task that asks for an approval: see [A task that asks for an approval](../advanced/airflow.md#a-task-that-asks-for-an-approval).
- Writes one `<dag_id>.py` file per contract, where `dag_id` comes from `id` (or `name`) with `.` replaced by `_`. *(since 0.56.0, [forge-cli #1565](https://github.com/Agenticstiger/forge-cli/pull/1565))* An id that starts with a digit keeps the digit, with `task_` in front: `1orders` is `task_1orders.py`, where earlier releases wrote `orders.py`. Delete the old file, or Airflow runs the tasks twice. *(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* The path of that file is checked as the file system resolves it, and a file that resolves outside `--out-dir` is refused and not written (`scaffold_composer_failed`, with `refusing to write DAG outside out_dir`).
- The generated DAG has three sequential `BashOperator` tasks: `validate`, `plan`, `apply`. The `plan` and `apply` steps run against the GCP provider, and `apply` passes `--yes`.
- The tasks call `python -m fluid_build.cli` with the contract path as you gave it to `scaffold-composer`, relative to the Composer worker's working directory, so the contract has to be at that path on the worker. `--env` selects the overlay used to read the contract when the DAG is generated; the commands inside the DAG carry no `--env`.
- *(since 0.56.0, [forge-cli #1540](https://github.com/Agenticstiger/forge-cli/pull/1540) and [forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560))* The schedule is read from `builds[].execution.trigger`: `schedule` first, then `cron`, with presets such as `@hourly` and the trigger's `timezone`. `orchestration.schedule` and `orchestration.timezone` count when no build names a schedule, or when the section has a schedule and declares the tasks. In that last case the builds' schedules are not compared. If nothing names one, the schedule is `0 2 * * *` (daily at 02:00). `manual` or `none` in the `orchestration` section means no schedule, but when the section declares no tasks and a build has a schedule, the build's schedule wins. A build that runs outside forge-cli or continuously, or has a `manual`, `event` or `timetable` trigger, does not set the schedule.
- *(since 0.56.0, [forge-cli #1540](https://github.com/Agenticstiger/forge-cli/pull/1540) and [forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560))* The command exits 1 and writes nothing for builds that run on different schedules (when their schedules set the time), for a build that runs when a dataset updates, and for a schedule or timezone that cannot be read. [`fluid generate schedule`](./generate.md#fluid-generate-schedule) writes a DAG for each schedule. Earlier releases read `trigger.cron` only, so generate the DAG again for a contract that uses `schedule`, `timezone` or `orchestration.schedule`.
- *(since 0.56.0, [forge-cli #1540](https://github.com/Agenticstiger/forge-cli/pull/1540) and [forge-cli #1565](https://github.com/Agenticstiger/forge-cli/pull/1565))* A file at the DAG's name that this command did not write is left as it is, and the command exits 1. So is a DAG of another contract with the same name or DAG id. `--force` replaces it.
- *(since 0.22.0, [forge-cli #737](https://github.com/Agenticstiger/forge-cli/pull/737))* A contract whose every build runs outside forge-cli or continuously gets no DAG unless it declares `orchestration.tasks`, the test [`fluid generate schedule`](./generate.md#fluid-generate-schedule) applies before it writes no files. The command exits `0`:

  ```text
  Every build runs outside forge-cli (a Flink job, for example) or continuously
  (trigger.type: continuous), so there is nothing to schedule. No DAG written.
  ```

  *(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* A stream that declares `execution.retries` has a keepalive DAG that this command does not write. The command adds a second line, `A stream that declares execution.retries gets a keepalive DAG from fluid generate schedule, which restarts it when it stops.`, and [`fluid generate schedule`](./generate.md#fluid-generate-schedule) writes the DAG: see [Keeping a stream running](../advanced/airflow.md#keeping-a-stream-running).

  *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* A contract whose builds all run outside forge-cli, or declare a `manual`, `event` or `timetable` trigger, gets no DAG either, with the reason for each build. The command exits `0`. This is the output for the `customer-360` template, whose one build is `manual`:

  ```text
  No build needs a DAG, so there is nothing to schedule: customer_360_pipeline has trigger.type: manual, so nothing schedules it. No DAG written.
  ```

  Through 0.50.1 the same contract got a DAG with the default `0 2 * * *` schedule.

  A DAG the command wrote for the product before stays where it is, and the command prints its path when it finds it under the name it writes now: delete it, and remove it from Cloud Composer if you deployed it there. A file of that name that it did not write is not mentioned.
- For non-Composer Airflow installs, see [`fluid generate-airflow`](./generate-airflow.md). For Airflow, Dagster and Prefect output from one command, see [`fluid generate schedule`](./generate.md#fluid-generate-schedule).
