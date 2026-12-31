# `fluid plan`

Stage 6 of the 11-stage pipeline. Generate an execution plan without applying changes, and emit the digests (`bundleDigest` / `planDigest`) that stage 7 apply verifies before executing any DDL.

> **Why it matters**
> See exactly what will change, and check that it is what gets applied, before you touch production.
> `fluid plan` emits the action list plus a `planDigest` that `fluid apply` re-verifies, and records the `--mode` and `--env` it was made for, so the plan you reviewed is the plan that runs.

## Plan, then apply

```bash
# Plan, then apply the plan with the same mode
fluid plan contract.fluid.yaml --env prod --out runtime/plan.json
fluid apply runtime/plan.json --yes

# A build-augmented or destructive apply needs a plan made for that mode
fluid plan contract.fluid.yaml --env prod --mode amend-and-build --out runtime/plan.json
fluid apply runtime/plan.json --mode amend-and-build --yes
```

`CONTRACT` may also be a bundle (`.tgz`) written by [`fluid bundle`](./bundle.md).

## Syntax

```bash
fluid plan CONTRACT [--env ENV] [--mode MODE] [--out PATH]
                    [--provider NAME] [--project PROJECT] [--region REGION]
                    [--validate-actions] [--estimate-cost]
                    [--check-sovereignty | --no-check-sovereignty]
                    [--tofu [--state-backend SPEC] [--adopt-shared-container]
                     [--ensure-opentofu]]
                    [--html [PATH]] [--verbose]
```

`CONTRACT` is optional — when omitted, `plan` auto-finds `contract.fluid.yaml` in the current directory.

## Key options

| Option | Description |
| --- | --- |
| `--env` | Apply an environment overlay (dev, staging, prod). An environment with no overlay logs `overlay_not_found` and runs on the base contract; [`--env` and environment overlays](./validate.md#env-and-environment-overlays) says when it fails instead. See [Environments and overlays](../concepts/environments-and-overlays.md#when-no-overlay-matches). |
| `--mode` | Apply mode the plan is generated FOR. Stamped into `plan.json` so a later `fluid apply --mode X` can detect a mismatch and refuse (`apply_plan_mode_mismatch`, exit 1). Choices: `amend` \| `amend-and-build` \| `replace` \| `replace-and-build` \| `dry-run` \| `create-only`. When unset, the plan records no mode, and apply treats that as `amend`. |
| `--out`, `--output` | Write the plan JSON, default `plan.json` in the current directory |
| `--verbose`, `-v` | Show detailed action information |
| `--validate-actions` | Validate generated provider actions against the ProviderAction SDK schema |
| `--estimate-cost` | Ask the provider to estimate cost. *(since 0.45.0)* Hidden from `--help`: no provider implements cost estimation, so the flag never produced an estimate and, when the provider could not be built, said nothing. It is still accepted and now prints that cost estimation is not available. |
| `--check-sovereignty` | *(since 0.15.0)* Resolve a real sovereignty verdict and name which source produced it — the provider's `validate_sovereignty` hook when it has one (the `gcp` provider has one since 0.17.0), otherwise the built-in policy engine (the same checker [`fluid validate`](./validate.md) runs), otherwise `NOT CHECKED`. **Exits 1 when the check fails.** *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* `plan` checks the policy without this flag too, and refuses before it writes a plan; the flag adds the provider's hook and the printed verdict. See [Sovereignty gate](#sovereignty-gate-since-0-15-0). |
| `--no-check-sovereignty` | *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* Skip the sovereignty check `plan` runs by default, and write the plan whatever the policy says. Prints a warning and logs a WARNING (`sovereignty_check_skipped`). `fluid apply` keeps its own checks. |
| `--provider` | Override the provider from the contract. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* A `--provider` that contradicts the contract's bindings fails the plan with `generate_iac_provider_mismatch`, as it fails `fluid apply`. Through 0.44.0 the plan was written. |
| `--project` | Override the project / account from the contract |
| `--region` | Override the region / location from the contract |
| `--tofu` | *(since 0.31.0, [forge-cli #898](https://github.com/Agenticstiger/forge-cli/pull/898))* Also run `tofu plan` as `fluid apply` would, for the providers that apply through OpenTofu, and bind the saved plan into `plan.json`. `fluid apply plan.json` then applies exactly that plan. See [Saving the OpenTofu plan](#saving-the-opentofu-plan-tofu). |
| `--state-backend` | With `--tofu`: the OpenTofu state `fluid apply` will use, as on [`fluid apply`](./apply.md#remote-state). It belongs to `--tofu`. |
| `--adopt-shared-container` | With `--tofu`: as on apply, confirm taking ownership of a shared pool. Audited. |
| `--adopt-tables` | *(since 0.37.0)* With `--tofu`: plan the take-over of existing Glue tables that match the contract, each through an `import` block. *(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* On Snowflake it takes over the existing objects the contract names that are not marked for the product (see [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object)). Without `--tofu` the command exits with `plan_adopt_tables_needs_tofu`. See [Adopting existing tables](./apply.md#adopting-existing-glue-tables-since-0-37-0). |
| `--ensure-opentofu` | With `--tofu`: provision a pinned, verified `tofu` if it is missing, as on apply. |
| `--html` | Generate an HTML visualization with a mermaid-rendered action DAG (colour-coded by mode: blue=amend, red=replace, grey=skipped). Optional path argument; defaults to `plan.html` in the current directory. *(since 0.58.0)* The page leaves out the content of `extensions`, and a warning names what was left out; `plan.json` keeps it. The page also shows `***REDACTED***` in place of a password that stands in the contract. |
| `--odps PATH` | *(since 0.56.0)* A document of the Open Data Product Specification 4.3 development draft (not released) that names the bundle. See [below](#planning-the-archive-a-document-names). |
| `--odps-contract NAME` | With `--odps`: the contract profile that names the bundle. Default `default`. |

*(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* With `--tofu`, the saved plan is encrypted when `FLUID_STATE_ENCRYPTION` is set, and `fluid apply` of that plan needs the same setting. See [State and plan encryption](./apply.md#state-and-plan-encryption).

## Plan binding

`0.8.0` plans embed two digests:

- `bundleDigest` — SHA-256 of the tgz bundle the plan was derived from (matches `MANIFEST.json`'s merkle root). An empty string when planning from a raw YAML contract.
- `planDigest`: SHA-256 of the plan's action list itself. It is an unkeyed hash: it catches an accidental edit or a stale plan, not a deliberate one, and it does not show who made the plan.
- `packetDigest` — *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* SHA-256 of the bundle file's bytes, for a plan made from a bundle. `bundleDigest` names the resolved contract and the files it packs; `packetDigest` names the exact archive, so the plan applies only with the bytes it was made from. It sits under `planDigest`. See [The packet digest](./bundle.md#the-packet-digest).
- `contentDigest`: *(since 0.56.0, [forge-cli #1589](https://github.com/Agenticstiger/forge-cli/pull/1589))* the plan as `planDigest` covers it, without the absolute paths of the contract and the bundle. `fluid apply` checks it when the plan has one. `planDigest` covers it, so a contract that is planned again has another `planDigest` than the plan an older version made: approve the new plan, or apply the old one. Plans made by an older version still apply.

To see whether two runners planned the same thing, compare `contentDigest`, not `planDigest`. Both must run the same version with the same options and environment, and plan the contract file, or both the same bundle. A plan made with `--tofu` cannot be compared so, because it names its own saved OpenTofu plan. The digest does not say where relative local paths land.

`fluid apply` re-verifies both before executing any DDL. Helpers live in `fluid_build/forge/core/plan_digest.py`:

- `compute_plan_digest(plan)` — canonical JSON → SHA-256
- `inject_digests(plan, bundle_digest)` — adds both fields
- `verify_plan_binding(plan_path, bundle_path)` — re-computes and compares; raises `PlanBindingError` on mismatch
- `PlanBindingError.kind` is a stable string (`"bundle-mismatch"`, `"plan-tamper"` or `"bundle-missing"`; *(since 0.33.0, [forge-cli #985](https://github.com/Agenticstiger/forge-cli/pull/985))* also `"packet-mismatch"` and `"packet-missing"`). `fluid apply` surfaces it as the event `apply_plan_digest_<kind>` with `-` written as `_`. CI log parsers can key off it.

The `--no-verify-plan-binding` flag on `apply` is the DR escape hatch for bypassing this check; see [`fluid apply`](./apply.md#safety-gates).

### What `plan.json` records

Besides the digests, `plan.json` carries what `apply` needs to refuse a plan that is being used for something it was not made for. This is a trimmed excerpt of a plan made with `fluid plan contract.fluid.yaml --env dev --mode amend-and-build`:

```json
{
  "mode": "amend-and-build",
  "bundleDigest": "",
  "planDigest": "sha256:227ff7dab5d3a...",
  "contract_metadata": {
    "env": "dev",
    "id": "gold.customer.analytics_360_v1",
    "name": "Customer 360 Analytics",
    "source_path": ".../contract.fluid.yaml",
    "version": "0.7.5"
  },
  "contract": { "...": "the resolved contract, overlay applied" },
  "actions": [ "..." ]
}
```

| Field | Written when | What `apply` does with it |
| --- | --- | --- |
| `mode` | Always; `null` without `--mode`. | `fluid apply plan.json --mode Y` with a `Y` other than the recorded mode is refused with `apply_plan_mode_mismatch`, before any build. A missing mode and `amend` count as the same. |
| `contract_metadata.env` | `--env` was given, or the plan was made from a bundle that records an env. | `apply` without `--env` runs in that env, and *(since 0.45.0)* a different `--env` is refused with `apply_env_differs_from_plan`, in every mode, because the plan digest covers the environment. See [`fluid apply`](./apply.md#the-plan-s-environment). |
| `contract_metadata.source_contract` | The plan was made from a bundle. | Names the source contract file the bundle was built from. |
| `contract` | Always. | Apply runs the embedded contract, which already has the overlay applied. *([forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714), since 0.20.0)* It validates it against its schema first, on both engines, and refuses a plan with no embedded contract with `apply_plan_missing_contract`. See [Contract validation](./apply.md#contract-validation). |

*(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972) and [#985](https://github.com/Agenticstiger/forge-cli/pull/985))*
A plan made from a bundle records two more fields. This is a trimmed excerpt of `fluid plan runtime/bundle.tgz --out runtime/plan.json` on the bundle from [The dbt project of a dbt build](./bundle.md#the-dbt-project-of-a-dbt-build):

```json
{
  "bindingMode": "bound",
  "bundleDigest": "sha256:c8e0d69396d694546601d6dfd9cc0be1b87ee6d5609b24a33092706005d78eed",
  "packetDigest": "sha256:b92783ba770db2b65e7934cb7a56330c7760fb2fb203afe877bf9026c491543f",
  "planDigest": "sha256:cfeb855c2f97cd571e8e1db9239ad3ae3b09b6c0a92cbec4f8899870d0c51c65",
  "dbtProjects": {
    "transform": {
      "digest": "sha256:e73871e51224311be6a6eee84689d8412dbfc0a6a0992331a5cb83c7d033e35e",
      "files": {
        "dbt_project.yml": "sha256:8d5d99087d75f8c1147d4e7195c15278e9b5f1d5fa8ba14dc46887b17c0af0b0",
        "models/orders.sql": "sha256:4e65c7c3c4bc6e8c6604aad92341c4f8a0dfb3a8c3c7ef8c4e741996140d1ee1"
      }
    }
  },
  "...": "contract, contract_metadata, actions"
}
```

| Field | Written when | What `apply` does with it |
| --- | --- | --- |
| `packetDigest` | The plan was made from a bundle. | Compares it with the sha256 of the bundle file it is given. Other bytes are refused with `apply_plan_digest_packet_mismatch`; a bound plan without one, with `apply_plan_digest_packet_missing`. See [`fluid apply`](./apply.md#the-packet). |
| `dbtProjects` | The bundle packs the dbt project of a dbt build. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* Also a plan made from a contract file, for each dbt build that runs a local dbt project. | Keyed by build id: the sha256 of each project file, by path inside the project, and their merkle `digest`. `fluid apply` compares the checkout's dbt files with it before anything runs. For a plan made from a bundle, a changed, added or removed file is refused with `apply_plan_digest_bundle_mismatch`. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* For a plan made from a contract file it is refused with `apply_plan_digest_dbt_project_changed`. See [`fluid apply`](./apply.md#the-dbt-project). |

Both are under `planDigest`, so editing either is a plan tamper. `fluid plan` prints one line per bound project (`dbt project bound: transform (2 files, sha256:e738...)`). Through 0.44.0, a plan made from a contract file, not a bundle, had `bindingMode: "raw"` and neither field: it bound no dbt project, because there is no bundle to take the files from. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* It still has `bindingMode: "raw"` and no `packetDigest`, and it records `dbtProjects` read from the checkout, as described next.

### The dbt project of a plan made from a contract file

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan contract.fluid.yaml` records the files of each dbt build's project, so a model edited between `fluid plan` and `fluid apply plan.json` does not run unreviewed. The files are selected and read as [`fluid bundle`](./bundle.md#the-dbt-project-of-a-dbt-build) reads them, from where the dbt runner finds the project, which is beside the contract file for `repository: ./dbt`. They are recorded under `dbtProjects` in the shape a bundle's plan uses, and `planDigest` covers them. For a Databricks job build, hidden files that the upload leaves out are left out of the record. A build whose `repository` is a Git URL is not recorded: its ref pins it.

```text
dbt project bound: transform (2 files, sha256:46760b91cce85c359ba38a8da795d4382c3403091c7f1fe2f73a1052d2d52235)
```

```json
{
  "bindingMode": "raw",
  "bundleDigest": "",
  "planDigest": "sha256:3f308d8b90eec31898a08877c367d192c66e90ae3dc79530a1729a408d09b2b3",
  "dbtProjects": {
    "transform": {
      "digest": "sha256:46760b91cce85c359ba38a8da795d4382c3403091c7f1fe2f73a1052d2d52235",
      "files": {
        "dbt_project.yml": "sha256:aacfefbe06d7fd4da014d73e6803ba0277150c8ed3a1f69626dd3aef93c2d3c8",
        "models/plots.sql": "sha256:46993d097db6b1fb4986d1c00777033f2e73247469e658e79e0410607bfb2f09"
      }
    }
  }
}
```

The binding itself does not fail the plan. A build whose project cannot be bound is recorded as `{"unbound": "<why>"}`, the plan prints a `dbt project NOT bound` line and logs a warning (`plan_dbt_project_unbound`), and `fluid apply` refuses the plan until `fluid plan` runs where the project is. A Databricks job build is the exception: the OpenTofu emitter check reads its project too (see [What `fluid plan` refuses](#what-fluid-plan-refuses)), and refuses a missing project, a symbolic link, a file over 2 MiB, a file it cannot read, or a project over 1000 files or 20 MiB, with exit 1 and no `plan.json`. The reason names paths relative to the contract, so two plans of one contract made in two directories record the same `dbtProjects`. A project is unbound when:

- the build's `repository` holds no `dbt_project.yml`, or resolves outside the contract's workspace;
- the `repository` is a template such as `{{ env.DBT_DIR }}`, since the project it names is known only when the build runs;
- the project holds a symbolic link, or a file dbt reads inside a hidden or `__pycache__` directory (as a local build, which `fluid bundle` also refuses);
- the project is over the limits [`fluid bundle`](./bundle.md#the-dbt-project-of-a-dbt-build) applies, or cannot be read;
- the build has no `id`: nothing is recorded, the plan warns (`plan_dbt_project_unnamed`) and `fluid apply` refuses it until the build has one.

```text
dbt project NOT bound: transform (no dbt_project.yml for repository './dbt', or it resolves outside the contract's workspace. fluid plan binds the dbt project a build runs: check it out beside the contract, or point repository at it)
```

`fluid apply` checks the files before anything runs: see [The dbt project](./apply.md#the-dbt-project), including what it refuses and the one checkout rule. A tool that plans each contract alone in an empty temporary directory finds no project there, so it gets unbound dbt builds, and `fluid apply` refuses those plans.

A bundle is never re-overlaid: `fluid plan bundle.tgz --env prod` on a bundle built for `dev` is refused with `bundle_env_mismatch`. Plan the bundle without `--env`, or rebuild it with `fluid bundle <contract> --env prod --format tgz`.

## Planning the archive a document names

*(since 0.56.0, [forge-cli #1628](https://github.com/Agenticstiger/forge-cli/pull/1628))* A contract profile of the Open Data Product Specification 4.3 development draft (not released, it can change) can name a build archive and its checksum. `fluid plan --odps` checks the bundle being planned against it, before anything is loaded or written:

```bash
fluid plan product.tgz --odps product.odps.json
```

The bundle must be the `.tgz` itself. When its bytes differ, the command stops with `odps_contract_checksum_mismatch`. A profile that is missing or unusable stops it with `odps_contract_profile_missing` or `odps_contract_profile_invalid`. A profile that only refers to another (`$ref`) is not followed. [`fluid odps export --build`](./odps.md#the-4-3-development-draft) writes such a profile.

## Saving the OpenTofu plan (`--tofu`)

*(since 0.31.0, [forge-cli #898](https://github.com/Agenticstiger/forge-cli/pull/898))* Without `--tofu`, `fluid plan` never runs `tofu plan`, and `fluid apply` plans and applies in one step. A manual approval in CI then covers forge's abstract `plan.json`, not the OpenTofu diff that actually runs. With `--tofu`, the approval binds the OpenTofu plan:

```bash
fluid plan contract.fluid.yaml --env prod --out runtime/plan.json \
  --tofu --state-backend s3://<your-state-bucket>/fluid/sales.tfstate
fluid apply runtime/plan.json --yes
```

`--tofu` works for the providers whose apply runs OpenTofu (`aws`, `gcp`, `snowflake`, `confluent`, `databricks`). For a contract whose apply engine is `native`, such as `local`, it stops with `plan_tofu_unsupported`: plan it without `--tofu`.

It opens the OpenTofu engine the way `fluid apply` does: the same state backend, the same environment for `tofu`, the same `tofu init` (with the S3 lock), and the same guards before the plan, among them the [Iceberg catalog-move guard](./apply.md#iceberg-catalog-move-guard) and the packaging checks. It then adopts pre-existing resources and runs `tofu plan -out`. *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* On Snowflake, `fluid plan --tofu` also says ahead when the apply will stop because the plan takes a policy off a table (see [Snowflake policy removal gate](./apply.md#snowflake-policy-removal-gate)). The step runs after the bundle and sovereignty gates, so a refused plan leaves no saved plan behind. Next to `plan.json` it writes three files, each readable by the owner only (mode `0600`), named after `--out`:

| File | What it is |
| --- | --- |
| `plan.tfplan` | The saved OpenTofu plan. `fluid apply` runs it unchanged. |
| `plan.tfplan.json` | `tofu show -json` of that plan |
| `plan.gitlab-tofu.json` | The summary GitLab reads as `artifacts:reports:terraform` |

With `--out runtime/plan.json` they are `runtime/plan.tfplan`, `runtime/plan.tfplan.json` and `runtime/plan.gitlab-tofu.json`. The run prints the change counts as `tofu plan: +<add> ~<change> -<remove>` and the three file names.

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* **The environment's state.** With `--env`, `plan --tofu` plans against [that environment's own state](../concepts/state.md#one-state-per-environment), and the saved plan carries the environment, so `fluid apply plan.json` reads the same state. It is also how you answer, once, [which environment owns state kept without one](../concepts/state.md#state-kept-without-an-environment): add `--state-owner-env <answer>`, which `--help` does not list, and the same `--state-backend` the run passes. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* An answer that claims the shared `fluid/terraform.tfstate` for the environment first plans this contract against it, reading only: see [The shared key](../concepts/state.md#the-shared-key).

*(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The run also prints the target it bound, as `target:      aws account 111111111111, region eu-west-1`. When `tofu init` wrote a dependency lock, the plan writes it as a further file next to `plan.json`, `plan.terraform.lock.hcl` (named after `--out`, mode `0600`), and the `saved plan:` line lists it. A module that uses only built-in resources has no lock and no such file.

`plan.json` gains an `opentofuPlan` record, and `planDigest` covers it:

| Field | Holds |
| --- | --- |
| `planFile` | The file name of the saved plan, next to `plan.json` |
| `sha256` | `sha256:<hex>` of the saved plan's bytes |
| `provider`, `state` | The provider and the state location the plan was made for |
| `stateLineage`, `stateSerial` | The version of that state when the plan was made. Left out when the state could not be read |
| `changes` | The `add`, `change` and `remove` counts |
| `imports` | The addresses of pre-existing resources the plan adopts |
| `lockFile`, `lockSha256` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* The provider lock written with the plan, and its `sha256:<hex>`. Left out when there is no lock |
| `target` | *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* What the plan is bound to besides its state: see [The target a plan is bound to](#the-target-a-plan-is-bound-to) |

### The target a plan is bound to

*(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* OpenTofu applies a saved plan on whatever account the apply's credentials reach, and does not check it. So the plan records its target, and `fluid apply` reads the target again, before it applies or changes anything, and refuses another one. `target` holds:

| Field | Holds |
| --- | --- |
| `identity` | What the provider reads, as `{field: value}`: the fields below |
| `unread` | Each identity field the plan's runner could not read, with the reason |
| `backend` | A sha256 of the state backend block. Empty for local state |
| `tofu` | The `tofu` version |
| `providers` | The provider versions `tofu init` locked, by source address |

The identity comes from the module's `provider` block where forge sets one (the AWS region, from the binding's region), and otherwise from the environment `tofu` gets:

| Provider | Field | Read from |
| --- | --- | --- |
| `aws` | `account` | STS `GetCallerIdentity` with the run's credentials. It needs no IAM permission, and it needs `boto3` (`pip install 'data-product-forge[aws]'`) |
| `aws` | `region` | `provider.aws.region`, else `AWS_REGION`, else `AWS_DEFAULT_REGION`, else *(since 0.33.0, [forge-cli #1002](https://github.com/Agenticstiger/forge-cli/pull/1002))* the `region` of the profile in the shared config file (needs `boto3`) |
| `gcp` | `project` | `GOOGLE_PROJECT`, `GOOGLE_CLOUD_PROJECT`, `GCLOUD_PROJECT` or `CLOUDSDK_CORE_PROJECT`, in that order. The project of the credentials is not read |
| `gcp` | `region` | `GOOGLE_REGION`, `GCLOUD_REGION` or `CLOUDSDK_COMPUTE_REGION`, in that order. A missing region is not named as unread |
| `snowflake` | `organization`, `account` | `SNOWFLAKE_ORGANIZATION_NAME` and `SNOWFLAKE_ACCOUNT_NAME`. Forge sets both from `SNOWFLAKE_ACCOUNT` when it has the `<organization>-<account>` form, and a bare account locator leaves both unread. Stored in upper case |
| `databricks` | `host` | `DATABRICKS_HOST`. Stored in lower case, without a trailing `/` |

An identity field the run cannot read, such as the AWS account without `boto3` or credentials, is left out of `identity`, and the plan prints it, for example `account not bound: boto3 is not installed (pip install 'data-product-forge[aws]')`. A provider with no row here, `confluent` or a plugin installed through an entry point for one, binds no identity field, and still binds the backend and the `tofu` and provider versions. *(since 0.33.0, [forge-cli #1002](https://github.com/Agenticstiger/forge-cli/pull/1002))* The plan then prints `target: forge reads no account, project or host for <provider>, so the saved plan is not bound to one`, and logs it at WARNING as `plan_tofu_target_provider_unbound`.

The machine that applies the saved plan needs `boto3` too: without it `fluid apply` cannot read the account the plan is bound to and refuses with `apply_plan_digest_tofu_plan_target_unverified`.

*(since 0.33.0, [forge-cli #1002](https://github.com/Agenticstiger/forge-cli/pull/1002))* The AWS profile is `AWS_PROFILE`, else `AWS_DEFAULT_PROFILE`, the order of the SDK that the `hashicorp/aws` provider is built on. With neither set, the profile is `default`. It is the profile for the account lookup and for the region fallback in the row above. [Applying a saved OpenTofu plan](./apply.md#applying-a-saved-opentofu-plan) lists what `fluid apply` refuses.

**Brownfield adoption.** A saved plan carries the state it was made from, so planning must leave the state as it was. Adoption runs `tofu import` to confirm each resource exists, hands the import back with `state rm`, and puts it into the plan as an `import` block. The reviewer sees the resource listed as to be imported, and the apply does the import. If the hand-back fails, the plan stops with `plan_tofu_adoption_not_released` and prints the `tofu state rm` command to run.

**Lake Formation addresses.** *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* With `--tofu`, the plan moves the Lake Formation resources of an earlier release to their new addresses and lists each move: see [Lake Formation resources with a new address](./apply.md#lake-formation-resources-with-a-new-address).

**More that the OpenTofu plan reports.** *(since 0.56.0)*

- A BigQuery column that the live table has and the contract does not name: the plan says that the apply will stop, without the names. `--allow-data-loss` lets the drop through ([forge-cli #1600](https://github.com/Agenticstiger/forge-cli/pull/1600)).
- After a lost state, a partitioned BigQuery table and forge's own partitioned Glue table are kept, where nothing in them would change ([forge-cli #1600](https://github.com/Agenticstiger/forge-cli/pull/1600), [forge-cli #1588](https://github.com/Agenticstiger/forge-cli/pull/1588)).
- A table that forge only maintains: a table or bucket that does not exist stops the plan (`maintained-table-missing`), and one that does not carry this product's marker needs `--adopt-tables` where Lake Formation settings or a bucket policy would be written ([forge-cli #1557](https://github.com/Agenticstiger/forge-cli/pull/1557)).
- A state file or data directory behind a link that leads outside the project stops the run with `output_path_leads_outside` ([forge-cli #1541](https://github.com/Agenticstiger/forge-cli/pull/1541)).
- On a timeout, Ctrl-C or SIGTERM, forge waits up to 30 seconds for OpenTofu to give back its state lock, so the command can take that long to end. On Windows OpenTofu is stopped as before ([forge-cli #1547](https://github.com/Agenticstiger/forge-cli/pull/1547)). OpenTofu runs without the terminal: sign in to a credential helper before the command.

**A trashed Databricks alert.** *(since 0.45.0, [forge-cli #1175](https://github.com/Agenticstiger/forge-cli/pull/1175))* `fluid plan --tofu` writes state for one reason: it drops an alert in the trash, so the reviewed plan shows the re-create. An owner alert that someone deleted in the workspace goes to the trash, where Databricks keeps it 30 days and still returns it, so OpenTofu would read it as present and plan nothing. Before it plans, `fluid plan --tofu` reads each owner alert in the state as the apply's identity and runs `tofu state rm` on a trashed one, with a line naming its address. The plan then creates the alert again, or leaves it in the trash when the contract no longer asks for it, and the trashed copy stays in the trash. Without `databricks-sdk`, or when the read fails, the alert is left as it was, with a note. It runs `tofu state rm` only for an alert the read finds trashed.

A state that refuses the write stops the run before anything is planned, with `opentofu_trashed_not_dropped`. Nothing is planned or applied, and the state is as it was:

```text
❌ opentofu_trashed_not_dropped  [ERR_OPENTOFU_TRASHED_NOT_DROPPED]
  error: what is in the trash could not be dropped from the state, so the plan would still count it: <the tofu diagnostic>
  💡 Suggestions
  • Run tofu -chdir=<the contract's OpenTofu workdir> state rm <address>, then fluid apply again
```

The next step is to run the plan again with a role that may write the state, or to run the printed `tofu state rm` command and then plan again. The role that runs `fluid plan --tofu` for a Databricks contract therefore needs to write the state, as the role that applies does. See [`fluid apply`](./apply.md#a-trashed-databricks-alert).

Other errors:

| Event | Meaning |
| --- | --- |
| `plan_tofu_unsupported` | The contract's apply engine is not OpenTofu |
| `plan_tofu_show_failed` | `tofu show -json` could not read the plan it just saved |
| `plan_tofu_adoption_not_released` | An adopted resource could not be released from state; see above |
| `opentofu_trashed_not_dropped` | *(since 0.45.0)* A trashed Databricks owner alert could not be removed from the state; see above |

::: warning What to know before you store a saved plan
- **The plan files are plaintext.** `plan.tfplan.json` holds every sensitive value in clear, as `tofu show -json` does. Mode `0600` does not protect a CI artifact download. Keep them in protected, short-lived job artifacts. With [`FLUID_STATE_ENCRYPTION`](./apply.md#state-and-plan-encryption) set, OpenTofu encrypts the saved plan.
- **The digests are not signatures.** `planDigest` and `opentofuPlan.sha256` catch a plan that was changed by accident or by an edit. They do not prove who wrote it. Store the plan artifacts where only the plan job can write them, as for any `tofu apply <planfile>`: a forged saved plan can do anything OpenTofu can do on the apply runner.
- **Planning writes state.** `fluid plan --tofu` moves a legacy state key as `fluid apply` does, and its adoption imports and then removes. *(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* With `--state-owner-env` it copies the old state to the environment's location, or records that it is not this environment's. *(since 0.45.0, [forge-cli #1175](https://github.com/Agenticstiger/forge-cli/pull/1175))* On Databricks it also drops an owner alert that sits in the workspace trash from the state before it plans (see [An alert in the workspace trash](../providers/databricks.md#emailing-the-owner)). Apart from that, the net content of the state is unchanged, but the plan role needs write access to the state, and to the lock.
- **Plan and apply must share a remote state.** Local state in a CI workspace does not reach the apply job, and the plan is then refused as stale or as made for another state. *(since 0.33.0, [forge-cli #999](https://github.com/Agenticstiger/forge-cli/pull/999))* With a state backend that both runners reach, a plan made on one runner applies on another, at another checkout path: hand over `plan.json`, the saved plan and the lock. A plan made against existing local state that the applying runner does not have is refused as `apply_plan_digest_tofu_plan_state_missing`. A first plan on local state is not refused, but the state it creates stays on the runner that applied it.
:::

## Sovereignty gate (since 0.15.0)

*([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* `fluid plan` checks the contract's sovereignty policy by default, before it plans. It asks the built-in policy engine, the checker [`fluid validate`](./validate.md) runs, and refuses what `validate` refuses:

- Under `enforcementMode: strict`, the schema default, the findings that block include a binding outside `allowedRegions`, one in a region of another jurisdiction, and one on AWS, GCP, Azure, Databricks or *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* Snowflake that declares no region (the platform would pick it). For a Snowflake binding, set `location.region` to the account's region: [The binding's region](../providers/snowflake.md#the-binding-s-region).
- In every mode, a binding in a region listed in `deniedRegions` blocks.

A refusal exits 1 with `ERR_SOVEREIGNTY_VIOLATION` and writes no plan. A plan file an earlier run left at `--out` stays as it was. The check builds no provider, so it needs no cloud SDK and no credentials. When nothing blocks it prints nothing, and the plan is written as before: for a contract with no `sovereignty` block, and for one whose findings are only warnings or info lines (under `advisory` or `audit`, every finding but a denied region). The exception is a region written as a placeholder: *(since 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* when nothing blocks, `plan` still prints one line for each finding about such a region.

*(since 0.55.0, [forge-cli #1502](https://github.com/Agenticstiger/forge-cli/pull/1502))* A region written as `{{ env.NAME }}` is checked by the value of the variable. A variable that is not set is reported as not read, and a `strict` policy with `allowedRegions` or a `jurisdiction` refuses it. A variable whose name reads as a secret's is not filled in.

This is the refusal on 0.30.0 for a contract with `enforcementMode: strict`, `allowedRegions: [eu-central-1, eu-west-1]`, `deniedRegions: [us-west-2]` and one binding in `us-west-2`:

```text
Sovereignty check: 3 finding(s)  — source: built-in policy engine, enforcementMode=strict
  - ❌ [customer_events] Region 'us-west-2' is explicitly denied by sovereignty policy
   💡 Use one of the allowed regions: eu-central-1, eu-west-1
  - ❌ [customer_events] Region 'us-west-2' not in allowed regions list
   💡 Allowed regions: eu-central-1, eu-west-1
  - ❌ [customer_events] Region 'us-west-2' (jurisdiction: US) does not match required jurisdiction: EU
   💡 Consider using regions in EU jurisdiction

❌ Sovereignty check FAILED — enforcementMode is 'strict'.
❌ sovereignty_violation  [ERR_SOVEREIGNTY_VIOLATION]
  command: plan
  contract: .../contract.fluid.yaml
  errors: ["[customer_events] Region 'us-west-2' is explicitly denied by sovereignty policy", "[customer_events] Region 'us-west-2' not in allowed regions list", "[customer_events] Region 'us-west-2' (jurisdiction: US) does not match required jurisdiction: EU"]
  message: The contract's sovereignty policy (enforcementMode strict) blocks where it puts data, so fluid plan wrote no plan.
...
```

Each finding names its expose in brackets, and the error carries the findings as `errors`. The suggestions printed after it are listed under [`sovereignty_violation`](../advanced/error-codes.md#sovereignty-violation).

Up to 0.29.0 the check was opt-in: plain `fluid plan` wrote a plan for this contract and exited 0. To write the plan anyway now, pass [`--no-check-sovereignty`](#no-check-sovereignty).

::: warning Behavior change in 0.30.0
A script or pipeline that runs `fluid plan` on a contract `fluid validate` refuses for sovereignty now stops at plan, with exit 1 and no plan file. See [Changes in 0.30.0](../upgrading.md#changes-in-0-30-0).
:::

### `--check-sovereignty`

`--check-sovereignty` runs the same check first. If nothing blocks, plan then resolves a verdict and prints it, naming which source answered, in a fixed order:

1. The target provider's `validate_sovereignty` hook, when it returns a verdict.
2. Otherwise the **built-in policy engine** — the same sovereignty checker `fluid validate` runs, so the two stages cannot reach opposite verdicts on the same contract.
3. Otherwise `Sovereignty check: NOT CHECKED`, which is also what a contract declaring no `sovereignty` block gets. Exit code stays 0.

On `aws` the answer comes from the built-in policy engine, because the provider has no hook:

```
Sovereignty check: PASS  — source: built-in policy engine, enforcementMode=strict; the aws provider has no sovereignty hook
```

Since 0.17.0 the `gcp` provider has a hook, so a `gcp` contract is answered by the provider. The hook runs the same contract checks and then checks where the plan would put things: the planned actions and the OpenTofu resources the apply would emit, such as the BigQuery dataset and the Cloud KMS key ring. A binding with no region is checked as the placement the platform would give it, which for BigQuery is `US`. This is real output for a contract whose allowed region is `europe-west1`, first with its binding in that region and then in `us-central1`:

```
Sovereignty check: PASS  — source: gcp provider hook
```

```
Sovereignty check: 10 violation(s)  — source: gcp provider hook
  - orders: Region 'us-central1' not in allowed regions list
  - orders: Region 'us-central1' (jurisdiction: US) does not match required jurisdiction: EU
  - dataset_sales: Region 'us-central1' not in allowed regions list
  ...
  - google_kms_key_ring.gold_sales_orders_v1_sales_kms: Region 'us-central1' not in allowed regions list
  ...
❌ sovereignty_violation  [ERR_SOVEREIGNTY_VIOLATION]
```

*([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* The second output predates 0.30.0. Now the default check runs first and refuses that contract under `strict` before the hook is asked: 0.30.0 prints the built-in engine's two findings for the `us-central1` binding (`not in allowed regions list` and the jurisdiction mismatch) and writes no plan. The hook's verdict is printed when the engine finds no error.

The pipeline `fluid generate ci --system github` writes runs `fluid plan ... --check-sovereignty` in its plan job, and the Jenkins pipeline's stage 6 does the same.

A failing check prints a `Sovereignty check: N finding(s)` header naming the source, then its findings as a bulleted list, then `❌ Sovereignty check FAILED`, and **exits 1**. *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* It writes no plan, as the default check does. Up to 0.29.0 the plan file was still written, and only the non-zero exit stopped a pipeline.

On `0.14.1` and earlier none of that happened. No shipped provider implemented `validate_sovereignty`, the hook helper returned an empty violation list for a hook that was absent (and for one that raised, because the invoker swallows the exception and hands back its first argument), and an empty list rendered as `Sovereignty check: PASS` with exit 0 — printed on contracts `fluid validate` rejects with two residency errors. The flag was also skipped outright when the provider failed to build. `PASS` is now printed only when a check actually ran and found nothing.

::: warning Behavior change in 0.15.0
A pipeline that already passes `--check-sovereignty` moves from a step that could only ever be green to one that can fail. Two rules decide whether it blocks: a region named in `deniedRegions` is an **error in every mode**, and everything else follows the contract's own `sovereignty.enforcementMode`, whose default is `strict`. Full table: [Governance → Sovereignty enforcement modes](../advanced/governance.md#sovereignty-enforcement-modes-since-0-15-0).
:::

### `--no-check-sovereignty`

*([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* `--no-check-sovereignty` skips the check and writes the plan whatever the policy says:

```bash
fluid plan contract.fluid.yaml --no-check-sovereignty --out runtime/plan.json
```

```text
⚠️  Sovereignty check skipped (--no-check-sovereignty): the plan is written whatever the contract's sovereignty policy says.
```

It also logs a WARNING with the event `sovereignty_check_skipped`, so the skip is on record. It changes nothing in `fluid apply`, which keeps its own checks; [Where sovereignty is enforced](../advanced/governance.md#where-sovereignty-is-enforced) lists them.

## What `fluid plan` refuses

*(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* Before it writes `plan.json`, `fluid plan` runs the refusals that `fluid apply`'s OpenTofu emitter raises, for each provider that applies through OpenTofu (`aws`, `gcp`, `snowflake`, `confluent`, `databricks`, and a plugin installed through an entry point). Through 0.44.0 the plan was written and `fluid apply` refused the contract after it had been reviewed.

A refusal fails the plan: exit 1, the error `fluid apply` gives (`unsupported_binding`, its `kind` and the fix), and no `plan.json`. A plan file an earlier run left at `--out` stays as it was. For a Databricks contract with a rule no dbt test can run:

```text
CLI command error
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: databricks-job-dq-rule
  error: builds[0] (transform) expose 'orders': rule 'orders_drift' (drift_detection) has no check of the table as it stands here: an anomaly or a drift is judged against the table's history.
  remediation: ['Check it with fluid test against the deployed table (it reads an anomaly_detection threshold as a row count), or remove it from this expose.']
```

A refusal that depends on where `fluid apply` runs is a warning, and the plan is written, since the plan and the apply may run with different variables. The warning says what the apply needs, as `apply refuses unless <what>`, where `<what>` is a clause such as `DATABRICKS_WAREHOUSE_ID is set` or `FLUID_SPARK_GLUE_JARS_URL names the jar prefix`:

```text
{"time": "2026-12-04T06:39:49Z", "level": "WARNING", "name": "fluid.cli", "message": "apply refuses unless DATABRICKS_WAREHOUSE_ID is set: databricks-warehouse-unset: DATABRICKS_WAREHOUSE_ID is not set. Every Unity Catalog table statement runs on a SQL warehouse, and the warehouse comes from the environment, never the contract.", "event": "plan_emitter_refusal_depends_on_environment", "provider": "databricks"}
```

These refusals become a warning:

- An unset `DATABRICKS_WAREHOUSE_ID` (`databricks-warehouse-unset`), or an operator allowlist that does not list what the contract names: `FLUID_DATABRICKS_RUN_AS_ALLOWLIST` for a service principal, and the Spark allowlists.
- An unset `FLUID_SPARK_GLUE_JARS_URL` on AWS (`spark-glue-jars-unset`).
- Any refusal while a `{{ env.* }}` value in the contract is not set where the plan runs, since the plan cannot tell which refusals the value would clear. `plan.json` keeps the placeholder as written, and `fluid apply` still refuses.
- Any refusal when the plan is made from a bundle and the contract file the bundle was made from is not found where the plan runs, since the dbt project a Databricks job uploads is read from the checkout the bundle was made in. A bundle copied away from its workspace is such a case: its `<bundle>.provenance.json` is missing, or names a file that is gone. The warning says `apply refuses unless it runs in the checkout this bundle was made in`.

What the check does and skips:

- It runs offline and in memory: the provider's `emit_refusals` where it has one (no module is built), otherwise the module `fluid apply` builds, with no state backend, no `tofu`, no file written and no cloud call. Credentials come from the environment only, never the keyring or a secret store.
- A plan the provider's own validator rejects (an S3 bucket name under 3 characters, say) also fails the plan, with `planner_failed` and no `plan.json`.
- A streaming plan, and `fluid plan --tofu`, skip it. `--tofu` builds the module itself, at its own step.
- An error in the check that is not a refusal is a warning (`plan_emitter_check_skipped`), and the plan goes on. *(since 0.52.0, [forge-cli #1373](https://github.com/Agenticstiger/forge-cli/pull/1373))* An AWS schedule the planner refuses is not such an error: it fails the plan, as `fluid generate iac`, `fluid diff` and `fluid apply` do. Through 0.51.x it ended as the warning `plan_emitter_check_skipped` or `schedule_planner_failed` and the plan was written. *(since 0.54.0, [forge-cli #1483](https://github.com/Agenticstiger/forge-cli/pull/1483))* An AWS planner that cannot plan the contract is not such an error either: the plan fails and no `plan.json` is written. It stays a warning while a `{{ env.* }}` value the contract uses is not set. A contract with several clouds and no `--provider` is not checked.
- A Spark refusal that no operator list can clear fails the plan with `plan_spark_refused`.
- For AWS, an unset `FLUID_SPARK_GLUE_JARS_URL` is reported after every refusal the contract itself decides. On its own it is the warning above. When the contract is also refused for a reason of its own, the plan fails with that refusal, and the unset prefix shows only once that is fixed.

A pull-request job that runs `fluid plan` on each changed contract now shows a refused contract as a failed plan. The refusal check adds nothing to `plan.json`.

*(since 0.54.0, [forge-cli #1422](https://github.com/Agenticstiger/forge-cli/pull/1422))* A Snowflake name that cannot be quoted (a double quote, a control or format character, or more than 255 characters) is such a refusal, with the kind `snowflake-identifier-invalid`. See [Names Snowflake cannot take](../providers/snowflake.md#names-snowflake-cannot-take).

*(since 0.54.0, [forge-cli #1424](https://github.com/Agenticstiger/forge-cli/pull/1424))* So is an `orchestration.tasks` entry that a Snowflake task cannot be made of as written, or that has no database to be created in, with the kind `snowflake-task`. See [Tasks from `orchestration.tasks`](../providers/snowflake.md#tasks-from-orchestration-tasks).

### Refused since 0.56.0

*(since 0.56.0)* `fluid plan` also exits `1` on these, and writes no `plan.json`. `fluid validate` does not report the first two.

| Refused | Error |
| --- | --- |
| A contract with a cloud expose beside a local one. Not refused with `--mode amend-and-build` or `replace-and-build`, or with `--provider <cloud>`, which applies what is on that cloud. The message names the exposes of each side and how to apply each part ([forge-cli #1579](https://github.com/Agenticstiger/forge-cli/pull/1579)). A `data_profile` expose may stay. | `apply_mixed_providers` |
| A build whose `properties.language` is `python`, `pyspark`, `scala` or `r`, that would run as SQL and writes a local expose. A plan for `amend-and-build` or `replace-and-build` passes it, and `fluid apply` refuses it when it would run the build ([forge-cli #1522](https://github.com/Agenticstiger/forge-cli/pull/1522)) | The message names the build and the language |
| `image_signature` in `properties.airbyte`, `properties.kafka-connect` or `properties.debezium` of a build ([forge-cli #1568](https://github.com/Agenticstiger/forge-cli/pull/1568)) | The message names the build and says where a signature can be enforced |
| A `binding.location.bucket` written as an address, such as `s3://lake` or `lake/raw` ([forge-cli #1566](https://github.com/Agenticstiger/forge-cli/pull/1566)) | `bucket_is_an_address` |
| Two objects of the contract at one OpenTofu address on Snowflake, AWS or Google Cloud ([forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609)) | The message names both objects |
| Two BigQuery tables whose restricted columns would get one policy tag ([forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529)) | The message names the two tables |
| Two `kafka-connect` or `debezium` builds that lead to one connector name, or two Debezium builds with one `server_name`, on one cluster ([forge-cli #1535](https://github.com/Agenticstiger/forge-cli/pull/1535)) | The message names the builds |
| *(since 0.58.0)* Two builds that would read one replication slot of one database | The message names the slot and both builds |
| *(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* A task with `accessControl.approvalRequired: true`, where the contract declares work that starts by itself ([why](../advanced/airflow.md#a-task-that-asks-for-an-approval)) | `task_approval_not_waited`, naming the task |

`fluid validate` reports `image_signature`, a bucket, the two objects, the policy tags and the connector names; see [`fluid validate`](./validate.md#declarations-refused-since-0-56-0). It judges only a bucket the contract writes out, while `fluid plan` also judges a `{{ env.NAME }}` by its value where the variable is set.

### Governance a target does not apply

*(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* `fluid plan` prints the notes [`fluid validate`](./validate.md#governance-a-target-does-not-apply) gives for governance a target does not apply, each on a line that starts `Note: `, before the plan block: a local expose that declares `accessPolicy.grants`, `policy.authz` or `lifecycle.expire: true`, and an AWS or GCP expose that declares `policy.authz.readers` or `writers` that no grant is written from. For a local expose that declares all of them:

```text
Note: exposes[members]: a local apply holds no access control, because a local file has no principals: nothing enforces accessPolicy.grants, policy.authz.writers on a local file; policy.authz.readers is enforced only when the MCP output port serves the file.

Note: exposes[members]: lifecycle.expire does not apply to a local file, so nothing deletes it after the retention. Remove old files with your own job.
```

For an AWS binding that declares `accessPolicy.grants` and no `governance.lakeFormation.grants`, it prints the warning `fluid validate` gives, on a line that starts `Warning: `:

```text
Warning: accessPolicy.grants are not enforced on aws binding(s) members: the AWS emitter does not write accessPolicy, and these bindings declare no governance.lakeFormation.grants, the AWS form of who may read the table. Add them to the aws overlay's binding (column restrictions then narrow them).
```

The plan is written unchanged and the run exits `0`. Nothing is written to `plan.json`, so no plan digest moves. `policy.privacy.rowLevelPolicy` on an AWS or GCP expose is refused instead, with kind `aws-governance-unmapped` or `gcp-governance-unmapped` and no `plan.json`; see [Governance binding checks](./validate.md#governance-binding-checks-since-0-17-0). `fluid apply` prints the same notes.

### Declared masking

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* An expose that declares `policy.privacy.masking` on AWS, GCP or Snowflake draws a note that `fluid plan` prints on a line that starts `Note: `, before the plan block. It is the note [`fluid validate`](./validate.md#masking-that-nothing-applies) gives: the build that writes the expose, or whatever lands its rows when no build writes it, must treat the columns, and `fluid verify` checks the landed values. The plan is written unchanged and the run exits `0`. *(since 0.57.0)* An acquisition build on `dlt`, `meltano`, `airbyte`, `debezium` or `kafka-connect` that cannot treat the columns stops the plan. Databricks keeps refusing the declaration.

On the local provider a `mask`, `hash`, `tokenize` or `encrypt` rule, or any other strategy that leaves a value shape to check, draws a note too, saying what `fluid apply` will check: see [Masked columns the local apply writes](../providers/local.md#masked-columns-the-local-apply-writes). A `scale`, `shift`, `permute` or `k_anonymity` rule on a local expose is refused, with exit `1` and no `plan.json`:

```text
❌ local_masking_unapplied  [ERR_LOCAL_MASKING_UNAPPLIED]
  error: expose 'members': the local apply cannot check policy.privacy.masking (email (scale)). The local provider writes the expose as its data holds it, ... cannot show it was applied.
  hint: Land the expose with an acquisition build on DuckDB, which masks at landing (fluid apply --mode amend-and-build), or remove the rule.
```

A contract of `fluidVersion` 0.7.6 or older that sets a consumer's `audience` or `clearance` is refused as well, with the advice to declare 0.7.7: see [Consumer checks](./validate.md#consumer-checks-0-7-7).

### Snowflake: what the plan reads from the account

*(since 0.53.0)* Plain `fluid plan` reads nothing from a Snowflake account. These checks read it in the OpenTofu plan, so they run in `fluid plan --tofu`, in the plan step of `fluid apply` and in a module from [`fluid generate iac`](./generate-iac.md) that you plan by hand with `tofu plan`. Each stops before any change, with exit code `1`, and `fluid apply` shows it as `opentofu_plan_failed` with a `kind`, the message and the fix:

| Check | The plan stops when | `kind` |
| --- | --- | --- |
| The roles the contract names *([forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404))* | `SHOW ROLES`, run as the role that runs the plan, lists no role of the exact name that a grant, column restriction or row filter names | `snowflake-role-missing` |
| The region *([forge-cli #1400](https://github.com/Agenticstiger/forge-cli/pull/1400), since 0.52.0)* | The account's region (`SELECT CURRENT_REGION()`) differs from `binding.location.region` | `snowflake-region` |
| The account locator *(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* | The account the session is in (`CURRENT_ACCOUNT()`, with its region and cloud when the locator names them) is not the `binding.location.account` locator | `snowflake-account` |
| Lower case columns *([forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* | A table the module created earlier holds a plain column that is not written in upper case | `snowflake-column-guard` |

*(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* An account written as an organization and account name is compared before `tofu` starts, with the settings or the profile: see [The binding's account](../providers/snowflake.md#the-binding-s-account).

**A role that does not exist.** A grant to a missing role used to fail half way through an apply, and a column restriction or row filter that named one covered nobody. Create the role, or correct its name in the contract (an unquoted name is stored upper case; a quoted one keeps its case). A role that differs only by case does not count, and a role the running role cannot see fails the same way:

```text
❌ opentofu_plan_failed  [ERR_OPENTOFU_PLAN_FAILED]
  kind: snowflake-role-missing
  error: A grant, column restriction or row filter in the contract names the Snowflake role KEEPER, and SHOW ROLES returns no role of that exact name: the role does not exist, or the role running fluid apply cannot see it. ...
  remediation: ['Nothing was changed. Create each role named above, or correct its name in the contract, then run fluid apply again.']
```

**A table with lower case columns.** The module now writes a plain column name in upper case, as a build does, so a table it created earlier with lower case columns cannot take the new names, and the apply would stop half way. The plan stops first and prints one statement for each column. forge never renames a column: run them once, then plan or apply again:

```text
❌ opentofu_plan_failed  [ERR_OPENTOFU_PLAN_FAILED]
  kind: snowflake-column-guard
  error: "LIBRARY_DB"."CIRC"."LOANS" holds columns the module now writes in upper case, as a build does: book_id. The module never renames a column. Nothing was applied.
  remediation: ['Rename the columns once with these statements, then run the apply again:', 'ALTER TABLE "LIBRARY_DB"."CIRC"."LOANS" RENAME COLUMN "book_id" TO "BOOK_ID";']
```

A rename changes metadata only, and the mask, the row access policy and the column tags follow it. For an Iceberg table the statement is `ALTER ICEBERG TABLE`. A table a build already recreated needs nothing, and a table or schema that does not exist yet passes. The guard costs one `SHOW TABLES` and one `DESCRIBE` for each guarded table, about 0.2 to 0.5 s each. Each message is shown whole only when it is the single error of the plan, so a plan that also failed for another reason prints the end of its raw output, with secrets masked. *(since 0.54.0, [forge-cli #1426](https://github.com/Agenticstiger/forge-cli/pull/1426))* A long output is now read once, so the time to explain a failed plan no longer grows with the square of the output's length. [Column names](../providers/snowflake.md#column-names) has the rest.

**A region the tables do not know.** *([forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415))* A `binding.location.region` that the AWS, Azure and GCP region tables do not know passes `fluid validate`, and the OpenTofu plan prints a note that names the field and not the region, because the contract it reads is filled in from the environment. The plan still stops unless the account is in that region:

```text
  note: exposes[loans].binding.location.region names a region the AWS, Azure and GCP region tables do not know (its text is not shown here, since it may come from the environment), so no jurisdiction is read from it. The plan still stops unless the Snowflake account's region (SELECT CURRENT_REGION()) is this one.
```

**A table that keeps more than a day of Time Travel.** *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* For each plain table that declares `binding.properties.data_retention_time_in_days` above 1, the OpenTofu plan also reads the table's kind, with one `SHOW TABLES LIKE ... IN SCHEMA` of its own schema, because a transient table keeps 1 day at most. It is a read, not one of these checks: forge stops the plan on nothing it finds, a table found transient gets a note, and the module writes 1 day on it until a build makes it permanent. When the module creates the schema, a first apply reads the kind once the schema exists, so the plan shows the retention as known after apply. See [Transient tables](../providers/snowflake.md#transient-tables).

**A task or a row access policy that already exists.** *(since 0.54.0, [forge-cli #1460](https://github.com/Agenticstiger/forge-cli/pull/1460))* Before the OpenTofu plan, `fluid plan --tofu` and the plan step of `fluid apply` import each task of `orchestration.tasks` and each row access policy that already exists, in a database and a schema the product creates, so the plan has no create for it. In `fluid plan --tofu` the saved plan lists each one as an import. In the plan step of `fluid apply` each is already in state. An imported object whose attributes differ from the contract's is an update in place. An imported task takes the run state the contract declares, so the plan starts a task that is suspended, and suspends a task that is running when its entry sets `enabled: false`. *(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* One whose comment does not name the product is refused unless `--adopt-tables` is passed, as is an existing database, schema, table or Iceberg table: see [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object). See [A task or a row access policy that already exists](../providers/snowflake.md#a-task-or-a-row-access-policy-that-already-exists).

**A build that runs as a covered role.** *([forge-cli #1413](https://github.com/Agenticstiger/forge-cli/pull/1413), [forge-cli #1417](https://github.com/Agenticstiger/forge-cli/pull/1417))* `fluid plan` prints a note, with no session, when a restricted Snowflake expose and a build that runs on Snowflake meet: a role that holds a role a column restriction or row filter covers reads the masked values and the filtered rows, and writes them that way. `fluid apply` checks the build's role before it runs the build: see [A build that runs as a covered role](./apply.md#a-snowflake-build-that-runs-as-a-covered-role). *(since 0.54.0, [forge-cli #1430](https://github.com/Agenticstiger/forge-cli/pull/1430))* The note spells out a character in a contract name that a terminal would not show as written.

**A lower-case name.** *(since 0.54.0, [forge-cli #1422](https://github.com/Agenticstiger/forge-cli/pull/1422))* `fluid plan --tofu` and `fluid apply` print a note for a database, schema, table or view name that Snowflake reads as a different object quoted and unquoted, and nothing is renamed. Generating the dbt project of a governed table that a dbt build writes does refuse such a name. See [Names Snowflake cannot take](../providers/snowflake.md#names-snowflake-cannot-take).

**A semantic view.** *(since 0.54.0, [forge-cli #1462](https://github.com/Agenticstiger/forge-cli/pull/1462))* `fluid plan --tofu` and `fluid apply` note each semantic view the module makes from an expose's `semantics`: its name, how many dimensions and metrics it holds, the roles that get `SELECT` on it, and that a change to its definition replaces it, so its queries fail until the apply has created it again. *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A table whose semantics do not fit a view gets none: `fluid plan --tofu` and `fluid apply` name the table, the reason and what to change, and the plan goes on. When the plan would drop a view that an earlier apply created for such a reason, or because its table, or a table it joins, now has column restrictions or row filters, `fluid plan --tofu` says that the apply will stop. See [Semantic views](../providers/snowflake.md#semantic-views).

**Column descriptions.** *(since 0.56.0, [forge-cli #1537](https://github.com/Agenticstiger/forge-cli/pull/1537))* `fluid plan --tofu` and `fluid apply --dry-run` name the columns of existing Snowflake tables whose comment the apply would update to the contract's description, up to ten for each table, whether the description changed or the comment was edited by hand: `column descriptions to update, 1 column of ANALYTICS.PUBLIC.LOANS: FINE`. See [Column comments](../providers/snowflake.md#column-comments).

**A row expiry.** *(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* `fluid plan --tofu` and `fluid apply` say what each Snowflake storage lifecycle policy deletes, when and at what cost, and `plan --tofu` says ahead when the apply will need `--allow-data-loss`. See [Row expiry](../providers/snowflake.md#row-expiry).

### Snowflake compute classes

*(since 0.56.0, [forge-cli #1595](https://github.com/Agenticstiger/forge-cli/pull/1595), [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* Under `planDigest`, the plan records the compute class, warehouse, statement timeout, queued statement timeout and source of each Snowflake build that a `fluid.compute.yaml` applies to (`attribution.compute` in `plan.json`). A build the contract names a warehouse for is left out, and so are a build whose runner applies no class, such as an acquisition build, and a build with no class when the policy has no default class. A plan of a bundle reads the compute policy the bundle carries. A `dbt-snowflake` build records no statement timeout. A plan made where the policy cannot answer says so, and an apply of it is refused. See [`fluid compute`](./compute.md).

## Examples

### Basic plan

```bash
fluid plan contract.fluid.yaml
fluid plan contract.fluid.yaml --verbose
fluid plan contract.fluid.yaml --env prod --out runtime/prod-plan.json
```

### With HTML visualization (mermaid DAG)

```bash
fluid plan contract.fluid.yaml --html
# writes plan.json + plan.html in the current directory
```

The HTML report contains:

- A mermaid `graph TD` of the action DAG with per-mode colour coding
- A legend for the colour classes
- A collapsible raw-JSON drill-down for each action

Opening `plan.html` in a browser loads mermaid from `cdn.jsdelivr.net` (required online on first view). `securityLevel: 'strict'` is set in the mermaid init call; action ID / op strings flow through `html.escape(quote=True)` before rendering, so malicious contract values cannot smuggle `<script>` into a label.

For a richer DOT / Mermaid action-graph export, use [`fluid viz-graph`](#visualizing-the-plan-—-fluid-viz-graph) below — `plan` itself only emits the JSON plan and the optional `--html` summary.

### Hand-off to apply

```bash
fluid plan contract.fluid.yaml --env prod --mode amend --out runtime/plan.json
fluid apply runtime/plan.json --mode amend --yes
# apply re-verifies bundleDigest + planDigest, the mode and the env before any DDL
```

`amend` is the default, so `--mode amend` may be left off on both sides. For any other mode, pass the same `--mode` to both commands: `fluid apply` refuses a plan whose recorded mode differs, with `apply_plan_mode_mismatch`.

## Notes

- `plan` is the safest place to preview a provider override or environment overlay before you run `apply`.
- *(since 0.27.0, [forge-cli #813](https://github.com/Agenticstiger/forge-cli/pull/813))* For a contract with `builds`, `plan` prints the warning [`fluid validate` gives](./validate.md#an-id-the-build-phase-refuses) for an `id` or `builds[].id` the build phase refuses, and still writes the plan, whatever `--mode` says. `fluid apply` in a build mode refuses that id before it applies anything; see [Build ids](./apply.md#build-ids).
- The generated plan can be passed to [`fluid apply`](./apply.md) — the digests pin the apply to exactly this plan. Made with `--tofu`, the plan also binds the OpenTofu plan, and the apply runs that one.
- When planning from a tgz bundle directly, `bundleDigest` is populated from `MANIFEST.json`. When planning from a raw YAML contract, `bundleDigest` is an empty string and `planDigest` is verified. Through 0.44.0 that was all that was verified. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* The files of each dbt build's project are verified too.

## Visualizing the plan — `fluid viz-graph`

`fluid plan --html` emits a quick HTML summary alongside `runtime/plan.json`. For richer visualization — themed lineage and build-DAG diagrams — use `fluid viz-graph`:

```bash
fluid viz-graph CONTRACT [options]
```

### Key options

**Input / output**

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to `contract.fluid.yaml` (positional). Optional, and ignored, when `--mesh` is used. |
| `--env ENV` | Apply an environment overlay |
| `--plan PATH` | Overlay a saved `runtime/plan.json` so build actions are shown on the graph |
| `--out PATH`, `--output PATH` | Output file path (default: `runtime/graph/contract.svg`) |
| `--mesh` | Mesh mode: walk `**/*.fluid.yaml` under the mesh root and render the cross-product DAG (SDP→ADP→CDP) built from each contract's `consumes[]`, instead of one contract's internal DAG. |
| `--mesh-root DIR` | Root directory for the mesh-mode walk. Default `.`. Ignored without `--mesh`. |

**Format & appearance**

| Option | Description |
| --- | --- |
| `--format {dot,svg,png,html,mermaid,json}` | Output format (default: `svg`). `svg` / `png` / `html` need Graphviz; `dot` / `mermaid` / `json` are pure-text. Passing `mermaid` or `json` without `--mesh` is rejected with `ERR_VALIDATION_ERROR`. |
| `--theme NAME` | Color theme: `dark` (default), `light`, `minimal` or `blueprint` |
| `--custom-theme PATH` | Path to a custom theme JSON/YAML file |
| `--rankdir {LR,TB,RL,BT}` | Graph layout direction (default: `LR`) |
| `--title TEXT` | Custom title for the graph |

**Content**

| Option | Description |
| --- | --- |
| `--show-legend` | Add a legend explaining node types |
| `--collapse-consumes` / `--collapse-exposes` | Collapse consumed sources or exposed artifacts into one node each |
| `--show-descriptions` | Include descriptions in node labels |
| `--hide-metadata` | Hide domain / layer metadata tags |
| `--max-label-length N` | Max label length before truncation (default: `50`) |

**Behavior**

| Option | Description |
| --- | --- |
| `--open` | Open the output file in the default viewer when done |
| `--force` | Overwrite an existing output file without prompting |
| `--quiet` | Suppress non-error output |
| `--graphviz-args ...` | Extra args passed through to Graphviz `dot` |
| `--debug` | Enable debug output and keep intermediate files |

### Examples

```bash
fluid viz-graph contract.fluid.yaml
fluid viz-graph contract.fluid.yaml --format html --theme dark --open
fluid viz-graph contract.fluid.yaml --plan runtime/plan.json --show-legend
fluid viz-graph contract.fluid.yaml --out docs/graph.svg --title "Customer Churn Pipeline"
```

Requires Graphviz (`dot`) on `PATH` for `svg`, `png`, and the enhanced `html` output (`brew install graphviz` on macOS; `apt install graphviz` on Debian/Ubuntu). Without Graphviz, `fluid viz-graph --format svg` (and `png`, `html`) does not fail: it logs `graphviz_not_available_writing_dot`, writes the graph as DOT next to the requested output (`runtime/graph/contract.dot` for the default path) and exits 0. Use `--format dot` to ask for DOT directly. There is no `fluid graph` command. A compatibility entry point `fluid viz-plan` still exists for rendering a saved plan as HTML, but new work should prefer `fluid viz-graph --plan runtime/plan.json`.
