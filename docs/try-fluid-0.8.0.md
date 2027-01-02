---
title: Try FLUID 0.8.0
description: "Try the preview of FLUID 0.8.0 with one small product on DuckDB on your own machine: what is new, what is not in it, and how to go back."
---

# Try FLUID 0.8.0

FLUID is the set of rules a data contract follows. The `fluidVersion` line at the top of a
contract says which version of the rules. *(since 0.58.0)* `data-product-forge` reads a preview of
the next one, `0.8.0-preview.1`, when a contract names it.

The preview is out since 1 January 2027. FLUID's own pages say
[what is new in it](https://open-data-protocol.github.io/fluid/releases/0.8.0-preview.1) and
[how to take a contract from 0.7.7 to 0.8.0](https://open-data-protocol.github.io/fluid/releases/from-0.7.7-to-0.8.0).
For an editor or another tool there is
[the schema](https://open-data-protocol.github.io/fluid/schema/fluid-schema-0.8.0-preview.1.json).

::: warning A preview is not for production
A preview is not finished. The next one can be different, also in ways that break your contract.
Each release of forge-cli reads only the newest preview, and a contract that names an older one is
told which version to write. The default is `0.7.7`.
:::

## Try it on your machine

You need Python 3.11 or later. You need no cloud account, and the product stays on your machine.

```bash
pip install "data-product-forge[local]==0.59.0"
mkdir -p try-fluid-080/data
cd try-fluid-080
```

Save this as `data/orders.csv`:

```csv
order_id,customer_id,amount,status,ordered_on
1,C001,120.00,paid,2026-11-02
2,C002,35.50,paid,2026-11-03
3,C001,80.25,refunded,2026-11-05
4,C003,210.00,open,2026-11-08
5,C002,14.75,paid,2026-11-09
```

Save this as `contract.fluid.yaml`:

```yaml
fluidVersion: 0.8.0-preview.1
kind: DataProduct
id: sales.orders
name: orders
description: The orders of our shop, one row for each order.
domain: sales
metadata:
  layer: Bronze
  owner:
    team: data-platform
  tags: [shop]
builds:
  - id: load_orders
    pattern: embedded-logic
    engine: sql
    properties:
      sql: |
        SELECT order_id, customer_id, amount, status, ordered_on
        FROM read_csv_auto('data/orders.csv')
        ORDER BY order_id
exposes:
  - exposeId: orders
    kind: table
    binding:
      platform: local
      format: csv
      location:
        path: runtime/out/orders.csv
    contract:
      schema:
        - name: order_id
          type: integer
          required: true
        - name: customer_id
          type: string
          required: true
        - name: amount
          type: decimal(10,2)
        - name: status
          type: string
          validationRules:
            - type: enum
              constraint: paid,refunded,open
        - name: ordered_on
          type: date
      dq:
        rules:
          - id: one_row_per_order
            type: uniqueness
            selector: order_id
            severity: error
          - id: customer_is_named
            type: completeness
            selector: customer_id
            severity: error
          - id: status_is_known
            type: valid_values
            selector: status
            severity: error
          - id: amount_mostly_there
            type: completeness
            selector: amount
            threshold: 0.99
            severity: warn
```

Check the contract, build the table and test it:

```bash
fluid validate contract.fluid.yaml
fluid apply contract.fluid.yaml --yes --mode amend-and-build
cat runtime/out/orders.csv
fluid test contract.fluid.yaml
```

The output, shortened:

```text
✅ Valid FLUID contract (schema v0.8.0-preview.1)
...
🔷 Build 'load_orders' (embedded-SQL / local DuckDB)
   ✅ Completed in 0.09s ...
...
order_id,customer_id,amount,status,ordered_on
1,C001,120.0,paid,2026-11-02
2,C002,35.5,paid,2026-11-03
3,C001,80.25,refunded,2026-11-05
4,C003,210.0,open,2026-11-08
5,C002,14.75,paid,2026-11-09
...
│ 5    │ ✅     │ Schema fields          │ All contract fields match (1 type note(s): amount) │
│ 7    │ ✅     │ Quality tests          │ 4 rule(s) passed                                   │
...
✅ 8 passed  |  0 error(s)  |  0 warning(s)  |  0.35s
Data-quality rules: 4/4 passed
```

The type note says that a CSV file has no decimal type, so the precision of `amount` is not
checked. With DuckDB 2 you also see a `duckdb_path_check_folds_dotdot` warning. For a contract you
wrote yourself there is [nothing to do](./advanced/duckdb-sandbox.md#the-path-check-on-duckdb-2-0).

Now add a bad row: the order number 5 a second time, and a status that does not exist.

```bash
echo "5,C004,19.00,payed,2026-11-10" >> data/orders.csv
fluid apply contract.fluid.yaml --yes --mode amend-and-build
fluid test contract.fluid.yaml
```

The build still runs. The test fails and exits `1`:

```text
│ 7    │ ❌     │ Quality tests          │ one_row_per_order: uniqueness is 83.33%;                │
│      │        │                        │ status_is_known: 1 of 6 values in 'status' are not      │
│      │        │                        │ allowed (83.33% allowed, exactly 100% asked)            │
...
Data-quality rules: 2/4 passed
```

## What is new for you

### Three results from `fluid validate`

| Result | What it means | Exit code |
| --- | --- | --- |
| **Not valid** | The contract breaks the schema, such as an unknown field or a wrong value. | `1` |
| **Not consistent** | The parts do not fit together, such as two builds with one id, or a build that names an output the contract does not have. | `1` |
| **Advice** | The contract is valid. Something may not be what you meant, such as a misspelled name of a law. | `0`, also with `--strict` |

A build of the product above with `outputs: [order]` is not consistent:

```text
❌ Not consistent FLUID contract (1 error(s)) (schema v0.8.0-preview.1)
...
 1. builds[0].outputs[0]: not consistent: a build or one of its transformations names an output that the contract does not have ('order')
```

With `sovereignty: {regulatoryFramework: [GDRP]}` the contract is valid, with advice:

```text
✅ Valid FLUID contract (schema v0.8.0-preview.1)
...
Advice:
=======
 1. This name is not in the register. It is valid, but a tool may not know it. Check the spelling, or register the name. Did you mean 'GDPR'? (at sovereignty.regulatoryFramework[0])
```

A password written in `connection.password` is advice too. Name it with `secretRef` instead.

### Names are taken as written

`GCP` is not `gcp`. A platform, format, engine or other name that Forge does not know stops it,
and the message gives the likely name where there is one. FLUID itself takes any name, so the first
line says that the contract is valid. With `platform: palantir-foundry`:

```text
❌ This data-product-forge cannot run the contract (1 error(s)). It is valid FLUID 0.8.0-preview.1.
...
 1. exposes[0].binding.platform says 'palantir-foundry', a name this data-product-forge does not know. It knows athena, aws, azure, bigquery, confluent, databricks, duckdb, gcp, gcs, glue, google, kafka, kubernetes, local, other, pgvector, postgres, redshift, s3, snowflake.
```

`fluid validate --spec-only` passes such a contract, since it checks only the rules of FLUID.

A field under `binding.location` that nothing reads for the platform, such as `branch` on a local
file, is refused too.

### Quality rules mean one thing

- `completeness`, `uniqueness`, `valid_values` and `accuracy` are shares of rows from 0 to 1.
  Without a `threshold` the share has to be 1. Without an `operator` it is `>=`.
- In `valid_values` the column alone says what is allowed: the levels of an `enum(...)` type and
  every `enum`, `regex` and `range` in its `validationRules`. A value has to meet all of them. An
  `enum` list is split at commas only, and the rule's `description` is text for people. A part that
  Forge cannot read, or another product it cannot look up, turns a pass into **not checked**. A
  value the rest does not allow still fails.
- `freshness` compares the age of the newest value with `window`. Without an `operator` it is `<=`.
- `accuracy` is the share of rows that are right, as the rule's description says. Forge cannot
  check that, so it says **not checked**. To have values checked, write what a right value is in
  the column's `validationRules` and add a `valid_values` rule.
- A column in which no row has a value gives most rules **nothing to measure**. With every
  `status` empty, the test row reads
  `3 rule(s) passed, 1 nothing to measure (status_is_known)`.

Neither "not checked" nor "nothing to measure" is a pass, and neither stops a run.

### Column types are read first

A column type has to be one type, before anything is written from it:

```text
 1. /exposes/0/contract/schema/2/type: the type of column 'amount' does not read as one data type: 'decimal(10,2), extra int'. Write one type, for example string, decimal(18,4) or array<struct<a:int>>.
```

On a local file the type also has to be one that DuckDB has. With `amount` declared `bananas`:

```text
 1. expose 'orders': DuckDB cannot hold its columns as declared: 'amount' is declared 'bananas', which DuckDB has no column type for. Column 'amount': Declare a FLUID column type such as string, integer, bigint, decimal(12,2), double, boolean, date or timestamp.
```

### A new column in the source

A `duckdb` build that brings in data from a source lets a new column of the source through when
the contract has no `schemaPolicy`, as for a contract of 0.7. To stop the run instead, write
`schemaPolicy: strict` under `exposes[].contract`. From the stable 0.8.0 on, a missing
`schemaPolicy` means `strict`, so write the one you want before then. With several CSV or Parquet
files, only the columns of the first file are looked at. See
[Schema evolution](./advanced/source-aligned-acquisition.md#schema-evolution).

### A CSV file is read with your column types

A CSV file has no types. Through FLUID 0.7 DuckDB guesses them from the first rows, and reads a
column with your type only where the guess would stop the run. In the preview a `duckdb` build
reads every column of the file with the types your contract declares. A JSON file and an SQLite
table are read the same way *(since 0.59.0)*.

Make a second folder, `try-csv-080`, and save this as `data/customers.csv`:

```csv
customer_id,postal_code,amount,visits
C001,01067,10.50,3
C002,8001,20.25,1
C003,00501,7,12
```

Save this as `contract.fluid.yaml`:

```yaml
fluidVersion: 0.8.0-preview.1
kind: DataProduct
id: sales.customers
name: customers
description: The customers of our shop, one row for each customer.
domain: sales
metadata:
  layer: Bronze
  owner:
    team: data-platform
  tags: [shop]
builds:
  - id: load_customers
    pattern: acquisition
    engine: duckdb
    properties:
      source:
        kind: filesystem
        mode: full_refresh
        streams: [data/customers.csv]
      sink:
        format: csv
exposes:
  - exposeId: customers
    kind: table
    binding:
      platform: local
      format: csv
      location:
        path: runtime/out/customers.csv
    contract:
      schema:
        - name: customer_id
          type: string
          required: true
        - name: postal_code
          type: string
        - name: amount
          type: decimal(12,2)
        - name: visits
          type: integer
```

```bash
fluid validate contract.fluid.yaml
fluid apply contract.fluid.yaml --yes --mode amend-and-build
cat runtime/out/customers.csv
fluid test contract.fluid.yaml
```

The output, shortened:

```text
✅ Valid FLUID contract (schema v0.8.0-preview.1)
...
✅ Executed: 1
...
customer_id,postal_code,amount,visits
C001,01067,10.50,3
C002,8001,20.25,1
C003,00501,7.00,12
...
✅ 7 passed  |  1 skipped  |  0 error(s)  |  0 warning(s)  |  1.13s
```

The postal codes keep their leading zeros, and the amounts are decimals with two places.

Now add a value that is no amount, and build again:

```bash
echo "C004,01069,n/a,2" >> data/customers.csv
fluid apply contract.fluid.yaml --yes --mode amend-and-build
```

The build exits `1`. Nothing is written, so the earlier file stays as it was:

```text
❌ duckdb build 'load_customers' failed: stream 'data/customers.csv': a value does not fit its declared type: data/customers.csv, line 5, column 'amount', declared decimal(12,2). Nothing of stream 'data/customers.csv' was written and its position did not move. Correct the value in the file, or declare a type that holds it.
```

The message holds no value of the row, on purpose. Open the file at the line it names.

## What is not in 0.8.0

FLUID 0.7.7 has the parts below. 0.8.0 leaves them to extensions of tools. 0.59.0 reads no
extension. *(since 0.60.0, not released yet)* Forge reads the
[rules about data](./advanced/forge-extensions.md): invariants, condition rules, life cycles, the
fewest children of a relationship, identifier formats and shared attributes. `fluid contract
upgrade` [moves a contract](./cli/contract.md#fluid-contract-upgrade) that holds them. The other
parts of the table wait for their extensions.

| Area | Parts |
| --- | --- |
| Streaming and jobs | Spark settings, Spark packages, Kafka streams, the settings of a Kafka topic that Forge creates, a schema registry, record mapping, applying changes to a table (`sink.changes`), managed Flink jobs |
| Running a pipeline | alerts, Airflow pools, an Airflow task runner, a compute class |
| Outputs and models | upkeep of Iceberg tables, exposure profiles, data profile outputs, the producer of an output, the life cycle of an entity (read from 0.60.0), the fewest children of a relationship (read from 0.60.0) |
| Rules | invariants and condition rules (read from 0.60.0), rules over groups of rows, the filter (`when`) of a rule |
| Privacy | the privacy policy, the contributor key, perturbation of values (the `permute`, `scale` and `shift` masks too), the protection of sensitive sums, the audience and clearance of a consumer |
| Columns | the format of an identifier and a shared attribute (read from 0.60.0), placeholder rules, Protobuf field numbers |
| Packaging containers | `athenaWorkgroup`, `emrApplication`, `kmsKey`, `lfTagVocabulary`, `mwaaEnvironment`, `schemaRegistry` |

A Debezium sink that writes a table with a key needs `sink.changes`, so it stays on 0.7.7 as
well. A 0.8.0 contract that writes one of these parts at its old place stops before anything runs:

```text
 1. /alerts: this part (alerts) has no place here in fluidVersion 0.8.0-preview.1. It comes back as an extension of Forge, which this version does not read yet. Until then keep the contract on fluidVersion 0.7.7, where everything works as before.
```

Keep such a contract on `fluidVersion: 0.7.7` until Forge reads these parts again.

## `extensions` and `requiredExtensions`

`extensions` holds what a tool has to say beyond FLUID, under the tool's own name, and may stand
at the top of the contract, on an output, a binding, a column, a build, an entry of `consumes` or
`consumers`, an environment and an output listed under an environment; Forge leaves its content
out of standard exports and says so. `requiredExtensions`, at the top only, names extensions that
nobody may ignore: 0.59.0 knows none, so `fluid validate`, `fluid plan` and `fluid apply`
refuse such a contract. *(since 0.60.0, not released yet)* It knows
[`io.github.agenticstiger.forge.data-rules`](./advanced/forge-extensions.md).

## Go back

Write `fluidVersion: 0.7.7`, or `0.7.6`, and run `fluid validate` and `fluid plan`. The first product
on this page passes as both, and its build writes the same file. So does the CSV product with the
file shown above *(since 0.59.0)*: 0.7 reads your type where the guessed one would stop the run.

- **On a cloud platform** your tables and columns stay as they are. Only the version number that
  Forge writes differs: on Snowflake and Databricks the next `fluid plan` shows that one value as a
  change. On AWS it stands in the copy of the contract kept beside the table. On Google Cloud the
  generated module is the same.
- **Take out what only 0.8.0 takes**, such as a password written in the contract. `fluid validate`
  names it.
- **Rules are read the 0.7 way again.** For example, `accuracy` is then a limit on the values, and
  a rule with nothing to measure can fail.

More on the release: [Changes in 0.58.0](./upgrading.md#changes-in-0-58-0).
