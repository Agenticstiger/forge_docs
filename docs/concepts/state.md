---
title: OpenTofu state
description: Where fluid apply keeps OpenTofu state for a cloud contract, how a remote key is chosen, the per-provider key and its one-time migration, and which commands read the state.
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
└── terraform.tfstate     # local state
```

`<workspace-dir>` is `--workspace-dir`, which defaults to the directory you run
`fluid apply` in, not the contract's directory. The directory is per
provider and per folded id. Ids that differ only in `.`, `-` or `_` fold to the
same directory and so share one local state; give such products different
`--workspace-dir` values.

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
| `--state-backend`, bucket only, contract without `packaging` | `--state-backend s3://<your-state-bucket>` | S3: the shared key `fluid/terraform.tfstate`, for every such contract. GCS: no prefix, so the bucket's root. |
| `--state-backend ""` | | Local state, even when `FLUID_STATE_BACKEND` is set. |
| neither | | Local state. |

The flag wins over the variable. `FLUID_STATE_BACKEND` is meant to be set once
for a CI job that applies many products: a bucket-only value gives each contract
its own key, keyed by the id exactly as written, whether or not it has a
`packaging` block. The bucket-only flag keeps the older shared key for a
contract without `packaging`. Measured on 0.18.1 with the same contract:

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

## State on an S3-compatible store

*(on forge-cli `main`, not yet in a release, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* `--state-backend s3://<bucket>[/<key>]` works on an S3-compatible store such as MinIO, Ceph or SeaweedFS when the operator's environment names the store: `AWS_ENDPOINT_URL_S3`, else `AWS_ENDPOINT_URL`. OpenTofu's S3 backend checks the caller against AWS STS, checks the region and the account, and addresses a bucket as `<bucket>.<host>`. The four switches that turn those checks off (`use_path_style`, `skip_credentials_validation`, `skip_region_validation` and `skip_requesting_account_id`) have no environment variable, and forge-cli passed none of them. So through 0.45.0 `tofu init` failed against a store that serves no STS, against one whose `<bucket>.<host>` address does not resolve, and when no region was set. With no region it stopped with:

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
only when `tofu` is missing or older than 1.6.0, so it does not bring a 1.6 to
1.9 install up to date. *(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* It installs when `tofu` is older than 1.12.0, so it does bring such an install up to date. To turn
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
`--workspace-dir`). A failed apply, and a plan that fails on a held lock, print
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

The environment is **not** part of the key. Two environments of one cloud (a
`gcp` and a `gcp-staging` overlay) resolve to the same state when they share a
bucket-only `FLUID_STATE_BACKEND`, or the same working directory with local
state. Give each such environment its own bucket, or name an explicit key.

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

## See also

- [`fluid apply`](../cli/apply.md), [`fluid diff`](../cli/diff.md),
  [`fluid verify`](../cli/verify.md)
- [Environments and overlays](./environments-and-overlays.md)
- [One contract, two clouds](../recipes/one-contract-two-clouds.md)
