# Production Troubleshooting

Symptom, diagnosis and fix for fluid pipelines in production. The error names, messages and commands on this page were checked against CLI 0.18.1. Many errors the CLI prints end with a link to this page, so the sections below are organized by the event name or class name you see in the output.

::: tip First responder
Start an incident with `fluid doctor`. It reports infrastructure and feature checks, forge copilot readiness and the active state-store backend, and `--env` lists the FLUID runtime kill switches with their current values (see [`fluid doctor --env`](../cli/doctor.md#env-the-runtime-switches)).
:::

## Reading an error

A failure prints in one of two shapes, and both are catalogued here and on [Typed CLI Errors](./typed-cli-errors.md):

```text
❌ bundle_env_mismatch  [ERR_BUNDLE_ENV_MISMATCH]
  bundle_env: dev
  requested_env: prod
  hint: the bundle was built for env 'dev' but this stage was asked for env 'prod'. ...
```

The event name (`bundle_env_mismatch`) is stable, and so is the `ERR_` code derived from it; match on either in CI. [Error codes](./error-codes.md) explains each part of the output and lists the events that carry curated suggestions. The other shape is a panel titled with the error, with `why`, `fix` and `doc` rows, raised by build runners and providers. Look the name up in the section that matches the stage that failed.

## First responder: `fluid doctor`

| Invocation | What you get |
|---|---|
| `fluid doctor` | Infrastructure and feature checks, forge copilot readiness and the memory-store backend |
| `fluid doctor --env` | The FLUID runtime kill switches doctor knows: current value, source, default and a one-line description |
| `fluid doctor --scope <scope>` | Acquisition-stack checks for one scope: `authoring`, `pipeline`, `ingestion`, `infra`, `catalog` or `all`. There is no default scope: without the flag these checks do not run |
| `fluid doctor --json` | Without `--scope` or `--env`, the store-backend section *(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786): also `copilot_ready` and `action_needed`)*. With `--scope`, the checks for that scope as JSON (`scope`, `ok`, `results[]` with `name`, `severity`, `detail`, `fix`, `doc`). With `--env`, the kill-switch table |
| `fluid doctor --strict` | *(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))* The default run, with exit code `1` whenever the summary says "Action needed", copilot readiness included. See [`--strict`](../cli/doctor.md#strict) |
| `fluid doctor --features-only` | Feature availability only; skips the infrastructure checks |
| `fluid doctor --extended` | Also runs optional workspace diagnostics through `scripts/diagnose.sh`, when that script is installed |
| `fluid doctor --out-dir runtime/diag` | Where diagnostic files are written. Default `runtime/diag` |

For an escalation, attach the output of `fluid doctor --scope all --json`.

## Pipeline gates

These errors stop a [generated pipeline](./operating-in-ci.md) before it changes anything.

### Plan-binding rejections

**Symptom:** `fluid apply` refuses to run with a `PlanBindingError` before any DDL executes.

Each error carries a stable `kind` tag, a distinct event CI can match:

| `kind` | Diagnosis | Fix |
|---|---|---|
| `bundle-mismatch` | The plan's `bundleDigest` disagrees with the bundle on disk: the bundle was swapped after `plan` ran, or the contract was re-bundled without re-planning | Re-run `fluid bundle`, then `fluid plan`, and apply the fresh pair |
| `bundle-mismatch` (a dbt file) | *(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))* The message names `changed`, `added` or `removed` files under `the dbt project of build '<id>'`: the checkout's dbt files are not the copy the bundle packs. Or it says the bundle packs no dbt project for a dbt build (a bundle made before `main`), or that the checkout cannot be found (the checkout path the plan recorded is gone or, *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* the bundle was copied without its `.provenance.json`). Nothing was applied, and the dbt runner raises the same event if a file changes after this check | Restore the files, or run `fluid bundle` and `fluid plan` again to bind them as they are. Apply in the checkout path the plan was made in. See [The dbt project](../cli/apply.md#the-dbt-project) |
| `dbt-project-changed` | *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* A plan made from a contract file: a file of a dbt build's project changed, was added or was removed since `fluid plan` bound it (the message names the files), or `plan.json` records a project for a build that is not a dbt build of its contract. The dbt runner raises the same event if a file changes after the check | Re-run `fluid plan` to bind the files as they are now, or restore them. Do not bypass with `--no-verify-plan-binding` to run dbt code nobody reviewed |
| `dbt-project-missing` | *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The project the plan binds is not where the build runs it, or the contract file the plan recorded is gone, so there is no checkout to compare with | Run `fluid apply` in the checkout `fluid plan` ran in, or restore the project |
| `dbt-project-unbound` | *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan` could not bind a dbt build's project (the message gives the reason), the plan was made by an older fluid for a contract with a dbt build, or the build has no `id` | Fix what the message names, re-run `fluid plan` where the project is, and apply that plan |
| `packet-mismatch` | *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* The bundle file is not the one the plan was made from, though its `bundleDigest` matches: it was rebuilt with another `--env` or `SOURCE_DATE_EPOCH` | Apply the bundle the plan was made from, or run `fluid plan` on this one |
| `packet-missing` | *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* A plan bound to a bundle records no `packetDigest`: `fluid plan` 0.32.0 or earlier made it (a plan edited by hand is refused as `plan-tamper`) | Run `fluid plan` on the bundle again |
| `plan-tamper` | The plan's `planDigest` disagrees with the recomputed digest: `plan.json` was edited between plan and apply (a missing or empty `planDigest` is treated the same). *(since 0.56.0)* A `contentDigest` that disagrees is refused the same way | Do not hand-edit `plan.json`; regenerate it with `fluid plan` |
| `bundle-missing` | The plan carries a `bundleDigest` but no bundle was supplied or found. The gate fails closed rather than skipping | Pass `--bundle <path-to-tgz>` or restore the sibling `.tgz` |
| `bundle-manifest-missing`, `bundle-manifest-invalid` | The tgz has no `MANIFEST.json`, or its per-file SHAs or merkle root do not verify (a truncated or corrupted archive) | Re-run `fluid bundle --format tgz` |
| `bundle-merkle-mismatch` | The merkle root recomputed from the bundle's bytes disagrees with the root declared in its `MANIFEST.json` | Rebuild the bundle; treat it as possible tampering |
| `binding-mode-missing`, `binding-mode-invalid`, `binding-mode-mismatch` | The plan's `bindingMode` is absent, is neither `bound` nor `raw`, or contradicts the presence of `bundleDigest` (for example `bundleDigest` stripped to dodge the bundle check) | Regenerate through `fluid plan`: the plan came from an older CLI or was edited |

*(since 0.31.0, [forge-cli #898](https://github.com/Agenticstiger/forge-cli/pull/898))* A plan made with `fluid plan --tofu` adds five more, each the event `apply_plan_digest_<kind>` with `-` written as `_`:

| `kind` | Diagnosis | Fix |
|---|---|---|
| `tofu-plan-invalid` | The `opentofuPlan` record in `plan.json` is malformed | Re-run `fluid plan --tofu` |
| `tofu-plan-missing` | The saved plan (`plan.tfplan`) is not next to `plan.json` | Keep the plan's files together; in CI pass every file `fluid plan --tofu` wrote as artifacts |
| `tofu-plan-mismatch` | The saved plan's sha256 differs from the one `plan.json` binds: it is not the plan that was reviewed | Re-run `fluid plan --tofu` and approve the new plan |
| `tofu-plan-target` | The plan was made for another provider or another state. From `main`, also for another state backend configuration | Apply with the same `--state-backend` and work directory, or re-plan |
| `tofu-plan-stale` | The state changed after the plan was made, so applying it would not do what it showed. Nothing was applied | Re-run `fluid plan --tofu`, review it, apply that plan |

*(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* Seven more, for the target and the lock of a saved plan:

| `kind` | Diagnosis | Fix |
|---|---|---|
| `tofu-plan-target-mismatch` | The account, project, region or host the plan was made for is not the one this apply reaches | Apply with the credentials and region the plan was made for, or re-plan for this target |
| `tofu-plan-target-unverified` | The plan is bound to a field this run cannot read, such as the AWS account without `boto3` or credentials | Give this run what the plan's runner had, or re-plan |
| `tofu-plan-target-missing` | The plan records no target, as one made by `fluid plan --tofu` 0.32.0 or earlier | Re-run `fluid plan --tofu` |
| `tofu-plan-toolchain` | Another `tofu` or provider version than the plan's | Apply with the versions the plan was made with, or re-plan here |
| `tofu-plan-lock-missing` | The plan's `<stem>.terraform.lock.hcl` is not next to `plan.json` | Pass it on with the plan's other files |
| `tofu-plan-lock-mismatch` | The lock's sha256 differs from the one `plan.json` binds | Pass on the lock written with the plan |
| `tofu-plan-state-missing` | The plan was made against existing state and this run finds none there, as with existing local state on another runner | Apply in the workspace the plan was made in, or use a state backend both runners reach. With a remote backend, check its credentials and key |

See [Applying a saved OpenTofu plan](../cli/apply.md#applying-a-saved-opentofu-plan).

::: warning `--no-verify-plan-binding` is a disaster-recovery hatch, not a fix
When the bundle is unrecoverable, `fluid apply --no-verify-plan-binding` skips the verification and logs at WARNING so the audit trail records it. If you reach for it during routine operations, regenerate the bundle and plan pair instead.
:::

### Environment, mode and plan-file errors

| Event | Diagnosis | Fix |
|---|---|---|
| `bundle_env_mismatch` | A bundle is built for one env and is never re-overlaid. A later stage was asked for another `--env` | Rebuild with `fluid bundle <contract> --env <env> --format tgz`, or pass the env the bundle was built for |
| `apply_env_differs_from_plan` | *(since 0.45.0)* A plan records the env it was made for, and `fluid apply` was given a different `--env` | Apply with the planned `--env` (or without `--env`), or plan again with the one meant |
| `apply_build_id_requires_build_mode` | `--build-id` selects which build runs, and the mode (for example `dry-run`) runs none | Use `--mode amend-and-build` or `replace-and-build`, or drop `--build-id` |
| `apply_build_identifier_invalid` | *(since 0.27.0, [forge-cli #803](https://github.com/Agenticstiger/forge-cli/pull/803))* A build mode, and an `id` or `builds[].id` the build phase cannot use. It must start with a letter or `_`, use only letters, digits, `_`, `.` and `-`, and be at most 128 characters; the schema accepts more, so `fluid validate` passes it. Nothing is applied | Rename the id and apply again. See [Build ids](../cli/apply.md#build-ids) for what a rename resets |
| `apply_build_id_not_found` | *(since 0.27.0, [forge-cli #808](https://github.com/Agenticstiger/forge-cli/pull/808))* A build mode was given a `--build-id` that matches none of the contract's `builds[].id`. Ids match exactly, case and spaces included. Nothing is applied | Pass one of the ids the error lists as `available`, or drop `--build-id` to run every build. See [Build ids](../cli/apply.md#build-ids) |
| `apply_mixed_providers` | *(since 0.56.0)* `fluid plan` or `fluid apply` on a contract with a cloud expose beside a local one. One apply uses one provider, and the local one wrote the cloud table as a file and exited `0` | Apply the cloud part with `--provider <cloud>`, and move the local exposes to a contract of their own. A `data_profile` expose can stay. `--mode amend-and-build` and `replace-and-build` are not refused. |
| `local_target_exists` | *(since 0.56.0)* `fluid apply --mode create-only` found a local CSV or Parquet file that is there already. Nothing is written. It overwrote the file before | Use `--mode amend` to write the files again |
| `generate_iac_contract_invalid` | *(since 0.56.0)* `fluid generate iac` checks the schema first: a misspelled field was left out of the module without a word. A version before 0.7 is `contract_version_unsupported` | Run `fluid validate` and fix what it names. If you applied a module made from such a contract, read the upgrade notes before the next `tofu apply`, which can revoke grants |
| `apply_plan_unreadable` | The plan file is missing, is not JSON, or is truncated | Regenerate it with `fluid plan --out` |
| `apply_plan_mode_mismatch` | The plan was made for a different `--mode` than apply was given | Re-run `fluid plan --mode <mode>` with the mode you will apply |
| `apply_contract_invalid` | *(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714))* The contract, or the contract a `plan.json` embeds, is not valid against its schema; the `errors:` line lists why. `fluid apply` checks it on both engines and in every mode, so a cloud or build apply that used to exit 0 on such a contract now stops here | Run `fluid validate <contract> --env <env>`, fix what it reports, and apply again. No flag skips the check. See [Contract validation](../cli/apply.md#contract-validation) |
| `contract_version_unsupported` | The contract's `fluidVersion` is below 0.7. *(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714))* `fluid apply` raises it on both engines and in every mode | Migrate the contract to a 0.7.x schema |
| `apply_plan_missing_contract` | *(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714))* The `plan.json` embeds no contract, so there is nothing to validate. Refused with or without `--no-verify-plan-binding`; such a plan used to run its actions unchecked on the native engine | Re-run `fluid plan <contract> --out <plan>.json` and apply the new plan |
| `contract_tests_baseline_missing`, `contract_tests_bad_baseline` | `fluid contract-tests --baseline` names a file that does not exist, or whose content is not a baseline | Create one with `fluid contract-tests <contract> --write-baseline baseline.schema.json` |

### The federation check

See [Federated upstreams](../concepts/federation.md).

**Symptom:** the apply log has `apply_consumes_drift` and the apply carried on.

The check for a `consumes[]` entry that names an `upstreamWorkspace` is advisory: it warns and applies anyway.

```text
apply_consumes_drift: 1 federated consumes[] entry could not be confirmed in sync (1 drift). Applying anyway. Details: {...}
```

The `Details` JSON lists each violation with a `violation_kind` (`drift`, `unreachable`, `unpinned`, `unknown-workspace` or `not-wired`), plus `counts_by_kind`, `drift_count` and `unreachable_count`. A `federation_gate_error` line means the validator itself failed and the pins were not checked. To block a pipeline on this, match `apply_consumes_drift` in the apply log; the exit code does not change. The upstream fetch is bounded by `FLUID_FEDERATION_TIMEOUT_SECONDS` (default 30) and uses the `git` binary. `--no-verify-federation` silences the check.

### Apply data-loss gate

**Symptom:** apply aborts and tells you to re-run with `--allow-data-loss`.

| Situation | Diagnosis | Fix |
|---|---|---|
| `--mode replace` or `replace-and-build` outside `dev`, or the target has rows | Replace modes need an explicit `--allow-data-loss` | Confirm the target should be rebuilt, then re-run with the flag. Do not count on [`fluid rollback`](../cli/rollback.md) as the way back: no apply takes a snapshot, and the gate prints `NO SNAPSHOT WILL BE TAKEN`. Back the target up first |
| *(since 0.56.0)* Apply stops naming a BigQuery table and columns | The live table has columns the contract does not name, for example because a dbt model writes more. Through 0.55.0 the apply dropped them without a word | Look first with `fluid apply --mode dry-run`. Name the columns in the contract to keep them; `--allow-data-loss` lets the drop through |
| OpenTofu apply blocked with an `opentofu_data_loss_gate` event | The IaC plan wants to destroy resources that hold data | The same override. The bypass logs a WARNING and an `opentofu_destructive_gate_override` event; search for that tag when auditing who overrode the gate |

## State and region errors

See [OpenTofu state](../concepts/state.md) for how the key and the move work.

**Symptom:** `fluid apply` stops before `tofu apply` with a state or region error.

Remote OpenTofu state is keyed per contract and provider. See [Environment variables](./environment-variables.md#apply-state-and-opentofu) for the key layout. The first apply after upgrading to a release with per-provider keys moves state from `fluid/<id>/terraform.tfstate` to `fluid/<id>/<provider>/terraform.tfstate` when the old key holds this provider's resources, prints a `state move:` line, and leaves the old object where it was. `--dry-run` never moves state, and `fluid diff` and `fluid verify --state-drift` read the old key while a move is pending.

| Event | Diagnosis | Fix |
|---|---|---|
| `state_shared_with_another_provider` | The remote key does not name this provider and already holds another cloud's resources, so a plan would read them as orphans to destroy | Give each provider its own state: a key that names the provider in `--state-backend` (for example `fluid/<id>/<provider>/terraform.tfstate`), or a bucket-only `FLUID_STATE_BACKEND` |
| `state_migration_ambiguous` | The old key holds a state of two clouds, or of a provider no plugin emits, and the new key holds none, so nothing was moved | Move it yourself (`tofu init -migrate-state` from a directory configured with the old key), or name the key this apply should use |
| `state_migration_raced` | The new key received a different state while this apply was about to move the old one there | Nothing was moved. Re-run once the other job has finished |
| `state_migration_failed` | `tofu init` could not initialise on the old key, or `-force-copy` could not copy | Read the tail of the message for the OpenTofu error (credentials, bucket access); fix it and re-run |
| `state_migration_unverified` | After the copy, the new key holds different resources than the old one. The old object is untouched | Compare the two states before re-running |
| `state_migration_probe_failed` | The old key could not be read | Check access to the bucket and the key named in the message |
| `state_env_owner_unknown` | *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* The run's environment has no state yet, and state written before environments had locations of their own exists | Answer once, from a terminal, with `fluid plan <contract> --tofu --env <env> --state-owner-env <answer>` (and the same `--state-backend`, if the run passes one): see [State kept without an environment](../concepts/state.md#state-kept-without-an-environment) |
| `state_env_shared_undeclared` | *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* The answer claims the shared state (`fluid/terraform.tfstate`, or a GCS bucket's root) for the environment, and a plan of this contract against it would delete or replace resources: they are another contract's, another environment's, or ones this contract removed. The message gives a count, never a resource, and nothing was copied | If none of it is this environment's, answer `default`. If it is, but the contract changed since it was last applied, check out the version applied last, answer with the environment, then apply the new version. If it belongs to another environment, answer with that name. If only part of it is this environment's, move that part with `tofu state pull`, `tofu state mv -state-out` and `tofu state push`: see [The shared key](../concepts/state.md#the-shared-key) |
| `state_env_shared_unchecked` | *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* The plan of this contract against the shared state could not be run, so nothing was copied. The message gives the plan's exit code, not what `tofu` printed | Run the command the first suggestion prints to see what `tofu` says, fix that, and run this again, or answer with one of the ways out of `state_env_shared_undeclared`: see [The shared key](../concepts/state.md#the-shared-key) |
| `state_env_owner_taken` | *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* The answer claims local state that another environment already holds a copy of | Answer with the environment that holds it, which the message names |
| `state_env_workspace_unmoved` | *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* A `TF_WORKSPACE` state with no environment exists, and forge does not move it | If it is this environment's, move it under the environment's directory, which the message names. If not, run with `--state-owner-env default` until this environment has resources |
| `apply_state_env_invalid` | *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* The environment name cannot be one segment of a state location, or `--state-owner-env` differs from `--env` only in case | Rename the environment in its overlay file and in `--env`, or pass the answer exactly as `--env` spells it |
| `opentofu_region_moved` | State holds this contract's resources in a region other than the one the bindings now name. Applying would create them again and leave the originals unmanaged | If they should stay, set the binding's `location.region` to the region the error names. If they should move, empty and remove them there first (`tofu destroy` in the state directory named, with `AWS_REGION` set to the old region), then apply again |
| `same_object_destroyed` | *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* The plan can destroy a Lake Formation grant, tag association or filter at one address while another declares it, or does not show which address it belongs to. Nothing is applied | For `fluid apply plan.json`, make the plan again with `fluid plan --tofu`. Otherwise revoke in Lake Formation what the contract does not give, take the address the contract no longer declares out of the state with `tofu state rm`, and run again. Steps: [Lake Formation resources with a new address](../cli/apply.md#lake-formation-resources-with-a-new-address) |
| `iceberg_catalog_move_blocked` | *(since 0.20.0, [forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707), [forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709) and [forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710))* An Iceberg expose's `location.catalog` names a catalog an earlier release did not honour, and state still holds what that release created for it: a Glue database on AWS, and the Glue table when the expose names one, or an EXTERNAL VOLUME on Snowflake. The Snowflake volume is named per contract, so it may instead have served a Snowflake-managed Iceberg expose that this change removed or moved to another catalog; the message names both causes. The plan would destroy them, and destroying a Glue database deletes every table in it | Run the `tofu -chdir=<module directory> state rm <address>` commands the error prints, which change nothing in the cloud, then apply again. Do not pass `--allow-data-loss`. If the table belongs in Glue or in Snowflake's own catalog, remove `location.catalog` instead. Steps: [Upgrading an AWS contract that names another catalog](./source-aligned-acquisition.md#upgrading-an-aws-contract-that-names-another-catalog), [Upgrading a Snowflake contract that names another catalog](./source-aligned-acquisition.md#upgrading-a-snowflake-contract-that-names-another-catalog) |
| `iceberg_catalog_move_probe_skipped` (WARNING) | *(since 0.20.0, [forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709))* The catalog-move guard could not read the state, or its check failed, so the apply went on without it. The `reason` field says why | If the plan then destroys Glue resources or an EXTERNAL VOLUME of the exposes the warning names, stop: release them with `tofu state rm` and apply again, rather than passing `--allow-data-loss` to the data-loss gate |

## Contract load and overlay errors

**Symptom:** `ERR_CONTRACT_LOAD_FAILED`, or `❌ Validation error: contract_load_failed`. The CLI's suggestions for this code are generic (check the YAML, the encoding); read the `error:` line, which names the real cause.

| What the `error:` line says | Diagnosis | Fix |
|---|---|---|
| `... escapes the ref root ...` | A `$ref` names a file outside the contract's own directory tree. Since 0.18.0 a `$ref` may only name a file inside the **ref root**; URL refs, absolute paths and `..` or symlink escapes are refused | Move the fragment inside the contract's tree, or set `FLUID_REF_ROOT` to the shared directory. See [Composing a contract with `$ref`](../concepts/contract-refs.md) |
| `overlay_declared_but_missing` | `--env <env>` was given, no overlay for it exists, and the workspace's `expected-environments` declares that env for this product. The base contract would be used as if it were that env | Add `overlays/<env>.yaml`, or remove the env from `expected-environments` |
| `overlay_not_found` (a warning) | `--env <env>` matched no overlay and nothing declares it, so the base contract is used unchanged | Add the overlay, or pass an env that exists |
| `Failed to parse ...: YAML input is over the 5242880-byte safety cap`, `... has more than 50 alias references`, `... nests more than 128 levels deep`, `... YAML aliases expand this document from <n> to <m> nodes`, `... YAML aliases repeat <n> characters of text` | The file trips one of the [YAML limits](../cli/validate.md#yaml-limits). *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* The depth limit and both expansion limits are new, and ODCS and ODPS files are now read through all of them | Write the repeated blocks out instead of reusing them through anchors. A file this large, deep or repetitive is usually generated, so fix what generates it |
| `OAS-REF-EXTERNAL` in `fluid validate` | A bundled OpenAPI fragment has a `$ref` that leaves the document | Inline the referenced schema into the fragment |

## Builds and masking

**Symptom:** an acquisition or embedded-SQL build failed, or refused to start.

Build refusals print as three lines under the build (`what`, `why: ...`, `fix: ...`) and fail the build; the typed class is in the log as `embedded_sql_io_refused ... code=<Class>`.

| Class or code | Diagnosis | Fix |
|---|---|---|
| `ConsumesResolutionError` | A `consumes[]` entry cannot be bound to a relation the SQL can read | Read the `why` and `fix`. Or bind the input by hand with a `builds[].properties.parameters.inputs` entry of the name the `fix` gives; that entry wins over the `consumes` one |
| `UnreadableBindingError` | The upstream expose resolved, but to a binding this engine cannot read | Land the upstream where the engine can read it, or bind the input by hand |
| `EmbeddedSqlLandingError` | The build's own expose names a landing the embedded-SQL path will not perform | Change the expose's binding, or use an acquisition build |
| `MaskingNotAppliedError` | The expose declares `policy.privacy.masking`, and the embedded-SQL landing does not apply masking, so it refuses rather than land the column as the SQL returns it | Land through the DuckDB acquisition path, which applies masking. *(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* The fix names an acquisition build on DuckDB, the default `fluid apply`, which checks the masked columns of what it writes, or removing the rule. *(since 0.56.0)* It advises removing the rule only if the columns are not sensitive |
| `EmbeddedSqlSovereigntyError` | A BigQuery read or landing the contract's `sovereignty` block does not allow | Move the binding to an allowed region, or change the policy |
| `masking_strategy_unsupported` | `strategy: k_anonymity` cannot be applied per column | Use `mask`, `hash`, `tokenize` or `encrypt` |
| `masking_secret_missing` | The salt or key variable the rule names is unset, empty, too short or not decodable | Set `FLUID_PII_HASH_SECRET` (16 bytes or more), `FLUID_PII_TOKENIZATION_KEY` (32 bytes or more) or `FLUID_PII_ENCRYPTION_SECRET_KEY` (base64 of a 16, 24 or 32 byte key) on the runner, or the variable the rule names, which must start with `FLUID_PII_`. *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Set it in the runner's shell or CI environment: a project `.env` is skipped for `FLUID_PII_*`. The text does not say which condition failed.  |
| `masking_column_missing`, `masking_type_incompatible` | A rule names a column the landed data lacks, or the contract declares a masked column with a type a treated value cannot have | Declare a masked column as a string type |
| `masking_policy_invalid`, `masking_dependency_missing` | A rule the runner cannot apply, or DuckDB installed without numpy | Read the message, which names columns and variable names, never values |
| `ObjectStoreEndpointError` | An `AWS_ENDPOINT_URL` override is set, but DuckDB could not be pointed at it, so reads and writes would have gone to AWS | Fix the endpoint value, or unset the override |
| `DuckDBSandboxError`, or `Cannot change configuration option ...` | Contract SQL tried to read or write outside the sandbox, fetch a URL, or change a DuckDB setting (0.18.0) | Allow the directory with `FLUID_DUCKDB_ALLOWED_DIRS`, land remote data with an acquisition build, or remove the `SET` or `PRAGMA`. See the [DuckDB sandbox](./duckdb-sandbox.md) |

Treated columns land as strings, and `fluid verify` fails a masked column that landed in cleartext.

### Build and run failures

Work the run-record surface under the state root (`./.fluid` by default; override with `--state-root`):

```bash
fluid runs status <product_id> --last 5             # recent runs of a product
fluid runs status <product_id> --build <build_id>   # pin a specific build
fluid runs logs <product_id> --component build      # component: build|infra|server|worker|dlq
fluid runs logs <product_id> --run-id <id> --grep ERROR --limit 200
fluid runs diff <product_id> --build <b> --run-a <baseline> --run-b <comparison>
```

`--run-id` applies to the `dlq` component only, and `dlq` returns nothing without it. `--grep` is a case-sensitive literal substring, not a regular expression. `runs diff` compares counts and states of two runs; it does not compare columns or schemas, so it cannot show that a column was added. All three verbs accept `--json`; see [`fluid runs`](../cli/runs.md).

### A pre-land hook cannot start, or no hook runs

*(since 0.49.0, [forge-cli #1281](https://github.com/Agenticstiger/forge-cli/pull/1281))* Only an acquisition build on the `duckdb` engine starts the hooks that `properties.preLand` names (`dlp_scan`, `tokenize_pii`). Two refusals keep a build from landing rows without a scan it asked for.

**`pre_land_hook_cannot_start`.** A build that names a hook that cannot start exits `1` and lands nothing. The error names the hook and the reason. Through 0.48.0 the hook was skipped with a debug line, and the build landed with exit `0` and no scan. The two common causes:

- **The key is set only in a project `.env`.** `FLUID_PII_TOKENIZATION_KEY` is protected, so a project `.env` cannot set it. Set it in the shell or CI environment, or in the file named by `FLUID_SECRETS_FILE`. See [What a project's `.env` may set](./project-dotenv-trust.md).
- **The key is not UTF-8 text.** Use a hex or base64 string.

The `tokenize_pii` hook reads its key once, when it starts, so a hook no longer depends on another hook's key: a missing key stops `tokenize_pii` and no longer takes `dlp_scan` down with it.

*(since 0.56.0)* `tokenize_pii` only scans: it names the columns that look like PII, and the rows land as they are. It now runs that scan without `dlp_scan` beside it. To land a column masked, declare `policy.privacy.masking`. If you relied on the hook to replace values, look at what the build landed. `fluid verify` shows what a scan found, as notes that change no exit code. `emit_lineage_input` in `preLand` does nothing, and now draws a warning.

**`contract_pre_land_hooks_unsupported`.** `fluid validate`, `fluid plan` and `fluid apply` refuse a build on any engine but `duckdb`, or a `duckdb` build that is not an acquisition build, that names `properties.preLand`. The message names the build, the hooks and the runner. Through 0.48.0 the names were ignored there, so a contract that asked for `dlp_scan` on such a build landed its rows with no scan and said nothing. Run the build on the `duckdb` engine as an acquisition build, or remove `preLand` once no hook should run.

**A scan that fails after landing.** A hook that fails over the landed sample of a stream, or a stream that cannot be read back for it, is a warning with the class of the error. The run record carries `facets.pii_scan_failures`: for each stream, the hook (or null) and the class of the error, with `*` when the whole scan failed. The run still succeeds, because the rows are landed and the scan is a check after landing. A run whose scan did not run no longer looks like a run that found nothing.

### A local Iceberg publish is refused

*(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* **Symptom:** `fluid validate`, `fluid plan` or `fluid apply` stops on an expose bound to `platform: local` with `format: iceberg`, or `fluid apply` prints `expose 'loans': Iceberg table iceberg.loans cannot be published; nothing was written`.

Read the sentence after `The local writer cannot publish it:`, or the `why` and `fix` lines: each names one thing to change. [What is refused](../providers/local.md#what-is-refused) lists every message. Two need a note here:

- `the catalogue at <uri> did not say whether the commit landed`: the table may or may not have changed. Read the table, then run `fluid apply` again. Each apply replaces the table's rows with the landed file, so running it again leaves the same rows.
- `this catalogue needs credentials, and the local writer sends none yet`: the local writer sends no credential to a catalogue. Use a catalogue that accepts the publish without a login, or write the table with a Spark build on `runtime: local`.

### Cursor rewind and replay-pending markers

**Symptom:** a file appears at `.fluid/<product_id>/runtime/replay-pending.json`.

An upstream source-aligned product's cursor moved backward (a reprocess), and the runners marked every downstream product that `consumes[]` it as dirty, so a downstream does not go silently stale. The marker records what happened:

```json
{
  "upstream_product_id": "bronze.crm.customers",
  "upstream_build_id": "main_build",
  "upstream_stream": "customers",
  "old_cursor_value": "2026-04-30T00:00:00Z",
  "new_cursor_value": "2026-04-15T00:00:00Z",
  "detected_at": "2026-05-02T12:30:00Z",
  "reason": "upstream cursor rewound from '2026-04-30T00:00:00Z' to '2026-04-15T00:00:00Z'"
}
```

**Fix:** re-run the marked downstream product's build so it re-reads the rewound window, then delete the marker file. Leaving it does not affect execution, but you lose the signal for the next rewind.

## Publishing to the Command Center

See [The Command Center](../concepts/command-center.md) for configuration and organization selection.

**Symptom:** `fluid publish --target fluid-command-center` fails, including with `--dry-run` or `--verify-only`.

| `error_code` | Diagnosis | Fix |
|---|---|---|
| `cc_credential_missing` | No credential is configured, and publish will not call the Command Center anonymously | Set `FLUID_API_KEY` (or `FLUID_BEARER_TOKEN` for a bearer-auth catalog) |
| `cc_organization_unresolved` | No organization id is configured, and the credential belongs to no organization or several, or the organization list could not be read | `export FLUID_CC_ORG_ID=<organization id>`, or set `catalogs.fluid-command-center.organization_id` in the FLUID config |
| `cc_organization_id_blank` | `FLUID_CC_ORG_ID` is set but empty, usually an unset CI parameter. The CLI refuses to fall back, so one estate's products do not land in whichever organization the key belongs to | Set it, or unset the variable to use the fallback on purpose |

The organization comes from `organization_id`, else `FLUID_CC_ORG_ID`; with neither, a configured `organization` slug is matched against the Command Center's organization list; failing that, the credential's only organization. Products publish private unless the contract is classified `public`. For `fluid apply` run reports, see [Environment variables](./environment-variables.md#command-center).

## Generated artifacts and schedules

| Event | Diagnosis | Fix |
|---|---|---|
| `generated_path_outside_output_dir` | A contract field that becomes a file name (for example `builds[].properties.stages[].name`) contains a path separator or `..` | Rename the field |
| `generated_path_collision` | Two generated files would resolve to the same path, so one would overwrite the other | Make the two names distinct |
| `generate_artifacts_skip_schedule_no_engine`, `..._engine_none`, `..._unreadable` | `fluid generate artifacts` skipped schedule artifacts because the contract has no `orchestration.engine` and no build with `execution.trigger.schedule`, the engine is `none`, or the file could not be read | Add the engine or a scheduled build if you want DAGs. *(since 0.34.0, [forge-cli #1018](https://github.com/Agenticstiger/forge-cli/pull/1018))* A Spark stream that declares `execution.retries` counts as a scheduled build |
| `odps_lf_version_unsupported`, `odps_bitol_version_unsupported`, `odcs_version_unsupported` (exit 2) | *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* `fluid generate artifacts` or `fluid ship` was asked for a version no exporter writes, by `--odps-lf-version`, `--odps-bitol-version`, `--odcs-version` or an `ODPS_VERSION` or `ODPS_API_VERSION` pin. Nothing was read, cleared or written. The message lists the versions that standard does write | Pass one of them, or remove the pin. `ODPS_VERSION=4.0` and `ODPS_API_VERSION=v1.2.0` were ignored with a log warning through 0.52.x. See [Standard versions](../cli/generate-artifacts.md#standard-versions) |
| `column-type`, `snowflake-column-names-collide` (the kinds of an `unsupported_binding` error) | *(since 0.53.0, [forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405), [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* A Snowflake table declares a column type Snowflake has no type for (`bignumeric`, `bit`, `interval`, `hll`), a length or fractional-second count its type cannot take, or two columns that differ only by case (`loan_id` and `LOAN_ID`). `fluid validate`, `fluid generate iac` and `fluid apply` refuse it | Declare the type the message names, or keep one of the two columns. See [Snowflake checks](../cli/validate.md#snowflake-checks) |
| `snowflake-role-missing`, `snowflake-column-guard` (the kinds of an `opentofu_plan_failed` error) | *(since 0.53.0, [forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404), [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* A Snowflake plan stopped before any change: `SHOW ROLES` lists no role of the exact name a grant, column restriction or row filter names, or a table the module created earlier holds a lower case column that the module now writes in upper case | Create the role or correct its name. For the column, run the `ALTER TABLE ... RENAME COLUMN` statements the message prints, once, then apply again. See [Snowflake: what the plan reads from the account](../cli/plan.md#snowflake-what-the-plan-reads-from-the-account) |
| `snowflake-name-collision`, `aws-name-collision`, `gcp-name-collision` (kinds of an `unsupported_binding` error) | *(since 0.56.0)* Two objects of one contract would have one OpenTofu address, because every sign but a letter, digit or `_` becomes `_`, so one would replace the other. `fluid validate`, `plan`, `apply` and `generate iac` stop | Rename the new one, or give it a product of its own. For two that are older, read the message: only one of them was created |
| `generate_artifacts_failed` | `fluid generate artifacts` stopped on one generator. The `emit_key` line names it (`schedule`, for example, when `--env` is not a plain env name) | Read the `error` line and fix the input it names; see [`fluid generate artifacts`](../cli/generate-artifacts.md) |
| `generate_schedule_invalid_schedule` (exit 2) | `fluid generate schedule` could not render the scheduled DAG from the contract's schedule or env | Read the `error` line; see [`fluid generate`](../cli/generate.md) |
| `... is not a five-field cron expression ...`, or `... is not an IANA zone` (exit 1) | *(since 0.56.0)* A schedule or timezone of `orchestration` that cannot be read. It used to run every night, or to fail in the scheduler | Write a cron of five fields, a preset or `manual`, and an IANA zone. See [Schedules of hand-declared tasks](./airflow.md#schedules-of-hand-declared-tasks) |
| `... is the schedule of the contract ...` (exit 1) | *(since 0.56.0)* Another contract's file or DAG id is in the way | Follow the message: another folder, another id, `--dag-id`, or delete the file of a renamed contract. See [Names of files and DAGs](./airflow.md#names-of-files-and-dags) |
| `generate_airflow_file_not_forges`, or `scaffold_composer_failed` saying this command did not write the file | *(since 0.56.0)* A DAG file forge did not write is at that name. A script that relied on overwriting it now fails | Move the file, or add `--force` |
| `The dagster scheduler starts no builds ...` (or `prefect`), or `Nothing says when these builds run`, or `The orchestration section names no tasks` | Dagster and Prefect run `orchestration.tasks`, not builds | Generate for Airflow, or have your job run `fluid apply --mode amend-and-build --build-id <build>` |
| `... scheduler has no code for that as it is written` | *(since 0.56.0)* `fluid export --engine dagster` or `prefect` refuses a task it left out, or ran as nothing, before | Use one of the [listed operations](./airflow.md#dagster-and-prefect), generate for Airflow, or remove the task |
| `dbt_tests_refusing_overwrite` | `fluid generate dbt-tests --out` names an existing file that lacks fluid's managed-by header, so it is not overwritten | Delete the file, or pass a different `--out` |
| `refusing_to_overwrite_existing_file_pass_force_to_override` (exit 2) | `fluid scaffold-ide` would overwrite a file that exists | Pass `--force`; see [`fluid scaffold-ide`](../cli/scaffold-ide.md) |
| `principal-placeholder` (the kind of an `unsupported_binding` error) | On a `gcp` binding, a principal is a placeholder (a reserved top-level domain) or is not an IAM member and `binding.principals` does not map it | Map it in `binding.principals` to a real group or service account, or write the IAM member in `accessPolicy`; see [`fluid generate iac`](../cli/generate-iac.md) |
| `mwaa-environment-not-emitted` (the kind of an `unsupported_binding` error) | *(since 0.20.0, [forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715))* An `aws` contract with `orchestration.engine: airflow` and an `orchestration.schedule` asks for an MWAA environment, which the OpenTofu module cannot create: it needs a VPC network the contract does not carry. `fluid apply` and `fluid generate iac` stop before anything is applied; the apply used to report success with no environment | *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* To schedule without an MWAA environment from forge, run the product from a scheduler you run (`fluid generate schedule` writes Airflow DAGs for scheduled builds, and Dagster or Prefect files for `orchestration.tasks`), or on a CI cadence with `fluid apply --mode amend-and-build`, and remove `orchestration.schedule`. To keep Airflow, run the DAGs on an MWAA environment you own and drop `orchestration.schedule`. Through 0.51.x the way out was to set `orchestration.engine: none` and keep the schedule, which is now refused with `AwsScheduleRunsNoBuildError`. See [Scheduling on AWS](../providers/aws.md#scheduling-on-aws) |
| `AwsScheduleRunsNoBuildError` | *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* An `aws` contract asks AWS to run the product on a schedule or event: `orchestration.schedule` with `orchestration.engine: none` or no engine, `orchestration.triggers` with any engine, or `orchestration.engine: step-functions`. forge deploys nothing on AWS that runs a product's builds, so `fluid plan`, `fluid generate iac`, `fluid diff` and `fluid apply` refuse it (a contract with no engine, or with `step-functions`, which the schema does not accept, stops at the schema check in `fluid plan` and `fluid apply` first) | Run the product from a scheduler you run (`fluid generate schedule` writes Airflow DAGs for scheduled builds, and Dagster or Prefect files for `orchestration.tasks`) or on a CI cadence with `fluid apply --mode amend-and-build`, and remove `orchestration.schedule` or `orchestration.triggers`, or change the engine. See [Scheduling without Airflow](../providers/aws.md#scheduling-without-airflow) |
| `aws-governance-unmapped`, `gcp-governance-unmapped` (the kinds of an `unsupported_binding` error) | *(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* An `aws` or `gcp` expose declares `policy.privacy.rowLevelPolicy`, which no AWS or GCP emitter reads, so the table would be readable without the row-level restriction the contract promises | Write the rule as `policy.authz.rowFilters`, which BigQuery tables (row access policies) and AWS Glue tables (Lake Formation data cells filters, which need `governance.lakeFormation` grants) enforce. See [`fluid generate iac`](../cli/generate-iac.md) |
| `aws-op-missing-fields` (the kind of an `unsupported_binding` error) | *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* A planned AWS operation (`lambda.ensure_function`, `lambda.add_permission`, `lambda.create_event_source_mapping`, `eventbridge.ensure_schedule`, `eventbridge.ensure_rule` or `s3.ensure_notification`) lacks a field it needs. Before this release the operation was left out of the module | Read the operation and the field names in the error, and add what they name to the contract |
| `aws_planned_op_not_emitted`, `aws_orchestration_task_not_emitted`, `planned_op_not_emitted` (WARNING) | *(since 0.20.0, [forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715))* The AWS planner planned an operation the OpenTofu module has no resource for, and the apply goes on without it. The line names the operation and its id | Read which operation it is in [Planned operations the module does not create](../providers/aws.md#planned-operations-the-module-does-not-create), and provision it another way if you need it |
| `schedule_sync_dags_dir_not_product_scoped` (exit 2) | `fluid schedule-sync` defaults to `--delete-scope product`, which mirrors each top-level directory of `--dags-dir` and never deletes another product's DAGs. The directory has loose files | Put the files in `<dags-dir>/<product-id>/`. `fluid generate artifacts` does; for `fluid generate schedule` use `-o <dags-dir>/<product-id>/`. Or pass `--delete-scope none` to copy without deleting |
| `lakeformation-grant-columns` | A Lake Formation grant gives a principal read access, but the contract's column restrictions let it read no column | Remove the grant, or allow the principal at least one column in `policy.authz.columnRestrictions` |
| `lakeformation-shared-table`, `lakeformation-name-collision` (kinds of an `unsupported_binding` error) | *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* Two exposes are on one Glue table, or two names fold to one key of the module, and `governance.lakeFormation` is on one of them or both | Declare the table in one expose, or rename one of the two. See [Two exposes on one table](../providers/aws.md#two-exposes-on-one-table) |
| `generate_iac_aws_account_required` | `fluid generate iac` for AWS needs the account id and does not look it up | Set `AWS_ACCOUNT_ID`. `fluid apply` resolves the account itself |

## Secrets and credentials

| Symptom | Diagnosis | Fix |
|---|---|---|
| `SecretResolutionError` from `fluid secrets login` or `rotate` | No value arrived on stdin and the prompt was cancelled | Pipe the value: `printf '%s' "$VALUE" \| fluid secrets login <ref>`. Values are read from stdin or an interactive prompt, never from argv |
| `env://NAME did not resolve`, with `environment variable NAME is not set` | A contract's `secretRef: env://NAME` names a variable that is not set on the runner | Set `NAME` in the pipeline's environment |
| `<reference> cannot resolve, because the <scheme>:// scheme is not enabled` | *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* The operator's `FLUID_SECRET_SCHEMES` does not list the scheme. The default is `env,file,vault,aws-sm`. *(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))* Through 0.32.0 the message put a colon after the reference: `<reference>: the <scheme>:// scheme is not enabled` | Add the scheme to `FLUID_SECRET_SCHEMES` in the operator's environment, as the message says. See [the operator's policy](../cli/secrets.md#the-operator-s-policy) |
| `no resolver for <scheme>:// is installed` | *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* `gcp-sm://`, `azure-kv://` and any other non-core scheme need a resolver pack | Install a pack that registers the scheme, then enable it in `FLUID_SECRET_SCHEMES`. See [Schemes](../cli/secrets.md#schemes) |
| `<reference> cannot resolve, because its locator is outside the prefixes allowed for <scheme>://`, or `the contract would send ... to host '<host>' as a credential` | *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* The reference is outside `FLUID_SECRET_PREFIXES` (`file://` is limited to `/run/secrets/` by default), or its destination host is not in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`. *(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))* Through 0.32.0 the first message read `<reference>: the locator is outside the prefixes allowed for <scheme>://` | Add the prefix or the allowlist entry the message prints, in the operator's environment. See [the operator's policy](../cli/secrets.md#the-operator-s-policy) |
| `the contract would send ... to a host the client picks itself, because connection.host is empty` | *(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))* A source's `connection.host` is empty or `null`, or its `{{ env.NAME }}` placeholder rendered empty because the variable is not set where `fluid apply` runs. A database client given no host picks one itself | Name the host in `connection.host`, or set the variable where `fluid apply` runs. To send the value to any host, the operator sets `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` to the bare variable name, or to `<reference>@*`. See [A placeholder or an empty host](../cli/secrets.md#a-placeholder-or-an-empty-host) |
| `... is sent to whatever host connection.host ('{{ env.PGHOST }}') renders to, which only fluid apply knows` | *(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))* A warning from `fluid validate` or `fluid secrets check`: the host is a `{{ env.NAME }}` placeholder, and only `fluid apply` can render it | Allow the host it renders to where `fluid apply` runs, with `<reference>@<host>`. The bare name or `<reference>@*` allows any host and silences the warning. See [A placeholder or an empty host](../cli/secrets.md#a-placeholder-or-an-empty-host) |
| `Ignored BAO_TOKEN (.env) from project dotenv files: you have an OpenBao/Vault token of your own` | *(since 0.33.0, [forge-cli #982](https://github.com/Agenticstiger/forge-cli/pull/982))* A project `.env` set `BAO_TOKEN` or `VAULT_TOKEN`, and you have a token of your own: one of those variables, or `~/.vault-token`. Your token is the one used | Nothing, unless you meant to use the project's token: then export it in your shell or CI environment. See [Which token is used](../cli/secrets.md#which-token-is-used) |
| `... to a host that '<key>' names in the query string of connection.<field>, which this check does not read` | *(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043))* A URI field, or `jdbc_url_params`, has a query parameter that names a host, such as `host`, `hostaddr` or `service`. The check judges the host part of the URI, and a driver can take its host from the query instead. *(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))* An absolute socket path in `host` or `unix_socket` is not refused | Name the host in the URI's host part and remove the parameter from the query. A `NAME@host` entry does not clear it. To send the value to any host, the operator sets `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` to the bare variable name, `NAME@*` or `<reference>@*`. See [Hosts a connection can name another way](../cli/secrets.md#hosts-a-connection-can-name-another-way) |
| `... to a host that '<key>' names in connection.<field>, which this check does not read` | *(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))* A mapping that a connector reads as query parameters or driver arguments has a key that names a host: `sqlalchemy_url_query`, `sqlalchemy_options`, `connect_args` under `sqlalchemy_eng_params`, any `*_query` mapping, or `jdbc_url_params` written as a mapping. `<key>` is the key as the contract wrote it | Name the host in `connection.host` and remove the key. A socket path in `host` or `unix_socket` is not refused. A `NAME@host` entry does not clear it. To send the value to any host, the operator sets `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` to the bare variable name, `NAME@*` or `<reference>@*`. See [Hosts a connector takes from its own settings](../cli/secrets.md#hosts-a-connector-takes-from-its-own-settings) |
| `... over a connection whose connection.<field> holds a parameter name with connection-string syntax, which this check does not read` | *(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))* A query string or a mapping has a parameter name that holds `=`, `;`, a brace, a quote, a blank or a control character. A driver writes the names into its connection string as they stand, so such a name adds settings of its own | Write each name without those characters, or have the operator allow the reference for any host. See [Hosts a connector takes from its own settings](../cli/secrets.md#hosts-a-connector-takes-from-its-own-settings) |
| `... over a connection whose connection.database holds '<character>', which a connection URL reads as more than a database name` | *(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043))* `database` or `dbname` holds `?`, `#`, `;`, `&`, `@`, `\` or a control character. A runner puts the name into a connection URL, where `?` starts settings that can name another host | Write the database's own name, or have the operator allow the reference for any host. See [Hosts a connection can name another way](../cli/secrets.md#hosts-a-connection-can-name-another-way) |
| `... to a host that could not be determined (connection.<field>)` | *(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043))* The check cannot read the host in that field, because a database client could read it as another host: two `@` before the first `/`, `?` or `#` in the user part, `#` in the host part, and the other cases the linked section lists. *(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))* A JDBC URL under another setting, a `connect_args` value that holds `;`, `{` or `}`, and a `sqlalchemy_options` value that is not a mapping read this way too | Write the field as a plain URI whose host part is the host, or have the operator allow the reference for any host. See [Hosts a connection can name another way](../cli/secrets.md#hosts-a-connection-can-name-another-way) |
| `... to the host in connection.<field> as a credential` | *(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))* The refusal does not quote the host in that field: it is not a plain name or address (`user:password@db.example.com`, a path), it sits under a field named like a credential, or at `fluid apply` the contract did not write it in that field | Read the value in that field of your contract. A path in `connection.host` takes an entry such as `NAME@/var/run/postgresql`. Otherwise name the host plainly, or have the operator allow the reference for any host. See [Hosts a connector takes from its own settings](../cli/secrets.md#hosts-a-connector-takes-from-its-own-settings) |
| `builds[N].properties.debezium.extra_config sets '<key>', which would move where the secret is sent` | *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* A Debezium `extra_config` sets a host or credential key beside a `secretRef`. *(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043))* `database.port`, `database.dbname`, `database.names` and `connector.class` count too. *(since 0.37.0, [forge-cli #1049](https://github.com/Agenticstiger/forge-cli/pull/1049))* Under `database.` and `driver.`, `hostname`, `port`, `dbname`, `names`, `url`, `password` and `protocol` count, and so do a driver property that names a host (`failoverPartner`, `PGHOST`, `socketFactory` and the like) and Oracle's `rac.nodes` | Remove the key and name the host in the connection block. The allowlist does not clear it. See [the allowlist](../cli/secrets.md#fluid-acquisition-secret-ref-allowlist) |
| `... over a connection block that holds more than 10,000 values, more than this check reads` | *(since 0.37.0, [forge-cli #1051](https://github.com/Agenticstiger/forge-cli/pull/1051))* The `connection` block beside a `secretRef` holds more than 10,000 values, and a setting reached by two paths counts once on each. The check cannot read it to its end | Hold fewer values in the block, or have the operator allow the reference for any host. See [Hosts a connector takes from its own settings](../cli/secrets.md#hosts-a-connector-takes-from-its-own-settings) |
| `<path> holds a ${...} expression (the value is not shown)`, or `a key under <path> holds a ${...} expression` | *(since 0.37.0, [forge-cli #1051](https://github.com/Agenticstiger/forge-cli/pull/1051))* A `kafka-connect` or `debezium` build found `${` in contract text a connector reads: the source, `properties.debezium` or `properties.kafka-connect`, which includes a Java replacement such as `"${tbl}"` in an `extra_config`. Debezium Server expands it from its environment, and a Kafka Connect worker through its config providers. `fluid validate` does not catch it | Write the value itself, and a secret as a `secretRef`. `$1` holds no `${` and works. See [Contract text a connector expands](../advanced/source-aligned-acquisition.md#contract-text-a-connector-expands) |
| `debezium config entry <key> holds ${ in its value (the value is not shown)` | *(since 0.37.0, [forge-cli #1051](https://github.com/Agenticstiger/forge-cli/pull/1051))* A credential for embedded Debezium Server holds `${`, which the server would expand from its environment. The operator's secret counts | Change the credential: a value that holds `${` cannot be handed to Debezium Server. See [Contract text a connector expands](../advanced/source-aligned-acquisition.md#contract-text-a-connector-expands) |
| `Invalid <host, database or port> for the Kafka Connect JDBC source` or `for the Debezium connector`, and `sql_database connection: the host, database or drivername holds URL syntax` | *(since 0.37.0, [forge-cli #1043](https://github.com/Agenticstiger/forge-cli/pull/1043))* A runner that builds a connection URL refuses a host or database that holds URL syntax, and a port that is not a number, with or without a secret. dlt's `sql_database` also refuses a `drivername` that is not `dialect[+driver]` | Write each field as a plain name or number, and the dlt `drivername` as `postgresql+psycopg` or the like. See [Hosts a connection can name another way](../cli/secrets.md#hosts-a-connection-can-name-another-way) |
| `fluid ship: no stage ran: ...` | *(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))* A ship of two or more stages could not open `FLUID_VAULT_WRAPPED_TOKEN`: the wrapper is spent, no store address is set, or the store cannot be reached. Ship exits 2 before any stage | Ask the runner for a fresh wrapper for this `fluid ship` invocation, set `BAO_ADDR` or `VAULT_ADDR`, or fix the network path to the store. See [A wrapped store token](../cli/ship.md#a-wrapped-store-token) |
| `'<reference>' is not a valid secret reference`, or `(value not shown)` | *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* The `secretRef` does not follow `<scheme>://<locator>[#<field>][?version=<n>]`. `(value not shown)` means it may be a secret pasted in place of a reference | Write it in the form the message gives. See [What is refused](../cli/secrets.md#what-is-refused) |
| A stored secret is stale or leaked | Rotation is needed | `printf '%s' "$NEW" \| fluid secrets rotate <ref>` (`--expires-at <ISO-8601>` is supported) |

## OpenTofu failures

| Symptom | Diagnosis | Fix |
|---|---|---|
| "tofu X.Y.Z is older than the required minimum 1.6.0" | The runner has an older `tofu`, or only `terraform`, on `PATH`. *(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* The message names 1.12.0 as the minimum | Upgrade from opentofu.org. `--ensure-opentofu` provisions a pinned, SHA-256-verified build only when no `tofu` is on `PATH`, so it does not replace an old one |
| `` `tofu apply` exceeded the 1800s wall-clock limit `` (exit code 124) | A large first apply, or a hung provider call, hit the per-subprocess timeout. *(since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787))* `tofu` is interrupted first, so it releases its state lock, and killed only if it is still running 30 seconds later | Raise `FLUID_TOFU_TIMEOUT_SECONDS`; if it recurs on a small change set, look at provider-side throttling |
| `opentofu_init_failed` | `tofu init` failed: provider credentials, network access or the state backend. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* Also the S3 endpoint changed under the same bucket and key (`This state was initialised at ...`) | Check credentials and network, then retry. For the endpoint, see [State on an S3-compatible store](../concepts/state.md#state-on-an-s3-compatible-store) |
| `opentofu_apply_failed` | *(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))* `tofu apply` failed. The error names the first diagnostic, its resource address and the provider's detail. Through 0.26.0 it printed the raw tail of `tofu`'s `-json` stream | Fix the cause the error names and re-run `fluid apply`: OpenTofu records state as it goes, so it normally continues. `tofu state list` in the workdir the suggestion names shows what exists. `--debug` logs the raw tail. See [A failed OpenTofu apply](../cli/apply.md#a-failed-opentofu-apply) |
| `Error acquiring the state lock` | *(since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787))* Another run holds the lock on the S3 state, or a run that was killed hard left `<key>.tflock` behind. *(since 0.27.0, forge-cli #786:)* a plan or an apply that fails this way suggests `tofu force-unlock <id>` | Wait for the other run. If none is running, run `tofu force-unlock <ID>` in the contract's workdir (`.fluid/iac/<provider>/<safe-id>/`); the ID is in tofu's error. See [Locking](../concepts/state.md#locking) |
| A plan, `--dry-run`, `fluid diff` or `fluid verify --state-drift` fails on `<key>.tflock` after an upgrade | *(since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787))* `tofu plan` takes the S3 lock too, and the role has no write access to the lock object | Grant `s3:GetObject`, `s3:PutObject` and `s3:DeleteObject` on `<key>.tflock`, or set `FLUID_TOFU_S3_LOCKFILE=0` for that role |
| `s3_state_unlocked` (WARNING) | *(since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787))* S3 state is not locked: `tofu` is older than 1.10, or its version could not be read, so `-backend-config=use_lockfile=true` was skipped | Upgrade OpenTofu to 1.10 or newer. Until then, run the applies of one state key one at a time |
| Apply blocked before `tofu apply` with a plan-binding error | The OpenTofu path re-verifies `plan.json` digests too | See [plan-binding rejections](#plan-binding-rejections) |

## LLM and copilot authentication failures

**Symptom:** an LLM-driven command such as `fluid forge` fails with a 401 or invalid-key error, typically right after a key rotation.

```bash
fluid ai status      # which provider, model and key source is configured
fluid ai test --provider anthropic --model <model>   # connectivity test, before saving anything
fluid ai setup       # re-run setup to store the rotated key
```

Update the key at the source `fluid ai status` reports, the provider environment variable (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`) or the stored configuration, then confirm with `fluid ai test`. See [LLM providers and backends](./llm-providers.md) for the resolution order.

[`fluid ai test`](../cli/ai.md#ai-test) is the connectivity check. With no provider configured and no `--provider`, it exits 2 with `ai_test_no_provider`; name the provider, or run `fluid ai setup` first. *(since 0.28.0, [forge-cli #839](https://github.com/Agenticstiger/forge-cli/pull/839))* Through 0.27.0 it failed with `❌ Unexpected error: name 'detect_ollama_available' is not defined` instead. `fluid ai test --provider <name> --json` prints a report with `ok`, `exit_code` and, on failure, an `error` object with `code`, `message` and `suggestions`.

### No LLM provider is selected

*(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* `copilot_no_llm_provider` means that nothing selected an LLM provider and no Ollama answered at `OLLAMA_HOST` or `localhost:11434`, so forge stopped instead of guessing one. Its first line says why:

| Message | Cause |
| --- | --- |
| `No LLM provider configured. Run 'fluid ai setup' or set an API key env var.` | Nothing selects a provider ([Which provider a run uses](./llm-providers.md#which-provider-a-run-uses)). A run without a terminal, or with `--non-interactive`, also found no coding-agent CLI on `PATH`, or a setting such as `--llm-model` or `--llm-endpoint`, which selects no provider, kept it from looking for an agent. Keys in the OS keyring for more than one provider give this message too. See [When nothing is configured](./llm-providers.md#when-nothing-is-configured). |
| `No LLM provider is selected: OPENAI_API_KEY, ANTHROPIC_API_KEY are all set, so none of them is chosen. Pick one with --llm-provider or FLUID_LLM_PROVIDER.` | More than one provider's key is set in the environment. `OLLAMA_HOST` counts as Ollama's. |
| `No LLM provider is selected: FLUID_LLM_API_KEY does not say which provider the key is for. Pick one with --llm-provider or FLUID_LLM_PROVIDER.` | `FLUID_LLM_API_KEY` is set, but nothing selects a provider. |
| `No LLM provider is selected: 'fluid ai setup' saved claude-code, and an agent is not used when the run states an endpoint or a model, or runs the agent loop. Name a provider with --llm-provider.` | *(since 0.29.0, [forge-cli #854](https://github.com/Agenticstiger/forge-cli/pull/854))* `fluid ai setup` saved a coding agent or `mcp-sampling`, and the run states an endpoint or a model or runs the agent loop, so forge passes the agent over. *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `--agent-loop` and `mcp-sampling` are removed from `fluid forge`. |

The suggestions under it are the same in each case:

```text
• Pass --llm-provider, for example anthropic, openai, gemini or ollama
• Or set FLUID_LLM_PROVIDER, or the API key of exactly one provider
• Or run 'fluid ai setup' to choose and save a provider
• Run 'fluid doctor' to see what forge would select
```

`fluid doctor --verbose` shows the same reason in its Message row. *(since 0.29.0, [forge-cli #854](https://github.com/Agenticstiger/forge-cli/pull/854))* It walks the same ladder, but reads only the environment: a run's `--llm-endpoint`, `--llm-model` or `--agent-loop` flag does not reach it. Through 0.28.0 forge used `gemini` in each case: it sent `FLUID_LLM_API_KEY` to Google whatever key it was, and with two provider keys set it asked for a Gemini key.

### A key forge did not use

*(since 0.29.0, [forge-cli #853](https://github.com/Agenticstiger/forge-cli/pull/853))* These warnings say that forge kept a key from a provider:

- `FLUID_LLM_API_KEY is set but not used: it goes only to a provider named with --llm-provider or FLUID_LLM_PROVIDER, and forge picked ollama itself.` The provider came from a key variable, the saved choice, the keyring or a running Ollama, so it gets its own key variable or keyring key instead. Pass `--llm-provider <name>` to send it the generic key. See [Which key a provider gets](./llm-providers.md#which-key-a-provider-gets).
- `FLUID_LLM_API_KEY is set but not used: it is for anthropic, the provider you named, and this run uses openai.` You named a provider, and the interactive setup of `fluid forge` or `fluid init` chose another, so the key is not sent to the provider setup chose.
- `Your key is not used: a project dotenv file points OpenAI at its own host (OPENAI_BASE_URL), so your key is not sent there; run 'fluid ai setup' outside this project.` Interactive `fluid forge` or `fluid init` found a project `.env` endpoint for the provider it set up, so it left that provider's key variable to the project's own key. See [LLM endpoints in a project file](./project-dotenv-trust.md#llm-endpoints-in-a-project-file).

### A key forge withheld

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* `copilot_llm_key_withheld` means that `FLUID_LLM_PROVIDER=databricks` would have sent your LLM key to the Databricks workspace a project's `.env` names (`DATABRICKS_HOST`), because `DATABRICKS_API_BASE` is not set. forge stops before it makes a request, and the staged agents do not retry. Pick one:

- Export `DATABRICKS_API_BASE`, your model serving endpoint (`https://<workspace>/serving-endpoints`), in your shell or CI environment.
- Export `DATABRICKS_HOST` for your own workspace in your shell. It replaces the project's.
- Run the command outside the project.

A project that holds its own `FLUID_LLM_API_KEY` in its `.env` is not stopped: that key goes to the project's own workspace. See [The databricks provider and a project's workspace](./llm-providers.md#the-databricks-provider-and-a-project-s-workspace).

### A coding agent that is not signed in

*(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* With `--llm-provider claude-code`, a login problem reads `claude-code is installed but not authenticated.` Run `claude` once and sign in, or set `ANTHROPIC_API_KEY`. Authentication kept in a Claude Code setting (an `apiKeyHelper`, or Bedrock or Vertex variables in `settings.json`) does not reach forge's calls: export those variables in the shell. See [Claude Code](./llm-providers.md#claude-code).

## An optional package is not installed

**Symptom:** a command exits 1, with no traceback, and prints a message naming the feature, the package and the extra, followed by a short error code in brackets:

```text
<feature> needs <pkg>, which is not installed.

    pip install 'data-product-forge[<extra>]'
```

*(from 0.27.0)* The message names the exact extra. Run that command, then run the command again. Nothing else is wrong with the contract or the environment.

| Feature | Package | Extra |
|---|---|---|
| `fluid forge` with an API-key provider, `fluid forge data-model` with an API-key provider (`--llm-provider openai|anthropic|gemini|ollama`), `fluid ai setup`, the `fluid init` hand-off to AI, `--agent-loop` (*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `--agent-loop` is removed) | `litellm` | `litellm`, its alias `ai`, or `standard` |
| `fluid mcp serve`, `fluid mcp output-port serve`, `fluid scaffold-ide`, `mcp-sampling` (*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `mcp-sampling` is removed) (it runs inside `fluid mcp serve`) | `mcp` | `mcp`, or `standard` |
| Lineage events when `OPENLINEAGE_URL` is set | `openlineage-python` | `lineage` |

The `litellm`, `mcp` and `lineage` rows above describe a base install. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))*

A base install omits all three; through 0.27.0 it contained them, so on those releases you meet this only if you removed one. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* A pipeline of only `validate`, `plan`, `apply`, `bundle`, `generate iac` and `doctor` needs none of them. In CI, put the extra in `FLUID_PACKAGE_SPEC` or in your install step.

An explicit `--llm-provider` naming an API-key provider (`fluid forge`, `fluid forge data-model`, and `--agent-loop` through 0.30.1), `fluid ai setup` and the MCP commands (`mcp serve`, `mcp output-port serve`, `scaffold-ide`) stop before they do any work. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* The forge message names `--llm-provider claude-code` and `--template starter`; the `--agent-loop` message names only `--template starter`; `ai setup` and `init` name `claude-code`, `codex`, `cursor`, `kiro`, `mcp-sampling` and `--template starter`. `fluid init` does not exit 1: it prints the line and the options, then continues in template mode. Lineage is the exception: without `lineage`, `fluid apply` through the OpenTofu engine and acquisition builds print one warning on the console (and log it) and carry on; a native local apply never emits lineage. AWS commands that need boto3 point at `[aws]`; boto3 no longer arrives through litellm. See [Upgrading](../upgrading.md#changes-in-0-28-0).

## Where logs live

| Setting | Effect |
|---|---|
| `FLUID_LOG_FILE=<path>` (or `--log-file`) | Write logs to a file in addition to stderr |
| `FLUID_LOG_LEVEL=DEBUG` (or `--log-level`) | Verbose logging; credential-bearing values are redacted by the logging filter |
| `fluid runs logs ...` | Per-component run logs from the `./.fluid` state root |
| `runtime/out/local_apply_log.jsonl` | The local provider appends each action's result here, together with the `productId`, `exposeId` and `uri` each embedded-SQL input resolved to |
| `fluid doctor --out-dir runtime/diag` | Diagnostic file location |

On the local provider, error text in the build output, in retry log lines and in `local_apply_log.jsonl` is redacted: the value of every credential-named `{{ env.X }}` the build uses is replaced.

### Passwords in a URL

*(since 0.46.0, [forge-cli #1241](https://github.com/Agenticstiger/forge-cli/pull/1241))* The password in the userinfo of a URL, `scheme://user:password@host`, is masked on every printed line and in every log, whatever it holds. Through 0.45.0 it was masked only when it held none of `@`, `/`, `?` and `#`. The console masked `key=value` pairs and nothing else, and the GCP and AWS loggers masked no URL password at all. So a generated password, or a broker password with an `@`, stayed whole or half in the clear, and a connection string in a rejected contract field printed with its password while a token beside it was masked.

A contract whose `exposes[0].binding.format` holds `postgresql://reader:Zx9/Qw+k7=@db.example.org:5432/library` (a made-up password) is refused by `fluid validate`, and the refusal quotes the value. On 0.45.0 the password was on 1 line of the text report, on 2 lines of `--format json`, on 3 lines of `--format json --diagnostics` and on 1 line of `--format sarif`. On `main` it is on none:

```text
 1. exposes[0].binding.format: 'postgresql://reader:***REDACTED***@db.example.org:5432/library' is not one of ['bigquery_table', ...
```

One scan reads the userinfo the way URL parsers do. With an `@` in the authority, which ends at the first `/`, `?` or `#`, the password runs from the first `:` of the userinfo to the last `@` of the authority. With no `@` in the authority and a `:` that is not a port's, the password may hold a `/`, and runs to the first `@` after it, as SQLAlchemy reads it. What the shared redactor printed for each text, on 0.45.0 and on `main`:

| Text | 0.45.0 | `main` |
| --- | --- | --- |
| `postgresql://reader:Zx9/Qw+k7=@db.example.org:5432/library` | unchanged | `postgresql://reader:***REDACTED***@db.example.org:5432/library` |
| `mysql://admin:p@ss@db.example.org/library` | `mysql://admin:***REDACTED***@ss@db.example.org/library` | `mysql://admin:***REDACTED***@db.example.org/library` |
| `https://:p@ss@h` | `https://:***REDACTED***@ss@h` | `https://:***REDACTED***@h` |
| `sqlserver://app:Zx9/Qw+k7=@db` | unchanged | `sqlserver://app:***REDACTED***@db` |
| `host:8080/q?to=a@b`, `registry:5000/img@sha256:abc`, `example.com/@alice`, `user@host` | unchanged | unchanged |

The last row is text that is not a URL password, left as written. Some passwords no reading can tell from a host, a path or a query are masked only as far as the URL is read: one that holds an `@` and then a `/`, one of digits only or one that starts with a `/` that holds a `/` (read as a port and a path), one that holds a `[` and then a `/`, one that holds a raw `?`, `#` or quote together with a `/`, and one with a quote between its first `@` and a second one. Each is left as it was before this change.

The JSON of `fluid validate` (`--format json`, with or without `--diagnostics`) and its SARIF log are masked string by string, so each still parses. A keyword secret in them reads `***REDACTED***`, the shared marker, where it read `<redacted>`, and a `key=value` value that holds a tab, a line feed or a no-break space ends there once the string is decoded, as one that holds a space always did. A script that looked for `<redacted>` in that output needs the new marker. A printed line costs 30 to 90 microseconds more, by forge-cli's measurement. The local provider's logger keeps the scheme and the user of a `postgresql://` or `mysql://` URL, where it hid them with the password.

The line of the OpenTofu apply banner that lists the credential variables in use reads `auth vars:`, where it read `credentials:` through 0.45.0, because the console read `credentials: <word>` as an assignment and masked the word. The outputs on this page came from `fluid validate` and the shared redactor on forge-cli `main`.

#### Reports and files

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* `fluid test` and `fluid contract-validation` mask the password of a URL in a rejected contract field, as `fluid validate` does: in their table, in `--output json` and `--output junit`, in a report file (`--output-file`) and in `fluid verify --out`. With the contract above, the table of `fluid test` reads:

```text
│ 1    │ ❌     │ Schema syntax          │ exposes[0].binding.format: 'postgresql://reader:***REDACTED***@db.example.org:5432/library' is not one of ['bigquery_table', 'snowflake_table', ...
```

`fluid test` and `fluid contract-validation` each mask their report once, before any output format reads it, so a format added later does not skip the mask. The report files and the other outputs of `fluid test` and `fluid contract-validation` (`--publish`, `--results-table` and the Soda engine's output) mask the same way, and so do the other records that quote a contract: the validation history (`runtime/validation-history.jsonl`), the `fluid diff` drift report, `fluid validate-artifacts --report`, the policy check report, the Data Mesh dry-run preview, the `fluid docs` catalog and the warnings a provider logs. A file that is the contract itself (a bundle, an export, generated code) keeps it as written.

A key that is a URL is masked in a JSON pointer too, where its `/` is written `~1`: in `fluid validate --format json` and `--format sarif`, in `fluid doctor --contract` and in the bundle validation report that `fluid ship` writes (`runtime/validate-report.json`). `fluid mcp output-port` masks a URL password or a credential in the platform, table reference and expose id that `list`, `doctor` and `serve` print, and records the expose id the same way in its audit events; a plain identifier is kept as the contract writes it. A `$ref` refusal names its pointer with the keys masked, `fluid status` masks the product id and name, and `fluid odcs validate --report` writes its report masked. `fluid verify` names an output path as the contract declares it. A YAML parse error quotes the line with a credential masked, or only the line and column, when the document holds one. `fluid docs` masks only the password of a URL in the catalog and keeps descriptions as written.

Some of these reports mask as the console does: those of `fluid test` and `fluid contract-validation`, the policy check report, the Data Mesh dry-run preview, `fluid status` and what `fluid mcp output-port` prints. The others mask as a log record does, which masks a credential value at any length: the validation history, the rows `--results-table` writes on Databricks and the audit events of the output port. Through 0.47.0 the `fluid diff` drift report, `fluid validate-artifacts --report`, the bundle validation report, the JSON of `fluid validate` for a bundle, `fluid verify --out` and `fluid odcs validate --report` did too; from 0.48.0 they follow the 6-character rule above. Both include the `key: value` rule: a message such as `Field token: type mismatch` shows `***REDACTED***` after the colon. An id, a version or a rule id that is a plain identifier stays as written in every field of a report, so a reader can still join on it, and a credential shape in an id or a name field is still masked.

### Credential values from the environment

Printed lines, and the strings of `fluid validate --format json` and `--format sarif`, mask the value of each credential variable in your environment (`*_PASSWORD`, `*_TOKEN`, `*_SECRET`, `*_ACCESS_KEY` and the like) wherever it stands as a whole word. *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* They do so only when the value is 6 or more characters. Through 0.46.0 a value of any length was masked, so with `AWS_SECRET_ACCESS_KEY=test` set, as a local emulator expects, a SARIF location `test/contract.fluid.yaml` printed as `***REDACTED***/contract.fluid.yaml`, and code scanning could not map the result to its file.

The 6-character rule holds on text a command prints, and on a file it writes where you asked with `--out` or `--report`: console lines, a printed error with its details and suggestions, a printed traceback, the events of `fluid forge`, and the output of `fluid diff`, `fluid verify`, `fluid validate`, `fluid odcs`, `fluid validate-artifacts`, `fluid test` (the JUnit and text output), apply, OpenTofu, discover, auth, Airflow, Spark reconcile and scaffold error lines. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Through 0.47.0 the output of `fluid diff`, the JSON of `fluid validate` on a bundle and the printed lines of the build runners masked a short value at any length. What forge keeps on its own (run records, receipts, the validation history, log records and the rows of a results table) still masks a value at any length. A credential variable that holds a value under 6 characters draws one warning per process that names the variable, never the value, and says it is not masked in printed output or in `--out` and `--report` files: use a longer credential for anything but a local emulator. *(since 0.53.0, [forge-cli #1418](https://github.com/Agenticstiger/forge-cli/pull/1418))* Three kinds of value are never held as a secret literal, whatever name holds them: a flag or null word of any length (`true`, `false`, `yes`, `no`, `on`, `off`, `null`, `none`, `nil`, `undefined`), a number shorter than 6 characters, and a value shorter than 6 characters that holds `*` or `?` (a glob such as `*.py`). The rule covers a credential variable of your environment, a credential key of a contract and a variable of a build. A variable such as `CI_PAT=true` therefore masks no other `true` and draws no warning about a short value, and the value is still masked where it stands after its name (`CI_PAT=true`, `DB_PASSWORD=12345`), not elsewhere in the text. Any other value, a short word included, is held as before. A contract's `{{ env.NAME }}` does not render a `FLUID_DISTORTION_*` or `FLUID_PII_*` variable: the placeholder stays as written, with the existing warning. A `key=value` pattern still masks what follows a credential-shaped name on every path. Use credential values that are not common words: a value of 6 or more characters that is also an ordinary word still masks that word wherever it stands as a whole word.

*(since 0.53.0, [forge-cli #1416](https://github.com/Agenticstiger/forge-cli/pull/1416), [forge-cli #1411](https://github.com/Agenticstiger/forge-cli/pull/1411), [forge-cli #1418](https://github.com/Agenticstiger/forge-cli/pull/1418))* Three more rules decide what is read as a credential:

- **`PAT` is a credential word,** as `PASS` and `PW` are: `GITHUB_PAT`, `SNOWFLAKE_PAT` and `AZURE_DEVOPS_EXT_PAT` are credential names, as the `--*-pat` flags and the `_PAT` suffix already were. A contract's `{{ env.GITHUB_PAT }}` is left as written, with a warning, where a rendered contract is written to files, state or catalogs (the OpenTofu module and its state, a Snowflake table comment, a published catalog document), as `{{ env.GITHUB_TOKEN }}` is, and `GITHUB_PAT=...` in output is masked. The value of a `*_PAT` variable in your environment is a known value, masked wherever it appears, as a `_TOKEN` or `_PASSWORD` value is. A name that only holds the letters inside a word (`PATH`, `CLASSPATH`, `PATTERN`, `SPATIAL`) is not read so. A reader that signs in with the value (a connection's password field) still gets it. A label, metadata or argument key with `PAT` as a word (`github_pat`) is left out of exported and published documents and masked in imported arguments, as one with `PASS` is. If a contract used such a placeholder before 0.53.0, rotate that credential: see [Changes in 0.53.0](../upgrading.md#changes-in-0-53-0).
- **`NAME=value` in output reads every short credential word.** The text rule reads `PASS`, `PAT`, `PW` and `SALT` as the name rule does (`DB_PASS=...`, `X_PW=...`, `X_SALT=...` and their JSON and camelCase forms), each as the end of a name (`DB_PASS`, `dbPass`, `DB-PASS`, `datasource.pass`). Alone, a short word is ordinary text: dbt's `PASS=5` summary stays, and so do `BYPASS`, `COMPASS` and `DISPATCH`. A count or a flag under such a name (`TESTS_PASS=12`, `allPass: true`, a JSON value under `"first_pass"`) is masked too, and a JSON number or block under such a name prints as the masked string.
- **A key that names an authentication mode registers a value only when it is no mode word.** `policy.authn` holds a mode from a fixed list (`custom`, `none`, `iam`, `jwt` and so on). The key name contains `auth`, so its value was registered as a secret and masked wherever the same letters appear: the table comment that `fluid apply` writes on a Snowflake table read `***REDACTED***er` for `customer`. The rule now reads a key whose last word is `authn`, `authz`, `authenticator` or `author`, or whose last two words are `auth`, `oauth`, `authentication` or `authorization` followed by `type`, `mode`, `method`, `scheme` or `flow`. Under such a key, a value is left out of the registry only when it is a `policy.authn` value of the contract schema, an `authenticator` value of the Snowflake connector (`snowflake`, `externalbrowser`, `oauth`, `snowflake_jwt`, `username_password_mfa`, `programmatic_access_token`, `workload_identity`, `oauth_authorization_code`, `oauth_client_credentials`), or `basic`, `bearer`, `digest`, `none` or `pat`. Any other value there is registered and masked, in the table comment, in the generated module and, for a `{{ env.AUTH_MODE }}` variable of a build, in the build's output. A key outside that list (`authority`, `authorizer`, `auth_provider`) is registered whatever it holds. Printed JSON and log records still mask the value of a key such as `authn` where it stands.

Help and hint lines no longer show a credential variable followed by an example value, since printed text masks the value after a credential variable. They say in words what to set the variable to, such as a random value of 32 or more characters or the path of your key file.

## Retention sweep

Run state accumulates under the state root; sweep it on a schedule:

```bash
fluid retention sweep                     # sweep ./.fluid with a structured summary
fluid retention sweep --state-root /data/pipelines/.fluid --json /data/pipelines/contract.fluid.yaml
```

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* The sweep keeps each product to the retention its contract and policy file declare, so run it where `contract.fluid.yaml` is. It exits `1` for a declaration it cannot read: see [Where retention is declared](../cli/retention.md#where-retention-is-declared). Through 0.50.1 it swept every product at the defaults. *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* With `--state-root` the contract in the working folder is not read, so pass the contracts as arguments. Without it, a state folder that is a link is not followed and the command exits `1`.

A replay requested past the swept horizon fails with `StaleReplayError` because its manifest is gone; see [Typed CLI Errors](./typed-cli-errors.md#pipeline-operations). Balance the sweep cadence against how far back you replay.

## See also

- [Operating in CI](./operating-in-ci.md): the pipeline these failures occur in
- [Typed CLI Errors](./typed-cli-errors.md): the typed error classes, exit codes and where doc links land
- [`fluid doctor`](../cli/doctor.md), [`fluid runs`](../cli/runs.md), [`fluid retention`](../cli/retention.md), [`fluid secrets`](../cli/secrets.md): command references
- [`fluid rollback`](../cli/rollback.md): restoring a snapshot an earlier release recorded (no apply takes one now)
- [Environment variables](./environment-variables.md): the `FLUID_*` variables
