---
title: OpenTofu state
description: Where fluid apply keeps OpenTofu state for a cloud contract, how a remote key is chosen, the per-provider and per-environment keys and their one-time moves, and which commands read the state.
---

# OpenTofu state

`fluid apply` deploys a cloud binding (AWS, GCP, Snowflake, Confluent) by emitting an
OpenTofu module and running `tofu`. OpenTofu records what it created in a
**state**. The next apply, `fluid diff` and `fluid verify --state-drift` read
that state, so where it lives decides whether they see the real deployment.

Every apply, `--dry-run` included, prints where its state is. The bucket name
`acme-tfstate` in the transcripts on this page is illustrative: bucket names are
global, so use a bucket you own.

```console
$ FLUID_STATE_BACKEND=s3://acme-tfstate fluid apply contract.fluid.yaml --env aws --dry-run
...
OpenTofu engine — provider: aws
  module:      .fluid/iac/aws/analytics_customer_events_v1/main.tf.json
  state:       remote: s3://acme-tfstate/fluid/analytics.customer_events_v1/aws/terraform.tfstate (from FLUID_STATE_BACKEND)
...
```

## Local state

With no backend configured, state is a file in the contract's OpenTofu workdir:

```text
<workspace-dir>/.fluid/iac/<provider>/<contract id, with . and - as _>/
├── main.tf.json          # the module apply emitted
├── terraform.tfstate     # local state
└── .fluid-contract       # the contract id, since 0.55.0
```

`<workspace-dir>` is `--workspace-dir`, which defaults to the directory you run
`fluid apply` in, not the contract's directory. The directory is per
provider and per folded id. Ids that differ only in `.`, `-` or `_` fold to the
same directory; give such products different `--workspace-dir` values. A run for an environment uses a directory of its own
below this one: see [One state per environment](#one-state-per-environment).

*(since 0.55.0, [forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))* `fluid apply` writes the contract id to a file, `.fluid-contract`, beside the local state, one for each environment. See [Two contracts, one state location](#two-contracts-one-state-location).

Local state suits a laptop. A CI job usually starts from a clean checkout, and a
wiped local state makes the next apply plan every resource as new. Use a remote
backend there.

## Remote state

A backend spec is `s3://<bucket>[/<key>]` or `gcs://<bucket>[/<prefix>]`. The
backend block carries no credentials: `tofu` reads them from the environment.

| Where the spec comes from | Example | Resulting state |
|---|---|---|
| `--state-backend` with a key | `--state-backend s3://<your-state-bucket>/team/orders.tfstate` | Exactly that key. |
| `FLUID_STATE_BACKEND`, bucket only | `FLUID_STATE_BACKEND=s3://<your-state-bucket>` | `fluid/<id>/<provider>/terraform.tfstate` (GCS: prefix `fluid/<id>/<provider>`). |
| `--state-backend`, bucket only, contract with a `packaging` block | `--state-backend s3://<your-state-bucket>` | `fluid/<id>/<provider>/terraform.tfstate`, with `.` and `-` in the id folded to `_`. |
| `--state-backend`, bucket only, contract without `packaging` | `--state-backend s3://<your-state-bucket>` | S3: the shared key `fluid/terraform.tfstate`, for every such contract. GCS: no prefix, so the bucket's root. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* With `--env`, the key `FLUID_STATE_BACKEND` gives, with the environment added: see [One state per environment](#one-state-per-environment). |
| `--state-backend ""` | | Local state, even when `FLUID_STATE_BACKEND` is set. |
| neither | | Local state. |

The flag wins over the variable. `FLUID_STATE_BACKEND` is meant to be set once
for a CI job that applies many products: a bucket-only value gives each contract
its own key, keyed by the id exactly as written, whether or not it has a
`packaging` block. The bucket-only flag keeps the older shared key for a
contract without `packaging`. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* It keeps it only for a run that names no environment. Measured on 0.18.1 with the same contract:

```console
$ FLUID_STATE_BACKEND=s3://acme-tfstate fluid apply contract.fluid.yaml --env aws --dry-run
...
  state:       remote: s3://acme-tfstate/fluid/analytics.customer_events_v1/aws/terraform.tfstate (from FLUID_STATE_BACKEND)

$ fluid apply contract.fluid.yaml --env aws --dry-run --state-backend s3://acme-tfstate
...
  state:       remote: s3://acme-tfstate/fluid/terraform.tfstate (from --state-backend)

$ FLUID_STATE_BACKEND=s3://acme-tfstate fluid apply contract.fluid.yaml --env aws --dry-run --state-backend ""
...
  state:       local (from --state-backend)
```

A bucket name may hold only `[A-Za-z0-9._-]`; anything else, and a key with a
control character, is refused (`ERR_APPLY_STATE_BACKEND_INVALID`) without
echoing the spec. A `<your-state-bucket>` placeholder left in a command is
refused the same way.

::: warning Protect the state bucket
State can hold sensitive values: OpenTofu records the attributes of the
resources it manages. Keep the bucket private, with versioning on, readable and
writable only by the identity that runs the apply, and with default encryption
on. Bucket names are global: create the bucket yourself, and never point
`--state-backend` at a name you did not create.

The backend block `fluid apply` emits for S3 sets only `bucket` and `key`. It
sets no `dynamodb_table` and no `use_lockfile`, so through 0.26.0 S3 state is
not locked: run the applies of one state key one at a time. From 0.27.0,
`tofu init` is asked to lock it; see [Locking](#locking). OpenTofu's own `gcs`
backend locks state itself.
:::

## Two contracts, one state location

*(since 0.55.0, [forge-cli #1520](https://github.com/Agenticstiger/forge-cli/pull/1520))* Ids that differ only in `.`, `-`, `_` or case, such as `orders-v1` and `orders_v1`, can lead to one state: in one project's local state (ids that differ only in case meet on a disk that ignores case), and, for ids that differ in `.`, `-` or `_`, in a bucket-only `--state-backend` when one of them has a `packaging` block.

`fluid apply` and `fluid plan --tofu` read from the state which contract its resources name, before they plan:

| The state names | What happens |
|---|---|
| only the other contract | The run stops with `state_of_another_contract`, and nothing is changed. The message names both ids and the state, and how to give the contract a state of its own. State at an older location is checked the same way before it is copied. |
| both contracts | The run says so and goes on. A plan that would delete or replace a resource that names the other contract, or one that names neither, stops with `state_removes_another_contract` before anything is applied, unless you pass `--allow-data-loss`, which covers the whole plan. `fluid plan --tofu` warns. |

[`fluid diff`](../cli/diff.md) and `fluid verify --state-drift` report an error for the first case. In the second they go on, and the other contract's resources show as drift.

A resource that names neither contract is, for one, an access grant, an IAM policy or a database, since nobody can tell whose it is. In a state that names one contract, such a resource is deleted or replaced as before.

**Give each contract its own state.** Keep both ids: with another id every resource would be replaced. When a stopped plan would delete resources, the message prints a command. It copies the state to a location of this contract's own and forgets there, with `tofu state rm`, what the plan would delete. Nothing in the cloud changes.

1. Read the list in the message first. A grant that this contract dropped itself is forgotten too unless you take it out of the command, and it then still gives access.
2. Run the command. For local state, set `NEW` to the full path of a new project folder first. For remote state the command uses the `aws` or `gcloud` command line. It writes nothing where a state is already. A long command is written to a file, `separate-state.sh`, and the message prints the line that runs it.
3. Run this contract from a project folder of its own (`--workspace-dir`). For remote state, also name the new location with `--state-backend`, one location for each environment.
4. Run the other contract as before. Its plan stops the same way, with the command for a copy of its own.

For state that is encrypted or in an OpenTofu workspace there is no command: copy the state to a location of this contract's own and remove there, with `tofu state rm`, what the plan would delete.

**Objects that both contracts declare.** A plan replaces only what this contract declares itself, so the command leaves such resources in the state, and a plan that replaces one stops again. One object can have one owner, and the message lists these resources apart:

- Both contracts declare the object, such as one database: give it another name in one of the two contracts, or take it out of one. An object that both declare otherwise stays in both states.
- The resource names no contract and is this contract's alone: replacing it needs `--allow-data-loss`, which covers the whole plan.

**The record beside local state.** `fluid apply` writes `.fluid-contract` before it changes anything in the cloud, and it goes along when state kept without an environment is copied to one. It tells two contracts apart when the state names neither, and it counts before what the resources name. State that names no contract, such as Kafka or Confluent state, is recorded for the first of the two contracts that applies, or, for ids that differ only in case, for the one that the folder is spelled for. A run that is stopped prints the command that corrects the record. In a local state that names both, the first of the two contracts to apply is recorded, and the other is stopped. With OpenTofu workspaces no record is written.

**What is not checked.**

- A resource says whose it is through a contract id in its tags, labels, properties or comment. Kafka and Confluent resources carry none, so a state that holds two contracts of that kind is not recognised.
- The key `fluid/terraform.tfstate` that contracts without a `packaging` block share, and a key that you write yourself in `--state-backend` or `FLUID_STATE_BACKEND`.
- Remote state that names no contract.

**A stop for your own resources.** A contract renamed to an id that leads to the same location keeps the old id on its Glue tables, so its state counts as holding two contracts, and each dropped grant stops. Set `fluid_product_id` on the table to the new id, as the message says. An object whose tags or comment were edited to name the other contract also stops a planned delete of it.

**Environment names.** On a disk that ignores case, `--env prod` after `--env Prod` leads to the same local folder. The run stops with `state_of_another_environment`. Use the old spelling, or rename the folder with the command in the message. Remote keys keep the two apart.

## One state per environment

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* A run that names an environment keeps that environment's state apart. Through 0.46.0 `--env dev` and `--env prod` of one contract shared one state, so the second environment was planned against the first one's resources. On 0.46.0, after an `--env prod` apply with a bucket-only `FLUID_STATE_BACKEND`, a `dev` plan destroys what `prod` made:

```text
$ fluid plan contract.fluid.yaml --tofu --env dev
...
  state:       remote: s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate (from FLUID_STATE_BACKEND)
  tofu plan: +3 ~0 -3
  ⚠️  this plan destroys or changes existing data: `fluid apply` will refuse it unless given --allow-data-loss
```

A bucket-only `--state-backend` on a contract without a `packaging` block did the same through the one key every such contract shares. On 0.46.0, after an `--env dev` apply with `--state-backend s3://acme-tfstate`, a `prod` plan reads `dev`'s resources from that key and plans to destroy them:

```text
$ fluid plan contract.fluid.yaml --tofu --env prod --state-backend s3://acme-tfstate
...
  state:       remote: s3://acme-tfstate/fluid/terraform.tfstate (from --state-backend)
  tofu plan: +3 ~0 -3
  ⚠️  this plan destroys or changes existing data: `fluid apply` will refuse it unless given --allow-data-loss
```

The environment is `--env`, else the one the bundle was built for, else the one the `plan.json` being applied was made for. It adds one segment to the local working directory and to every per-contract default key. For a contract with id `library.loans`, on AWS unless the row says GCP:

| State | Without an environment | With `--env prod` |
|---|---|---|
| Local | `.fluid/iac/aws/library_loans/` | `.fluid/iac/aws/library_loans/prod/` |
| `FLUID_STATE_BACKEND=s3://acme-tfstate` | `fluid/library.loans/aws/terraform.tfstate` | `fluid/library.loans/aws/prod/terraform.tfstate` |
| `FLUID_STATE_BACKEND=gcs://acme-tfstate`, GCP | prefix `fluid/library.loans/gcp` | prefix `fluid/library.loans/gcp/prod` |
| `--state-backend s3://acme-tfstate`, contract with a `packaging` block | `fluid/library_loans/aws/terraform.tfstate` | `fluid/library_loans/aws/prod/terraform.tfstate` |
| `--state-backend s3://acme-tfstate/<key>` | `<key>` | `<key>`, unchanged |
| `--state-backend s3://acme-tfstate`, contract without `packaging` | `fluid/terraform.tfstate` | `fluid/library.loans/aws/prod/terraform.tfstate` |
| `--state-backend gcs://acme-tfstate`, GCP, contract without `packaging` | the bucket's root | prefix `fluid/library.loans/gcp/prod` |

A run without an environment keeps its paths and keys, the shared `fluid/terraform.tfstate` included. A key you write never takes the environment, so two environments that resolve to one still share a state: give each of them its own key, or leave the key out.

*(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* The last two rows are the bucket-only flag on a contract without `packaging`. With an environment it takes the key a bucket-only `FLUID_STATE_BACKEND` gives, with the id as written (the `packaging` row folds `.` and `-` to `_`), so the flag and the variable agree and no other environment or contract shares the key. An id that is not a FLUID identifier cannot name that key and is refused (`apply_state_backend_invalid`), as it is for the variable. Against a local S3-compatible server, `--env dev` and then `--env prod` make two states, and the `prod` plan, which read `dev`'s resources on 0.46.0, removes nothing:

```text
$ fluid apply contract.fluid.yaml --env dev --yes --state-backend s3://acme-tfstate
...
  state:       remote: s3://acme-tfstate/fluid/library.loans/aws/dev/terraform.tfstate (from --state-backend)
...
  tofu apply complete: +3 ~0 -0

$ fluid plan contract.fluid.yaml --tofu --env prod --state-backend s3://acme-tfstate
...
  state:       remote: s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate (from --state-backend)
...
  tofu plan: +3 ~0 -0
```

An environment name that keys state may hold only letters, digits, `.`, `_` and `-`, at most 64 characters, starting with a letter or digit, which is the grammar `fluid publish --env` already enforces. It may not be `default`, `tfplan`, `main.tf.json`, `fluid-drift.tfplan` or `s3-endpoint.json`, or start with `terraform.`. The overlay loader accepts more, so a name such as `prod+eu` loads and is refused here:

```text
❌ apply_state_env_invalid  [ERR_APPLY_STATE_ENV_INVALID]
  error: --env: environment 'prod+eu' cannot name a state location: state is kept per environment, so use letters, digits, '.', '_' and '-' (at most 64 characters, starting with a letter or digit); the name may not be 'default', 'tfplan', 'main.tf.json', 'fluid-drift.tfplan' or 's3-endpoint.json', or start with 'terraform.'. Nothing was initialised.

💡 Suggestions:
  • Rename the environment, in its overlay file and in --env.
```

A bundle that cannot be read for its environment is refused (`apply_state_env_unreadable`) rather than run as if it had none.

## State kept without an environment

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* State written before environments had locations of their own does not say which environment wrote it. So when a run with an environment finds nothing at its own location and this provider's resources at an old one, it stops and changes nothing, a `--dry-run` included. The old locations are the key without the environment, the shared `fluid/terraform.tfstate` (a GCS bucket's root), the key from before the provider joined it, and the contract's own `terraform.tfstate` in the local working directory. This is the first `--env prod` apply after the upgrade, on state that 0.46.0 wrote:

```text
❌ state_env_owner_unknown  [ERR_STATE_ENV_OWNER_UNKNOWN]
  error: s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate holds 4 resource(s) of the aws provider, and s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate, the state of --env prod, holds none. State kept before each environment had its own location does not say which environment it belongs to, so nothing was moved and nothing was planned: a plan against the empty location would create every resource again.
  state: remote: s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate
  env: prod
  old: s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate

💡 Suggestions:
  • Answer once, from a terminal, and never put --state-owner-env in a pipeline: there it answers for whichever environment runs first after the upgrade. This command deploys nothing.
  • If it is prod's, run: fluid plan <contract> --tofu --env prod --state-owner-env prod (copies it to remote: s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate; the old one stays where it is).
  • If it belongs to another environment, run: fluid plan <contract> --tofu --env prod --state-owner-env <that environment> (leaves it untouched and starts prod empty).
  • If it belongs to runs without --env, run: fluid plan <contract> --tofu --env prod --state-owner-env default (leaves it untouched and starts prod empty).
  • If this state was already copied to another environment, answer with that environment's name.
```

Answer once, from a terminal. `fluid plan --tofu` deploys nothing:

```bash
fluid plan contract.fluid.yaml --tofu --env prod --state-owner-env prod
```

*(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* When the run you answer for passes `--state-backend`, pass the same one here. Without it the plan reads local state, says that the option was not needed, and answers nothing.

| The answer | What happens |
|---|---|
| The run's own environment | The old state is copied to this environment's location with `tofu init -force-copy`. The old object stays, and the run prints the command that removes it. |
| Another environment's name | The old state is left untouched and unread, and this environment starts empty. |
| `default` | The same, for state that belongs to the runs without `--env`. |

The copy prints a `state move:` line:

```text
  state move:  moved 4 resource(s) from s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate to s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate with `tofu init -migrate-state`; the old object is left in place. Once you have checked the new state, and nothing applies this contract without --env, remove the old one yourself (the second command clears a stale lock object): aws s3 rm s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate; aws s3 rm s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate.tflock
```

An answer that leaves the old state is kept at the environment's own location, as a state that holds only an output (`fluid_state_owner`), so the question is asked once. This is `dev`, answered with `prod`, and the same line on the next run without the option:

```text
  state move:  left the state kept without an environment untouched (--state-owner-env prod: not dev's); dev starts empty
  state move:  left the state kept without an environment untouched (--state-owner-env prod, answered earlier: not dev's); dev starts empty
```

`--state-owner-env` is not listed in `--help`. Never put it in a pipeline or a script: there it answers for whichever environment runs first after the upgrade. A dry run takes the answer for its own plan and writes nothing. The option is refused without an environment (`apply_state_owner_without_env`), when it differs from `--env` only in case (`apply_state_env_invalid`), and on `fluid apply` of a saved plan (`apply_state_owner_with_saved_plan`): answer when you make the plan with `fluid plan --tofu`, then apply it without the option. When no state needed an answer, the run says that the option was not needed.

### A second environment

What forge can tell about a later environment depends on where the state is.

- **Local state.** A local copy keeps the state's lineage, so forge sees that another environment holds a copy. A run with no answer then starts empty and says so (paths shortened here):

  ```text
    state move:  local: .fluid/iac/aws/library_loans/terraform.tfstate was already copied to prod (local: .fluid/iac/aws/library_loans/prod/terraform.tfstate); dev starts empty
  ```

  An answer that claims the same state for a second environment is refused with `state_env_owner_taken`.

- **Remote state.** OpenTofu gives a remote copy a new lineage, so each later environment is asked once. When another environment holds every object of the old state with the same ids, the question ends with that:

  ```text
  ... The state of prod (s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate) holds the same 3 object(s) as it.
  ```

  This is evidence, not proof: many ids are names, so another account or workspace with the same names looks the same. forge takes the answer you give.

### The shared key

*(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* Through 0.46.0 a contract without `packaging` that passed a bucket-only `--state-backend` kept its state at `fluid/terraform.tfstate` (a GCS bucket's root), and so did every other such contract on that bucket. A run without an environment still does. That location can hold another contract's resources, or another environment's, so a run with an environment treats it as an old location and asks the question above, with one more sentence in it. This is the first `--env dev` apply after the upgrade, on state that 0.46.0 wrote with `--state-backend s3://acme-tfstate`:

```text
❌ state_env_owner_unknown  [ERR_STATE_ENV_OWNER_UNKNOWN]
  error: s3://acme-tfstate/fluid/terraform.tfstate holds 4 resource(s) of the aws provider, and s3://acme-tfstate/fluid/library.loans/aws/dev/terraform.tfstate, the state of --env dev, holds none. State kept before each environment had its own location does not say which environment it belongs to, so nothing was moved and nothing was planned: a plan against the empty location would create every resource again. s3://acme-tfstate/fluid/terraform.tfstate holds the state of every contract without a packaging block, so it may be another contract's: for a contract that never wrote there, the usual answer is default, which leaves it.
  state: remote: s3://acme-tfstate/fluid/library.loans/aws/dev/terraform.tfstate
  env: dev
  old: s3://acme-tfstate/fluid/terraform.tfstate

💡 Suggestions:
  • Answer once, from a terminal, and never put --state-owner-env in a pipeline: there it answers for whichever environment runs first after the upgrade. This command deploys nothing.
  • If this contract never wrote there, the usual answer is default: fluid plan <contract> --tofu --env dev --state-backend <the same> --state-owner-env default (leaves it untouched and starts dev empty). A copy is refused unless a plan of this contract against it destroys nothing.
  • If it is dev's, run: fluid plan <contract> --tofu --env dev --state-backend <the same> --state-owner-env dev (copies it to remote: s3://acme-tfstate/fluid/library.loans/aws/dev/terraform.tfstate; the old one stays where it is).
  ...
```

The shared state is checked before it is copied. An answer that claims it for the run's own environment first plans this contract against it, and copies it only when that plan would delete or replace nothing. The plan only reads: it refreshes nothing, takes no lock and saves no plan file, and a data source the module declares is still looked up. A plan that would delete or replace something refuses the copy, with a count and never a resource.

*(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* A contract with Lake Formation governance that still has its state at the shared location can be refused here on its first apply after the upgrade: where a grant's [address changes](../cli/apply.md#lake-formation-resources-with-a-new-address) and has no `moved` block, the grants of one principal are joined, or a grant is replaced. Run one `fluid apply` with 0.53.0 or 0.54.0 first, which copies the state.

This is `prod` claiming the state that `dev` wrote:

```text
❌ state_env_shared_undeclared  [ERR_STATE_ENV_SHARED_UNDECLARED]
  error: s3://acme-tfstate/fluid/terraform.tfstate, which every contract without a packaging block shares, holds 3 resource(s) this contract does not declare for --env prod (another contract's, another environment's, or ones it removed). Copied to s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate, the next apply of --env prod would destroy them, so nothing was moved and nothing was planned.
  state: remote: s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate
  env: prod
  old: s3://acme-tfstate/fluid/terraform.tfstate
  undeclared: 3

💡 Suggestions:
  • If none of it is prod's, run: fluid plan <contract> --tofu --env prod --state-backend <the same> --state-owner-env default (leaves it untouched and starts prod empty).
  • If it is prod's but the contract changed since it was last applied, check out the version applied last, run: fluid plan <contract> --tofu --env prod --state-backend <the same> --state-owner-env prod (copies it), then apply the new version.
  • If it belongs to another environment, run: fluid plan <contract> --tofu --env prod --state-backend <the same> --state-owner-env <another environment> (leaves it untouched and starts prod empty).
  • If only part of it is prod's, move that part to s3://acme-tfstate/fluid/library.loans/aws/prod/terraform.tfstate yourself (`tofu state pull`, `tofu state mv -state-out`, `tofu state push`), then run this again.
```

The refused run writes nothing to the bucket. The same holds when the state is another contract's: with a second contract, `library.members`, on the bucket, claiming the first contract's state for `dev` is refused with a count, and `default` starts the second contract's own state at `fluid/library.members/aws/dev/terraform.tfstate` and leaves the first one's untouched. A contract on a bucket whose shared key already holds this provider's resources is asked once, too, even when it never wrote there.

A plan that fails refuses the copy as well, as `state_env_shared_unchecked`, for example when the state holds a resource that the pinned provider cannot read. The message gives the plan's exit code and not what `tofu` printed, which can name a resource, and the first suggestion is the command that shows it: copy the module into an empty directory, point its backend at the old location, and run `tofu init` and `tofu plan -refresh=false -lock=false` there. The other suggestions are the ones above.

```text
❌ state_env_shared_unchecked  [ERR_STATE_ENV_SHARED_UNCHECKED]
  error: s3://acme-tfstate/fluid/terraform.tfstate, which every contract without a packaging block shares, could not be checked for resources this contract does not declare, so nothing was moved to s3://acme-tfstate/fluid/library.loans/aws/dev/terraform.tfstate and nothing was planned: the read-only `tofu plan` exited 1
```

A `--dry-run` that carries an answer goes through the same check before it plans against the old state, and writes nothing. After a copy, the `state move:` line says that the location is shared. Remove the old object only once no other contract keeps state there and nothing applies this one without `--env`:

```text
  state move:  moved 4 resource(s) from s3://acme-tfstate/fluid/terraform.tfstate to s3://acme-tfstate/fluid/library.loans/aws/dev/terraform.tfstate with `tofu init -migrate-state`; the old object is left in place. That location is shared by every contract without a packaging block: once you have checked the new state, no other contract keeps state there and nothing applies this one without --env, remove the old one yourself (the second command clears a stale lock object): aws s3 rm s3://acme-tfstate/fluid/terraform.tfstate; aws s3 rm s3://acme-tfstate/fluid/terraform.tfstate.tflock
```

### Before you upgrade

- Upgrade every runner that applies the contract before the first apply with an environment. A run on an older version keeps using the old location.
- A saved plan made for an environment before the upgrade is refused with `apply_plan_digest_tofu_plan_target`. Make it again with `fluid plan --tofu`.
- State that a `TF_WORKSPACE` keeps (`terraform.tfstate.d/`) is not moved. A run with the variable that would start an environment empty over it stops with `state_env_workspace_unmoved`, which names the file.
- With [`FLUID_STATE_ENCRYPTION`](../cli/apply.md#state-and-plan-encryption), the copy and the kept answer use the run's own encryption. If the old state is still plaintext, the run stops with `opentofu_state_not_encrypted`. `fluid plan` has no `--migrate-state-encryption`, so give the answer on one `fluid apply` that carries both options. That run also applies. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* A run that carries `--migrate-state-encryption` is asked the question with the `fluid apply` command in each suggestion that names one, and the first suggestion says that this run goes on to apply.
- On a GCS backend, forge-cli's changelog records that OpenTofu writes an empty state under a prefix just by reading it, so looking for copies leaves empty states under the other environments' prefixes. *(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* The same holds at the bucket's root, the shared location.

## State on an S3-compatible store

*(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* `--state-backend s3://<bucket>[/<key>]` works on an S3-compatible store such as MinIO, Ceph or SeaweedFS when the operator's environment names the store: `AWS_ENDPOINT_URL_S3`, else `AWS_ENDPOINT_URL`. OpenTofu's S3 backend checks the caller against AWS STS, checks the region and the account, and addresses a bucket as `<bucket>.<host>`. The four switches that turn those checks off (`use_path_style`, `skip_credentials_validation`, `skip_region_validation` and `skip_requesting_account_id`) have no environment variable, and forge-cli passed none of them. So through 0.45.0 `tofu init` failed against a store that serves no STS, against one whose `<bucket>.<host>` address does not resolve, and when no region was set. With no region it stopped with:

```text
❌ opentofu_init_failed  [ERR_OPENTOFU_INIT_FAILED]
  error:
Error: Missing region value
```

Where the store serves no STS, a region does not help: forge-cli's changelog records the credentials check failing with `STS: GetCallerIdentity` and a 403. A loopback emulator that serves STS, such as moto reached as `127.0.0.1` with `AWS_ENDPOINT_URL` and a region set, already worked on 0.45.0, and what changes for it is the `s3-endpoint.json` record described below. Now `fluid apply`, `fluid diff` and `fluid verify --state-drift` pass the four switches to `tofu init` as `-backend-config` flags, and a default region (`us-east-1`) when nothing names one. Set `AWS_REGION` for a store that wants another. Every custom endpoint is addressed by path. The endpoint itself stays in the environment, where OpenTofu reads it, and the emitted module and the backend block `fluid apply` writes do not change.

What switches it on, and what does not:

- **On:** `AWS_ENDPOINT_URL_S3`, else `AWS_ENDPOINT_URL`, naming a store. Both are operator variables: a project `.env` cannot set them (see [What a project's `.env` may set](../advanced/project-dotenv-trust.md)).
- **Off:** another service's variable, such as a lone `AWS_ENDPOINT_URL_GLUE`, an AWS host, and `AWS_IGNORE_CONFIGURED_ENDPOINT_URLS=true`. The state stays on AWS S3 with its checks.
- **Refused, without showing it:** an endpoint with credentials, a query or a fragment, or one that is not `http(s)`. An `http` endpoint on a host that is not loopback draws a warning.

Against a local moto S3 server, with a bucket `fluid-state` made first and dummy credentials, the first apply of a small AWS contract prints this, after the engine's header line and with other lines left out:

```bash
export AWS_ENDPOINT_URL=http://127.0.0.1:5599 AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_REGION=us-east-1
fluid apply contract.fluid.yaml --yes --state-backend s3://fluid-state
```

```text
  module:      .fluid/iac/aws/library_catalog_aws_v1/main.tf.json
  state:       remote: s3://fluid-state/fluid/terraform.tfstate (from --state-backend)
  auth vars:   AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION
  tofu plan: +2 ~1 -0
  tofu apply complete: +2 ~1 -0
```

The state object is `fluid/terraform.tfstate` in the bucket, and a second apply plans `+0 ~0 -0`. The workdir records where its state was initialised, in `s3-endpoint.json` beside the module. The record holds the normalised endpoint, the bucket and the key, and no credential, and the first init that writes it logs one line:

```json
{"endpoint": "http://127.0.0.1:5599", "bucket": "fluid-state", "key": "fluid/terraform.tfstate"}
```

```text
This workdir now records where its S3 state is initialised (s3-endpoint.json: the endpoint, when one is set, the bucket and the key; no credential). A later run with another endpoint under the same bucket and key is refused.
```

With the same bucket and key under another endpoint, OpenTofu would read an empty state and plan every resource as new. So `fluid` stops, with exit 1, before it plans:

```text
❌ opentofu_init_failed  [ERR_OPENTOFU_INIT_FAILED]
  error: This state was initialised at http://127.0.0.1:5599; the environment now names http://127.0.0.1:5598 for the same bucket and key, so OpenTofu would find an empty state and plan everything as new. Set AWS_ENDPOINT_URL[_S3] back to the old endpoint. If the state is now at http://127.0.0.1:5598 (you copied it there, or it is a separate state), delete s3-endpoint.json in the workdir, beside main.tf.json.
```

To move a state to another store, copy its object to the new store (a manual `tofu init` there would lack the switches), then delete `s3-endpoint.json`. A workdir made before this change has no record and adopts the endpoint it is given. The same endpoint with a changed switch set reconfigures the backend, never together with `-force-copy`. Alternating between two stores that share a bucket and key is refused the same way: delete `s3-endpoint.json` when you switch.

`fluid diff` and `fluid verify --state-drift` read the same state:

```bash
fluid diff contract.fluid.yaml --state-backend s3://fluid-state
```

```text
State drift check: 3 resource(s) in the apply's state (remote: s3://fluid-state/fluid/terraform.tfstate)
  3 resource(s) match
```

`fluid doctor --contract contract.fluid.yaml --operation apply --live --state-backend s3://fluid-state` looks at the state bucket by path for such a store, and prints `live state-backend: ok (state bucket readable)` against it (it needs `boto3`, from the `aws` extra).

**The limit.** The AWS provider that applies the resources reads the same variables. State on a store with the resources on real AWS needs another route, because no variable names the store for the state alone. With only `AWS_ENDPOINT_URL_S3` set, the state initialises, and the provider then checks its credentials against the real STS: the plan stopped with `reading STS Caller Identity` and `InvalidClientTokenId` for the dummy credentials.

These outputs came from a local moto S3 server and OpenTofu 1.13.1 with the AWS provider 6, with the global `AWS_ENDPOINT_URL` set so the emulated resources went to the same server. forge-cli's own CI also runs its state tests against SeaweedFS 4.56. MinIO was not tried: its images need an account to pull.

## Locking

*(since 0.27.0, [forge-cli #787](https://github.com/Agenticstiger/forge-cli/pull/787))*

A scheduled apply and a manual one, or an apply and a teardown, must not write
the same state at once. OpenTofu's `gcs` backend locks state itself. For S3,
`fluid apply` asks OpenTofu for its native lock file: when the installed
OpenTofu is 1.10 or newer, `tofu init` runs with
`-backend-config=use_lockfile=true`. The flag is on the command line only, so
the emitted `main.tf.json` does not change.

While a command holds the lock, OpenTofu keeps an object named `<key>.tflock`
beside the state object, for example
`fluid/analytics.customer_events_v1/aws/terraform.tfstate.tflock`, and deletes
it when the command ends. A second command that finds it fails with
`Error acquiring the state lock`.

**Every role that touches the state needs the lock object.** `tofu plan` takes
the lock too. So every role that runs `fluid apply` (a `--dry-run` included),
`fluid diff` or `fluid verify --state-drift` against S3 state needs these
permissions on `<key>.tflock`, next to its access to the state object. A
plan-only CI role that could read the state and nothing else fails on its first
run after the upgrade. The `state:` line an apply prints names the state object;
add `.tflock` to get the lock object.

```json
{
  "Effect": "Allow",
  "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
  "Resource": "arn:aws:s3:::<your-state-bucket>/<key>.tflock"
}
```

OpenTofu's own S3 backend page does not list the lock object's permissions, so
run a `fluid apply --dry-run` with each role before you roll the change out.

**No lock.** On an OpenTofu older than 1.10, or one whose version cannot be
read, the flag is skipped. `fluid apply` logs a WARNING with the event
`s3_state_unlocked` that says why, and the state is unlocked, as before.
Upgrade OpenTofu. [`--ensure-opentofu`](../cli/apply.md) installs a pinned build
only when no `tofu` is on `PATH`, so upgrade the one you have. To turn
the lock off on purpose, for a role that cannot write the lock object, set
`FLUID_TOFU_S3_LOCKFILE=0` (`false`, `no` and `off` also work) in the environment
of the job that runs `fluid apply`: a project `.env` cannot set it. `fluid doctor
--env` lists the variable.

**A workdir kept from before.** OpenTofu refuses a backend config that changed
since a working directory was initialised. So `fluid apply` adds `-reconfigure`
to `tofu init` once, and only when the directory recorded this same S3 bucket
and key (and region, when the module names one) without the lock. The same
happens in reverse when you opt out of a directory that had locking on. Any
other difference in the saved backend still surfaces OpenTofu's own "Backend
configuration changed" error: fluid never repoints state silently.

**A stale lock.** A run that is killed hard can leave `<key>.tflock` behind, and
every later run then fails with `Error acquiring the state lock` and a lock ID.
Make sure no other run is active, then run `tofu force-unlock <ID>` in the
contract's OpenTofu working directory (`.fluid/iac/<provider>/<safe-id>/`, under
`--workspace-dir`, or its `<env>/` subdirectory for an
[environment's state](#one-state-per-environment)). A failed apply, and a plan that fails on a held lock, print
this hint ([forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786),
since 0.27.0).

**Timeouts.** A `tofu` call that runs past `FLUID_TOFU_TIMEOUT_SECONDS` used to
be killed, which left the lock behind. It is now interrupted with SIGINT, so
OpenTofu stops and releases the lock, and it is killed only if it has not exited
30 seconds later. The call still reports exit code 124.

## The provider is part of the key

One contract applied to AWS and to GCP through `--env` overlays is one contract
id. Since CLI 0.17.0 every per-contract default key carries the provider, so the
two clouds keep two states:

```text
s3://<your-state-bucket>/fluid/analytics.customer_events_v1/aws/terraform.tfstate
gcs://<your-state-bucket>/fluid/analytics.customer_events_v1/gcp
```

Through 0.46.0 the environment is **not** part of the key. Two environments of
one cloud (a `gcp` and a `gcp-staging` overlay) resolve to the same state when
they share a bucket-only `FLUID_STATE_BACKEND`, or the same working directory
with local state. Give each such environment its own bucket, or name an explicit
key.

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* The environment follows the provider in every per-contract key, so each environment has its own state. See [One state per environment](#one-state-per-environment).

### The one-time move from the old key

Before 0.17.0 the per-contract default was `fluid/<id>/terraform.tfstate`. On
the first apply after upgrading, when the new key holds no state and the old
key does, `fluid apply` looks at whose resources the old state holds:

| The old state holds | What apply does |
|---|---|
| only this provider's resources | Copies it to the new key with OpenTofu's own `tofu init -force-copy`, reads the copy back to check it holds the same resources, and prints `state move:  moved <n> resource(s) from <old> to <new> with `tofu init -migrate-state`; the old object is left in place`. |
| only another provider's resources | Leaves it, and prints `state move:  <old> holds the <provider> provider's state (<source>), not this provider's; left in place`. |
| resources of two clouds, or none it can attribute | Refuses with `state_migration_ambiguous`, naming both keys. Move it yourself, or name the key in `--state-backend` / `FLUID_STATE_BACKEND`. |

The old object is never deleted. Only a default key moves: an explicit key in
the spec, and the shared `fluid/terraform.tfstate`, stay where they are.
*(since 0.47.0, [forge-cli #1252](https://github.com/Agenticstiger/forge-cli/pull/1252))* A run with an environment asks about the shared key instead: see [The shared key](#the-shared-key).

On 4 Oct 2026 the first `--env gcp` apply of a product whose AWS state sat at
the old key reported that state as the aws provider's and left it in place; the
GCP state went to `fluid/<id>/gcp/terraform.tfstate`.

Other refusals of the move: `state_migration_raced` (another job wrote the new
key in the meantime; nothing was moved), `state_migration_failed`,
`state_migration_unverified` (the copy does not hold the same resources; the old
object is untouched) and `state_migration_probe_failed` (the old state could not
be read).

`fluid apply --dry-run` never moves state: while the move is pending it plans
against the old key.

### A shared key that already holds another cloud

A remote key that does not name the provider, such as the shared
`fluid/terraform.tfstate` or an explicit key, can still end up used by two
clouds. Before planning, apply reads such a key once; if it holds another
cloud's resources, the apply is refused with
`ERR_STATE_SHARED_WITH_ANOTHER_PROVIDER`:

```text
s3://<bucket>/<key> holds resources of the aws provider, and this is the gcp apply:
its plan would read them as orphans to destroy. Give each provider its own state,
with a key that names the provider in --state-backend (for example
fluid/<id>/<provider>/terraform.tfstate) or a bucket-only FLUID_STATE_BACKEND,
which keys state by contract and provider
```

## A region change under existing state

When the state holds the contract's resources in one region and the bindings
now name another, apply is refused with `opentofu_region_moved`, naming the
regions the state holds. Applying would create the resources again in the new
region and leave the originals unmanaged, and no destroy would show in the plan.
`fluid diff` runs the same check.

## Which commands read the state

| Command | Reads |
|---|---|
| `fluid apply` | The state it resolves as above. It writes it. |
| `fluid diff` (drift mode) | The live targets, and the apply's state through the same resolution: `--state-backend` (default `FLUID_STATE_BACKEND`) and `--workspace-dir`. `--no-state-drift` skips the state. |
| `fluid verify --state-drift` | The apply's state, refreshed, through the same `--state-backend` and `--workspace-dir`. Skipped with a note when no state is reachable. |

`fluid diff` and `fluid verify --state-drift` never move state. While the
one-time move is still pending (no upgraded apply has run yet), they read the
old key, so a drift gate that runs before the first upgraded apply sees the real
deployment. Pass them the same `--state-backend`, `--workspace-dir` and `--env`
that the apply used.

```bash
fluid diff contract.fluid.yaml --env gcp --exit-on-drift
fluid verify contract.fluid.yaml --env gcp --state-drift --strict
```

*(since 0.47.0, [forge-cli #1248](https://github.com/Agenticstiger/forge-cli/pull/1248))* With an environment they read that environment's state. While [the question about state kept without an environment](#state-kept-without-an-environment) is unanswered, both report a failed check that names the command to run. `fluid diff` exits 2 with `--exit-on-drift`, and `fluid verify --state-drift` exits 1:

```text
State drift check: FAILED (remote: s3://acme-tfstate/fluid/library.loans/aws/test/terraform.tfstate)
      --env test holds no state, and state kept without an environment at s3://acme-tfstate/fluid/library.loans/aws/terraform.tfstate does not say which environment it belongs to. prod holds the same objects. Answer once with `fluid plan <contract> --tofu --env test --state-owner-env <environment or default>`, then run this again.
```

When there is no local state for the run, the note names the environments whose state the directory does hold:

```text
State drift check: not run (no apply state for this contract at .fluid/iac/aws/library_loans: run from the directory `fluid apply` ran in (or pass --workspace-dir), or name the remote state with --state-backend / FLUID_STATE_BACKEND. This directory holds state for the environment(s) dev: pass --env). Drift comes from the live checks alone.
```

## See also

- [`fluid apply`](../cli/apply.md), [`fluid diff`](../cli/diff.md),
  [`fluid verify`](../cli/verify.md)
- [Environments and overlays](./environments-and-overlays.md)
- [One contract, two clouds](../recipes/one-contract-two-clouds.md)
