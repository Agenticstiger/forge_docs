# `fluid runs`

Day-2 introspection for acquisition runs. `fluid runs` reads the run records and logs that source-aligned builds leave in the state directory (`.fluid/` by default) and answers three questions: what ran lately and how did it end, what did a component log, and what changed between two runs.

It is separate from [`fluid status`](./status.md) (a summary of one product's files), [`fluid doctor`](./doctor.md) (health of the CLI and its machine) and [`fluid auth`](./auth.md) (cloud credentials).

<iframe
  src="/forge_docs/reels/day2-ops.html"
  width="100%"
  height="500"
  style="border: 1px solid #232a3d; border-radius: 12px; max-width: 1100px;"
  loading="lazy"
  title="Skip the panic — Fluid Forge day-2 ops">
</iframe>

The reel above walks `runs status`, `runs logs --component dlq`, `runs diff`, a policy fix and `fluid ship`. It pairs with [`fluid retention`](./retention.md), [`fluid secrets`](./secrets.md) and [`fluid stats`](./stats.md).

::: tip Available in 0.8.3
`fluid runs` ships with the source-aligned acquisition stack in `0.8.3` (schema `0.7.3`). Earlier releases do not include it.
:::

## Syntax

```bash
fluid runs status <product-id> [--build BUILD] [--last N] [--state-root PATH] [--json]
fluid runs status <product-id> --release-dir DIR [--release-dir DIR ...] [--on YYYY-MM-DD] [--env NAME] [--json]
fluid runs verify-release SRC [--json]
fluid runs deploy SRC --env NAME [--require-receipt ENV [--require-locked] [--require-locked-days N] [--require-signed ...]] [--actor-kind KIND --actor-id ID [--actor-sponsor ID] [--actor-model NAME]] [--dry-run] [--sign [--sign-key REF]] [--json]
fluid runs logs   <product-id> [--component C] [--run-id ID] [--grep TEXT] [--limit N] [--state-root PATH] [--json]
fluid runs diff   <product-id> --build BUILD --run-a ID --run-b ID [--state-root PATH] [--json]
```

All three read the state directory, `./.fluid` unless you pass `--state-root`. Run them from the directory that holds the product's `.fluid/`, which for acquisition builds is the directory of the contract.

Without `--json`, the output is an indented `key: value` listing, not a table. With `--json`, it is a JSON document with sorted keys.

## Where the data comes from

```text
.fluid/
├── runs/<product-id>/<build-id>/runs/<run-id>.json    # one record per run
├── logs/<product-id>/<build-id>/<component>.log        # component logs
└── dlq/<run-id>/<stream>.ndjson                        # records routed to the dead-letter queue
```

Acquisition builds write the run records and the dead-letter files. A run record is a JSON file. These are the keys the `runs` commands read:

```json
{
  "run_id": "0101M3W8N4EGS716V5",
  "state": "partial",
  "started_at": "2026-10-01T17:37:06Z",
  "finished_at": "2026-10-01T17:37:09Z",
  "records_total": 11,
  "facets": { "duration_seconds": 3.1 },
  "error": "stream refunds: 1 record routed to the DLQ",
  "streams": [
    { "name": "orders", "records": 10, "state": "succeeded" },
    { "name": "refunds", "records": 1, "state": "failed" }
  ]
}
```

`state` is one of `queued`, `running`, `succeeded`, `partial`, `failed`, `cancelled` or `archived`. The examples below read two records of this shape. The run IDs are the file names, and `runs status` orders runs by them, newest first.

## `fluid runs status`

Show the most recent runs of a product, with freshness, the error rate over the last 24 hours, and per-stream record counts.

```bash
fluid runs status bronze.crm_orders
fluid runs status bronze.crm_orders --build ingest_orders --last 10
fluid runs status bronze.crm_orders --json
```

| Option | Description |
| --- | --- |
| `<product-id>` | The data product ID. Required. |
| `--build ID` | The build to inspect. Without it, the command takes the first build directory it finds under `runs/<product-id>/`, in name order. Pass `--build` when a product has more than one. |
| `--last N` | How many recent runs to list. Default `5`. |
| `--state-root PATH` | The state directory. Default `./.fluid`. |
| `--json` | Emit JSON instead of the listing. |

```bash
fluid runs status bronze.crm_orders --json
```

```json
{
  "build_id": "ingest_orders",
  "error_rate_24h": 0.0,
  "facets": {
    "total_runs_seen": 2
  },
  "freshness_seconds": 304123.563919,
  "last_state": "partial",
  "product_id": "bronze.crm_orders",
  "runs": [
    {
      "duration_seconds": 3.1,
      "error": "stream refunds: 1 record routed to the DLQ",
      "finished_at": "2026-10-01T17:37:09Z",
      "records_total": 11,
      "run_id": "0101M3W8N4EGS716V5",
      "started_at": "2026-10-01T17:37:06Z",
      "state": "partial",
      "streams": [
        {
          "name": "orders",
          "records": 10,
          "state": "succeeded"
        },
        {
          "name": "refunds",
          "records": 1,
          "state": "failed"
        }
      ]
    },
    {
      "duration_seconds": 2.3,
      "error": null,
      "finished_at": "2026-10-01T11:41:08Z",
      "records_total": 8,
      "run_id": "0101M3VM992GJ62H1F",
      "started_at": "2026-10-01T11:41:06Z",
      "state": "succeeded",
      "streams": [
        {
          "name": "orders",
          "records": 8,
          "state": "succeeded"
        }
      ]
    }
  ]
}
```

What the top-level fields mean:

| Field | Meaning |
| --- | --- |
| `runs` | The most recent `--last` runs, newest first. `duration_seconds` comes from the record's `facets.duration_seconds`, or from `finished_at - started_at` when that is missing. |
| `freshness_seconds` | Seconds since the newest `succeeded` run finished. `null` when no run succeeded. |
| `error_rate_24h` | The fraction (`0` to `1`) of runs from the last 24 hours that ended `failed` or `partial`. `0.0` when no run falls in that window, as in the example, whose runs are days old. |
| `last_state` | The `state` of the newest run. |
| `facets.total_runs_seen` | How many records the command read: up to 100, or `--last` when that is larger. |

`freshness_seconds` depends on when you run the command.

With a product that has no runs, the command prints a one-line message and exits `1`:

```text
no builds found for product nothing.here under .../.fluid/runs/nothing.here/
```

## `fluid runs verify-release`

*(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))*

Checks a sealed release without changing it. `SRC` is a release directory that `fluid ship --release-dir` wrote, or the `s3://bucket/prefix/<product>/<code hex>/<env>/` that [`fluid ship --release-to`](./ship.md#publishing-to-s3) wrote.

```bash
fluid runs verify-release releases/orders-1
fluid runs verify-release s3://acme-releases/orders/acme.orders/6369...9999/prod/ --json
```

It checks that:

- `release.json` is a `fluid-release/1` record, at most 1 MB;
- its `identity_digest` is the digest of its `identity`;
- `code_digest` is the digest of the code `identity` names, recomputed (see [The code digest](./ship.md#the-code-digest)), and is absent only when `identity` names no source commit;
- for an S3 key laid out as `<code hex>/<env>/`, the code hex is this release's and the environment is its own;
- every file the index lists is there, with the sha256 it names. A path in the index that is absolute, has `..`, or names `release.json` is not intact;
- the identity pins a bundle and an artifacts MANIFEST, as every sealed release does, and a `plan.json` only when it pins a plan;
- the files `identity` pins are listed with the digests `identity` names: `bundle.tgz`, each external file, `artifacts/MANIFEST.json` (its Merkle root) and each artifact it lists, and `plan.json` (its `bundleDigest` and `planDigest`). The `files` list sits outside `identity_digest`, so a file swapped with its entry rewritten, or dropped from the list, is not intact.

A directory is read without following a link: a file reached through one is not intact. An S3 release is read with `GetObject` only. A file the index does not list is not part of the release and is not read.

```text
s3://acme-releases/orders/acme.orders/6369...9999/dev/: NOT INTACT
  release  sha256:cce7...89bd
  code     sha256:6369...9999
  product  acme.orders
  env      dev
  files    14 checked
  - bundle.tgz: the index does not list it with the sha256 the identity's bundle names
```

With `--json` it prints `source`, `status` (`intact`, `not-intact` or `undecided`), `identity_digest`, `code_digest`, `product_id`, `environment`, `files_checked`, `problems` and `objects`. `objects` lists each object read, `release.json` first, with its `path`, `sha256` and `version_id`: the S3 VersionId on a versioned bucket, `null` for a directory. Record those to name exactly which object versions were checked.

| Code | Meaning |
| --- | --- |
| `0` | Intact. |
| `1` | Not intact: no `release.json` there, a record that does not parse or is not `fluid-release/1`, an identity digest that does not match, a file that is missing, changed, reached through a link or listed under a path a release never writes, or a file `identity` pins that is not listed with its digest. |
| `2` | Cannot decide: the release cannot be read (access denied, a network error, a bucket that does not exist), or boto3 is missing for an `s3://` source (install the `aws` extra). A local directory needs no extra. |

Like [Intact and not intact](#intact-and-not-intact), this proves the bytes match the index, not who wrote the index. *(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* An intact release is self-consistent and shows nothing about who made it: anyone who can write the folder can seal another release that is just as intact. To know who sealed it, make the release with [`fluid ship --release-dir DIR --sign`](./ship.md#signing-a-release) and apply it with [`fluid apply DIR --require-signed`](./apply.md#requiring-a-signed-release). *(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* A signature is not a pin: `fluid apply --require-signed` also needs [`--expect-release-digest`](./apply.md#naming-the-release-to-apply). `verify-release` does not read the signature file. The same check is public in Python as `fluid_build.api.verify_release`, and `runs status --release-dir` uses its identity check.

## `fluid runs receipt`

*(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))*

A receipt records what one environment's check of a sealed release found. A later environment's deploy passes `receipt check` only when an earlier environment checked the same code and the check passed. The model is [Kargo](https://docs.kargo.io/user-guide/how-to-guides/working-with-freight)'s: Freight, named by a digest of what it carries, goes downstream only after an upstream Stage verified it. Here the [code digest](./ship.md#the-code-digest) plays the Freight's part: one commit and one lock, sealed once per environment.

```bash
# nonprod: check the deployed product against the release, then record the result
fluid verify contract.fluid.yaml --release s3://acme-releases/orders/acme.orders/6369...9999/nonprod/ --out verify.json
fluid runs receipt record s3://acme-releases/orders/acme.orders/6369...9999/nonprod/ --report verify.json \
  --target "s3://acme-dags/dags/orders.py#3HL4kqtJlcpXroDTDmJ.rmSpXd3dIbrHY" \
  --target "git+https://git.example.com/ops/dags@<full commit>" --check-targets

# prod: deploy only if nonprod passed for the same code
fluid runs receipt check s3://acme-releases/orders/acme.orders/6369...9999/prod/ --env nonprod --require-locked
```

### `fluid runs receipt record`

`record SRC --report R` verifies SRC first, as [`verify-release`](#fluid-runs-verify-release) does, then writes a `fluid-receipt/1` record write-once to `<code hex>/receipts/<env>/<utc>-<identity16>.json` beside it. For a release directory, the record goes to `receipts/<env>/` beside that directory. The report is stored next to the receipt and written first. The receipt is written last, and a reader takes a receipt only together with its report. On disk, `receipts/` and `receipts/<env>/` are created one level at a time and never through a link.

`R` is the report of [`fluid verify --release SRC --out R`](./verify.md#key-options), whose `release` block names the release. A report that names another release, or none, is refused, and nothing is written. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))* So is a report whose block names another environment or contract digest than the release sealed, or names none, as a report written before this check does. The binding catches a mistake, not a forgery: a report made by hand can copy the release's public fields. Trust in a receipt comes from who can write `receipts/<env>/` (see [Who may write receipts](#fluid-runs-receipt-check)), or from `--require-signed`.

The receipt holds:

- `code_digest` and `identity_digest`;
- each object verified, with its sha256 and S3 VersionId;
- the report's sha256 and counts, and the contract digest it checked;
- the CI run, with any credentials cut out of its URLs;
- the targets;
- *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* who acted, when the run names an actor ([Who acted](#who-acted)).

Its fields follow SLSA's [verification summary attestation](https://slsa.dev/spec/v1.1/verification_summary): `verifier`, `time_verified`, `resource_uri` and the result. A signed verify receipt's Statement names the contract it was checked against as `policy.digest`, the exact version of the policy applied.

The result is `PASSED` when the report's verdict passes, the report checked the whole release (not one `--expose`), and every checked target reads back. Otherwise the result is `FAILED`, and a failed receipt is written too. The verdict is `fluid_build.api.report_verdict`, the rule [`datamesh-manager promote --verify-report`](./datamesh-manager.md) uses.

| Option | Meaning |
| --- | --- |
| `--report R` | The `fluid verify --release SRC --out R` report. Required. |
| `--env NAME` | Must be the environment the release was sealed for; that environment is the default. |
| `--target T` | Where the release went, repeatable. `s3://bucket/key#versionId` names an object version, since a key alone can change. `git+<repo>@<commit>` takes a full commit and is recorded, never checked. The repository URL is kept without user, password, query or fragment. |
| `--check-targets` | Reads each S3 target version back and records the checksums S3 holds for it (its sha256 when it has one), its ETag and its size. A version that is not there fails the receipt. One that cannot be read writes nothing, with exit `2`. |
| `--sign` | Also stores an in-toto Statement of the SLSA verification-summary type over the release's `release.json`, signed with cosign (keyless) into one bundle beside it (`<stem>.intoto.jsonl.sigstore.json`). It is signed before anything is written. Needs cosign 2.0 or later; sign and verify with the same major version, since 2.x and 3.x write different bundle formats. See [What signing publishes](#what-signing-publishes). |
| `--sign-key REF` | With `--sign`: a cosign key, either a path or a KMS URI. *(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* A key-signed receipt is written to no transparency log. |
| `--actor-kind KIND`, `--actor-id ID` | *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* Who acted: `person`, `service` or `agent`, and a handle. They go together. Read from `FLUID_ACTOR_KIND` and `FLUID_ACTOR_ID` when no option is given. See [Who acted](#who-acted). |
| `--actor-sponsor ID`, `--actor-model NAME` | *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* Who the actor acted for, and, for an agent only, its model. Read from `FLUID_ACTOR_SPONSOR` and `FLUID_ACTOR_MODEL`. |
| `--json` | Prints the receipt and the files written. |

Exit `0` `PASSED`, `1` `FAILED` or refused (nothing written), `2` cannot decide or a usage error (nothing written).

#### What signing publishes

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* With `--sign --sign-key REF`, the signature is written to no transparency log and asks no timestamp authority: forge gives cosign 3 a signing config that names no service (cosign 2: `--tlog-upload=false`), and a key is checked with `--insecure-ignore-tlog`, so a keyed run asks no Sigstore service. Through 0.51.x a keyed signature was recorded in the public log as described next.

With `--sign` and no key (keyless), forge runs `cosign sign-blob` with cosign's default settings, so cosign records the signature in the public Sigstore transparency log (`rekor.sigstore.dev`), and cosign 3 also takes a timestamp from Sigstore's timestamp authority. The log entry holds the SHA-256 of the signed Statement, the signing certificate and the signature; the Statement itself is not sent. The certificate names the signer's identity, such as a workflow or an email address. The log is public and append-only, so anyone can see when a receipt was signed and by whom, and an entry cannot be removed. The same holds for `--sign` on [`runs deploy`](#fluid-runs-deploy). *(since 0.54.0, [forge-cli #1457](https://github.com/Agenticstiger/forge-cli/pull/1457))* The certificate also carries the OIDC issuer and, for a CI job, details such as the repository, workflow, branch and commit. After a signed write, `receipt record` and `deploy` print one line that says this, or that nothing was published with `--sign-key`; `--json` output is unchanged.

#### Who acted

*(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* A receipt can say who acted: an optional `actor` on `fluid-receipt/1`, written by `record` and by [`runs deploy`](#fluid-runs-deploy). It is a claim by whoever wrote the receipt. What it says never decides whether a receipt passes; the one exception is `--require-signed`, which fails when the signed Statement and the receipt name different actors.

```bash
fluid runs receipt record s3://library-releases/loans/gold.library.loans_v1/2ac2...f60f/nonprod/ \
  --report verify.json --actor-kind agent --actor-id loan-desk-assistant \
  --actor-sponsor desk-17 --actor-model assistant-2
```

| Part | Option | Variable | Holds |
| --- | --- | --- | --- |
| `kind` | `--actor-kind` | `FLUID_ACTOR_KIND` | `person`, `service` or `agent` |
| `id` | `--actor-id` | `FLUID_ACTOR_ID` | A handle for the actor |
| `sponsor` | `--actor-sponsor` | `FLUID_ACTOR_SPONSOR` | Who the actor acted for. Optional |
| `model` | `--actor-model` | `FLUID_ACTOR_MODEL` | The model of an agent. Optional, and only with `--actor-kind agent` |

**Give a handle.** An id such as `desk-17` or `release-pipeline`, never an email address or a full name, and the same for `sponsor`. Everyone who can read the bucket can read a receipt, a receipt is written once, it can sit under Object Lock, and receipts can sit in shared or public stores, so a personal detail in one cannot be taken back.

**What is accepted.** `kind` and `id` go together. Each value is 1 to 128 printable characters, with no space at either end and no `user:password@host` shape. An id such as `serviceAccount:name@domain` is read as one: drop the prefix. `model` is for an agent. Anything else exits `2` with the fix named, and nothing is written:

```text
an actor needs a kind and an id together: give --actor-kind and --actor-id
--actor-model is for an agent: give --actor-kind agent, or drop the model
--actor-id looks like user:password@host (a colon before an @): give a handle, not a credential, and drop a prefix such as serviceAccount:
--actor-id has 129 characters (at most 128)
```

**Options or variables, never both.** When any `--actor-*` option is given, the variables are ignored as a whole, so a stale `FLUID_ACTOR_SPONSOR` cannot attach to another actor. An empty variable counts as unset, and an empty option is refused. The variables are for the operator: a project `.env` cannot set `FLUID_ACTOR_*`. Nothing is taken from CI variables such as `GITHUB_ACTOR`, which carries no kind. To record it, give it a kind too, as in `--actor-kind person --actor-id "$GITHUB_ACTOR"`.

**Where it shows.** `receipt check` prints the actor, and `--json` carries it as `actor`, with `null` for a receipt that names none:

```text
  actor    person desk-17
  actor    agent loan-desk-assistant for desk-17 (assistant-2)
```

`fluid runs status` ends the line of a receipt, and of a deploy, with `by <kind> <id>`, followed by `for <sponsor>` and `(<model>)` when the receipt names them:

```text
  receipt  nonprod PASSED 2026-12-08T17:05:47.047904Z (this release) by person desk-17
```

A deploy receipt carries the actor `runs deploy` was given.

**What the check does with a foreign receipt's actor.** A receipt is someone else's file. Its actor is read through the same cleaning as any text read from a receipt: control characters become `?`, each value is cut at 128 characters, and a key other than the four is dropped. An actor that is not an object, or names a kind other than the three, is left out, with a line under `ignored`. Neither changes the exit code or the reason. With the actor of a receipt on disk set to `{"kind": "wizard", "id": "x"}`, `ignored` held `20261208T170547.047904Z-f35393b76ee82001.json: its actor names a kind that is not person, service or agent (left out)`, and with the id `desk` followed by an escape sequence the check printed `desk?[31m17`.

**What a signature proves.** With `--sign`, the receipt's in-toto Statement repeats the actor under the extension `https://fluid-build.io/receipt/v1`:

```json
{
  "actor": {
    "id": "loan-desk-assistant",
    "kind": "agent",
    "model": "assistant-2",
    "sponsor": "desk-17"
  },
  "check": "verify",
  "code_digest": "sha256:eed4...a1dd",
  "environment": "nonprod",
  "identity_digest": "sha256:f353...0c68",
  "receipt_sha256": "abb1...4fd6"
}
```

The receipt's own hash already binds the actor, so a signature proves who signed the Statement and the receipt, not who acted: the actor is what the writer of the receipt typed, and anyone who can write `receipts/<env>/` can write any actor. `--require-signed` fails when the Statement and the receipt disagree about the actor, which means a signer contradicting its own receipt. A receipt and a Statement that both name none still pass, as every receipt before this one does.

### `fluid runs receipt check`

`check SRC --env nonprod` verifies SRC, then reads the newest `nonprod` receipt for SRC's code digest. It passes when all of these hold:

- the receipt is `PASSED`;
- the report stored beside it is the one it names, and still passes;
- the `nonprod` release it names is there, intact, of that environment and of the same code.

It fails closed:

- a newest file there that is not a receipt fails the check, rather than letting it fall back to an older receipt;
- a receipt overwritten or deleted after it was written fails the check. The listing reads every version and delete marker, because Object Lock keeps versions, not keys. Reading receipts in S3 therefore needs `s3:ListBucketVersions` and `s3:GetObjectVersion`. `--require-locked` also needs `s3:GetObjectRetention`: without it S3 leaves the lock out of every read, and the check fails. `--require-signed` needs both of those and `s3:GetBucketObjectLockConfiguration`;
- in S3, a receipt of other code under this code's folder fails the check;
- a receipt of this code named later than now decides nothing (exit `2`): a recorder's clock is ahead, or the name is not its own;
- a listing past 50,000 entries decides nothing. A new commit, whose code digest starts a new folder, is the way on.

Whoever can write under `receipts/<env>/` can therefore also make the folder decide nothing, by adding a second version of an entry. That fails closed; a new commit gives a new code digest and a new folder.

The check never reads a release's `gates` or `provenance`.

It reports whether each object of both releases and of the receipt carries an Object Lock in force, read at the version it checked. `--require-locked` fails the check when one does not. A receipt whose lock has run out gates nothing, so the retention must cover the time from the earlier environment's check to the later deploy; the way on is a fresh check of the earlier environment. Never shorten the bucket's default retention while releases are gated on its receipts: a newer receipt would then lose its lock before an older one, and `s3:DeleteObjectVersion` alone could remove it and let the older receipt decide. Lengthening it is safe. Never move or expire receipts (a lifecycle rule included): in a versioned bucket that leaves a delete marker, and the check then fails for that code for good.

**How long the lock must last.** *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* `--require-locked-days N` fails the check unless every object of both releases and of the receipt is locked for at least N more days, N being whole days from 1 to 36500. It implies `--require-locked`. Each object's own retain-until is judged against one UTC clock read when the check runs, with no slack, so a lock of exactly N days, set when the object was written, already fails a check run after the write. *(since 0.54.0, [forge-cli #1456](https://github.com/Agenticstiger/forge-cli/pull/1456))* The publish gate `--release-to-require object-lock:N` counts the N days from each object's write instead; see [Publishing to S3](./ship.md#publishing-to-s3). A bucket's default retention is not trusted, because an explicit upload can override it. Through 0.46.0 `--require-locked` was the only gate: on a bucket whose default retention was one day it passed with `locked 28 of 28 object(s)`. On a bucket whose default is 30 days, `--require-locked-days 7` passes and says when the earliest lock ends:

```text
s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/: passes (nonprod receipt)
  - the newest nonprod receipt for this code passed
  code     sha256:eed4...a1dd
  receipt  s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/receipts/nonprod/20261208T170506.022144Z-f35393b76ee82001.json
  of       sha256:f353...0c68
  locked   28 of 28 object(s)
  locks end 2027-01-07T17:05:01Z at the earliest
```

and `--require-locked-days 31` does not:

```text
s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/: DOES NOT PASS (nonprod receipt)
  - --require-locked-days 31: 28 object(s) are locked for under 31 days (the earliest lock ends 2027-01-07T17:05:01Z, s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/release.json). A receipt whose lock ran out gates nothing: raise the bucket default for new objects (aws s3api put-object-lock-configuration), extend each existing version (aws s3api put-object-retention), or record a fresh nonprod receipt
  code     sha256:eed4...a1dd
  receipt  s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/receipts/nonprod/20261208T170506.022144Z-f35393b76ee82001.json
  of       sha256:f353...0c68
  locked   28 of 28 object(s)
  locks end 2027-01-07T17:05:01Z at the earliest
```

A lock that ends too soon exits `1`, as a lock that ran out does. A lock that cannot be read stays exit `2`. A number that is not whole days exits `2` with the fix named:

```text
fluid runs receipt check: error: argument --require-locked-days: '0' is under 1 day: give at least 1 day
fluid runs receipt check: error: argument --require-locked-days: '7.5' is not a number of whole days: give whole days, 1 to 36500 (a year is 365)
fluid runs receipt check: error: argument --require-locked-days: '36501' is more than 36500 days (100 years): give at most 36500
```

::: warning Who may write receipts
A receipt is only as trusted as whoever can write `receipts/<env>/`. Keep that prefix writable by the verifier's own identity only, never by a role that runs build code. Or sign receipts with `--sign` and pass `--require-signed` to `check` with the signer: `--verify-key REF`, or `--certificate-identity` and `--certificate-oidc-issuer` for keyless. A signature cannot show that a newer receipt was never there, so `--require-signed` implies `--require-locked` over the receipt, its report and its Statement, needs a bucket with Object Lock and a default retention, and decides nothing (exit `2`) for a release on disk. No writer of `receipts/<env>/` may hold `s3:DeleteObjectVersion`, `s3:BypassGovernanceRetention` or `s3:PutObjectRetention` there: with any of them a newer receipt could be removed while the older one is still locked. The signer must be one the build code cannot reach. Keyless, the certificate identity is the workflow, and any step in a job that can mint its OIDC token can sign as it, so record receipts in a separate job, or use a key only the verifier can use. The Statement beside the newest receipt must then verify with `cosign verify-blob` for exactly that signer. It must also name the receipt's own sha256, environment, code and identity digests, `PASSED`, and the `release.json` of the release it vouches for.
:::

Exit `0` passes, `1` does not, `2` cannot decide (a read failed, cosign is missing, or the release has no code digest). With `--json` it prints `status`, `reason`, `code_digest`, `receipt`, `receipt_release`, `locks` (each with `uri`, `version_id`, `lock`) and `ignored`. *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* It also prints `require_locked_days` (`null` without the option), `earliest_lock_end` (UTC, `null` when no lock holds), `actor` (`null` without one) and, in each lock, `mode` and `locked_until`. A lock that has ended keeps `lock` empty, so plain `--require-locked` still fails it, and shows its end in `locked_until`. With `--require-locked-days 7`, the document of the run above is, with its `locks` cut to the first of 28:

```json
{
  "actor": null,
  "code_digest": "sha256:eed4...a1dd",
  "earliest_lock_end": "2027-01-07T17:05:01Z",
  "environment": "nonprod",
  "exit_code": 0,
  "ignored": [],
  "locks": [
    {
      "lock": "GOVERNANCE until 2027-01-07T17:05:01Z",
      "locked_until": "2027-01-07T17:05:01Z",
      "mode": "GOVERNANCE",
      "uri": "s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/release.json",
      "version_id": "14d2c98c-22b8-476d-bccd-998c9d8ce795"
    }
  ],
  "reason": "the newest nonprod receipt for this code passed",
  "receipt": "s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/receipts/nonprod/20261208T170506.022144Z-f35393b76ee82001.json",
  "receipt_release": "sha256:f353...0c68",
  "require_locked_days": 7,
  "source": "s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/",
  "status": "passed"
}
```

An entry for a lock that ended reads:

```json
{
  "lock": null,
  "locked_until": "2026-12-06T17:06:04Z",
  "mode": "GOVERNANCE",
  "uri": "s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/release.json",
  "version_id": "14d2c98c-22b8-476d-bccd-998c9d8ce795"
}
```


Only a verify receipt gates. A receipt states `check`, `verify` (what `record` writes) or `deploy` (what [`runs deploy`](#fluid-runs-deploy) writes); a receipt without it is a verify receipt. Deploy receipts go to a folder of their own, `<code hex>/deploys/<env>/` (`deploys/<env>/` beside a release directory), so a deployer never writes where the check reads. The check reads `receipts/<env>/` only, and a newest entry there that records anything but a verify fails it, as any other file that is not a verify receipt does.

`--require-locked` reads each lock with HeadObject, which returns the lock only to a caller that holds `s3:GetObjectRetention`. Without that permission every object reads as unlocked, and the check says so.

`fluid runs status --release-dir` lists, under each release, the newest verify receipt of each environment for its code, picked as the check picks it, and the newest deploy receipt, from `deploys/<env>/`, as `deployed`. *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* A receipt that names an actor ends its line with `by <kind> <id>` (then `for <sponsor>` and `(<model>)` when named), and `--json` carries `actor` in the entry.

## `fluid runs deploy`

*(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*

`deploy SRC --env prod` copies the external files a sealed release holds to where its deploy targets send them, then records a deploy receipt beside the release. The targets are sealed into the release by [`fluid ship --deploy-targets`](./ship.md#deploy-targets): the deploy reads them from the verified release, never from a file of the checkout.

```bash
# prod: deploy only if nonprod's verify receipt for the same code passed
fluid runs deploy s3://acme-releases/orders/acme.orders/6369...9999/prod/ --env prod \
  --require-receipt nonprod --require-locked
```

Before anything is written, it checks that:

- SRC verifies, as [`verify-release`](#fluid-runs-verify-release) checks it, and names a code digest;
- SRC is the release of `--env`;
- in S3, the bucket has versioning `Enabled` and every object was read at a real version, so each copy is pinned to the version and ETag the check read (exit `2` otherwise: with versioning `Suspended` or off, S3 writes the `null` version, which the next write replaces in place, so it pins nothing), and `release.json` has one version and no delete marker (exit `1` otherwise): deploy targets rewritten after the seal keep the code digest, so a second `release.json` is what shows it;
- with `--require-receipt ENV`, [`receipt check SRC --env ENV`](#fluid-runs-receipt-check) passes, with `--require-locked` and `--require-signed` as there;
- the installed botocore can copy on condition (1.40.61 or later);
- the credentials are the account the targets name (STS `GetCallerIdentity`).

Then it goes through the targets, every file but an Airflow DAG first and the DAGs last, so a DAG folder never picks up a DAG before the package it runs:

- A target whose object already has the file's full-object SHA-256 is left as it is, and its VersionId is recorded. A deploy run again copies nothing.
- Otherwise the file is copied with CopyObject from the release object at the version that was verified (`CopySourceIfMatch` the ETag that read answered). The copy takes `If-Match` the target's ETag when the key exists and `If-None-Match: *` when it does not, so a target that changed since it was read is never overwritten. Every call to a target bucket carries `ExpectedBucketOwner`, the release's account, and the copy stores a SHA-256 checksum.
- Each copy is read back and must have the SHA-256 the release names.

A release directory is put with PutObject under the same conditions, its bytes checked against the release first.

*(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* With the minimum and an actor, a deploy copies, and records who ran it in its deploy receipt:

```bash
fluid runs deploy s3://library-releases/loans/gold.library.loans_v1/9f04...1ffd/prod/ --env prod \
  --require-receipt nonprod --require-locked-days 7 \
  --actor-kind service --actor-id release-pipeline
```

```text
s3://library-releases/loans/gold.library.loans_v1/9f04...1ffd/prod/: deployed (prod)
  - 1 copied, 0 unchanged
  account  123456789012
  copied      s3://library-dags/dags/loans_daily.py#4efe08b2-bb04-428a-ad51-5c1932f14747
  receipt  s3://library-releases/loans/gold.library.loans_v1/9f04...1ffd/deploys/prod/20261208T170601.335059Z-83a50aab2e35c205.json
```

The deploy receipt holds `{"id": "release-pipeline", "kind": "service"}`. A deploy whose receipt check finds an object locked for under N days, in either release or in the receipt, is refused before it copies anything, with the message `receipt check` gives:

```text
s3://library-releases/loans/gold.library.loans_v1/9f04...1ffd/prod/: NOT DEPLOYED (prod)
  - --require-receipt nonprod: --require-locked-days 31: 30 object(s) are locked for under 31 days (the earliest lock ends 2027-01-07T17:05:53Z, s3://library-releases/loans/gold.library.loans_v1/9f04...1ffd/nonprod/release.json). A receipt whose lock ran out gates nothing: raise the bucket default for new objects (aws s3api put-object-lock-configuration), extend each existing version (aws s3api put-object-retention), or record a fresh nonprod receipt
  account  123456789012
```

| Outcome | What happens |
| --- | --- |
| A target was written meanwhile (`412`) | The deploy stops, so the DAGs after it are not copied. Run it again to copy over what is there now. |
| A copy raced another write (`409`) | It is tried up to three times. |
| A `412` and the target now holds the release's bytes | Counted as copied: a copy whose answer was lost and whose retry met it. |
| A bucket policy enforces conditional writes (`501`) | Refused with exit `1`, naming the policy: S3 allows no CopyObject under `s3:if-match` / `s3:if-none-match` enforcement. Lift it for the deploy role, or deploy with your own tooling. |
| A target bucket of another account (`403` on `ExpectedBucketOwner`) | Refused with exit `1`. |
| A copy reads back other bytes, or S3 refuses it otherwise (`NoSuchBucket`, `EntityTooLarge`) | Fails with exit `1`. |

The deploy receipt goes to `<code hex>/deploys/<env>/` (`deploys/<env>/` beside a release directory), never to `receipts/<env>/`, with `"check": "deploy"`, each target's URI, VersionId, sha256 and action (`copied` or `unchanged`), and the deploy log stored beside it as its report. A deploy that fails once it reached a target writes a `FAILED` deploy receipt. `deploys/<env>/` keeps the write-once and listing rules of `receipts/<env>/`, and never gates: [only a verify receipt does](#fluid-runs-receipt-check). To roll back, deploy the previous release.

::: warning What DAG-last does not cover
Copying every DAG last keeps a DAG from picking up a package or file before it exists. It does not protect a DAG that is already running from a file replaced under the same key: a run that started before the deploy can read the new package halfway. Give every file a DAG reads a key per version, with the version or the digest in its name (`jobs/orders_jobs-1.4.0.zip`, not `jobs/orders_jobs.zip`), so a deploy only adds keys and the DAG names the one it runs.

A deploy that fails in the middle leaves the targets before the failure copied and those after it as they were, the DAGs among them; its `FAILED` deploy receipt names which. Fix the cause and deploy the same release again: the copied targets are left as they are, and the rest are copied.
:::

| Option | Meaning |
| --- | --- |
| `--env NAME` | The environment the release was sealed for. Required. |
| `--require-receipt ENV` | First pass `fluid runs receipt check SRC --env ENV`. |
| `--require-locked`, `--require-signed` | With `--require-receipt`: as on `receipt check`, with `--verify-key`, or `--certificate-identity` and `--certificate-oidc-issuer`. |
| `--require-locked-days N` | *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* With `--require-receipt`: as on `receipt check`. It implies `--require-locked`. Without `--require-receipt` it exits `2`: `--require-locked, --require-locked-days and --require-signed apply to --require-receipt ENV`. |
| `--actor-kind`, `--actor-id`, `--actor-sponsor`, `--actor-model` | *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* Who runs the deploy, written into the deploy receipt: see [Who acted](#who-acted). The variables `FLUID_ACTOR_*` are read as for `record`. |
| `--dry-run` | Checks everything and prints what it would copy and leave; writes nothing, no receipt either. |
| `--sign`, `--sign-key REF` | Sign the deploy receipt, as `receipt record --sign` does ([What signing publishes](#what-signing-publishes)). Checked before any copy, so a missing cosign changes nothing. |
| `--json` | Prints `status` (`deployed`, `dry-run`, `failed` or `undecided`), `reason`, `account`, each target and the receipt. |

Exit `0` deployed (or nothing to change), `1` refused or failed (a `FAILED` deploy receipt always goes with `1`), `2` cannot decide before any target is reached (a read failed, the account cannot be read, the bucket's versioning is not `Enabled`, botocore is too old, or the release names no deploy targets). Every check runs before the first write, and after any write the result is `0` or `1`, never `2`. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))* Where the receipt goes is one of those checks: a release that is not at `<prefix>/<product>/<code hex>/<env>/` (a mirror) exits `2` with nothing copied. A deploy receipt that cannot be written after targets were copied (no `s3:PutObject` on `deploys/<env>/`) exits `1`: the message says no deploy receipt exists and names the targets written, which are then live with no record of them. Grant the write and deploy the same release again: the copied targets are left as they are, and the receipt is written.

### The deploy role

Every S3 call `runs deploy` makes, and the permission it needs. Grant these and nothing more.

| On | Needs | Why |
| --- | --- | --- |
| The release bucket | `s3:GetBucketVersioning`, `s3:ListBucketVersions` | Versioning must be `Enabled`; `release.json` must have one version |
| The release objects (`<prefix>/<product>/<code hex>/<env>/*`) | `s3:GetObject`, `s3:GetObjectVersion` | The check reads each object, then reads `release.json` again and copies each file at the version it read |
| Each target bucket | `s3:ListBucket` | Without it, S3 answers the HEAD of a key not written yet as denied (`403`), not missing (`404`) |
| Each target object | `s3:PutObject`, `s3:GetObject`, `s3:GetObjectVersion` | The copy; the HEAD before it (and `If-Match`); the read-back at the VersionId written |
| `<code hex>/deploys/<env>/*` | `s3:PutObject`, `s3:GetObject` | The deploy receipt and its log, written once and read back |
| `<code hex>/receipts/` | Nothing to write | `receipts/` stays the verifier's (the [receipt writer rule](#fluid-runs-receipt-check)) |
| With `--require-receipt ENV` | `s3:GetObject`, `s3:GetObjectVersion` on `<code hex>/receipts/ENV/*` and on `ENV`'s release objects | What [`receipt check`](#fluid-runs-receipt-check) reads |
| With `--require-locked` or `--require-locked-days` | `s3:GetObjectRetention` on those objects | Without it, S3 leaves the lock out of every read |
| With `--require-signed` | `s3:GetBucketObjectLockConfiguration` on the release bucket | The bucket's default retention |
| KMS | `kms:Decrypt` on the release bucket's key, `kms:GenerateDataKey` on each target's | Encrypted buckets only |

The account check calls STS `GetCallerIdentity`, which needs no permission. No writer of `deploys/<env>/` should hold `s3:DeleteObjectVersion`, `s3:BypassGovernanceRetention` or `s3:PutObjectRetention` there, as for receipts. Release objects carry no tags; a copy of a tagged object also needs `s3:GetObjectVersionTagging`.

A release is only as trusted as whoever can write its prefix. Keep it writable by the release job only, and keep `s3:DeleteObjectVersion` and `s3:PutBucketVersioning` from every writer: a writer who could delete the first `release.json` version could leave a rewritten one as the only version, and one who could suspend versioning could replace objects in place.

The copy does not send `ExpectedSourceBucketOwner`: the release bucket's owner is not sealed. The source is pinned by its VersionId and the ETag the check read, and every copy is read back against the sealed sha256.

## `fluid runs logs`

Read the logs a product left, filtered by component.

```bash
fluid runs logs bronze.crm_orders --component dlq --run-id 0101M3W8N4EGS716V5
fluid runs logs bronze.crm_orders --grep schema_drift
fluid runs logs bronze.crm_orders --component dlq --run-id 0101M3W8N4EGS716V5 --json
```

| Option | Description |
| --- | --- |
| `<product-id>` | The data product ID. Required. |
| `--component {build\|infra\|server\|worker\|dlq}` | Which component's logs to read. Default `build`. |
| `--run-id ID` | The run whose dead-letter files to read. *(since 0.58.0)* Without it, `dlq` reads the newest run of the product that has any; through 0.57.0 the result was empty. Ignored for the other components. |
| `--grep TEXT` | Keep only lines that contain `TEXT`. A case-sensitive substring match, not a regular expression. |
| `--limit N` | Keep the last `N` lines of each log file. Default `1000`. |
| `--state-root PATH` | The state directory. Default `./.fluid`. |
| `--json` | Emit a JSON array of `{timestamp, level, component, message}` objects. |

Where each component reads from:

| Component | Reads |
| --- | --- |
| `build`, `infra`, `server`, `worker` | `logs/<product-id>/<build>/<component>.log` for each build under the product. JSON lines with `timestamp`, `level` and `message` keys are parsed; any other line is returned as plain text. |
| `dlq` | Every `dlq/<run-id>/*.ndjson` file of one run: the `--run-id` you give, or the newest one of the product. Each line is returned as the message, unparsed. |

```text
2026-10-01T17:37:06Z  INFO   stream orders: 10 records
2026-10-01T17:37:08Z  WARN   stream refunds: schema_drift on amount
-  -      plain text line
```

That is `fluid runs logs bronze.crm_orders` over a `build.log` holding two JSON lines and one plain line. A line with no timestamp or level prints `-` in both columns.

As of 0.18.1, the CLI itself does not write the `.log` files; the `build`, `infra`, `server` and `worker` components show what is already in `.fluid/logs/`. The `dlq` component reads files the acquisition runners do write. When nothing matches, the output is `(no <component> logs for <product-id>)` and the exit code is `0`.

`--limit` and `--grep` act per file. `--grep 'schema_.*drift'` matches the literal text `schema_.*drift`, so it finds nothing here.

## `fluid runs diff`

Compare two runs of the same build: record counts, duration and state, overall and per stream.

```bash
fluid runs diff bronze.crm_orders \
  --build ingest_orders \
  --run-a 0101M3VM992GJ62H1F \
  --run-b 0101M3W8N4EGS716V5
```

```text
run_a: 0101M3VM992GJ62H1F
run_b: 0101M3W8N4EGS716V5
state_a: succeeded
state_b: partial
records_total_a: 8
records_total_b: 11
records_delta: 3
duration_a: 2.3
duration_b: 3.1
duration_delta: 0.8000000000000003
streams:
  -
    name: orders
    records_a: 8
    records_b: 10
    delta: 2
  -
    name: refunds
    records_a: 0
    records_b: 1
    delta: 1
error_a: None
error_b: stream refunds: 1 record routed to the DLQ
```

| Option | Description |
| --- | --- |
| `<product-id>` | The data product ID. Required. |
| `--build ID` | The build to diff within. Required. |
| `--run-a ID` | The baseline run. Required. |
| `--run-b ID` | The run to compare against it. Required. |
| `--state-root PATH` | The state directory. Default `./.fluid`. |
| `--json` | Emit the diff as JSON. |

With `--json`, the document has `run_a`, `run_b`, `state_a`, `state_b`, `records_total_a`, `records_total_b`, `records_delta`, `duration_a`, `duration_b`, `duration_delta`, `error_a`, `error_b` and `streams`, a list of `{name, records_a, records_b, delta}`. Every delta is `b` minus `a`, and a stream present in only one run counts as `0` in the other.

`runs diff` compares counts. It does not compare columns or schemas, so it cannot tell you that a column was added or removed.

Run IDs that do not exist are not an error. The diff comes back with zero counts, `null` states and an empty `streams` list, and the exit code is `0`. Check `state_a` and `state_b` before you read the deltas in a script.

## Which release was in force

*(since 0.37.0, [forge-cli #1035](https://github.com/Agenticstiger/forge-cli/pull/1035))* A job that forge does not run, such as an existing job on its own runner that Airflow schedules, leaves no run record. What it does leave is the sealed release that [`fluid ship --release-dir`](./ship.md#publishing-a-release) publishes at each deploy. `fluid runs status --release-dir` reads those releases and says which one was in force, and so which version of the code ran.

```bash
fluid runs status commerce.orders --release-dir releases
fluid runs status commerce.orders --release-dir releases --on 2026-10-14
fluid runs status commerce.orders --release-dir releases/prod-0412 --release-dir releases/prod-0413 --env prod --json
```

| Option | Description |
| --- | --- |
| `--release-dir DIR` | One release, or a directory of releases, read one level deep. Repeat the flag to read several. Giving it replaces the run-record view: `--build`, `--last` and `--state-root` are not used. |
| `--on YYYY-MM-DD` | The UTC day to answer for. Default: now. Only valid with `--release-dir`. |
| `--env NAME` | Answer only for the releases of this environment. Default: one answer per environment the releases name. An empty name is a usage error. Only valid with `--release-dir`. |
| `--json` | Emit JSON. |

Each environment is answered on its own: a `dev` release sealed between two `prod` ones is not what was in force in `prod`.

### What you see

For each environment, the command prints:

- the release **in force**: now, or at the start of the `--on` day. This is the latest intact release sealed before that moment.
- the releases **sealed during** the `--on` day, if any.
- for each release, its expose versions, its release id, when it was sealed, the run that sealed it, the environment, the forge version, the `code` line (revision, repository and ref) and its `bundle` digest.
- *(since 0.42.0, [forge-cli #1115](https://github.com/Agenticstiger/forge-cli/pull/1115))* one `external` line for each file the release sealed with [`fluid ship --artifacts`](./ship.md#sealing-external-files): its name, kind and sha256, and the repository, ref and commit it was built from. With `--json`, each release has an `external` list with `name`, `kind`, `sha256`, `source` and `commit`.
- a "Not in force" block for later records that are not intact (see below).
- a `not read` line for each kind of entry that was skipped, with a count.

```text
commerce.orders: 2 sealed release(s) read
In force at the start of 2026-10-14:
  orders 1.4.0
  release  rel-0412
  sealed   2026-10-12T08:31:02Z   run 8841   env prod   forge 0.37.0
  code     3f9c1d2e... https://github.com/example/orders-jobs refs/heads/main
  bundle   sha256:...
Sealed during 2026-10-14:
  orders 1.5.0
  release  rel-0413
  sealed   2026-10-14T09:02:44Z   run 8870   env prod   forge 0.37.0
  code     a77b0c19... https://github.com/example/orders-jobs refs/heads/main
Records are read as written. 'intact' means a record's identity_digest matches its identity; it does not say who wrote the record, and its sealed time and source are outside that digest.
```

With `--json` the document has `product_id`, `on`, `releases_read`, `not_read` and `answers`. Each entry of `answers` is:

| Field | Meaning |
| --- | --- |
| `environment` | The environment name, or `null` for releases that record none. |
| `in_force` | The release in force, or `null`. |
| `during` | The releases sealed during the `--on` day (empty without `--on`). |
| `not_intact` | Later records whose identity digest no longer matches. |

A release object carries `path`, `product_id`, `sealed_at`, `release_id`, `expose_versions`, `environment`, `forge_version`, `run_id`, `source`, `bundle_digest` and `intact`; fields a record does not hold are left out.

### Intact and not intact

A release record carries an `identity_digest`. A record is **intact** when that digest matches the record's `identity`. The release in force is the latest intact one. A later record whose digest no longer matches is listed under "Not in force" (`not_intact` in `--json`) and is never in force. When no intact release was sealed by then, nothing is in force and the exit code is `1`.

`intact` is a consistency check, not authentication. Whoever can write a record can also compute its digest, and the sealed time and the source are outside the digest. Read the records from a place only your pipeline can write to.

### Exit codes with `--release-dir`

| Code | Meaning |
| --- | --- |
| `0` | At least one environment has a release in force or sealed during the day. |
| `1` | No release of the product was sealed by then, or none that is intact. |
| `2` | A bad `--on` day, a `--release-dir` that is not a directory or cannot be read, an empty `--env`, or `--on` or `--env` without `--release-dir`. |

### Limits

| Limit | Value |
| --- | --- |
| Entries read in one directory | 2,000. The "not read" line counts every entry past that. |
| Size of one `release.json` | 1 MB. A larger record is skipped and counted. |
| Links | Never followed. |
| Other products, or files that are not a release | Skipped and counted under `not read`. |

Text taken from a record is cleaned of control characters and cut, so a record cannot rewrite your terminal.

### What `release.json` holds

`fluid ship --release-dir` writes `release.json` (schema `fluid-release/1`) last into a directory that is then renamed into place and never changed. These parts of it are what `runs status` reads. *(since 0.37.0)*

| Field | Holds |
| --- | --- |
| `identity.expose_versions` | The version of each expose, by expose id. |
| `provenance.source` | `revision`, `repository` and `ref`, read from the CI system's own variables. |
| `identity.source` | *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))* The commit the CI built, as `uri` (`git+<repo>`) and `digest.gitCommit`. See [The code digest](./ship.md#the-code-digest). |
| `code_digest` | *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))* The digest of the code, the same for every environment of one commit and one lock. |
| `identity.external` | *(since 0.42.0, [forge-cli #1115](https://github.com/Agenticstiger/forge-cli/pull/1115))* The external files the release sealed (`fluid ship --artifacts`): each one's `name`, `kind`, `digest.sha256`, and its `source` as `uri` (`git+<repo>@<ref>`) and `digest.gitCommit`. See [Sealing external files](./ship.md#sealing-external-files). |

`provenance.source` is filled from the first CI system whose run variable is set:

| CI system | Revision | Repository | Ref |
| --- | --- | --- | --- |
| GitHub Actions | `GITHUB_SHA` | `GITHUB_REPOSITORY`, as a URL on `GITHUB_SERVER_URL` | `GITHUB_REF` |
| GitLab CI | `CI_COMMIT_SHA` | `CI_PROJECT_URL` | `CI_COMMIT_REF_NAME` |
| CircleCI | `CIRCLE_SHA1` | `CIRCLE_REPOSITORY_URL` | `CIRCLE_BRANCH` |
| Azure Pipelines | `BUILD_SOURCEVERSION` | `BUILD_REPOSITORY_URI` | `BUILD_SOURCEBRANCH` |
| Bitbucket Pipelines | `BITBUCKET_COMMIT` | `BITBUCKET_GIT_HTTP_ORIGIN` | `BITBUCKET_BRANCH` |
| Jenkins | `GIT_COMMIT` | `GIT_URL` | `GIT_BRANCH` |

What is left out: a clone URL loses its user, password, query and fragment. Anything that is not a hex commit, a URL or `user@host:org/repo`, or a ref name is dropped. A credential, or a path on the runner, is never part of a release record. An scp-style address such as `host:org/repo` with no `user@` is dropped.

`provenance.run_id` is the pipeline's run id. The Spark runner stamps the same id and the release's bundle digest on every Iceberg commit: see [Commit stamps](../advanced/spark-iceberg-aws.md#commit-stamps).

### Guide: which version ran on that date

Use this for a job forge does not run. Keep one sealed release per deploy, then ask.

1. Seal a release at each deploy, into a directory you keep:

   ```bash
   fluid ship contract.fluid.yaml --release-dir releases/run-8870
   ```

2. Later, ask which release was in force on the day:

   ```bash
   fluid runs status commerce.orders --release-dir releases --on 2026-10-14
   ```

3. Read the `In force` block for the version and the `code` line for the revision. If the job writes Iceberg tables through forge's Spark runner, match a commit to its release with the `bundle` digest and `fluid.bundle-digest` in the table's snapshot summary: see [Commit stamps](../advanced/spark-iceberg-aws.md#commit-stamps).

See [`fluid ship`](./ship.md#publishing-a-release) for how a release is sealed.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | The command ran, including a diff of run IDs that do not exist and logs with no matches. |
| `1` | `runs status` found no builds for the product. |
| `2` | A usage error: a missing required argument, an unknown subcommand, an invalid `--component`. |

With `--release-dir`, the codes are those of [Exit codes with `--release-dir`](#exit-codes-with-release-dir).

## See also

- [Source-aligned acquisition](../advanced/source-aligned-acquisition.md): what produces these run records
- [`fluid retention`](./retention.md): sweep run records past their horizon
- [`fluid stats`](./stats.md): aggregate cost across forge runs
- [`fluid ship`](./ship.md#publishing-a-release): seal the releases that `--release-dir` reads, and [publish them to S3](./ship.md#publishing-to-s3)
- [Spark to Iceberg on AWS](../advanced/spark-iceberg-aws.md#commit-stamps): the stamps on each Iceberg commit
- [Typed CLI errors](../advanced/typed-cli-errors.md): the error catalog
