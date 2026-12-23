# Walkthrough: Snowflake Team Collaboration

**Time:** 15 minutes | **Difficulty:** Intermediate | **Prerequisites:** Snowflake account, Python 3.10+, git

<CliCast
  src="/forge_docs/demos/snowflake-real.svg"
  title="validate → plan → apply --mode dry-run → policy-apply --mode check"
  caption="The flow at full fidelity: live env credentials sourced, validate --strict, plan against the live account, apply --mode dry-run rendering DDL without firing it, and policy-apply --mode check over the compiled bindings. No DDL fires, no RBAC mutates: exactly what you'd run in a PR review before approving the merge. (The recording is from an earlier release. On 0.52.0, policy-apply --mode check prints that the snowflake provider has no standalone policy applier, and fluid apply writes the grants; see Step 4.)"
  width="920"
  insight="The PR pre-flight you wish you had — every reviewer sees the deployed-state diff before merge, not after. | DDL rendered, RBAC bindings dry-checked, drift detected — zero side effects on the live account. | Drop this 4-command chain into your PR-merge GitHub Action and incidents shift left of merge."
/>

---

## Overview

This walkthrough shows how three engineers collaborate on one Fluid Forge project from first draft to approved pull request:

- one repo
- one `contract.fluid.yaml`
- one reviewable `fluid plan`
- one PR that everybody can reason about

The scenario is a Snowflake BI/reporting data product called `customer_orders_weekly_revenue`. The team wants a clean analytics mart for finance dashboards without exposing unnecessary PII.

If you want the first successful Snowflake deployment rather than the review workflow, start with the [Snowflake quickstart](/forge_docs/getting-started/snowflake). This walkthrough assumes the team already has Snowflake access and is reviewing a contract in a normal PR process.

For shared environments, assume the team is using explicit environment-specific warehouse, database, schema, and role settings, plus secure authentication for automation. In practice that means key-pair or OAuth in CI, with browser SSO reserved for interactive local work.

### Roles

- **Data engineer** uses `fluid forge` to scaffold the first draft from a description of the local SQL, sample data and README.
- **Platform engineer** reviews Snowflake-specific deployment choices, RBAC, retention, and policy outputs.
- **Reviewer** signs off on the business shape and the deployment impact using the contract diff plus plan output.

::: warning Syntax note
This walkthrough now treats `fluid forge` as the public entry point. Older `fluid forge --mode copilot` examples are historical only.
:::

---

## Step 1: Starting Repo

Assume the repo already contains a few useful artifacts before anyone writes a FLUID contract:

```text
customer-orders/
├── data/
│   ├── raw_orders.parquet
│   └── customers.csv
├── sql/
│   └── weekly_revenue.sql
└── README.md
```

Those files hold the table names, column types, Snowflake hints and business vocabulary that the data engineer describes to `fluid forge`.

---

## Step 2: Data Engineer Drafts The Project

The data engineer starts with `fluid forge`:

```bash
pip install "data-product-forge[litellm]"   # needed by --llm-provider openai

fluid forge \
  --provider snowflake \
  --llm-provider openai \
  --llm-model gpt-4.1-mini

fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
```

At the keyboard, `fluid forge` asks for a description of the product. You can also pass it with `--context`, as text or a file path.

### What `fluid forge` Contributes

- sends your description and the FLUID skills to the model; on this path it does not read `data/`, `sql/` or `README.md`, so put the sources and columns in the description
- writes the first `contract.fluid.yaml` and checks it with `fluid validate`
- gives the data engineer a contract they can refine before opening a PR

With a coding agent instead (`--llm-provider claude-code`, for example), the agent works in the repository and can read those files itself.

The important handoff is not the chat transcript. It is the validated contract plus the generated plan.

---

## Step 3: Mock PR Opened By The Data Engineer

### PR Title

```text
feat: add Snowflake weekly revenue data product
```

### PR Body

```md
This PR adds the first FLUID contract for the Snowflake weekly revenue mart used by finance reporting.

I drafted it with `fluid forge` from a description of the repo's SQL and sample data, then tightened the generated contract by hand.

Changes in this PR:
- add `contract.fluid.yaml`
- target the Snowflake provider for the first deployment
- add Snowflake RBAC grants for analytics readers and engineering writers
- expose weekly revenue metrics for downstream BI dashboards

Commands run:
- `fluid validate contract.fluid.yaml`
- `fluid plan contract.fluid.yaml --out runtime/plan.json`

Main review asks:
- should `customer_email` remain in the exposed table? (The contract marks it `sensitivity: pii`, which is what flags this column for review.)
- are `ANALYTICS` and `SHARED_MARTS` acceptable defaults for the first rollout?
- is the warehouse sizing reasonable for this build?

The CI version of this review flow should run with key-pair or OAuth credentials rather than password auth, and it should fail on `validate`, `plan`, or `verify --strict` drift before merge.
```

### Sample Contract Excerpt In The PR

This is the kind of first draft the data engineer might propose. It declares `fluidVersion: "0.7.5"`, a stable schema:

```yaml
fluidVersion: "0.7.5"
kind: DataProduct
id: finance.customer_orders_weekly_revenue
name: Customer Orders Weekly Revenue
description: Weekly customer revenue mart for finance dashboards in Snowflake.
domain: finance

metadata:
  layer: Gold
  owner:
    team: revenue-analytics

accessPolicy:
  grants:
    - principal: "role:FINANCE_ANALYST"
      permissions: [read, select, query]
    - principal: "role:ANALYST_READWRITE"
      permissions: [read, select, insert, update]
    - principal: "role:DATA_ENGINEER"
      permissions: [read, select, insert, update, delete]

builds:
  - id: weekly_revenue
    description: Aggregate customer orders into a weekly Snowflake mart
    pattern: embedded-logic
    engine: sql
    properties:
      sql: |
        SELECT
          customer_id,
          DATE_TRUNC('WEEK', order_ts) AS revenue_week,
          SUM(order_amount) AS weekly_revenue,
          ANY_VALUE(customer_email) AS customer_email
        FROM raw_orders
        GROUP BY 1, 2
    execution:
      runtime:
        platform: snowflake
        resources:
          warehouse: "ANALYTICS_WH"
          warehouse_size: "MEDIUM"
    outputs:
      - weekly_revenue_table

exposes:
  - exposeId: weekly_revenue_table
    kind: table
    title: Weekly Revenue Mart
    version: "1.0.0"
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        account: "{{ env.SNOWFLAKE_ACCOUNT }}"
        database: "ANALYTICS"
        schema: "SHARED_MARTS"
        table: "CUSTOMER_ORDERS_WEEKLY_REVENUE"
      properties:
        cluster_by: ["revenue_week", "customer_id"]
    policy:
      classification: Internal
      authz:
        readers:
          - role:FINANCE_ANALYST
          - role:ANALYST_READWRITE
        writers:
          - role:DATA_ENGINEER
    contract:
      schema:
        - name: customer_id
          type: STRING
          required: true
        - name: revenue_week
          type: DATE
          required: true
        - name: weekly_revenue
          type: NUMBER(18,2)
          required: true
        - name: customer_email
          type: STRING
          required: false
          sensitivity: pii
```

This draft is good enough to start a review, but it still contains exactly the kind of issues a team review should catch. It passes the schema:

```text
✅ Valid FLUID contract (schema v0.7.5)
```

and `fluid plan contract.fluid.yaml --out runtime/plan.json` lists two actions:

```text
Contract: Customer Orders Weekly Revenue
Version: 0.7.5
Total Actions: 2

1. provision_weekly_revenue_table (provisionDataset)
2. schedule_weekly_revenue (scheduleTask)
```

---

## Step 4: Platform Engineer Reviews The Snowflake Details

The platform engineer pulls the branch and runs the standard checks:

```bash
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
fluid policy-check contract.fluid.yaml
fluid policy-compile contract.fluid.yaml --out runtime/policy/bindings.json
```

`fluid policy-check` fails the draft and exits 1. It blocks the `customer_email` column and adds one advisory:

```text
🚨 🔒 Data Sensitivity & Privacy (CRITICAL)
└── 🚨 CRITICAL (1)
    └── Field marked as pii but no privacy protection configured
        ├── 📍 weekly_revenue_table → customer_email
        └── 💡 Remediation: Add masking strategy for 'customer_email' in
            policy.privacy.masking

💡 🔄 Lifecycle Management (ADVISORY)
└── ⚠️ WARNING (1)
    └── Sensitive data should have explicit retention policy
        ├── 📍 weekly_revenue_table
        └── 💡 Remediation: Add lifecycle.retention (e.g., 'P90D' for 90 days)
```

The remediation line names `policy.privacy.masking`. *(since 0.51.0)* `fluid validate`, `fluid plan` and `fluid apply` refuse that block on a Snowflake expose, since nothing applies it there. A Snowflake masking policy comes from `policy.authz.columnRestrictions` (`access: deny` at this contract's `fluidVersion` 0.7.5, and `access: mask` from 0.7.6): see [Column restrictions, masking and row filters](../providers/snowflake.md#column-restrictions-masking-and-row-filters).

`fluid policy-compile` writes `runtime/policy/bindings.json`, one binding per principal. For the draft it contains:

| Principal | Compiled grants |
| --- | --- |
| `role:FINANCE_ANALYST` | `SELECT` |
| `role:ANALYST_READWRITE` | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |
| `role:DATA_ENGINEER` | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* The table is what 0.18.1 through 0.50.1 compile. `role:ANALYST_READWRITE` is granted `read`, `select`, `insert` and `update`, and its grant now has no `DELETE`: `INSERT`, `UPDATE`, `SELECT`. `role:DATA_ENGINEER`, which is granted `delete`, keeps all four. See [Snowflake grants](../cli/policy-compile.md#snowflake-grants).

::: tip The grants are applied by fluid apply
*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* `fluid policy-compile` produces the file the platform engineer reviews, and `fluid apply` writes what it lists: the OpenTofu module `fluid apply` writes for this contract holds the grants for each role, with `USAGE` on the database and the schema. The roles must already exist, since `fluid apply` creates none. `fluid policy-apply runtime/policy/bindings.json --mode check` still applies nothing on Snowflake: it exits 0 and prints that the `snowflake` provider has no standalone policy applier. Through 0.50.x neither command turned `accessPolicy.grants` into Snowflake grants, so the grants the review approved went in through your own Snowflake RBAC process. See [What each permission grants](../providers/snowflake.md#what-each-permission-grants).
:::

### What The Platform Engineer Checks

- **Warehouse sizing:** is `ANALYTICS_WH` at `MEDIUM` justified for a weekly aggregate?
- **Database and schema naming:** should `ANALYTICS.SHARED_MARTS` be environment-specific instead of hard-coded?
- **RBAC scope:** are analyst roles limited to read access, with writes reserved for engineering roles?
- **Retention and Time Travel:** the contract sets no `data_retention_time_in_days`, so the table is created with the retention Snowflake gives it by default. Is that right for the team's cost and recovery requirements? *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* The contract can set it now: see [Time Travel retention](../providers/snowflake.md#time-travel-retention).

*(since 0.51.0, [forge-cli #1357](https://github.com/Agenticstiger/forge-cli/pull/1357))* The draft sets no `table_type`, `data_retention_time_in_days` or `change_tracking`: through 0.53.0 forge maps only `cluster_by` and `comment` from `binding.properties` to the table, and `fluid validate`, `fluid plan` and `fluid apply` refuse a key that forge neither maps nor reads (`table` and the connection settings, such as `account` and `database`). Through 0.50.x those three keys passed validation and were dropped, so the table was created without them. See [Snowflake Table Properties](../providers/snowflake.md#snowflake-table-properties). *(since 0.54.0, [forge-cli #1458](https://github.com/Agenticstiger/forge-cli/pull/1458))* forge maps `data_retention_time_in_days` as well: declare it to set the table's Time Travel retention.

### Exact PR Comments From The Platform Engineer

> Please do not hard-code `ANALYTICS` and `SHARED_MARTS` in the contract. We deploy separate Snowflake databases and schemas per environment, so this needs `{{ env.SNOWFLAKE_DATABASE }}` and `{{ env.SNOWFLAKE_SCHEMA }}` before merge.

> `customer_email` should not be exposed in this mart. The finance dashboard only needs weekly revenue by `customer_id`, so please remove the column from the exposed table instead of masking it. `fluid policy-check` blocks it as it stands, and the `privacy.masking` block it suggests is refused by `fluid validate` on Snowflake: a masking policy there comes from `policy.authz.columnRestrictions`.

> `role:ANALYST_READWRITE` is broader than we allow for analytics marts. Please narrow analyst access to read-only and keep write permissions with `role:DATA_ENGINEER`.

> `ANALYTICS_WH` at `MEDIUM` looks oversized for a weekly aggregate. Please either justify it in the PR or reduce to the smallest warehouse that comfortably handles the build.

---

## Step 5: Reviewer Focuses On Plan Visibility

The reviewer does not need to reconstruct the project from scratch. They just need the contract diff and the deployment preview.

### Reviewer Commands

```bash
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml
```

### Exact Reviewer Comment

> Please paste the relevant `fluid plan` summary into the PR description. I can review the YAML, but I also want to see the Snowflake objects and RBAC changes this PR will create before I approve it.

That comment is important because plan visibility is what turns the PR from "here is some YAML" into "here is the actual infrastructure and policy impact."

---

## Step 6: Data Engineer Revises The Contract

The data engineer addresses the review in one place: the contract.

### Revised Commands

```bash
fluid validate contract.fluid.yaml
fluid plan contract.fluid.yaml --out runtime/plan.json
fluid policy-check contract.fluid.yaml
fluid policy-compile contract.fluid.yaml --out runtime/policy/bindings.json
```

With the revisions below, `fluid policy-check` passes with no blocking issue and no advisory (`Compliance Score: 100/100`), and `bindings.json` holds three bindings:

| Principal | Compiled grants |
| --- | --- |
| `role:FINANCE_ANALYST` | `SELECT` |
| `role:BI_READER` | `SELECT` |
| `role:DATA_ENGINEER` | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |

*(since 0.52.0, [forge-cli #1378](https://github.com/Agenticstiger/forge-cli/pull/1378))* The contracts in this walkthrough no longer list `create` for `DATA_ENGINEER`: no Snowflake table privilege expresses it, so `fluid validate`, `fluid policy-compile`, `fluid plan` and `fluid apply` refuse it, where through 0.51.x it compiled to nothing more than `SELECT`. See [What each permission grants](../providers/snowflake.md#what-each-permission-grants). The `{{ env.SNOWFLAKE_DATABASE }}` and `{{ env.SNOWFLAKE_SCHEMA }}` placeholders stay as written in each binding's `resource_id`; they are resolved when `fluid apply` runs.

### Revised Contract Excerpt

After review, the contract becomes safer and more portable:

```yaml
accessPolicy:
  grants:
    - principal: "role:FINANCE_ANALYST"
      permissions: [read, select, query]
    - principal: "role:BI_READER"
      permissions: [read, select]
    - principal: "role:DATA_ENGINEER"
      permissions: [read, select, insert, update, delete]

builds:
  - id: weekly_revenue
    description: Aggregate customer orders into a weekly Snowflake mart
    pattern: embedded-logic
    engine: sql
    properties:
      sql: |
        SELECT
          customer_id,
          DATE_TRUNC('WEEK', order_ts) AS revenue_week,
          SUM(order_amount) AS weekly_revenue
        FROM raw_orders
        GROUP BY 1, 2
    execution:
      runtime:
        platform: snowflake
        resources:
          warehouse: "ANALYTICS_WH"
          warehouse_size: "SMALL"

exposes:
  - exposeId: weekly_revenue_table
    kind: table
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        account: "{{ env.SNOWFLAKE_ACCOUNT }}"
        database: "{{ env.SNOWFLAKE_DATABASE }}"
        schema: "{{ env.SNOWFLAKE_SCHEMA }}"
        table: "CUSTOMER_ORDERS_WEEKLY_REVENUE"
      properties:
        cluster_by: ["revenue_week", "customer_id"]
    policy:
      classification: Internal
      authz:
        readers:
          - role:FINANCE_ANALYST
          - role:BI_READER
        writers:
          - role:DATA_ENGINEER
    contract:
      schema:
        - name: customer_id
          type: STRING
          required: true
        - name: revenue_week
          type: DATE
          required: true
        - name: weekly_revenue
          type: NUMBER(18,2)
          required: true
```

### Data Engineer Reply In The PR

> Updated. I removed `customer_email` from the exposed mart, parameterized the Snowflake database and schema with environment variables, narrowed analyst grants to read-only roles, and reduced the warehouse size to `SMALL`.
>
> I also reran:
> - `fluid validate contract.fluid.yaml`
> - `fluid plan contract.fluid.yaml --out runtime/plan.json`
> - `fluid policy-check contract.fluid.yaml`
> - `fluid policy-compile contract.fluid.yaml --out runtime/policy/bindings.json`
>
> Updated plan summary for review:
> - ensure Snowflake table `{{ env.SNOWFLAKE_DATABASE }}.{{ env.SNOWFLAKE_SCHEMA }}.CUSTOMER_ORDERS_WEEKLY_REVENUE`
> - compiled bindings: `SELECT` for `role:FINANCE_ANALYST` and `role:BI_READER`, write grants for `role:DATA_ENGINEER` only (`fluid apply` applies them, so the three roles must exist in the account before it runs)

---

## Step 7: Final Approval

### Exact Reviewer Approval Comment

> Approved. The revised contract keeps PII out of the exposed mart, the Snowflake location is environment-safe, and the PR now includes the deployment impact I needed to review.

At this point the team can merge and continue with the standard execution flow. Preview what the Snowflake provider will create first, then apply:

::: warning Before the first apply: a database or schema that already exists
*(since 0.54.0, [forge-cli #1472](https://github.com/Agenticstiger/forge-cli/pull/1472), [forge-cli #1484](https://github.com/Agenticstiger/forge-cli/pull/1484))* An existing object that the OpenTofu state does not hold and that does not name this product is refused before anything is applied, and the refusal names it and the `ALTER ... SET COMMENT` statement that marks it. That includes a database or a schema that already exists. `--adopt-tables` takes it over when the plan imports it without replacing it, and nothing of it is compared with the contract. forge writes the product's id as the first line of the comment of each database, schema and table it creates (`FLUID product: <id>`). A database and a schema get it when forge creates them and keep their comment after that, so one that exists is never changed. This contract names the database `ANALYTICS` and the schema `SHARED_MARTS`. See [Taking over an existing object](../providers/snowflake.md#taking-over-an-existing-object).

The other way on is to change those names to ones that do not exist yet. To write into a database that exists without taking it over, declare it as referenced: set `packaging.containers.database` to `shared` with a `packaging.pool`, and raise `fluidVersion` to `0.7.6` or later. The schema still needs a name that does not exist yet.
:::

```bash
fluid apply contract.fluid.yaml --dry-run
fluid apply contract.fluid.yaml --yes
```

`--dry-run` writes the OpenTofu module for Snowflake and runs `tofu plan` with the account's credentials. The module for this contract creates the database, the schema and the table, per the `location` block. *(since 0.54.0)* A database or schema that already exists, that the OpenTofu state does not hold and that does not name this product is refused, unless the run passes `--adopt-tables`.

*(since 0.51.0, [forge-cli #1345](https://github.com/Agenticstiger/forge-cli/pull/1345))* The module also grants `SELECT` on the table to `role:FINANCE_ANALYST` and `role:BI_READER`, the write privileges to `role:DATA_ENGINEER`, and `USAGE` on the database and the schema to each of the three roles. The roles must already exist, since `fluid apply` creates none.

---

## Why This Works Well In Fluid Forge

In general, Fluid Forge helps collaboration because everybody reviews the same source of truth: the contract plus the plan generated from it. The data engineer does not hand off scattered SQL, ad hoc Snowflake setup notes, and separate RBAC requests. They hand off one contract that platform and reviewers can validate, plan, and discuss.

`fluid forge` shortens the first-draft cycle even more. Instead of starting from a blank YAML file, the data engineer starts from a scaffold of what they described. That means the team spends less time writing boilerplate and more time reviewing the parts that actually matter: schema design, Snowflake bindings, RBAC, and PII exposure.

---

## See Also

- [Snowflake Provider](/forge_docs/providers/snowflake) - Snowflake deployment reference
- [Universal Pipeline](/forge_docs/walkthrough/universal-pipeline) - Same CI/CD flow across GCP, AWS, and Snowflake
- [CLI Reference](/forge_docs/cli/) - Full command reference for `validate`, `plan`, `apply`, and policy commands
