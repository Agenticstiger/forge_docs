---
title: Kafka provider
description: "Create the topics of a contract, and their registry subjects, on a Kafka-API broker with fluid apply --provider kafka: the binding.properties.topic block, the operator's broker and credential variables, state, drift, and what is proven."
---

# Kafka Provider

*(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* Create the topics a contract declares, and their registry subjects, on a Kafka-API broker, using the same contract format and CLI commands as the other providers.

**Status:** schema `0.7.7`
**Proven on:** Apache Kafka 3.9.1 (KRaft) with a Confluent Schema Registry (`cp-schema-registry` 7.9.10). Redpanda and Karapace are not claimed.

> **Why it matters**
> A topic is part of a data product like a table is. Declare its partitions, replication, cleanup policy and settings next to its columns, and `fluid apply --provider kafka` creates it, `fluid plan` refuses a schema change the registry would refuse, and `fluid diff` shows a setting somebody changed by hand.

---

## Overview

- ✅ **One topic per expose.** An expose with `binding.platform: kafka` and `binding.format: kafka_topic` becomes one topic of the [`Mongey/kafka`](https://github.com/Mongey/terraform-provider-kafka) OpenTofu provider (MIT, version `~> 0.13.0`).
- ✅ **Registry subjects.** A topic whose `binding.properties.registry` is `kind: confluent` also gets its value subject registered, with the Confluent provider that [the registry page](../advanced/schema-registry.md) describes.
- ✅ **A companion pass with its own state.** Kafka is provisioned beside another cloud, never instead of it. See [A second pass](#a-second-pass-with-its-own-state).
- ✅ **Offline checks.** `fluid validate` checks the topic block, `fluid plan` checks the value schema against the previous apply's state, and neither needs a broker.
- ✅ **Drift and verify.** `fluid diff` and `fluid verify --state-drift` compare the topic's settings with the apply's refreshed state, and `fluid verify` reads the registered schema.
- ❌ **Not in this release.** Adopting a topic that already exists, ACLs and grants (nothing applies a grant on a topic), a key subject, and any broker other than the one proven above.

## Prerequisites

| You need | Why |
| --- | --- |
| OpenTofu `1.12.0` or newer on `PATH` | `fluid apply` runs `tofu`. |
| `KAFKA_BOOTSTRAP_SERVERS` | The brokers, from you and never from the contract. |
| A Kafka-API broker you may create topics on | Proven on Apache Kafka 3.9.1 only. |
| A Confluent Schema Registry, if a topic names one | The registry credential is `SCHEMA_REGISTRY_API_KEY` and `SCHEMA_REGISTRY_API_SECRET`. |

## A contract

```yaml
fluidVersion: "0.7.7"
kind: DataProduct
id: library.desk_events
name: Library desk events
domain: library
metadata:
  layer: Silver
  owner:
    team: library-data
exposes:
  - exposeId: desk_events
    kind: topic
    binding:
      platform: kafka
      format: kafka_topic
      location:
        topic: library.desk-events
        host: broker-1.example:9093
      serialization:
        value: avro
      properties:
        topic:
          partitions: 6
          replicationFactor: 3
          cleanupPolicy: compact
          key: [event_id]
          config:
            min.insync.replicas: "2"
            segment.bytes: "1073741824"
        registry:
          kind: confluent
          url: https://registry.example:8081
          compatibility: BACKWARD
    lifecycle:
      retention: P30D
      expire: true
    contract:
      schema:
        - {name: event_id, type: string, required: true}
        - {name: desk, type: string}
        - {name: occurred_at, type: timestamp}
```

`fluid generate iac --provider kafka` writes the module, with `KAFKA_BOOTSTRAP_SERVERS=broker-1.example:9093,broker-2.example:9093` set. These are the resources it contains, from a real run:

```json
{
  "provider": {"kafka": {"bootstrap_servers": ["broker-1.example:9093", "broker-2.example:9093"]}},
  "resource": {
    "confluent_subject_config": {
      "library_desk_events_library_desk_events_value": {
        "compatibility_level": "BACKWARD",
        "subject_name": "library.desk-events-value"
      }
    },
    "kafka_topic": {
      "library_desk_events_library_desk_events": {
        "config": {
          "cleanup.policy": "compact",
          "min.insync.replicas": "2",
          "retention.ms": "2592000000",
          "segment.bytes": "1073741824"
        },
        "name": "library.desk-events",
        "partitions": 6,
        "replication_factor": 3
      }
    }
  }
}
```

(The real file also holds the `confluent_schema` resource with the Avro definition, and the `required_providers` block.)

## The topic block

*(since 0.60.0, not released yet)* In a 0.8.0 contract, the topic block stands in the binding's
extension `io.github.agenticstiger.forge.kafka`, as `topic`. See
[Forge's parts in a 0.8.0 contract](../advanced/forge-extensions.md).

`binding.properties.topic` is the typed description of the topic. The topic's name is `binding.location.topic`, else the `exposeId`: 1 to 249 characters of letters, digits, `.`, `_` and `-`, and not `.` or `..`. *(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))* These name rules apply only to an expose that has the block; an expose with no block validates whatever it is called.

*(since 0.56.0)* The `0.7.7` schema checks this block only on `platform: kafka` with `format: kafka_topic`, so another binding may give `properties.topic` any value again, such as `topic: orders` on a Pub/Sub binding. On a Kafka topic a text value is still refused: the topic's name is `binding.location.topic`.

| Field | Meaning |
| --- | --- |
| `partitions` | **Required, no default.** An integer of at least 1. A topic created with one partition by omission is a production surprise. Raising it updates the topic in place. Lowering it replaces the topic, which the data-loss gate stops unless you pass `--allow-data-loss`. |
| `replicationFactor` | Replicas per partition. Omit it, or write `-1`, and the topic takes the broker's own default when it is created (Kafka 2.4 and later); the count is left alone afterwards, so a broker that changes its default does not change the topic. A count the contract states is managed. |
| `cleanupPolicy` | `delete`, `compact` or `compact,delete`. Unset leaves the broker's default. |
| `key` | The columns of the record key, names from `contract.schema`. Checked against the schema. A key subject is not registered in this release. |
| `config` | Any other topic setting, a name and a string value (`min.insync.replicas`, `segment.ms`). A key must be a setting name. `partitions`, `replication.factor`, `cleanup.policy` and `retention.ms` are refused here because the block types them. |

**Retention comes from `lifecycle` only.** `lifecycle.retention` becomes `retention.ms` only with `lifecycle.expire: true`, the same rule that decides when forge-cli deletes data on the other providers. Without `expire: true` the retention is a declaration and the topic keeps the broker's. A month or a year reads at its longest, so the broker never deletes earlier than the period you declared.

Everything in the block is checked offline by `fluid validate` and held again in code, so an older schema version and `fluid generate iac` read it the same way. A contract in which no Kafka topic has a `binding.properties.topic` block is never routed to this provider automatically. When the provider runs, by `--provider kafka` or because a topic has the block, every Kafka topic of the contract needs it: `fluid generate iac`, `fluid plan` and `fluid apply` otherwise refuse the whole run (`kafka-topic-block-missing`). A label such as `partitions` or `retention` on it sets nothing: `fluid validate` notes that labels are not read.

### The registry subject

A topic whose `binding.properties.registry` is `kind: confluent` gets its value subject registered. The mode is the registry block's `compatibility`; when the block names none, `schemaEvolution.compatibility` of the contract chooses it:

| `schemaEvolution.compatibility` | Registry mode |
| --- | --- |
| `backward_compatible` | `BACKWARD_TRANSITIVE` |
| `forward_compatible` | `FORWARD_TRANSITIVE` |
| `full_compatible` | `FULL_TRANSITIVE` |
| `breaking` | `NONE` |

This mapping applies on the Kafka provider's topics only. `platform: confluent` and AWS Glue keep their own defaults, so no existing contract changes. The registry host and credential rules are on [Schema registry](../advanced/schema-registry.md#confluent-the-operator-s-registry).

## Commands

`--provider kafka` and `--provider confluent` are accepted by `fluid apply`, `fluid plan`, `fluid diff` and `fluid verify`. Through 0.48.0 the name was checked against the provider registry only, so the second pass that creates a contract's topics was refused as an unknown provider. `fluid apply` and `fluid plan` take `--provider` after the command. `fluid diff` and `fluid verify` read the global option, written before the command, or `FLUID_PROVIDER`; with neither, a contract whose only cloud is Kafka, with a `binding.properties.topic` block, selects it. On a contract that also binds another cloud, write `--provider kafka`, or the other cloud's state is the one compared.

```bash
fluid generate iac contract.fluid.yaml --provider kafka -o iac
fluid plan contract.fluid.yaml --provider kafka --out runtime/plan.json
fluid apply contract.fluid.yaml --provider kafka --yes
fluid --provider kafka diff contract.fluid.yaml
fluid --provider kafka verify contract.fluid.yaml --state-drift
```

- **`fluid plan`** checks the value schema against the version the apply's state holds, under the subject's mode, before anything is registered. `BACKWARD` refuses a required column added or a type the new schema cannot read, `FORWARD` a required column removed, `FULL` both, and `NONE` allows anything. It reads the state (`tofu show`, no refresh) and the module the contract emits, never the registry, and fails with `plan_schema_registry_failed` naming the column. A transitive mode is checked against the previous version only: the registry judges the older ones when the schema is registered. Without OpenTofu or a state, `fluid plan` goes on and the registry still decides at apply. A JSON Schema subject follows forge-cli's reader rules, which are looser than the registry's for an object that is open to other properties: plan passes the change with a warning.
- **`fluid apply`** creates the topics and the subject. *(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))* A saved plan is bound to the brokers it was made for: applying it with another `KAFKA_BOOTSTRAP_SERVERS`, or with none it can read, is refused, as another account, project or host is on the other clouds.
- **Changes that delete records need `--allow-data-loss`.** *(since 0.49.0, [forge-cli #1286](https://github.com/Agenticstiger/forge-cli/pull/1286))* A topic removed from the contract goes through the gate, and so does a change that makes the broker delete records: a `retention.ms`, `retention.bytes` or `delete.retention.ms` that is lowered, removed, or set where the topic had none (the broker's own default applied then, which the plan cannot read; a first `retention.ms` or `retention.bytes` of `-1`, no limit, is not held), and a `cleanup.policy` that gains `compact` or `delete`, or is set or removed. `fluid plan --tofu` says the apply will need the flag, and the refusal names each topic and what it loses. Other settings that can delete records in narrower cases, such as a lowered `min.compaction.lag.ms`, are not read.
- **`fluid diff`** compares the topic's settings with the apply's refreshed state, read from the directory `fluid apply` ran in (or named with `--workspace-dir`, `--state-backend` or `FLUID_STATE_BACKEND`), so a setting changed by hand, such as the retention, shows as drift. The broker is not dialled by forge-cli: only `tofu` talks to it. For the registry it compares the subject's column names and types with `contract.schema`; nullability is compared by `fluid verify`. `fluid diff` has no provider to plan with for these clouds, so it compares the apply's state and the registry subject instead.
- **`fluid verify`** reads the topic's value subject from its Confluent registry, read only, with no Kafka client as a dependency, and compares its columns, types and nullability with `contract.schema`. A topic with no registry block is reported as skipped, an unregistered subject as absent in `fluid diff` and not checked in `fluid verify`, and an unreachable registry as an error. An expose marked [`producer: {kind: external}`](../concepts/builds-exposes-bindings.md#streams-written-outside-forge-cli-producer) that is not a Kafka topic is not checked.
- **`fluid generate iac`** needs `KAFKA_BOOTSTRAP_SERVERS` to write the module, since the list is the one setting the provider has no environment default for.

Run from a folder with no apply state, `fluid diff` says so and goes on with the live checks:

```text
State drift check: not run (no apply state for this contract at .fluid/iac/kafka/library_desk_events: run from the directory `fluid apply` ran in (or pass --workspace-dir), or name the remote state with --state-backend / FLUID_STATE_BACKEND). Drift comes from the live checks alone.
```

Without a broker list the commands stop:

```text
❌ unsupported_binding  [ERR_UNSUPPORTED_BINDING]
  kind: kafka-bootstrap-unset
  error: KAFKA_BOOTSTRAP_SERVERS is not set. The brokers come from the operator's environment, never from the contract: the SASL credential is sent where the operator pointed, not where a contract names.
  remediation: ['Set KAFKA_BOOTSTRAP_SERVERS to the brokers, comma separated host:port.']
```

`fluid plan` only warns about it (the plan and the apply may run with different variables), and `fluid apply` and `fluid generate iac` refuse.

## A second pass with its own state

Kafka is a **companion** cloud. A contract that also binds tables to AWS, GCP or Snowflake keeps applying exactly as before, with the same module and the same state, and the topics are a second pass:

- **Automatic provider choice leaves Kafka out** beside any other cloud, so no contract that applies today changes. `--provider kafka` selects it on any contract, and it never contradicts another provider flag.
- **A contract is routed to Kafka by itself** only when it is the only cloud and declares a `binding.properties.topic` block. A product that names topics only to describe them, because a Flink job or a connector creates them, keeps the apply it has.
- **The pass has its own state**, under `fluid/<product id>/kafka/...`, because the provider is a segment of every state key, and its own plan.
- **A run that leaves the topics says so.** After an apply that did not create the topics of a contract that declares the block:

```text
  note: this run does not create the Kafka topics desk_events (library.desk-events). Run: fluid apply mixed.yaml --provider kafka
```

## The operator's variables

The brokers and the credential come from you, never from the contract. A contract's `location.host` must be one of the brokers you list, or the run is refused: your SASL password goes only where you pointed.

| Variable | Meaning |
| --- | --- |
| `KAFKA_BOOTSTRAP_SERVERS` | Required. Comma separated `host:port` (an IPv6 host as `[::1]:9092`). Written into the module: it is not a secret, and it binds a saved plan to the cluster it was made for. A cloud metadata or link-local address is refused even when listed. |
| `KAFKA_SASL_USERNAME`, `KAFKA_SASL_PASSWORD` | The credential, read by the provider and never written into the module. |
| `KAFKA_SASL_MECHANISM` | `plain`, `scram-sha256` or `scram-sha512`. Another value is refused. |
| `KAFKA_ENABLE_TLS` | TLS on the connection. With a SASL credential set and TLS turned off, the run is refused: the password would travel in plain text. |
| `FLUID_KAFKA_ALLOW_PLAINTEXT_LOOPBACK=1` | The one exception: a broker on this machine only (every listed broker is loopback). |
| `KAFKA_CA_CERT`, `KAFKA_CLIENT_CERT`, `KAFKA_CLIENT_KEY` | The certificates the provider reads. |
| `KAFKA_SKIP_VERIFY` | Refused when set to a true value (`1`, `t`, `true`, `yes`, `on`): TLS certificates would not be checked and the credential could go to any host that answers. Give the provider the CA instead. |
| `SCHEMA_REGISTRY_REST_ENDPOINT`, `SCHEMA_REGISTRY_ID`, `SCHEMA_REGISTRY_API_KEY`, `SCHEMA_REGISTRY_API_SECRET` | The registry and its credential, for a topic that names one. The credential goes only to the registry named in `SCHEMA_REGISTRY_REST_ENDPOINT`. |
| `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`, `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST` | For a registry that is not on this machine: list its host in the first, and grant `SCHEMA_REGISTRY_API_SECRET@<host>` in the second. `fluid validate` warns without them, and `fluid plan` and `fluid apply` refuse. The registry's URL must be `https`. |

A project `.env` cannot set `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_ENABLE_TLS`, `KAFKA_SASL_MECHANISM`, `KAFKA_SKIP_VERIFY`, `KAFKA_CA_CERT` or `KAFKA_CLIENT_CERT`, or the registry endpoint and id: see [What a project's `.env` may set](../advanced/project-dotenv-trust.md). Export them in the shell or CI environment.

## What `fluid validate` says

- **A grant over a topic fails `--strict`.** `fluid validate` warns when `accessPolicy` grants read access over a Kafka topic, because nothing applies a grant on a topic (`fluid policy-compile` has no Kafka binding), so the grant would read as declared while the broker's own ACLs decide. *(since 0.49.0, [forge-cli #1285](https://github.com/Agenticstiger/forge-cli/pull/1285))* A grant covers the exposes its `resources` name, or every expose when it names none, so a grant scoped to a table does not warn about a topic beside it. A grant whose `resources` name no expose, such as `$.datasets[0]`, may cover the topic and is warned about by name. A warning fails `fluid validate --strict` and so `fluid ship`. Scope the grant to the exposes forge-cli can apply it to, naming each by id (`$.exposes[?(@.exposeId=='<id>')]`), or remove it, and manage the topic's access in the broker. The `fluid policy-compile` warning for such an expose names the expose and the broker. The `fluid validate` text:

```text
exposes[0]: accessPolicy grants read access ('group:readers@library.example.com') over a Kafka topic, and nothing applies it: fluid policy-compile has no Kafka binding, so the grant reads as declared while the broker's own ACLs decide who may read. Manage the topic's access in the broker, and scope the grant's resources to the exposes forge-cli can apply it to (for example $.exposes[?(@.exposeId=='<id>')]), or remove it.
```

- **The topic block is checked offline:** the name's grammar, one resource per topic (two names that differ only in punctuation, such as `.` versus `_` or `-`, are refused, since Kafka treats `.` and `_` as one name in its metrics and forge-cli as one OpenTofu resource), `partitions`, `replicationFactor`, `cleanupPolicy`, `key` columns, the `config` keys, and an unreadable `lifecycle.retention`.
- **A Confluent registry host** that is not in `FLUID_ACQUISITION_DEPLOYMENT_HOST_ALLOWLIST`, or a secret not granted in `FLUID_ACQUISITION_SECRET_REF_ALLOWLIST`, is a warning, and `--strict` fails on it.
- `fluid doctor` no longer counts a Kafka topic that names no `binding.properties.topic` block as a cloud.

*(since 0.56.0)* Where an `<account id>-fluid-data` bucket is named for a topic's data, `fluid apply` asks S3 whose it is, also on a run that applies to Confluent only. Without an AWS sign-in, a run that writes there stops, and applying a Confluent expose or creating a Tableflow topic counts as writing, with or without a build: sign in to AWS or name another bucket. See [the `<account>-fluid-data` bucket](./aws.md#default-bucket-0-56-0).

## Known limits

- A topic that already exists is not adopted: `tofu apply` says so. Create it with the contract, or remove it from the broker first.
- Only `plain`, `scram-sha256` and `scram-sha512` are served. The client key passphrase (`KAFKA_CLIENT_KEY_PASSPHRASE`) is not in the list of credential variables forge-cli passes.
- Avro default semantics in the offline compatibility check follow forge-cli's existing rules, not the registry's, and `fluid diff` compares nested types at the top level only. The registry has the last word when a schema is registered.
- The `propertyNames` rule on `topic.config` is checked in code, not in the schema.
- Redpanda, Karapace and brokers other than Apache Kafka are not claimed. The Confluent provider cannot create a schema on Karapace 4.1 or Redpanda 24.2.

## Next steps

- *(from 0.55.0, [forge-cli #1498](https://github.com/Agenticstiger/forge-cli/pull/1498))* Profile the records of a topic: [Profiling a Kafka topic](../cli/profile.md#profiling-a-kafka-topic). *(since 0.56.0)* The values may also be Avro or JSON records written through a schema registry, as Confluent's serializers write them. Name your registry in `SCHEMA_REGISTRY_REST_ENDPOINT`, with `SCHEMA_REGISTRY_API_KEY` and `SCHEMA_REGISTRY_API_SECRET` if it asks for a login. Protobuf is not supported yet, and in an Avro record a `float`, `double`, list, map or nested record column can't be profiled.

- [Schema registry](../advanced/schema-registry.md): consumed and produced subjects, and the registry credential.
- [Managed Flink to Iceberg](../advanced/managed-flink-iceberg.md): a job that reads a topic, which the contract's own producers write.
- [Builds, exposes, bindings](../concepts/builds-exposes-bindings.md#streams-written-outside-forge-cli-producer): the `producer` marker for a stream that something else writes.
