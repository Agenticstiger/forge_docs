# Error codes

A failure the CLI raises as a catalogued error prints an event name and a stable `ERR_` code, then suggestions and a link to this site. This page explains the parts of that output and lists the events that carry curated suggestions.

```bash
fluid verify missing.fluid.yaml
```

```text
...
❌ contract_file_not_found  [ERR_CONTRACT_FILE_NOT_FOUND]
  path: missing.fluid.yaml

💡 Suggestions:
  • Check that the contract file path is correct
  • Run 'ls *.fluid.yaml' to see contracts in the current directory

📖 Documentation: https://agenticstiger.github.io/forge_docs/advanced/production-troubleshooting.html
```

| Part | What it is |
|---|---|
| `❌ contract_file_not_found` | The event name, in snake case. It is stable, and it is the name this site's pages use |
| `[ERR_CONTRACT_FILE_NOT_FOUND]` | The code: `ERR_` and the event name in upper case. Parse this in CI rather than the message text, which changes |
| `path:` and other indented lines | Facts the raise site attached: a path, a mode, a `hint` |
| `💡 Suggestions` | Next steps. A raise site may supply its own, and then they replace the catalog's, so the same event can print different suggestions from different commands. `fluid plan missing.fluid.yaml` prints the same code with three other suggestions |
| `📖 Documentation` | A link chosen from a fixed route table. An event with no dedicated page links to [Production troubleshooting](./production-troubleshooting.md), without an anchor |

An event the catalog does not list still prints its `ERR_` code, with no curated suggestions and the same fallback link. [Production troubleshooting](./production-troubleshooting.md) covers events by name, for example `bundle_env_mismatch`, `apply_env_differs_from_plan` and the `state_*` family.

Build runners, providers and imports raise a second kind of error that prints as a panel with `why`, `fix` and `doc` rows. Those are in [Typed CLI errors](./typed-cli-errors.md).

## Where the links land

The route table sends an event to one of these pages, and the entries below name the page for each event.

| Link goes to | Used by |
|---|---|
| [`fluid providers`](../cli/providers.md) | The provider events |
| [`fluid secrets`](../cli/secrets.md) | `copilot_missing_llm_api_key`, and *(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* `copilot_llm_key_withheld` |
| [Sovereignty](../concepts/sovereignty.md) | The policy and sovereignty events, except `policy_compiler_crashed` and `policy_compile_refused` |
| [`fluid apply`, Iceberg catalog move guard](../cli/apply.md#iceberg-catalog-move-guard) | `iceberg_catalog_move_blocked` |
| [`fluid policy compile`, Errors](../cli/policy-compile.md#errors) | `policy_compiler_crashed` *(since 0.20.0, [forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710))*, and `policy_compile_refused` *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* |
| [`fluid verify-signature`](../cli/verify-signature.md) | The signing events, except `signing_config_not_file` and `signing_cosign_version_unknown` *(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))*, which land on Production troubleshooting |
| [Getting started](../getting-started/README.md) | `opentofu_engine_install_failed` |
| [Typed CLI errors](./typed-cli-errors.md) | The schema-version events and the connectivity events |
| [`fluid validate`](../cli/validate.md) | *(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))* The [contract findings](#contract-findings), except `ERR_CONTRACT_SOVEREIGNTY` |
| [Production troubleshooting](./production-troubleshooting.md) | Events not listed above |

## The catalogued events

The suggestions below are the CLI's own wording as of 0.18.1. Where a suggestion is out of date, a note under it says so.

## Providers

### provider_not_specified

`ERR_PROVIDER_NOT_SPECIFIED`. The documentation link lands on [`fluid providers`](../cli/providers.md).

- Pass a provider: --provider aws|databricks|gcp|local|snowflake
- Or set the FLUID_PROVIDER environment variable
- Run 'fluid providers' to list the available providers

### provider_not_found

`ERR_PROVIDER_NOT_FOUND`. The documentation link lands on [`fluid providers`](../cli/providers.md).

- Run 'fluid providers' to see the available providers
- Check the provider name spelling
- Install the provider extra, e.g. pip install 'data-product-forge[gcp]'

### provider_unknown

`ERR_PROVIDER_UNKNOWN`. The documentation link lands on [`fluid providers`](../cli/providers.md).

- Run 'fluid providers' to see the available providers
- Valid built-ins: aws, databricks, gcp, local, snowflake

As of 0.18.1 the second suggestion named `azure`, which no provider serves, and `fluid providers` listed `datamesh_manager` and `redshift`. *(since 0.27.0)* On a stock install, the suggestions and `fluid providers` list the same five names, and `--provider azure` is refused as unknown.

### provider_blocked_by_policy

`ERR_PROVIDER_BLOCKED_BY_POLICY`. The documentation link lands on [`fluid providers`](../cli/providers.md).

- This provider is named in FLUID_PLUGINS_BLOCKLIST, or an FLUID_PLUGINS_ALLOWLIST is set and does not name it
- Run 'fluid plugins --role provider' to see the effective policy
- Unset or amend the env var to re-enable it

### reserved_provider_name

`ERR_RESERVED_PROVIDER_NAME`. The documentation link lands on [`fluid providers`](../cli/providers.md).

- Choose a provider name that is not a reserved built-in

## Contract files and loading

### contract_required

`ERR_CONTRACT_REQUIRED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Pass the contract path: fluid &lt;command&gt; path/to/contract.fluid.yaml
- Or run from a directory that contains a single contract.fluid.yaml
- Scaffold one with 'fluid init' or 'fluid forge'

### contract_not_found

`ERR_CONTRACT_NOT_FOUND`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check that the contract file path is correct
- Ensure the file has a .yaml, .yml, or .json extension
- Scaffold one with 'fluid init' or 'fluid forge'

### contract_file_not_found

`ERR_CONTRACT_FILE_NOT_FOUND`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check that the contract file path is correct
- Run 'ls *.fluid.yaml' to see contracts in the current directory

### contract_load_failed

`ERR_CONTRACT_LOAD_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Verify the YAML/JSON syntax is valid
- Check file permissions and that the encoding is UTF-8
- Run 'fluid validate &lt;contract&gt;' for a detailed report

### missing_contract

`ERR_MISSING_CONTRACT`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Pass the contract path: fluid &lt;command&gt; path/to/contract.fluid.yaml
- Or run from a directory that contains a single contract.fluid.yaml
- Scaffold one with 'fluid init' or 'fluid forge'

### loader_import_failed

`ERR_LOADER_IMPORT_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check that the loader module path is importable (on PYTHONPATH)
- Verify the module has no syntax/import errors: python -c 'import &lt;module&gt;'

### loader_missing_functions

`ERR_LOADER_MISSING_FUNCTIONS`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- The loader module must define the required entry-point functions — check its API
- Define the expected functions (e.g. load/run) — see the custom-loader docs

## Schema versions

### invalid_schema_version

`ERR_INVALID_SCHEMA_VERSION`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Set a supported fluidVersion (current line: 0.7.x)
- Run 'fluid validate &lt;contract&gt;' to see the supported versions

### contract_version_unsupported

`ERR_CONTRACT_VERSION_UNSUPPORTED`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Migrate the contract to the current 0.7.x schema
- Pre-0.7 contracts (0.4.0 / 0.5.x) are no longer supported

### contract_version_unknown

*(since 0.57.0)* `ERR_CONTRACT_VERSION_UNKNOWN`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Upgrade data-product-forge to a version that knows the contract's fluidVersion
- Run 'fluid validate --list-versions' to see the versions this CLI has

### contract_required_extension_unknown

*(since 0.57.0)* `ERR_CONTRACT_REQUIRED_EXTENSION_UNKNOWN`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Upgrade data-product-forge to a version that knows the extension
- Ask whoever wrote the contract before you take a requiredExtensions entry out

### invalid_min_version

`ERR_INVALID_MIN_VERSION`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Use a valid PEP 440 / semver version string for the minimum bound

### invalid_max_version

`ERR_INVALID_MAX_VERSION`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Use a valid PEP 440 / semver version string for the maximum bound

### contract_extension_not_read

*(since 0.60.0, not released yet)* `ERR_CONTRACT_EXTENSION_NOT_READ`. An extension of Forge holds something that cannot be read, such as a value that is no object, or stands where it does not belong. The same code stands for an `extensions` that is no object, for a required extension of Forge that no object of the contract has, and for a [name that is nearly one of an extension that protects data](./forge-extensions.md#names-that-are-nearly-one-of-forge-s). Nothing was built. The message names the place as a JSON Pointer. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Write the part the message names as the extension's schema says: its place is the JSON Pointer in the message
- Write each part once, in the extension, not at its place of FLUID 0.7.7 as well

`fluid validate` reports such a fault in its list of errors, and `fluid apply` and `fluid plan` stop with their own validation error where the schema already refuses it.

### contract_extension_unread

*(since 0.60.0, not released yet)* A warning, not a stop: a name looks like an extension of Forge and is none, such as `io.github.agenticstiger.forge.data-rule` or `org.example.privacy`, so Forge does nothing with it. `fluid validate` lists it, and the other commands log it once.

- Write the name of the extension as the message gives it; a small letter for each capital one too
- If a later data-product-forge has the extension, upgrade to it. A contract that lists the extension in requiredExtensions is refused instead of built without it

## Validation

### validation_failed

`ERR_VALIDATION_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid validate &lt;contract&gt; --verbose' for the full error list
- Check required fields and the schema reference for your fluidVersion

### validation_error

`ERR_VALIDATION_ERROR`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid validate &lt;contract&gt; --verbose' for details

## Contract findings

*(since 0.31.0, [forge-cli #880](https://github.com/Agenticstiger/forge-cli/pull/880))* The catalog also has a code for each check `fluid validate` runs on a contract, 38 in all, such as `ERR_CONTRACT_SCHEMA_REQUIRED`, `ERR_CONTRACT_GOVERNANCE` and `ERR_CONTRACT_PLACEHOLDER_EMAIL`. They never print as a failure heading: `fluid validate --format json` gives each finding one in `issues`, with a JSON pointer, a fix and an example. [Finding codes and `issues`](../cli/validate.md#finding-codes-and-issues) lists them. *(since 0.45.0, [forge-cli #1187](https://github.com/Agenticstiger/forge-cli/pull/1187))* Two checks on a dbt build add `ERR_CONTRACT_DBT_COLUMN_TYPE` and `ERR_CONTRACT_DBT_RUNTIME_PLATFORM`. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A repeated build or expose id adds `ERR_CONTRACT_DUPLICATE_BUILD_ID` and `ERR_CONTRACT_DUPLICATE_EXPOSE_ID`, and a rule `fluid test` cannot execute adds `ERR_CONTRACT_DQ_RULE_NOT_EXECUTED`. *(since 0.54.0, [forge-cli #1489](https://github.com/Agenticstiger/forge-cli/pull/1489))* The note on semantics that get no Snowflake semantic view adds `ERR_CONTRACT_SEMANTIC_VIEW`. *(since 0.54.0, [forge-cli #1464](https://github.com/Agenticstiger/forge-cli/pull/1464))* The compute class check adds `ERR_CONTRACT_COMPUTE_CLASS`.

## Fragments

*(since 0.26.0)* These come from [`fluid validate --fragment`](../cli/validate.md).

### fragment_file_required

`ERR_FRAGMENT_FILE_REQUIRED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Give the kind, then the file: `fluid validate --fragment expose <file>`

### fragment_bundle_unsupported

`ERR_FRAGMENT_BUNDLE_UNSUPPORTED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Validate the bundle without `--fragment`: `fluid validate <bundle>.tgz`

### schema_version_required

`ERR_SCHEMA_VERSION_REQUIRED`. The documentation link lands on [Typed CLI errors, Validation & schema](./typed-cli-errors.md#validation-schema).

- Name the version: `fluid validate --fragment KIND <file> --schema-version <version>`
- Run `fluid validate --list-versions` to see the supported versions

## Bundles

### bundle_not_found

`ERR_BUNDLE_NOT_FOUND`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid bundle &lt;contract&gt; --format tgz' to produce a bundle first
- Check the bundle path you passed

### bundle_manifest_invalid

`ERR_BUNDLE_MANIFEST_INVALID`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Re-create the bundle with 'fluid bundle' — the manifest is malformed

### bundle_missing_contract

`ERR_BUNDLE_MISSING_CONTRACT`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Re-create the bundle with 'fluid bundle' — it has no contract entry

### bundle_source_missing

`ERR_BUNDLE_SOURCE_MISSING`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Re-create the bundle with 'fluid bundle' — a referenced source file is absent

### bundle_load_failed

`ERR_BUNDLE_LOAD_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- The bundle is corrupt or truncated — re-create it with 'fluid bundle &lt;contract&gt;'

## Plan and apply

The state refusals (`state_shared_with_another_provider`, `state_migration_ambiguous` and the other `state_*` events) are described on [OpenTofu state](../concepts/state.md). The refusal for an env with no overlay (`overlay_declared_but_missing`) and the `bundle_env_mismatch` refusal are on [Environments and overlays](../concepts/environments-and-overlays.md); `plan_env_mismatch` is in [Production troubleshooting](./production-troubleshooting.md).

*(since 0.20.0, [forge-cli #714](https://github.com/Agenticstiger/forge-cli/pull/714) and [forge-cli #715](https://github.com/Agenticstiger/forge-cli/pull/715))* `apply_contract_invalid`, `apply_plan_missing_contract` and `unsupported_binding` (kind `mwaa-environment-not-emitted`) are not catalogued, so they print no curated suggestions. [Production troubleshooting](./production-troubleshooting.md#environment-mode-and-plan-file-errors) explains the first two, and [Scheduling on AWS](../providers/aws.md#scheduling-on-aws) the third. `contract_version_unsupported`, catalogued [above](#contract-version-unsupported), is now raised by `fluid apply` on both engines and in every mode.

*(since 0.30.0, [forge-cli #861](https://github.com/Agenticstiger/forge-cli/pull/861))* `apply_databricks_sdk_missing` is not catalogued either: its own `hint` line gives the fix. [Running the job from `fluid apply`](../providers/databricks.md#running-the-job-from-fluid-apply) explains it.

*(since 0.37.0)* `spark_release_rolled_back`, `apply_spark_rollback_unsafe`, `apply_spark_no_known_good_config`, `apply_spark_release_failed_earlier` and `apply_spark_artifact_read_denied` are not catalogued either: the outcome or error names the run, the config and the grants. [Rolling back a failed release](./spark-iceberg-aws.md#rolling-back-a-failed-release) says what each means and what to do.

### apply_platform_unsupported

`ERR_APPLY_PLATFORM_UNSUPPORTED`. The documentation link lands on [`fluid providers`](../cli/providers.md). *(since 0.26.0, [forge-cli #766](https://github.com/Agenticstiger/forge-cli/pull/766))* A platform the contract declares has no provider: see [A platform that no provider serves](../cli/apply.md#a-platform-that-no-provider-serves).

- If something outside forge-cli (a source system, a connector, a simulator) writes that expose's records, add `producer: {kind: external}` to the expose (kind topic or stream): forge-cli then applies the rest and leaves the expose to its producer
- If a job outside forge-cli (a Flink job, say) writes that expose or is that build, declare the build with `engine: flink` (or `properties.language: flink_sql`) and `outputs` naming what it writes: forge-cli then leaves both to the job
- `--provider <name>` (or `FLUID_PROVIDER`) applies the whole contract with the provider you name; the local provider writes no file for a binding it does not serve: an expose that none of the builds writes is refused (`local_plan_invalid`), and a contract with no builds lands nothing

### apply_dbt_unwritten_model

*(since 0.57.0)* `ERR_APPLY_DBT_UNWRITTEN_MODEL`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Write the SQL of the model the message names and delete its TODO lines
- Or generate the project again into an empty folder, then apply again

### planner_failed

`ERR_PLANNER_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid validate &lt;contract&gt;' first to rule out a contract problem

### output_write_failed

`ERR_OUTPUT_WRITE_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check that the --out path is writable and the parent directory exists

### no_builds

`ERR_NO_BUILDS`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- No build runners matched — check the contract's build/transform config
- Run 'fluid apply &lt;contract&gt; --mode amend-and-build' only when builds are defined

### verify_failed

`ERR_VERIFY_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid verify &lt;contract&gt; --verbose' to see which reconciliation check failed

### opentofu_engine_install_failed

`ERR_OPENTOFU_ENGINE_INSTALL_FAILED`. The documentation link lands on [Getting started](../getting-started/README.md).

- Install OpenTofu &gt;= 1.6.0 and ensure 'tofu' is on PATH. *(since 0.31.0, [forge-cli #899](https://github.com/Agenticstiger/forge-cli/pull/899))* The catalog text says 1.12.0.
- See https://opentofu.org/docs/intro/install/

### opentofu_init_failed

`ERR_OPENTOFU_INIT_FAILED`. The documentation link lands on [Typed CLI errors, Connectivity & secrets](./typed-cli-errors.md#connectivity-secrets).

- Check provider credentials and network access, then retry

### opentofu_plan_failed

`ERR_OPENTOFU_PLAN_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid plan &lt;contract&gt;' and inspect the emitted plan for the failing action

### opentofu_trashed_not_dropped

`ERR_OPENTOFU_TRASHED_NOT_DROPPED`. *(since 0.45.0, [forge-cli #1175](https://github.com/Agenticstiger/forge-cli/pull/1175))* The documentation link lands on [Production troubleshooting](./production-troubleshooting.md). A Databricks owner alert in the workspace trash could not be removed from the OpenTofu state, so a plan would still count it. See [A trashed Databricks alert](../cli/apply.md#a-trashed-databricks-alert).

- Nothing was planned or applied, and the state is as it was
- Run the plan again with a role that may write the state, or run the 'tofu state rm' command on the last line, then run it again

### apply_env_differs_from_plan

`ERR_APPLY_ENV_DIFFERS_FROM_PLAN`. *(since 0.45.0, [forge-cli #1158](https://github.com/Agenticstiger/forge-cli/pull/1158))* The documentation link lands on [Production troubleshooting](./production-troubleshooting.md). `fluid apply` was given an `--env` that differs from the environment the plan names. See [The plan's environment](../cli/apply.md#the-plan-s-environment).

- Nothing was applied: the plan and this apply name different environments
- Apply with the planned `--env`, or plan again with the one meant

### opentofu_region_moved

`ERR_OPENTOFU_REGION_MOVED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- If the resources should stay where they are, set the binding's location.region to the region the error names
- If they should move, empty and remove them there first (tofu destroy in the state directory the error names, with AWS_REGION set to the old region), then apply again

### iceberg_catalog_move_blocked

`ERR_ICEBERG_CATALOG_MOVE_BLOCKED`. The documentation link lands on [`fluid apply`, Iceberg catalog move guard](../cli/apply.md#iceberg-catalog-move-guard).

- Run the printed `tofu state rm` commands: they release the resources from this contract's OpenTofu state and touch nothing in the cloud
- Then re-run fluid apply
- The released Glue database/table or Snowflake EXTERNAL VOLUME stays in place; delete it by hand only if nothing else uses it

## Generate

### generate_iac_failed

`ERR_GENERATE_IAC_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid validate &lt;contract&gt;' first to rule out a contract problem
- Re-run with --provider explicitly set if auto-detect picked the wrong cloud

### generate_iac_provider_mismatch

`ERR_GENERATE_IAC_PROVIDER_MISMATCH`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Drop --provider and let the cloud auto-detect from the contract's binding
- Or change the contract's exposes[].binding.platform to the cloud you meant to target — that is how a data product is retargeted, not --provider

### generate_iac_empty_module

`ERR_GENERATE_IAC_EMPTY_MODULE`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check the contract's exposes[].binding carries the location fields the target cloud's emitter needs (bucket/dataset/database)
- Run 'fluid validate &lt;contract&gt;' — the Iceberg and Confluent binding gates name the specific field a skipped resource was missing
- Pass --allow-empty only if a resource-free module is genuinely intended

### generate_iac_aws_account_required

`ERR_GENERATE_IAC_AWS_ACCOUNT_REQUIRED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Set AWS_ACCOUNT_ID to the account the module will be applied in, then re-run 'fluid generate iac' (it never looks the account up in AWS)
- 'fluid apply' resolves the account itself and needs no AWS_ACCOUNT_ID

### generate_ci_failed

`ERR_GENERATE_CI_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check the --system value is a supported CI provider and the contract validates
- Run 'fluid validate &lt;contract&gt;', then re-run with a supported --system (github_actions|gitlab|jenkins|azure_devops|...)

### validate_artifacts_input_missing

`ERR_VALIDATE_ARTIFACTS_INPUT_MISSING`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Pass the generated-artifacts path produced by 'fluid generate artifacts'

### odps_lf_version_unsupported

`ERR_ODPS_LF_VERSION_UNSUPPORTED`. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The documentation link lands on [Production troubleshooting](./production-troubleshooting.md). `fluid generate artifacts` and `fluid ship` exit 2, before anything is read, cleared or written, when `--odps-lf-version` or an `ODPS_VERSION` pin names a version of the Linux Foundation ODPS that no exporter writes.

- Pass one of the versions the message lists: --odps-lf-version 4.1 or 4.2
- 4.2 names the data contract of each data access profile; a consumer that validates ODPS 4.1 only needs 4.1

### odps_bitol_version_unsupported

`ERR_ODPS_BITOL_VERSION_UNSUPPORTED`. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The documentation link lands on [Production troubleshooting](./production-troubleshooting.md). The same refusal for Bitol's ODPS: `--odps-bitol-version`, or an `ODPS_API_VERSION` pin, names a version no exporter writes. Exit 2.

- Pass one of the versions the message lists: --odps-bitol-version 1.0.0 or 1.1.0
- v1.1.0 adds the top-level type, written from metadata.productType

### odcs_version_unsupported

`ERR_ODCS_VERSION_UNSUPPORTED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md). `--odcs-version` names a version of ODCS that no exporter writes. Every command that takes the option exits 2 for it, [`fluid odcs export`](../cli/odcs.md#odcs-versions) since 0.37.0 and, *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* `fluid generate artifacts` and `fluid ship`. ODCS has no environment pin.

- Pass one of the versions the message lists: --odcs-version 3.1.0 or 3.2.0
- 3.2.0 adds the Iceberg server type; the stage 3 commands write 3.2.0 unless told otherwise, the other ODCS exports write 3.1.0, which a catalog that validates v3.1.0 only needs

### unsupported_binding, Databricks kinds

`ERR_UNSUPPORTED_BINDING`. Not catalogued, so it prints no curated suggestions: the raise site prints a `kind:` line, the finding and a `remediation:` line, and `fluid validate` prints the same finding as a validation error. A kind names the refusal. Nothing is applied and no module is written. `databricks-tag-value-too-long`, `databricks-comment-unsafe` and `databricks-certification-invalid` came with the Unity Catalog comments, tags and certification *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))*. `databricks-tag-collision` and `databricks-tags-too-many` are older (0.27.0) and gained triggers in 0.28.0: a label that meets one of the product's own tag keys, and more than 1,000 column tags. All are raised by `fluid validate`, `fluid generate iac` and `fluid apply`. Each limit is the one Unity Catalog enforces or the provider's escaping needs.

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: databricks-certification-invalid
  error: exposes[0] (orders): the label certification is 'gold', and Unity Catalog's system.certification_status takes 'certified' or 'deprecated'.
  remediation: ['Set labels.certification: certified, or remove it; a deprecated product says so with lifecycle.state: deprecated.']
```

| Kind | Triggered by | Fix |
|---|---|---|
| `databricks-tag-collision` | Two labels that become one tag key once `-` is read as `_` (`cost-center` and `cost_center`), or a label that becomes one of the product's own tag keys *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))*. Only a key the contract states counts: with no `metadata.productType`, a label `fluid_product_type` is no collision | Rename the label so its key differs |
| `databricks-tag-value-too-long` | A tag value over 256 characters: the contract's `id`, `name`, `domain`, `metadata.layer`, `metadata.productType`, `metadata.owner.team`, `fluidVersion` or the expose's `version`, or a column's `sensitivity`. *([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* Also a governance label's value, which is no longer cut to 63 characters | Shorten it to 256 characters or fewer. forge-cli refuses rather than cuts, since a cut id names another product |
| `databricks-tags-too-many` | More than 50 tags on a table or schema, counting the product's own tags with the governance labels, or more than 1,000 column tags on a table *(since 0.28.0, [forge-cli #831](https://github.com/Agenticstiger/forge-cli/pull/831))* | Remove labels until 50 or fewer remain, or classify 1,000 columns or fewer |
| `databricks-comment-unsafe` | A table or column description that holds a backslash (the provider escapes only quotes in `COMMENT '...'`, and Databricks reads a backslash in a literal as an escape, so a trailing one, or one before a quote, would break the literal) or `${` (Spark may substitute a variable there) | Remove the backslash, or write `$ {` for `${` |
| `databricks-certification-invalid` | The label `certification` has any value but `certified` (case ignored), on a product that is not `deprecated`. Unity Catalog's `system.certification_status` takes `certified` or `deprecated` | Set `labels.certification: certified` or remove it. Mark a deprecated product with `lifecycle.state: deprecated` |

The `fluid generate iac` and `fluid apply` runs print the refusal and exit before any resource is created. See [Databricks, Comments and product tags](../providers/databricks.md#comments-and-product-tags) and [Certification](../providers/databricks.md#certification). The kinds that came earlier (`databricks-region-invalid`, `databricks-region-conflict`, `databricks-row-filter-invalid` and the others) are described on [Databricks](../providers/databricks.md).

## AI and copilot

### copilot_missing_llm_api_key

`ERR_COPILOT_MISSING_LLM_API_KEY`. The documentation link lands on [`fluid secrets`](../cli/secrets.md).

- Run 'fluid ai setup' to configure a provider interactively
- Or set a provider key: OPENAI_API_KEY / ANTHROPIC_API_KEY / GEMINI_API_KEY
- For local models: --llm-provider ollama (no key required)
- For keyless authoring: run forge from your IDE (mcp-sampling) or --llm-provider claude-code

*(since 0.31.0, [forge-cli #881](https://github.com/Agenticstiger/forge-cli/pull/881))* `mcp-sampling` is removed; use `--llm-provider claude-code` (or `codex`, `cursor`, `kiro`) for keyless authoring.


### copilot_llm_key_withheld

*(since 0.45.0, [forge-cli #1190](https://github.com/Agenticstiger/forge-cli/pull/1190))* `ERR_COPILOT_LLM_KEY_WITHHELD`. The documentation link lands on [`fluid secrets`](../cli/secrets.md). A project `.env` that sets `DATABRICKS_HOST` together with its own `DATABRICKS_TOKEN` has been loaded, `DATABRICKS_API_BASE` is not set, and the `databricks` provider would send your LLM key to that workspace, so forge stops before it makes a request. The staged agents do not retry it. See [The databricks provider and a project's workspace](./llm-providers.md#the-databricks-provider-and-a-project-s-workspace).

- Export DATABRICKS_API_BASE (your model serving endpoint, `https://<workspace>/serving-endpoints`) in your shell or CI environment
- Or export DATABRICKS_HOST for your own Databricks workspace in your shell; it replaces the project's
- Or run the command outside this project

### copilot_missing_llm_model

`ERR_COPILOT_MISSING_LLM_MODEL`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Set FLUID_LLM_MODEL or pass --llm-model
- Run 'fluid ai setup' to pick a default model

### copilot_llm_model_preflight_failed

`ERR_COPILOT_LLM_MODEL_PREFLIGHT_FAILED`. The documentation link lands on [Typed CLI errors, Connectivity & secrets](./typed-cli-errors.md#connectivity-secrets).

- Check the provider API key and network connectivity
- For Ollama, start the local server and pull the requested model
- Pass --llm-model with a known-available model

### copilot_no_llm_provider

*(since 0.29.0, [forge-cli #852](https://github.com/Agenticstiger/forge-cli/pull/852))* `ERR_COPILOT_NO_LLM_PROVIDER`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md), where [No LLM provider is selected](./production-troubleshooting.md#no-llm-provider-is-selected) explains each message.

- Pass --llm-provider, for example anthropic, openai, gemini or ollama
- Or set FLUID_LLM_PROVIDER, or the API key of exactly one provider
- Or run 'fluid ai setup' to choose and save a provider
- Run 'fluid doctor' to see what forge would select

### model_not_found

`ERR_MODEL_NOT_FOUND`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid ai setup' to pick a model the provider actually serves
- List the provider's models, then pass --llm-model &lt;name&gt;

## Policy and sovereignty

### policy_compile_failed

`ERR_POLICY_COMPILE_FAILED`. The documentation link lands on [Sovereignty](../concepts/sovereignty.md).

- Check the agent-policy block in the contract; run 'fluid policy check &lt;contract&gt;'

### policy_compiler_crashed

*(since 0.20.0, [forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710))* `ERR_POLICY_COMPILER_CRASHED`. The documentation link lands on [`fluid policy compile`, Errors](../cli/policy-compile.md#errors).

- Run 'fluid validate &lt;contract&gt;': policy compile reads accessPolicy and exposes without validating them against the contract schema
- If the contract validates, re-run with 'fluid --log-level DEBUG policy compile &lt;contract&gt;' to see the compiler's traceback

### policy_compile_refused

*(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* `ERR_POLICY_COMPILE_REFUSED`. The documentation link lands on [`fluid policy compile`, Errors](../cli/policy-compile.md#errors).

- List in permissions what the role needs (read, insert, update, delete or write); grant ownership, schema privileges and administration in Snowflake itself
- Run 'fluid validate &lt;contract&gt;' to see the refusal with the grant's place

### policy_apply_failed

`ERR_POLICY_APPLY_FAILED`. The documentation link lands on [Sovereignty](../concepts/sovereignty.md).

- Run 'fluid policy check &lt;contract&gt;' to surface the offending rule before apply

### sovereignty_violation

`ERR_SOVEREIGNTY_VIOLATION`. The documentation link lands on [Sovereignty](../concepts/sovereignty.md).

- Move the offending binding into an allowed region, or widen 'sovereignty.allowedRegions' in the contract
- Run 'fluid validate &lt;contract&gt;' to see the same findings with full detail
- Set 'sovereignty.enforcementMode: advisory' to report a region outside 'allowedRegions' without blocking; a region in 'deniedRegions' blocks in every mode
- Pass --no-check-sovereignty to write the plan anyway (logged at WARNING; fluid apply keeps its own checks)

*([forge-cli #868](https://github.com/Agenticstiger/forge-cli/pull/868), since 0.30.0)* `fluid plan` raises it by default, before it writes a plan, when the contract's own sovereignty policy blocks; see [Sovereignty gate](../cli/plan.md#sovereignty-gate-since-0-15-0). The third suggestion is reworded and the fourth is new. Up to 0.29.0 the third read "Set 'sovereignty.enforcementMode: advisory' to report without blocking", although a region in `deniedRegions` blocks in every mode.

## Product authoring

### product_new_failed

`ERR_PRODUCT_NEW_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Check the target directory is writable and the productType is valid (SDP/ADP/CDP)
- Pick an empty/new target dir and pass --data-product-type SDP|ADP|CDP explicitly

### product_add_failed

`ERR_PRODUCT_ADD_FAILED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Run 'fluid validate' on the contract first; --type must be source|exposure|dq

### product_add_expose_not_found

`ERR_PRODUCT_ADD_EXPOSE_NOT_FOUND`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- The --expose target does not exist in the contract — list exposes with 'fluid status'
- Add the expose first, or target an existing exposeId

## Market and blueprints

### market_discovery_failed

`ERR_MARKET_DISCOVERY_FAILED`. The documentation link lands on [Typed CLI errors, Connectivity & secrets](./typed-cli-errors.md#connectivity-secrets).

- Check network access to the marketplace endpoint (FLUID_MARKET_URL)
- Bundled blueprints work offline: 'fluid market --blueprints'

The suggestion names `FLUID_MARKET_URL`, which the CLI does not read as of 0.18.1. The variables that apply are in [Environment variables](./environment-variables.md#variables-with-no-effect-in-0-18-1).

### missing_blueprint_parameter

`ERR_MISSING_BLUEPRINT_PARAMETER`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- The blueprint requires a parameter — pass it with --param key=value

### unsupported_binding, Snowflake kinds (0.53.0)

*(since 0.53.0, [forge-cli #1404](https://github.com/Agenticstiger/forge-cli/pull/1404), [forge-cli #1405](https://github.com/Agenticstiger/forge-cli/pull/1405), [forge-cli #1414](https://github.com/Agenticstiger/forge-cli/pull/1414))* A Snowflake refusal prints the same panel as the Databricks one, with a `kind`, the finding and a `remediation`; `fluid validate` prints the same finding as a validation error. Nothing is applied.

| Kind | Raised as | Triggered by | Fix |
| --- | --- | --- | --- |
| `column-type` | `unsupported_binding`, by `fluid validate`, `fluid generate iac` and `fluid apply` | A Snowflake table declares `bignumeric`, `bit`, `interval` or `hll`, or a length or fractional-second count that its type cannot take (`varchar(0)`, `time(12)`) | Declare the type the message names |
| `snowflake-column-names-collide` | `unsupported_binding`, by the same three | Two columns of one expose differ only by case (`loan_id`, `LOAN_ID`), which are one column in Snowflake | Keep one of them |
| `snowflake-role-missing` | `opentofu_plan_failed`, by `fluid apply` and `fluid plan --tofu` | `SHOW ROLES` lists no role of the exact name that a grant, column restriction or row filter names | Create the role, or correct its name in the contract |
| `snowflake-column-guard` | `opentofu_plan_failed`, by the same two | A table the module created earlier holds a plain column that is not written in upper case | Run the printed `ALTER TABLE ... RENAME COLUMN` statements once, then apply again |
| `snowflake-account` | `unsupported_binding`, by `fluid validate`, `fluid generate iac`, `fluid plan` and `fluid apply` for what the contract writes, and by `fluid apply` and `fluid plan --tofu` for an organization and account name the settings do not match; `opentofu_plan_failed`, by the same two, for a locator the session does not match | *(since 0.56.0, [forge-cli #1528](https://github.com/Agenticstiger/forge-cli/pull/1528))* `binding.location.account` is no account identifier, the exposes name different accounts, or the account is not the one the settings name | Point the Snowflake settings at the account the contract names, or correct the contract |

See [Snowflake checks](../cli/validate.md#snowflake-checks) and [Snowflake: what the plan reads from the account](../cli/plan.md#snowflake-what-the-plan-reads-from-the-account).

## Signing

### signing_bundle_missing

`ERR_SIGNING_BUNDLE_MISSING`. The documentation link lands on [`fluid verify-signature`](../cli/verify-signature.md).

- Produce the bundle first ('fluid bundle &lt;contract&gt; --format tgz'), then sign it

### signing_bundle_not_file

`ERR_SIGNING_BUNDLE_NOT_FILE`. The documentation link lands on [`fluid verify-signature`](../cli/verify-signature.md).

- The signing target must be a bundle file, not a directory
- Produce one with 'fluid bundle &lt;contract&gt; --format tgz', then sign that .tgz

### signing_key_ref_empty

`ERR_SIGNING_KEY_REF_EMPTY`. The documentation link lands on [`fluid verify-signature`](../cli/verify-signature.md).

- Provide a signing key reference (e.g. a cosign key or KMS key URI)
- See the signing setup in the supply-chain docs

### signing_config_not_file

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_SIGNING_CONFIG_NOT_FILE`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- --signing-config (fluid ship) and --trusted-root (fluid apply) take the path of a file: the signing config or the trusted root of a Sigstore of your own
- Check the path, or leave the flag out to use the public Sigstore (keyless) or no service at all (a key)

### signing_cosign_version_unknown

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_SIGNING_COSIGN_VERSION_UNKNOWN`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Signing with a key tells cosign 2 and cosign 3 to publish nothing in different ways, and 'cosign version' did not say which this is, so nothing was signed
- Check that 'cosign version' prints a GitVersion line, or install cosign 3

### apply_release_unsigned

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_APPLY_RELEASE_UNSIGNED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- --require-signed wants release.json.sigstore.json beside release.json, a regular file; this release has none that can be read
- Seal the release with 'fluid ship --release-dir &lt;dir&gt; --sign', or apply without --require-signed

### apply_release_signature_invalid

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_APPLY_RELEASE_SIGNATURE_INVALID`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- release.json does not verify for the signer named: it changed after it was signed, another signer signed it, or another cosign major version wrote the bundle
- Run 'cosign verify-blob' on release.json with its bundle for cosign's own reason

### apply_release_signature_undecided

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_APPLY_RELEASE_SIGNATURE_UNDECIDED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- cosign is not on PATH, did not answer in time, or cannot read the signer's key, so the signature could not be checked and nothing was applied
- Install cosign (https://docs.sigstore.dev), check the signer flags and run again

### apply_release_signature_changed

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_APPLY_RELEASE_SIGNATURE_CHANGED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- release.json changed between the check of its signature and the check of the release, so the file that was signed is not the file that was verified
- Run again on a release nobody is writing to

### apply_require_signed_signer

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_APPLY_REQUIRE_SIGNED_SIGNER`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- A keyless signer is named by its identity and its issuer together, each exact (--certificate-identity, --certificate-oidc-issuer) or an expression (--identity-regexp, --oidc-issuer-regexp); a key is named by --verify-key
- The signer flags need --require-signed, and a key and a keyless signer cannot be named together

### apply_require_signed_input

*(since 0.52.0, [forge-cli #1394](https://github.com/Agenticstiger/forge-cli/pull/1394))* `ERR_APPLY_REQUIRE_SIGNED_INPUT`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- --require-signed checks the signature of a sealed release folder; a contract, a plan or a bundle carries none
- Apply the release folder 'fluid ship --release-dir &lt;dir&gt; --sign' wrote, or leave out --require-signed and the flags that name its signer

### apply_expect_release_digest

*(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* `ERR_APPLY_EXPECT_RELEASE_DIGEST`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- --expect-release-digest, or FLUID_EXPECT_RELEASE_DIGEST, is sha256: and 64 lowercase hex digits. --require-signed needs it: a signature proves who signed a release, not that it is the one you mean
- Take the digest from the run that sealed the release ('fluid ship --release-dir' prints it) or from its approval, not from the folder you apply

### apply_expect_release_digest_input

*(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* `ERR_APPLY_EXPECT_RELEASE_DIGEST_INPUT`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- --expect-release-digest and FLUID_EXPECT_RELEASE_DIGEST name a sealed release; a contract, a plan, a bundle or a folder without release.json is none
- Apply the release folder 'fluid ship --release-dir &lt;dir&gt;' wrote, or unset the one the message names

### apply_release_unexpected

*(since 0.54.0, [forge-cli #1480](https://github.com/Agenticstiger/forge-cli/pull/1480))* `ERR_APPLY_RELEASE_UNEXPECTED`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- The release is not the one --expect-release-digest (or FLUID_EXPECT_RELEASE_DIGEST) names, so nothing was unpacked or applied. An older release of the same signer has a good signature too
- Apply the release that was approved, or take the digest again from the run that sealed this one, not from the folder you apply

## Schedule sync

### schedule_sync_dags_dir_missing

`ERR_SCHEDULE_SYNC_DAGS_DIR_MISSING`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Pass --dags-dir pointing at your Airflow DAGs directory

### schedule_sync_dags_dir_not_directory

`ERR_SCHEDULE_SYNC_DAGS_DIR_NOT_DIRECTORY`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- The --dags-dir value must be an existing directory
- Create it (mkdir -p) or point --dags-dir at your Airflow dags/ folder

### schedule_sync_unhandled_scheme

`ERR_SCHEDULE_SYNC_UNHANDLED_SCHEME`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Use a supported destination scheme (file / scp / git+ssh) for --to

The suggestion names a `--to` flag. `fluid schedule-sync` takes `--destination`, and its help lists `file`, `ssh`, `git+ssh`, `s3` and `gs` destinations. See [`fluid schedule-sync`](../cli/schedule-sync.md).

## Rollback

### rollback_product_id_empty

`ERR_ROLLBACK_PRODUCT_ID_EMPTY`. The documentation link lands on [Production troubleshooting](./production-troubleshooting.md).

- Pass the product id to roll back: fluid rollback &lt;product-id&gt;

## See also

- [Production troubleshooting](./production-troubleshooting.md): diagnosis and fix by event name
- [Typed CLI errors](./typed-cli-errors.md): the panel-style errors and their exit codes
- [Environment variables](./environment-variables.md): the variables the suggestions name
