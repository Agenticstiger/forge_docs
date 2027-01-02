# `fluid validate`

Check a contract against the FLUID schema and the provider-, governance- and policy-aware rules the CLI runs before anything is planned or applied. It validates local files, so it is the cheapest place to find a problem before `fluid plan` or `fluid apply` runs.

## Syntax

```bash
fluid validate [CONTRACT] [options]
fluid validate --fragment KIND FILE [options]
```

`CONTRACT` is a contract file (`contract.fluid.yaml` or `.json`) or a `.tgz` bundle built by [`fluid bundle`](./bundle.md). It is optional: [without it](#validating-without-a-contract-path), the command looks for a workspace or for a `contract.fluid.yaml` in the current directory.

## Examples

Validate one contract:

```bash
fluid validate contract.fluid.yaml
```

```text
✅ Valid FLUID contract (schema v0.7.5)
Validation completed in 0.017s
```

A contract that breaks a rule prints each finding and exits `1`:

```text
❌ Invalid FLUID contract (2 error(s)) (schema v0.7.6)
Validation completed in 0.001s

Validation Errors:
==================
 1. exposes[customers] accessPolicy: principal 'group:analysts@northwind.example' resolves to 'group:analysts@northwind.example', a placeholder: ...
 2. exposes[exports] is a GCP gcs_bucket binding and declares lifecycle.expire, which the GCP emitter applies only to BigQuery tables. It would not be enforced. Move the policy to a BigQuery table expose, or remove it from this one.
```

*([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* A finding prints its square brackets, so each one names its expose: `exposes[customers]`. forge-cli 0.19.0 and earlier read bracketed text as console markup and dropped it, so the same findings print as `exposes accessPolicy: ...` and `exposes is a GCP gcs_bucket binding ...`, and a [bundle finding](#validating-a-bundle-tgz) loses its `[error]` or `[warning]` severity. `--format json` was not affected. Since the fix, a finding is printed on one line and the terminal wraps it.

More invocations:

```bash
fluid validate contract.fluid.yaml --env prod             # validate the prod overlay applied to the base
fluid validate contract.fluid.yaml --strict               # warnings become errors
fluid validate contract.fluid.yaml --spec-only            # only the rules of FLUID
fluid validate contract.fluid.yaml --schema-version 0.7.2 # validate against a specific schema
fluid validate contract.fluid.yaml --format json          # machine-readable result
fluid validate runtime/bundle.tgz                         # validate a bundle
fluid validate --fragment expose fragments/exposes/orders.yaml  # one fragment on its own
```

For a single contract, `--format json` prints `valid`, `schema_version`, `errors`, `warnings` and `validation_time`, and `notes` when the run has one (see [Validation notes](#validation-notes)). *(since 0.58.0)* For a contract of FLUID 0.8.0 it also prints `consistency` and `advice`, each only when it has an entry (see [Three results for FLUID 0.8.0](#three-results-for-fluid-0-8-0)). A [fragment run](#validating-one-fragment) adds a `fragment` field after `valid`, naming the kind (`"fragment": "expose"`); the JSON of a whole-contract run has no such field. For a `.tgz` bundle it prints the same report `--report` writes (`bundleDigest`, `input`, `strict`, `status`, `summary`, `issues`).

*(since 0.30.1, [forge-cli #876](https://github.com/Agenticstiger/forge-cli/pull/876))* A run with a note, a finding that does not fail the run even under `--strict`, also prints `notes`, after `warnings`. *(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))* A contract run with any finding also prints `issues`, before `validation_time`: each finding again, with a stable `ERR_*` code, a JSON pointer, a fix and an example. [Finding codes and `issues`](#finding-codes-and-issues) explains each code, and is where the `docs_url` of most of them leads.

## Only the rules of FLUID

*(since 0.57.0)* `fluid validate --spec-only` checks the contract against the schema of the version it names, and against nothing else: no forge-cli rule about platforms or governance, no lint, no installed plugin, no dbt project beside the contract, no environment variable that a platform check reads, and no network. It exits `0` or `1`, and `--strict` changes nothing.

```text
✅ Valid FLUID contract, only the rules of FLUID checked (schema v0.7.6)
```

Use it to ask whether a contract is right by FLUID. To build or apply a contract, run `fluid validate` without it, which still refuses what a platform cannot do. A `.tgz` bundle is refused with `ERR_VALIDATE_SPEC_ONLY_SCOPE`.

## Three results for FLUID 0.8.0

*(since 0.58.0)* For a contract of the [0.8.0 preview](../try-fluid-0.8.0.md), `fluid validate` tells what is wrong with the contract apart from what Forge cannot do with it. A contract of 0.7 is judged as before.

| Result | What it is | Exit code |
| --- | --- | --- |
| **Not valid** | The schema's result, as before. A part that 0.8.0 does not have is one. | `1` |
| **Not consistent** | What the schema cannot state: two outputs or two builds with one id, a build that names an output the contract does not have, a `requiredExtensions` entry that nothing uses, and an extension that stands in for a missing contract or `sql` without being required. | `1` |
| **Advice** | The contract is valid. It may not say what you meant: a name that is not in the register, or a password written in `connection.password`. | Unchanged, also with `--strict` |
| **Valid, but not for Forge** | FLUID accepts the contract and only Forge refuses it: a name it does not know, a `requiredExtensions` entry for an extension it does not read, a column type or a location field that it cannot use. `--spec-only` passes it. | `1` |

```text
❌ Not consistent FLUID contract (1 error(s)) (schema v0.8.0-preview.1)

Not Consistent:
===============
 1. builds[0].outputs[0]: not consistent: a build or one of its transformations names an output that the contract does not have ('order')
```

```text
❌ This data-product-forge cannot run the contract (1 error(s)). It is valid FLUID 0.8.0-preview.1.

Validation Errors:
==================
 1. exposes[0].binding.platform says 'palantir-foundry', a name this data-product-forge does not know. It knows athena, aws, azure, bigquery, confluent, databricks, duckdb, gcp, gcs, glue, google, kafka, kubernetes, local, other, pgvector, postgres, redshift, s3, snowflake.
```

```text
✅ Valid FLUID contract (schema v0.8.0-preview.1)

Advice:
=======
 1. This name is not in the register. It is valid, but a tool may not know it. Check the spelling, or register the name. Did you mean 'GDPR'? (at sovereignty.regulatoryFramework[0])
```

With `--format json` the entries are in `consistency` and in `advice`. `--spec-only` checks validity and consistency and prints the advice. A written password is also printed once, as a warning, by `plan`, `apply`, `generate`, `publish` and the other commands that act: name the secret with `secretRef`.

`fluid plan`, `fluid apply` and `fluid generate iac` refuse a contract that is not consistent. A field of `binding.location` that nothing reads for its platform and format, such as `branch` on an AWS table, is an error too: remove it.

A column `type` has to read as one data type. `int, extra int` is refused before anything is written, nested columns included. On a local file the type also has to be one that DuckDB has: `bananas` is refused, as the clouds refuse a type their tables cannot hold. `--spec-only` accepts both.

## What the machine lacks

*(since 0.59.0)* A contract is not wrong because this machine lacks something. These are warnings,
with codes of their own in `--format json`:

| Code | Found |
| --- | --- |
| `ERR_CONTRACT_DATABRICKS_ENVIRONMENT` | `DATABRICKS_WAREHOUSE_ID` is not set, or a run-as account is not in `FLUID_DATABRICKS_RUN_AS_ALLOWLIST` |
| `ERR_CONTRACT_DBT_PROJECT_NOT_CHECKED` | The folder that a dbt build's `repository` names is not there |

```text
 1. DATABRICKS_WAREHOUSE_ID is not set. Every Unity Catalog table statement runs on a SQL warehouse, and the warehouse comes from the environment, never the contract. Set DATABRICKS_WAREHOUSE_ID to the id of a SQL warehouse in the workspace DATABRICKS_HOST names (SQL Warehouses > the warehouse > Connection details). Not checked here: what the environment of the apply holds. `fluid plan` and `fluid apply` need it.
 2. builds[0] (orders_summary_dbt) repository './dbt_project' holds no dbt_project.yml: there is no such folder (looked from /home/dana/garden). Point repository at the dbt project directory, relative to the contract. Not checked here: the dbt project, which is not beside the contract. `fluid plan` and `fluid apply` need it.
```

`fluid validate --strict` fails on them. `fluid plan`, `fluid apply` and `fluid generate iac` refuse
them, as before. A folder that is there without a `dbt_project.yml`, and a path that leaves the
workspace, stay errors. [`--spec-only`](#only-the-rules-of-fluid) asks nothing of the machine.

## Names are taken as written

*(since 0.58.0)* FLUID 0.8.0 takes any name for a platform, format, engine, orchestrator, language or catalog, exactly as it is written. Forge falls back to no default for one it does not know: `GCP` is not `gcp`, and `kafka` is not `kafka_topic`. The message names the place, the names Forge knows there and the likely one:

```text
 1. exposes[0].binding.platform says 'Local', a name this data-product-forge does not know (did you mean 'local'?). It knows athena, aws, azure, bigquery, confluent, databricks, duckdb, gcp, gcs, glue, google, kafka, kubernetes, local, other, pgvector, postgres, redshift, s3, snowflake.
```

Every command that acts on the contract stops. `validate --spec-only`, the standard exports and `fluid docs` go on. A place that names nothing keeps its default.

## A task that asks for an approval

*(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* `validate` notes a task with `accessControl.approvalRequired: true`, because nothing forge-cli writes or starts waits for an approval: see [A task that asks for an approval](../advanced/airflow.md#a-task-that-asks-for-an-approval).

## Builds and rules Forge does not run

*(since 0.58.0)* A build of a 0.8.0 contract that names nothing to run is valid, since it may describe what another tool runs. `validate` adds a note, and `--strict` passes:

```text
Validation Notes:
=================
 1. builds[0] (pattern hybrid-reference, engine 'python') names nothing to run, so forge-cli runs nothing for it. If it should, write properties.sql, or name your script in properties.model.
```

`fluid plan` and `fluid generate schedule` say the same. Forge runs no script that the contract does not name, an `ingest.py` beside it included. `fluid apply --mode amend-and-build` exits `1` when nothing was run for such a build, and `--allow-skipped-builds` makes it exit `0`. A build that its own tool runs, such as a Dataform build, needs no script and fails nothing.

A `quality[]` rule of a 0.8.0 contract on AWS or Snowflake gets a note too, since `fluid test` reports it as [not checked](./test.md#quality-rules-of-0-8-0):

```text
 1. exposes[0].contract.quality[0] (amount_positive): `fluid test` never runs this expression on aws; it reports the rule as not checked.
```

## Validation notes

*(since 0.30.1, [forge-cli #876](https://github.com/Agenticstiger/forge-cli/pull/876))*

A note is a finding that asks nothing of you. For example, a Databricks table that a dbt build writes keeps the comments dbt sets, so a contract that describes it gets a note saying `fluid apply` sets none. Other checks add notes too, such as the partition-registration note on a partitioned Glue table. The text output prints notes in their own section, after the warnings (here with `DATABRICKS_WAREHOUSE_ID` set; without it the output also has [a warning](#what-the-machine-lacks)):

```text
✅ Valid FLUID contract (schema v0.7.5)
Validation completed in 0.039s

Validation Notes:
=================
 1. exposes[0] (books) is written by dbt, whose CREATE OR REPLACE sets the table and column comments: Unity Catalog shows the dbt model's descriptions (with persist_docs), not the contract's, so fluid apply sets none.
```

- A note is not a warning. The `⚠️  N warning(s)` line does not count it, and `--strict` ignores it: the run above exits `0` under `--strict`, where a warning would exit `1`.
- `--quiet` prints errors only, so it prints no notes.
- *(since 0.59.0)* A `builds[].dependencies` entry that names no build, and dependencies that form a cycle, are notes. The exit code stays, and `fluid apply` passes these entries over:

  ```text
   1. builds[].dependencies: build 'count_loans' names 'clean_loan', which is no build. These entries are passed over, and the builds they name run in the order of the contract.
  ```

- *(since 0.57.0)* A DuckDB build gets a note for each quality gate it does not check (`ERR_CONTRACT_QUALITY_GATE_UNCHECKED`), and a Meltano build whose incremental mode reads the whole source gets one too. A DuckDB build in `incremental_dedup` or `incremental_merge` is an error (`ERR_CONTRACT_WRITE_MODE`).
- *(since 0.57.0)* A `dq` rule that `fluid test` will report as [not checked](./test.md#rules-that-are-not-checked) gets a note:

  ```text
  exposes[0].contract.dq.rules[0]: rule 'fresh' names no window, which leaves the age of the data without a limit, so fluid test reports it as not checked. State a window, such as PT24H.
  ```
- *(since 0.57.0)* YAML reads `NO`, `yes`, `on` and `off` as true or false. Where the schema wants a text, the error says so: `metadata.owner.team: False is not of type 'string'. Write it in quotes, such as "NO"`.
- `--format json` lists the notes under `notes`, after `warnings`. A run with no note has no `notes` key.
- *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* A data quality rule that `fluid validate` can tell from the contract will not be executed (`ERR_CONTRACT_DQ_RULE_NOT_EXECUTED`) is a note when its severity is `warn` or `info`, and a warning when it is `error` or `critical`, so `--strict` fails only for a rule that was meant to block. Through 0.46.0 every such finding was a warning whatever the severity, so `--strict` failed on a `warn` rule too (checked on 0.46.0 with a `warn` uniqueness rule that lists a column twice). A tool that reads only the `warnings` of `--format json` reads `notes` as well. The `issues` entry of either carries `ERR_CONTRACT_DQ_RULE_NOT_EXECUTED`, with `severity` `warning` or `note`. See [Rules that are not executed](./test.md#rules-that-are-not-executed).

*(since 0.56.0)* A description that holds a value its surroundings name as a credential is a warning that names the field, and `--strict` makes it an error. A link with `sign=`, `auth=`, `pass=` or `key=` in it is such a value too. In a description that is one text, two forms of `key=` stay: plain words of up to 20 letters (`?key=opening-hours`), and a name of up to 10 capitals, with or without a number behind a dash (`?key=LIB-123`).

### Masking that nothing applies

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* An expose that declares `policy.privacy.masking` on a platform that does not apply it draws a note, not a warning. A note does not fail `--strict` and does not stop `fluid ship`: the run exits `0`. *(since 0.57.0)* It is an error, on every target, when the expose is written by an acquisition build on `dlt`, `meltano`, `airbyte`, `debezium` or `kafka-connect` that cannot treat the columns. In `--format json` the note is in `issues` with `severity` `note`, the `pointer` `/exposes/0` (the index of the expose) and a `fix` of its own.

**AWS and GCP.** The note names the platform, the columns, and who must treat them: the build that writes the expose, or, when no build in the contract writes it, whatever lands its rows. `fluid verify` checks the landed values. Only an acquisition build on DuckDB applies the rule, at landing. *(since 0.51.0)* Snowflake no longer draws this note: `fluid validate`, `fluid plan` and `fluid apply` refuse a Snowflake expose that declares `policy.privacy.masking` (`masking-unapplied`); see [Snowflake](../providers/snowflake.md). Databricks keeps refusing the declaration. The examples name an expose `members` and a column `phone`; each note names the contract's own ids.

| Platform | Who writes the expose | Note | Fix |
| --- | --- | --- | --- |
| `aws` | A build | exposes[members]: aws does not apply the declared policy.privacy.masking (phone). The build that writes this expose must treat these columns; fluid verify checks the landed values. An acquisition build on DuckDB applies it at landing. | Treat these columns in the build that writes this expose, or land it with an acquisition build on DuckDB where the platform has one; fluid verify checks the landed values. |
| `aws` | No build | exposes[members]: aws does not apply the declared policy.privacy.masking (phone). No build in this contract writes this expose: whatever lands its rows must treat these columns; fluid verify checks the landed values. An acquisition build on DuckDB applies it at landing. | Treat these columns in whatever lands its rows, or land it with an acquisition build on DuckDB where the platform has one; fluid verify checks the landed values. |
| `gcp` | A build | exposes[members]: gcp does not apply the declared policy.privacy.masking (phone). The build that writes this expose must treat these columns; fluid verify checks the landed values. An acquisition build on DuckDB applies it at landing. | Treat these columns in the build that writes this expose, or land it with an acquisition build on DuckDB where the platform has one; fluid verify checks the landed values. |
| `gcp` | No build | exposes[members]: gcp does not apply the declared policy.privacy.masking (phone). No build in this contract writes this expose: whatever lands its rows must treat these columns; fluid verify checks the landed values. An acquisition build on DuckDB applies it at landing. | Treat these columns in whatever lands its rows, or land it with an acquisition build on DuckDB where the platform has one; fluid verify checks the landed values. |

The text output lists the note under `Validation Notes:`, and `fluid plan` prints it on a line that starts `Note: ` and writes the plan unchanged. The JSON issue of a GCP expose that no build writes:

```json
{"severity": "note", "code": "ERR_CONTRACT_GOVERNANCE", "pointer": "/exposes/0",
 "message": "exposes[members]: gcp does not apply ... An acquisition build on DuckDB applies it at landing.",
 "fix": "Treat these columns in whatever lands its rows, or land it with an acquisition build on DuckDB where the platform has one; fluid verify checks the landed values."}
```

**The local provider.** The default `fluid apply` on a local expose checks each masked column against the shape its strategy produces: see [Masked columns the local apply writes](../providers/local.md#masked-columns-the-local-apply-writes). Beside a `mask`, `hash`, `tokenize` or `encrypt` rule, and any other strategy that leaves a shape to check, `fluid validate` prints a note, and `fluid plan` prints it after `Note: `. The text output, for an expose `members` with a `mask` rule on `email`:

```text
✅ Valid FLUID contract (schema v0.7.7)
Validation Notes:
 1. exposes[0].policy.privacy.masking: expose 'members' declares masking on email (mask). The local apply checks the values of email it writes against the shape of mask ('*' in place of every character but the last 4), which shows its shape and not how it was made, and refuses before any masked file is put in place when a value does not have it. Treat the column in the build's SQL, or land the expose with an acquisition build on DuckDB, which masks at landing (fluid apply --mode amend-and-build).
```

The note's fix, in the JSON `issues[].fix` and the SARIF `properties.fix`, is its last sentence: `Treat the column in the build's SQL, or land the expose with an acquisition build on DuckDB, which masks at landing (fluid apply --mode amend-and-build).` It is a note, so `--strict` exits `0`.

A `scale`, `shift`, `permute` or `k_anonymity` rule on a local expose is an error, because it leaves no value shape for the apply to check. `fluid plan` and `fluid apply` refuse it the same way:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.7)
 1. exposes[0].policy.privacy.masking: expose 'members': the local apply cannot check policy.privacy.masking (email (scale)). The local provider writes the expose as its data holds it, and the apply checks each masked column against the shape its strategy produces. A scale, shift, permute or k_anonymity rule leaves no value shape, so the default local apply does not apply that masking and cannot show it was applied. Land the expose with an acquisition build on DuckDB, which masks at landing (fluid apply --mode amend-and-build), or remove the rule.
```

The `fix` of that error in `--format json` is `Land the expose with an acquisition build on DuckDB, which masks at landing (fluid apply --mode amend-and-build), or remove the rule.`

**Each finding has its own `fix`.** *(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* With `--format json`, the local masking findings, the checks of `scale`, `shift` and `permute` rules and the perturbation refusals each give the `fix` that fits the finding. Each carried the privacy block's advice about `maxRho` and the columns the block lists before; the privacy block's own check keeps that advice.

### Governance a target does not apply

*(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* A contract can declare governance that the target of an expose holds nothing for. `fluid validate` says so as a note under `Validation Notes:`, with the code `ERR_CONTRACT_GOVERNANCE`, the `pointer` `/exposes/0` (the index of the expose) and a `fix`. It is a note and not a warning, so `--strict` and `fluid ship` pass as before. It is added for:

- **A local expose** that declares `accessPolicy.grants`, `policy.authz` or `policy.privacy.rowLevelPolicy`, because a local file has no principals. `policy.authz.columnRestrictions`, `rowFilters` and `readers` are enforced only when [`fluid mcp output-port serve`](../advanced/mcp.md) serves the file; nothing enforces `accessPolicy.grants`, `writers` or `rowLevelPolicy`. It is also added for `lifecycle.expire: true`, because nothing deletes a local file.
- **An AWS or GCP expose** that declares `policy.authz.readers` or `writers` and no grant is written from them. On AWS, access is the binding's `governance.lakeFormation.grants`. On GCP it is `accessPolicy.grants`, and `readers` are read only to narrow a column restriction or a row filter, so `readers` beside one of those draw no note.

For a local expose with `accessPolicy.grants`, `policy.authz.readers` and `writers`, and `lifecycle.expire: true`, under `--strict`:

```text
✅ Valid FLUID contract (schema v0.7.7)
Validation completed in 0.056s

Validation Notes:
=================
 1. exposes[members]: a local apply holds no access control, because a local file has no principals: nothing enforces accessPolicy.grants, policy.authz.writers on a local file; policy.authz.readers is enforced only when the MCP output port serves the file.
 2. exposes[members]: lifecycle.expire does not apply to a local file, so nothing deletes it after the retention. Remove old files with your own job.
```

The note for `policy.authz.writers` on an AWS expose, with its `fix`:

```json
{"severity": "note", "code": "ERR_CONTRACT_GOVERNANCE", "pointer": "/exposes/0",
 "message": "exposes[members]: AWS grants no table access from policy.authz.writers. governance.lakeFormation.grants give access.",
 "fix": "Grant access with governance.lakeFormation.grants."}
```

[`fluid plan`](./plan.md#governance-a-target-does-not-apply) and `fluid apply` print the same notes. `policy.privacy.rowLevelPolicy` on an AWS or GCP expose is an error, not a note: see [Governance binding checks](#governance-binding-checks-since-0-17-0).

## Snowflake checks

*(since 0.53.0)* What `fluid validate` finds in a Snowflake expose, besides the schema and governance checks above. [`fluid generate iac`](./generate-iac.md#snowflake-columns-and-types) and [`fluid apply`](./apply.md#snowflake-columns-the-apply-refuses) stop on the same declarations, and the [Snowflake provider](../providers/snowflake.md) page has the full tables.

### Column types and limits

*([forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405), since 0.53.0)* A column type that Snowflake has no column type for is an error, where it was written as `VARCHAR`: `bignumeric`, `bit`, `interval` and `hll`. So is a length or a number of fractional-second digits that its Snowflake type cannot take (a `VARCHAR` takes 1 to 134217728, a `BINARY` 1 to 67108864, `TIME` and the `TIMESTAMP` types 0 to 9 digits), and an argument that is not written in digits. A dbt build on Snowflake is refused the same way. The message names a type that holds the values, and the command exits `1`:

```text
Validation Errors:
==================
 1. expose 'loans': Snowflake cannot hold its columns as declared: 'issue_flag' is declared 'bit', which Snowflake has no column type for; 'loan_period' is declared 'interval', which Snowflake has no column type for; 'title' is declared 'varchar(0)', whose length a Snowflake VARCHAR cannot hold. Column 'issue_flag': Declare boolean for a true or false value, or binary for a string of bits. Column 'loan_period': Declare two columns that hold its start and end, or a number of seconds. Column 'title': Declare a length from 1 to 134217728 in digits, for example varchar(255).
```

`varchar(max)` is still the bare `VARCHAR`. The dialect spellings the schema admits (`mediumint`, `datetime2`, `bytea`, `super` and the others) now map to the Snowflake type they name, where `mediumint`, `longint`, `bigserial`, `year`, `datetime2`, `smalldatetime`, `timestampntz`, `row`, `super`, `bytea`, `raw`, `blob`, `geom` and `point` were written as `VARCHAR`: see [Column types](../providers/snowflake.md#column-types). On a Snowflake Iceberg table, `super`, `row`, `geom` and `point` are refused, as `variant`, `object` and `geometry` are.

### Two columns that are one column

*([forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414), since 0.53.0)* Snowflake reads an unquoted name as upper case, and forge writes a plain column name in upper case, as a build does. Two columns of one expose that differ only by case are therefore one column, and `fluid validate` names both spellings:

```text
 1. expose loans declares the columns loan_id and LOAN_ID, which are one column in Snowflake: it writes a plain column name in upper case (LOAN_ID), as a build does, so a table cannot hold both. Keep one of the two columns and remove or rename the other.
```

### The region

*([forge-cli #1415](https://github.com/Agenticstiger/forge-cli/pull/1415), since 0.53.0)* `binding.location.region` is held to its shape and to the sovereignty policy, and a region the AWS, Azure and GCP region tables do not know is no longer a warning. It may be newer than the tables, so `fluid validate --strict` and `fluid ship`, which validates strictly, pass it, and the plan prints a [note](./plan.md#snowflake-what-the-plan-reads-from-the-account) instead. In 0.52.0 it was a warning, and `--strict` failed on it; before 0.52.0 it passed. What still stops here:

- A value that is no region name, such as `!!`: `exposes[loans].binding.location.region is '!!', which is no region name.` The message says to write the region `SELECT CURRENT_REGION()` shows for the account, or its cloud code, or to remove the field.
- A region written `{{ env.NAME }}` whose variable name reads as a secret's (password, secret, token, key, auth and the like), such as `{{ env.SHELF_TOKEN }}`. Such a variable is never filled in, so the region could never be compared. It failed only at `fluid apply` before. Write the region, or name a variable that does not read as a secret's.
- A `sovereignty.jurisdiction` that needs a region the tables cannot place. The tables now know `usgovvirginia` and `usgovarizona` (jurisdiction `US-GOV`, as the AWS GovCloud regions), `qatarcentral` (`QA`), and `italynorth`, `polandcentral` and `spaincentral` (`EU`), for Snowflake and Azure bindings alike. A contract with `jurisdiction: US` in `usgovvirginia` fails the check, or warns under `enforcementMode: advisory`: see [Region tables](../providers/snowflake.md#the-region-is-checked-against-the-account).

### The account

*(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* `binding.location.account` (or `binding.properties.account`) must be a Snowflake account identifier. One that is not (a locator with `_`, a cloud with no region), two different names or locators on the Snowflake exposes, and a variable whose name reads as a secret's stop here, as `snowflake-account`. An account written `{{ env.NAME }}` is judged once it is filled in, by `fluid plan`, `fluid generate iac` and `fluid apply`, so `fluid validate` passes it. Whether it is the account the settings name is checked by [`fluid apply` and `fluid plan --tofu`](../providers/snowflake.md#the-binding-s-account).

### A name that cannot be quoted

*(since 0.54.0, [forge-cli #1422](https://github.com/Agenticstiger/forge-cli/pull/1422))* The database, schema, table or view of a Snowflake expose, the warehouse the module creates, and an external volume the binding names are refused when Snowflake cannot take them quoted: a double quote, a control, format or line separator character, or more than 255 characters. `fluid validate` names the part of the contract and exits `1`:

```text
Validation Errors:
==================
 1. exposes[0].binding.location.table cannot be written as a quoted Snowflake name: it has a double quote. Remove the double quote, control or format character from the name, or shorten it to 255 characters or fewer.
```

`fluid plan`, `fluid apply` and `fluid generate iac` stop on the expose, warehouse and volume names, and also on the name of an `orchestration.tasks` task, which `fluid validate` does not read. See [Names Snowflake cannot take](../providers/snowflake.md#names-snowflake-cannot-take).

### Snowflake tasks

*(since 0.54.0, [forge-cli #1424](https://github.com/Agenticstiger/forge-cli/pull/1424))* `fluid validate` refuses an `orchestration.tasks` entry of a Snowflake product that would be read two ways or could not be scheduled: `sql` with an Airflow `operator` or `type`, `sql` with no `name`, on an entry with `sql` a schedule that is not `<n> MINUTE[S]`, `<n> HOUR[S]` (at most 11520 minutes) or a cron expression of five fields and a time zone, and `tasks` or an entry of the wrong shape. A schedule in seconds is refused too:

```text
Validation Errors:
==================
 1. orchestration.tasks[B_TASK].schedule: '30 SECONDS' is a schedule in seconds, which the task schedule forge writes (minutes or a cron expression) cannot hold. A Snowflake task here is scheduled by '<n> MINUTE[S]' or '<n> HOUR[S]' (at most 11520 minutes), or a cron expression of five fields and a time zone, with or without USING CRON ('0 9 * * MON-FRI Europe/Zurich'). Write the schedule in one of those forms.
```

`fluid plan`, `fluid apply` and `fluid generate iac` stop on the same entries with the kind `snowflake-task`, and also when the run has no Snowflake database for a task. See [Tasks from `orchestration.tasks`](../providers/snowflake.md#tasks-from-orchestration-tasks).

### Columns selected by tag

*(since 0.54.0, [forge-cli #1425](https://github.com/Agenticstiger/forge-cli/pull/1425))* A `columnRestrictions` entry whose columns cannot be told is refused: both `columns` and `tag`, or neither, a tag that is not a column tag word, a tag no column of the expose carries, a tag that only a nested field carries, and, while a tag selects, a column whose `tags` are not a list of tag words. This holds for Snowflake, Databricks, BigQuery and AWS. See [Columns selected by tag](../providers/snowflake.md#columns-selected-by-tag).

### A policy name that cannot be quoted

*(since 0.56.0, [forge-cli #1594](https://github.com/Agenticstiger/forge-cli/pull/1594))* No contract version has a top-level `security` block, so the schema refuses it, and `fluid validate`, `fluid plan`, `fluid apply` and `fluid generate iac` stop on that error. The names of a `security.policies` block are no longer checked, because nothing reads the block. forge-cli 0.54.0 and 0.55.0 checked them, and their `fluid generate iac` wrote the block into the module; see [Upgrading](../upgrading.md) before you remove the block from a contract whose module you applied. Declare masks and row filters in `policy.authz.columnRestrictions` and `policy.authz.rowFilters`. A policy that these derive gets a name that forge makes, so its name is never refused.

### Semantics a semantic view cannot hold

*(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A Snowflake expose whose `semantics` cannot be written as a semantic view is still valid. It gets no view and a note that names the table, the reason and what to change, with the code `ERR_CONTRACT_SEMANTIC_VIEW`. `--strict` does not fail on it. A view that joins such a table is not written either. Semantics whose fields have a type the contract schema does not allow are still an error. The full list of reasons is in [Which tables get no semantic view](../providers/snowflake.md#which-tables-get-no-semantic-view).

```text
Validation Notes:
=================
 1. exposes[loans] (table LOANS): no semantic view is written for it, as its semantics do not fit one; nothing else of the table changes. exposes[loans] semantics.measures[0] (OPEN_COUNT) takes 'sum' over a boolean value: it takes numbers only. Aggregate a number (a CAST to one counts), or use min, max, count or count_distinct.
```

### Row expiry

*(since 0.56.0, [forge-cli #1567](https://github.com/Agenticstiger/forge-cli/pull/1567))* `lifecycle.expire: true` on a Snowflake table deletes rows older than `lifecycle.retention`. `fluid validate` refuses it on a view or an Iceberg table, without a `retention`, with a period of zero, without `binding.location.partitionBy`, with an age column that is not one DATE or TIMESTAMP column of the schema, and on two exposes of one table that expire it differently. See [Row expiry](../providers/snowflake.md#row-expiry).

## Declarations refused since 0.56.0

`fluid validate` reports each of these as an error:

- *(since 0.56.0, [forge-cli #1568](https://github.com/Agenticstiger/forge-cli/pull/1568))* **`image_signature`** in `properties.airbyte`, `properties.kafka-connect` or `properties.debezium` of a build. forge-cli does not check the signature, because it does not pick the image that runs. The message says who does and where a signature can be enforced. Remove the block once that is in place.
- *(since 0.56.0, [forge-cli #1566](https://github.com/Agenticstiger/forge-cli/pull/1566))* **A `binding.location.bucket` written as an address**, such as `s3://lake`, `gs://lake`, `lake/` or `lake/raw`. The message gives the name to write. Put a folder at the start of `location.path`. A Snowflake volume or a BigQuery Iceberg table that exists would move; the message gives the address to set in `location.warehouse` to keep it. The check holds on every platform. `fluid validate` judges only what the contract writes itself. `fluid plan`, `fluid apply` and `fluid generate iac` also judge a `{{ env.NAME }}` by its value where the variable is set.
- *(since 0.56.0, [forge-cli #1535](https://github.com/Agenticstiger/forge-cli/pull/1535))* **Two `kafka-connect` or `debezium` builds that lead to one connector name** on one Kafka Connect cluster, or two Debezium builds with one `server_name` there. Set `connector_name`, and for Debezium also `server_name`, on one of them.
- *(since 0.58.0)* **Two builds that would read one replication slot of one database**, with `engine: debezium` or `engine: kafka-connect`. Give one of them another `source.connection.slot_name`. See [One slot for each connector](../advanced/source-aligned-acquisition.md#one-slot-for-each-connector).

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | The contract is valid (and, with `--strict`, has no warnings). |
| `1` | The contract has errors; or `--strict` and it has warnings; or the file was not found or could not be loaded, including an `--env` that [expected-environments refuses](#env-and-environment-overlays). A `.tgz` bundle that fails also exits `1`. |
| `2` | A `--min-version` or `--max-version` constraint was not met, or a bundle could not be read. |

A failure prints a stable `[ERR_<EVENT>]` slug, such as `[ERR_VERSION_BELOW_MINIMUM]` for exit `2`. Most also print suggestions and a documentation link.

## Options

| Option | Description |
| --- | --- |
| `--env ENV` | Apply the `ENV` overlay to the base contract before validating. See [`--env` and environment overlays](#env-and-environment-overlays) and [Environments and overlays](../concepts/environments-and-overlays.md). |
| `--fragment KIND` | Validate the file as one fragment of a contract, against the schema definition `KIND` names. The file is required. See [Validating one fragment](#validating-one-fragment). |
| `--schema-version VERSION` | Validate against this schema version, for example `0.7.6`, instead of the version the contract declares. With `--fragment`, the version to check the fragment against. A value that is not a version stops the run with `invalid_schema_version`. See [Schema version flags](#schema-version-flags). |
| `--min-version CONSTRAINT` | Fail with exit `2` when the schema version does not satisfy the constraint, for example `'>=0.7.5'`. A value that is not a constraint stops the run with `invalid_min_version` (exit `1`). |
| `--max-version CONSTRAINT` | Fail with exit `2` when the schema version does not satisfy the constraint, for example `'<0.7.7'`. A value that is not a constraint stops the run with `invalid_max_version` (exit `1`). |
| `--strict` | Treat warnings as errors. *(since 0.60.0, not released yet)* Among them is [a reader option that nothing reads](../advanced/source-aligned-acquisition.md#reader-options-that-nothing-reads). |
| `--spec-only` | *(since 0.57.0)* Check only the rules of FLUID. See [Only the rules of FLUID](#only-the-rules-of-fluid). |
| `--offline` | Use only cached or bundled schemas. |
| `--force-refresh` | Refresh cached schemas. |
| `--clear-cache` | Clear the schema cache first. |
| `--cache-dir CACHE_DIR` | Use a custom schema cache directory. |
| `--verbose`, `-v` | Detailed validation output. |
| `--quiet`, `-q` | Minimal output: errors only. A run that stops on an error such as `contract_load_failed` still prints the error and the line that says what failed; the `[ERR_...]` slug, the suggestions and the documentation link stay hidden. See [Quiet output](#quiet-output). |
| `--format {text\|json\|sarif}` | Output format. Default `text`. *(since 0.33.0, [forge-cli #969](https://github.com/Agenticstiger/forge-cli/pull/969))* `sarif` writes a SARIF 2.1.0 log and implies `--diagnostics`. See [Findings at the line that wrote them](#findings-at-the-line-that-wrote-them). |
| `--diagnostics` | *(since 0.33.0, [forge-cli #969](https://github.com/Agenticstiger/forge-cli/pull/969))* Report each finding at the file, line and column that wrote the value, with the related place in the root contract. One contract or fragment file at a time. See [Findings at the line that wrote them](#findings-at-the-line-that-wrote-them). |
| `--list-versions` | List the available schema versions and exit. |
| `--show-schema` | Show the schema used for validation. *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* With `--format json` it prints the schema as one JSON document with no header, followed by the validation result as a second document, and keeps every string of the schema as it is. Through 0.46.0 it printed a readable view even with `--format json`. The text format is unchanged. |
| `--probe` | *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* Refused: the run exits `1`. Through 0.55.0 it was accepted and ignored. See [`--probe`](#probe-is-accepted-and-does-nothing). |
| `--report PATH` | Write a structured JSON report to `PATH`, in addition to stdout. *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* This holds for a `.tgz` bundle, a contract file and a workspace. Through 0.55.0 only a bundle wrote one. See [Validating a bundle](#validating-a-bundle-tgz). |
| `--fail-fast` | When validating a `.tgz` bundle, stop at the first error. The default collects every finding, so one bad file does not hide the others. Warnings and infos never stop the traversal. No effect on a single contract. |

## Validating without a contract path

Run `fluid validate` with no argument and it first looks for a workspace: a directory above you that holds `fluid.workspace.yaml`. If it finds one with products in it, it validates each product and prints one line per product:

```bash
fluid validate
```

```text

Validating 1 product in workspace 'proj'...

  ✅ proj                 valid (0.7.5)

All 1 product valid.
```

When there is no workspace, it validates `contract.fluid.yaml` in the current directory. With neither, it fails with `contract_required`.

*(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* Each product is checked as `fluid validate <its contract>` checks it: the schema, the contract rules and the plugin checks.

- `--schema-version`, `--min-version` and `--max-version` hold for every product.
- `--format json` prints one result per product, and `--report` writes them.
- `--quiet` prints only the products that fail, and a product with an overlay warning.
- `--strict` fails a product on any warning.
- `--show-schema` shows the schema of one contract, so it is refused here.
- The listing shows the first three errors and warnings of a product and counts the rest.

Through 0.55.0 the workspace form ran the schema check only, and it ignored `--report`, `--format json`, `--min-version`, `--max-version` and `--schema-version`. A CI job that gates on the workspace form can fail after the upgrade. Run `fluid validate` on the contract that fails to see all its findings.

## `--env` and environment overlays

`--env ENV` merges `overlays/ENV.yaml` (or one of the other overlay file names the loader accepts) over the base contract and validates the result. How a missing overlay is handled depends on the environment name and on the workspace:

| Situation | Result |
| --- | --- |
| `--env dev`, no `dev` overlay | An `overlay_base_env` notice. `dev` is the base by convention, so validation continues on the base contract. |
| `--env gcp`, no `gcp` overlay, and the contract has overlay files or names environments in its `environments` block, `gcp` not among them | *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* A warning finding, `ERR_CONTRACT_OVERLAY_MISSING` (`overlay_not_found`), naming the overlays that exist. The result is for the **base** contract. `--strict` fails on it. |
| `--env gcp`, no `gcp` overlay, and the contract's `environments` block names `gcp` | An `overlay_not_found` log line that says forge-cli applies nothing from that block. The run passes on the base contract, also with `--strict`. *(since 0.60.0, not released yet)* From FLUID 0.8 on the [entry is applied](../concepts/environments-and-overlays.md#the-environments-block) instead. |
| `--env gcp`, and the contract has no overlay files and no `environments` block | An `overlay_not_found` log line that says `--env` changes nothing in the contract. The run passes on the base contract, also with `--strict`. |
| `--env gcp`, no overlay, and `fluid.workspace.yaml` lists `gcp` under `expected-environments` for this product | The command fails with exit `1`. |

The warning for a missing overlay, here for a contract whose one overlay is `prod`:

```bash
fluid validate contract.fluid.yaml --env prdo --strict
```

```text
✅ Valid FLUID contract (schema v0.7.5)
⚠️  1 warning(s)
Validation completed in 0.310s

Validation Warnings:
====================
 1. overlay_not_found: --env 'prdo' matched no overlay for contract.fluid.yaml, so the BASE contract is used unchanged (it binds to local, not to 'prdo'). Overlays that exist: prod. Add an overlay for it under overlays/ or pass one of the existing environments.

❌ Validation failed: warnings treated as errors (--strict)
```

Through 0.55.0 this was a log line only, and the run exited `0` under `--strict`. `fluid contract-validation --env` and `fluid test --env` under `--strict`, and `fluid ship --env`, whose validate stage is strict by default, stop on such a name too. `dev` and the name of a platform the base contract binds to pass. Pass an environment the contract has, or add `overlays/<name>.yaml`. To refuse the name without `--strict`, declare the environments each product is deployed to in the workspace's `fluid.workspace.yaml`:

```yaml
# fluid.workspace.yaml
expected-environments:
  solo: [dev, gcp]       # the product's directory name (or its contract id), then its environments
```

With that in place, `--env gcp` without an overlay is refused:

```text
❌ Validation error: contract_load_failed
   error: --env 'gcp' has no overlay, but fluid.workspace.yaml expected-environments (solo) declares 'gcp' an environment of this product, so the base contract (bound to local) would be used as if it were 'gcp'. Add overlays/gcp.yaml, or remove 'gcp' from fluid.workspace.yaml expected-environments (solo)
   [ERR_CONTRACT_LOAD_FAILED]
```

Two environments are exempt from the refusal: `dev`, and an environment whose name equals a platform the base contract is already bound to (`--env local` on a contract bound to `local`). *(since 0.56.0)* The second draws the same information line as `dev` and no warning. A contract's own `environments` block does not refuse: it is schema-valid, the CLI applies nothing from it, and the warning says so when the name appears there.

The check lives in the contract loader, which `plan`, `apply`, `verify` and `publish` also use: `fluid apply --env prod` on a contract with no `prod` overlay prints the same warning. See [Per-environment overlays](../recipes/per-environment-overlays.md).

*(since 0.56.0, [forge-cli #1562](https://github.com/Agenticstiger/forge-cli/pull/1562))* An environment named `pr-<number>`, in any case, is reserved for [`fluid preview`](./preview.md), and every command that reads a contract for an environment refuses it with `contract_env_reserved`. Rename such an environment.

*(since 0.22.0, [forge-cli #734](https://github.com/Agenticstiger/forge-cli/pull/734))* An overlay patch that lands on another entry is a validation warning, so `--strict` fails on it. A contract that merges overlays by position (0.7.5 or older, or a 0.7.6 base whose entries lack unique ids) can do that: an overlay written against `builds: [ingest, transform]` patches the wrong build once the base gains one in front.

```text
✅ Valid FLUID contract (schema v0.7.5)
⚠️  1 warning(s)
Validation completed in 0.001s

Validation Warnings:
====================
 1. overlay_patch_retargeted: in network.service-instances, the overlay's builds[1] names id transform but patches the base's builds[1], id ingest, because lists merge by position. Put the overlay's entries in the base's order, or set fluidVersion 0.7.6 or later to merge builds by id.

❌ Validation failed: warnings treated as errors (--strict)
```

- Without `--strict` it exits `0`; with it, `1`. `--format json` lists it under `warnings`.
- `--quiet` prints it as a `WARNING:` line, and with `--strict` as `ERROR (--strict): <warning>`.
- Workspace mode lists it under the product, and `--strict` fails the product.
- `fluid contract-validation --env` and `fluid test --env` (the native engine) report it too; `fluid test` shows it as an "Environment overlay" row.
- `overlay_entry_added`, an overlay entry the base does not have, stays a log line and does not fail `--strict`: a build only one environment runs is often intended.
- *(since 0.22.0, [forge-cli #735](https://github.com/Agenticstiger/forge-cli/pull/735))* A bundle carries it. `fluid bundle --env --format tgz` records it in the bundle's manifest, so `fluid validate <bundle>.tgz` reports it as an `OVERLAY-WARNING` finding and `--strict` (pipeline stage 2) fails on it: see [Validating a bundle](#validating-a-bundle-tgz). A bundle built before that change records none and passes. `fluid contract-validation` and `fluid test` do not read the record, so run them on the contract file with `--env`.

## Contracts split into fragments

A root contract can pull parts of itself from other files with `$ref`. `fluid validate` resolves the pointers before it checks anything, so you pass the root file and validate the whole product. An error names the file and the line it was written in, then the place in the composed contract:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.5)

Validation Errors:
==================
 1. fragments/exposes/high_value_customers.yaml:17 (exposes[1].binding.format): 'parquett' is not one of ['bigquery_table', ...
```

A `$ref` may only name a file inside the ref root, which is the contract's own directory tree unless `ref_root` in `fluid.workspace.yaml` or `FLUID_REF_ROOT` widens it. One that climbs out of it is refused:

```text
❌ Validation error: contract_load_failed
   error: $ref '../shared-builds/customer_360_pipeline.yaml' at JSON pointer '/builds/0' in /path/to/esc/product/contract.fluid.yaml escapes the ref root /path/to/esc/product (after resolving '..' and symlinks); refs may only name files inside it. To compose fragments from a wider tree (e.g. a monorepo's shared/ directory), declare ref_root in the workspace's fluid.workspace.yaml, set FLUID_REF_ROOT to that directory, or pass ref_root= to the loader; see docs/contract-refs.md.
   [ERR_CONTRACT_LOAD_FAILED]
```

The suggestions printed under the slug (check the YAML syntax, file permissions) are generic and do not apply to a refused `$ref`. The error line above them is the diagnosis. How the ref root works, and how to widen it for a monorepo, is in [Composing a contract with `$ref`](../concepts/contract-refs.md).

## Validating one fragment

*(since 0.25.0, [forge-cli #760](https://github.com/Agenticstiger/forge-cli/pull/760); corrected in 0.26.0, [#761](https://github.com/Agenticstiger/forge-cli/pull/761))*
`--fragment KIND FILE` checks one fragment against the part of the schema it stands for, without the root contract:

```bash
fluid validate --fragment expose fragments/exposes/orders.yaml
```

```text
✅ Valid expose fragment (schema v0.7.5)
```

`KIND` is the name of a definition in the schema's `$defs` (`expose`, `build`, `column`, `sovereignty`, `accessPolicy`, ...), or `quality` or `schema` for an expose's lists. A name that is not a kind stops the run with `fragment_kind_unknown` and lists the kinds the schema has. The file's own `$ref`s are resolved and confined as the contract it belongs to would confine them: the nearest `contract.fluid.yaml` above it, or the file's own directory when there is none. The nearest contract is not taken past the top of the file's repository or workspace (a directory holding `.git`, `.hg`, `.svn` or `fluid.workspace.yaml`), nor past a home directory, a temporary directory or `/`, and a symlinked contract is never taken. An error reads as the whole contract's do, and names the file and line, with the path relative to the fragment:

```text
❌ Invalid expose fragment (1 error(s)) (schema v0.7.5)

Validation Errors:
==================
 1. fragments/exposes/high_value_customers.yaml:17 (binding.format): 'parquett' is not one of ['bigquery_table', ...
```

With `--format json`, the result names the kind in a `fragment` field after `valid`:

```json
{
  "valid": true,
  "fragment": "expose",
  "schema_version": "0.7.5",
  "errors": [],
  "warnings": [],
  "validation_time": null
}
```

**Which schema version.** `--schema-version` wins. Otherwise the version is the `fluidVersion` of the nearest root contract, read as every command reads it: a root that is a `$ref` to its base, a `fluidVersion` kept in a fragment and a same-document pointer are all followed. With neither, the run stops with `schema_version_required` and says why: no root contract above the fragment could be taken, or the nearest one cannot be read or declares no `fluidVersion`. The command does not guess a version: before 0.26.0 it used the newest stable schema, so a valid fragment of a newer schema failed on a field the older one does not have.

```console
$ fluid validate --fragment column col.yaml
❌ Validation error: schema_version_required
   error: cannot tell which schema version to check the fragment against: no contract.fluid.yaml above col.yaml could be taken (a symlinked one is not, and the search stops at the top of its repository or workspace, and before a home or temp directory). Pass --schema-version <version>; fluid validate --list-versions lists them.
   [ERR_SCHEMA_VERSION_REQUIRED]
$ fluid validate --fragment column col.yaml --schema-version 0.7.6
✅ Valid column fragment (schema v0.7.6)
```

**What it refuses.** Each stops the run with exit `1`:

| Event | When |
| --- | --- |
| `fragment_file_required` | No file was given. Before 0.26.0 `--fragment KIND` validated the `contract.fluid.yaml` of the working directory as if it were the fragment. When the KIND was left out, so that the file was read as the KIND, the error says that instead. |
| `fragment_bundle_unsupported` | The file is a `.tgz` bundle. A bundle holds a whole contract, so validate it without `--fragment`. Before 0.26.0 it validated the bundle and ignored `--fragment`. |
| `fragment_env_unsupported` | `--env` was given. An environment applies to a whole contract. |
| `fragment_has_pointers` | The fragment holds a same-document pointer (`#/...`), which names a place in the whole contract. Validate the contract that uses it. |
| `fragment_kind_unknown` | `KIND` is not a kind in the schema version. |

It checks the schema only. The rules that need the whole contract (sovereignty against regions, overlays, provider and governance checks) run when you validate the root.

## YAML limits

A contract is read through a guard that refuses YAML built to exhaust memory or CPU, for example a few hundred bytes of nested anchors that expand to millions of nodes (the "billion laughs" shape). It refuses a file that:

| Refused when | Limit | Message |
|---|---|---|
| The file is too large | 5 MiB (5,242,880 bytes; *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* counted in UTF-8 bytes for text too) | `YAML input is over the 5242880-byte safety cap` |
| It has too many alias references (`*name`) | 50 | `YAML input has more than 50 alias references` |
| *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* It nests too deep | 128 levels of mappings and lists | `YAML input nests more than 128 levels deep` |
| *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* Its aliases add too many nodes | 100,000 added nodes, or 100-fold growth once the document is past 1,000 nodes | `YAML aliases expand this document from <n> to <m> nodes, ...` |
| *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* Its aliases repeat too much text | 5,242,880 characters of scalar text added | `YAML aliases repeat <n> characters of text in this document, ...` |

`fluid validate` reports a refused contract as `contract_load_failed`:

```text
❌ Validation error: contract_load_failed
   error: Failed to parse ./contract.fluid.yaml: YAML aliases repeat 20000000 characters of text in this document, over the cap of 5242880 — possible anchor-expansion (billion-laughs) DoS. Write the repeated blocks out, or nest fewer anchors.
   [ERR_CONTRACT_LOAD_FAILED]
```

Reusing an anchored block a few times stays far inside every limit, and no file shipped with the CLI nests more than 9 levels. A contract that hits one is generated or hostile: write the repeated blocks out instead of reusing them through anchors. A document that contains itself through an alias is refused with `contract_load_failed` as well.

*(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* The same guard reads ODCS and ODPS files: [`fluid odps import` and `fluid odps validate`](./odps.md), [`fluid odcs validate` and `fluid odcs import`](./odcs.md), [`fluid odps-bitol validate`](./odps-bitol.md), the contracts `odps import` fetches for a `contractId`, and [`fluid forge --seed-from`](./forge.md). Before, those read YAML with no limit at all. `fluid odps`, `fluid odcs` and `fluid odps-bitol` report a refused file as a failed import or validation and exit 1.

## Schema versions: stable and preview

The CLI bundles several schema versions; [`fluid version`](./version.md) lists them and says which are preview. `fluid validate --list-versions --offline` prints the bundled ones:

```text
Available FLUID Schema Versions:
==================================
  ...
  0.7.1 (bundled)
  0.7.2 (bundled)
  0.7.3 (bundled)
  0.7.4 (bundled)
  0.7.5 (bundled)
  0.7.6 (bundled)
  0.7.7 (bundled)
  0.8.0-preview.1 (bundled)
```

A schema version you fetched into the cache earlier is listed too, marked `(cached)`.

| Version | Status |
| --- | --- |
| `0.7.7` | Latest **stable**, since `0.59.0`. A contract with no `fluidVersion` is tried against it first, and still fails, because `fluidVersion` is required. It adds nested column types and the `stream` and `mapping` blocks (in `$defs/embeddedLogicPattern`, so any embedded-logic build can use them, not only a managed Flink build) to `0.7.6`; see [Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md). |
| `0.7.6` | **Stable.** The default from `0.26.0` to `0.58.0`. |
| `0.8.0-preview.1` | *(since 0.58.0)* **Preview, not for production.** It validates only when a contract declares it. The next preview can be different, and only the newest one is read. See [Try FLUID 0.8.0](../try-fluid-0.8.0.md). |

The fields that need `0.7.6` include `lifecycle.expire`, `binding.encryption.kms`, `binding.principals`, `packaging`, and `upstreamWorkspace` / `upstreamDigest`. A contract that declares `0.7.5` and uses one of them fails with an error such as `exposes[1].lifecycle: Additional properties are not allowed ('expire' was unexpected)`.

*([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* So do the values `lakekeeper` and `polaris` in `builds[].properties.sink.catalog`. On `0.7.5` they fail with `builds[0].properties.sink.catalog: 'lakekeeper' is not one of ['rest', 'glue', 'nessie', 'unity', 'snowflake-managed', 'hive']`; leave `sink.catalog` unset there, and the sink uses the expose's `location.catalog`. See [How a value is read](../advanced/source-aligned-acquisition.md#how-a-value-is-read).

*([forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712), since 0.20.0)* So does `builds[].properties.sink.catalogAuth`, which authenticates a streaming sink to an Iceberg REST catalog. On `0.7.5` it fails with `builds[0].properties.sink: Additional properties are not allowed ('catalogAuth' was unexpected)`. See [Authenticate a sink to a REST catalog](../advanced/source-aligned-acquisition.md#authenticate-a-sink-to-a-rest-catalog).

### A version this CLI does not know

*(since 0.57.0)* A `fluidVersion` of 0.7 or later that has no bundled schema, such as `"0.7"`, `"0.7.0"` or `0.8.0`, and any `requiredExtensions` entry that this version does not know *(since 0.60.0, not released yet, it reads all [ten extensions of Forge](../advanced/forge-extensions.md))*, stop every command that would act on the contract with `ERR_CONTRACT_VERSION_UNKNOWN` or `ERR_CONTRACT_REQUIRED_EXTENSION_UNKNOWN` and exit `1`. Nothing is built, published, served, granted or deleted. That holds for `verify`, `test`, `contract-tests`, `contract-validation`, `privacy-audit` and `policy check` too; `fluid diff --baseline` exits `2`. A downloaded schema of that version does not change it. `fluid test` and `fluid contract-validation` report it under `contract_load_failed`.

`validate`, `docs`, `viz-graph`, `split` and `datamesh-manager status` still read the contract, and `validate` adds a note and fails with exit `1`:

```text
The contract says fluidVersion '0.7', which this data-product-forge does not know. It knows 0.7.1, 0.7.2, 0.7.3, 0.7.4, 0.7.5, 0.7.6, 0.7.7, 0.8.0-preview.1. This is a report on it: no command of this data-product-forge will act on it.
```

*(since 0.58.0)* The list also holds `0.8.0-preview.1`, and a contract that names an earlier preview is told to set it. No schema of FLUID 0.8 or later is downloaded or read from the download cache. For a contract of 0.8.0, `validate` reports a `requiredExtensions` entry as an error under `Validation Errors:`, not as a note, and `--spec-only` passes it.

Upgrade `data-product-forge`, or write a version from the list: `0.7.6`, not `"0.7"`. A version below 0.7, and a contract with no `fluidVersion`, are read as before. A build that reads another product's contract through `consumes[]` is not stopped by that product's newer version; it warns once and names the file.

### Experimental parts of 0.7.7

*(since 0.57.0)* A contract of 0.7.7 that uses an experimental part, such as upkeep of Iceberg tables, gets one note that names them. The part works in 0.7.7, and the promise that later versions accept it does not cover it. It is a note, so `--strict` ignores it:

```text
this contract uses an experimental part of FLUID 0.7.7: Upkeep of Iceberg tables. It works in 0.7.7. The promise that later versions accept it does not cover it: it can change or move in FLUID 0.8.0.
```

`--verbose` adds where each part is used. With `--format json` the entry in `issues` has `parts`: the `name` of each part, the `pointer` of its first place and `further_places`.

An editor schema for 0.7.7, `fluid-authoring-schema-0.7.7.json`, ships beside the one for 0.7.6 (see [fragments](../concepts/fragments.md)).

### Old forms that 0.7.7 accepts

*(since 0.57.0)* What is valid as 0.7.6 stays valid as 0.7.7 for an Airflow id, an `enum(...)` column type and a version. `fluid validate` warns in each place (`ERR_CONTRACT_OLD_FORM`), and `--strict` fails on the warning:

```text
expose 'loans', column 'status': the levels of its enum type cannot be read, so rules on them are not checked.
builds[0].execution.orchestration.airflow.dagId: this dagId has 260 characters. Airflow takes at most 250, so it refuses the DAG.
exposes[0].version: this version has 306 characters. Tools built on the npm semver package read at most 256.
```

### Schema version flags

`--schema-version` overrides what the contract declares, which lets you test a contract against a newer schema without editing it.

`--min-version` and `--max-version` bound the schema version being validated and fail with exit `2` when it falls outside them. Their values are constraints: an operator and a version, one of `>=`, `>`, `<=`, `<`, `~` (the same minor version, at or above the version) or `=`, and a bare version means `=`. When the contract declares no `fluidVersion`, the two flags also narrow the versions `fluid validate` picks from: it takes the newest stable version that satisfies them, and a preview version only when nothing else does.

```console
$ fluid validate contract.fluid.yaml --min-version '>=0.7.6'
❌ Contract version 0.7.5 does not meet minimum requirement >=0.7.6
   [ERR_VERSION_BELOW_MINIMUM]
```

A value that is not a version or a constraint is a typed error with exit `1`, named for the flag: `invalid_schema_version`, `invalid_min_version` or `invalid_max_version`. Before 0.26.0 each ended as `cli_unhandled_exception`. The `invalid_schema_version` hint names `fluid validate --list-versions`, the command that lists the versions.

```console
$ fluid validate contract.fluid.yaml --schema-version banana
❌ Validation error: invalid_schema_version
   version: banana
   error: Invalid FLUID version format: banana
   [ERR_INVALID_SCHEMA_VERSION]
   💡 Use a supported version (current line: 0.7.x) in fluidVersion or --schema-version
   💡 Run 'fluid validate --list-versions' to see the supported versions
```

### Where the schema comes from

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* A schema version that forge bundles is always validated against the bundled copy. The lookup order is the bundled schemas, then `~/.fluid/schema_cache`, then a fetch; the cache and the network serve only the versions forge does not bundle. A copy of a bundled version that an older install, another tool or a test left in the cache is not used: `fluid validate --show-schema` prints the bundled schema, and `fluid plan` accepts what the bundled schema allows. Such a copy used to be served for a day instead of the bundled one.

## Consumer checks (0.7.7)

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* For a contract of schema 0.7.7, `fluid validate` reads `consumers[]` with the `audience` (`internal` or `external`) and `clearance` (`public`, `internal`, `confidential` or `restricted`) a consumer states. The runtime checks behind them are in [Serving a consumer: `--consumer`](./profile.md#serving-a-consumer-consumer).

Errors, which fail the run:

- An `exposeIds` entry that names no expose of the contract. The finding names the consumer and the id, with the pointer of the entry, and its `fix` is `name an exposeId the contract declares`.
- An external consumer that names a restricted expose, which no tier of the table can serve it: `consumers[partner_portal]: the consumer is external and names exposes[members], which is restricted: no tier of it leaves the organisation; take it out of exposeIds, or make the consumer internal`.
- Two consumers with one name: `consumers[front_desk]: more than one consumer is named 'front_desk': which entry a run means cannot be told, so it is refused; give each consumer its own name`.
- An external consumer that names an expose with an unlabelled derived or summary column that inherits a restricted level from another table. The runtime refuses it, so validation does too.

Warnings, which `--strict` turns into a failure:

- An expose with a `scale`, `shift` or `permute` rule that holds a sensitive column no rule moves in every row. The warning names the expose and the unmoved columns. For an expose that is neither confidential nor restricted it says that those unmoved sensitive columns keep the distorted tier from serving an external consumer. For a confidential or restricted expose it gives the unmoved columns and its own reason. It is drawn with or without a `consumers` block, for any 0.7.7 contract that offers a distorted tier.
- A warning for each external consumer the expose is in scope of (its `exposeIds` is absent or lists the expose): a distorted tier is refused for that consumer, and the warning says whether the coarse tier serves it.
- A column whose stated sensitivity sits below the level of a sensitive column it derives from, when a consumer states an audience or a clearance. The warning names the column, its label and that level. A column that states a label that names no level draws the same warning.

A contract of `fluidVersion` 0.7.6 or older that sets `audience` or `clearance` is refused by `fluid validate` and `fluid plan`, with the advice to declare 0.7.7:

```text
consumers[0]: 'audience' (who a consumer is, relative to the data's owner) and 'clearance' (the classification a consumer is cleared to read) are fields of the 0.7.7 schema: set the contract's fluidVersion to 0.7.7 to use it
```

## Quiet output

`--quiet` is "errors only". *(since 0.56.0, [forge-cli #1546](https://github.com/Agenticstiger/forge-cli/pull/1546))* A run that stops because a contract or a bundle cannot be loaded prints one line on stderr, with what failed:

```console
$ fluid validate bad.yaml --quiet
❌ Validation error: contract_load_failed: $ref target not found: nope.yaml (resolved to /work/nope.yaml), at the document root in /work/bad.yaml
```

Without `--quiet` the same run also prints the `[ERR_CONTRACT_LOAD_FAILED]` line, the suggestions and the link.

A contract path that does not exist is named in the error: `❌ Contract file not found: missing.fluid.yaml`. Before 0.26.0 the message read `Contract file not found: None`.

## Governance binding checks (since 0.17.0)

`fluid generate iac`, `fluid plan` and `fluid apply` refuse a contract whose governance a cloud binding cannot apply. `fluid validate` runs the same derivations and reports each refusal at validation time, with the same message:

- **An unmapped or placeholder principal.** When a binding carries `binding.principals`, every principal the contract names for that expose must be mapped to a real identity, or to `[]` for "no identity on this cloud". Without the map, a principal on GCP that is a placeholder (a reserved top-level domain such as `.example`, or not an IAM member at all) is refused.
- **A column restriction nothing enforces.** On AWS, a `columnRestrictions` entry on a binding with no Lake Formation grants. On GCP, one on an expose with no reader to restrict.
- **A key reference for the wrong cloud.** A Cloud KMS key on an AWS binding, or an AWS key on a GCP binding.
- **Retention or encryption on a GCP target that is not a BigQuery table.** A Cloud Storage bucket, a Pub/Sub topic or Iceberg storage cannot carry `lifecycle.expire` or `binding.encryption.kms`.
- *(since 0.52.0, [forge-cli #1375](https://github.com/Agenticstiger/forge-cli/pull/1375))* **`policy.privacy.rowLevelPolicy` on an AWS or GCP expose.** No AWS or GCP emitter reads it, so the module used to be applied with exit `0` and the table was readable without the row-level restriction the contract promised. It is refused now, as on Databricks, and the message names `policy.authz.rowFilters`, which BigQuery (row access policies) and AWS Glue tables (Lake Formation data cells filters) enforce. An Iceberg table that Lakekeeper catalogs is left out, since a query engine enforces the policy there. The refusal's kind is `aws-governance-unmapped` or `gcp-governance-unmapped`.

- *(since 0.55.0, [forge-cli #1499](https://github.com/Agenticstiger/forge-cli/pull/1499))* **Two exposes on one Glue table**, or two database or table names that fold to one key of the module, where `governance.lakeFormation` is on one of the two or both: see [Two exposes on one table](../providers/aws.md#two-exposes-on-one-table).

- *(since 0.56.0, [forge-cli #1529](https://github.com/Agenticstiger/forge-cli/pull/1529))* **Two BigQuery tables whose restricted columns would get one policy tag**, such as the table `loans` in the dataset `a_b` and the table `b_loans` in the dataset `a`. Rename one of the tables.
- *(since 0.56.0, [forge-cli #1609](https://github.com/Agenticstiger/forge-cli/pull/1609))* **Two objects of one contract that would share an OpenTofu address**, such as the Snowflake tables `LENDING.RAW_LOANS` and `LENDING_RAW.LOANS` in one database. The check covers Snowflake databases, schemas, tables, views and warehouses, AWS Glue databases and tables, S3 buckets, Kinesis streams and Redshift external schemas, and Google Cloud Storage buckets, Pub/Sub topics and subscriptions. The message names both objects. If the two have been in the contract for a while, see [Upgrading](../upgrading.md) before you rename one.

The two errors in the example at the top of this page come from this check. A principal ending in `.example` fails on GCP until an overlay's `binding.principals` maps it to a real group, and `lifecycle.expire` on a Cloud Storage expose fails because only BigQuery tables apply it.

AWS has one warning of its own: `accessPolicy.grants` on a contract whose AWS binding declares no `governance.lakeFormation.grants`, where the access intent is not enforced.

*(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* Every platform has one more warning, for a grant whose `resources` is not `$.exposes[*]` or an expose by id, an empty list included. [`fluid policy compile`](./policy-compile.md#scoping-a-grant-to-exposes) binds such a grant to no expose, so nothing grants what it declares, and the warning names the grant. On GCP and Databricks it stands beside the emitter's refusal of the same scope. Through 0.50.1 a Snowflake, AWS or local contract with such a scope passed. For a Snowflake grant with `resources: []`, under `--strict`:

```text
✅ Valid FLUID contract (schema v0.7.6)
⚠️  1 warning(s)
Validation completed in 0.097s

Validation Warnings:
====================
 1. accessPolicy.grants[0] ('role:VISITOR') is scoped with an empty resources list, which does not name an expose by id or $.exposes[*], so fluid policy compile binds it to no expose and nothing grants what it declares. Name each expose it is for in resources (for example $.exposes[?(@.exposeId=='<id>')]), use $.exposes[*] for every expose, or drop resources to grant it on every expose.

❌ Validation failed: warnings treated as errors (--strict)
```

Without `--strict` it exits `0`; with it, `1`, so `fluid ship` stops on it. With `--format json`, the finding in `issues` has the code `ERR_CONTRACT_GRANT_SCOPE_UNREADABLE`.

Each message names its remedy. How the fields work, and what `fluid apply` emits for them on each cloud, is in [Governance](../advanced/governance.md), the [GCP provider](../providers/gcp.md) and the [AWS provider](../providers/aws.md).

## A continuous trigger on a batch build

*(since 0.22.0, [forge-cli #737](https://github.com/Agenticstiger/forge-cli/pull/737))* `trigger.type: continuous` (schema 0.7.6, see [Continuous builds](../concepts/builds-exposes-bindings.md#continuous-builds-trigger-type-continuous)) says the job's platform keeps it running, so no scheduler starts the build. On a build forge-cli runs as a batch run, which ends, `fluid validate` warns:

```text
✅ Valid FLUID contract (schema v0.7.6)
⚠️  1 warning(s)
Validation completed in 0.002s

Validation Warnings:
====================
 1. builds[0] (id 'customer360_build'): trigger.type continuous on engine 'dbt': forge-cli runs dbt builds as batch runs, which end, and its dbt runner refuses a continuous trigger: forge-cli never runs this build. Use trigger.type schedule or manual, or run the job on a platform that keeps it running.
```

Without `--strict` it exits `0`; with it, `1`. `--format json` lists it under `warnings`.

| Build | What forge-cli does with a continuous one | Warning |
| --- | --- | --- |
| `engine: dbt`, `dbt-<adapter>` or `python`, or any build the python runner takes: no engine, `spark`, `glue` or `custom` without a `runtime.platform` of its own, an ingestion engine without `pattern: acquisition` | Its runner refuses the trigger, so `fluid apply --mode amend-and-build` fails on the build (exit `1`) and nothing else runs it. | Yes |
| Inline SQL (`engine: sql`, or `pattern: embedded-logic` with `properties.sql`) on the local DuckDB engine or Snowflake, or a `duckdb`, `airbyte`, `meltano` or `dlt` acquisition | Runs only when `fluid apply` runs builds; no scheduler starts it. | Yes |
| A `kafka-connect` or `debezium` acquisition, `engine: flink`, or `properties.language: flink_sql` | The connector or job keeps running on its platform. *(since 0.27.0, [forge-cli #784](https://github.com/Agenticstiger/forge-cli/pull/784))* A 0.7.7 Flink build with `parameters.flink.management: operator` is deployed by forge-cli, which then leaves it running; see [Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md). | No |
| `engine: spark`, `glue` or `custom` with a `runtime.platform` other than `local`, or inline SQL on a platform with no embedded-SQL executor | forge-cli does not run it, so `fluid apply --mode amend-and-build` leaves it to that platform, as it does a Flink job that is not managed (0.7.6 and earlier), and records it as skipped with `reason: runs_outside_forge`. | No |

For a build of the last kind, `fluid apply --mode amend-and-build` prints:

```text
⏭️  Build 'ingest_events' - trigger.type continuous on engine 'spark': databricks keeps the job running, outside forge-cli; there is nothing for forge-cli to run.
```

The check runs on the contract file, on a bundle's resolved contract and, since 0.56.0, in [workspace mode](#validating-without-a-contract-path).

## An id the build phase refuses

*(since 0.27.0, [forge-cli #813](https://github.com/Agenticstiger/forge-cli/pull/813))* The build phase puts `id` and each `builds[].id` in directory names and generated code, so its rule is narrower than the schema's: an id must start with a letter or `_`, use only letters, digits, `_`, `.` and `-`, and be at most 128 characters. The schema also accepts a leading digit and any length. For a contract with `builds`, `fluid validate` warns about such an id:

```text
✅ Valid FLUID contract (schema v0.7.5)
⚠️  1 warning(s)
Validation completed in 0.003s

Validation Warnings:
====================
 1. contract.id '1orders' cannot be used by the build phase, which puts it in directory names and generated code, so it must start with a letter or underscore, use only letters, digits, '_', '.' and '-', and be at most 128 characters. fluid apply in a build mode (amend-and-build, replace-and-build) refuses this id before it applies anything. Rename it to fit.
```

Without `--strict` it exits `0`; with it, `1`. `--format json` lists it under `warnings`. The warning names the first id that fails, the one [`fluid apply` refuses](./apply.md#build-ids); after a rename, validate again for the next. A contract without `builds` is not checked. [`fluid plan`](./plan.md#notes) prints the same warning and still writes the plan.

The check runs on the contract file, on a bundle's resolved contract and, since 0.56.0, in [workspace mode](#validating-without-a-contract-path).

## A repeated build or expose id

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* Two builds that share a `builds[].id`, or two exposes that share an `exposeId`, are an error at the default `fluid validate`, also under `--strict`. A build's id names its run state, its result table and its schedule task, and an expose's id names its plan action and its output, so the second entry would replace the first one's. Each later use is reported at its own place, `builds[N].id` or `exposes[N].exposeId`, and names the first entry:

```text
 1. builds[1].id: the build id 'build_customers' is already used by builds[0]. The id names a build's run state, its result table and its schedule task, so the second build would replace the first one's output. Give each build its own id.
```

```text
 1. exposes[1].exposeId: the expose id 'customers' is already used by exposes[0]. The id names an expose's plan action and its output, so the second expose would replace the first one's. Give each expose its own id.
```

The check is the whole-contract step that `fluid validate`, `fluid plan` and `fluid apply` all run, so each stops with the same message and exit 1 (on a local product, `fluid plan` as `ERR_LOCAL_PLAN_VALIDATION_FAILED` and `fluid apply` as `ERR_APPLY_CONTRACT_INVALID`). `--format json` gives the findings the codes `ERR_CONTRACT_DUPLICATE_BUILD_ID` and `ERR_CONTRACT_DUPLICATE_EXPOSE_ID`. Through 0.45.0 `fluid validate` passed such a contract, also under `--strict`. `fluid plan` then stopped with `planner_failed` and `error: 'schedule_build_customers'` (`'provision_customers'` for two exposes), which never named the id, and `fluid apply` on the local provider deployed it.

A contract older than 0.7.6 merges an overlay's lists by position. A patch that names another entry's id then renames that entry, which can leave two builds with one id. That contract now fails validate, beside the `overlay_patch_retargeted` warning, when it is validated with `--env`:

```text
Validation Errors:
==================
 1. builds[1].id: the build id 'transform' is already used by builds[0]. The id names a build's run state, its result table and its schedule task, so the second build would replace the first one's output. Give each build its own id.

Validation Warnings:
====================
 1. overlay_patch_retargeted: in example.local_analytics_v1, the overlay's builds[0] names id transform but patches the base's builds[0], id ingest, because lists merge by position. Put the overlay's entries in the base's order, or set fluidVersion 0.7.6 or later to merge builds by id.
```

Set `fluidVersion: 0.7.6` or later, which merges builds by id, or write the overlay's entries in the base's order. Either passes validate again.

[`fluid diff --baseline`](./diff.md#contract-version-diff) accepts a baseline that repeats an id, so that the change that removes the repeat can be diffed against the contract that has it. The contract it compares must not repeat one: that stops with `ERR_DIFF_CONTRACT_INVALID`. The messages came from forge-cli `main`, on a local product with `build_customers` written twice, on one with the expose `customers` written twice, and on a 0.7.5 product with the overlay above.

## Schedules, SQL stages and dbt tables

*(since 0.56.0)* Three more findings:

- **A schedule or a timezone that cannot be read** is a warning, so `--strict` fails ([forge-cli #1560](https://github.com/Agenticstiger/forge-cli/pull/1560)). `fluid generate schedule` and `fluid export` exit `1` on it. Exposes bound to two clouds, projects or regions warn too, where `orchestration.tasks` need one ([forge-cli #1554](https://github.com/Agenticstiger/forge-cli/pull/1554)).
- **A SQL stage declared before a stage it depends on** is a note ([forge-cli #1525](https://github.com/Agenticstiger/forge-cli/pull/1525)). A later release numbers the SQL files of a multi-stage build in dependency order, so declare the stages in that order.
- **dbt and the declared table** ([forge-cli #1610](https://github.com/Agenticstiger/forge-cli/pull/1610)). Notes say which declared BigQuery table no generated model builds, and which table a dbt model would replace: one that another build writes, one that two builds write, or one that the model's own SQL reads. The check reads the contract only, so it does not know a model you added to the project yourself. For a build with a `repository` whose SQL is not in the contract, the note about tables no model builds says nothing: run `fluid generate transformation` to see it.

## A value that ends in a line break

*(since 0.27.0, [forge-cli #799](https://github.com/Agenticstiger/forge-cli/pull/799))* A YAML `|` block scalar keeps its final line break, so `id: |` followed by `bronze.orders` is the string `bronze.orders` plus a newline. JSON Schema reads `$` in a `pattern` as the end of the value, but the Python library that runs it also let `$` match just before a final newline, so `fluid validate` used to accept such a value under every bundled schema version, 0.7.1 to 0.7.7. It now refuses it at its path, and adds a hint when the line break is the only problem:

```text
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.6)
Validation completed in 0.002s

Validation Errors:
==================
 1. id: 'bronze.orders\n' does not match '^[A-Za-z0-9_][A-Za-z0-9_.-]*[A-Za-z0-9_]$|^[A-Za-z0-9_]$' (it ends in a line break, which a YAML | or > block keeps and |- or >- drops)
```

Write the value with `|-` or `>-`, which drops the final line break, or as a plain scalar (`id: bronze.orders`). The same check covers fragments and bundles, and the other JSON Schema checks (`fluid odcs validate`, `fluid validate-artifacts`, and the ODPS, OPDS and Ossie checks) carry the same hint *(since 0.27.0, [forge-cli #811](https://github.com/Agenticstiger/forge-cli/pull/811); the hint itself came with [forge-cli #799](https://github.com/Agenticstiger/forge-cli/pull/799))*. A `sink.catalogAuth` field gets no hint, because its value is never shown. The schemas themselves are unchanged.

*([forge-cli #797](https://github.com/Agenticstiger/forge-cli/pull/797), since 0.27.0)* The validators that are not JSON Schema (quality-check selectors, catalog and JDBC identifiers, project ids, row-filter names, Singer tap names and the like) refuse a trailing line break too, with their usual message; see [Upgrading](../upgrading.md#changes-in-0-27-0).

## Placeholders and starter values

*(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))*

After its other contract rules, `fluid validate` looks for values the schema accepts but a finished contract does not ship: an address nobody reads, a value an unedited template leaves, and a marker for work not done yet. Each one is a warning, so `fluid validate` passes and `--strict` fails, as on any warning. Here, on a contract `fluid forge --template starter` wrote and nobody has edited yet:

```bash
fluid validate contract.fluid.yaml --strict
```

```text
✅ Valid FLUID contract (schema v0.7.7)
⚠️  6 warning(s)
Validation completed in 0.175s

Validation Warnings:
====================
 1. description still holds the starter template's 'starter data product'. Describe this product.
 2. metadata.owner.team still holds the starter template's 'data-team'. Write the owning team's real name, never a guess.
 3. builds[0].properties.sql still holds the starter template's 'select 1 as id'. Write the product's real build, or delete builds if it has none.
 ...

❌ Validation failed: warnings treated as errors (--strict)
```

Each warning names its place and ends with what to write instead, so it reads the same to a person and to an agent. The three checks:

| Code | What it flags |
| --- | --- |
| `ERR_CONTRACT_PLACEHOLDER_EMAIL` | An address that reaches nobody, in a contact field: a key whose name says email, contact, owner, steward, oncall, maintainer, author, support, alert, notification or the like. The address is at a domain reserved for documentation (`example.com`, `example.org`, `example.net`, or a name under `.example`, `.test`, `.invalid` or `.localhost`, from RFC 2606 and RFC 6761), at a stand-in domain such as `company.com`, `yourcompany.com` or `mydomain.com`, or its mailbox is a no-reply one or a stand-in such as `test@`, `owner@`, `user@` or `john.doe@`. |
| `ERR_CONTRACT_TEMPLATE_RESIDUE` | Text an unedited template leaves, in any string value: the starter template's `starter-product`, `starter_table` and `SELECT 1 AS id`, the phrases of its description (`starter data product`, `minimal starter contract`) and of its semantic model (`starter template`), and the value `data-team` at `metadata.owner.team`, the owner team every `fluid forge --template` writes, and so does `fluid init --template csv-basics`. *(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))* `data-team` is read at that path only, with the same fix text. An alert route's `channel: data-team`, a tag or a label of that name does not warn, where in 0.38.0 and earlier any string that was exactly `data-team` did. The longer tokens above still match in any string. Case and runs of white space do not matter. A semantic model is reported once per expose, as a block. The warning quotes the starter's text, never the whole value. |
| `ERR_CONTRACT_PLACEHOLDER_VALUE` | `TODO`, `FIXME` or `TBD` written in capitals; `CHANGEME`, `REPLACEME` or `FILLMEIN` in any case, with or without `-` or `_` between the words; `lorem ipsum` in any case; or a `<...>` stand-in such as `<your-team>`. Each marker must be a word of its own: `TODO:` counts, `TODO_x` does not. |

What the checks leave alone:

- An access grant's principal, such as `group:analysts@northwind.example` in an `accessPolicy`, is not a contact field. The [governance binding checks](#governance-binding-checks-since-0-17-0) judge principals.
- The email check reads only an address that stands on its own, and skips a value with `://` in it, so a URI's `user:password@host` is never read as an address. No check reads a `catalogAuth` block.
- `array<string>` (a type), `<=` (an operator), an HTML tag such as `<b>`, and a `<verb>` inside a markdown code span are not stand-ins. A lower-case `todo` is a word, not a marker.
- *(since 0.52.0, [forge-cli #1393](https://github.com/Agenticstiger/forge-cli/pull/1393))* A key template in prose is not a stand-in. `Keys look like EDG-<site_id>-<yyyymmdd>.` in a `description`, `businessDefinition`, `doc` or `docMd` describes how a column's values are built, so `fluid validate --strict` passes it. A template needs literal text next to a slot, joined by letters, digits, `-`, `_` or `.` (`EDG-<site_id>`, `<site_id>.csv`); quotes, brackets, spaces and stops around the text do not join. Only those four prose fields are read this way. A bare `<site_id>-<yyyymmdd>`, `<your-team>`, `https://<your-host>/api` and `key=<value>` in a description are still reported with `ERR_CONTRACT_PLACEHOLDER_VALUE`, and so is a slot joined to text in any other field, such as `<your-bucket>-prod` in a binding's `location`. Through 0.51.x, `Keys look like EDG-<site_id>-<yyyymmdd>.` in a description failed `--strict` with the finding `contract_placeholder_value` (`ERR_CONTRACT_PLACEHOLDER_VALUE`).
- In code, that is under a key such as `sql`, `query`, `expr`, `filter` or `pattern`, a string literal is data: `WHERE status = 'TODO'` is not flagged, while a `-- TODO` comment is. A `<` there is an operator, so code is not checked for `<...>`.

The fix for a placeholder email is the owning team's real address, or no address: `metadata.owner.email` is optional. The CLI cannot tell a made-up address from a real one, so it flags only the shapes that reach nobody, and an invented address that looks real still passes. An agent should take the address from the request, and leave the key out when the request gives none.

*(since 0.31.0, [forge-cli #928](https://github.com/Agenticstiger/forge-cli/pull/928))* The templates bundled for `fluid init` and the forge-cli repository's examples carry no stand-in owner email, so they pass `--strict` as shipped (five legacy-shape examples that fail plain `fluid validate` aside). The scaffolds (`fluid init`, `fluid market --instantiate`, `fluid forge --template`, `fluid product-new` and the `fluid import` workflows) leave the email out rather than write a stand-in; `--owner-email` gives one to `fluid init --blueprint` and `--discover`. Through 0.30.1, a contract scaffolded from a template (`fluid init --quickstart`, `fluid init --template`, `fluid forge --template`) keeps the template's placeholder owner email until you replace it, and `fluid init --template csv-basics` writes the `data-team` owner team.

The starter's own values still warn on purpose, as the values to replace: the `data-team` owner team (`metadata.owner.team`) that the forge templates write, and the starter template's description, SQL and table name. Until you replace them the contract fails `--strict`, and so does stage 2 of a [generated CI pipeline](../advanced/operating-in-ci.md#the-jenkins-pipeline-stages-1-11), which runs `fluid validate` on the bundle with `--strict` (on Jenkins while the `VALIDATE_STRICT` parameter is on, its default).

## What an SDP does not do

*(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))*

An SDP (source-aligned, Bronze) reads one source as it is: it combines nothing and consumes no other data product. Two warnings follow from that classification alone, whichever field declares it, `metadata.productType: SDP` or `metadata.layer: Bronze`:

| Code | When | Fix |
| --- | --- | --- |
| `ERR_CONTRACT_SDP_JOINS` | An inline SQL build (`builds[].properties.sql`) joins. A `JOIN` in a comment or a string literal does not count, and neither does a join that only unpacks one row's nested values (`JOIN LATERAL`, `JOIN UNNEST`, `JOIN FLATTEN`, ...). | If the product combines sources, it is an ADP: set `metadata.productType: ADP` and `metadata.layer: Silver`. Otherwise read the one source without the join. |
| `ERR_CONTRACT_SDP_CONSUMES_PRODUCTS` | A `consumes[]` entry names a product the workspace cannot resolve, or one whose contract declares no product type. In 0.30.1 and earlier this was not a warning, and the contract validated clean. | If the product builds on that product, classify it ADP (Silver). Otherwise delete the entry. |

```text
Validation Warnings:
====================
 1. consumes[0]: an SDP (Bronze) reads source systems, never other data products, so it cannot consume 'crm.customers'. If this product builds on 'crm.customers', set metadata.productType to ADP and metadata.layer to Silver; otherwise delete the entry.
 ...
 4. builds[0].properties.sql: an SDP (Bronze) reads one source as it is, with no joins or business logic, but this build joins. If the product combines sources, set metadata.productType to ADP and metadata.layer to Silver; otherwise read the one source without the join.
```

An upstream whose product type the workspace can read is judged by the composition rule, as before: an SDP that consumes it fails validation with `ERR_CONTRACT_COMPOSITION_VIOLATION`. For an ADP or a CDP, an upstream the workspace cannot resolve is still not a warning, because such a product may consume a product of another workspace or catalog.

## Findings at the line that wrote them

*(since 0.33.0, [forge-cli #969](https://github.com/Agenticstiger/forge-cli/pull/969))*

A contract composed from `$ref` fragments and an `--env` overlay reports most findings as a path into the composed document, which is not a place anyone wrote. With `--diagnostics`, each finding carries the file, line and column that wrote the value. It also carries the related place in the root contract (the key whose `$ref` brought a fragment in, or the base value an overlay patched), and the product, environment and expose or consume it sits under.

```bash
fluid validate contract.fluid.yaml --diagnostics
```

This contract's root points at `fragments/customers.yaml`, which spells a column type `strng`. The text output is one `file:line:col: severity CODE: message` line for each finding, with the related place beneath it:

```text
fragments/customers.yaml:14:21: error ERR_CONTRACT_SCHEMA_NO_VARIANT: exposes[0].contract.schema[1].type: 'strng' is not valid under any of the given schemas
  related: contract.fluid.yaml:12:5: exposes[0] in the root contract
fragments/customers.yaml:1:1: error ERR_CONTRACT_GCP_BINDING: expose 'customers': BigQuery cannot hold its columns as declared: 'email' is declared 'strng', which the BigQuery emitter does not map. Column 'email': Declare a FLUID column type such as string, integer, bigint, numeric, double, boolean, date, timestamp or json.
  related: contract.fluid.yaml:12:5: exposes[0] in the root contract
```

`--format json` adds a `diagnostics` block after the keys it always had. Each item has the code, severity, message, the JSON pointer `path`, `location` (`file`, `line`, `column`), `related`, `product`, `environment`, `port`, a `fix` written in words, and a `docs_url`:

```json
"diagnostics": {
  "version": "1.0",
  "items": [
    {
      "code": "ERR_CONTRACT_SCHEMA_NO_VARIANT",
      "severity": "error",
      "path": "/exposes/0/contract/schema/1/type",
      "location": {"file": "fragments/customers.yaml", "line": 14, "column": 21},
      "related": [
        {"location": {"file": "contract.fluid.yaml", "line": 12, "column": 5},
         "message": "exposes[0] in the root contract"}
      ],
      "product": "demo.customers",
      "environment": null,
      "port": "customers",
      ...
    }
  ]
}
```

A minor version only adds fields. `fluid_build.diagnostics.DiagnosticReport.from_dict` reads any `1.x` document and ignores keys it does not know. No diagnostic carries a fix a tool could apply, a source snippet or a credential: `fix` is advice, not an edit. Without the flags, the text and JSON output are unchanged.

### SARIF for code scanning

```bash
fluid validate contract.fluid.yaml --format sarif > validate.sarif
```

`--format sarif` writes a SARIF 2.1.0 log, the format GitHub code scanning and other review tools read. *(since 0.46.0, [forge-cli #1241](https://github.com/Agenticstiger/forge-cli/pull/1241))* Its strings, like those of `--format json`, are masked one by one, so a password in a URL a message quotes is masked and the log still parses: see [Passwords in a URL](../advanced/production-troubleshooting.md#passwords-in-a-url). It has one rule for each finding code, locations relative to the directory you run validate in (`%SRCROOT%`; run it from the repository root for code scanning), the related place as a related location, and a fingerprint (`partialFingerprints`) that does not move when the finding's line does. A contract that cannot be loaded still gets a log, with that failure in it (`ERR_CONTRACT_LOAD_FAILED`).

```text
{"ruleId": "ERR_CONTRACT_SCHEMA_NO_VARIANT", "level": "error",
 "locations": [{"physicalLocation": {
   "artifactLocation": {"uri": "fragments/customers.yaml", "uriBaseId": "%SRCROOT%"},
   "region": {"startLine": 14, "startColumn": 21}}}],
 "relatedLocations": [{"id": 1, "physicalLocation": {
   "artifactLocation": {"uri": "contract.fluid.yaml", "uriBaseId": "%SRCROOT%"},
   "region": {"startLine": 12, "startColumn": 5}},
   "message": {"text": "exposes[0] in the root contract"}}], ...}
```

The exit code is the one validate always had: `1` when the contract has an error, so the log and the gate come from one run.

**Limits.** A bundle, or a run with no contract argument inside a workspace, refuses both flags with `diagnostics_scope_unsupported` (exit `1`): validate each contract file on its own. `--format sarif` also refuses `--list-versions` and `--show-schema`, whose text would end the log.

## Finding codes and `issues`

*(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))*

`errors`, `warnings` and `notes` give each finding as a sentence. With `--format json`, a run with at least one finding also prints `issues`: every error, then every warning, then every note, each with a code, a place and a fix, so a script or an agent can act on a finding without parsing its sentence. The three lists keep the same strings, and a contract with no finding prints the document it always printed, with no `issues` key. The text output does not show the codes.

```bash
fluid validate contract.fluid.yaml --format json
```

```json
{
  "valid": false,
  "schema_version": "0.7.6",
  "errors": [
    "exposes[0].binding: Additional properties are not allowed ('formatt' was unexpected)",
    "exposes[0].binding: 'format' is a required property"
  ],
  "warnings": [],
  "issues": [
    {
      "severity": "error",
      "code": "ERR_CONTRACT_SCHEMA_UNKNOWN_FIELD",
      "pointer": "/exposes/0/binding/formatt",
      "message": "exposes[0].binding: Additional properties are not allowed ('formatt' was unexpected)",
      "fix": "Delete or rename the property the message names: the object at the pointer does not take it. Check its spelling and nesting against the schema: fluid validate <contract> --show-schema.",
      "example": "# exposes[].binding\nplatform: local\nformat: parquet\nlocation:\n  path: runtime/out/orders_raw.parquet\n",
      "docs_url": "https://agenticstiger.github.io/forge_docs/cli/validate.html"
    },
    {
      "severity": "error",
      "code": "ERR_CONTRACT_SCHEMA_REQUIRED",
      "pointer": "/exposes/0/binding",
      "message": "exposes[0].binding: 'format' is a required property",
      "fix": "Add the property the message names to the object at the pointer: the schema requires it there. fluid validate <contract> --show-schema prints the schema, with the required properties of each object.",
      "example": "# exposes[].binding\nplatform: local\nformat: parquet\nlocation:\n  path: runtime/out/orders_raw.parquet\n",
      "docs_url": "https://agenticstiger.github.io/forge_docs/cli/validate.html"
    }
  ],
  "validation_time": 0.0023949146270751953
}
```

| Key | Value |
| --- | --- |
| `severity` | `error`, `warning` or `note`: the list the finding is in. |
| `code` | A stable `ERR_*` code from the CLI's error catalog: `ERR_` and the check's event name in capitals, as on [Error codes](../advanced/error-codes.md). Match on it rather than on `message`, whose wording can change. |
| `pointer` | An RFC 6901 JSON pointer into the contract: the place the message names, or else the block the check reads. `""` is the whole contract. For a property the object does not take (`additionalProperties`, or a `not` that rules out a key), it points at that property (`/exposes/0/binding/formatt` above). In a contract split into fragments, it is the place in the composed contract, and the message starts with the fragment's file and line. |
| `message` | The same text as in `errors`, `warnings` or `notes`. |
| `fix` | What to change: the fix the check gives for this place, or else the catalog's advice for the code. |
| `example` | A minimal example of the fix: YAML to write, or a command to run. A schema error gets the example of the block its pointer is in (a binding, a column, a build, ...); when that block is not the whole contract, the example's first line names it (`# exposes[].binding` above). |
| `docs_url` | The page that explains the code: this page, except for the codes noted under [Other codes](#other-codes). |

The [Claude Code validate hook](./scaffold-ide.md#the-claude-code-validate-hook) reads `issues`, and shows the agent each finding with its code, pointer and fix. A [bundle](#validating-a-bundle-tgz) report's `issues` is a list of its own, with other keys; its `CONTRACT-RULE` findings carry the code as `rule`, with the same `pointer`, `fix`, `example` and `docs_url`.

### Schema errors

A JSON Schema error's code names the keyword that failed:

| Code | What failed (keyword) |
| --- | --- |
| `ERR_CONTRACT_SCHEMA_REQUIRED` | A required property is missing (`required`, `dependentRequired`, `dependencies`). The pointer is the object that needs it. |
| `ERR_CONTRACT_SCHEMA_UNKNOWN_FIELD` | A property the object does not take (`additionalProperties`, `unevaluatedProperties`, `propertyNames`). For `additionalProperties` the pointer is that property; otherwise it is the object. |
| `ERR_CONTRACT_SCHEMA_TYPE` | A value of the wrong type (`type`). |
| `ERR_CONTRACT_SCHEMA_ENUM` | A value that is not one of the allowed ones (`enum`, `const`). Case matters. |
| `ERR_CONTRACT_SCHEMA_PATTERN` | A value that does not match its pattern (`pattern`), such as [one that ends in a line break](#a-value-that-ends-in-a-line-break). |
| `ERR_CONTRACT_SCHEMA_FORMAT` | A value that is not in its format (`format`), such as an email address, a date-time or a URI. |
| `ERR_CONTRACT_SCHEMA_NO_VARIANT` | A value that matches none of the shapes allowed there (`oneOf`, `anyOf`). |
| `ERR_CONTRACT_SCHEMA_NOT_ALLOWED` | A property the object does not take, often because another property chose a variant without it (`not`). When the `not` rules out a key, the pointer is that key. |
| `ERR_CONTRACT_SCHEMA_BOUNDS` | A limit: a minimum or maximum, a multiple, a length, a number of items or of properties, items that must be unique, or how many items must match `contains`. |
| `ERR_CONTRACT_SCHEMA_INVALID` | Any other schema rule. |

### Contract rules

Each of the other checks has one code, whatever its message says:

| Code | The check |
| --- | --- |
| `ERR_CONTRACT_PLACEHOLDER_EMAIL`, `ERR_CONTRACT_TEMPLATE_RESIDUE`, `ERR_CONTRACT_PLACEHOLDER_VALUE` | [Placeholders and starter values](#placeholders-and-starter-values) |
| `ERR_CONTRACT_SDP_JOINS`, `ERR_CONTRACT_SDP_CONSUMES_PRODUCTS` | [What an SDP does not do](#what-an-sdp-does-not-do) |
| `ERR_CONTRACT_COMPOSITION_VIOLATION` | A `consumes[]` upstream of a product type this product does not accept |
| `ERR_CONTRACT_PRODUCT_TYPE_INCONSISTENT` | `metadata.productType` and `metadata.layer`: values that disagree, or a value that is neither |
| `ERR_CONTRACT_DUPLICATE_ID` | Two exposes with one `contract.id` |
| `ERR_CONTRACT_DUPLICATE_BUILD_ID`, `ERR_CONTRACT_DUPLICATE_EXPOSE_ID` | *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* Two builds with one `builds[].id`, or two exposes with one `exposeId` ([A repeated build or expose id](#a-repeated-build-or-expose-id)) |
| `ERR_CONTRACT_REFERENCE_OUTSIDE_SCOPE` | *(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* A warning (event `contract_reference_outside_scope`) for a `labels.references` that a rule reads on the local or Databricks platform, naming a product that is not this contract's own, not in its `consumes[]` and not in the operator's `FLUID_QUALITY_REFERENCE_ALLOWLIST`: `fluid test` reports the rule as not executed ([Reference rules on the local provider](./test.md#reference-rules-on-the-local-provider)) |
| `ERR_CONTRACT_GRANT_SCOPE_UNREADABLE` | *(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* A warning (event `contract_grant_scope_unreadable`) for an `accessPolicy.grants[]` entry whose `resources` names no expose it can read ([Governance binding checks](#governance-binding-checks-since-0-17-0)) |
| `ERR_CONTRACT_SOVEREIGNTY` | `sovereignty` against the regions the bindings resolve to |
| `ERR_CONTRACT_AGENT_POLICY` | `exposes[].policy.agentPolicy` |
| `ERR_CONTRACT_GOVERNANCE` | [Governance binding checks](#governance-binding-checks-since-0-17-0) |
| `ERR_CONTRACT_READER_OPTION_NOT_READ` | *(since 0.60.0, not released yet)* A warning (event `contract_reader_option_not_read`) for an entry of `source.reader.options` that nothing reads ([Reader options that nothing reads](../advanced/source-aligned-acquisition.md#reader-options-that-nothing-reads)) |
| `ERR_CONTRACT_COMPUTE_CLASS` | *(since 0.54.0, [forge-cli #1464](https://github.com/Agenticstiger/forge-cli/pull/1464))* A `computeClass` that `fluid.compute.yaml` cannot answer ([What `fluid validate` checks](./compute.md#what-fluid-validate-checks)) |
| `ERR_CONTRACT_SEMANTIC_VIEW` | *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* A note, never a failure: a Snowflake expose whose `semantics` get no semantic view ([Semantics a semantic view cannot hold](#semantics-a-semantic-view-cannot-hold)) |
| `ERR_CONTRACT_ICEBERG_SINK` | A streaming Iceberg sink ([Iceberg catalog checks](#iceberg-catalog-checks)) |
| `ERR_CONTRACT_ICEBERG_BINDING` | [Iceberg prerequisite checks](#iceberg-prerequisite-checks-since-0-14-0) |
| `ERR_CONTRACT_GCP_BINDING` | [GCP binding checks](#gcp-binding-checks-since-0-15-0) |
| `ERR_CONTRACT_CONFLUENT_BINDING` | A Confluent Tableflow binding |
| `ERR_CONTRACT_DATABRICKS_BINDING` | A Databricks binding |
| `ERR_CONTRACT_DATABRICKS_ENVIRONMENT`, `ERR_CONTRACT_DBT_PROJECT_NOT_CHECKED` | *(since 0.59.0)* Warnings for [what the machine lacks](#what-the-machine-lacks) |
| `ERR_CONTRACT_DBT_COLUMN_TYPE` | *(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* A column of a dbt build whose type the build's adapter has no native type for ([Column types in a dbt project](./generate.md#column-types-in-a-dbt-project)) |
| `ERR_CONTRACT_DBT_RUNTIME_PLATFORM` | *(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* A dbt build that writes a Databricks table and sets no `execution.runtime.platform` ([dbt builds as jobs](../providers/databricks.md#dbt-builds-as-jobs)) |
| `ERR_CONTRACT_DQ_RULE_NOT_EXECUTED` | *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A data quality rule that `fluid test` reports as not executed whatever the data holds: a uniqueness rule that lists a column twice, leaves a name empty or names a column the expose does not declare, or a freshness rule that lists several columns ([Uniqueness over several columns](./test.md#uniqueness-over-several-columns)). *(since 0.47.0, [forge-cli #1244](https://github.com/Agenticstiger/forge-cli/pull/1244))* Also an `anomaly_detection` rule over several columns, and an `accuracy` rule, or an `anomaly_detection` rule over one column, over a column the schema declares as text, date, time, timestamp, boolean or binary, or with an empty element, or a part that is not a plain column name, in its list ([Rules that are not executed](./test.md#rules-that-are-not-executed)). A warning for a rule of severity `error` or `critical`, and a note for `warn` or `info` |
| `ERR_CONTRACT_VECTOR_BINDING` | A pgvector binding |
| `ERR_CONTRACT_STREAMING_TYPES` | A nested column type (`fields`, `element`, `key`, `value`) |
| `ERR_CONTRACT_MANAGED_FLINK` | A managed Flink build ([Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md)) |
| `ERR_CONTRACT_CONTINUOUS_TRIGGER` | [A continuous trigger on a batch build](#a-continuous-trigger-on-a-batch-build) |
| `ERR_CONTRACT_BUILD_ID` | [An id the build phase refuses](#an-id-the-build-phase-refuses) |
| `ERR_CONTRACT_PACKAGING` | The `packaging` block |
| `ERR_CONTRACT_SEMANTICS` | A semantic model: a measure written as an aggregate (`SUM(amount)` where `agg: sum` already sums), names that clash in dbt MetricFlow ([Names dbt MetricFlow holds once](../concepts/semantic-layer.md#names-dbt-metricflow-holds-once)), a relationship or a validity window |
| `ERR_CONTRACT_OVERLAY` | An overlay patch that lands on another entry ([`--env` and environment overlays](#env-and-environment-overlays)) |
| `ERR_CONTRACT_OVERLAY_MISSING` | *(since 0.56.0)* An `--env` that is none of the contract's environments |
| `ERR_CONTRACT_IMAGE_SIGNATURE_NOT_CHECKED`, `ERR_CONTRACT_BUCKET_IS_AN_ADDRESS`, `ERR_CONTRACT_CONNECTOR_NAME_CLASH` | *(since 0.56.0)* [Declarations refused since 0.56.0](#declarations-refused-since-0-56-0) |
| `ERR_CONTRACT_UNSCHEDULED_PROVIDER_ACTION`, `ERR_CONTRACT_SQL_STAGE_ORDER`, `ERR_CONTRACT_DBT_TABLE` | *(since 0.56.0)* [Schedules, SQL stages and dbt tables](#schedules-sql-stages-and-dbt-tables). The first is for a root `providerActions` that no schedule holds. |
| `ERR_CONTRACT_EXTENSION` | A validator a plugin registered for a `contract.extensions` key |
| `ERR_CONTRACT_VALIDATOR_FINDING` | A `Validator` plugin ([custom validators](#extension-point-custom-validators)) |

*(since 0.50.2, [forge-cli #1314](https://github.com/Agenticstiger/forge-cli/pull/1314))* A reference to a product outside the contract's scope passes validation and draws a warning, so `--strict` exits `1` on it. It warns with or without a workspace:

```text
✅ Valid FLUID contract (schema v0.7.6)
⚠️  1 warning(s)
Validation completed in ...

Validation Warnings:
====================
 1. exposes[0] column 'book_id': the reference 'library.books_v1.book_id' reads a product outside this contract's scope, so `fluid test` reports its rule as not executed: library.books_v1 is not this product and consumes[] does not list it (list it in consumes[], or, as the operator, in FLUID_QUALITY_REFERENCE_ALLOWLIST)
```

### Other codes

- `ERR_CONTRACT_CHECK_FAILED`: a check crashed, so the contract was not checked for what that check covers. It is an error when the check that crashed reports errors (the Iceberg sink, Confluent, Iceberg binding and Databricks checks, and, *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* the governance check), and a warning when the check only warns (the continuous-trigger, build-id and authoring checks). Run `fluid validate <contract> --verbose`, and report the error with the contract. *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* The governance check, which refuses the grants, masks and row filters a target cannot apply, used to log its own crash only with `--verbose` and report the contract valid with none of that checked. Its crash is now an error that names the exception's class (never its message, which could quote the contract) and says the governance the contract declares was not checked, so the contract is not reported valid. A contract that already has schema errors gets no such error: its schema errors are the fix. *(since 0.54.0, [forge-cli #1483](https://github.com/Agenticstiger/forge-cli/pull/1483))* The AWS plan check is one of these: on a contract with no schema error, `The AWS plan check stopped with <error class>` is an error, and `fluid validate` exits `1`. A missing boto3, AWS account, credentials or network does not cause it.
  *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* The Glue table layout, GCP binding, vector binding, packaging, metadata consistency, semantic model and composition rule checks report a crash as an error too. Through 0.55.0 it was logged with `--verbose` only, and the contract could be reported valid.
- `ERR_CONTRACT_FINDING`: a finding that no check gave a code of its own.
- Seven findings keep the code the catalog already had for the same failure: `ERR_CONTRACT_FILE_NOT_FOUND`, `ERR_CONTRACT_LOAD_FAILED`, `ERR_CONTRACT_VERSION_UNSUPPORTED`, `ERR_INVALID_SCHEMA_VERSION`, `ERR_SCHEMA_NOT_AVAILABLE`, `ERR_VALIDATION_ERROR` and `ERR_OPTIONAL_DEPENDENCY_MISSING`. Their `docs_url` is the page the [route table](../advanced/error-codes.md#where-the-links-land) gives them, and the `docs_url` of `ERR_CONTRACT_SOVEREIGNTY` is [Sovereignty](../concepts/sovereignty.md).

That makes 45 codes a finding can carry, each with a fix and an example.

*(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* The two dbt checks in the table above add `ERR_CONTRACT_DBT_COLUMN_TYPE` and `ERR_CONTRACT_DBT_RUNTIME_PLATFORM` to those. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* `ERR_CONTRACT_DUPLICATE_BUILD_ID` and `ERR_CONTRACT_DUPLICATE_EXPOSE_ID` add two more, and `ERR_CONTRACT_DQ_RULE_NOT_EXECUTED` a third. *(since 0.54.0, [forge-cli #1464](https://github.com/Agenticstiger/forge-cli/pull/1464))* `ERR_CONTRACT_COMPUTE_CLASS` is one more, and *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* `ERR_CONTRACT_SEMANTIC_VIEW` another. *(since 0.56.0)* The seven codes of that release in the table above add to those.

## Validating a bundle (`.tgz`)

Pass a bundle built with `fluid bundle --format tgz` and `fluid validate` checks the bundle itself and the contract inside it:

```bash
fluid validate runtime/bundle.tgz
```

```text
✅ Bundle pass: /path/to/proj/runtime/bundle.tgz
   digest: sha256:c86cb86ccfd50fc12f934c329db845b4248d1ed6a9074aab5195b6879ebecae0
   issues: 0 total (0 error, 0 warning, 0 info)
```

What it checks:

- **The manifest.** The recorded hash of each file must match the bundle. A mismatch is a single `MANIFEST-TAMPER` error, and nothing else is checked.
- **The files in the bundle.** The resolved contract against the JSON Schema, SQL fragments with a SQL parser, and OpenAPI fragments with an OpenAPI validator. When the SQL parser or the OpenAPI validator is not installed, those fragments are reported as an info (an error under `--strict`) instead of being checked.
- **The contract rules.** The resolved contract goes through the same rules a contract file does: sovereignty, agent policy, binding prerequisites, packaging, semantics, composition and plugin validators. Each finding is reported with code `CONTRACT-RULE`. *(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))* So are the [placeholder and starter-value checks](#placeholders-and-starter-values) and the [SDP checks](#what-an-sdp-does-not-do), and each `CONTRACT-RULE` finding also carries its `ERR_*` code as `rule`, with `pointer`, `fix`, `example` and `docs_url`, as in [`issues`](#finding-codes-and-issues).
- **The other checks of the contract file.** *(since 0.47.0, [forge-cli #1247](https://github.com/Agenticstiger/forge-cli/pull/1247))* A bundle also reports what `fluid validate` reports for the contract file beyond the schema and those rules, with the same text, as `CONTRACT-RULE` findings: [quality rules that are not executed](./test.md#rules-that-are-not-executed) (a warning for `error` and `critical`, an `info` for `warn` and `info`), a repeated `exposes[].exposeId` or `builds[].id`, nested column types the streaming type model refuses, the errors and warnings of the [managed Flink lane](../advanced/managed-flink-iceberg.md), and a `fluidVersion` before 0.7. `--min-version` and `--max-version` apply to a bundle too, and the bundle's contract is read as a file is: an aliased value such as `binding.format: iceberg_table` is accepted, and a legacy `build:` is read as `builds`. Through 0.46.0, `fluid validate <bundle> --strict` passed these findings (a version before 0.7 when forge could fetch its schema, as for 0.5.7), so stage 2 of [`fluid ship`](./ship.md#what-stage-2-stops-on) and of a generated pipeline passed contracts that `fluid validate --strict` refuses. It also refused an aliased value that the file accepts, and ignored the two version options.
- **The environment.** `--env` must match the environment the bundle was built for.
- **The dbt projects.** *(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))* One finding per project the bundle packs under `sources/dbt/<build id>/`. It is an `info`, `DBT-PROJECT-BOUND`, that says how many files the bundle binds and that `fluid validate` does not parse dbt's Jinja SQL, so run `dbt parse` on the project in CI. A project that no dbt build of the bundled contract runs (`DBT-PROJECT-ORPHAN`), or that has no `dbt_project.yml` (`DBT-PROJECT-INCOMPLETE`), is a warning, because `fluid apply` refuses both. See [The dbt project of a dbt build](./bundle.md#the-dbt-project-of-a-dbt-build).
- **The overlay warnings.** *(since 0.22.0, [forge-cli #735](https://github.com/Agenticstiger/forge-cli/pull/735))* An overlay patch that `fluid bundle --env` merged onto another entry is recorded in the manifest and reported as a warning, `OVERLAY-WARNING`, so `--strict` fails on it. A bundle is never re-overlaid, so the record is how validate sees it.

A bundle is never re-overlaid, so a mismatched `--env` is an error, `BUNDLE-ENV-MISMATCH`, and exits `1`:

```bash
fluid validate runtime/bundle.tgz --env prod
```

```text
❌ Bundle fail: /path/to/proj/runtime/bundle.tgz
   digest: sha256:c86cb86ccfd50fc12f934c329db845b4248d1ed6a9074aab5195b6879ebecae0
   issues: 1 total (1 error, 0 warning, 0 info)
   [error] bundle-env: MANIFEST.json: the bundle was built for env 'dev' but this stage was asked for env 'prod'. A bundle is never re-overlaid; rebuild it with `fluid bundle <contract> --env prod --format tgz`, or pass the env it was built for.
```

A bundle built from the governance example above fails on its contract rules, the same two errors as validating the file:

```text
❌ Bundle fail: /path/to/gov.tgz
   digest: sha256:f90911539a301cc3e358ce272e57836d80bac2c93aeb52e85851787bce58f2f3
   issues: 2 total (2 error, 0 warning, 0 info)
   [error] contract: contract.resolved.yaml: exposes[customers] accessPolicy: principal 'group:analysts@northwind.example' resolves to ...
   [error] contract: contract.resolved.yaml: exposes[exports] is a GCP gcs_bucket binding and declares lifecycle.expire, ...
```

A [validation note](#validation-notes) in a bundle is a `CONTRACT-RULE` issue with severity `info`, and the bundle still passes, under `--strict` too. The text output prints it as an `[info] contract:` line. The bundle below packs a Databricks contract whose table a dbt build writes (the `DBT-PROJECT-BOUND` info is the other of the two issues; a passing bundle lists it only under `--verbose`):

```text
✅ Bundle pass: /path/to/n.tgz
   digest: sha256:9c39da16fc5fcc1e1a2edb6a8496f1156fd5ab47be2d85d65ef1b23d1e851e23
   issues: 2 total (0 error, 0 warning, 2 info)
   [info] contract: contract.resolved.yaml: exposes[0] (books) is written by dbt, whose CREATE OR REPLACE sets the table and column comments: Unity Catalog shows the dbt model's descriptions (with persist_docs), not the contract's, so fluid apply sets none.
```

With `--format json`, that issue has `"severity": "info"`, `"code": "CONTRACT-RULE"` and the rule's own code under `rule` (`ERR_CONTRACT_DATABRICKS_BINDING` here).

A bundle built with `--env prod` from the 0.7.5 contract in [`--env` and environment overlays](#env-and-environment-overlays), whose overlay patches the wrong build, fails under `--strict`:

```bash
fluid validate runtime/bundle.tgz --env prod --strict
```

```text
❌ Bundle fail: /path/to/proj/runtime/bundle.tgz
   digest: sha256:6238f9c15525142e3b67ff343171cf10631c0e5f85504608bec05ad8e2380db7
   issues: 1 total (0 error, 1 warning, 0 info)
   [warning] overlay: MANIFEST.json: overlay_patch_retargeted: in network.service-instances, the overlay's builds[1] names id transform but patches the base's builds[1], id ingest, because lists merge by position. Put the overlay's entries in the base's order, or set fluidVersion 0.7.6 or later to merge builds by id.
❌ Validation failed: warnings treated as errors (--strict)
```

*(since 0.22.0, [forge-cli #735](https://github.com/Agenticstiger/forge-cli/pull/735))* Without `--strict` the same bundle passes and still lists the warning: a bundle that passes lists its warnings, not only their count. `--quiet`, which printed nothing for a bundle, prints each error as `ERROR: <finding>`, a recorded overlay warning as `WARNING: <finding>`, and under `--strict` each warning as `ERROR (--strict): <finding>`.

`--report PATH` writes the full structured report as JSON, on pass and on fail, so a CI job can upload it as an artifact. The report has `bundleDigest`, `input`, `strict`, `status`, `summary` and `issues[]`; each issue carries `file`, `validator`, `severity`, `message` and a `code`. *(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))* A `CONTRACT-RULE` issue also carries `rule`, `pointer`, `fix`, `example` and `docs_url`:

```json
{
  "file": "contract.resolved.yaml",
  "validator": "contract",
  "severity": "warning",
  "message": "metadata.owner.email: 'owner@example.com' is a placeholder address: example.com is reserved for documentation (RFC 2606), so no mailbox is at it. Use the owning team's real address, never a guess; if there is none, delete the key (it is optional).",
  "code": "CONTRACT-RULE",
  "rule": "ERR_CONTRACT_PLACEHOLDER_EMAIL",
  "pointer": "/metadata/owner/email",
  "fix": "Use the owning team's real address, never a guess; if there is none, delete the key (it is optional).",
  "example": "metadata:\n  owner:\n    team: sales-data\n",
  "docs_url": "https://agenticstiger.github.io/forge_docs/cli/validate.html"
}
```

The `BUNDLE-ENV-MISMATCH` finding is written to the report like any other. *(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* `--report` also writes a file for a contract file and for a workspace.

*(since 0.56.0, [forge-cli #1574](https://github.com/Agenticstiger/forge-cli/pull/1574))* For the bundle of a contract that targets Snowflake, `fluid validate` reads the compute policy (`fluid.compute.yaml`) the bundle carries, not the file on disk, and reports a copy that is no policy.

Codes you will meet in a report:

| Code | Raised when |
| --- | --- |
| `MANIFEST-TAMPER` | A file's hash does not match the manifest. |
| `BUNDLE-ENV-MISMATCH` | `--env` differs from the environment the bundle was built for. |
| `DBT-PROJECT-BOUND`, `DBT-PROJECT-ORPHAN`, `DBT-PROJECT-INCOMPLETE` | *(since 0.33.0, [forge-cli #972](https://github.com/Agenticstiger/forge-cli/pull/972))* One finding per packed dbt project: an `info` for a bound one, a warning for one that no dbt build runs or that lacks `dbt_project.yml`. |
| `OVERLAY-WARNING` | `fluid bundle --env` recorded an overlay patch that landed on another entry (a warning; `--strict` fails on it). |
| `CONTRACT-RULE` | A contract rule failed or warned on the resolved contract, or, as an `info`, noted something (a [validation note](#validation-notes)). The issue carries the rule's own `ERR_*` code under `rule`. |
| `CONTRACT-LOAD` | The resolved contract inside the bundle could not be loaded. |
| `RESOLVED-PARSE` | The resolved contract could not be parsed. |
| `BUNDLE-UNEXPECTED` | The bundle holds a file that is not a recognised entry (a warning). |
| `SQL-JINJA` | A SQL fragment contains Jinja markers, which the SQL parser cannot read. |
| `OAS-REF-EXTERNAL` | A bundled OpenAPI fragment has a `$ref` that leaves its own document. A fragment in a bundle has no directory of its own, so only `#/...` pointers within it are allowed. See [OpenAPI fragments inside a bundle](../concepts/contract-refs.md#openapi-fragments-inside-a-bundle). |

## Iceberg prerequisite checks (since 0.14.0)

The Snowflake and GCP IaC emitters are *emit-when-derivable*: an `iceberg` expose whose binding is missing a required input used to produce no `EXTERNAL VOLUME`, no catalog integration, and no GCS bucket — nothing failed at `fluid apply`, and the gap only surfaced at `dbt run` when the warehouse rejected the write.

Since `0.14.0`, `fluid validate` reports the skip branches of those emitters as validation **errors that name the missing field**, for example:

- **Snowflake-managed (Horizon) tables** — need `binding.location.warehouse` (`s3://` or `gs://`) or `binding.location.bucket`; an S3-backed `EXTERNAL VOLUME` additionally needs `binding.location.iam_role_arn`.
- **Glue-cataloged tables** — need `binding.location.iam_role_arn` and `binding.location.account` so FLUID can create the Snowflake `CATALOG INTEGRATION`.
- **Volume overrides** — an explicit `binding.icebergConfig.properties.external_volume` must be a legal Snowflake identifier, and two exposes that derive the same volume name but point at different storage are rejected (one expose's data would land in the other's bucket).
- **BigQuery Iceberg tables** — need `binding.location.bucket` or a `gs://` `binding.location.warehouse` that names a bucket.

The emitters themselves are unchanged — the validator is the loud half. See the Iceberg sections of the [Snowflake provider](../providers/snowflake.md) and [GCP provider](../providers/gcp.md) guides for what each emitter provisions.

::: warning Behavior change under `--strict` in 0.14.0
A Snowflake Iceberg catalog that authenticates with a secret — `polaris`, `unity`, `rest` / `iceberg_rest`, `nessie` — is *understood but not emitted*: its `CATALOG INTEGRATION` needs an OAuth secret or bearer token, and the emitted OpenTofu module is credential-free. `fluid validate` now surfaces that as a warning, and because `--strict` promotes warnings to errors, **CI pipelines running `fluid validate --strict` on such contracts start failing on `0.14.0`**. Either run those contracts without `--strict`, or create the catalog integration out of band and take the secret-authenticated catalog out of the contract binding.
:::

With [forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707) (since 0.20.0), the warning also covers `lakekeeper` and `bigquery`, and a `hive`, `jdbc`, `hadoop` or `dynamodb` catalog on Snowflake is an error. See [Iceberg catalog checks](#iceberg-catalog-checks).

## Iceberg catalog checks

::: tip Since `0.20.0`
These checks come with [forge-cli #707](https://github.com/Agenticstiger/forge-cli/pull/707), the follow-up fixes in [forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709) and [forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), the Lakekeeper, Polaris and Unity checks of [forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), and the `sink.catalogAuth` checks of [forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712). All five shipped in `0.20.0`.
:::

`binding.location.catalog` names the Iceberg catalog that owns an expose's table, and every emitter now reads it through one table. [Iceberg catalogs](../advanced/source-aligned-acquisition.md#iceberg-catalogs-location-catalog) has that table, how spellings fold, and a worked Lakekeeper example. `fluid validate` refuses a contract whose catalog the emitters would disagree about:

- **An unknown catalog.** A `location.catalog` outside the table, on an Iceberg expose, is an error that lists the accepted spellings. On `platform: confluent` every value other than `glue` is an error instead, because the Tableflow module publishes only to AWS Glue.
- **A streaming sink that cannot reach its catalog.** For a Kafka Connect build, or an embedded Debezium Server build, that writes an Iceberg expose:
  - every REST catalog (`rest`, `lakekeeper`, `polaris`, `unity`), `nessie` and `snowflake-managed` needs `location.uri` and `location.warehouse`; `jdbc` needs `uri`, and `hadoop` needs `warehouse`. On 0.19.0 and earlier only the literal `rest` was checked.
  - *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* `lakekeeper`, `polaris` and `unity` address a warehouse by name, so an object-store URI in `location.warehouse`, such as `s3://`, `gs://` or `abfss://`, is an error. A `lakekeeper` `uri` that does not end in `/catalog`, where Lakekeeper serves the Iceberg REST API, is a warning. Both checks read `binding.location`, not an override. See [What a Lakekeeper, Polaris or Unity sink needs](../advanced/source-aligned-acquisition.md#what-a-lakekeeper-polaris-or-unity-sink-needs).
  - *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* `dynamodb` and `jdbc` need a warehouse: `location.warehouse`, one derived from `location.bucket` on `platform: aws` or `gcp`, or the sink's `warehouse` property in an override. `bigquery` needs `location.project`, or `gcp.bigquery.project-id` in an override. A value of only whitespace counts as missing. A `bigquery` expose with no `gs://` warehouse to derive is a warning. See [What a DynamoDB, JDBC or BigQuery sink needs](../advanced/source-aligned-acquisition.md#what-a-dynamodb-jdbc-or-bigquery-sink-needs).
  - *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* a warehouse that derives from a `location.bucket` written as a `{{ env.* }}` template, whose variable is unset or empty where `fluid validate` runs, is a warning that names the variable. The run preflight refuses the build when the variable is unset or empty where the sink config is derived.
  - *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* a build whose sink config forge-cli derives must name the Iceberg exposes it writes in its `outputs`. A Kafka Connect build writes exactly one, so outputs that name none or several of them are an error, and so is a build with no outputs in a contract with several. An embedded Debezium Server build is an error when its outputs name none of them, or when the exposes it writes sit in more than one `location.database`, resolve to different catalogs, or are DynamoDB or JDBC exposes with different warehouses derived from `location.bucket`. See [Which exposes a streaming sink writes](../advanced/source-aligned-acquisition.md#which-exposes-a-streaming-sink-writes).
  - a `sink.catalog` that names another catalog than the expose is an error, because dbt and the modules read only the expose. *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* `lakekeeper` and `polaris` are `sink.catalog` values from 0.7.6 on, and the 0.7.5 list does not have them; see [Schema versions](#schema-versions-stable-and-preview).
  - *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* a `sink_connector_config`, an `iceberg_catalog_overrides` entry or an embedded Debezium Server `server.sink.config` whose `type` or `catalog-impl` selects another catalog than the expose's is an error, on every platform: the sink would write one catalog while dbt and the modules read the other. They are compared as the catalog the worker builds, so `type=rest` matches `rest`, `lakekeeper`, `polaris`, `unity` and `snowflake-managed`. Declare the catalog the sink writes to in `location.catalog`; a REST endpoint that fronts Glue (Glue's Iceberg REST endpoint) is `catalog: rest`. A `catalog: bigquery` expose on `platform: gcp` whose hand-written config sets `iceberg.catalog.type: rest`:
    ```text
     1. iceberg sink (build 'stream_events'): sink_connector_config sets iceberg.catalog.type='rest', so the sink would write through a REST catalog while dbt and the IaC read the expose's catalog 'bigquery' (binding.location.catalog). Declare the catalog the sink writes to in binding.location.catalog; a REST endpoint that fronts Glue (Glue's Iceberg REST endpoint) is catalog: rest
    ```
  - an `iceberg_catalog_overrides` entry or a hand-written sink config that would leave the connector with both `type` and `catalog-impl` is an error, because Apache Iceberg refuses that catalog and the sink never starts.
  - `nessie` on a `kafka-connect` build is a warning: the stock Apache Iceberg Kafka Connect runtime has no Nessie client.
  - *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* `bigquery` on a `kafka-connect` build is a warning: the sink config sets `iceberg.catalog.type=bigquery`, which the published Apache Iceberg Kafka Connect sink (1.9.2) cannot load; Iceberg adds the type in 1.10. This warning and the Nessie one follow the catalog that reaches the worker, selected by `type` or by a `catalog-impl` class, so a hand-written `sink_connector_config` that sets `iceberg.catalog.type: rest` draws neither; for a `bigquery` or `nessie` expose that config is an error instead (above).
  - *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* on `platform: gcp`, an Iceberg expose the build writes must name its `location.catalog`, or it is an error when a catalog other than BigLake reaches the worker: the sink would write through that catalog while dbt-bigquery and the GCP module create a BigLake table. It is REST by default, and Glue for `sink.catalog: glue` or a hand-written `catalog-impl` of `org.apache.iceberg.aws.glue.GlueCatalog`. See [How a value is read](../advanced/source-aligned-acquisition.md#how-a-value-is-read).
- **A streaming sink's catalog auth.** *([forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712), since 0.20.0)* `sink.catalogAuth` names the environment variable that authenticates a derived Iceberg sink to a REST catalog. `fluid validate` refuses it:
  - when it is malformed: a variable name that is not one, or that has the shape of a personal access token; an `oauth2ServerUri` that does not start with a lowercase `http://` or `https://`, or that has a `user:password@` part; a `${...}` expression, a control character or an `env:` value in `oauth2ServerUri`, `scope`, `audience` or `resource`; a missing field, or a field its `type` does not take. The schema and the sink check usually both report the problem, and neither message shows the value;
  - on a build that writes no Iceberg sink config forge-cli derives: a Kafka Connect build with another `sink.format`, a Debezium build that is not `embedded`, or another engine;
  - on a sink config that is hand-written, or whose derivation is turned off;
  - on a catalog not reached over REST, that is, any kind but `rest`, `lakekeeper`, `polaris`, `unity` and `snowflake-managed`;
  - next to an override that also sets `rest.auth.type`, `credential`, `token`, `oauth2-server-uri`, `scope`, `audience`, `resource`, `rest.sigv4-enabled` or a `header.Authorization`.
  - *([forge-cli #818](https://github.com/Agenticstiger/forge-cli/pull/818), since 0.27.0)* when a host the credential reaches, the catalog's `uri` or the `oauth2ServerUri`, is `http://` (a loopback host included) or a link-local address. A host that is only missing from the operator's `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` and `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST` is a warning that carries the `export` line the run needs, because validate may run where those lists are not set; the run itself refuses it. See [Operator allowlists](../advanced/source-aligned-acquisition.md#operator-allowlists).

  Where no `catalogAuth` applies, an override or hand-written sink config that sets `credential` or `token` to a literal value is a warning; a value that starts with `env:` or carries a `${...}` expression is not. `fluid validate` does not check that the variable is set, since only the process that runs the sink reads it. See [What `fluid validate` refuses](../advanced/source-aligned-acquisition.md#what-fluid-validate-refuses).
- **Snowflake.** On `platform: snowflake`, a catalog that Snowflake reaches over Iceberg REST (`rest`, `lakekeeper`, `polaris`, `unity`, `nessie`, `bigquery`) draws the warning described above, which `--strict` turns into an error. `hive`, `jdbc`, `hadoop` and `dynamodb` are an error, because Snowflake has no catalog integration for them. A `lakekeeper` expose is no longer asked for an `s3://` or `gs://` warehouse, and two `catalog: snowflake` exposes that derive one EXTERNAL VOLUME on different storage are caught here rather than failing `fluid apply` mid-emit.
- **AWS.** An Iceberg expose in a catalog other than Glue cannot carry `governance.lakeFormation`, `policy.authz.columnRestrictions` or `policy.authz.rowFilters`: each is refused by catalog name. `accessPolicy.grants` on it draws a warning to grant access in that catalog. See [On AWS](../advanced/source-aligned-acquisition.md#on-aws-a-table-in-another-catalog). *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* An unknown catalog value draws only the unknown-catalog error, not these refusals as well.
- **GCP.** A `platform: gcp` expose in a catalog other than `bigquery` may give the catalog's warehouse name; a warehouse in another object store (`s3://`, `abfss://`) is an error. *([forge-cli #711](https://github.com/Agenticstiger/forge-cli/pull/711), since 0.20.0)* When a streaming sink writes a `lakekeeper`, `polaris` or `unity` expose, a `gs://` warehouse is an error too, because those catalogs address a warehouse by name.
- **Local.** *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* An expose on `platform: local` with `format: iceberg` or `iceberg-table` is an error (`ERR_CONTRACT_ICEBERG_BINDING`) that names the expose and the two ways out: `binding.format: parquet`, or a Spark build on `runtime: local`. `fluid plan` and `fluid apply` stop the same way (`ERR_LOCAL_ICEBERG_UNSUPPORTED`). *(since 0.47.0, [forge-cli #1251](https://github.com/Agenticstiger/forge-cli/pull/1251))* The binding passes when the local writer can publish it: a REST catalogue (`rest`, `lakekeeper`, `polaris` or `unity`) with `location.uri`, `warehouse`, `database` and `table`, `contract.schema` columns, a catalogue host the operator allows, and the `iceberg` extra installed. Anything else stays an error, and the message adds the reason after `The local writer cannot publish it:`. A Spark build on `runtime: local`, a streaming sink and a job that runs outside forge-cli keep their Iceberg exposes. See [Iceberg through a REST catalogue](../providers/local.md#iceberg-through-a-rest-catalogue).

A crash inside the Iceberg sink, Confluent or Iceberg prerequisite check now fails validation, with an error such as `Iceberg sink check could not run (...); the contract was NOT checked for streaming-sink defects`. On 0.19.0 and earlier the crash was printed only with `--verbose`, and the contract passed unchecked.

The Kafka Connect runner and the embedded Debezium Server runner run the same streaming-sink checks before they create anything, so a contract that skipped `fluid validate` still fails before any Connect REST call or `application.properties` write. *([forge-cli #709](https://github.com/Agenticstiger/forge-cli/pull/709), since 0.20.0)* That holds for a build that declares `sink.format: iceberg`, with a derived or a hand-written sink config, and for an embedded Debezium Server build that derives its sink. On #707 alone a hand-written config was not checked by the runners. *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* The one difference is a `location.bucket` template whose variable is unset or empty: a warning here, since the variable may be set where the sink runs, and an error in the runner when it is unset or empty there and the sink would use the warehouse. *([forge-cli #712](https://github.com/Agenticstiger/forge-cli/pull/712), since 0.20.0)* The embedded Debezium Server runner also refuses a run whose `sink.catalogAuth` variable is unset or empty in its environment, which `fluid validate` does not check; the Kafka Connect runner cannot see the worker's environment, so it does not check the variable. A `catalogAuth` on a build that writes no derived Iceberg sink is refused by `fluid validate` only. [What each kind produces](../advanced/source-aligned-acquisition.md#what-each-kind-produces) lists the builds.

## GCP binding checks (since 0.15.0)

The GCP IaC emitter is *emit-when-derivable*, so a `platform: gcp` expose it cannot resolve to a BigQuery / Cloud Storage / Pub-Sub target emits nothing and says nothing. Since `0.15.0`, `fluid validate` reports those exposes — resolved through the **emitter's own** dispatch, so the gate can neither block a contract that would have emitted nor wave through one that emits nothing.

The error/warning split is deliberate, because `fluid validate` runs for contracts that never reach `fluid generate iac`:

- **Error** — a `format` that *names* a GCP container while omitting the `binding.location` key that container needs. In practice, `format: gcs_file` with no `location.bucket`.
- **Warning** — everything else that resolves to nothing, including the `other` escape hatch. [A resource-free module is itself a hard failure](./generate-iac.md#a-resource-free-module-is-an-error-since-0-15-0) at the stage that actually needs the resource, so the loud stop is already in the right place and this only has to explain it early.

Formats with no `hashicorp/google` resource by design stay silent (`http_api`, `grpc_api`, `kafka_topic`, a store on another platform), and Iceberg exposes are left to the Iceberg gate above, which owns a more specific message for the same input.

### Access grants

*(since 0.50.0, [forge-cli #1296](https://github.com/Agenticstiger/forge-cli/pull/1296))* On a GCP expose, `fluid validate` also refuses a grant that cannot be placed on the exposes its `resources` name, as `ERR_CONTRACT_GOVERNANCE`: a scope the emitter cannot read, an `exposeId` no expose has, a grant with a Cloud Storage permission that names only some of the exposes sharing a bucket, a scoped grant on a table that exposes share, overlapping pool paths, and a control character in a pool path. The kinds, the fixes and the messages are in [Scoping a grant to an expose](../providers/gcp.md#scoping-a-grant-to-an-expose).

## Schema dialect (since 0.15.0)

Since `0.15.0`, every schema is validated with the dialect it declares instead of with a pinned `Draft7Validator` — and Draft 7 ignores keywords it does not recognise rather than rejecting them, so any constraint expressed in a newer keyword was silently dropped.

**`fluid validate` on a contract behaves identically today.** The bundled FLUID schemas declare 2020-12 but have so far used only `$defs`, which Draft 7 resolves as an ordinary JSON pointer; the example contracts validated identically either way. The observable effect of the fix is on [`fluid validate-artifacts`](./validate-artifacts.md#schema-dialect-since-0-15-0), where the vendored ODCS v3.1.0 schema declares 2019-09 and guards objects with `unevaluatedProperties: false`.

One thing did change on this path, in the fail-safe direction: `schema_manager`'s `jsonschema` probe no longer names the unused `Draft7Validator` or the deprecated `RefResolver`. An `ImportError` in that probe sets `JSONSCHEMA_AVAILABLE = False`, which makes contract validation **skip** rather than error — so the day a `jsonschema` release drops `RefResolver`, the probe would have quietly disabled validation across the CLI.

<a id="probe-—-live-external-connectivity-checks"></a>
<a id="probe-is-accepted-and-does-nothing"></a>

## `--probe` is refused

*(since 0.56.0, [forge-cli #1523](https://github.com/Agenticstiger/forge-cli/pull/1523))* `fluid validate` reads the contract only and never ran a probe, so `--probe` now stops the run with exit `1`:

```text
❌ Validation error: validate_probe_unsupported
   error: --probe is refused, because fluid validate reads the contract only and never ran a probe. Leave it out, and check live with: fluid secrets check <contract> --resolve (whether each secret exists), fluid doctor --contract <contract> --operation apply --live (the identity and the state backend)
   [ERR_VALIDATE_PROBE_UNSUPPORTED]
```

Leave the flag out. To check live, run [`fluid secrets check <contract> --resolve`](./secrets.md) for the secrets, and [`fluid doctor --contract <contract> --operation apply --live`](./doctor.md) for the identity and the state backend. Through 0.55.0 the flag was accepted and ignored.

## The composition index cache

*(since 0.50.0, [forge-cli #1292](https://github.com/Agenticstiger/forge-cli/pull/1292))*

The composition rule reads each `*.fluid.yaml` of the workspace for its `id` and product type. It scans the workspace only for a contract that has a `metadata.productType` or `metadata.layer` and a non-empty `consumes` list. Parsing every contract on each call made validating each of N contracts of one workspace parse N files N times, 85 seconds a call at 2,000 contracts. `fluid validate` now keeps what it parsed in `~/.fluid/cache/composition-index`, one owner-only file per workspace, and a later call parses only the files whose bytes changed.

- Each file is keyed by the SHA-256 of its bytes. A contract whose `id` or `metadata` comes from a `$ref` is parsed on every call, since its fragments are not in its digest.
- Only a workspace keeps a cache: a folder with a marker (`.git`, `.fluid`, `pyproject.toml` and the like), not a scan that stopped at the depth cap.
- `FLUID_USER_HOME` moves the folder: the cache is then under `$FLUID_USER_HOME/cache/composition-index`. Delete the folder to clear it.
- The folder keeps at most 256 cache files, one per workspace, and drops the least recently used first. A cache file larger than 16 MiB is ignored.
- A damaged cache, one that another forge-cli version wrote, or one that another account could have written is ignored. Any error with the cache costs only the cache.

**Known issue.** `fluid validate` can take minutes for a contract with `consumes` and a product type or layer that lies in no project. It then reads every `*.fluid.yaml` under the contract's folder and up to three folders above it; from a folder in your home directory that can be the whole disk. A `.git` or an empty `.fluid` folder beside the contract stops that.

## Notes

- A contract can declare an older schema than the CLI's newest. A contract with `fluidVersion: 0.7.2` still validates on a current CLI because the older schemas stay bundled. Schema `0.7.7` is the latest stable version.
- *(since 0.15.0)* `fluid validate` shares its sovereignty checker with [`fluid plan --check-sovereignty`](./plan.md#sovereignty-gate-since-0-15-0), and `sovereignty.enforcementMode` now decides severity in both directions: a `strict` contract whose binding region resolves outside its declared `jurisdiction` newly **fails** with exit 1, and an `advisory` contract that failed now only warns. Full table, and the region-table derivation that changes verdicts on contracts nobody edited: [Governance → Sovereignty enforcement modes](../advanced/governance.md#sovereignty-enforcement-modes-since-0-15-0).
- For routine use, `fluid validate contract.fluid.yaml` is enough. Reach for the schema flags when you are debugging compatibility or working across versions.

## Extension point: custom validators

`fluid validate` runs any `Validator` plugin discovered through Python entry-points (since `0.8.3`). After `pip install <some-validator-plugin>`, the validator's findings appear in `fluid validate` output alongside the core schema validation.

This is how teams enforce governance rules (every Gold product MUST declare a steward, every contract MUST have a cost-center label, etc.) without forking the CLI.

- Author a validator: [SDK & Plugins → Custom validator journey](../sdk-and-plugins/journeys/custom-validator.md)
- Reference: [Entry points → `fluid_build.validators`](../sdk-and-plugins/reference/entry-points.md)
- Example: [`steward-validator`](../sdk-and-plugins/examples/steward-validator.md)
