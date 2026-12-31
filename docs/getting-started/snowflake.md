# Snowflake Quickstart

<CliCast
  src="/forge_docs/demos/snowflake-quickstart.svg"
  title="Snowflake quickstart — env, validate, plan, apply --mode dry-run"
  caption="The dry version: source the env file, validate --strict, plan against the account, render DDL via apply --mode dry-run. Click play above; full step-by-step below."
  width="920"
  insight="A recording from an earlier release. | --mode dry-run changes nothing in Snowflake and needs tofu. | Follow the steps below for the current commands."
/>

This is the first-time Snowflake path for Fluid Forge. It assumes you have run the [local quickstart](./README.md) and have a Snowflake account. Install the Snowflake extra first:

```bash
pip install "data-product-forge[snowflake]"
```

The commands on this page need:

- a Snowflake account and a sign-in for it
- an existing warehouse, named in `SNOWFLAKE_WAREHOUSE`
- `tofu` 1.12.0 or newer on your `PATH` for `fluid apply`, its dry run included, or `fluid apply --ensure-opentofu`
- the roles that your contract's grants name, already created in Snowflake

To scaffold a Snowflake contract of your own instead of cloning an example, run `fluid init my-product --quickstart --provider snowflake`. It writes a Bronze starter (`fluidVersion: 0.7.7`) bound to database `ANALYTICS_DB`, schema `PUBLIC` and a table with the name of the product (`MY_PRODUCT`), with a placeholder build; replace them before you plan. *(since 0.56.0)* The starter reads its account from `SNOWFLAKE_ACCOUNT`, so export it: earlier releases wrote `account: your_account`, which `fluid validate` now refuses. See [`fluid init`](../cli/init.md).

Use it in two stages:

- **Minimal starter path:** native SQL with the [`examples/snowflake/smoke`](https://github.com/Agenticstiger/forge-cli/tree/main/examples/snowflake/smoke) contract so you can get to a first successful deployment quickly.
- **Enterprise recommended path:** a dbt-snowflake workflow like [`examples/snowflake/billing_history`](https://github.com/Agenticstiger/forge-cli/tree/main/examples/snowflake/billing_history), with explicit environment-specific warehouse, database, schema, and role settings.

## Recommended Snowflake Defaults

For team environments, make these explicit in each environment:

- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_USER`
- `SNOWFLAKE_WAREHOUSE`
- `SNOWFLAKE_DATABASE`
- `SNOWFLAKE_SCHEMA`
- `SNOWFLAKE_ROLE`

For production and CI, prefer non-password auth in this order:

- key-pair auth via `SNOWFLAKE_PRIVATE_KEY_PATH`
- OAuth via `SNOWFLAKE_OAUTH_TOKEN`
- SSO via `SNOWFLAKE_AUTHENTICATOR` for interactive local use. *(since 0.50.2, [forge-cli #1317](https://github.com/Agenticstiger/forge-cli/pull/1317))* Set it in your shell, not in a project `.env`, which may set it only to `snowflake`: see [`SNOWFLAKE_AUTHENTICATOR` in a project file](../advanced/project-dotenv-trust.md#snowflake-authenticator-in-a-project-file)

Password auth is still supported as a fallback, but it should not be the default automation path.

## Minimal Starter Path

Start with the smoke example when you want the smallest path that still proves the full deployment cycle:

```bash
git clone --branch v0.54.0 https://github.com/Agenticstiger/forge-cli.git
cd forge-cli/examples/snowflake/smoke
```

::: warning A database or schema that already exists
*(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* An existing object that the OpenTofu state does not hold and that does not name this product is refused before anything is applied, and the refusal names it and the `ALTER ... SET COMMENT` statement that marks it. That includes a database or a schema that already exists. `--adopt-tables` takes it over when the plan imports it without replacing it, and nothing of it is compared with the contract. forge writes the product's id as the first line of the comment of each database, schema and table it creates (`FLUID product: <id>`). A database and a schema get it when forge creates them and keep their comment after that, so one that exists is never changed. Choose `SNOWFLAKE_DATABASE` with this in mind. See [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object).

The other way on is to export a database name that does not exist yet, or to declare the database as referenced in `packaging`, so forge writes into it without taking it over. For the smoke contract that also means raising `fluidVersion` to `0.7.6`, the first version that takes the block:

```yaml
fluidVersion: "0.7.6"
packaging:
  pool: analytics-pool
  containers:
    database: shared
    schema: isolated    # forge creates the schema, so give it a new name
    warehouse: shared
```
:::

Export your Snowflake settings:

```bash
export SNOWFLAKE_ACCOUNT="your-account"
export SNOWFLAKE_USER="your-user"
export SNOWFLAKE_WAREHOUSE="DEV_TRANSFORM_WH"
export SNOWFLAKE_DATABASE="DEV_ANALYTICS"
export SNOWFLAKE_SCHEMA="COMMUNITY_SMOKE"
export SNOWFLAKE_ROLE="TRANSFORMER"
export SNOWFLAKE_PRIVATE_KEY_PATH="/secure/path/to/snowflake_user_key.p8"
export SNOWFLAKE_PRIVATE_KEY_PASSPHRASE="optional-passphrase"
```

If you are doing an ad-hoc local smoke test and do not have key-pair or OAuth configured yet, password auth still works as a fallback. For non-interactive runs, use key-pair or OAuth rather than browser SSO.

Run the happy path:

```bash
fluid doctor --contract contract.fluid.yaml --operation apply --live
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
fluid apply contract.fluid.yaml --mode amend-and-build --yes
fluid verify contract.fluid.yaml --strict
```

What each command is doing:

- `fluid doctor --live` signs in with the credential in your environment and asks Snowflake who you are. It changes nothing.
- `fluid validate` checks the contract shape against the FLUID schema.
- `fluid plan` previews the Snowflake objects and SQL actions before execution.
- `fluid apply --mode amend-and-build` creates the database, schema and table and then runs the embedded SQL build. A plain `fluid apply` runs no build. An existing database or schema that the OpenTofu state does not hold and that does not name this product is refused *(since 0.54.0)*: see the warning above.
- `fluid verify --strict` checks the deployed Snowflake table against the contract schema and fails on critical drift, such as a missing column or a type mismatch.

`fluid auth status snowflake` is another check. It signs in with the Snowflake connector, and falls back to Snowflake's SnowSQL client only when no password, key, OAuth token or authenticator is set.

## Enterprise Recommended Path

For production teams, prefer a dbt-snowflake workflow:

- keep transformation logic in dbt
- keep Snowflake runtime settings explicit per environment
- use key-pair or OAuth for automation instead of password auth
- run `validate`, `plan`, `apply`, and `verify` in CI
- keep governance and access policy checks in the same contract review flow

The repo example for that pattern is [`examples/snowflake/billing_history`](https://github.com/Agenticstiger/forge-cli/tree/main/examples/snowflake/billing_history). It does not ship a dbt project: point the build's `repository` at yours before you apply. Until then `fluid plan` notes that the dbt project is not bound, and `fluid apply --mode amend-and-build` creates the table, skips the build and exits 1, so the table stays empty.

*(since 0.54.0, [forge-cli #1454](https://github.com/Agenticstiger/forge-cli/pull/1454))* That contract has a `completeness` rule, so the first `fluid apply` also attaches a data metric function. Snowflake runs it on each change of the table, unless the table has a `DATA_METRIC_SCHEDULE` of its own, as serverless compute billed to your account. The functions need Enterprise Edition, and the role that owns the table needs `EXECUTE DATA METRIC FUNCTION ON ACCOUNT`. To attach none, set `contract.dq.monitoring.enabled: false` on the expose. See [Quality rules as data metric functions](../providers/snowflake.md#quality-rules-as-data-metric-functions).

Recommended review/deploy sequence:

```bash
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
fluid policy-check contract.fluid.yaml
fluid policy-compile contract.fluid.yaml --env dev --out runtime/policy/bindings.json
fluid apply contract.fluid.yaml --mode amend-and-build --yes
fluid verify contract.fluid.yaml --strict
fluid test contract.fluid.yaml
```

## Governance Notes

What each command does with a Snowflake contract:

- `fluid policy-check` validates the governance declarations in the contract.
- `fluid policy-compile` lists the grants that `accessPolicy.grants` asks for, as Snowflake RBAC bindings.
- `fluid policy-apply` applies nothing on Snowflake.
- `fluid apply` creates the database, schema and table, and *(since 0.54.0)* refuses an existing one that the OpenTofu state does not hold and that does not name this product, unless you pass `--adopt-tables` (see [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object)). *(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* It also grants the roles in `accessPolicy.grants` and creates the masking policies and row access policy the contract declares. The roles must already exist.
- `fluid verify` checks the deployed schema and drift. Through 0.50.1 it does not audit grants. *(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313), [forge-cli #1324](https://github.com/Agenticstiger/forge-cli/pull/1324))* It now also reads back the grants, masking policies and row access policy the contract declares, and the attribution tags of a table that declares one of those: see [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags).

The field-by-field table is in [Snowflake-native security](../providers/snowflake.md#snowflake-native-security), and the team review flow is in the [Snowflake walkthrough](../walkthrough/snowflake.md#step-4-platform-engineer-reviews-the-snowflake-details).

## Where To Go Next

- Provider reference: [Snowflake Provider](/forge_docs/providers/snowflake)
- Team review flow: [Snowflake Team Collaboration](/forge_docs/walkthrough/snowflake)
- Local-first onboarding: [Getting Started](/forge_docs/getting-started/)
