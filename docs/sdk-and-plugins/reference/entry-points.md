# Entry points reference

`data-product-forge` discovers external functionality through Python entry-points. Each line in your `pyproject.toml` registers one plugin under one group. This table lists, for CLI 0.38.0 and `data-product-forge-custom-scaffold` 0.5.0, which code walks each group:

| Group | Walked by |
|---|---|
| `fluid_build.commands` | `cli/bootstrap.py` (lazily: a plugin is imported when its command runs) |
| `fluid_build.alert_notifiers`, `fluid_build.alert_defaults` | *(since 0.38.0)* The DAG renderers and `fluid validate`, by name, when a route names the kind or a contract is rendered. See [`AlertNotifier`](./roles.md#alertnotifier-maintenanceaction-and-commandplugin). |
| `fluid_build.maintenance_actions` | *(since 0.38.0)* `fluid plan`, `fluid apply` and `fluid validate`, by name, when a contract's `iceberg.maintenance.actions` names the kind. See [`MaintenanceAction`](./roles.md#alertnotifier-maintenanceaction-and-commandplugin). |
| `fluid_build.extension_validators` | `cli/validate.py` |
| `fluid_build.extension_schemas` | `fluid_build/extension_schemas.py` (the `fluid forge` copilot) |
| `fluid_build.apply_hooks` | `cli/apply.py` |
| `fluid_build.custom_scaffolds` | `fluid generate artifacts --emit custom-scaffold` (*since 0.38.0*), which holds each `entrypoint` bundle to the allow/block policy before the engine runs, and the `data-product-forge-custom-scaffold` engine, which looks a plugin up by entry-point name when `fluid custom-scaffold` runs. `fluid plugins` lists the group as dispatched. |
| `fluid_build.providers` | `providers/__init__.py` (provider discovery for `fluid apply` and `--provider`) |
| `fluid_build.validators` | `cli/validate.py`, through `plugin_manager.collect_validator_findings` |
| `fluid_build.catalog_adapters` | `cli/publish.py`, through `plugin_manager.dispatch_catalog_adapters` |
| `fluid_build.iac_providers` | `iac/registry.py` (the IaC emitter) |

`fluid plugins` also lists `fluid_build.modeling_techniques`, `fluid_build.source_adapters` and `fluid_build.llm_providers`, which feed the `fluid forge` copilot (modeling techniques, catalog source adapters, and third-party LLM providers for `--llm-provider`). They are governed by the same allow/block policy as the groups above.

## The CLI-level groups

These hook into specific CLI subcommands and take functions.

| Group | Hooks into | Plugin shape | Failure mode |
|---|---|---|---|
| `fluid_build.commands` | `cli/bootstrap.py::register_core_commands` (CLI startup) | A callable `(subparsers) -> None`, such as `register(subparsers)` | Plugin load or callable exception → WARN log, CLI continues. A command name that is already taken → the plugin is skipped whole, with a WARN naming it and the command |
| `fluid_build.extension_validators` | `cli/validate.py::_run_extension_validators` (during `fluid validate`) | `validate(extensions_block: dict, errors: list[str]) -> None` | Plugin exception → folded into `ValidationResult.errors`, validate continues |
| `fluid_build.extension_schemas` | `fluid_build/extension_schemas.py::iter_extension_schemas` (during `fluid forge` generate + pre-emit validate) | `get_extension_schema(fluid_version: str \| None = None) -> dict` | Plugin exception → skipped (logged by type, redacted); discovery fails open to `{}` |
| `fluid_build.apply_hooks` | `cli/apply.py::_run_apply_hooks` (during `fluid apply`) | `hook(contract_dir: Path, contract: dict, errors: list[str]) -> None` | Plugin exception → recorded as error, apply aborts unless `--force-pattern-drift` |

## `fluid_build.commands` — add CLI subcommands

For when your plugin needs its own `fluid <name>` top-level command.

### Signature

```python
import argparse

def register(subparsers: argparse._SubParsersAction) -> None:
    """Called at CLI bootstrap. Add your subparser(s) to the subparsers group."""
    p = subparsers.add_parser("my-command", help="What it does")
    p.add_argument("--option", help="...")
    p.set_defaults(func=_run_my_command)


def _run_my_command(args, logger):
    """Your command's body."""
    logger.info("running my-command")
    return 0   # exit code
```

### Registration

```toml
[project.entry-points."fluid_build.commands"]
my-command = "my_pkg.cli:register"
```

The value is `module:callable`, pointing at a callable that takes the subparsers and returns nothing: `(subparsers) -> None`. It is called whatever it is named (`register` is the usual name, not a rule), and an instance of a class with `__call__` works the same. It does not point at a class.

### Command names are new ones

*(since 0.39.0, [forge-cli #1065](https://github.com/Agenticstiger/forge-cli/pull/1065))* A plugin may add **new command names only**. The callable gets the subparsers with an `add_parser` that refuses the name of a core command or one of its aliases, the name of another plugin's command, and a name it already added once. The core names stay reserved when the build profile leaves a command out. Refusal is a typed `PluginCommandShadowError`, the same on every Python from 3.10 to 3.14.

The plugin is skipped whole: the commands it had added before the refusal are taken back, the other plugins still load, and one warning names the plugin and the command, never the exception:

```text
cli_plugin_command_shadow: CLI plugin 'shadow' was not loaded: it asked for the command 'apply', which is already taken (a fluid command, or another plugin's). A plugin may add new command names only; none of its commands was registered.
```

Before 0.39.0, a plugin that added a core command's name replaced the core command without a word on Python 3.10, and on Python 3.11 and later argparse failed with `conflicting subparser` (`Failed to load CLI plugin <name>: ArgumentError`) and left the plugin half registered. `fluid describe --commands`, which loads every plugin, gives the same warning. A plugin that caught the refusal and went on is skipped all the same, and the guard is not a sandbox: plugins are in-process Python.

### Discovery + failure

- Discovered at CLI startup by `register_core_commands()` in `cli/bootstrap.py`.
- If `ep.load()` raises (broken import, missing dependency) → logged at WARNING (prefix: `"Failed to load CLI plugin <name>: ..."`), CLI continues.
- If the plugin's callable raises → same WARN-and-continue.
- If it asks for a command name that is already taken → the plugin is skipped whole, with `cli_plugin_command_shadow` (since 0.39.0): see [Command names are new ones](#command-names-are-new-ones).
- Plugin exception text is **redacted** with the global secret-scanner before being logged.

### Source

[`fluid_build/cli/bootstrap.py`](https://github.com/Agenticstiger/forge-cli/blob/main/fluid_build/cli/bootstrap.py) — search for `fluid_build.commands` to find the loop.

## `fluid_build.extension_validators` — validate `contract.extensions.*`

For when you've defined a custom sub-key of `contract.extensions` (e.g. `contract.extensions.customScaffold`) and want to validate it as part of `fluid validate`.

This is **different from** the `fluid_build.validators` group (see below) — extension-validators run on a sub-key of `contract.extensions`, validators run on the whole contract.

### Signature

```python
from typing import Any, Dict, List


def validate(extensions: Dict[str, Any], errors: List[str]) -> None:
    """Called during `fluid validate`. `extensions` is contract.extensions.

    Inspect your own sub-key, append error strings to `errors`. Other plugins'
    sub-keys are ignored. The CLI namespaces your errors as
    `extensions.<ep-name>: <message>` automatically.
    """
    my_block = extensions.get("myKey")
    if my_block is None:
        return  # not opted in to this extension — pass through
    # ... your validation logic
    if missing_field:
        errors.append("required field 'foo' missing")
```

### Registration

```toml
[project.entry-points."fluid_build.extension_validators"]
myKey = "my_pkg.validation:validate"
```

The entry-point **name** is the sub-key your validator claims. The error namespace in CLI output is `extensions.<name>: ...`.

### Discovery + failure

- Discovered at the start of `fluid validate` by `_run_extension_validators()` in `cli/validate.py`.
- Short-circuits if `contract.extensions` is absent or empty — your validator is never called.
- If `ep.load()` or `validate()` raises → captured, redacted, recorded as a single error in the ValidationResult (`extensions: validator <name> raised: <message>`). `fluid validate` continues with other validators.
- Plugin-supplied error messages are pre-redacted before reaching `ValidationResult.errors`.

### Example

The `data-product-forge-custom-scaffold` package uses this group to validate the `contract.extensions.customScaffold` block — see [its pyproject.toml](https://github.com/Agenticstiger/data-product-forge-custom-scaffold/blob/main/pyproject.toml#L60).

## `fluid_build.extension_schemas` — make `contract.extensions.*` AI-native

The companion to `extension_validators` (new in CLI **0.8.9**). Where the validator *checks* a `contract.extensions.<key>` block, the schema provider *describes* it: it returns the JSON-Schema for the block so the **`fluid forge` copilot** can **generate** a valid block and **pre-validate** it before writing the contract.

Without this, the core contract schema treats `extensions` as `additionalProperties: true` — the copilot has no idea what shape your sub-key takes, so AI-authored contracts never include it. Register a schema provider and your extension is handled like a first-class contract field, with **zero per-extension CLI changes** — the entry-point group *is* the entire contract.

### Signature

```python
from typing import Any, Optional


def get_extension_schema(fluid_version: Optional[str] = None) -> dict[str, Any]:
    """Return the draft-07 JSON-Schema for your contract.extensions.<key> block.

    `fluid_version` is the target contract version (e.g. "0.7.4") so a provider
    can return a version-specific schema; ignore it if your schema is stable.
    The dict describes the data *under* the extension key.
    """
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "type": "object",
        "required": ["..."],
        "properties": {"...": {"type": "string"}},
    }
```

A zero-argument provider (`get_extension_schema()`) is also accepted.

### Registration

```toml
[project.entry-points."fluid_build.extension_schemas"]
myKey = "my_pkg.validation:get_extension_schema"
```

The entry-point **name** is the `contract.extensions` sub-key the schema describes — match the name you registered under `fluid_build.extension_validators` so the same block is both generated and validated.

### Discovery + failure

- Enumerated by `iter_extension_schemas()` in `fluid_build/extension_schemas.py`. The `fluid forge` copilot injects every discovered schema into the modeler prompt (so the LLM can propose a valid block under `source_summary.proposed_extensions`), keeps only proposals that validate against the schema, and runs the matching `extension_validators` on the emitted block **before** the contract is written — so a malformed block is repaired, not shipped.
- Per-plugin isolation: a provider that fails to load, raises, or returns a non-`dict` is skipped — logged by exception **type** only (so a secret-bearing message can't leak) — and never drops the other providers. Discovery fails open to `{}`.
- A no-op when no provider is installed: the copilot prompt is byte-identical to before, so contracts that don't use extensions are unaffected.

### Example

`data-product-forge-custom-scaffold` advertises the schema for `contract.extensions.customScaffold` from the same module that validates it — see [its `validation.py`](https://github.com/Agenticstiger/data-product-forge-custom-scaffold/blob/main/src/data_product_forge_custom_scaffold/validation.py). The SDK ships a reference `iter_extension_schemas()` helper (`from fluid_sdk import iter_extension_schemas`) for plugin authors and conformance tests.

## `fluid_build.apply_hooks` — runtime invariant checks at `fluid apply`

For checks that fire **during apply**, not during validate. State that depends on the runtime environment (env vars, filesystem, lockfile presence) goes here.

### Signature

```python
from pathlib import Path
from typing import Any, Dict, List


def hook(contract_dir: Path, contract: Dict[str, Any], errors: List[str]) -> None:
    """Called during `fluid apply`, after contract load, before any provider.

    `contract` is a deep copy — mutations here do NOT affect the rest of apply.

    Append messages to `errors` to fail the apply; leave it empty to pass.
    Errors are pre-redacted before logging.
    """
    # ... your logic
    if violation_detected:
        errors.append("my-hook: explain what's wrong and how to fix it")
```

### Registration

```toml
[project.entry-points."fluid_build.apply_hooks"]
my-hook = "my_pkg.hook:hook"
```

The entry-point name surfaces in the error namespace (`apply hook 'my-hook' raised: ...`) and in any tooling that reads `importlib.metadata.entry_points(group='fluid_build.apply_hooks')`.

### Discovery + failure

- Discovered at the start of `fluid apply` by `_run_apply_hooks()` in `cli/apply.py`.
- Each hook receives a fresh `copy.deepcopy(contract)`. A buggy or malicious hook cannot corrupt the contract for the rest of apply or for other hooks.
- If `ep.load()` or your hook function raises → captured as `apply hook '<name>' raised: <exception>` and added to the errors list. Apply continues evaluating other hooks before deciding to abort.
- Plugin exception text is pre-redacted before reaching logs or errors.
- After all hooks run, if any errors were appended:
  - Without `--force-pattern-drift` → `fluid apply` aborts with exit code 1.
  - With `--force-pattern-drift` → errors are downgraded to WARNINGs and apply continues. Audit-friendly: the WARN line appears in stdout/log.

### What hooks know about the target environment

**Since CLI `0.11.0`:** apply hooks receive the resolved `--env` value via backward-compatible signature dispatch (pluggy's `argnames` opt-in model). A legacy 3-parameter hook `(contract_dir, contract, errors)` is called unchanged; a hook declaring a keyword-compatible `env` parameter or `**kwargs` receives `env=<value>`; a hook with a 4th positional slot or `*args` receives it positionally. A callable whose signature cannot be introspected falls back to the legacy 3-argument call. The `contract` remains post-overlay (env values baked in).

```python
import os


def hook(contract_dir, contract, errors, env=None):
    # env == "prod" when `fluid apply --env prod` ran; None when --env was omitted.
    if env == "prod" and not os.environ.get("PROD_DEPLOY_KEY"):
        errors.append("my-hook: PROD_DEPLOY_KEY is not set")
```

The value is the argparse-validated `--env` string, or `None` when the flag was omitted, so an env-aware hook must handle `None`.

Two other signals are still available, and are what a hook that has to keep the legacy 3-parameter signature reaches for:

- **Runner-set convention env var.** Have your CI runner / deploy script `export DEPLOY_ENV=...` (or your team's chosen name) before invoking `fluid apply`. The hook reads that env var. This is the pattern used in the [apply-hook example](../examples/apply-hook-prod-key-guard.md) and [journey](../journeys/apply-hook.md). Note the failure mode the `env` parameter avoids: if CI forgets to export the var, the guard silently passes.
- **Branch on post-overlay contract values.** If your contract carries an env-distinguishing field (e.g. `metadata.deploy_target` set differently per env in the overlay), the hook can read it. Brittle — couples to contract content.

### Example

The [apply-hook-prod-key-guard example](../examples/apply-hook-prod-key-guard.md) is a fully-runnable hook. The [apply-hook journey](../journeys/apply-hook.md) is the full walkthrough. To test a hook through the real `fluid apply`, with the hook installed as an entry point and a fake service behind it, see [the test kit](./testing-kit.md#an-example-testing-an-apply-hook).

## The role-level groups (for plugin classes)

These register plugin **classes** so the runtime knows which subclass corresponds to which user-facing name.

| Group | Plugin class | Discovered by |
|---|---|---|
| `fluid_build.custom_scaffolds` | `CustomScaffold` subclass | The `data-product-forge-custom-scaffold` entry-point resolver, when `fluid custom-scaffold` runs |
| `fluid_build.providers` | `InfraProvider` subclass | The provider registry (`providers/__init__.py`) |
| `fluid_build.validators` | `Validator` subclass | `fluid validate` |
| `fluid_build.catalog_adapters` | `CatalogAdapter` subclass | `fluid publish` |
| `fluid_build.iac_providers` | IaC provider | The IaC emitter |

### Registration shape

All four follow the same pattern — the **value** is `module:ClassName` (pointing at the class, not an instance, not a function):

```toml
[project.entry-points."fluid_build.custom_scaffolds"]
hello = "hello_scaffold.scaffold:HelloScaffold"

[project.entry-points."fluid_build.validators"]
steward-required = "my_validators.steward:StewardRequired"
```

Multiple registrations per group are fine — both `steward-required` and `cost-center-required` in the same package register independently.

### When to use which

| You want to… | Use |
|---|---|
| Register a `CustomScaffold` plugin discovered via `source.kind: entrypoint` in a contract | `fluid_build.custom_scaffolds` |
| Register a `Validator` plugin that runs at `fluid validate` | `fluid_build.validators` |
| Register an `InfraProvider` for `fluid apply` to dispatch to | `fluid_build.providers` |
| Register a `CatalogAdapter` that `fluid publish` runs | `fluid_build.catalog_adapters` |

## Shipping an IaC plugin

*(from 0.27.0)* A package adds a platform to `fluid generate iac` and `fluid apply` with an `fluid_build.iac_providers` entry point. The entry-point name is the platform:

```toml
[project.entry-points."fluid_build.iac_providers"]
onprem = "my_pkg.iac:OnPremIacPlugin"
```

The target is a class (instantiated with no arguments) or an instance that implements `fluid_build.iac.base.IacProviderPlugin`; `binding.platform: onprem` then selects it.

- **It loads on first use.** Only the entry-point name is read at startup. The plugin is imported the first time a contract's `binding.platform` (or `fluid generate iac --provider`) needs it, so `fluid --help` and `fluid providers` run no plugin code. The allow/block lists and the reserved names are checked before the import; the plugin's `requires_cli` is checked right after it.
- **The schema decides which platforms exist.** `binding.platform` is a closed enum in every shipped schema, so a plugin serves a platform the schema lists and no built-in emitter serves (`kubernetes`, `postgres`, `kafka`). Opening the enum is a schema change.
- **Selecting it.** A contract's `binding.platform` is auto-detected. The global `--provider` flag accepts built-in providers only.
- **Built-in names are reserved.** An entry point that claims `aws`, `gcp`, `snowflake`, `confluent`, `databricks`, an alias of one (`s3`, `glue`, `athena`, `google`, `gcs`, `bigquery`, `duckdb`, ...) or `local` is skipped without being imported, with a WARNING `iac_provider_name_reserved` that names its distribution. The plugin's own `name`, the Terraform provider's local name, is not reserved.
- **The operator grant.** A plugin replaces a built-in only when the operator adds a distribution-qualified entry to `FLUID_PLUGINS_ALLOWLIST`, such as `acme-fluid-aws:aws`. A qualified entry restricts no other plugin. A bare allowlist that omits the name, or a blocklist entry for it, cancels the grant. See the [trust model](./trust-model.md#operator-governance-—-allowlist-and-blocklist).
- **Retired names can never be granted.** `redshift` and `datamesh-manager` are skipped whatever the allowlist says.
- **Two distributions shipping one name are both refused.** For a name that is not reserved, a WARNING `iac_provider_name_ambiguous` names both and neither is imported; block the name with `FLUID_PLUGINS_BLOCKLIST` or uninstall one.
- **Names compare case-insensitively, with `-` equal to `_`**, in the allow and block lists and in the platform name.
- **Two optional capabilities for `fluid plan`.** *(not yet in a release, [forge-cli #1188](https://github.com/Agenticstiger/forge-cli/pull/1188))* `fluid plan` runs the refusals `emit` raises before it writes `plan.json` (see [What `fluid plan` refuses](../../cli/plan.md#what-fluid-plan-refuses)). A plugin can help it with two optional members of `IacProviderPlugin`. `emit_refusals(contract)` returns the `UnsupportedBindingError`s that `emit` would raise for the contract, as a list (empty when none), without reaching a network or a credential and without building the module; the plan raises the first one. Without it, the plan builds the module in memory. List first the refusals that hold whatever the environment is, and last the ones that name `environment_refusals`. `environment_refusals` is a dict from a refusal `kind` to what the operator must set (`"<kind>": "<what the operator must set>"`), for the kinds that depend on the environment alone, such as a warehouse id or an operator allowlist: the plan then warns `apply refuses unless <what the operator must set>` instead of failing, since the plan and the apply may run with different variables. Neither is required.
- **Testing it.** `installed_plugin` from the [test kit](./testing-kit.md#providers-and-iac-emitters) registers the entry point for one test and resets the IaC registry on the way in and out, so `fluid generate iac` finds the plugin inside the test and not after it.

## Several groups from one package

```toml
# pyproject.toml — one package registering against eight groups

# CLI-level extension points (functions)
[project.entry-points."fluid_build.commands"]
my-cmd = "my_pkg.cli:register"

[project.entry-points."fluid_build.extension_validators"]
myKey = "my_pkg.ext_validate:validate"

[project.entry-points."fluid_build.extension_schemas"]
myKey = "my_pkg.ext_validate:get_extension_schema"

[project.entry-points."fluid_build.apply_hooks"]
my-hook = "my_pkg.hook:check"

# Role-level plugin registration (classes)
[project.entry-points."fluid_build.custom_scaffolds"]
my-scaffold = "my_pkg.scaffold:MyScaffold"

[project.entry-points."fluid_build.validators"]
my-rule = "my_pkg.validator:MyValidator"

[project.entry-points."fluid_build.providers"]
my-cloud = "my_pkg.provider:MyProvider"

[project.entry-points."fluid_build.catalog_adapters"]
my-catalog = "my_pkg.catalog:MyCatalogAdapter"
```

Each line is independent: register only the groups your plugin needs. A package can register against multiple groups (e.g. a scaffold + its associated validator both ship from the same plugin).

A `fluid_build.providers` entry point follows the same rules as an IaC plugin (from 0.27.0): only its name is read until a command uses the provider, and the built-in names `aws`, `gcp`, `snowflake`, `databricks` and `local` are reserved. An entry point that claims one is skipped without being imported, with a WARNING `provider_builtin_name_reserved` that names its distribution, unless the operator grants it with a distribution-qualified `FLUID_PLUGINS_ALLOWLIST` entry such as `acme-fluid-gcp:gcp`. Calling `register_provider` for a built-in name from your own code is refused the same way; it only accepts the in-tree class (or an explicit `override=True`).

## Inspecting what's registered

[`fluid plugins`](/forge_docs/cli/plugins.html) lists installed plugins per group with their allow/block status. It is the primary way to confirm a plugin registered:

```bash
fluid plugins                  # human table, grouped by role
fluid plugins list --role provider
fluid plugins list --detailed  # loads ALLOWED plugins to show declared metadata
fluid plugins list --json      # machine-readable, every group keyed
```

```text
🔌 Installed FLUID plugins (by role):

  command  (1)
    • generate-custom-scaffold     allowed
      from=data-product-forge-custom-scaffold 0.5.0

  custom_scaffold  (1)
    • hello                        allowed
      from=hello-scaffold 0.1.0

  extension_schema  (1)
    • customScaffold               allowed
      from=data-product-forge-custom-scaffold 0.5.0

  extension_validator  (1)
    • customScaffold               allowed
      from=data-product-forge-custom-scaffold 0.5.0

  provider  (5)
    • aws                          allowed
      from=data-product-forge 0.38.0
    • databricks                   allowed
      from=data-product-forge 0.38.0
    ...
```

(Output from CLI 0.38.0 with the scaffold engine and the quickstart plugin installed, trimmed after the `databricks` provider.) The engine registers one command, `generate-custom-scaffold`, which adds the subcommand `fluid custom-scaffold`, and the `customScaffold` extension schema and validator that `fluid validate` and the `fluid forge` copilot read. In 0.18.1 the same listing carried a `— NOT DISPATCHED` label on `custom_scaffold`, because no code in the CLI walked the group; 0.38.0 lists it as dispatched.

The `--json` form emits an object keyed by group (`alert_defaults`, `alert_notifier`, `apply_hook`, `catalog`, `command`, `custom_scaffold`, `extension_schema`, `extension_validator`, `iac_provider`, `importer`, `llm_provider`, `maintenance_action`, `modeling_technique`, `provider`, `secret_resolver`, `source_adapter`, `validator`), each value a list of `{name, group, allowed, dispatched, distribution}`. The `hello` entry reads:

```json
{
  "allowed": true,
  "dispatched": true,
  "distribution": "hello-scaffold 0.1.0",
  "group": "fluid_build.custom_scaffolds",
  "name": "hello"
}
```

If you'd rather not shell out, the `importlib.metadata` one-liner is an equivalent fallback:

```bash
python -c "
from importlib.metadata import entry_points
for group in ('fluid_build.commands', 'fluid_build.custom_scaffolds',
              'fluid_build.validators', 'fluid_build.apply_hooks',
              'fluid_build.extension_validators', 'fluid_build.extension_schemas',
              'fluid_build.providers', 'fluid_build.catalog_adapters',
              'fluid_build.iac_providers'):
    eps = list(entry_points(group=group))
    if eps:
        print(f'{group}:')
        for ep in eps:
            print(f'  {ep.name} ({ep.value})')
"
```

Either is your sanity check after `pip install` — if a plugin doesn't show up, the entry-point didn't register (most often: forgot `pip install -e .` after editing `pyproject.toml`).

## Plugin governance

The CLI gates the code-executing entry-point groups **before load** with two operator env vars (the scaffold engine applies the same policy to `fluid_build.custom_scaffolds` itself, and so does `fluid generate artifacts --emit custom-scaffold`):

- **`FLUID_PLUGINS_ALLOWLIST`** — comma-separated entry-point names; if it holds a bare name, only listed names load. A `<distribution>:<name>` entry only grants that distribution an override of a reserved built-in name and restricts nothing (from 0.27.0).
- **`FLUID_PLUGINS_BLOCKLIST`** — comma-separated entry-point names; these never load, and the blocklist wins over the allowlist.

Names match case-insensitively, with `-` and `_` treated as the same character (from 0.27.0).

A blocked plugin's code never executes. Governed groups: `providers`, `validators`, `catalog_adapters`, `commands`, `apply_hooks`, `extension_schemas`, `extension_validators`, `modeling_techniques`, `source_adapters`, `iac_providers`, `llm_providers`, and `custom_scaffolds` (enforced by the engine, and by `fluid generate artifacts --emit custom-scaffold` before it calls the engine). `fluid plugins` surfaces each plugin's allow/block status.

An opt-in compat gate, **`FLUID_PLUGIN_STRICT_COMPAT=1`**, makes the CLI refuse to register a provider plugin whose declared `requires_cli` (a PEP 440 specifier from the SDK's `PluginMetadata`) the running CLI version does not satisfy. Default (unset) is warn-only. `fluid plugins` marks such a plugin `INCOMPATIBLE (requires_cli)`. See the [trust model](./trust-model.md#operator-governance-—-allowlist-and-blocklist) for the full operator story.

## Trust model

Plugins are uncontained Python loaded into the CLI process. The CLI defends against three failure modes automatically:

- **Crashes** — plugin loads and invocations are wrapped in `try/except`.
- **Contract mutation** (apply hooks only) — each hook receives `copy.deepcopy(contract)`.
- **Credential leak in error messages** — plugin exception text is pre-scrubbed with `redact_secret_text` before reaching logs.

What it does **not** defend against: arbitrary `os.system` calls inside plugin code, infinite loops (no per-plugin timeout), resource exhaustion. Trust = pip trust. Full statement: [Trust model](./trust-model.md).

## Source

- Bootstrap loop: [`fluid_build/cli/bootstrap.py::register_core_commands`](https://github.com/Agenticstiger/forge-cli/blob/main/fluid_build/cli/bootstrap.py)
- Extension validators loop: [`fluid_build/cli/validate.py::_run_extension_validators`](https://github.com/Agenticstiger/forge-cli/blob/main/fluid_build/cli/validate.py)
- Extension schema discovery: [`fluid_build/extension_schemas.py::iter_extension_schemas`](https://github.com/Agenticstiger/forge-cli/blob/main/fluid_build/extension_schemas.py)
- Apply hooks loop: [`fluid_build/cli/apply.py::_run_apply_hooks`](https://github.com/Agenticstiger/forge-cli/blob/main/fluid_build/cli/apply.py)
- Tests pinning all three: [`tests/test_cli_plugin_hooks.py`](https://github.com/Agenticstiger/forge-cli/blob/main/tests/test_cli_plugin_hooks.py)
