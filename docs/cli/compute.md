# `fluid compute`

Show what the compute policy says: which warehouse a compute class is in each environment, and which class each Snowflake build of a contract uses.

*(since 0.54.0, [forge-cli #1464](https://github.com/Agenticstiger/forge-cli/pull/1464))* A platform team writes `fluid.compute.yaml` at the workspace root, and a build names a class from it instead of a warehouse.

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* `fluid apply` runs each Snowflake build on the warehouse its class names: see [Which warehouse a build runs on](#which-warehouse-a-build-runs-on). In 0.55.0 and earlier the class was only checked and reported, and a build ran on the warehouse its settings named.

## Syntax

```bash
fluid compute classes [CONTRACT] [--env ENV] [--json]
fluid compute resolve CONTRACT [--env ENV] [--json]
```

Both commands read the policy file and change nothing.

| Argument or option | `classes` | `resolve` |
| --- | --- | --- |
| `CONTRACT` | Optional. The policy is found from it; without it, from the current directory. | Required. A contract file. A bundle (`.tgz`) is refused: resolve the contract file it was made from. |
| `--env ENV` | Show the warehouse of this environment only. Without it, every environment is shown. | The environment to resolve in, and whose overlay is merged. Without it, the policy's `defaultEnvironment`. |
| `--json` | Print a JSON document. | Print a JSON document. |

## The policy file

`fluid.compute.yaml` sits at the workspace root: the directory of the nearest `fluid.workspace.yaml` above the contract, or the contract's own directory when there is none. Only that file is read.

*(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* A policy at a workspace above the contract's folder is read only where that workspace is trusted: at or below the root of the git repository that holds the contract, or, where there is no repository (a container image, an unpacked archive), when its `fluid.workspace.yaml` names a root, such as `ref_root: .`. A workspace at the filesystem root, in a home folder or in a temp folder is never read. Put the policy beside the contract there.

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
| `snowflake.defaultClass` | no | The class of a Snowflake build that names none and has no warehouse named by the contract. It must be a class of the file. |
| `snowflake.classes` | no | Up to 64 classes, keyed by name. A name starts with a letter and holds letters, digits, `_` and `-`, up to 63 characters. |

Each class takes these keys:

| Key | Required | Value |
| --- | --- | --- |
| `warehouses` | yes | A warehouse for each environment the class serves, for at least one. Each environment must be in `environments`. A warehouse is an unquoted Snowflake identifier: letters, digits, `_` and `$`, starting with a letter or `_`, up to 255 characters. |
| `description` | no | Text up to 300 characters. |
| `statementTimeoutSeconds` | no | 1 to 604800. The longest a statement of the class may run. *(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* A SQL build's session takes it; dbt does not apply it. |
| `statementQueuedTimeoutSeconds` | no | 0 to 604800. The longest a statement may wait in the queue, 0 for no limit. Applied as `statementTimeoutSeconds` is. |
| `limits` | no | What a warehouse of the class may be: `type` (`STANDARD` or `ADAPTIVE`), `maxSize` (`XSMALL`, `SMALL`, `MEDIUM`, `LARGE`, `XLARGE`, `XXLARGE`, `XXXLARGE`, `X4LARGE`, `X5LARGE`, `X6LARGE`) and `maxPerformanceLevel` (capital letters, digits and `_`, up to 32 characters). `fluid compute classes` prints it; no warehouse is changed or checked against it. |

The file must be a regular file of at most 256 KB, in UTF-8 YAML, with no key written twice and only a few aliases. A link that leads out of the workspace is refused. *(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* So is a hard-linked file: the policy must have one name.

## Naming a class on a build

*(since 0.60.0, not released yet)* In a 0.8.0 contract, `computeClass` stands in the build's extension
`io.github.agenticstiger.forge.snowflake`. See
[Forge's parts in a 0.8.0 contract](../advanced/forge-extensions.md).

A build names a class with `execution.runtime.resources.computeClass`. The [0.7.7 schema](./validate.md#schema-versions-stable-and-preview) documents the field. This is the contract of the examples, in `/work/library` beside the policy and a `fluid.workspace.yaml` that holds `version: 1`:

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

A build takes the class it names. Without one, it takes the warehouse the contract names for it, and else `snowflake.defaultClass`:

```console
$ fluid compute resolve contract.fluid.yaml --env prod
builds[loans_daily].execution.runtime.resources: garden-reports (contract) -> PRD_GARDEN_XS in prod, statement timeout 300s
builds[loans_weekly].execution.runtime.resources: library-small (policy default) -> PRD_LIBRARY_S in prod, statement timeout 3600s
```

This contract has no overlay for `prod`, so the run also prints an `overlay_not_found` warning on stderr and uses the base contract.

*(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574), [#1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* `resolve` lists every build that runs on Snowflake, with or without a `resources` block: its `runtime.platform` is `snowflake`, or it names none and its engine is `dbt-snowflake`. A build the contract names a warehouse for shows that warehouse and no class. A dbt build shows no statement timeout, and for a class that sets one the text output says dbt does not apply it. A class on a build whose runner applies none, such as an acquisition or Spark build, is marked `Not applied`. In 0.55.0 and earlier only builds with an `execution.runtime.resources` block were listed.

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

A build with no class, under a policy with no `defaultClass`, has `"source": "none"` and `null` for the class, environment, warehouse and timeout. *(since 0.56.0)* A build on the contract's warehouse has `"source": "contract warehouse"` and `null` for the class, environment and timeout. A dbt build has `null` for the timeout, and a build whose runner applies no class has `"applied": false`.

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

`fluid validate` reads the policy only when the contract names a class. *(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* For a bundle, it judges the classes by the bundle's own copy of the policy, for the environment the bundle was built for, and it reports a copy that is no policy even when the contract names no class. It reports each of these as an error with the code `ERR_CONTRACT_COMPUTE_CLASS`:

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

## Which warehouse a build runs on

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* Where there is a `fluid.compute.yaml`, `fluid apply` with `--mode amend-and-build` or `replace-and-build` takes the first of these for each Snowflake build:

1. `--warehouse`;
2. the build's `computeClass`;
3. the warehouse the contract names for the build: `execution.runtime.resources.warehouse`, then `binding.location.warehouse`, then `binding.properties.warehouse`;
4. the policy's `snowflake.defaultClass`;
5. `COMPUTE_WH`, with a warning.

Inline SQL builds and dbt builds that run on Snowflake (`runtime.platform: snowflake`, or no platform and engine `dbt-snowflake`) take part. Other builds, such as acquisition and Spark builds, run as before. `plan` and `apply` print a note for a Snowflake build that names a class its runner does not apply.

`fluid apply` reads the policy file for each Snowflake build, also where the contract names no class, so the file must be valid. With a policy file, a `binding.location.warehouse` that Snowflake takes only in quotes, such as `loans-wh`, is refused: use a name of letters, digits, `_` and `$`, name a compute class, or pass `--warehouse`.

The class is looked up in the environment of the run (`--env`, or the one a bundle records), or else in the policy's `defaultEnvironment`. An Iceberg binding's `location.warehouse` names its catalog's warehouse and is not read as compute.

With a policy file:

- `SNOWFLAKE_WAREHOUSE` and `SF_WAREHOUSE` no longer choose a build's warehouse, and an apply of a contract file or a bundle says so when it does not use one;
- one build's `resources.warehouse` no longer reaches another build;
- `execution.runtime.resources.warehouse` and `binding.properties.warehouse` are deprecated, and an apply warns once. Either has to be a warehouse the policy lists for the environment, unless you pass `--warehouse`. Name a `computeClass` instead.

Without a policy file the warehouse is chosen as before, and only `--warehouse` changes it. A build that names a `computeClass` then has to have a policy file: the apply of a contract file is refused.

Where the policy or a plan's record decides, the session gets:

- A SQL build gets the warehouse, a `QUERY_TAG` of `forge:<contract id>:<env>` and the class's statement timeouts.
- A dbt build gets the warehouse, and in the profile forge generates, the query tag. dbt applies no statement timeout of a class: set one on the warehouse or on the user. A profile of your own that names a warehouse as plain text still wins, with a warning. Write `"{{ env_var('SNOWFLAKE_WAREHOUSE') }}"` there to follow the class.

## The `--warehouse` flag

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))*

```bash
fluid apply contract.fluid.yaml --env prod --mode amend-and-build --warehouse GARDEN_BACKFILL_L
```

It runs the builds on that warehouse, and for a build that names no class it also decides where the default class has no warehouse for the environment, or the contract's warehouse is no plain name. It runs them there except a dbt build whose own profile writes another warehouse as plain text: that one wins, with a warning. It concerns the builds only, not the tables and grants that OpenTofu makes, and a class's statement timeouts still apply. An empty value is refused. When a saved plan or a bundle records another warehouse, the run says so. When no build of the run takes a warehouse from it, the run warns that it was not used.

## Bundles and saved plans

*(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* For a contract that targets Snowflake, `fluid bundle --format tgz` packs `fluid.compute.yaml` as it is written, under the bundle's digest: comments, descriptions and the warehouse names of every environment included. `fluid plan`, `fluid validate` and `fluid doctor --contract` read the copy a bundle carries, never the file on disk. A copy that is no policy is refused by `plan` and reported by `validate` and `doctor`. `fluid bundle` refuses a contract that names a class the policy cannot answer for and, for a Snowflake contract, a policy file that cannot be used. A policy above the trusted root is left out with a warning, unless the contract names a class.

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* An apply of a bundle reads the bundle's policy. A bundle without one, such as one from an older release, applies no class. The run warns for a build that names a class, and says to bundle again. A build that relied on `defaultClass` runs on the warehouse its settings name, with no warning.

`fluid plan` records under `planDigest`, in `attribution.compute`, the class, warehouse, statement timeouts and source of each Snowflake build whose runner applies a class. A build that names no class gets no row when the contract names a warehouse for it, or when the policy has no `defaultClass`. A dbt build records no statement timeout. When the policy cannot answer, the plan says so and warns.

An apply of a saved plan reads no policy: it runs on what the plan records, and a build with no row runs on the warehouse the contract names, or else on `COMPUTE_WH`. It is refused when the plan was made where the policy could not answer (unless only the environment was missing, no build names a class and `--warehouse` is given), when the plan records no warehouse for a build's class, or for another environment than the plan's. A plan made by 0.55.0 or earlier records no compute: it runs as it did, without the class of a build, and a warning says so. A saved plan made without an environment the default class needs records no class, so no statement timeout is set for it.

`fluid verify --release` with a contract file compares its compute policy too: any byte changed since the release was sealed is a mismatch, comments and other environments included, even when the contract names no class. A release whose bundle carries no policy is compared without it, and verify says so. With a policy file, build and apply a bundle with the same release of forge: an older one refuses a release apply of a bundle that holds the file.

## Refusals before an apply

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595))* In `amend-and-build` and `replace-and-build`, a warehouse that cannot be told is refused before anything is applied, from a contract, a bundle and a saved plan: `apply_compute_refused`, with `nothing was applied`. The message names the cause, such as a warehouse the policy does not list or a class with no policy file.

## Known limits

*(since 0.56.0)*

- `fluid verify`, `fluid test` and the MCP server do not choose a warehouse from the policy yet, so they may run on another warehouse than the build.
- `fluid preview` does not choose a warehouse from the policy yet.
- `--warehouse` is recorded in dbt's run record only; a SQL build writes none.
- `--warehouse` is not reported as unused when the apply mode runs no build.
- An apply of a saved plan does not check again that a deprecated warehouse field is one the policy lists.
- `fluid plan` records a class for some contracts that `fluid validate` refuses, such as a build with both a class and a warehouse.
