---
title: Forge's own parts in a FLUID 0.8.0 contract
description: "Where the parts of FLUID 0.7.7 that belong to Forge stand in a 0.8.0 contract: the ten extensions, requiredExtensions, the containers, environments, exports, error codes and examples."
---

# Forge's own parts in a FLUID 0.8.0 contract

*(since 0.60.0, not released yet)* A preview of FLUID 0.8.0 is not for production: see
[Try FLUID 0.8.0](../try-fluid-0.8.0.md). The stable default stays `0.7.7`, where these parts stand
at their own places.

## Why they are in extensions

FLUID 0.8.0 keeps in the core what every tool that reads a contract can use. Parts of 0.7.7 that
belong to one tool stand in `extensions`, under the name of that tool. FLUID gives such content no
meaning of its own: Forge reads its extensions, and other tools pass over them.

## The parts, their extensions and places

Forge reads ten extensions. Each name starts with `io.github.agenticstiger.forge.`. The place is below
`extensions.<name>` of the object named. `exposes[]` is an output.

| Extension | What it holds | In 0.7.7 | In 0.8.0: object, member | `requiredExtensions` |
| --- | --- | --- | --- | --- |
| `data-rules` | Rules about valid data | `contract.invariants`; `contract.dq.rules` of type `condition`; `semantics.entities[].lifecycle`; `semantics.relationships[].minChildren`; `identifierFormat` and `sharedAttribute` of a column | output: `invariants`, `conditions` and `conditionPositions`, `lifecycle`, `minChildren`. Column: `identifierFormat`, `sharedAttribute` | Not needed |
| `streams` | Packages, streams, mappings, changes of a sink, managed Flink | `properties.package`, `stream`, `mapping`, `sink.changes` and `parameters.flink.management` of a build | build: `package`, `stream`, `mapping`, `changes`, `flinkManagement` | Needed when a build has a `package`, a `stream`, a `mapping`, `changes: apply` or `flinkManagement` |
| `spark` | Where and how a Spark build runs | `properties.parameters.spark` of a build | build: `parameters` | Not needed |
| `kafka` | Topics, schema registries, Protobuf numbers | `binding.properties.topic` of a Kafka topic and `binding.properties.registry`; `protobuf` of a column | binding: `topic`, `registry`. Column: `protobuf` | Not needed |
| `operations` | Alerts, Airflow settings, upkeep of Iceberg tables | `alerts`; `orchestration.airflow.poolPerOutputTable`; `execution.orchestration.airflow.poolPerOutputTable` and `taskRunner` of a build; `iceberg.maintenance` of an output | contract: `alerts`, `airflow`. Build: `airflow`. Output: `icebergMaintenance` | Not needed |
| `snowflake` | Compute classes | `execution.runtime.resources.computeClass` of a build | build: `computeClass` | Not needed |
| `privacy` | Rules for releases, who a consumer is, masks that distort | `privacy`; `audience` and `clearance` of a consumer; `policy.privacy.contributorKey`, `sensitiveSums`, `perturbation`, and the masks `scale`, `shift` and `permute` | contract: `privacy`. Consumer: `audience`, `clearance`. Output: `contributorKey`, `sensitiveSums`, `perturbation`, `masking` and `maskingPositions` | Always |
| `placeholders` | Stand-ins for values that are not known yet | `placeholders` of a column | column: `placeholders` | Always |
| `profiles` | An output that is a data profile | `kind: data_profile` and `profile` of an output | output: `kind`, `profile`. The output itself says `kind: other` | Always |
| `producers` | An output that something outside the product writes | `producer` of an output | output: `producer` | Always |

The members of each extension are as in 0.7.7, and the commands read them as they read the parts of
0.7.7. `fluid diff --baseline` grades a change of them as the same change in 0.7.7, and names the
place in the extension. A part written at its old place in a 0.8.0 contract is refused, with the new
place:

```text
/exposes/0/contract/invariants: in fluidVersion 0.8.0-preview.1 this part (invariants) stands in the extension io.github.agenticstiger.forge.data-rules, at /exposes/0/extensions/io.github.agenticstiger.forge.data-rules/invariants.
```

[`fluid contract upgrade`](../cli/contract.md#fluid-contract-upgrade) moves the parts for you.

## `requiredExtensions`

A version of Forge that does not know an extension passes over it. `requiredExtensions`, at the top
of the contract, names those that nobody may pass over: such a version then refuses the contract.
The table says which ones Forge asks for. A contract that leaves one of them out is refused:

```text
/exposes/0/extensions/io.github.agenticstiger.forge.privacy: add io.github.agenticstiger.forge.privacy to requiredExtensions: a tool that does not know this extension would build, serve or share the data without what it protects.
```

0.59.0 knows no required extension and refuses a contract that lists one. Where nothing asks for the
entry, as with the rules about data, **0.59.0 passes `fluid validate` and runs none of them.** List
the extension yourself if that must not happen. A required extension that Forge does not know stops
every command that would act on the contract.

An extension of Forge that `requiredExtensions` lists and that no object of the contract has is
refused too. `fluid validate` calls the contract not consistent, and a command that acts says:

```text
/requiredExtensions/0: the contract requires io.github.agenticstiger.forge.privacy, and no object of it has this extension, so nothing of what it asks for would be done. Write the extension where it belongs, or take the name out of requiredExtensions. Nothing was built.
```

Where the contract has extensions that Forge does not read, the message names them, because one of
them is probably the one that was meant. Where the extension stands in an overlay alone, the contract
is right with that `--env` and refused without it.

An `extensions` that is no object is refused by every command that acts on the contract, as
`fluid validate` refuses it.

## Names that are nearly one of Forge's

Two extensions protect data, `privacy` and `profiles`. A name that is meant as one of them and is
none is refused, with the right name:

- a slip of the pen, such as `io.github.agenticstiger.forge.privcy`;
- a shortened name, such as `forge.privacy`;
- `io.github.agenticstiger.forge.` in front of what `privacy` or `profiles` holds, such as `io.github.agenticstiger.forge.masking`.

```text
/exposes/0/extensions/io.github.agenticstiger.forge.privcy: this version of Forge reads no extension of this name, and it reads like one of Forge that protects data. Write io.github.agenticstiger.forge.privacy.
```

A name of another owner or product, such as `org.example.privacy` or
`io.github.agenticstiger.flux.masking`, passes with a warning, where the same object has none of
Forge:

```text
/exposes/0/extensions/org.example.privacy: Forge does not read this extension, so for Forge it hides and limits nothing here. If it was meant as the one of Forge, write io.github.agenticstiger.forge.privacy.
```

Another name that is close to one of Forge's gets a warning and has no effect.

## Streams, Spark and Kafka

A city bike system reads the events of its docks from Kafka and writes an Iceberg table with Spark.
It also declares a topic for alarms.

```yaml
fluidVersion: 0.8.0-preview.1
requiredExtensions:
- io.github.agenticstiger.forge.streams
kind: DataProduct
id: bikes.dock_events
name: dock-events
description: Each time a city bike leaves or reaches a dock.
domain: mobility
metadata:
  layer: Bronze
  owner:
    team: bike-data
builds:
  - id: load-docks
    engine: spark
    pattern: embedded-logic
    outputs:
    - dock_events
    extensions:
      io.github.agenticstiger.forge.streams:
        stream:
          kind: kafka
          topic: bikes.docks
          format: json
          trigger:
            processingTime: PT1M
          startingOffsets: earliest
          schema:
          - name: dock_id
            type: string
            required: true
          - name: card
            type: string
          - name: event_time
            type: timestamp_ltz
        mapping:
          columns:
          - name: card_hash
            from: card
            maskAtIngest: hash
      io.github.agenticstiger.forge.spark:
        parameters:
          runtime: emr-serverless
          mode: streaming
          applicationId: 00fexampleapp0001
          maskKeySecretArn: arn:aws:secretsmanager:eu-central-1:000000000001:secret:bikes-mask-key-AbCdEf
          source:
            mskClusterArn: arn:aws:kafka:eu-central-1:000000000001:cluster/bikes/0a1b2c3d-4e5f-6a7b-8c9d-0e1f2a3b4c5d-1
            auth: msk-iam
            groupIdPrefix: fluid-bikes-docks
exposes:
  - exposeId: dock_events
    kind: table
    binding:
      platform: aws
      format: iceberg
      location:
        database: bikes
        table: dock_events
        bucket: bike-lake
        path: iceberg/bikes/dock_events/
        region: eu-central-1
    contract:
      schema:
        - {name: dock_id, type: string, required: true}
        - {name: card_hash, type: string}
        - {name: event_time, type: timestamp_ltz}
  - exposeId: dock_alarms
    kind: topic
    binding:
      platform: kafka
      format: kafka_topic
      location:
        topic: dock-alarms
      extensions:
        io.github.agenticstiger.forge.kafka:
          topic:
            partitions: 3
            key:
            - dock_id
    contract:
      schema:
        - name: dock_id
          type: string
          required: true
          extensions:
            io.github.agenticstiger.forge.kafka:
              protobuf:
                field: 1
```

`fluid validate` passes it. It warns that the Spark application and the MSK cluster are not in
`FLUID_SPARK_TARGET_ALLOWLIST`, which the operator sets before `generate` and `apply`. `fluid plan`
gives four actions:

```text
1. provision_dock_events (provisionDataset)
2. provision_dock_alarms (provisionDataset)
3. schedule_load-docks (scheduleTask)
4. spark_load-docks (spark.reconcile)
```

See [Spark and Iceberg on AWS](./spark-iceberg-aws.md), [Managed Flink](./managed-flink-iceberg.md)
and [Schema registry](./schema-registry.md) for what each setting does. A managed Flink build of a
0.8.0 contract that has the settings of the managed lane and no `flinkManagement` is refused.

## Alerts, Airflow settings, table upkeep and compute classes

An Airflow setting needs `orchestration.engine` beside it (`execution.orchestration.engine` for a
build), as in 0.7.7.

```yaml
fluidVersion: 0.8.0-preview.1
kind: DataProduct
id: gym.visits
name: visits
description: One row for each visit of a member of the gym.
domain: sport
metadata:
  layer: Silver
  owner:
    team: gym-data
orchestration: {engine: airflow}
extensions:
  io.github.agenticstiger.forge.operations:
    alerts:
      routes: [{name: team, kind: slack, events: [failure]}]
    airflow:
      poolPerOutputTable: true
builds:
  - id: load
    engine: sql
    pattern: embedded-logic
    outputs: [visits]
    properties:
      sql: SELECT 1 AS visit_id
    execution:
      orchestration: {engine: airflow}
    extensions:
      io.github.agenticstiger.forge.operations:
        airflow:
          taskRunner:
            kind: kubernetes
            image: registry.example.org/gym/load@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
            release: /releases/visits
exposes:
  - exposeId: visits
    kind: table
    binding:
      platform: aws
      format: iceberg
      location: {database: gym, table: visits, bucket: gym-lake, path: silver/visits, region: eu-central-1}
    contract:
      schema:
        - {name: visit_id, type: integer, required: true}
    extensions:
      io.github.agenticstiger.forge.operations:
        icebergMaintenance:
          backend: glue
          roleArn: arn:aws:iam::000000000001:role/gym-upkeep
          expireSnapshots: {olderThan: P7D, retainLast: 5}
```

A compute class stands in a second contract here, because one plan takes one cloud:

```yaml
fluidVersion: 0.8.0-preview.1
kind: DataProduct
id: gym.visits_by_day
name: visits-by-day
domain: sport
metadata:
  layer: Gold
  owner:
    team: gym-data
builds:
  - id: summary
    engine: sql
    pattern: embedded-logic
    outputs: [visits_by_day]
    properties:
      sql: SELECT 1 AS visits
    execution:
      runtime: {platform: snowflake}
    extensions:
      io.github.agenticstiger.forge.snowflake:
        computeClass: transform-small
exposes:
  - exposeId: visits_by_day
    kind: table
    binding:
      platform: snowflake
      format: snowflake_table
      location: {database: GYM, schema: PUBLIC, table: VISITS_BY_DAY}
    contract:
      schema:
        - {name: visits, type: integer}
```

with this `fluid.compute.yaml` beside it (see [`fluid compute`](../cli/compute.md)):

```yaml
fluidComputePolicy: 1
environments: [dev]
defaultEnvironment: dev
snowflake:
  classes:
    transform-small:
      warehouses: {dev: DEV_GYM_XS}
```

`fluid validate` and `fluid plan` pass both. `plan` says that the contract beside the table leaves
the extensions out.

## Privacy and placeholders

The trips of a city bike. The mask `hash` stays in the core, and `shift` is Forge's:

```yaml
fluidVersion: 0.8.0-preview.1
requiredExtensions:
  - io.github.agenticstiger.forge.privacy
  - io.github.agenticstiger.forge.placeholders
kind: DataProduct
id: bikes.trips
name: trips
description: One row for each trip with a city bike.
domain: mobility
metadata:
  layer: Silver
  owner:
    team: bike-data
extensions:
  io.github.agenticstiger.forge.privacy:
    privacy: {unit: {expose: trips, key: rider}, maxRho: 0.5, minimumCell: 20}
consumers:
  - name: city-planning
    type: dashboard
    exposeIds: [trips]
    extensions:
      io.github.agenticstiger.forge.privacy: {audience: external, clearance: internal}
exposes:
  - exposeId: trips
    kind: table
    binding:
      platform: local
      format: csv
      location: {path: out/trips.csv}
    policy:
      privacy:
        masking: [{column: rider, strategy: hash}]
    extensions:
      io.github.agenticstiger.forge.privacy:
        contributorKey: [rider]
        masking:
          - {column: started_on, strategy: shift, params: {maxDays: 90}}
    contract:
      schema:
        - {name: trip_id, type: string, required: true}
        - {name: rider, type: string}
        - name: station
          type: string
          extensions:
            io.github.agenticstiger.forge.placeholders:
              placeholders: {values: [TBD]}
        - {name: started_on, type: date}
```

A member of `params` that `scale`, `shift` or `permute` does not have, such as `salt`, is refused by
the schema of the extension:

```text
/exposes/0/extensions/io.github.agenticstiger.forge.privacy/masking/0/params/salt: Additional properties are not allowed ('salt' was unexpected)
```

The masks of the core and those of the extension are one list. `maskingPositions` says where the
ones of the extension stand in it; without it they stand at the end. `fluid validate` passes the
contract with two warnings: `shift` names no `params.family`, and `TBD` is a placeholder. It also
notes what `shift` does not protect against. `fluid plan` gives one action, `provision_trips`.

## Data profiles and outside producers

An output that is a data profile says `kind: other`, and `kind: data_profile` in the extension, so
that a tool without the extension takes it for nothing else. A producer marker stands on an output
of kind `topic` or `stream`.

```yaml
fluidVersion: 0.8.0-preview.1
requiredExtensions:
  - io.github.agenticstiger.forge.profiles
  - io.github.agenticstiger.forge.producers
kind: DataProduct
id: library.loans
name: loans
description: The loans of our library.
domain: library
metadata:
  layer: Silver
  owner:
    team: library-data
exposes:
  - exposeId: returns
    kind: topic
    version: "1.0.0"
    binding:
      platform: kafka
      format: kafka_topic
      location: {topic: library.returns}
    extensions:
      io.github.agenticstiger.forge.producers:
        producer: {kind: external, system: return-desk}
    contract:
      schema:
        - {name: loan_id, type: string, required: true}
  - exposeId: loans
    kind: table
    version: "1.0.0"
    binding:
      platform: postgres
      format: postgres_table
      location: {schema: public, table: loans}
    contract:
      schema:
        - {name: loan_id, type: string, required: true}
        - {name: member, type: string}
        - {name: days, type: integer}
        - {name: lent_at, type: timestamp}
  - exposeId: loans_profile
    kind: other
    version: "1.0.0"
    binding:
      platform: local
      format: json
      location: {path: out/loans_profile}
    extensions:
      io.github.agenticstiger.forge.profiles:
        kind: data_profile
        profile:
          source: loans
          entity: member
          window: {mode: tumbling, column: lent_at, length: P1D}
          columns:
            - {name: days, domain: range, edges: ["0", "7", "28"], resolution: "1"}
          families: [histogram]
          disclosure: {minCellSize: 10}
```

`fluid validate` passes it, and `fluid plan` gives `provision_returns`, `provision_loans` and
`provision_loans_profile`.

## Containers that need no extension

The container kinds `athenaWorkgroup`, `emrApplication`, `kmsKey`, `lfTagVocabulary`,
`mwaaEnvironment` and `schemaRegistry` stand under `packaging.containers`, where 0.7.7 has them.
`mwaaEnvironment: isolated` is refused, as in 0.7.7. A name that is nearly a known one, such as
`Bucket`, `kmskey` or `buckets`, is refused by `fluid validate` and by the commands that act:

```text
packaging (invalid-container-kind): packaging.containers.Bucket is no container forge knows. Did you mean bucket?
```

Any other unknown kind gets a warning:

```text
packaging.containers.ledger: Forge creates no container of this kind, so nothing was done for it
```

## What an environment can change

An entry of the [`environments` block](../concepts/environments-and-overlays.md#the-environments-block)
says where an output is. Of the extensions it can change only the `topic` and the `registry` of a
binding, one setting at a time. With this entry added to the contract of the city bike docks,
`fluid plan --env prod` plans the topic with 12 partitions and the key `dock_id`, which the entry
does not name:

```yaml
environments:
  prod:
    exposes:
      - exposeId: dock_alarms
        binding:
          platform: kafka
          format: kafka_topic
          location: {topic: dock-alarms}
          extensions:
            io.github.agenticstiger.forge.kafka:
              topic: {partitions: 12}
```

An entry changes nothing else of an extension of Forge. An overlay file can, as in 0.7.7:

```text
/environments/prod/exposes/0/extensions/io.github.agenticstiger.forge.privacy: an environment does not change this extension here. Change it in the contract, or in the overlay file of the environment. Nothing was applied.
```

## What an export leaves out

Exports, catalog entries and the page of a plan leave out the content of an extension, and say so.
They still say as much as they say of a 0.7.7 contract: that a column is masked and how, who a
consumer is, the rules for releases, that an output is a data profile, and who else writes one. They
hold no setting of a mask. The ODCS export of the trips above lists, for its masks:

```yaml
masking:
- column: rider
  strategy: hash
- column: started_on
  strategy: shift
```

The record beside a table and what the MCP server hands a model leave the extensions out.
`plan.json`, bundles, digests and what `fluid publish` sends hold the contract as you wrote it.

## Error codes

| Code | When |
| --- | --- |
| [`contract_extension_not_read`](./error-codes.md#contract-extension-not-read) | A Forge extension holds something that cannot be read, or stands where it does not belong. Nothing is built. |
| [`contract_extension_unread`](./error-codes.md#contract-extension-unread) | A warning: a name that looks like a Forge extension and is none. It has no effect. |

For a wrong member, `fluid validate` names the place:

```text
/exposes/0/extensions/io.github.agenticstiger.forge.data-rules/invariants/0/chek: Additional properties are not allowed ('chek' was unexpected)
```

## The JSON Schemas

Each extension has a schema in the package, `fluid_build/schemas/fluid-extension-<name>.json`.
`fluid_build/schemas/forge-extensions.json` is the table of the moves. To print the folder:

```bash
python -c "import fluid_build, pathlib; print(pathlib.Path(fluid_build.__file__).parent / 'schemas')"
```

## From Python

`fluid_build.api` (version 1.6) reads the extensions: `expand_extensions(contract)` gives the form
for the engines, with each part at its place of 0.7.7 too, `written_contract` undoes it,
`written_path` says where the author wrote something, `forge_extensions()` lists what this version
reads, and `ExtensionNotRead` is raised where an extension cannot be read.

```python
from fluid_build.api import expand_extensions, load_contract

contract = load_contract("contract.fluid.yaml").contract
sorted(expand_extensions(contract)["exposes"][0]["contract"])
# ['dq', 'invariants', 'schema']
```

## An example, before and after

A library keeps its loans in one output. In 0.7.7, `contract.fluid.yaml` is:

```yaml
# The loans of our town library.
fluidVersion: 0.7.7
kind: DataProduct
id: library.loans
name: loans
description: The loans of our library, one row for each loan.
domain: library
metadata:
  layer: Bronze
  owner:
    team: library-data
builds:
  - id: load_loans
    pattern: acquisition
    engine: duckdb
    properties:
      source:
        kind: filesystem
        connection:
          uri: data/loans.csv
        mode: full_refresh
        streams: [loans]
      sink:
        format: parquet
    outputs: [loans]
exposes:
  - exposeId: loans
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/loans.parquet
    contract:
      schema:
        - {name: loan_id, type: integer, required: true}
        - name: card_number
          type: string
          identifierFormat:
            - {prefixes: ["LC-"], mask: "9999"}
        - {name: lent_on, type: date}
        - {name: due_on, type: date}
        - {name: returned_on, type: date}
      invariants:
        - {id: due_after_lending, check: "lent_on <= due_on"}  # a loan is never due before it starts
      dq:
        rules:
          - id: returned_after_lending
            type: condition
            severity: error
            check: returned_on >= lent_on
            when: returned_on IS NOT NULL
```

After `fluid contract upgrade contract.fluid.yaml --write`, the same file is on 0.8.0. The top and
the builds stay as they were, except for `fluidVersion: 0.8.0-preview.1`:

```yaml
exposes:
  - exposeId: loans
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: out/loans.parquet
    contract:
      schema:
        - {name: loan_id, type: integer, required: true}
        - name: card_number
          type: string
          extensions:
            io.github.agenticstiger.forge.data-rules:
              identifierFormat:
                - {prefixes: ["LC-"], mask: "9999"}
        - {name: lent_on, type: date}
        - {name: due_on, type: date}
        - {name: returned_on, type: date}
    extensions:
      io.github.agenticstiger.forge.data-rules:
        invariants:
          - {id: due_after_lending, check: "lent_on <= due_on"}  # a loan is never due before it starts
        conditions:
          - id: returned_after_lending
            type: condition
            severity: error
            check: returned_on >= lent_on
            when: returned_on IS NOT NULL
```

With a file `data/loans.csv` of two loans, both contracts build the same table. `fluid test` on the
upgraded one ends with:

```text
Data-quality rules: 3/3 passed
```
