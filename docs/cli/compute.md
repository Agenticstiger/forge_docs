# `fluid compute`

Show what the compute policy says: which warehouse a compute class is in each environment, and which class each Snowflake build of a contract uses.

*(since 0.54.0, [forge-cli #1464](https://github.com/Agenticstiger/forge-cli/pull/1464))* A platform team writes `fluid.compute.yaml` at the workspace root, and a build names a class from it instead of a warehouse.

::: warning The class is not applied yet
`fluid validate` checks a class and `fluid compute` reports it, but `fluid plan` and `fluid apply` do not choose a warehouse, or set a statement timeout, from it. A build still runs on the warehouse its settings name. See [What `plan` and `apply` do](#what-plan-and-apply-do).
:::

## Syntax

```bash
fluid compute classes [CONTRACT] [--env ENV] [--json]
fluid compute resolve CONTRACT [--env ENV] [--json]
```

Both commands read the policy file and change nothing.

| Argument or option | `classes` | `resolve` |
| --- | --- | --- |
| `CONTRACT` | Optional. The policy is found from it; without it, from the current directory. | Required. A contract file. A bundle (`.tgz`) is refused, because it carries no policy yet. |
| `--env ENV` | Show the warehouse of this environment only. Without it, every environment is shown. | The environment to resolve in, and whose overlay is merged. Without it, the policy's `defaultEnvironment`. |
| `--json` | Print a JSON document. | Print a JSON document. |

## The policy file

`fluid.compute.yaml` sits at the workspace root: the directory of the nearest `fluid.workspace.yaml` above the contract, or the contract's own directory when there is none. Only that file is read.

The examples on this page use this policy:

```yaml
fluidComputePolicy: 1
environments: [dev, prod]
defaultEnvironment: dev
snowflake:
  defaultClass: library-small
  classes:
    library-small:
      description: Nightly library loan builds
      statementTimeoutSeconds: 3600
      statementQueuedTimeoutSeconds: 600
      limits: {type: STANDARD, maxSize: SMALL}
      warehouses: {dev: DEV_LIBRARY_XS, prod: PRD_LIBRARY_S}
    garden-reports:
      statementTimeoutSeconds: 300
      warehouses: {dev: DEV_GARDEN_XS, prod: PRD_GARDEN_XS}
```

### Keys

The file is checked against the `compute-policy-1.json` schema shipped with the CLI. A key the schema does not list is refused.

| Key | Required | Value |
| --- | --- | --- |
| `fluidComputePolicy` | yes | `1`, the version of the format. |
| `environments` | yes | 1 to 32 distinct environment names. A name starts with a letter and holds letters, digits, `_` and `-`, up to 32 characters. |
| `defaultEnvironment` | no | The environment `resolve` uses without `--env`. It must be one of `environments`. |
| `snowflake` | no | The Snowflake section. |
| `snowflake.defaultClass` | no | The class of a Snowflake build that names none. It must be a class of the file. |
| `snowflake.classes` | no | Up to 64 classes, keyed by name. A name starts with a letter and holds letters, digits, `_` and `-`, up to 63 characters. |

Each class takes these keys:

| Key | Required | Value |
| --- | --- | --- |
| `warehouses` | yes | A warehouse for each environment the class serves, for at least one. Each environment must be in `environments`. A warehouse is an unquoted Snowflake identifier: letters, digits, `_` and `$`, starting with a letter or `_`, up to 255 characters. |
| `description` | no | Text up to 300 characters. |
| `statementTimeoutSeconds` | no | 1 to 604800. The longest a statement of the class may run. Not applied yet. |
| `statementQueuedTimeoutSeconds` | no | 0 to 604800. The longest a statement may wait in the queue, 0 for no limit. Not applied yet. |
| `limits` | no | What a warehouse of the class may be: `type` (`STANDARD` or `ADAPTIVE`), `maxSize` (`XSMALL`, `SMALL`, `MEDIUM`, `LARGE`, `XLARGE`, `XXLARGE`, `XXXLARGE`, `X4LARGE`, `X5LARGE`, `X6LARGE`) and `maxPerformanceLevel` (capital letters, digits and `_`, up to 32 characters). `fluid compute classes` prints it; no warehouse is changed or checked against it. |

The file must be a regular file of at most 256 KB, in UTF-8 YAML, with no key written twice and only a few aliases. A link that leads out of the workspace is refused.

## Naming a class on a build

A build names a class with `execution.runtime.resources.computeClass`. The [0.7.7 schema](./validate.md#schema-versions-stable-and-preview) (preview) documents the field. This is the contract of the examples, in `/work/library` beside the policy and a `fluid.workspace.yaml` that holds `version: 1`:

```yaml
fluidVersion: 0.7.7
kind: DataProduct
id: library.lending.loans_v1
name: Library Loans
metadata:
  layer: Silver
  owner:
    team: library
builds:
  - id: loans_daily
    pattern: embedded-logic
    engine: sql
    properties:
      sql: select 1 as loan_id
    execution:
      trigger: {type: manual}
      runtime:
        platform: snowflake
        resources:
          computeClass: garden-reports
  - id: loans_weekly
    pattern: embedded-logic
    engine: sql
    properties:
      sql: select 1 as loan_id
    execution:
      trigger: {type: manual}
      runtime:
        platform: snowflake
        resources: {}
exposes:
  - exposeId: loans
    kind: table
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        database: LIBRARY
        schema: LENDING
        table: LOANS
    contract:
      schema:
        - {name: loan_id, type: integer, required: true}
```

## `fluid compute classes`

```console
$ fluid compute classes
fluid.compute.yaml sha256:5f714a6d0348: environments dev, prod (default dev)
snowflake classes (default: library-small):
  library-small  dev: DEV_LIBRARY_XS  prod: PRD_LIBRARY_S  timeout 3600s  limits maxSize=SMALL type=STANDARD
  garden-reports  dev: DEV_GARDEN_XS  prod: PRD_GARDEN_XS  timeout 300s
```

With `--env` and `--json`:

```console
$ fluid compute classes --env prod --json
{
  "environment": "prod",
  "policy": {
    "defaultEnvironment": "dev",
    "digest": "sha256:5f714a6d0348fc13600bc588b4bf8cec7e266e49a06507a1341ee5116921787d",
    "environments": [
      "dev",
      "prod"
    ],
    "file": "fluid.compute.yaml"
  },
  "snowflake": {
    "classes": [
      {
        "description": "Nightly library loan builds",
        "limits": {
          "maxSize": "SMALL",
          "type": "STANDARD"
        },
        "name": "library-small",
        "statementQueuedTimeoutSeconds": 600,
        "statementTimeoutSeconds": 3600,
        "warehouse": "PRD_LIBRARY_S"
      },
      {
        "description": "",
        "limits": {},
        "name": "garden-reports",
        "statementQueuedTimeoutSeconds": null,
        "statementTimeoutSeconds": 300,
        "warehouse": "PRD_GARDEN_XS"
      }
    ],
    "defaultClass": "library-small"
  }
}
```

Without `--env`, each class carries `warehouses`, an object keyed by environment, in place of `warehouse`, and `environment` is `null`.

## `fluid compute resolve`

A build takes the class it names, or else `snowflake.defaultClass`:

```console
$ fluid compute resolve contract.fluid.yaml --env prod
builds[loans_daily].execution.runtime.resources: garden-reports (contract) -> PRD_GARDEN_XS in prod, statement timeout 300s
builds[loans_weekly].execution.runtime.resources: library-small (policy default) -> PRD_LIBRARY_S in prod, statement timeout 3600s
```

This contract has no overlay for `prod`, so the run also prints an `overlay_not_found` warning on stderr and uses the base contract.

`resolve` lists only the builds that run on Snowflake and have an `execution.runtime.resources` block. A build without that block is left out, even when the policy has a default class. That is why `loans_weekly` above carries `resources: {}`.

With `--json`, stdout holds the document alone:

```console
$ fluid compute resolve contract.fluid.yaml --env prod --json
{
  "contract": "contract.fluid.yaml",
  "decisions": [
    {
      "build": "loans_daily",
      "class": "garden-reports",
      "environment": "prod",
      "field": "builds[loans_daily].execution.runtime.resources",
      "source": "contract",
      "statementTimeoutSeconds": 300,
      "warehouse": "PRD_GARDEN_XS"
    },
    {
      "build": "loans_weekly",
      "class": "library-small",
      "environment": "prod",
      "field": "builds[loans_weekly].execution.runtime.resources",
      "source": "policy default",
      "statementTimeoutSeconds": 3600,
      "warehouse": "PRD_LIBRARY_S"
    }
  ],
  "policy": {
    "defaultEnvironment": "dev",
    "digest": "sha256:5f714a6d0348fc13600bc588b4bf8cec7e266e49a06507a1341ee5116921787d",
    "environments": [
      "dev",
      "prod"
    ],
    "file": "fluid.compute.yaml"
  }
}
```

A build with no class, under a policy with no `defaultClass`, has `"source": "none"` and `null` for the class, environment, warehouse and timeout.

## Exit codes

| Code | When |
| --- | --- |
| `0` | The answer was printed. |
| `1` | The command could not answer: no policy file, a policy that cannot be used, a class or environment it cannot resolve, a class named where it cannot be, a bundle, or a contract file that does not exist. The message names the cause. |
| `2` | A usage error, such as `fluid compute` with no subcommand. |

For example:

```console
$ fluid compute classes --env qa
CLI command error
❌ compute_environment_unknown  [ERR_COMPUTE_ENVIRONMENT_UNKNOWN]
  error: The environment 'qa' is not one fluid.compute.yaml maps (dev, prod).
  remediation: Run with --env dev or --env prod.
```

## What `fluid validate` checks

`fluid validate` reads the policy only when the contract names a class. It reports each of these as an error with the code `ERR_CONTRACT_COMPUTE_CLASS`:

- a `computeClass` that is not a class name;
- a class on a build whose `runtime.platform` is not `snowflake`;
- a build that sets both `computeClass` and `warehouse` under `resources`;
- a class with no `fluid.compute.yaml` at the workspace root;
- a policy file that cannot be used;
- a class the policy does not define, with the ones it does;
- an environment a class has no warehouse for: the `--env` one, or without `--env` every environment the policy lists;
- an `--env` that the policy does not list.

With `garden-nightly` as the class of `loans_daily`, and `resources` of `loans_weekly` set to `{computeClass: library-small, warehouse: DEV_X}`:

```console
$ fluid validate contract.fluid.yaml
❌ Invalid FLUID contract (2 error(s)) (schema v0.7.7)
Validation completed in 0.215s

Validation Errors:
==================
 1. builds[loans_weekly].execution.runtime.resources sets warehouse and computeClass, which cannot be used together: the class chooses the warehouse. Remove one of them.
 2. builds[loans_daily].execution.runtime.resources.computeClass 'garden-nightly' is not in fluid.compute.yaml. Defined: library-small, garden-reports. Add it there or pick one.
```

And with `prod` removed from the warehouses of `garden-reports`:

```console
$ fluid validate contract.fluid.yaml
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.7)
Validation completed in 0.202s

Validation Errors:
==================
 1. Class 'garden-reports' has no warehouse for 'prod' in fluid.compute.yaml. Add warehouses.prod, or run with --env dev.
```

## What `plan` and `apply` do

They print a note for each Snowflake build that names a class, and change nothing because of it. The note is not recorded in `plan.json`:

```console
$ fluid plan contract.fluid.yaml --env dev --out plan.json
...
Note: Build loans_daily: compute class garden-reports is checked by fluid validate but not applied yet. The build's warehouse still comes from the binding's warehouse, SNOWFLAKE_WAREHOUSE, your dbt profile or your saved sign-in.
...
```
