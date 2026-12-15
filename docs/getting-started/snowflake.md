# Snowflake Quickstart

<CliCast
  src="/forge_docs/demos/snowflake-quickstart.svg"
  title="Snowflake quickstart — env, validate, plan, apply --mode dry-run"
  caption="The dry version: source the env file, validate --strict, plan against the account, render DDL via apply --mode dry-run. Click play above; full step-by-step below."
  width="920"
  insight="Snowflake-ready in 4 commands. Live auth, real DDL, zero side effects. | Use --mode dry-run for pre-flight on every PR; drop it for production. | CREATE DATABASE / SCHEMA / TABLE / VIEW DDL is rendered for review before a single statement fires."
/>

This is the first-time Snowflake path for Fluid Forge. It assumes you have run the [local quickstart](./README.md) and have a Snowflake account. Install the Snowflake extra first:

```bash
pip install "data-product-forge[snowflake]"
```

To scaffold a Snowflake contract of your own instead of cloning an example, run `fluid init my-product --quickstart --provider snowflake`. It writes a Bronze starter (`fluidVersion: 0.7.4`) whose binding names placeholder values (`account: your_account`, `database: ANALYTICS_DB`, `schema: PUBLIC`); replace them before you plan. See [`fluid init`](../cli/init.md).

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
- SSO via `SNOWFLAKE_AUTHENTICATOR` for interactive local use. *(forge-cli [#1317](https://github.com/Agenticstiger/forge-cli/pull/1317), planned for 0.50.2, not yet in a release)* Set it in your shell, not in a project `.env`, which may set it only to `snowflake`: see [`SNOWFLAKE_AUTHENTICATOR` in a project file](../advanced/project-dotenv-trust.md#snowflake-authenticator-in-a-project-file)

Password auth is still supported as a fallback, but it should not be the default automation path.

## Minimal Starter Path

Start with the smoke example when you want the smallest path that still proves the full deployment cycle:

```bash
git clone https://github.com/Agenticstiger/forge-cli.git
cd forge-cli/examples/snowflake/smoke
```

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
fluid auth status snowflake
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
fluid apply contract.fluid.yaml --yes
fluid verify contract.fluid.yaml --strict
```

What each command is doing:

- `fluid auth status snowflake` validates the same Snowflake connection model the provider uses for real execution.
- `fluid validate` checks the contract shape against the FLUID schema.
- `fluid plan` previews the Snowflake objects and SQL actions before execution.
- `fluid apply` creates the database/schema/table path and runs the embedded SQL build.
- `fluid verify --strict` checks the deployed Snowflake table against the contract schema and fails on drift.

## Enterprise Recommended Path

For production teams, prefer a dbt-snowflake workflow:

- keep transformation logic in dbt
- keep Snowflake runtime settings explicit per environment
- use key-pair or OAuth for automation instead of password auth
- run `validate`, `plan`, `apply`, and `verify` in CI
- keep governance and access policy checks in the same contract review flow

The repo example for that pattern is [`examples/snowflake/billing_history`](https://github.com/Agenticstiger/forge-cli/tree/main/examples/snowflake/billing_history).

Recommended review/deploy sequence:

```bash
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
fluid policy-check contract.fluid.yaml
fluid policy-compile contract.fluid.yaml --env dev --out runtime/policy/bindings.json
fluid apply contract.fluid.yaml --yes
fluid verify contract.fluid.yaml --strict
fluid test contract.fluid.yaml
```

## Governance Notes

What each command does with a Snowflake contract on 0.18.1:

- `fluid policy-check` validates the governance declarations in the contract.
- `fluid policy-compile` lists the grants that `accessPolicy.grants` asks for, as Snowflake RBAC bindings.
- `fluid policy-apply` applies nothing on Snowflake: it exits 0 and says the provider has no standalone policy applier.
- `fluid apply` creates the database, schema and table and writes the table COMMENT. It does not grant the roles in `accessPolicy.grants`, and it does not create masking or row-access policies from `policy.authz.columnRestrictions`, `policy.privacy.masking` or `policy.privacy.rowLevelPolicy`; those fields validate and produce nothing on Snowflake.
- `fluid verify` checks the deployed schema and drift. Through 0.50.1 it does not audit grants. *(forge-cli [#1313](https://github.com/Agenticstiger/forge-cli/pull/1313) and [#1324](https://github.com/Agenticstiger/forge-cli/pull/1324), planned for 0.50.2, not yet in a release)* It now also reads back the grants, masking policies and row access policy the contract declares, and the attribution tags of a table that declares one of those: see [Grants, policies and tags](../cli/verify.md#grants-policies-and-tags).

Grant the roles with your own tooling, using the compiled bindings as the list. The field-by-field table is in [Snowflake-native security](../providers/snowflake.md#snowflake-native-security), and the team review flow that runs into this is in the [Snowflake walkthrough](../walkthrough/snowflake.md#step-4-platform-engineer-reviews-the-snowflake-details).

## Where To Go Next

- Provider reference: [Snowflake Provider](/forge_docs/providers/snowflake)
- Team review flow: [Snowflake Team Collaboration](/forge_docs/walkthrough/snowflake)
- Local-first onboarding: [Getting Started](/forge_docs/getting-started/)
