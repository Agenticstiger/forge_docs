# `fluid policy compile`

Compile a contract's `accessPolicy` into provider-specific IAM / GRANT bindings. Pure-function shape: contract in, JSON out. No cloud calls.

`0.8.0` added the unified `fluid policy {check,compile,apply}` subcommand group. The older `fluid policy-compile` form is still registered in 0.18.1, prints no deprecation notice, and takes the same arguments.

This command runs as part of stage 3 (`fluid generate artifacts`) but is also available standalone.

## Syntax

```bash
# New idiomatic form
fluid policy compile CONTRACT [--env ENV] [--out PATH]

# Older form (same behaviour)
fluid policy-compile CONTRACT [--env ENV] [--out PATH]
```

## Key options

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to `contract.fluid.yaml` (positional, required). |
| `--env` | Overlay env to apply before compiling. |
| `--out` | Output bindings path (default `runtime/policy/bindings.json`). |

## Examples

```bash
# New idiomatic form
fluid policy compile contract.fluid.yaml
fluid policy compile contract.fluid.yaml --env prod
fluid policy compile contract.fluid.yaml --out build/bindings.json

# Hyphenated form (still registered)
fluid policy-compile contract.fluid.yaml --env prod
```

## Warnings

*([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* Each compiler warning goes into the `warnings` array of the output file, and each one other than `No grants found in accessPolicy` is also printed to stderr, as a `policy_compile_warning` log line at WARNING level. Warnings leave the exit code at `0`. A warning can be the only sign that a grant compiled to no binding. Through 0.32.0, a `read` grant on an AWS Iceberg expose that Lakekeeper catalogs compiled to the S3 bucket binding only, and printed:

```bash
fluid policy compile contract.fluid.yaml
```

```text
{"time": "...", "level": "WARNING", "name": "fluid.cli", "message": "policy_compile_warning", "warning": "Iceberg expose 'orders' is cataloged in 'lakekeeper', not AWS Glue, so no table grant was compiled for group:analysts@acme.com ['read']. Enforce it in the 'lakekeeper' catalog's own access control.", "out": "runtime/policy/bindings.json"}
```

*(since 0.33.0, [forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993))* That grant now also compiles to a binding for the table in Lakekeeper, and the warning above is no longer printed for a Lakekeeper table. A table whose binding lacks its catalog `uri`, its `warehouse`, its namespace or its `table` gets a different warning, which names the missing keys. See [Lakekeeper tables](#lakekeeper-tables).

A contract with no `accessPolicy` grants gets `No grants found in accessPolicy` in the file only: no grant is left unenforced. [`fluid policy apply`](./policy-apply.md#notes) prints the file's warnings again. Before #710 the warnings were written only to the file.

## Scoping a grant to exposes

*(since 0.50.0, [forge-cli #1293](https://github.com/Agenticstiger/forge-cli/pull/1293))*

A grant is compiled onto the exposes its `resources` name, and only those, in every binding the command writes, a cloud's IAM bindings as well as Lakekeeper's:

| `resources` | The grant covers |
| --- | --- |
| None, `$.exposes` or `$.exposes[*]` | Every expose. |
| An empty list, `[]`. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* | No expose, with a warning that names the grant. The GCP and Databricks emitters refuse it instead, and the MCP gateway does not count it as a reader. Through 0.50.1 an empty list covered every expose. Drop `resources` to cover every expose. |
| `$.exposes[?(@.exposeId=='<id>')]` | That expose. Repeat the entry for several exposes. |
| One string instead of a list | That one resource (`fluid validate` still refuses it, so write a list). |
| An empty list, `resources: []` | *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* No expose, with a warning that names the grant. Through 0.50.1 it covered every expose, with no warning. |
| A blank string, an empty mapping, `false` or any number | No expose, with the same warning as the row below. |
| Any other path, such as `$.exposes[?(@.kind=='table')]`, the schema's own example | No expose. It could cover any expose, so the grant compiles to nothing, with a warning that names the resource. |

For a contract whose only grant has `resources: []`, the command prints two warnings, this one and `No IAM bindings generated from contract`, writes `"bindings": []` and exits `0`:

```text
Grant to group:loan-readers@example.com has an empty resources list, which names no expose, so no binding was compiled for it. Name the exposes it is for, or drop resources to grant it on every expose.
```

`fluid policy compile` only warns. On GCP and Databricks, `fluid validate`, `fluid plan` and `fluid generate iac` refuse such a contract: see [Scoping a grant to an expose](../providers/gcp.md#scoping-a-grant-to-an-expose) and [the Databricks page](../providers/databricks.md#scoping-a-grant-to-an-expose).

A grant scoped to an `exposeId` that no expose has gets a warning too. The warning that nothing applies a grant on a Kafka topic appears only for a topic the grant covers. For a grant scoped to `'nope'`, and for one scoped by `$.exposes[?(@.kind=='table')]`:

```text
Grant to group:loan-readers@example.com is scoped to exposeId 'nope', which no expose of this contract has, so no binding was compiled there. Correct the exposeId in resources, or remove that resource.
Grant to group:loan-readers@example.com names resources ["$.exposes[?(@.kind=='table')]"], which are not $.exposes[*] or $.exposes[?(@.exposeId=='<id>')]. It could cover any expose, so no binding was compiled for it. Scope the grant to exposes by id, or drop resources to grant it on every expose.
```

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* An empty list reads as an emptied scope more often than as a request for every expose, for example a template that rendered no ids, so it is not read as one. A grant scoped by `resources: []` gets this warning:

```text
Grant to role:VISITOR has an empty resources list, which names no expose, so no binding was compiled for it. Name the exposes it is for, or drop resources to grant it on every expose.
```

The command exits `0` and writes `"bindings": []` when every grant's scope is one it cannot read, and warns on the console, so read the warnings. Through 0.50.1, [`fluid validate --strict`](./validate.md) flagged an unreadable scope only for a GCP or Databricks expose or a Kafka topic. *(since 0.50.2, [forge-cli #1320](https://github.com/Agenticstiger/forge-cli/pull/1320))* It flags one on every platform now: a scope that is not `$.exposes[*]` or an expose by id, an empty list included, gets a warning that names the grant, so `--strict` and `fluid ship` stop on it (see [Governance binding checks](./validate.md#governance-binding-checks-since-0-17-0)). The same scope rules apply to the GCP emitter: see [Scoping a grant to an expose](../providers/gcp.md#scoping-a-grant-to-an-expose). *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* They differ for `resources: []`: this command warns, and the GCP and [Databricks](../providers/databricks.md#scoping-a-grant-to-an-expose) emitters refuse it as `gcp-grant-scope-unmapped` and `databricks-grant-scope-unmapped`, `fluid validate` included.

## Google Cloud bindings

*(since 0.56.0, [forge-cli #1538](https://github.com/Agenticstiger/forge-cli/pull/1538))* For Google Cloud the entries are read from the module that `fluid apply` deploys, so `bindings.json` lists the access that apply grants.

- It also lists views, `gcs_bucket` and Iceberg exposes, exposes without a format, the readers of restricted columns (`datacatalog.policy_tag`, `bigquery.data_policy`) and the path condition of a grant on a shared bucket. A grant that names only some tables of a dataset is listed on those tables (`bigquery.table`).
- A principal is listed as the identity it maps to, with its kind, such as `user:ana@example.com`. Roles are the ones deployed: `write` on a table is `roles/bigquery.dataEditor`, and on a bucket `roles/storage.objectCreator`. A policy check that reads `bindings.json` may name the earlier values.
- A contract that `fluid apply` refuses on Google Cloud has no Google Cloud entry, and a warning gives the reason, or only its kind when the text could hold the value of a variable. A warning also names each permission that gives no role, such as `manage` on a table, and a grant without `permissions`.
- A contract is judged with its `{{ env.X }}` filled in, and the entries hold the placeholders. When an entry cannot be written without a value, there is no Google Cloud entry and a warning names the variables.
- An expose with `format: gcs_file` or `gcs_parquet_files` and no `platform` is not listed, since `fluid apply` does not deploy it.

## Snowflake grants

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A grant on a Snowflake table compiles to the table privileges its permissions name. Snowflake grants each privilege on its own, so the command writes `INSERT`, `UPDATE` and `DELETE` only for a permission that names them. *(since 0.52.0, [forge-cli #1378](https://github.com/Agenticstiger/forge-cli/pull/1378))* It adds `SELECT` only where Snowflake needs it: an `insert` grant is `INSERT` alone, and `update` and `delete` keep `SELECT`, which Snowflake refuses them without. Through 0.51.x every grant carried `SELECT`.

| Permission | Privileges in the binding |
| --- | --- |
| `read`, `select`, `query` | `SELECT` |
| `insert` | `INSERT` (through 0.51.x: `INSERT`, `SELECT`) |
| `update` | `UPDATE`, `SELECT` |
| `delete` | `DELETE`, `SELECT` |
| `write` | `INSERT`, `UPDATE`, `DELETE`, `SELECT` |
| `create`, `admin`, `manage` | refused since 0.52.0, and `fluid policy compile` exits `1` (through 0.51.x: `SELECT`) |

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A grant that lists several permissions gets the privileges of each, in the order `INSERT`, `UPDATE`, `DELETE`, then `SELECT`: `[read, insert, update]` is `INSERT`, `UPDATE`, `SELECT`. Through 0.51.x `SELECT` was in every Snowflake grant; since 0.52.0 it is there for `read`, `select`, `query`, `update`, `delete` and `write`. No `USAGE` on the database or the schema is compiled. *(since 0.52.0, [forge-cli #1378](https://github.com/Agenticstiger/forge-cli/pull/1378))* A grant that lists no permissions, or a permission word the table above does not hold, is refused where it compiled as `read` or `SELECT`. `fluid validate`, `fluid plan`, `fluid generate iac` and `fluid apply` also refuse `conditions` on a grant and an `exposeId` the contract does not have. *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* `fluid policy compile` reports a grant it refuses as `policy_compile_refused` (`ERR_POLICY_COMPILE_REFUSED`) with the fix, not as a crash. [What each permission grants](../providers/snowflake.md#what-each-permission-grants) lists every refusal. Through 0.50.1 any of `write`, `insert`, `update` or `delete` brought all three of `INSERT`, `UPDATE` and `DELETE`, so a grant to read, insert and update could also delete.

Two Snowflake tables and three grants, one of them with an empty `resources` list. The rest of the contract is left out:

```yaml
accessPolicy:
  grants:
    - principal: role:LIBRARIAN
      permissions: [read, insert, update]
      resources:
        - $.exposes[?(@.exposeId=='loans')]
    - principal: role:CATALOGUER
      permissions: [write]
      resources:
        - $.exposes[?(@.exposeId=='members')]
    - principal: role:VISITOR
      permissions: [read]
      resources: []
exposes:
  - exposeId: loans
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        database: LIBRARY
        schema: LENDING
        table: LOANS
  - exposeId: members
    binding:
      platform: snowflake
      format: snowflake_table
      location:
        database: LIBRARY
        schema: LENDING
        table: MEMBERS
```

```bash
fluid policy compile contract.fluid.yaml
```

```text
{"time": "...", "level": "WARNING", "name": "fluid.cli", "message": "policy_compile_warning", "warning": "Grant to role:VISITOR has an empty resources list, which names no expose, so no binding was compiled for it. Name the exposes it is for, or drop resources to grant it on every expose.", "out": "runtime/policy/bindings.json"}
```

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* The file holds one binding for each of the first two grants, and the warning. The grant to `LIBRARIAN` has no `DELETE`:

```json
{
  "bindings": [
    {
      "provider": "snowflake",
      "resource_type": "snowflake.table",
      "resource_id": "LIBRARY.LENDING.LOANS",
      ...
      "principal": "role:LIBRARIAN",
      "grants": [
        "INSERT",
        "UPDATE",
        "SELECT"
      ]
    },
    {
      "provider": "snowflake",
      "resource_type": "snowflake.table",
      "resource_id": "LIBRARY.LENDING.MEMBERS",
      ...
      "principal": "role:CATALOGUER",
      "grants": [
        "INSERT",
        "UPDATE",
        "DELETE",
        "SELECT"
      ]
    }
  ],
  "warnings": [
    "Grant to role:VISITOR has an empty resources list, which names no expose, so no binding was compiled for it. Name the exposes it is for, or drop resources to grant it on every expose."
  ]
}
```

*(since 0.50.2, [forge-cli #1313](https://github.com/Agenticstiger/forge-cli/pull/1313))* [`fluid verify`](./verify.md#grants-policies-and-tags) reads the same privileges from the live table. For how the bindings reach Snowflake, see [Snowflake-Native Security](../providers/snowflake.md#snowflake-native-security).

### A Snowflake Iceberg table in Glue

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* An Iceberg expose on `platform: snowflake` with `location.catalog: glue` is read by Snowflake through its catalog integration, and by other engines through Glue. A grant on it compiles to the Snowflake grant, a grant on the Glue table and, when the binding names a `bucket`, a grant on that S3 bucket. Snowflake readers need no Glue grant, since Snowflake reaches Glue through the catalog integration's own role. The Glue table is in the database `location.glue_database` names, else in `location.database`, as the generated dbt `catalogs.yml` names it. Through 0.50.1 the command wrote only the AWS bindings, with the Glue table named after the Snowflake database, and no Snowflake grant.

```yaml
accessPolicy:
  grants:
    - principal: role:LIBRARIAN
      permissions: [read]
exposes:
  - exposeId: holdings
    kind: table
    binding:
      platform: snowflake
      format: iceberg
      location:
        catalog: glue
        database: LIBRARY
        schema: CATALOGUE
        table: HOLDINGS
        glue_database: library_catalogue
        bucket: library-catalogue-data
        warehouse: s3://library-catalogue-data/warehouse/
        iam_role_arn: arn:aws:iam::123456789012:role/snowflake-iceberg
        account: "123456789012"
```

The file holds three bindings:

```json
{
  "bindings": [
    {
      "provider": "snowflake",
      "resource_type": "snowflake.table",
      "resource_id": "LIBRARY.CATALOGUE.HOLDINGS",
      "database": "LIBRARY",
      "schema": "CATALOGUE",
      "table": "HOLDINGS",
      "principal": "role:LIBRARIAN",
      "grants": [
        "SELECT"
      ]
    },
    {
      "provider": "aws",
      "resource_type": "s3.bucket",
      "resource_id": "library-catalogue-data",
      "bucket": "library-catalogue-data",
      "region": null,
      "principal": "role:LIBRARIAN",
      "actions": [
        "s3:GetObject",
        "s3:ListBucket"
      ]
    },
    {
      "provider": "aws",
      "resource_type": "glue.table",
      "resource_id": "library_catalogue.HOLDINGS",
      "database": "library_catalogue",
      "table": "HOLDINGS",
      "region": null,
      "principal": "role:LIBRARIAN",
      "actions": [
        "glue:GetTable",
        "glue:GetDatabase",
        "athena:StartQueryExecution",
        "athena:GetQueryResults"
      ]
    }
  ],
  "warnings": []
}
```

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* The two AWS bindings carry no region: the binding's region is the Snowflake account's, not the Glue catalog's. A table that Snowflake manages (no `location.catalog`, or `snowflake`) gets no grant on its bucket, because that grant would reach its files around Snowflake's own access control, row access and masking.

*(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* A Snowflake grant that compiles to nothing says so in two Iceberg cases: an expose on `platform: snowflake` whose binding names no `location.database`, and an expose that Snowflake manages but that is bound to another platform, whose location names no Snowflake table. The warning names the expose:

```text
Iceberg expose 'holdings' names no binding.location.database, so no Snowflake grant was compiled for role:LIBRARIAN ['read']. Set location.database, schema and table to the table's place in Snowflake.
Iceberg expose 'holdings' is managed by Snowflake (catalog 'snowflake-managed') but bound to platform 'aws', whose location names no Snowflake table, so no Snowflake grant was compiled for role:LIBRARIAN ['read']. Bind it to platform snowflake with location.database, schema and table.
```

## Lakekeeper tables

*(since 0.33.0, [forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993))*

An Iceberg expose whose `binding.location.catalog` is `lakekeeper` lives in Lakekeeper, so Lakekeeper's own authorization decides who may read or write its table, not a cloud's IAM. For each such table the command writes one binding with `provider: lakekeeper` for each principal the contract gives access to it. They sit in the same file as the bindings of the cloud the expose is on: an AWS expose keeps its S3 bucket bindings. [`fluid policy apply`](./policy-apply.md#lakekeeper-tables) sends them to Lakekeeper.

The command reads the access a contract declares in three places:

- `accessPolicy.grants`, for the exposes a grant's `resources` names. A grant with no `resources` covers every expose, and so do `$.exposes[*]` and `$.exposes`. `$.exposes[?(@.exposeId=='<id>')]` names one. Any other `resources` value cannot be evaluated: it could cover any table, so no Lakekeeper binding is written at all and the command warns, naming the grant. *(since 0.50.2, [forge-cli #1316](https://github.com/Agenticstiger/forge-cli/pull/1316))* An empty list `[]` is one of them: it names no table, so no Lakekeeper binding is written, and the warning says the list is empty (`Lakekeeper: the grant to role:LIBRARIAN has an empty resources list, which names no table, so no Lakekeeper grant was compiled, and policy-apply leaves every Lakekeeper table's grants as they are. ...`). Through 0.50.1 it covered every table.
- The deprecated `metadata.policies`.
- The expose's own `policy.authz.readers` and `policy.authz.writers`. A contract that declares access only there, with no `accessPolicy` grants, still compiles these.

Each permission becomes one of Lakekeeper's table relations:

| Permission | Relation in Lakekeeper |
| --- | --- |
| `read`, `select`, `query` (and an expose's `readers`) | `select` |
| `write`, `insert`, `update`, `delete`, `manage`, `admin` (and an expose's `writers`) | `modify` |
| `create` | None: Lakekeeper grants it on a namespace or a warehouse, never on a table. The command warns that it was not granted. |

In Lakekeeper `modify` includes `select`, which includes `describe`. `manage` and `admin` stop at `modify`: no permission here grants ownership or the right to grant access.

The binding finds the table by its location: `binding.location.uri` (Lakekeeper's catalog URL, `https://<host>/catalog`), `warehouse` (the warehouse's name), `database` (the namespace, where a dot separates levels) and `table`. An excerpt of a contract that grants `read` on one Lakekeeper table to a service account and to a group:

```yaml
accessPolicy:
  grants:
    - principal: serviceAccount:trino
      permissions: [read]
    - principal: group:sales-analysts@corp.com
      permissions: [read]
exposes:
  - exposeId: events_daily
    binding:
      platform: aws
      format: iceberg
      location:
        catalog: lakekeeper
        uri: https://lakekeeper.test/catalog
        warehouse: sales-wh
        database: curated
        table: events_daily
        bucket: sales-lake
        region: eu-west-1
      principals:
        serviceAccount:trino: user:service-account-trino
        group:sales-analysts@corp.com: role:sales-analysts
```

The file `fluid policy compile` writes for it holds two S3 bucket bindings, as before, and one Lakekeeper binding for each principal. The one for the service account:

```json
{
  "provider": "lakekeeper",
  "resource_type": "lakekeeper.table",
  "resource_id": "sales-wh/curated.events_daily",
  "exposeId": "events_daily",
  "catalog_uri": "https://lakekeeper.test/catalog",
  "warehouse": "sales-wh",
  "namespace": ["curated"],
  "table": "events_daily",
  "principal": "serviceAccount:trino",
  "identities": ["user:service-account-trino"],
  "relations": ["select"]
}
```

A table that no grant and no `policy.authz` names gets no binding, so `fluid policy apply` leaves it alone.

### Principals

`binding.principals` maps a principal of a grant to the Lakekeeper identity it stands for, as it maps one to an IAM identity on a cloud. A binding with no `binding.principals` reads each principal as it is written. Once a binding has the key, every principal that is granted access to the table has to be in it, or the table gets no binding (see [below](#what-the-command-warns-about-instead-of-dropping)). `fluid policy apply` finds each identity in Lakekeeper:

| Identity | Found in Lakekeeper as |
| --- | --- |
| `user:oidc~<subject>`, or any `user:` or `serviceAccount:` value with a `~` | The user with that id. It has to exist. |
| `user:<name>`, `serviceAccount:<name>` | The user with exactly that name. A Keycloak client's service account is named `service-account-<client-id>`. |
| `user:<e-mail>`, `serviceAccount:<e-mail>` (a value with `@`) | The user with that e-mail, matched without regard to case, and never by name. |
| `role:<name>`, `role:<id>` | The role with that name, or that id. |
| `group:<name>` | The role with that name. Lakekeeper with OpenFGA reads no group from the identity provider, so create a role of that name in Lakekeeper and add the group's members to it. |
| `[]` | Nothing: the principal is granted nothing. If every principal of a table maps to `[]`, the table gets no binding, and `fluid policy apply` leaves its grants as they are. |

A `domain:` principal has no counterpart in Lakekeeper, and an e-mail under a reserved top-level domain (`.example`, `.test`, `.invalid` or `.localhost`) is a placeholder that no user has. Each is refused with a warning that names the principal and the mapping to write, and the table gets no binding.

A name is matched exactly and an e-mail without regard to case, but an identity provider may let a user choose their own, so only a user's id cannot be claimed by someone else. When a binding names a user by name or e-mail, the command warns, and the best mapping for a person is `user:oidc~<subject>`:

```text
{"time": "...", "level": "WARNING", "name": "fluid.cli", "message": "policy_compile_warning", "warning": "Lakekeeper: ['user:service-account-trino'] are found at apply time by e-mail (a value with @) or else by exact name, among the users Lakekeeper holds. Only user:oidc~<subject> is spoof-proof: an identity provider may let a user set their own name or e-mail, so map people by id in binding.principals.", "out": "runtime/policy/bindings.json"}
```

### What the command warns about instead of dropping

Lakekeeper grants whole tables. Each of these is a warning that says what was not done and how to fix it, and none changes the exit code:

- **A masking rule.** An expose that declares `policy.privacy.masking` still gets its bindings (`select` for a reader, `modify` for a writer), and a principal that has one reads every value unmasked with any engine. Grant the table to the identity of a query engine that masks, and not to the readers the rule is for. A rule on rows or columns is [refused](#rules-on-rows-and-columns) *(since 0.58.0)*.
- **A table whose binding lacks `uri`, `warehouse`, `database` or `table`.** No grant is compiled for it. The warning names the missing keys.
- **A principal that cannot be mapped.** `fluid policy apply` revokes the grants a contract does not declare on a table it manages, so the table gets no binding at all: with the other principals alone it would revoke the one that is missing. The same holds when another expose names the same table and could not be compiled. Stage 8 then leaves that table's grants as they are, until every principal maps.

## Rules on rows and columns

*(since 0.58.0, [forge-cli #1647](https://github.com/Agenticstiger/forge-cli/pull/1647))* An expose can limit what its readers see: `policy.privacy.rowLevelPolicy`, `policy.authz.rowFilters` and `policy.authz.columnRestrictions`. The command gives no access past such a rule that nothing would apply. A rule on one output means the whole table, so a grant through another output of the same table counts too.

**Lakekeeper** grants whole tables, so the command refuses the contract, in every `fluidVersion`, and writes nothing:

```text
policy compile refused a grant: exposes[orders] declares policy.authz.rowFilters, and Lakekeeper grants whole tables: fluid policy apply would give every row and column. Nothing was written. Enforce the rule in the query engine that reads the table and grant that engine's identity in Lakekeeper itself, or remove the rule from the expose if everybody who is granted may read everything.
```

[`fluid generate artifacts`](./generate-artifacts.md) fails with the same text.

**From FLUID 0.8.0**, a binding that `fluid policy apply` does not write, and that would read past a rule, is left out with a warning. An IAM statement on AWS is one, since it reads the files past a Lake Formation filter. `fluid apply` still gives the access where it can keep the rule. A contract of 0.7 compiles such a binding as before.

```text
No binding was written for group:analysts@example.com on expose 'orders': it declares policy.authz.rowFilters, and an IAM statement reads the files and the table past it. fluid apply gives the access where it can keep the rule (Lake Formation, for example).
Every binding was left out: bindings.json holds no access for this contract, only the rest of it.
```

## Errors

| Code | When | Exit |
| --- | --- | --- |
| `ERR_POLICY_COMPILER_CRASHED` | *([forge-cli #710](https://github.com/Agenticstiger/forge-cli/pull/710), since 0.20.0)* The policy compiler raised an exception. No bindings file is written; one from an earlier run is left as it was. | 1 |
| `ERR_POLICY_COMPILE_REFUSED` | *(since 0.52.0, [forge-cli #1399](https://github.com/Agenticstiger/forge-cli/pull/1399))* The compiler refused a grant, for example a permission no table privilege expresses, or *(since 0.58.0)* a Lakekeeper grant past a [rule on rows or columns](#rules-on-rows-and-columns). The event is `policy_compile_refused`; the message names the grant and the fix. Through 0.51.x it was reported as `policy_compiler_crashed`, with advice to read a traceback. No bindings file is written. | 1 |
| `ERR_POLICY_COMPILE_FAILED` | The command failed outside the compiler, for example because the contract or overlay is missing or does not parse, or the bindings file cannot be written. | 1 |

`policy compile` does not validate the contract against its schema, so a value of the wrong type where the compiler reads (`accessPolicy`, its `grants`, a grant's `permissions`, an expose's `binding` and `binding.location`) reaches the compiler. When it crashes there, the error names each such value by path and expected type, never by its content. A grant written as a bare string:

```yaml
accessPolicy:
  grants:
    - group:analysts@acme.com
```

```text
❌ policy_compiler_crashed  [ERR_POLICY_COMPILER_CRASHED]
  error: policy compile failed on contract values of the wrong type: accessPolicy.grants[0] is not of type 'object'

💡 Suggestions:
  • Run 'fluid validate <contract>': policy compile reads accessPolicy and exposes without validating them against the contract schema
  • If the contract validates, re-run with 'fluid --log-level DEBUG policy compile <contract>' to see the compiler's traceback

📖 Documentation: https://agenticstiger.github.io/forge_docs/cli/policy-compile.html#errors
```

When the schema finds no such error, the message is the compiler's own exception: `policy compiler failed: <exception type>: <message>`. The policy step of [`fluid generate artifacts`](./generate-artifacts.md) fails with the same error. Before #710 a crash wrote a bindings file with no bindings and the crash as a warning, and exited `0`, so the next stage read it as no grants to enforce.

## Notes

- Loads the contract with the requested env overlay and emits a JSON document with `bindings` and `warnings` arrays at the `--out` path.
- The compiler embeds `provider` and `project` on each binding so [`fluid policy apply`](./policy-apply.md) can target the right account without extra flags.
- Pair with [`fluid policy check`](./policy-check.md) for static linting and [`fluid policy apply`](./policy-apply.md) for the stage-8 hand-off to the provider (it changes no permissions in 0.18.1, and since 0.33.0 ([forge-cli #993](https://github.com/Agenticstiger/forge-cli/pull/993)) it changes only the grants of Lakekeeper tables).
