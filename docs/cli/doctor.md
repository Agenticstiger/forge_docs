# `fluid doctor`

Check that the CLI and the machine it runs on are ready (and, with [`--contract`](#contract-can-this-operation-run-here), that one contract's operation can run on it): copilot configuration, the memory store, the tools and Python libraries that individual commands shell out to or import, and the `FLUID_*` switches that change CLI behaviour.

## Syntax

```bash
fluid doctor [--scope SCOPE] [--env] [--json] [--features-only] [--strict] [--extended] [--out-dir DIR] [--verbose]
fluid doctor --contract FILE [--operation OP] [--env NAME] [--provider P] [--state-backend SPEC] [--live] [--json] [--strict]
fluid doctor --compare LEFT RIGHT
```

## Examples

Run the built-in checks. With no flags, `fluid doctor` reports copilot readiness, the active memory-store backend and feature availability:

```bash
fluid doctor
```

Check one area, for example the binaries that deploy and sign:

```bash
fluid doctor --scope infra
```

```text
fluid doctor — scope=infra
  ✓ binary:docker: 'docker' on PATH
  ✓ binary:helm: 'helm' on PATH
  ✓ binary:kubectl: 'kubectl' on PATH
  ✓ binary:tofu: 'tofu' on PATH
  ! binary:cosign: 'cosign' not found on PATH
      fix: install 'cosign' (see https://agenticstiger.github.io/forge_docs/cli/doctor.html)
5 checks  errors=0  warnings=1
```

That last `fix:` line points at this page. See [Installing what doctor checks](#installing-what-doctor-checks).

Gate a CI job on every check being clean:

```bash
fluid doctor --scope all --json | jq -e .ok
```

List the runtime switches the CLI recognises and what they are set to:

```bash
fluid doctor --env
```

## Options

| Option | Description |
| --- | --- |
| `--scope {authoring\|pipeline\|ingestion\|infra\|catalog\|all}` | Run one group of checks, or all of them. There is no default scope: without `--scope`, `fluid doctor` runs the checks described under [Without `--scope`](#without-scope). |
| `--env` | List the recognised `FLUID_*` runtime switches with their current value, source and default behaviour. See [`--env`](#env-the-runtime-switches). Alone, it keeps this meaning. *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* With `--contract` it takes a name, the environment overlay, as on `plan` and `apply`. |
| `--contract FILE` | *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* Preflight a contract (or a `.tgz` bundle): can the operation run here? Offline. See [`--contract`](#contract-can-this-operation-run-here). |
| `--operation {validate,generate,plan,apply,ship}` | *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* With `--contract`: the operation to preflight. Default `plan`, the offline plan. |
| `--live` | *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* With `--contract`: add read-only checks of the identity and the state backend, for `apply` and `ship`. *(since 0.46.0, [forge-cli #1238](https://github.com/Agenticstiger/forge-cli/pull/1238))* For an S3-compatible store named in `AWS_ENDPOINT_URL_S3` or `AWS_ENDPOINT_URL`, the state bucket is addressed by path. |
| `--provider P` | *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* With `--contract`: the cloud `apply` provisions, as `apply` takes it. A contract on several clouds needs one for `apply` and `ship`. |
| `--state-backend SPEC` | *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* With `--contract`: the OpenTofu state `apply` uses (`s3://...` or `gcs://...`), as `apply` takes it. Else `FLUID_STATE_BACKEND`. |
| `--compare LEFT RIGHT` | *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* Compare two saved `--contract --json` reports and name the version gaps. |
| `--json` | Machine-readable output. What it contains depends on the other flags; see [`--json`](#json-output). |
| `--features-only` | Run only the feature-availability check and skip the rest of the default run. |
| `--strict` | *(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))* Exit `1` whenever the summary says "Action needed", copilot readiness included. See [`--strict`](#strict). *(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))* With `--contract`, it also exits `1` when a capability is `lossy`. |
| `--extended`, `--comprehensive` | Also run a `scripts/diagnose.sh` that you provide in the current directory. See [`--extended`](#extended). |
| `--out-dir DIR` | Where `--extended` writes its diagnostic files. Default `runtime/diag`. |
| `--verbose`, `-v` | Show detailed output. |

## Without `--scope`

`fluid doctor` with neither `--scope` nor `--env` runs the default checks:

- **Forge copilot readiness**: whether an LLM provider and model are configured, and whether credentials are present. *(since 0.29.0, [forge-cli #850](https://github.com/Agenticstiger/forge-cli/pull/850))* Its Endpoint row says `Provider default` when no endpoint is set and the provider picks its own address; through 0.28.0 it showed a `litellm://<provider>/<model>` label. A ready coding agent's row says `coding-agent://<name>`. With `FLUID_LLM_PROVIDER` set to `claude-code`, `codex`, `cursor` or `kiro`, the copilot is ready when the agent's CLI (`claude`, `codex`, `cursor-agent` or `kiro-cli`) is on `PATH`; the CLI's own sign-in is not checked. Without the CLI, the table says Setup needed and the panel names it: `The 'cursor-agent' CLI for cursor is not on PATH.` Through 0.28.0 these providers read "No API key found". With nothing configured and no terminal, readiness reports the provider a non-interactive forge run picks, or `Not selected` when that pick finds nothing; see [When nothing is configured](../advanced/llm-providers.md#when-nothing-is-configured). *(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* With no provider selected, the Message row that `--verbose` shows gives the same reason as forge's `copilot_no_llm_provider`, for example `No LLM provider is selected: OPENAI_API_KEY, ANTHROPIC_API_KEY are all set, so none of them is chosen. Pick one with --llm-provider or FLUID_LLM_PROVIDER.` Through 0.28.0 the row always read `No LLM provider configured. Run 'fluid ai setup' or set an API key env var.`, and forge fell back to `gemini` where readiness said `Not selected`. A `user:password@` in the endpoint shows as `***:***@`. *(since 0.29.0, [forge-cli #854](https://github.com/Agenticstiger/forge-cli/pull/854))* Readiness now walks the ladder a run walks, so the Provider row names what a run uses: `FLUID_FORGE_AGENT` counts as naming the provider, and a provider that `FLUID_LLM_PROVIDER` names reports its catalog model, not the one `fluid ai setup` saved; see [Which provider a run uses](../advanced/llm-providers.md#which-provider-a-run-uses). *(since 0.29.0, [forge-cli #853](https://github.com/Agenticstiger/forge-cli/pull/853))* The Auth row counts `FLUID_LLM_API_KEY` only when `FLUID_LLM_PROVIDER` or `FLUID_FORGE_AGENT` names the provider.
- **Memory store backend**: *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* The `postgres` and `vector` backends are removed: `FLUID_STORE_BACKEND=postgres` or `vector` logs a warning and uses the file store, and the check reports the file store. In 0.29.0: which backend holds copilot memory (`file`, `sqlite`, `postgres` or `vector`), where it lives, and whether it is readable and writable.
- **Provider readiness**: under `--verbose`, a **Databricks Provider** row reports `Not configured` when no `DATABRICKS_*` workspace variable is set, and otherwise whether the credential resolves under the same rules `fluid apply` uses, whether `DATABRICKS_WAREHOUSE_ID` is set and whether `databricks-sdk` is installed. It never opens a connection and never changes the exit code. See [Databricks](../providers/databricks.md#fluid-doctor-and-the-welcome-scan).
- **Feature availability**: a table of CLI components (the schema manager, the sovereignty and agent-policy validators, the provider action parsers for GCP, AWS and Snowflake, the dbt engine, the copilot, the LiteLLM backend and the agent web tools), each marked available, not available or not installed. `--features-only` prints just this table. *(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* The agent web tools are removed, so the table no longer lists them.

It prints a summary panel followed by the readiness and backend tables; the feature table appears under `--verbose` or when a feature is missing. *(since 0.55.0, [forge-cli #1516](https://github.com/Agenticstiger/forge-cli/pull/1516))* The feature table has an **OpenTofu data** row when forge keeps [OpenTofu data folders](../advanced/environment-variables.md) in the user cache: how many there are, what they take, which of them forge removes by itself and which it keeps. The exit code is `1` when a feature the CLI treats as critical is unavailable, and `0` otherwise. A missing LLM key, a missing Snowflake driver and a missing dbt install do not change it, except that [`--strict`](#strict) also fails a copilot that is not ready.

## `--strict`

*(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))*

The summary panel says **Action needed** when a feature check fails or the copilot is not ready (its readiness table says "Setup needed"). Through 0.26.0 only the first case changed the exit code. A copilot that was not ready printed "Action needed" and the run still exited `0`, so a CI gate on `fluid doctor` could never fail for it.

With `--strict`, `fluid doctor` exits `1` whenever the summary says "Action needed", in the text report and with `--json`. The default exit code does not change.

```bash
fluid doctor --strict
```

`--json` carries the reason. Next to `store_backend` the payload now has `copilot_ready` and `action_needed`, so a CI job can tell a failed feature check from a copilot that is not set up:

```bash
fluid doctor --json | jq '{copilot_ready, action_needed}'
```

```json
{
  "copilot_ready": false,
  "action_needed": true
}
```

`--strict` belongs to the default run. `--features-only` prints no summary, and `--scope` and `--env` run their own checks, so all three ignore it.

## `--scope`: what each scope checks

Each scope is a fixed list of checks. A check reports `ok`, `warn` or `error`.

| Scope | Checks | Severity when it fails |
| --- | --- | --- |
| `authoring` | `schema:latest_version`: the newest stable schema bundled with the CLI is at least 0.7.3. | error |
| `pipeline` | `dispatcher:acquisition_engines`: the acquisition-engine dispatcher registers the expected six engines. Then one importability check for each runner module: `duckdb`, `dlt`, `meltano`, `airbyte`, `kafka_connect` and `debezium`. | error for the dispatcher, warn for a runner module |
| `ingestion` | Python libraries importable: `duckdb`, `dlt`, `httpx`, `snowflake.connector`. | warn |
| `infra` | Binaries on `PATH`: `docker`, `helm`, `kubectl`, `tofu`, `cosign`. | warn |
| `catalog` | The `datahub`, `openmetadata` and `datamesh_manager` registrar modules import. | warn |
| `all` | The checks of the five scopes above, in that order. | |

Two things the scopes do not do. They do not check credentials, network reachability or LLM readiness; for credentials use [`fluid auth status`](./auth.md). And a check that only looks at `PATH` or at `import` cannot tell you the tool works, only that it is present.

### Exit codes and severity

Missing tools and libraries are **warnings**, not errors. `fluid doctor --scope ingestion` on a machine without `duckdb` prints three `!` lines and exits `0`. The exit code is `1` only when a check reports an `error`, which in the scopes above means a broken engine dispatcher or a bundled schema older than 0.7.3.

To fail a job on a missing tool, read the structured output instead of the exit code:

```bash
fluid doctor --scope infra --json | jq -e .ok
```

`ok` is `true` only when every check is `ok`, so a single warning makes it `false` and `jq -e` exits `1`.

## `--json` output

The shape depends on which surface you asked for:

| Invocation | JSON |
| --- | --- |
| `fluid doctor --scope <s> --json` | `{"scope", "ok", "results": [...]}`, one result per check. |
| `fluid doctor --env --json` | `{"env": [...], "telemetry": {...}}`. *(since 0.31.0, [forge-cli #888](https://github.com/Agenticstiger/forge-cli/pull/888))* `{"env": [...]}`, with no `telemetry` key. |
| `fluid doctor --json` (no `--scope`, no `--env`) | The memory-store section, `{"store_backend": {...}}`. *(since 0.27.0, [forge-cli #786](https://github.com/Agenticstiger/forge-cli/pull/786))* It also carries `copilot_ready` and `action_needed`; see [`--strict`](#strict). *(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* It also carries `secrets`; see [Secrets](#secrets). Per-check results need `--scope`. |

A scoped result looks like this:

```bash
fluid doctor --scope authoring --json
```

```json
{
  "scope": "authoring",
  "ok": true,
  "results": [
    {
      "name": "schema:latest_version",
      "severity": "ok",
      "detail": "bundled latest version is 0.7.6",
      "fix": null,
      "doc": "https://agenticstiger.github.io/forge_docs/cli/doctor.html"
    }
  ]
}
```

`fix` carries the remedy for a failed check and is `null` for a passing one. `doc` points at this page.

## `--env`: the runtime switches

`fluid doctor --env` prints a table of the `FLUID_*` variables (and a few others, such as `DBT_EXECUTABLE` and `DO_NOT_TRACK`) that change how the CLI behaves. Each row shows the variable, its current value, a `Source` (`env` when you set it, `default` when you did not), the default behaviour and a one-line description. The last line of the output states whether anonymous telemetry is on; it is off unless you opt in. *(since 0.31.0, [forge-cli #888](https://github.com/Agenticstiger/forge-cli/pull/888))* `DO_NOT_TRACK` and `FLUID_TELEMETRY` are no longer listed, and the telemetry line is gone.

With `--json`, each row is an object:

```bash
fluid doctor --env --json | jq '.env[] | select(.name == "FLUID_FEDERATION_TIMEOUT_SECONDS")'
```

```json
{
  "name": "FLUID_FEDERATION_TIMEOUT_SECONDS",
  "value": "(unset)",
  "source": "default",
  "default": "30s default",
  "description": "Per-git-operation cap when `fluid apply` fetches a federated upstream digest; raise it for a genuinely large upstream repo"
}
```

This lists the switches `fluid doctor` knows about. *(since 0.33.0, [forge-cli #975](https://github.com/Agenticstiger/forge-cli/pull/975))* It lists the four settings of a Spark build with `runtime: local` (`FLUID_SPARK_SUBMIT_EXECUTABLE`, `FLUID_SPARK_SUBMIT_PROPERTIES_FILE`, `FLUID_SPARK_LOCAL_ROOT` and `FLUID_SPARK_LOCAL_NAMESPACE_ALLOWLIST`): see [Operator settings for a local run](../advanced/spark-iceberg-aws.md#operator-settings-for-a-local-run). It is a convenient first look, not a substitute for the full table in [Environment variables](../advanced/environment-variables.md).

*(since 0.56.0, [forge-cli #1552](https://github.com/Agenticstiger/forge-cli/pull/1552))* `fluid doctor` waits for `dbt --version` as long as a dbt build does: 60 seconds, or `FLUID_DBT_PROBE_SECONDS`. Earlier releases waited 10 seconds.

## `--contract`: can this operation run here?

*(since 0.33.0, [forge-cli #992](https://github.com/Agenticstiger/forge-cli/pull/992))*

`fluid doctor --contract` answers one question before CI starts: can this operation run on this machine, for this contract? It reads the contract (or a bundle), resolves what the operation needs, and checks the machine against it. It is offline unless you pass `--live`: it fetches no schema, provider or tool, and installs nothing.

```bash
fluid doctor --contract contract.fluid.yaml --operation apply --env prod
```

The report names the schema revision the contract resolves to (with the sha256 of the bundled file), the Forge build, each extra against the pins this build declares, the plugins installed through entry points, `tofu`, `dbt` and `spark-submit`, the dbt adapters and the OpenTofu provider pins. Each capability the operation relies on is in one of four classes:

| Class | Meaning |
| --- | --- |
| `exact` | The operation does what the contract declares |
| `lossy` | It runs, and writes something other than what the contract declares, such as a `geometry` column written as `GEOGRAPHY` |
| `unsupported` | It would be refused, such as a bare `array` column on BigQuery, or an extra that is not installed |
| `requires-live-proof` | An offline check cannot tell, such as the cloud identity or the provider download |

```text
fluid doctor --contract: validate (offline)
  forge 0.32.0 · python 3.12.13 · darwin-arm64
  schema 0.7.7 (bundled, preview)
  needs: no cloud, credential or external tool
✗ unsupported (1)
  [column-type] bigquery exposes[orders].tags: declared 'array', which BigQuery
holds only with its element or field types, and none is declared (fields,
element, or key and value need contract 0.7.7 or later)
      fix: Declare the type's fields, element, or key and value (contract 0.7.7
or later), or declare json or string.
! lossy (1)
  [column-type] bigquery exposes[orders].area: declared 'geometry', which is
planar, and BigQuery has only the spherical GEOGRAPHY; written as 'GEOGRAPHY'
      fix: Declare geography if the coordinates are on the sphere.
not-ready: exact 1 · lossy 1 · unsupported 1 · requires live proof 0
```

The report lists the `lossy` and `unsupported` findings, and counts the `exact` ones: here, the third column of the contract is `exact`. Column types come from the type tables of the emitters, and every other finding from the rules and installed validators that [`fluid validate`](./validate.md) runs, so a column that `fluid generate iac` refuses is `unsupported` here first.

*(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* For a bundle that carries a compute policy, the classes are judged by the bundle's copy, never by the file on disk: see [Bundles and saved plans](./compute.md#bundles-and-saved-plans).

**The operation.** `--operation` is `validate`, `generate`, `plan` (the default, the offline plan), `apply` or `ship`. `validate`, `generate` and the offline `plan` need no cloud, credential or tool, so a catalog-only contract on AWS lists no AWS identity. `apply` and `ship` also list the extras for the cloud, `tofu`, `dbt` and its adapter or `spark-submit` where the contract builds with them, the provider pins, the cloud's identity and the state backend. The identity, the provider pins and a remote state backend (`s3://` or `gcs://`) are `requires-live-proof`. The default local state is `lossy`, because `apply` then keeps its OpenTofu state on this machine, where another runner cannot see it, so `--strict` exits `1`. A state spec that cannot be read is `unsupported`. They resolve the cloud and the state backend as `apply` does, so a contract on several clouds needs `--provider`, and `--state-backend` (else `FLUID_STATE_BACKEND`) names the state. `--env NAME` applies an environment overlay, as `plan` and `apply` do. *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* When the contract has other environments and none of that name (`dev` and the platform the base binds to excepted), the report lists the missing overlay.

**Verdict and exit codes.** The summary line ends in a verdict. `not-ready` means a capability is `unsupported`, and exits `1`. `ready` exits `0`, with its `lossy` findings listed. `needs-live-proof` means nothing is `unsupported` and something still needs `--live` to prove, and exits `0`. `--strict` also exits `1` on `lossy`.

**`--live`.** For `apply` and `ship`, `--live` adds read-only checks, one attempt each: the identity (AWS `GetCallerIdentity`, a GCP token refresh, a Databricks `current_user.me()`, see [The Databricks identity](#the-databricks-identity), and *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* a Snowflake `SELECT CURRENT_USER(), CURRENT_ROLE()`, whose connector retries a refused sign-in until its 10 second cap, see [The Snowflake identity](#the-snowflake-identity)) and whether the state bucket is reachable. It prints no identity. A check that passes makes its capability `exact`, and one that fails makes it `unsupported`, so the run exits `1`. For `validate`, `generate` and `plan` it says that no live check applies. Without `--live` the preflight makes no network call. A failed check names the cloud's status code and never its message, because the message can name the identity or the bucket. A check it cannot run, because the SDK is not installed, is listed as skipped, for example `live gcp-identity: skipped (google is not installed)`.

##### The Databricks identity

*(since 0.44.0, [forge-cli #1167](https://github.com/Agenticstiger/forge-cli/pull/1167))* With `--live`, a contract on Databricks gets a `databricks-identity` check. It asks the workspace who the credential is (`current_user.me()`, the SCIM `Me` read, which changes nothing), with the credential `fluid apply` would use, resolved by the same [credential rules](../providers/databricks.md#credentials). `fluid doctor` reads no project `.env`, so the host comes from your environment. Without `--live` the identity stays `requires-live-proof`:

```text
  [identity] databricks databricks identity: apply calls databricks as the identity its provider resolves; set here: DATABRICKS_HOST, DATABRICKS_TOKEN. An offline preflight cannot prove it
      fix: Run fluid doctor --contract ... --live for a read-only check.
```

- **The workspace answers.** The identity capability becomes `exact`, and the live rows say `live databricks-identity: ok (current_user.me answered)`. In the `--json` report the capability's `detail` is `live: current_user.me answered`.
- **It fails.** The capability becomes `unsupported`, and the run exits `1`. The row names the failure by its refusal kind, when the credential is refused before any request (`databricks-host-unset`, `databricks-host-userinfo`; see [Credentials](../providers/databricks.md#credentials)), or by the API's error code, when the workspace answers with an error:

  ```text
  live databricks-identity: failed (UnsupportedBindingError databricks-host-unset)
  live databricks-identity: failed (PermissionDenied PERMISSION_DENIED)
  ```

  The row never shows the identity or the API's message. It repeats a code only when it has the shape of one, since the workspace sends the text. *(since 0.45.0, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* A refusal kind is lower-case letters and digits joined by `-`, such as `databricks-host-unset`. An API error code is upper-case letters, digits and `_`, starting with a letter, up to 64 characters, such as `PERMISSION_DENIED`. Anything else leaves the exception class alone: `live databricks-identity: failed (PermissionDenied)`. Through 0.44.0 any word that started with a letter and held letters, digits, `_` or `-` was repeated, so a lower-case or mixed-case code in the workspace's answer was shown.
- **A credential problem comes first.** A refused credential is reported as that, whether or not `databricks-sdk` is installed. Without the `[databricks]` extra (`pip install 'data-product-forge[databricks]'`), a credential that is fine leaves the check skipped: `live databricks-identity: skipped (databricks is not installed)`.
- **Timeout.** Each HTTP attempt has a 10 second connect and read timeout, and no retry starts after 10 seconds, so a runner with no route out fails instead of waiting. The SDK makes more than one request (a probe of the host's metadata, then the `Me` read), each with its own limit, so a host that never answers took about 26 seconds to fail in a test. That is not a cap on the whole call: a server can send its answer slowly or ask for a long `Retry-After`, and the SDK sends its OAuth token requests without a timeout.
- **What the SDK writes.** `databricks-sdk` writes its own log lines to standard error, and forge's report does not carry them. At the default level it prints a line about its host-metadata probe when the probe fails. Through 0.44.0 that line was `Failed to automatically resolve config from host metadata: ... Falling back to explicit user provided configuration.`, and held the host and any text the server sent back. *(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* The line keeps its first part and drops the reason: `Failed to automatically resolve config from host metadata; using the explicit configuration.` The SDK's other warnings have each character that is not printable replaced by `?`. At its debug level (`FLUID_LOG_LEVEL=DEBUG`) it also prints the `Me` response, which names the identity.

##### The Snowflake identity

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* With `--live`, a contract on Snowflake gets a `snowflake-identity` check. It signs in with the credential that the provider's resolver finds in your environment, in the project's `.env` files and in the credential stores ([Credential resolver](../advanced/credential-resolver.md)), and asks Snowflake `SELECT CURRENT_USER(), CURRENT_ROLE()`, which changes nothing. The sign-in sets no warehouse, database or schema, so no warehouse runs. A project `.env` counts as a source, under the rules in [What a project's `.env` may set](../advanced/project-dotenv-trust.md): its account is used only beside a credential from the same file. Unlike `fluid verify`, the check reads no account or role that only the contract names, and it does not load `FLUID_SECRETS_FILE`: set what it needs in your environment. Without `--live` the identity stays `requires-live-proof`:

```text
  [identity] snowflake snowflake identity: apply calls snowflake as the identity its provider resolves. An offline preflight cannot prove it
      fix: Run fluid doctor --contract ... --live for a read-only check.
```

With some of the provider's credential variables set, such as `SNOWFLAKE_USER` or `SNOWFLAKE_PASSWORD`, the first sentence names them after `; set here:`, never their values.

- **Snowflake answers.** The identity capability becomes `exact`, and the live row says `live snowflake-identity: ok (CURRENT_USER answered)`. In the `--json` report the capability's `detail` is `live: CURRENT_USER answered`. The row shows neither the user nor the role.
- **It fails.** The capability becomes `unsupported`, and the run exits `1`. With no `SNOWFLAKE_ACCOUNT` anywhere:

  ```text
  ...
  fluid doctor --contract: apply (live)
  ...
  ✗ unsupported (1)
    [identity] snowflake snowflake identity: live check failed (SnowflakeSignInRefused snowflake-account-unset)
        fix: Check what this runner resolves: its credentials, or the bucket.
  ...
    live snowflake-identity: failed (SnowflakeSignInRefused snowflake-account-unset)
  not-ready: exact 2 · lossy 1 · unsupported 1 · requires live proof 1
  ```

  The row names the failure by a refusal kind, when forge refuses to sign in before any request, or by the connector's error number, when Snowflake or the network answers with an error. It never shows the account, the user or the server's message.

  | Row ends in | Meaning |
  | --- | --- |
  | `snowflake-account-unset` | No account is set. |
  | `snowflake-user-unset` | An account is set and no user. A [workload identity](../providers/snowflake.md#workload-identity-federation) needs no user. |
  | `snowflake-credential-unset` | Account and user are set, and there is no password, key file, OAuth token or authenticator, in a run with no terminal, such as a CI job. At a terminal, the same environment would sign in through the browser, which the check does not start. |
  | `snowflake-private-key-unreadable` | The key file `SNOWFLAKE_PRIVATE_KEY_PATH` names is missing, its passphrase is wrong, or it holds no private key. |
  | `snowflake-sign-in-refused` | forge refuses to build the sign-in for another reason, such as a `SNOWFLAKE_ACCOUNT` value that is not a Snowflake account identifier. |
  | `DatabaseError 390189` | The role you set is not one of the user's roles. |
  | `DatabaseError 250001` | The connector could not reach Snowflake. |

  forge reads and decrypts a key file before it connects, so a bad key reads `snowflake-private-key-unreadable` and not a connector error.
- **A browser sign-in is not started.** With `SNOWFLAKE_AUTHENTICATOR=externalbrowser` or `oauth_authorization_code` and no key file or OAuth token (each outranks an authenticator), or with no credential at all at a terminal, the check is skipped, and the identity stays `requires-live-proof`: `live snowflake-identity: skipped (the credential is a browser sign-in, which a read-only check does not start)`.
- **The connector must be installed.** Without the `[snowflake]` extra (`pip install 'data-product-forge[snowflake]'`) the check is skipped: `live snowflake-identity: skipped (snowflake is not installed)`.
- **Timeout.** The sign-in and each request are capped at 10 seconds, so a runner with no route out fails with `250001` and does not wait for the connector's own defaults.
- **The connector's platform probe is off.** On sign-in, the connector (snowflake-connector-python 5) probes the cloud the machine runs on for its telemetry: instance metadata endpoints, and an AWS `GetCallerIdentity` with this machine's credentials. While this check signs in, forge sets `SNOWFLAKE_DISABLE_PLATFORM_DETECTION=true`, unless you have set the variable yourself, so the check talks to Snowflake and to nothing else.

Confluent contracts have no live identity check yet, and Snowflake had none through 0.50.1: such a row says `no read-only identity check for this cloud yet`.

**`--json`.** `--json` writes the report as one document in the format `fluid-preflight/1`, with the keys `version`, `operation`, `mode`, `forge`, `schema_revision`, `contract`, `env`, `needs`, `extras`, `plugins`, `tools`, `adapters`, `state_backend`, `capabilities`, `validation` and `summary`, and `live_checks` with `--live`. Each capability has an `area`, a `class`, a `subject`, a `target`, a `detail` and a `fix`. A report holds no environment value, so no path, account, bucket or variable value, and it goes through both redaction layers.

**`--compare`.** Run the preflight in two places, save each `--json` report, and compare them:

```bash
fluid doctor --contract contract.fluid.yaml --json > laptop.json
fluid doctor --contract contract.fluid.yaml --json > ci.json
fluid doctor --compare laptop.json ci.json
```

```text
2 difference(s) (left vs right):
  [forge] version: 0.32.0 vs 0.31.0
      Pin one Forge version.
  [tool] tofu: 1.13.1 vs 1.11.0
      Install the same tofu version on both (this build needs >=1.12).
```

It exits `1` when the reports differ in anything it compares: a version, the operation, the environment, the contract or a capability class. With `--json` it writes the differences as a document in the format `fluid-preflight-compare/1`.

Errors:

| Event | Exit | Raised when |
| --- | --- | --- |
| `doctor_preflight_failed` | `2` | `--operation`, `--live`, `--provider`, `--state-backend` or `--env NAME` is given without `--contract` (`--live needs --contract`), `--contract` or `--compare` is given with `--scope`, `--extended`, `--features-only` or each other (`--contract runs on its own; drop --scope`), `--env` has no overlay name with `--contract`, or a `--compare` file is not a `fluid-preflight/1` report |
| `doctor_preflight_failed` | `1` | The contract is malformed or cannot be read (`cannot load the contract`) |
| `contract_file_not_found` | `1` | The `--contract` file does not exist |
| `file_not_found` | `1` | A `--compare` report does not exist |

Run it offline, as a gate, before a pipeline starts, and run it with `--live` on the runner that will apply to learn whether it can reach the cloud and the state.

## `--extended`

`fluid doctor --extended` runs `bash scripts/diagnose.sh`, resolved relative to the **current directory**, with `FLUID_DIAG_OUT_DIR` set to `--out-dir`. As of 0.18.1 the `data-product-forge` package and the forge-cli repository do not include that script, so `--extended` works only in a directory where you have put one. Anywhere else the command prints the default report and then fails:

```text
CLI command error
❌ Extended diagnostics are not installed in this checkout.  [ERR_DOCTOR_EXTENDED_UNAVAILABLE]
  script: /path/to/project/scripts/diagnose.sh
  readme: /path/to/project/scripts/README.md
  hint: Run `fluid doctor` for built-in checks only.
```

The exit code is `1`. Leave `--extended` out unless your project provides its own `scripts/diagnose.sh`.

## The 0.28.0 install change

*(from 0.27.0)* `fluid doctor` prints one line once per run. On 0.27.0 it reads:

```text
AI/MCP move to extras in 0.28.0: pip install 'data-product-forge[standard]'
```

*(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* On 0.28.0 the notice reads `AI and MCP are extras since 0.28.0: pip install 'data-product-forge[standard]'` and prints only when litellm or mcp is not installed (0.27.0 printed it every run), and a configured provider is no longer reported as ready when litellm is missing: the Next steps panel says `<provider> needs litellm, which is not installed` and prints `pip install 'data-product-forge[litellm]'`.

It also reports three optional packages in the AI checks: the LiteLLM backend, the MCP SDK and the OpenLineage client. Each shows its version when installed, or `Not installed (optional)` with the `pip install 'data-product-forge[<extra>]'` line. None of them is imported: doctor reads the version from the package metadata, so it makes no network call for litellm's cost map.

## Installing what doctor checks

The `fix:` line for a missing binary, and the `doc` field in `--json` output, point at this page. A warning matters only when you use the command that needs the tool.

| Check | Needed by | Install |
| --- | --- | --- |
| `tofu` | `fluid apply` against `aws`, `gcp`, `snowflake` and `confluent` bindings, which compile the contract to OpenTofu and run `tofu`. | Run `fluid apply --ensure-opentofu`: if `tofu` is missing, the CLI downloads a pinned, SHA-256-verified build before the apply. Or install it from [opentofu.org](https://opentofu.org/docs/intro/install/). Pin a version with `FLUID_OPENTOFU_VERSION`. |
| `cosign` | `fluid bundle --sign` and [`fluid verify-signature`](./verify-signature.md). | `brew install cosign`, or see the [cosign installation guide](https://docs.sigstore.dev/cosign/installation/). |
| `docker` | Managed-mode acquisition engines that provision infrastructure with Docker Compose. See [Source-aligned acquisition](../advanced/source-aligned-acquisition.md). | [Docker's install guide](https://docs.docker.com/get-docker/). |
| `helm`, `kubectl` | Managed-mode acquisition engines that provision infrastructure with Helm on Kubernetes. | [Helm install guide](https://helm.sh/docs/intro/install/) and [Kubernetes tools](https://kubernetes.io/docs/tasks/tools/). |
| `duckdb` | The `local` provider and DuckDB acquisition builds. | `pip install "data-product-forge[local]"`, which installs `duckdb` at the version the CLI requires for its contract-SQL sandbox. See [DuckDB sandbox](../advanced/duckdb-sandbox.md). |
| `dlt` | `dlt` acquisition builds. | `pip install dlt`. As of 0.18.1 `data-product-forge` has no `dlt` extra. |
| `litellm`, `mcp`, `openlineage` | *(from 0.27.0)* AI forge, `fluid mcp serve` and lineage emission. | Part of a base install through 0.27.0; since 0.28.0 install them with `pip install "data-product-forge[standard]"`, or `[ai]`, `[mcp]` or `[lineage]` for one. *(since 0.28.0, [forge-cli #837](https://github.com/Agenticstiger/forge-cli/pull/837))* |
| `httpx` | A core dependency of the CLI. | Installed with `data-product-forge`; a failure here points to a broken Python environment. |
| `snowflake.connector` | The `snowflake` provider. | `pip install "data-product-forge[snowflake]"`. The `fix:` line for this check reads `pip install snowflake`, which is not the package that provides the connector; use the extra. |

The `pipeline` and `catalog` scopes check modules that ship inside `data-product-forge`. If one fails to import, reinstall the package rather than installing a separate library:

```bash
pip install --force-reinstall data-product-forge
```

## Secrets

*(since 0.31.0, [forge-cli #893](https://github.com/Agenticstiger/forge-cli/pull/893))* `fluid doctor` prints a Secrets table. It shows the schemes that may resolve, the stages that may fetch a value, the locator prefixes, the number of destination allowlist entries and, when they are set, the run-secrets file with its reference count, the credential store, and the Vault or OpenBao address with its auth method and status. A last row says whether `boto3` is installed for `aws-sm://`.

`fluid doctor --json` carries the same facts under `secrets`: `schemes_enabled`, `prefixes`, `stages_that_resolve`, `stages_that_never_resolve`, `destination_entries`, `run_secrets_file`, `credential_store`, `vault` (address, auth method, reachability, token TTL), `aws_sm` and `packs`. The report never prints a value, never unwraps a wrapped token and never makes a JWT login. [`fluid secrets`](./secrets.md#fluid-doctor) explains each setting.

The auth method says where the store token comes from. It is the first of `wrapped-token`, `jwt`, `token:BAO_TOKEN`, `token:VAULT_TOKEN` and `token-helper-file` (the `~/.vault-token` file) that applies, in the order [Which token is used](./secrets.md#which-token-is-used) lists them, or `none`. *(since 0.37.0, [forge-cli #1042](https://github.com/Agenticstiger/forge-cli/pull/1042))* In a process that `fluid ship` handed its token to, it is `ship-token`, which comes before all of them.

## Notes

- *(since 0.31.0, [forge-cli #905](https://github.com/Agenticstiger/forge-cli/pull/905))* With `SNOWFLAKE_AUTHENTICATOR=WORKLOAD_IDENTITY`, the Snowflake check does not ask for `SNOWFLAKE_USER`. See [Workload identity federation](../providers/snowflake.md#workload-identity-federation).
- Use [`fluid describe --self`](./describe.md) to read what the CLI ships. `describe` reports what is installed; `doctor` reports whether the tools around it are present.
- For the first response to a failed run, the sequence in [Production troubleshooting](../advanced/production-troubleshooting.md) starts with `fluid doctor`.
