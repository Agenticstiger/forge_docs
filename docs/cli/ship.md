# `fluid ship`

Run a contract through the 11-stage pipeline in one command: bundle, validate, generate artifacts, validate artifacts, diff, plan, apply, policy-apply and verify, with publish and schedule-sync when you ask for them. It runs the same way on a laptop and in CI.

*(since 0.31.0, [forge-cli #917](https://github.com/Agenticstiger/forge-cli/pull/917))* `fluid ship` runs the 11-stage pipeline. Through 0.30.1 it was a four-stage macro that chained `validate → bundle → plan → apply`; that page text is kept in [The four-stage macro (0.30.1 and earlier)](#the-four-stage-macro-0-30-1-and-earlier). See [The 11-stage runner in 0.31.0](#the-11-stage-runner-in-0-31-0).

::: tip Where this fits
`fluid ship` landed in `0.8.3` alongside the day-2 ops surface.
:::

## Syntax

```bash
fluid ship [contract-path] [options]
```

## The 11-stage runner in 0.31.0

*(since 0.31.0, [forge-cli #917](https://github.com/Agenticstiger/forge-cli/pull/917))*

`fluid ship` runs the [11-stage pipeline](../walkthrough/11-stage-pipeline.md) itself, the same way on a laptop and in CI. Each stage is its own `fluid` process with the argv the generated pipelines use, and stage 7 applies the reviewed `runtime/plan.json` against the bundle stage 1 froze, never a re-plan from the contract. `--explain` prints the plan for your contract and runs nothing:

```text
$ fluid ship --explain
fluid ship: 9 stage(s) selected (env=dev, mode=amend, contract=contract.fluid.yaml)
   1 bundle              run      fluid bundle contract.fluid.yaml --env dev --format tgz --out runtime/bundle.tgz
   2 validate            run      fluid validate runtime/bundle.tgz --env dev --report runtime/validate-report.json --strict
   3 generate-artifacts  run      fluid generate artifacts runtime/bundle.tgz --env dev --contract-path contract.fluid.yaml --out dist/artifacts/
   4 validate-artifacts  run      fluid validate-artifacts dist/artifacts/ --report runtime/validate-artifacts-report.json --strict
   5 diff                run      fluid diff runtime/bundle.tgz --exit-on-drift --env dev --out runtime/diff-report.json
   6 plan                run      fluid plan runtime/bundle.tgz --out runtime/plan.json --mode amend --env dev --check-sovereignty
   7 apply               run      fluid apply runtime/plan.json --bundle runtime/bundle.tgz --mode amend --env dev --ensure-opentofu --report runtime/apply-report.html
   8 policy-apply        run      fluid policy-apply dist/artifacts/policy/bindings.json --mode enforce
   9 verify              run      fluid verify runtime/bundle.tgz --strict --env dev --out runtime/verify-report.json
  10 publish             not run  (opt-in: pass --publish or set RUN_STAGE_10_PUBLISH=true)
  11 schedule-sync       not run  (opt-in: pass --schedule-sync or set RUN_STAGE_11_SCHEDULE_SYNC=true)
```

Stages 10 and 11 run only when asked for, with `--publish` and `--schedule-sync` or their [switches](#stage-switches-and-knobs). A stage with nothing to do is skipped with its reason: stage 3 for a reference-only contract (through 0.32.0; see [Reference-only contracts](#reference-only-contracts)) or with `--no-generate-artifacts`, stage 4 when stage 3 generates no `dist/artifacts/`, stage 8 without `dist/artifacts/policy/bindings.json`, stages 9 to 11 after a dry-run apply, and stage 11 without a scheduler or without DAGs in `dist/artifacts/schedule/` (but see [a product with nothing to schedule](#a-product-with-nothing-to-schedule)). After a dry-run apply in the same pipeline, stage 8 checks the policy bindings instead of enforcing them.

### Select stages

```bash
fluid ship --until plan                  # stages 1-6, then review runtime/plan.json
fluid ship --stage apply,verify --yes    # apply the reviewed plan, then verify it
fluid ship --stage 6-9 --skip-stage policy-apply --yes
```

Stage names and numbers both work, and a range can use names (`--stage plan-verify`). `--publish` and `--schedule-sync` add their stage under `--stage` too. A stage whose input is missing is refused before any stage runs: `--stage apply` without `runtime/plan.json` exits 2 and names stage 6. After `--until`, ship prints the `--stage` value that goes on from there. After a failure it says to run the same command again, or to go on from the failed stage with the same bundle, for example `--stage 5-10` when `--publish` is set, so plan and apply run again before publish.

### A product with nothing to schedule

*(since 0.56.0, [forge-cli #1536](https://github.com/Agenticstiger/forge-cli/pull/1536))* A product can stop having anything to schedule: its last scheduled build becomes continuous, manual or a Flink job. Through 0.55.0 stage 11 was then skipped, and the DAG of an earlier run stayed in the scheduler and kept starting runs. Now stage 11 runs when `SCHEDULER` is an Airflow one and stage 3 has run, and passes `--nothing-scheduled <product-id>` to [`fluid schedule-sync`](./schedule-sync.md), which retires the DAGs of that product and `--env`. It deletes them on a local path and on `git+ssh://`, where forge can read the files. For S3, GCS, SSH, Azure, MWAA, Composer and Astronomer it prints the folder and how to know the files.

- With `SCHEDULER=airflow` and a blank `SCHEDULER_DESTINATION` the stage is still skipped.
- With a `git+ssh://` destination it clones the repository, so it needs access to it.
- Only files that carry forge's mark for the product and environment are deleted. DAGs made from hand-declared `orchestration.tasks` carry none: remove them by hand. The first run with stage 11 after the upgrade can delete DAGs on a local path or `git+ssh://`.
- With `orchestration.engine: none`, nothing is deleted. On a local path the DAGs that stay are named; elsewhere the stage is skipped.

### What stage 2 stops on

*(since 0.47.0, [forge-cli #1247](https://github.com/Agenticstiger/forge-cli/pull/1247))* Stage 2 validates the bundle, and now refuses what [`fluid validate`](./validate.md#validating-a-bundle-tgz) refuses on the contract file, before any artifact is generated or anything is applied. Through 0.46.0 it passed, for example, a quality rule of severity `error` that is not executed, a repeated build id, and a managed Flink build running SQL that no operator listed. It runs `--strict` unless `--no-strict` or `VALIDATE_STRICT=false` says otherwise, so a warning stops the run. For a rule of severity `error` whose key names a column the schema does not declare:

```text
$ fluid ship contract.fluid.yaml --env dev --stage 1-2
...
$ fluid validate runtime/bundle.tgz --env dev --report runtime/validate-report.json --strict
❌ Bundle fail: /path/to/proj/runtime/bundle.tgz
   digest: sha256:b0e5f3d42e003c3741ab541eae0b62f57039a089a78c3b35cbb052609d0ba55e
   issues: 1 total (0 error, 1 warning, 0 info)
   [warning] contract: contract.resolved.yaml: exposes[0].contract.dq.rules[0]: rule 'plot-key' lists 'missing_col' in its key, which the expose's schema does not declare, so fluid test reports it as not executed and nothing is checked. Name columns of exposes[].contract.schema, or declare the column there.
❌ Validation failed: warnings treated as errors (--strict)
ERROR: stage 2 validate failed (exit 1)
Ship aborted at stage 2 validate (exit 1). After the fix, run the same command again; to go on from that stage with this bundle, use --stage 2.
```

*(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* Under `--strict`, stage 2 also stops on an `--env` that is none of the contract's environments, when the contract has overlay files or names environments in its `environments` block. `dev` and the name of a platform the base contract binds to still pass. Pass an environment the contract has, or add `overlays/<name>.yaml`; see [`--env` and environment overlays](./validate.md#env-and-environment-overlays).

An error stops the run with or without `--strict`. A managed Flink build that runs its own SQL is a warning while [`FLUID_FLINK_CONTRACT_SQL_ALLOWLIST`](../advanced/managed-flink-iceberg.md#a-build-s-own-sql) does not approve that SQL: set the variable for the validate stage as well as for apply, or run without `--strict`.

*(since 0.56.0)* `fluid validate` warns when a description holds a value that reads as a credential, and names the field. `fluid ship` passes `--strict`, so it stops at stage 2 for it unless you pass `--no-strict`. Take the value out of the description, and change it at its source.

### Options

Each option takes the flag, then the variable the generated pipelines export, then the default.

| Option | Variable | Default | Description |
|---|---|---|---|
| `[contract-path]` | | `contract.fluid.yaml` in the current directory | The contract. |
| `--env <env>` | `FLUID_ENV` | `dev` | Environment overlay for every stage that reads one. It must start with a letter and hold only letters, digits, `.`, `_` and `-`, at most 64 characters: another name exits 2 before stage 1, because a later stage would refuse it. |
| `--yes`, `-y` | | | Passed to `fluid apply`. Needed in CI. |
| `--dry-run` | | | Same as `--apply-mode dry-run`: apply changes nothing in the target. Plan still writes `runtime/plan.json`. |
| `--apply-mode <mode>` | `APPLY_MODE` | `amend` | Mode for plan and apply: `dry-run`, `create-only`, `amend`, `amend-and-build`, `replace`, `replace-and-build`. |
| `--build-id <id>` | `APPLY_BUILD_ID` | the contract's only build | For `amend-and-build` and `replace-and-build`. An empty value means no build id. |
| `--allow-data-loss` | `ALLOW_DATA_LOSS=true` | | Passed to `fluid apply`. |
| `--allow-policy-removal` | | | *(since 0.54.0, [forge-cli #1467](https://github.com/Agenticstiger/forge-cli/pull/1467))* Passed to `fluid apply`. |
| `--no-verify-digest` | `NO_VERIFY_DIGEST=true` | | Passes `--no-verify-plan-binding --no-verify-federation` to `fluid apply`. |
| `--no-generate-artifacts` | | | Skips stage 3. |
| `--require-artifacts <keys>` | | | *(since 0.33.0, [forge-cli #971](https://github.com/Agenticstiger/forge-cli/pull/971))* Fails the run unless stage 3 writes what it promised. See [Requiring artifacts](#requiring-artifacts). |
| `--release-dir <dir>` | | | *(since 0.33.0, [forge-cli #980](https://github.com/Agenticstiger/forge-cli/pull/980))* Publishes the run as a release in a new directory once every stage it ran passed. See [Publishing a release](#publishing-a-release). |
| `--artifacts <lock>` | `RELEASE_ARTIFACTS` | | *(since 0.42.0, [forge-cli #1115](https://github.com/Agenticstiger/forge-cli/pull/1115))* Seals the external files the lock lists into the release. Needs `--release-dir`, and the variable is read only by a run that seals a release. See [Sealing external files](#sealing-external-files). |
| `--deploy-targets <file>` | `RELEASE_DEPLOY_TARGETS` | | *(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))* Seals where [`fluid runs deploy`](./runs.md#fluid-runs-deploy) copies each external file. Needs `--artifacts`, and the variable is read only by a run that seals a release. See [Deploy targets](#deploy-targets). |
| `--release-archive <path>` | | | *(since 0.42.0, [forge-cli #1123](https://github.com/Agenticstiger/forge-cli/pull/1123))* Also writes the sealed release as one `.tgz` at the path, after the seal and before any `--release-to` upload, and prints its SHA-256. Needs `--release-dir`. See [Release archive](#release-archive). |
| `--release-to <s3-uri>` | | | *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))* Then publishes the sealed release, write-once, under `s3://bucket/prefix/`. Needs `--release-dir` and the `aws` extra. See [Publishing to S3](#publishing-to-s3). |
| `--release-to-require <check>` | | | *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))* Refuses a `--release-to` bucket without `versioning`, or without Object Lock and a default retention (`object-lock`); repeatable or comma-separated. *(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* `object-lock:N` also refuses a lock that would end sooner than N whole days. *(since 0.54.0, [forge-cli #1456](https://github.com/Agenticstiger/forge-cli/pull/1456))* The days count from each object's write. See [Publishing to S3](#publishing-to-s3) and [How long the lock must hold](#how-long-the-lock-must-hold). |
| `--sign` | | | *(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* Signs `release.json` with cosign into `release.json.sigstore.json` beside it, before the release is put in place. Needs `--release-dir`, and is refused with `--release-to`. See [Signing a release](#signing-a-release). |
| `--sign-key <ref>` | | | *(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* With `--sign`: a cosign key, a file path or a KMS URI, instead of keyless signing. A key writes to no transparency log. |
| `--signing-config <file>` | | | *(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* With `--sign`: the signing config of a Sigstore of your own (cosign 3). |
| `--journal-dir <dir>` | | | *(since 0.33.0, [forge-cli #1003](https://github.com/Agenticstiger/forge-cli/pull/1003))* Keeps a stage journal in `dir`, and refuses a rerun whose earlier outcome is unknown. A `--release-dir` run keeps one in `.fluid/ship-journal` without it. See [The stage journal](#the-stage-journal). |
| `--acknowledge-inspected <stage>` | | | *(since 0.33.0, [forge-cli #1003](https://github.com/Agenticstiger/forge-cli/pull/1003))* Reruns a stage whose unknown outcome you inspected, and records it. Name or number; repeatable or comma-separated. |
| `--publish` | | | Runs stage 10. |
| `--target <catalog>` | `PUBLISH_TARGETS` (space-separated; the older `CATALOG` too) | `datamesh-manager` | Catalog to publish to; repeatable. A target names a catalog, never an endpoint: one with `:` exits 2 when stage 10 will publish. |
| `--schedule-sync` | | | Runs stage 11. |
| `--scheduler`, `--scheduler-destination`, `--scheduler-environment-name`, `--scheduler-location`, `--scheduler-workspace` | `SCHEDULER`, `SCHEDULER_DESTINATION`, `SCHEDULER_ENVIRONMENT_NAME`, `SCHEDULER_LOCATION`, `SCHEDULER_WORKSPACE` | | Stage 11's scheduler and its `schedule-sync` options. |
| `--schedule-sync-dry-run` | `SCHEDULE_SYNC_DRY_RUN=true` | | Passes `--dry-run` to `schedule-sync`. |
| `--until <stage>` | | | Stops after that stage. |
| `--stage <spec>` | | | Runs only these stages: `7`, `6-9`, `plan,apply`. |
| `--skip-stage <stage>` | | | Skips a stage; repeatable. `--skip-stage apply` is a pipeline without stage 7, so a dry-run mode no longer skips stages 9 to 11, and stage 8 enforces the bindings, as the Jenkins pipeline does. |
| `--explain` | | | Prints the resolved plan and runs nothing. Exits 0, or 2 when ship refuses its arguments; a stage a real run would refuse for a missing input shows as a warning line. |
| `--ci-output` | | `auto` | Log grouping: `auto`, `github`, `gitlab`, `azure`, `plain`. |
| `--report-dir <dir>` | | `runtime/` where ship runs | Where the run reports go. Ship runs in the current directory, or in the contract's own directory when the contract is outside it. A relative path is taken from the current directory. |
| `--skip-bundle` | | | Accepted and ignored: ship always bundles, so no stage runs a stale bundle. |
| `--skip-plan` | | | Removed: exits 2. Use `--stage` or `--until`. |

The options for single stages (`--strict`, `--emit`, `--exit-on-drift`, `--last-applied`, `--plan-html`, `--policy-mode`, `--verify-strict`) and the `RUN_STAGE_<N>_<NAME>` switches are in [Stage switches and knobs](#stage-switches-and-knobs).

### Reference-only contracts

*(since 0.33.0, [forge-cli #971](https://github.com/Agenticstiger/forge-cli/pull/971))*

Through 0.32.0, stage 3 skipped every contract with a `hybrid-reference`, `reference` or `external-reference` build, even with `--emit`. Stage 4 skipped too, and the run exited 0 with no `MANIFEST.json`. But `fluid generate artifacts` has written ODCS, ODPS and policy artifacts for such contracts for a long time: they do not depend on where the transformation runs. Stage 3 now runs for them as well.

Stage 4 now fails, where it used to skip, when stage 3 was to write `dist/artifacts/` and did not. It still skips under `--no-generate-artifacts`. A CI file from `fluid generate ci` still switches stage 3 off by default for a reference-only contract. *(since 0.33.0, [forge-cli #1000](https://github.com/Agenticstiger/forge-cli/pull/1000))* It does not: only `fluid generate ci --no-generate-artifacts` turns stage 3 off.

### Requiring artifacts

*(since 0.33.0, [forge-cli #971](https://github.com/Agenticstiger/forge-cli/pull/971))*

`--require-artifacts KEYS` fails the run unless stage 3 writes what it promised. A key is one of `generate artifacts`' emit keys:

| Key | Stage 3 must write |
|---|---|
| `odcs` | One ODCS file for each `exposes[]` port of the bundled contract |
| `odps-bitol` | The ODPS product |
| `opds` | The OPDS document |
| `policies` | `policy/bindings.json` |
| `schedule` | At least one schedule file |

```bash
fluid ship --require-artifacts odcs,policies
```

Ship removes the earlier `dist/artifacts/MANIFEST.json` before stage 3 runs. A file counts only when the new MANIFEST lists it and its digest on disk matches, so output left by an earlier run never passes. When a file is missing, stage 3 fails with exit `1` and names every missing file (the port, for ODCS), in the log, in `ship-report.json` and in the JUnit report:

```text
stage 3 generate-artifacts: required artifact missing: schedule: stage 3 wrote no schedule file (orchestration.engine is none, or it is unset and no build has a schedule trigger)
ERROR: stage 3 generate-artifacts failed (exit 1)
Ship aborted at stage 3 generate-artifacts (it exited 0, but --require-artifacts was not met). After the fix, run the same command again; to go on from that stage with this bundle, use --stage 3-9.
```

A run that cannot meet the requirement is refused with exit `2` before stage 1, and `--explain` shows why:

- Stage 3 does not run in this invocation (`--stage`, `--until`, `--skip-stage`, `--no-generate-artifacts`, or `RUN_STAGE_3_GENERATE_ARTIFACTS=false`).
- `--emit` or `GENERATE_EMIT` leaves a required key out.

```text
warning: a real run would stop: --require-artifacts odcs needs stage 3 generate-artifacts in this invocation, and it does not run (--no-generate-artifacts)
```

An unknown key exits `2` and lists the keys: `fluid ship: --require-artifacts: unknown key(s) bogus: use odps-bitol, odcs, opds, schedule, policies`.

### Publishing a release

*(since 0.33.0, [forge-cli #980](https://github.com/Agenticstiger/forge-cli/pull/980))*

`--release-dir DIR` publishes a run as a release, once every stage it ran passed. Use it when a later job, an auditor or a promotion step needs one directory that holds what this run produced.

```bash
fluid ship --release-dir releases/orders-1 --yes
```

The run stages into a new `DIR.partial-<run-id>-*` beside `DIR`. It copies the bundle, the artifacts the artifacts MANIFEST lists (each checked against its digest), the plan when stage 6 ran, and the reports there. It writes `release.json` last, and renames the directory to `DIR`. This is what a run of a one-expose local contract published:

```text
releases/orders-1/
├── artifacts/        the files artifacts/MANIFEST.json lists, with the MANIFEST
├── bundle.tgz
├── bundle.tgz.provenance.json   (since 0.35.0, when the bundle names a source contract)
├── plan.json
├── release.json
└── reports/          ship-report.json, ship-junit.xml, and each stage's report
```

A run that fails, or is interrupted, publishes nothing. Its reports stay in `runtime/` and in the staging directory, and `ship-report.json` names the stage that stopped it. `DIR` does not exist after a failed run. A release run first removes the stage reports in `runtime/`, so only this run's are published. Through 0.34.0 the release directory held the bundle but not its `.provenance.json` file, so a plan made from the release's bundle recorded no source contract and `fluid apply` refused a contract with a dbt build. *(since 0.35.0, [forge-cli #1022](https://github.com/Agenticstiger/forge-cli/pull/1022))* The release holds `bundle.tgz.provenance.json`, written for the release's own place: the same source contract, relative to the release directory (see [The provenance file](./bundle.md#the-provenance-file)). `release.json` lists it in `files` with its sha256, and it stays out of `identity`. A bundle that names no source contract gets no file, and neither does a release on another drive. `fluid ship` then warns `release_provenance_missing`. The file names the contract relative to where the release was published, so keep the release at the same place in the checkout, as CI artifacts restored into the same layout are. A release run reads only local files: it opens no network connection of its own.

**Rules.** `DIR` must not exist, and stages 1 to 4 must run in the invocation. Otherwise ship refuses with exit `2`, and `--explain` says why:

```text
warning: a real run would stop: --release-dir needs stages 1-4 (bundle to validate-artifacts) in this invocation, and stage 3 generate-artifacts does not run (--no-generate-artifacts)
```

**Every port is verified.** *(since 0.33.0, [forge-cli #986](https://github.com/Agenticstiger/forge-cli/pull/986))* Under `--release-dir`, stage 9 passes `--require-every-port` to `fluid verify`, so a run that runs stage 9 publishes a release only when every expose was verified. An expose that was skipped (no verifier for its binding, or a reference-only table that is not built yet), an entry that verify cannot check (no id, or an id used twice) and a contract with no exposes fail stage 9, and nothing is published. `--explain` shows the argument:

```text
   9 verify              run      fluid verify runtime/bundle.tgz --strict --require-every-port --env dev --out runtime/verify-report.json
```

The flag is added whether or not `--no-verify-strict` drops `--strict`. A run that does not run stage 9, for example with `--skip-stage verify`, still publishes. See [Requiring every port](./verify.md#requiring-every-port).

**`release.json`** keeps what the release is apart from how it was made:

| Key | Holds |
|---|---|
| `schema` | `fluid-release/1` |
| `identity` | The product id, environment, `fluidVersion`, Forge version, the exact emit set and any `--require-artifacts` keys, the bundle's MANIFEST digest and archive sha256, the artifacts MANIFEST digest, the plan's digests, the apply mode when stage 7 ran (so a dry run never reads as an apply), and the external files a lock names (`external`, see [Sealing external files](#sealing-external-files)) |
| `identity_digest` | A digest of `identity`. Two clean runs of one checkout give the same `identity` and `identity_digest` |
| `provenance` | The run id, the stage times, the CI run and the report time |
| `gates` | Each stage's number, name, status and reason |
| `files` | The sha256 of every file in the release |

`identity` holds nothing that changes from run to run, so a downstream job compares `identity_digest` to tell whether two runs built the same release. The run id and the times are in `provenance`, outside it.

### Signing a release

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))*

`release.json` pins the plan, the bundle and the identity by digest, so [`fluid runs verify-release`](./runs.md#fluid-runs-verify-release) shows that a release is self-consistent. It does not show who made it: anyone who can write the folder can seal a different release that is just as consistent. `--sign` adds a signature that does.

```bash
fluid ship --release-dir releases/orders-1 --sign --yes
```

With `--sign`, ship signs `release.json` with `cosign sign-blob` into one Sigstore bundle, `release.json.sigstore.json`, beside it. The signing happens after the index is written and before the staging directory is renamed to `DIR`, so a run that cannot sign publishes nothing and exits as any run that fails at the seal. One signature covers the index, and the index pins every other file, so the plan format does not change. The signature file is not listed in `release.json`'s `files`, since a file cannot hold its own signature, and a release verified without a signature check ignores it.

| Flag | Meaning |
|---|---|
| `--sign` | Signs the release this run seals. Keyless unless `--sign-key` is given. |
| `--sign-key REF` | A cosign key, a file path or a KMS URI (`awskms://`, `gcpkms://`, `azurekms://`, `hashivault://`, `k8s://`, `pkcs11://`, `file://`). An encrypted local key needs `COSIGN_PASSWORD`. |
| `--signing-config FILE` | The signing config of a Sigstore of your own, for cosign 3. It replaces the default for a keyless or a keyed run. |

Ship checks what it can before stage 1 and exits `2` for: `--sign-key` or `--signing-config` without `--sign`, a blank value for either (an unset variable does not fall back to keyless signing), `--sign` without `--release-dir`, cosign not on `PATH`, a key that is not a path or KMS URI cosign takes, and a `--signing-config` that is not a file. `--sign` with `--release-to` is refused too, because `--release-to` does not upload `release.json.sigstore.json`: the release it published would be unsigned. Leave out `--release-to` and publish the folder yourself, or leave out `--sign`. What only cosign can say at signing time, such as its version or the Sigstore services, fails the run at the seal.

**What a signature publishes.** Signing with a key writes to no transparency log and asks no timestamp authority. *(since 0.54.0, [forge-cli #1457](https://github.com/Agenticstiger/forge-cli/pull/1457))* With `--signing-config`, the entry goes to the services that file names, keyed or keyless. Forge gives cosign 3 a signing config that names no service (cosign 2: `--tlog-upload=false`), and a key is checked with `--insecure-ignore-tlog`, so a keyed run asks no Sigstore service and works offline. Keyless signing uses the public Sigstore by design: the signer's identity (an email address, or the repository, workflow and branch of a CI run) and the SHA-256 of `release.json` are recorded in the public transparency log, which is append-only, so the entry cannot be removed. Keyless signing needs an identity token, which cosign takes from the CI runner's ambient OIDC where there is one. The same key default holds for `fluid bundle --sign --sign-key`, `fluid runs receipt record --sign --sign-key` and `fluid runs deploy --sign --sign-key`. Through 0.51.x a key-signed file was also recorded in the public log.

Check the signature with [`fluid apply DIR --require-signed`](./apply.md#applying-from-a-sealed-release), which reads `release.json` and its signature once, before it reads anything else of the release. Sign and verify with the same cosign major version, since 2.x and 3.x write different bundle formats.

*(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* `--require-signed` also needs the digest of the release you mean, the one `fluid ship` prints when it publishes: see [Naming the release to apply](./apply.md#naming-the-release-to-apply).

*(since 0.56.0)* When a signed release cannot be put in place after keyless signing, `fluid ship --sign` says so and says that the public log holds an entry that cannot be removed.

### Sealing external files

*(since 0.42.0, [forge-cli #1115](https://github.com/Agenticstiger/forge-cli/pull/1115))*

A product can run code Forge does not build: a PySpark package that writes its own output, a hand-written Airflow DAG, a file another job reads. `--artifacts LOCK` seals those files into the release, next to what the run built, so the release names every piece of code that ran. `$RELEASE_ARTIFACTS` names the lock when the flag is absent.

```bash
fluid ship --release-dir releases/orders-1 --artifacts release-artifacts.yaml --yes
```

The lock lists each file, the sha256 of its bytes, and the repository and commit it was built from:

```yaml
artifacts:
  - name: orders-jobs
    kind: spark-package          # spark-package (.whl, .zip), airflow-dag (.py, .zip) or file
    path: dist/orders_jobs-1.4.0-py3-none-any.whl
    sha256: 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
    source:
      repo: https://git.example.com/data/orders-jobs
      commit: 4b825dc642cb6eb9a060e54bf8d69288fbee4904
      ref: refs/tags/v1.4.0      # optional
  - name: orders-dag
    kind: airflow-dag
    path: dags/orders_daily.py
    sha256: 2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae
    source:
      repo: git@git.example.com:data/orders-dags.git
      commit: 9fceb02d0ae598e95dc970b74767f19372d61af8
```

**Rules.** Ship reads the lock before stage 1 and refuses, with exit `2`, a lock it cannot seal:

- an unknown field, or a `kind` other than the three, or a file name its kind does not take;
- a `name` that is not letters, digits and `._-` (at most 100, starting with a letter or digit), or two names that differ only in case;
- a `path` that is absolute, names a hidden file or directory, or leads out of the lock's directory, by `..` or through a linked directory. A path is relative to the lock's directory, and each of its segments takes letters, digits and `._=+-` only;
- a link, or anything that is not a regular file;
- bytes whose sha256 is not the one the lock names. The message gives the lock's value and never the digest the file has: put the one `sha256sum` prints in the lock;
- a `repo` that is not an `https`, `http`, `ssh` or `git` URL or `user@host:org/repo`, a `commit` that is not 7 to 64 hex characters, or a `ref` with characters a branch or tag name does not take. A user and password in the URL are dropped, as they are from the CI's own source.

`--artifacts` without `--release-dir` is refused, and so is a blank value (`--artifacts "$LOCK"` with `LOCK` unset). `$RELEASE_ARTIFACTS` without `--release-dir` is not read at all, so one variable set for every job of a pipeline leaves the jobs that seal nothing, such as an apply step, alone.

**What the release holds.** When every stage passed, ship reads the lock again, copies each file to `external/<name>/<file>`, and hashes the copy again before `release.json` is written: a file that changed while the run ran publishes nothing. `files` lists each copy with its sha256, and `identity` gains `external`, the entries sorted by name:

```json
"external": [
  {
    "name": "orders-jobs",
    "kind": "spark-package",
    "path": "external/orders-jobs/orders_jobs-1.4.0-py3-none-any.whl",
    "digest": {"sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"},
    "source": {
      "uri": "git+https://git.example.com/data/orders-jobs@refs/tags/v1.4.0",
      "digest": {"gitCommit": "4b825dc642cb6eb9a060e54bf8d69288fbee4904"}
    }
  }
]
```

Each entry is shaped like a SLSA provenance `resolvedDependencies` entry, with its source the way `fluid bundle --attest` records the contract's own. No path on the machine that ran ship is recorded, so two clean runs with the same lock and bytes give one `identity_digest`, and a changed file gives a new one. [`fluid runs status --release-dir`](./runs.md#which-release-was-in-force) prints one `external` line for each file.

### Deploy targets

*(since 0.42.0, [forge-cli #1125](https://github.com/Agenticstiger/forge-cli/pull/1125))*

`--deploy-targets FILE` seals, beside the external files `--artifacts` names, where each one goes in this environment. [`fluid runs deploy`](./runs.md#fluid-runs-deploy) reads the targets from the verified release, never from the checkout, so a deploy copies exactly what was sealed to exactly where it says. `$RELEASE_DEPLOY_TARGETS` names the file when the flag is absent, read only beside `--release-dir`, as `$RELEASE_ARTIFACTS` is. One file per environment:

```yaml
# deploy/prod.yaml
deploy:
  account: "123456789012"     # the AWS account every target bucket belongs to
  region: eu-north-1          # optional: the targets' region (default: the profile's)
  targets:
    - artifact: orders-dag    # a name the --artifacts lock lists
      to: s3://acme-airflow/dags/orders_dag.py
    - artifact: orders-jobs
      to: s3://acme-jobs/jobs/orders_jobs-1.4.0.zip   # a key per version: see runs deploy
```

```bash
fluid ship contract.fluid.yaml --env prod --stage 1-4 --strict \
  --release-dir handoff/prod --artifacts artifacts.lock.yaml --deploy-targets deploy/prod.yaml \
  --release-to s3://acme-releases/orders/ --release-to-require versioning
```

The release records them in `identity["deploy"]`: the account, the region, and each target with the artifact's kind, release path and sha256 from the lock, every Airflow DAG last. They are part of the identity digest and not of the code digest, so the releases of one commit for nonprod and prod share their code and differ in where it goes.

Refused before stage 1 (exit `2`): `--deploy-targets` without `--release-dir` or without `--artifacts`, a blank value, a field the format does not allow, an account that is not 12 digits (write it quoted), a region that is not one, an artifact the lock does not list, a `to` that is not one `s3://bucket/key` object (a prefix ending in `/` is not), two targets with one `to`, or a file over 5 GiB, more than one copy writes. [`fluid runs verify-release`](./runs.md#fluid-runs-verify-release) then checks that each target is a sealed external file, by its path and sha256.

A release that will be deployed from S3 must be published to a bucket with versioning `Enabled` (`--release-to-require versioning`): `runs deploy` pins each copy to the version that was verified, and refuses a bucket whose versioning is `Suspended` or off. An environment cannot be named `receipts` or `deploys`, the folders beside it.

### Release archive

*(since 0.42.0, [forge-cli #1123](https://github.com/Agenticstiger/forge-cli/pull/1123))*

For a platform that takes one file rather than a directory, `--release-archive PATH` writes the sealed release as a `.tgz`:

```bash
fluid ship contract.fluid.yaml --stage 1-4 --strict \
  --release-dir handoff/packet \
  --release-archive handoff/forge-release.tgz
```

- It holds every file of the sealed directory at its path: `release.json` at the archive's root, no folder around it, and every file the release sealed (the bundle, the artifacts and what the scaffold emitted into them, external files, reports). Empty folders are not kept, and modes are normalized (below).
- It is written only after the seal succeeds, and before any `--release-to` upload, so a failed upload keeps it.
- Its bytes are the same for the same sealed release: entries in sorted order, a fixed modification time (`SOURCE_DATE_EPOCH`, else 0), owner and group 0 with no names, modes `0644` and `0755`, and a gzip header with no time or file name, the rules `bundle.tgz` follows and the [Reproducible Builds](https://reproducible-builds.org/docs/archives/) project gives for archives. Its SHA-256 therefore holds across reruns of one sealed release with the same `SOURCE_DATE_EPOCH`. Two runs seal different releases (their reports and run times differ), so their archives differ too.
- Ship prints `Release archive: PATH (sha256:...)`, and the run report records `release.archive` as `{path, status: written, sha256}` or `{path, status: not-written, reason}`.
- It is written owner-only (`0600`) to a temporary file of its own beside PATH and renamed into place; widen the mode yourself if another user hands it on. A failure, an unreadable folder in the release included, leaves no archive and no temporary file, keeps the sealed directory, and fails the run (exit `1`, or `3` after an apply). An archive already at PATH is replaced whole.

Refused before stage 1 (exit `2`), creating nothing: no `--release-dir`, a blank value, a path inside the release directory (links resolved), a folder, a link, or a file name over 200 characters. Without the flag nothing changes. Upload is not part of it: hand the file on with your own tooling, and check it with `sha256sum`.

### Publishing to S3

*(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))*

`--release-to s3://bucket/prefix/` publishes the release once the run has sealed it in `--release-dir`. A job that deploys, an auditor or a later stage then reads one place that nothing rewrites.

```bash
fluid ship --release-dir releases/orders-1 --release-to s3://acme-releases/orders/ --yes
```

**Where it goes.** Every file of the release goes under `<prefix>/<product>/<code hex>/<env>/`. The code hex is the hex of the release's `code_digest` (see [The code digest](#the-code-digest)), which is the same for each environment sealed from one commit and one lock. So `dev` and `prod` releases of one commit sit side by side under one code digest, and each environment's release is its own sealed packet.

**How it writes.** Each file is one single-part `PutObject` with `ChecksumSHA256` and `If-None-Match: *`: S3 refuses bytes that are not that digest, and refuses to replace an object at the key. Each object is read back with `HeadObject` and `ChecksumMode=ENABLED`. `release.json` is checked before anything is written and goes up last, so a reader that finds it finds every file it lists.

- An object already at a key counts as published only when its SHA-256 is the release's. Running the publish of the same sealed directory again writes nothing and succeeds.
- A `release.json` there with other bytes is a release another run sealed for this code and environment. When it has this run's `identity_digest` and verifies intact, as [`fluid runs verify-release`](./runs.md#fluid-runs-verify-release) checks it, that release stands: reports and run times are run details, not identity, so nothing is written, the run succeeds and the report says `already-published`. A release there of another identity, for the same code and environment (another bundle, artifacts or plan), fails the run with both digests, and so does one that does not verify. Nothing is written either way. A published release never changes.
- An object with other bytes, a denied write or a read-back that does not match fails the run. The message says how many objects were written. *(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* An object counts as written as soon as S3 takes it, so when the first object read back without a lock, the message gives the count of objects written, and when `release.json` is among them it says that a reader can take the release as published although the run failed. Under a prefix with no `release.json`, an earlier run stopped partway, and a run again seals other report bytes under the same keys, so it is refused. *(since 0.42.0, [forge-cli #1128](https://github.com/Agenticstiger/forge-cli/pull/1128))* The message lists the objects there (at most ten, then how many more). Delete them, then run the same ship again: on a versioned bucket the delete leaves a delete marker as the current version, which S3 takes as no object, so the conditional write goes through, and the old versions stay behind, noncurrent, until a lifecycle rule or an admin removes them. With Object Lock the versions stay until their retention ends, and in `GOVERNANCE` mode only `s3:BypassGovernanceRetention`, which a writer should not hold, deletes them early: seal from a new commit instead, which gives a new code digest and so a new prefix. When the bucket's lock cannot be read, the message gives both ways.
- A write that raced a delete of its key (HTTP 409) is tried again, up to three times.
- A file over 5 GiB is refused before any write: a multipart upload keeps no full-object SHA-256.

A failed publish leaves the sealed directory as it is, and ship exits `1` (`3` after an apply). The run report's `release` block gains `remote`: the `uri`, a `status` (`published`, `already-published` or `not-published`), and `written` and `already_there`, or the `reason`.

**Refusals before stage 1** (exit `2`): `--release-to` in a run whose CI names no commit (the release then has no code digest to file it under), or a commit that is not a full 40- or 64-hex one, `--release-to` without `--release-dir`, a blank value, a target that is not `s3://bucket/` or `s3://bucket/prefix/` (each prefix segment takes letters, digits and `._=+-`), an unknown `--release-to-require` check, or `--release-to-require` without `--release-to`. Without boto3, the `aws` extra, ship says to install it. The product id and the environment must also be valid key segments: letters, digits and `._=+-`, starting with a letter, digit or `_`.

**What it does not do.** `If-None-Match` only stops this command from replacing an object. Anyone with `s3:PutObject` on the bucket can still overwrite one, and anyone with `s3:DeleteObjectVersion` can delete one, after which a new release could be written in its place. To make the objects themselves hold, use S3 Object Lock with a default retention and pass `--release-to-require object-lock`:

- the bucket must have Object Lock enabled **and** a default retention rule, with a mode and a period in days or years. An enabled lock with no rule locks nothing, so that is refused, and the message names what is missing;
- every object, once written or found already there, must read back with a lock mode (`GOVERNANCE` or `COMPLIANCE`) and a retain-until date still to come. *(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))* When an object already there is no longer locked, the run is refused before `release.json` is written. The message gives the count, the last date a lock ran out, and two ways on: extend each version's retention (`aws s3api put-object-retention`), or publish under a new code digest from a new commit. Without `object-lock` required, such a re-run stands as before. When another run published this identity, every key its `release.json` lists is checked;
- `GOVERNANCE` retention can still be bypassed by anyone with `s3:BypassGovernanceRetention`. `COMPLIANCE` retention cannot be shortened or removed by anyone, the root user included, until it runs out, and neither can the bucket be deleted. Ship prints which one the objects carry, and the report's `remote.retention` records it.

#### How long the lock must hold

*(since 0.47.0, [forge-cli #1245](https://github.com/Agenticstiger/forge-cli/pull/1245))* `--release-to-require object-lock:N` asks for a minimum: the lock of every object must last N whole days, from 1 to 36500. Plain `object-lock` accepts any lock in force, a one-day retention included, and it still does: through 0.46.0 a bucket whose default retention was one day published a release under `object-lock`, and `receipt check --require-locked` then passed it. Each object's own retain-until is judged, because a bucket's default retention guarantees nothing: an explicit upload can override it.

- **Before anything is written**, the bucket's default retention must be at least N days. A default in years counts 365 days a year, so `object-lock:366` refuses a default of one year.
- **Each object just written** must reach its `LastModified` plus N days, less 60 seconds of slack: a store may floor the date to the second, and some compute it before the key exists. *(since 0.54.0, [forge-cli #1456](https://github.com/Agenticstiger/forge-cli/pull/1456))* An object already there is judged the same way.
- **An object already there** must reach its own `LastModified` plus N days, less the same 60 seconds. *(since 0.54.0, [forge-cli #1456](https://github.com/Agenticstiger/forge-cli/pull/1456))* That is the lock the bucket default gave it when it was written, so it meets the minimum however much of it has run since: a re-run of the same release, a retry after a partial failure and a release another run already published all pass with a default of exactly N days. An object written more than N days ago passes with any lock that has not run out. A lock cut short so that it ends before `LastModified` plus N days is refused. In earlier releases an object already there had to hold N days from now, with no slack, and a bucket default of exactly N days refused a re-run. To gate a release for N more days from now, extend each object version's retention (`aws s3api put-object-retention`).
- A lock that ends too soon fails the publish, as a lock that ran out does, and so does a lock that cannot be read back: ship exits `1`, or `3` after an apply.

With `object-lock:7`, a bucket whose default retention is one day is refused, and nothing is written:

```text
fluid ship: release not published to s3://library-scratch/loans/: --release-to-require object-lock:7: the bucket library-scratch has a default retention of GOVERNANCE, 1 days, under 7 days, so new objects would be unlocked sooner. Raise the default (aws s3api put-object-lock-configuration), or ask for fewer days; nothing was written
```

On a bucket whose default is 30 days the same command publishes:

```text
Release published to s3://library-releases/loans/gold.library.loans_v1/eed4...a1dd/prod/ (13 object(s) written, 0 already there)
Each object carries Object Lock retention: GOVERNANCE, 30 days (s3:BypassGovernanceRetention can still delete it)
```

When the lock of an object already there ends before its `LastModified` plus N days, for example because its retention was cut short after the write, the publish is refused before `release.json` is written, and the message names the ways on. Here every object but `release.json` was already there, so this run wrote nothing:

```text
fluid ship: release not published to s3://library-releases/loans/: --release-to-require object-lock:7: 1 object(s) under s3://library-releases/loans/gold.library.loans_v1/faa1...c4eb/prod/ are locked for under 7 days from their write (the earliest lock ends 2026-12-24T08:50:28Z). Extend each version's retention (aws s3api put-object-retention), raise the bucket default for new objects (aws s3api put-object-lock-configuration), or publish under a new code digest, from a new commit; 0 object(s) were written and 3 were already there; release.json is written last, so no reader takes this release as published
```

Refused before stage 1 (exit `2`): a number that is not whole days (`30d`, `2y`, `7.5`), `0`, a number above 36500, two different numbers, and `object-lock` beside `object-lock:N`. Each message names the fix:

```text
fluid ship: --release-to-require: object-lock:30d: '30d' is not a number of whole days: give whole days, 1 to 36500 (a year is 365)
fluid ship: --release-to-require: object-lock:7 and object-lock:30 disagree: give one number of days
fluid ship: --release-to-require: object-lock and object-lock:7 together: give object-lock:7 alone
```

A receipt has a similar gate, [`--require-locked-days`](./runs.md#fluid-runs-receipt-check), which asks a different question: how many more days each lock holds, counted from the time of the check, with no slack. The outputs came from forge-cli `main`, against a moto S3 server with Object Lock. It was not run against S3 itself or against MinIO.

`--release-to-require versioning` keeps every earlier version of an object that is overwritten. [`fluid runs verify-release`](./runs.md#fluid-runs-verify-release) tells whether a published release is still intact.

**Credentials.** The default AWS credential chain, as for every AWS command. The publish needs `s3:PutObject` and `s3:GetObject` on the prefix (`s3:ListBucket` is not needed), `s3:GetObjectRetention` to read the lock back, `kms:GenerateDataKey` and `kms:Decrypt` for an SSE-KMS bucket, and `s3:GetBucketVersioning` or `s3:GetBucketObjectLockConfiguration` for the checks.

*(since 0.56.0)* With `--release-to-require object-lock`, the report and the log name the lock the objects have: the weaker mode and the earliest end among the objects read back, as `GOVERNANCE, until <time>`. Whether a lock has run out is told by the store's own time. A store whose answers carry no `Date` header is refused, and `object-lock:N` refuses one that gives no `LastModified`.

### The code digest

*(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))*

A release now names the commit it was built from, inside `identity`, and the digest of its code, beside it:

- `identity.source` is `{"uri": "git+<repo>", "digest": {"gitCommit": "<commit>"}}`, taken from the CI's own variables (the ones listed under [What `release.json` holds](./runs.md#what-release-json-holds)). It is left out when the CI names no full commit: 40 or 64 hex characters, as every CI names it. A short commit is not used, since it would give one commit two code digests. The ref is not in it, so a branch build and a tag build of one commit name one source. Until now the commit was only in `provenance`, outside `identity_digest`.
- `code_digest` is the sha256 of the canonical JSON of `identity`'s `product_id`, `source`, `external`, `forge_version` and `fluid_version`. It is the same for every environment sealed from one commit and one lock, and changes when the commit, an external file or the Forge or FLUID version changes. A release with no source commit has no `code_digest`.

*(since 0.42.0, [forge-cli #1122](https://github.com/Agenticstiger/forge-cli/pull/1122))* When the contract sits in a git checkout at another commit than the CI names, `--release-dir` is refused before stage 1 (exit `2`). That happens when the contract lives in a second repository or a submodule, or when a pull-request pipeline builds a local merge commit (Bitbucket, Jenkins "merge with target"). Seal from the checkout the CI variable names, or set the CI's commit and repository variables to the checkout's. Setting the commit alone would file this checkout's commit under the other repository's URL. GitHub's `pull_request` checks out the merge commit that `GITHUB_SHA` names, so it matches. The code digest is the named commit's, so the release must be built from it. A contract outside a git checkout is not checked. When git cannot say which commit the checkout is at (git is missing, or a "dubious ownership" checkout in a container), ship warns `release_checkout_unknown` and goes on.

`identity_digest` still differs per environment, because `identity` holds the environment and each environment's bundle. `code_digest` is the key that spans them. [`fluid runs verify-release`](./runs.md#fluid-runs-verify-release) recomputes it.

### The stage journal

*(since 0.33.0, [forge-cli #1003](https://github.com/Agenticstiger/forge-cli/pull/1003))*

`fluid ship` can keep a journal of what each stage did, so that a rerun after a crash does not apply, publish or schedule again against a target nobody has looked at. It is on with `--journal-dir DIR`, and with every `--release-dir` run, which keeps it in `.fluid/ship-journal` under the project. Without either flag no journal is kept and no stage is refused. The one change is that the run report records a stage that exits 129 to 159, or is killed by a signal, as `unknown` instead of `failed`.

```bash
fluid ship --journal-dir /var/lib/fluid/ship-journal --yes
fluid ship --journal-dir /var/lib/fluid/ship-journal --stage 6-7 --yes --acknowledge-inspected apply   # after an apply of unknown outcome
```

**What it writes.** One append-only JSON Lines file for each release, named by the bundle's digest, for each target, which is the product and the environment: `DIR/<product id>/<env>/<digest hex>.jsonl`, beside a `.lock` file. The product id and the environment are written as file names, and an id with upper-case letters gets a short hash added. A run holds the target through that lock, and a second run is refused before it rebundles. Each stage that runs leaves two events. `started` is written and fsynced before the stage runs (for `bundle`, once it has passed, because the bundle names the release). A stage that is skipped, or refused by the journal, leaves none. `finished` carries its status, its exit code and receipts: the report files the attempt wrote with their digests, the plan's digests, and the lineage and serial of local OpenTofu state. A file opens with an `opened` event, and an acknowledgement is an `acknowledged` event.

```text
{"argv": ["plan", "runtime/bundle.tgz", "--out", "runtime/plan.json", ...], "attempt": 1, "event": "started", "name": "plan", "run_id": "852290d84289", "side_effects": false, "stage": 6, ...}
{"attempt": 1, "event": "finished", "exit_code": 0, "name": "plan", "receipts": {"files": {"runtime/plan.json": "sha256:a47e..."}, "plan": {...}}, "stage": 6, "status": "passed", ...}
```

Nothing is rewritten: a rerun adds attempts. A last line cut off by a crash is ignored. The `argv` of a stage is recorded with credential-bearing values masked.

**What it refuses.** Before a stage that changes the target runs, ship reads what earlier attempts left. These stages change it: `apply`, unless it is a dry run, `policy-apply`, unless it only checks, `publish`, and `schedule-sync`, unless it is a dry run. The stages that only read always rerun.

| Left by an earlier attempt | The stage is refused until |
| --- | --- |
| An attempt of that stage that could change the target (a dry run or a check never counts), in any release of the target, that started and never finished, or finished `unknown`: ship was interrupted or killed, the stage was killed by a signal (exit 129 to 159, such as 130 for Ctrl-C), or a CI job timed out. An unknown `apply` also blocks `policy-apply`, `publish` and `schedule-sync`, which would act on a target nobody has looked at | You inspect the target and pass `--acknowledge-inspected STAGE`, which records it |
| An `apply` in this release that failed or whose outcome was unknown, so the plan it ran is stale | Stage 6 has planned again through ship, and `runtime/plan.json` is that plan: `--stage 6-7` |

```text
stage 7 apply: stage journal: stage 7 apply started in this release for env dev at 2026-11-19T06:20:00.000Z and has no known outcome (attempt 1), so what it changed in the target is unknown. Inspect the target, then run again with --acknowledge-inspected apply
```

```text
stage 7 apply: stage journal: stage 7 apply failed in attempt 2 for this release, so it may have changed part of the target and the plan it ran is stale. Plan again against the target as it is now, then apply (--stage plan-apply)
```

The refused stage is recorded with exit code `2` and ship stops, exiting `1` (`3` if an apply has already changed something). `--acknowledge-inspected` takes a stage name or number, repeated or comma-separated, and one acknowledgement of a stage clears its unresolved attempts in every release of the target. After an unknown `apply` that blocks `policy-apply`, `publish` or `schedule-sync`, name `apply`. It exits `2` for an unknown stage (the message lists them), for a stage that changes nothing, and when there is no journal to record it in (`--journal-dir` or `--release-dir`). Acknowledging an unknown `apply` does not make the old plan good: the next `apply` is still refused until the plan is made again. Nothing is rolled back. Recovery goes forward: inspect, plan again, apply again.

**Seeing it.** `--explain` prints the journal's path and marks each stage the journal would refuse, with its reason, and ends with the warning `a real run would stop`. The run report, `runtime/ship-report.json`, has a `journal` block when a journal is kept: the `dir` (`.fluid/ship-journal` for the default, a project-relative path, or the label `--journal-dir`, never an absolute path), the `path` of the release file below it, and the `digest` of that file when the report was written. A release published with `--release-dir` carries the same block under `provenance.journal` in `release.json`.

**Where to keep it.** The journal is evidence only where the checkout cannot write it. Keep `DIR` outside the checkout, and out of reach of runs at a lower trust level: a CI cache that a pull request can fill is such a reach. The default under `--release-dir` is in the checkout, where it guards a working copy against its own reruns. Ship follows no symbolic link below the journal directory, reads only regular files with one link, and refuses a journal file larger than 8 MiB, and more than 64 MiB for the release files of one target. A journal that cannot be opened or written refuses only the stages that change the target. A `--journal-dir` that cannot be created or opened is a usage error, exit `2`, before stage 1:

```text
fluid ship: stage journal: cannot create the stage journal directory /dev/null/x/gold.customer.analytics_360_v1/dev: Not a directory
```

### Stage switches and knobs

*(since 0.31.0, [forge-cli #929](https://github.com/Agenticstiger/forge-cli/pull/929))*

A generated pipeline exposes a switch per stage, `RUN_STAGE_<N>_<NAME>` (`RUN_STAGE_1_BUNDLE` to `RUN_STAGE_11_SCHEDULE_SYNC`), and `fluid ship` reads the same variables:

- `false` switches a stage off, under `--stage` too: a CI step names its stage, it does not decide whether it runs. A step whose stages are all switched off prints `fluid ship: stage 5 diff is switched off (RUN_STAGE_5_DIFF=false): nothing to run` and exits 0 without writing a report; the run's first step records the switch for that stage in the shared report. Flags that leave nothing to run on their own still exit 2.
- `true` switches on stage 10 or 11, only in a run that does not name its stages with `--stage`, so a CI step that runs `--stage 3` never publishes. `--publish` and `--schedule-sync` beat their own switch.
- Any other value leaves the default. With stage 3 switched off, stage 4 skips instead of asking for `dist/artifacts/`. With stage 7 switched off, a dry-run mode no longer skips stages 9 to 11, and stage 8 enforces the bindings.

Each stage option takes the flag, then the variable the Jenkins pipeline already read, then the default. A flag beats its variable both ways:

| Stage | Option | Variable | Default | Description |
|---|---|---|---|---|
| 2, 4 | `--strict`, `--no-strict` | `VALIDATE_STRICT` | on, unless the variable is `false` | `--strict` for `validate` and `validate-artifacts`. |
| 3 | `--emit <list>` | `GENERATE_EMIT` | every emitter | `generate artifacts --emit`, comma-separated: `odps-bitol`, `odcs`, `opds`, `schedule`, `policies`. *(since 0.33.0, [forge-cli #979](https://github.com/Agenticstiger/forge-cli/pull/979))* `spark` is a sixth key, and `GENERATE_EMIT` in a generated Jenkinsfile lists it. `--explain` assumes only the outputs it names, so stage 8 shows as skipped without `policies`. |
| 3 | `--odps-lf-version <v>` | `ODPS_VERSION` | `4.2` | *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The Linux Foundation ODPS version stage 3 writes for `opds`: `4.1` or `4.2`. See [Standard versions](#standard-versions). |
| 3 | `--odps-bitol-version <v>` | `ODPS_API_VERSION` | `v1.1.0` | *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The Bitol ODPS version for `odps-bitol`: `v1.0.0` or `v1.1.0`. |
| 3 | `--odcs-version <v>` | | `3.2.0` | *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The ODCS version for `odcs`, for the contract beside each Bitol output port and for the contracts a 4.2 document names: `3.1.0` or `3.2.0`. ODCS has no variable. |
| 5 | `--exit-on-drift`, `--no-exit-on-drift` | `DIFF_EXIT_ON_DRIFT` | on, unless the variable is `false` | Whether drift fails stage 5 or is only reported. |
| 5 | `--last-applied <plan>` | `DIFF_LAST_APPLIED` | | `diff --last-applied`: compares with the plan the last apply ran, so a change the contract makes is pending, not drift. A missing file is a first run, compared with the contract alone. |
| 6 | `--plan-html`, `--no-plan-html` | `PLAN_HTML` | off, unless the variable is `true` | Also writes `runtime/plan.html`. |
| 8 | `--policy-mode <mode>` | `POLICY_APPLY_MODE` | `enforce` | `enforce` or `check`. After a dry-run apply in the same pipeline, `enforce` becomes `check`. Another value exits 2 before stage 1. |
| 9 | `--verify-strict`, `--no-verify-strict` | `VERIFY_STRICT` | on, unless the variable is `false` | `--strict` for `verify`. With `--release-dir`, `verify` also gets `--require-every-port`. |

Stages 2 and 4 also write `runtime/validate-report.json` and `runtime/validate-artifacts-report.json`. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* When stage 11 runs (a scheduler is set, stage 3 wrote DAGs or [the product has nothing to schedule](#a-product-with-nothing-to-schedule), and apply was not a dry run), it passes `--report runtime/schedule-sync-report.json` to `fluid schedule-sync`.

### Standard versions

*(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* Stage 3 writes the newest version of each standard: ODPS 4.2, Bitol ODPS `v1.1.0` and ODCS 3.2.0. Through 0.52.x it wrote 4.1, `v1.0.0` and 3.1.0. `fluid ship` takes the three options of [`fluid generate artifacts`](./generate-artifacts.md#standard-versions) and hands each to stage 3 when it is given:

```bash
# the versions stage 3 wrote through 0.52.x
fluid ship contract.fluid.yaml --odps-lf-version 4.1 --odps-bitol-version v1.0.0 --odcs-version 3.1.0
```

- An environment that cannot pass flags pins the two ODPS documents with `ODPS_VERSION=4.1` and `ODPS_API_VERSION=v1.0.0`. ODCS has no variable, so `--odcs-version 3.1.0` is the only way to keep it at 3.1.0.
- An option or a variable that is blank is no choice at all, here and on `fluid generate artifacts` alike.
- A version no exporter writes is refused with exit 2 before stage 1, with the event `odps_lf_version_unsupported`, `odps_bitol_version_unsupported` or `odcs_version_unsupported`. The message lists the versions that standard does write. An option is read whatever `--emit` says. A pin is read only when stage 3 runs in this invocation and its emit list (`--emit` or `$GENERATE_EMIT`) writes that standard, so a run that writes no document never reads one. A pipeline that still carries a pin to a version no exporter writes (`ODPS_VERSION=4.0`, say), which stage 3 used to ignore with a log warning, now stops until the pin is removed or corrected.
- Stage 4 reads each document by the version it declares: see [`fluid validate-artifacts`](./validate-artifacts.md#what-it-checks).

### Stage 9 on a fresh deploy

Stage 9 runs `fluid verify --strict`, and *(since 0.31.0, [forge-cli #890](https://github.com/Agenticstiger/forge-cli/pull/890))* a deploy where nothing could be checked fails it. That is a product none of whose exposes forge-cli can verify, and a first deploy of a [reference-only](./verify.md#reference-only-contracts) contract, whose tables an external dbt or Airflow run has not built yet. The stage stays red until a table exists, and `fluid ship` stops there with exit `1`:

```bash
fluid ship contract.fluid.yaml --stage bundle,verify
echo $?
```

```text
── stage 9/11 · verify ────────────────────────────────────────
$ fluid verify runtime/bundle.tgz --strict --env dev --out runtime/verify-report.json
...
🔵 Not built yet (reference-only): 1
================================================================================

📄 Report saved: .../runtime/verify-report.json
❌ --strict: nothing was verified: all 1 expose(s) were skipped (1 reference-only, not built yet: orders). Re-run once the external pipeline has built orders (the INFO line above each gives its
error), or pass --warn-only (in a generated Jenkins pipeline, set VERIFY_STRICT=false) if the skip is expected.
ERROR: stage 9 verify failed (exit 1)
Ship aborted at stage 9 verify (exit 1). After the fix, run the same command again; to go on from that stage with this bundle, use --stage 9.
1
```

To let the pipeline pass until the first table exists, set `VERIFY_STRICT=false` or pass `--no-verify-strict`. Stage 9 then runs `fluid verify` without `--strict` and exits `0`, and it also stops failing on CRITICAL drift, so turn it back on once the table is built. In a generated Jenkinsfile `VERIFY_STRICT` is a boolean parameter that defaults to true (`--no-verify-strict-default` generates it as false). In a generated GitHub Actions workflow it is the repository variable `VERIFY_STRICT`, empty by default. See [When nothing was checked](./verify.md#when-nothing-was-checked).

### Required artifacts and change-request builds

*(since 0.37.0)* `--require-artifacts` also accepts `custom-scaffold` and `pyspark-schema`. On a build its CI marks as a change request, `fluid ship` leaves `custom-scaffold` out of stage 3 and says so in the stage's notes. A run that would seal a release (`--release-dir`) or publish while `--require-artifacts` names `custom-scaffold` is refused with exit 2. `--adopt-tables` is passed to the apply stage. See [Custom scaffold](./generate-artifacts.md) and [Adopting existing Glue tables](./apply.md).

*(since 0.37.0)* A release's `release.json` also records each expose's version (`identity.expose_versions`) and the CI's source revision, repository and ref (`provenance.source`). See [`fluid runs status`](./runs.md).

### A wrapped store token

*(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))* A runner such as Command Center can hand a run its OpenBao or Vault token response-wrapped, as `FLUID_VAULT_WRAPPED_TOKEN`, and a wrapper opens once. Ship runs each stage as its own process, so through 0.36.0 only the first stage that reached the store could use the wrapper. With OpenBao state encryption, `fluid diff` and `fluid apply` both reach it, so `diff` spent it and `apply` then failed. Now a ship of two or more stages opens the wrapper before the first stage and hands every stage the token it yields:

- **One unwrap, one revoke.** Ship opens the wrapper once, hands each stage the token through a pipe, and revokes that token when the run ends, also after a failed stage and after Ctrl-C. No stage revokes it. dbt, a project's build steps and the stage's other child processes never see the token. `tofu` gets it, as `BAO_TOKEN`, only for OpenBao state encryption, which needs it to reach the key. A stage reads the pipe, which `FLUID_VAULT_SHIP_TOKEN_FD` names, as it starts. Windows has no inherited pipes, so there the token travels in `FLUID_VAULT_SHIP_TOKEN`, which the stage takes out of its environment at once. Ship sets both names for its stages, an operator never does, and a project `.env` cannot set them.
- **A wrapper that cannot be opened stops the run before any stage.** Ship exits 2 with a message that starts `fluid ship: no stage ran:`. It happens when the wrapper is spent, when no store address is set, and when the store cannot be reached. For a spent wrapper the message says to treat the run's credentials as exposed, unless this run opened it.
- **A ship of one stage leaves the wrapper to that stage**, as before, so a pipeline that runs one stage per CI step works as it did. A single `fluid apply` uses the wrapper itself.
- **A wrapper serves one `fluid ship` invocation.** A run split over several invocations needs a wrapper for each.

The store resolver reads this token before any other, a project `.env` token included, and `fluid doctor` reports its auth method as `ship-token`. A ship that SIGTERM or SIGKILL ends does not revoke the token, which then lasts until its TTL. See [A response-wrapped token](./secrets.md#a-response-wrapped-token).

### Exit status

| Code | Meaning |
|---|---|
| `0` | Every selected stage passed or was skipped, or every stage the flags selected is [switched off](#stage-switches-and-knobs). |
| `1` | A stage failed. *(since 0.42.0, [forge-cli #1116](https://github.com/Agenticstiger/forge-cli/pull/1116))* Also a `--release-to` publish that failed after the local seal. |
| `2` | Ship refused its arguments: an unknown stage or a reversed range, no stage left to run, an environment name a stage would refuse, a publish target with `:`, `--dry-run` with another `--apply-mode`, a missing input, no contract, a contract that is missing, symlinked or under a system path, or `--skip-plan`. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* Also a version option, or a pin that stage 3 would read, that no exporter writes: see [Standard versions](#standard-versions). *(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))* Also a wrapped store token that cannot be opened: see [A wrapped store token](#a-wrapped-store-token). |
| `3` | A stage failed after apply changed something, so those changes are live. A dry-run apply changes nothing. |
| `130` | Interrupted. |

The failing stage's own exit code is in the report and in the line ship prints when it stops, for example `Ship aborted at stage 5 diff (exit 2)`. The first Ctrl-C does not stop ship at once: it waits for the running stage to end, then stops the run (exit 130). From a terminal the stage gets the same Ctrl-C and may stop on its own. A second Ctrl-C stops the stage.

*(since 0.56.0, [forge-cli #1547](https://github.com/Agenticstiger/forge-cli/pull/1547))* Except on Windows, a stage that runs OpenTofu can take up to 30 seconds to end after Ctrl-C or SIGTERM, while OpenTofu gives back its state lock. Give a container or a pod at least that long between SIGTERM and SIGKILL. SIGTERM sent to `fluid ship` alone ends `fluid ship`, and the stage it had started runs on to its end, as before. A CI runner may signal the shell of the step and not the command in it.

*(since 0.56.0, [forge-cli #1539](https://github.com/Agenticstiger/forge-cli/pull/1539))* `fluid policy-apply` and `fluid schedule-sync` now exit `130` on Ctrl-C, where they exited `1`. The [stage journal](#the-stage-journal) records such a stage as unknown, so ship asks for `--acknowledge-inspected` before it runs it again, as it does for `apply`. A script that tests for exit code `1` after Ctrl-C has to expect `130`.

### Reports

Every run that starts a stage writes `runtime/ship-report.json` and `runtime/ship-junit.xml`. The JSON holds the run id, env, mode, contract and the run's exit status, and for each stage its status, the reason it was skipped or failed, its argv, exit code and duration. The JUnit file has one test case per stage.

*(since 0.33.0, [forge-cli #980](https://github.com/Agenticstiger/forge-cli/pull/980))* `ship-report.json` is versioned, `"schema": "fluid-ship-report/2"`. Every stage has one of six statuses:

| Status | Meaning |
|---|---|
| `passed` | The stage ran and passed. |
| `failed` | The stage ran and failed. |
| `skipped-by-policy` | A flag, a `RUN_STAGE_*` switch or a dry run turned it off. |
| `unsupported` | There is nothing to act on: no policy bindings, no DAGs, no scheduler. |
| `not-run` | It was not selected, or came after a failure. |
| `unknown` | It was interrupted or killed by a signal (exit 129 to 159): what it had done by then is not known. |

Each stage also has one `reason`, which replaces `skip_reason` and `failure_reason`, and `started_at` and `finished_at` in UTC. The report gains `written_at`, a `journal` block when a [stage journal](#the-stage-journal) is kept, and a `release` block under `--release-dir` with the directory, a `status` (`published` or `not-published`), the `identity_digest` and the `reason` (with `--release-to`, also `remote`: see [Publishing to S3](#publishing-to-s3)). In one-step-per-stage CI, an earlier step's report that is the run's but cannot be read leaves the stages before this step `unknown`, and the run's `exit_code` is not 0. A version 1 record still merges, with `skipped` read as `skipped-by-policy`. JUnit counts `unknown` as a failure and both kinds of skip as skipped.

A CI job that calls `fluid ship --stage N` once per step gets one report: calls with the same run id, env, mode and contract merge, and each call keeps its own records for the stages it selected. The run id is `FLUID_RUN_ID`, else the one in `.fluid/run-id.txt`. *(since 0.56.0, [forge-cli #1546](https://github.com/Agenticstiger/forge-cli/pull/1546))* When `FLUID_WORKSPACE_ROOT` is set, that file is under the folder it names; a pipeline that is half way through at the upgrade gets a new run id, so set `FLUID_RUN_ID` for it. A call that includes stage 1 starts a new report.

### Output in CI

`--ci-output auto` reads the CI system from the environment. On GitHub Actions each stage is a `::group::`, a failure is an error annotation and the stage table goes to the job summary; every stage runs between `::stop-commands::` markers, so nothing the checkout prints can issue a workflow command. GitLab gets collapsible sections and Azure Pipelines `##[group]` blocks. Anywhere else each stage gets a banner:

```text
── stage 1/11 · bundle ────────────────────────────────────────
$ fluid bundle contract.fluid.yaml --env dev --format tgz --out runtime/bundle.tgz
...
── stage 9/11 · verify ────────────────────────────────────────
$ fluid verify runtime/bundle.tgz --strict --env dev --out runtime/verify-report.json
...
Ship complete: 9 stage(s) passed, 0 skipped
```

### Where it runs

A contract outside the current directory (`fluid ship /tmp/x/contract.fluid.yaml`) runs in its own directory, so `runtime/` and `dist/` land beside it. A contract below the current directory keeps the current directory as the project root.

*(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))* A stage no longer imports modules from that directory. Through 0.36.0 a stage started as `python -m fluid_build.cli` in the contract's directory, so a `yaml.py` or a `fluid_build/` in the checkout ran inside every stage, before the CLI started, with your environment. A stage now starts the CLI as `-m` does, without the checkout on the import path.

### From the four-stage macro

- Apply runs the reviewed `runtime/plan.json` against `runtime/bundle.tgz`, so the plan digest binding holds. `--env` reaches bundle, validate and every other stage that reads the overlay, not only plan and apply.
- `diff`, `generate artifacts`, `validate artifacts`, `policy-apply` and `verify` now run, and `validate` is strict by default. `--no-strict` drops `--strict` from `validate` and `validate-artifacts`.
- `--skip-plan` exits 2, and `--skip-bundle` is ignored.
- The bundle is `runtime/bundle.tgz` and the plan `runtime/plan.json`, not `<contract id>.fluid.bundle.tgz` beside the contract and `plan.json` in the current directory.
- The exit status is ship's own. A script that read the failing stage's code from `$?` reads it from the report.

## The four-stage macro (0.30.1 and earlier)

Through 0.30.1, `fluid ship` chained `validate → bundle → plan → apply` and nothing else. The text below describes that macro. In 0.31.0 and later, `--skip-plan` exits 2 and `--skip-bundle` is ignored; see [From the four-stage macro](#from-the-four-stage-macro).

### Examples of the four-stage macro

These are the four-stage macro's examples (0.30.1 and earlier). The first exits 2 in 0.31.0, where `--skip-plan` is removed; see [The 11-stage runner in 0.31.0](#the-11-stage-runner-in-0-31-0).

```bash
# Local dev: validate + apply only (0.30.1 and earlier)
fluid ship --skip-bundle --skip-plan --yes

# Production-style: validate strictly, then deploy the prod overlay
fluid ship contract.fluid.yaml --strict --env prod --yes

# Render the apply without writing anything
fluid ship contract.fluid.yaml --env dev --dry-run
```

The last command runs all four stages. Each stage line shows the command `ship` ran:

```text
🚢 fluid ship — running 4 stage(s)
...
[ship validate] $ fluid validate /.../contract.fluid.yaml
[ship bundle] $ fluid bundle /.../contract.fluid.yaml --format tgz
[ship plan] $ fluid plan /.../contract.fluid.yaml --env dev
[ship apply] $ fluid apply /.../contract.fluid.yaml --env dev --dry-run
...
🎉 Ship complete — all 4 stage(s) passed
```

### How the four-stage macro behaves

`fluid ship` runs the four core stages in sequence, stopping at the first failure and relaying that stage's exit code:

```text
1. fluid validate <contract>                [--strict if --strict is set]
2. fluid bundle <contract> --format tgz     (skipped if --skip-bundle)
3. fluid plan <contract>                    [--env]  (skipped if --skip-plan)
4. fluid apply <contract>                   [--env] [--yes] [--dry-run]
```

Each stage runs as a separate process (`python -m fluid_build.cli <stage>`), so a stage's own flag handling and errors are unchanged.

Three things `ship` does not do, which differ from the [11-stage pipeline](../walkthrough/11-stage-pipeline.md):

- **`--env` reaches only `plan` and `apply`.** `validate` and `bundle` run against the base contract, so the bundle is not built for the environment you apply.
- **`apply` gets the contract path, not the bundle or `plan.json`.** `ship` therefore has no bundle or plan digest binding between the reviewed plan and the apply. For a chain that binds them, use [`fluid generate ci`](./generate.md#fluid-generate-ci) or run the stages yourself.
- **`--dry-run` does not stop before `apply`.** It passes `--dry-run` to `fluid apply`, which renders what it would do and writes nothing. The run still reports every stage as passed.

### Options of the four-stage macro

| Option | Description |
|---|---|
| `[contract-path]` | Path to the contract. Auto-discovered from the current directory if omitted. |
| `--env <env>` | Environment overlay, passed to `plan` and `apply` only. |
| `--strict` | Pass `--strict` to `fluid validate` (treat warnings as errors). |
| `--yes`, `-y` | Pass `--yes` to `fluid apply` (skip the interactive confirmation). Needed in CI. |
| `--skip-bundle` | Skip the bundle stage. |
| `--skip-plan` | Skip the plan stage. |
| `--dry-run` | Pass `--dry-run` to `fluid apply`. |

### Files the four-stage macro writes

The bundle stage runs `fluid bundle <contract> --format tgz` with no `--out`, so the bundle goes next to the contract as `<contract id>.fluid.bundle.tgz`. The plan stage writes `plan.json` in the current directory. Neither is read by `apply`. Add them to `.gitignore`, or pass `--skip-bundle` and `--skip-plan`.

A `fragments/` directory next to the contract does not change where the bundle goes since 0.26.0 ([forge-cli #763](https://github.com/Agenticstiger/forge-cli/pull/763)). In 0.25.0 and earlier, `fluid bundle` sent a no-`--out` run on a fragment layout to `<contract dir>/contract.bundled.fluid.yaml`, and for `--format tgz` wrote the gzip tarball under that `.yaml` name, which `fluid validate` and `fluid plan` could not read as a contract. If an earlier `fluid ship` left that file beside your contract, delete it.

### When to use the macro vs. the individual stages

| Use `fluid ship` when | Use individual stages when |
|---|---|
| You've already iterated and want a clean push | You're debugging a failing stage |
| For demo and quickstart speed | You need stage-specific flags `ship` doesn't expose (per-stage `--out` paths, `bundle --format`, `plan --html`) |
| | You want to inspect `plan.json` before apply, or bind the apply to the plan |

In 0.30.1 and earlier, for the production-grade 11-stage pipeline (cryptographic plan binding, drift gating, supply-chain signing), use [`fluid generate ci`](./generate.md#fluid-generate-ci) to emit the full pipeline for your CI system instead of `fluid ship`. *(since 0.31.0, [forge-cli #942](https://github.com/Agenticstiger/forge-cli/pull/942))* The pipeline `fluid generate ci` writes calls `fluid ship` for every stage, so the macro and the generated pipeline run the same code: see [What a generated pipeline runs](../advanced/operating-in-ci.md#what-a-generated-pipeline-runs).

### Exit codes of the four-stage macro

`fluid ship` relays the exit code of the **first failing stage**:

| Code | Meaning |
|---|---|
| `0` | All stages passed |
| Non-zero | Exit code of the failing stage (e.g. `1` from `validate` for a schema error) |

With no contract path and no `contract.fluid.yaml` in the current directory, `ship` exits `1` with `contract_required`. Stage logs are written to stdout and stderr unmodified: the macro doesn't buffer or reformat them. Pipe to `tee` or to your CI system's log capture as usual.

## See also

- [`fluid validate`](./validate.md), [`fluid bundle`](./bundle.md), [`fluid plan`](./plan.md), [`fluid apply`](./apply.md): the stages `ship` chains
- [`fluid generate ci`](./generate.md#fluid-generate-ci): production-grade 11-stage pipeline generator
- [11-stage pipeline walkthrough](../walkthrough/11-stage-pipeline.md): when you need more than the four core stages
