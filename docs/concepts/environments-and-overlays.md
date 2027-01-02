---
title: Environments and overlays
description: How --env picks an overlay file, how the overlay merges over the base contract, what happens when none matches, and which artifacts record the environment.
---

# Environments and overlays

One base contract describes the data product. An **overlay** is a small file
beside it that patches the values one environment changes. `--env <name>` picks
the overlay, and the loader deep-merges it over the base before the command
does anything else.

The environment can be a stage (`dev`, `staging`, `prod`) or a cloud (`aws`,
`gcp`). Since CLI 0.17.0 the second use is how one contract deploys to AWS and
to GCP: each cloud's overlay patches only `exposes[].binding`. The how-to is
[One contract, two clouds](../recipes/one-contract-two-clouds.md).

## Example

```text
customer-events/
├── contract.fluid.yaml        # binds to local
└── overlays/
    ├── aws.yaml
    └── gcp.yaml
```

```yaml
# overlays/gcp.yaml
exposes:
  - binding:
      platform: gcp
      format: bigquery_table
      location:
        project: acme-analytics-prod
        dataset: customer_analytics
        table: customer_events
        region: europe-west3
```

```console
$ fluid validate contract.fluid.yaml --env gcp
overlay_applied
✅ Valid FLUID contract (schema v0.7.6)
Validation completed in 0.002s
```

The same contract without `--env` validates, plans and builds against the local
binding. With `--env gcp`, validate, plan, generate iac, apply and the other commands that take `--env` load the BigQuery binding.

## How `--env` finds the overlay

For `--env <env>`, the loader checks these paths next to the contract, in
order, and uses the first that exists:

1. `overlays/<env>.yaml`, `overlays/<env>.yml`, `overlays/<env>.json`
2. `<env>.yaml`, `<env>.yml`, `<env>.json`
3. `<contract-stem>.<env>.yaml`, `.yml`, `.json` (for example
   `contract.fluid.prod.yaml`)

Overlays are separate files. A contract cannot carry an inline `overlays:`
block: the root schema sets `additionalProperties: false`, so `fluid validate`
rejects one.

When an overlay is merged, the command prints `overlay_applied`. The line does
not name the file.

## How an overlay merges

- Maps merge key by key, recursively.
- A list of maps is patched by position: `exposes: [ {...} ]` in an overlay
  amends `exposes[0]` of the base and leaves the rest of that expose alone.
  Overlay entries past the end of the base list are appended.
- *(since 0.21.0, [forge-cli #732](https://github.com/Agenticstiger/forge-cli/pull/732))* In a contract whose `fluidVersion` is 0.7.6
  or later, `builds`, `exposes` and `consumes` at the top of the
  contract are patched by identity instead: `builds[].id`, `exposes[].exposeId`,
  and `consumes[]` by `productId` + `exposeId`. Inserting or reordering an entry
  in the base no longer retargets the overlay.

  ```yaml
  # contract.fluid.yaml (base): backfill was just added first
  builds:
    - {id: backfill, engine: spark}
    - {id: ingest, engine: kafka-connect}
    - {id: transform, engine: spark, properties: {executors: 2}}
  ```

  ```yaml
  # overlays/prod.yaml: patches transform wherever it sits
  builds:
    - id: transform
      properties: {executors: 8}
  ```

  An overlay entry whose id the base lacks is appended, and logged as
  `overlay_entry_added` with the base's ids, so a typo shows. An overlay entry
  that names no id, or an id named twice, fails the load
  (`contract_load_failed`, naming the overlay file and the index): give each
  entry the id of the entry it patches. Id-less patches still apply to a base
  list with at most one entry. When the base's own ids are missing or repeated,
  the list merges by position and logs `overlay_merged_by_position`. Lists
  inside an entry, such as an expose's `contract.schema`, still merge by
  position.
- *(since 0.21.0, [forge-cli #732](https://github.com/Agenticstiger/forge-cli/pull/732))* Before 0.7.6 the merge is by position, and a patch that
  lands on an entry naming another id logs `overlay_patch_retargeted`: Put the
  overlay's entries in the base's order, or set `fluidVersion: "0.7.6"`.
  *(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* `fluid validate --env`, `fluid contract-validation --env` and
  `fluid test --env` report it as a warning instead, and `--strict` fails on
  it; see [`fluid validate`: `--env` and environment overlays](../cli/validate.md#env-and-environment-overlays).
  *(since 0.22.0, [forge-cli #735](https://github.com/Agenticstiger/forge-cli/pull/735))* `fluid bundle --env --format tgz` records it in the
  bundle, so `fluid validate <bundle>.tgz --strict` fails on it too.
- Base keys an overlay does not set survive inside a patched map. A base
  `binding.location.path` is still present in the resolved binding of an overlay
  that sets `project`, `dataset` and `table`: `fluid bundle --env gcp` shows
  `path: output/customer_events.parquet` next to them. Keep keys that only one
  platform uses out of the base binding when you can.
- Any other list (a list of strings, an empty list) and any value whose type
  differs from the base replaces the base value. `exposes: []` in an overlay
  therefore removes every expose.
- `$ref` pointers in the base contract are resolved **before** the overlay is
  merged, so an overlay can patch a field that comes from a fragment (see
  [Composing a contract with `$ref`](./contract-refs.md)). Positional patches
  line up with the order of the `$ref` entries in the root file.

*(since 0.25.0)* A `$ref` in an overlay is resolved as in the contract, relative to the overlay file.

## When no overlay matches

| `--env` | No overlay found | Result |
|---|---|---|
| `dev`, or a platform the base binds to | `overlay_base_env` at INFO | The base contract. |
| any other name | `overlay_not_found` at WARNING | The base contract, unchanged. The command continues (exit 0), except in the strict runs and for the reserved names below. |
| a name listed in the workspace's `expected-environments` | refused | Exit 1, nothing runs. |

The warning names the env, the platforms the base binds to, and the overlays
that do exist:

```console
$ fluid validate contract.fluid.yaml --env staging
overlay_not_found: --env 'staging' matched no overlay for /.../customer-events/contract.fluid.yaml, so the BASE contract is used unchanged (it binds to local, not to 'staging'). Overlays that exist: aws, gcp. Add an overlay for it under overlays/ or pass one of the existing environments.
✅ Valid FLUID contract (schema v0.7.6)
...
```

*(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* With `--strict`, `fluid validate`, `fluid test` and
`fluid contract-validation` fail on such a name when the contract has overlay
files or an `environments` block (`ERR_CONTRACT_OVERLAY_MISSING` in
`validate`). `fluid ship --env` stops too while its strict mode is on, which is
the default: not with `--no-strict` or `VALIDATE_STRICT=false`. A name that the
`environments` block lists stays a warning. `dev` and the base's own platform
pass.

*(since 0.56.0, [forge-cli #1562](https://github.com/Agenticstiger/forge-cli/pull/1562))* Names of the form `pr-<number>` are reserved for
[previews](../cli/preview.md). A command that reads a contract for such an
environment refuses it with `contract_env_reserved`, with or without an overlay.

A warning does not stop a CI job. To make a missing overlay an error without
`--strict`, declare
the product's environments in the workspace's
[`fluid.workspace.yaml`](./workspaces.md#expected-environments):

```yaml
# fluid.workspace.yaml (at the workspace root)
workspace:
  name: acme-analytics
expected-environments:
  customer-events: [aws, gcp]     # the product's directory name, or its contract id
```

With that file, `--env gcp` and no `overlays/gcp.yaml` is refused. `fluid plan`
and `fluid apply` report `ERR_OVERLAY_DECLARED_BUT_MISSING`; `fluid validate`
reports the same sentence under `ERR_CONTRACT_LOAD_FAILED`:

```console
$ fluid validate contract.fluid.yaml --env gcp
❌ Validation error: contract_load_failed
   error: --env 'gcp' has no overlay, but fluid.workspace.yaml expected-environments (customer-events) declares 'gcp' an environment of this product, so the base contract (bound to local) would be used as if it were 'gcp'. Add overlays/gcp.yaml, or remove 'gcp' from fluid.workspace.yaml expected-environments (customer-events)
   [ERR_CONTRACT_LOAD_FAILED]
   ...
```

Two names are never refused: `dev`, and an env equal to a platform the base
contract already binds to (`--env local` for a local base). *(since 0.56.0,
[forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* The
second logs `overlay_base_env` at INFO, as `dev` does. Before, it printed the
`overlay_not_found` warning.

## The `environments:` block

The contract schema defines a top-level `environments:` map. What `--env` does with it depends on the
`fluidVersion`.

**Before FLUID 0.8**, and in 0.59.0 and earlier releases for every version, forge-cli applies nothing
from it: no command reads a value out of it. It is mentioned only in the missing-overlay warning:

```text
The contract's environments block names 'prod', but forge-cli applies nothing from that block; an overlay is what changes a binding.
```

A name that only this block lists does not make a missing overlay an error. With `--strict`, a name
that is neither in the block nor an overlay fails, as above. Use overlay files for values and
`expected-environments` for the list of environments.

### From FLUID 0.8 on

*(since 0.60.0, not released yet)* In a contract from FLUID 0.8 on, `--env <name>` applies the entry
of that name, with `fluid plan` and every other command that takes `--env`:

- An object changes member by member. What the entry does not name stays.
- An output is found by its `exposeId`.
- A list is replaced as a whole, such as `metadata.tags`.
- The overlay file of the environment comes after the entry, so the file wins.
- The entry is checked by the schema, and the result as any contract is.

An entry can hold `metadata` (`owner`, `tags`, `labels`), `exposes` (`exposeId`, `binding`, `qos`,
`tags`, `labels`, `extensions`), `tags`, `labels` and `extensions`. It cannot change anything else,
such as the builds, the columns or the allowed regions. It cannot add an output, and it cannot take a
member away. A `binding` in an entry is a whole one, with its `platform`, its `format` and a
`location`, also where only one of them differs. It changes none of the
[extensions of Forge](../advanced/forge-extensions.md#what-an-environment-can-change), which stay in
the contract or in an overlay file. The one exception is the `topic` and the `registry` of a Kafka
binding, one setting at a time.

Here a library has two environments. The base contract writes `out/dev/loans.parquet`:

```yaml
metadata:
  layer: Bronze
  owner:
    team: library-data
    email: data@example.org
  tags: [library]
# builds and exposes as usual; the output is exposeId: loans
environments:
  prod:
    metadata:
      owner: {team: library-operations}
      tags: [library, production]
    exposes:
      - exposeId: loans
        binding:
          platform: local
          format: parquet
          location:
            path: out/prod/loans.parquet
  staging:
    exposes:
      - exposeId: loans
        binding:
          platform: local
          format: parquet
          location:
            path: out/staging/loans.parquet
```

```bash
fluid plan contract.fluid.yaml --env prod --out runtime/prod.json
fluid plan contract.fluid.yaml --env staging --out runtime/staging.json
```

Both print `environment_applied`. The contract in `runtime/prod.json` has the owner
`{team: library-operations, email: data@example.org}`, the tags `[library, production]` and the path
`out/prod/loans.parquet`, and no `environments` block. In `runtime/staging.json` only the path differs
from the base.

An entry that changes an output the contract does not have stops the command and names the ones it
has:

```text
'/environments/prod/exposes/0' names the output 'returns', and the contract has none of that name (it has loans). An environment changes an output that is there; it cannot add one.
```

Without `--env`, `fluid validate` warns of such an entry, and `--strict` fails. Check each environment
with `fluid validate --env <name>`: without `--env` an entry is checked by the schema alone. A name
that YAML reads as true or false, such as `no`, needs quotes.

A `plan.json` or a bundle whose contract still has the entry, such as one that 0.59.0 made for that
environment, is refused: make it again.

## `{{ env.NAME }}` placeholders

A value that cannot live in YAML, such as a project id that differs per CI
account, can be written as `{{ env.NAME }}`. Shell-style `${NAME}` is not
substituted.

```yaml
# overlays/gcp.yaml
exposes:
  - binding:
      location:
        project: "{{ env.FLUID_GCP_PROJECT }}"
```

| Command | `{{ env.NAME }}` |
|---|---|
| `fluid validate` | Kept as written. |
| `fluid plan` | Kept as written in `plan.json`. |
| `fluid generate iac`, `fluid apply`, builds, `fluid publish`, `fluid verify` | Resolved from the process environment. |
| `fluid diff` | Resolved for the state check and, since 0.18.1, for the live check too. |

*(since 0.41.0)* A variable that is unset or empty stops `fluid generate iac`, `fluid apply`, `fluid diff` and `fluid verify`: each names the variable and exits `1`. `fluid validate` warns, and exits `0` unless it runs with `--strict`. Export the variable where the command runs.
Under a strict `sovereignty` block, a region written as a placeholder fails
`fluid validate`, because validate checks the literal text: put the real region
in the overlay instead. See [Sovereignty](./sovereignty.md).

*(from 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* `fluid plan` checks a region written as `{{ env.NAME }}` by its value, unless the variable's name reads as a secret's. With both set, `AWS_REGION` decides over `AWS_DEFAULT_REGION` in the AWS plan and its policy check.

## What records the environment

The env a command ran with travels with what it produced, so a later stage
cannot quietly use another one.

| Artifact | Where the env is recorded | What a mismatch does |
|---|---|---|
| `plan.json` from `fluid plan --env <env>` | `contract_metadata.env` | `fluid apply plan.json` without `--env` uses it. *(since 0.45.0)* A different `--env` is refused with `apply_env_differs_from_plan`. |
| A bundle from `fluid bundle --env <env> --format tgz` | `MANIFEST.json` `source.env`. `source.overlay` too in 0.32.0 and earlier; *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* it is in the [provenance file](../cli/bundle.md#the-provenance-file) | A bundle is never re-overlaid. `--env` naming another env is refused with `ERR_BUNDLE_ENV_MISMATCH`. |
| Airflow DAGs from `fluid generate artifacts --env <env>` | directory `<product-id>__<env>/`, dag id `<product>__<env>__<build>` | The aws and gcp DAGs of one product no longer replace each other. |
| A Command Center publish | `metadata.fluid_env` | One catalogue product per contract id; the last publish wins (see below). |

```console
$ fluid bundle contract.fluid.yaml --env gcp --format tgz --out runtime/bundle-gcp.tgz
...
✅ Bundle written to /.../customer-events/runtime/bundle-gcp.tgz
   digest: sha256:21f021cf20cc8a1b784f6b716dcaf6065b8e468eb18a35d91d212e594dabfa84
   env: gcp (overlay: overlays/gcp.yaml)

$ fluid plan runtime/bundle-gcp.tgz --env aws
CLI command error
❌ bundle_env_mismatch  [ERR_BUNDLE_ENV_MISMATCH]
  ...
  bundle_env: gcp
  requested_env: aws
  hint: the bundle was built for env 'gcp' but this stage was asked for env 'aws'. A bundle is never re-overlaid; rebuild it with `fluid bundle <contract> --env aws --format tgz`, or pass the env it was built for.
```

*(since 0.45.0)* `fluid apply plan.json --env <other>` is refused with `apply_env_differs_from_plan`. See [The plan's environment](../cli/apply.md#the-plan-s-environment).

::: warning Through 0.46.0, OpenTofu state is keyed by provider, not by environment
The default remote state key is `fluid/<id>/<provider>/terraform.tfstate`, and
the local workdir is `.fluid/iac/<provider>/<id>/`. Two environments of the
**same** cloud (a `gcp` and a `gcp-staging` overlay) applied with the same
bucket-only `FLUID_STATE_BACKEND`, or from the same working directory with
local state, resolve to the **same** state. Give each such environment its own
state bucket, or an explicit key in `--state-backend`. See
[OpenTofu state](./state.md).

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* Each environment has [its own state](./state.md#one-state-per-environment).
State written before this change is
[asked about once](./state.md#state-kept-without-an-environment).
:::

### Publishing one contract from two clouds

The Command Center keeps one catalogue product per contract id
(`metadata.fluid_contract_id`), whichever `--env` published it last. Publishing
the same contract from the aws and the gcp environment overwrites the product's
platform and location each time. Publish from one environment. Pipelines
generated with `fluid generate ci` leave the Jenkins publish stage off by
default (`--no-publish-stage-default`); keep it off for the second cloud.

## See also

- [Per-environment overlays](../recipes/per-environment-overlays.md) — the
  dev / staging / prod how-to.
- [One contract, two clouds](../recipes/one-contract-two-clouds.md) — the AWS
  and GCP how-to.
- [Workspaces](./workspaces.md) — `fluid.workspace.yaml` and
  `expected-environments`.
- [Governance parity](./governance-parity.md) — what the same policy fields do
  on each cloud.
- [`fluid bundle`](../cli/bundle.md), [`fluid plan`](../cli/plan.md),
  [`fluid apply`](../cli/apply.md).
