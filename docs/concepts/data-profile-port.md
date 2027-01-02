---
title: Data profile output port
description: "Declare kind: data_profile, an output port that will publish aggregate statistics about another expose and never a row (schema 0.7.7): what it declares, what fluid validate checks and where it can be bound."
---

# Data profile output port

*(since 0.60.0, not released yet)* In a 0.8.0 contract, the output says `kind: other`, and
`kind: data_profile` and `profile` stand in its extension `io.github.agenticstiger.forge.profiles`. See
[Forge's parts in a 0.8.0 contract](../advanced/forge-extensions.md).

*(since 0.51.0, [forge-cli #1366](https://github.com/Agenticstiger/forge-cli/pull/1366))*

A data profile is an output port that publishes aggregate statistics about another expose of the same product: counts per bucket, moments, quantile positions, distinct counts and, for event data, transition and dwell counts. It never publishes a row. Consumers that need the shape of a dataset and may not read its records, such as a simulation calibrated against observed behaviour, a drift monitor or a synthetic data generator, read the profile instead of the source.

The contract holds only the declaration: which expose is profiled, which columns, which statistics, the disclosure rules, the freshness and the readers. The numbers are never written into the contract, so the contract digest moves only when the declaration changes.

::: warning Declaration only
This release adds the kind, its `profile` block and the checks `fluid validate` runs on it. Nothing computes a profile yet: no command writes a profile state, no state format is published, and `fluid verify` does not check one. Declaring a profile today reserves the port and has its declaration checked; the statistics come in later releases.
:::

The kind needs `fluidVersion: 0.7.7`. *(since 0.59.0)* It is the stable default. A 0.7.6 contract with `kind: data_profile` fails `fluid validate`.

## An example

A library publishes weekly statistics about its loans to a planning group, without giving that group the loan records. The contract is valid as written: run it with `fluid validate contract.fluid.yaml --offline`.

```yaml
fluidVersion: "0.7.7"
kind: DataProduct
id: library.circulation.loans
name: Library Loans
description: Loans of a public library, with a profile port that publishes aggregate statistics of them and never a row.
domain: circulation
metadata:
  layer: Bronze
  owner:
    team: circulation

exposes:
  - exposeId: loans
    kind: table
    version: "1.0.0"
    binding:
      platform: local
      format: parquet
      location:
        path: data/loans.parquet
    contract:
      schema:
        - name: member_id
          type: string
          sensitivity: pii
        - name: late_fee
          type: "decimal(8,2)"
        - name: branch
          type: string
        - name: membership
          type: string
        - name: event_type
          type: string
        - name: event_ts
          type: timestamp

  - exposeId: loans_profile
    kind: data_profile
    version: "1.0.0"
    binding:
      platform: local
      format: json
      location:
        path: data/profiles/loans/
    qos:
      freshnessSLO: P8D
    policy:
      authz:
        readers: [group:collection-planners]
    profile:
      source: loans
      entity: member_id
      window: { column: event_ts, length: P7D, mode: tumbling }
      columns:
        - name: late_fee
          domain: range
          edges: ["0", "1", "2.5", "5", "10", "25"]
          resolution: "0.01"
        - name: membership
          domain: category
        - name: branch
          domain: category
        - name: event_type
          domain: category
      families: [histogram, moments, quantiles, distinct, transitions, dwell]
      quantiles: ["0.5", "0.9"]
      groupBy: [branch]
      sequence:
        activity: event_type
        time: event_ts
        dwellEdges: [PT0S, PT1H, PT6H, P1D, P7D]
      disclosure:
        minCellSize: 10
```

## What the port declares

A `data_profile` expose has an `exposeId`, `kind: data_profile`, a `version`, a `binding` and a `profile` block. It has no `contract` block: the shape of what it publishes is fixed, not declared per product.

| Field | Required | Meaning |
| --- | --- | --- |
| `source` | yes | The `exposeId` of the profiled expose, in the same contract. |
| `entity` | no | The column that identifies the person or thing a row is about: the privacy unit. It is counted and never published. |
| `window` | yes | `mode: tumbling` with a time `column` and a `length` (an ISO 8601 duration), or `mode: snapshot`. |
| `columns[]` | yes | Each has a `name` and a `domain`: `range` (numeric, with `edges`, and a `resolution` when `moments` is declared) or `category` (text). |
| `families` | yes | Any of `histogram`, `moments`, `quantiles`, `distinct`, `transitions`, `dwell`. |
| `quantiles` | with `quantiles` | The probabilities, as decimal strings. |
| `pairs` | no | Two-column lists of `range` columns, for sums of products. |
| `groupBy` | no | Up to two `category` columns of the profile. |
| `sequence` | with `transitions` or `dwell` | The `activity` column, the `time` column and `dwellEdges`. |
| `disclosure.minCellSize` | yes | The smallest count a cell may publish; at least 5. |
| `disclosure.maxDominance` | no | Between 0 and 1, exclusive. |
| `disclosure.differencing` | no | `accepted`: the owner accepts that two snapshots can be subtracted. |
| `disclosure.noise` | no | `mechanism`, `epsilon`, `delta` (gaussian only), `budget`, and `maxRowsPerEntity` when `entity` is set. |
| `announce` | no | `commitment` or `summary`. |

Edges, resolutions and quantile probabilities are decimal strings, such as `"2.5"`, so that no binary float enters what a profile will publish. A `range` column's edges must increase strictly and be multiples of its `resolution`.

## What fluid validate checks

The schema holds the shape: required fields, enums, decimal-string patterns and bounds such as `minCellSize` of at least 5. `fluid validate` checks the rest and reports each finding with its path, under the `contract_data_profile` error code. A check that needs the source runs only when the source is found.

- **The source.** `profile.source` names an expose of this contract that is not itself a profile and has a `contract.schema`.
- **The columns.** Every column the profile reads (`columns`, `groupBy`, `pairs`, `entity`, `window.column`, `sequence.time`) exists in the source schema. No column is profiled twice. A `range` column is numeric, a `category` column is text, and a window or sequence time column is a date or timestamp.
- **The families.** `moments` and `quantiles` need a `range` column, `quantiles` needs `profile.quantiles`, every `range` column has a `resolution` when `moments` is declared, and a `pairs` entry is two different `range` columns. `transitions` and `dwell` need `entity` and `sequence`, `dwell` needs `dwellEdges` that each run longer than the one before, and `sequence.activity` is a `category` column of the profile. A `groupBy` column is a `category` column of the profile.
- **Identifiers stay out.** A source column marked `pii`, `phi`, `tokenized`, `pseudonymized` or `encrypted` cannot be a `category`, since its labels would be identifiers: bucket it as a `range`, make it the `entity`, or leave it out. The `entity` itself is never published through `columns`, `groupBy`, `pairs` or `sequence.activity`. A column the source masks before it lands (`policy.privacy.masking`) is refused too: the profile would publish its stand-ins.
- **Readers see no more than the source lets them.** A column the source restricts for one of the profile's readers is refused (a `deny` or `mask` restriction that reaches the reader, or an `allow` restriction that does not cover it). The readers are the profile's `policy.authz.readers` and `writers`, and the principal of every `accessPolicy` grant that may reach the profile, whatever its permissions and conditions. Principals are compared as `binding.principals` maps them. When no reader is named, or the readers cannot be read, every restricted column is refused.
- **Disclosure.** A `snapshot` window needs `noise` or `differencing: accepted`. `noise` needs a positive `epsilon`, a `budget.epsilon` no smaller than it, `delta` with `gaussian` (and only there), and `maxRowsPerEntity` when `entity` is set. `announce: summary` is refused with a snapshot, noise or accepted differencing.
- **The window.** A `tumbling` window has a `column` and a `length`, and a `qos.freshnessSLO` must be longer than the window: a window is published only once it closes, so a shorter SLO could never be met. A `snapshot` takes neither `column` nor `length`. Months and years are compared at their least favourable length.
- **Fields that read a profile as rows** are refused on the profile expose: a `contract` block, `mcp`, `policy.privacy`, `policy.authz.columnRestrictions` and `policy.authz.rowFilters`. So is a `profile` block on any other kind.

It also warns when one contract declares two profiles of the same source, since their published counts can combine like the margins of one larger table, and when `profile.quantiles` or `sequence` is declared without the family that uses it.

Run against the example with `member_id` added to `columns` as a `category`, it reports:

```text
 1. exposes[1].profile.columns[4].domain: 'member_id' is marked sensitivity: pii on the source, so its labels would be identifiers; bucket it as a range, use it as profile.entity, or leave it out
 2. exposes[1].profile.entity: 'member_id' is the privacy unit, which is never published, and the profile also profiles it; remove it from columns, groupBy, pairs and sequence.activity, or name another entity
```

## Where a profile can be bound

A profile is stored as JSON files, never as a table. Its binding is limited to that:

| Platform | Format | Location keys |
| --- | --- | --- |
| `local` | `json` | `path` |
| `aws` | `json` | `bucket`, `path`, `region` |
| `gcp` | `json` | `bucket`, `path`, `project`, `region` |

The binding takes only `platform`, `format`, `location`, `principals`, `tags` and `labels`. Any other platform, format or key is refused, because the planners and emitters read a binding by its platform, format and location, not by the expose's kind, and would otherwise create a table for the profile. For the same reason a build whose `outputs` (or a stage's) name the profile is refused, and so is a build with neither `outputs` nor stages in a contract that has a profile, since the expose it writes would be guessed.

`fluid validate` reports these, and `fluid plan`, `fluid apply`, `fluid diff` (in its default drift mode; `--baseline` only compares two contract files and plans nothing) and `fluid generate iac` refuse them under the `data_profile_binding_refused` code before any provider reads the contract. With a valid binding, the AWS and GCP modules provision only the profile's bucket and its grants, and the local planner lands nothing for it.

## What other commands do with a profile

- `fluid test` reports the profile as not checked, instead of probing its location as a table.
- `fluid generate transformation` gives the engine the contract without its profiles, so no dbt or Dataform model is written for one.
- `fluid policy-check` asks a profile for no freshness rule.
- `fluid product-add` refuses `--type data_profile` and a data quality rule on a profile.
- `fluid generate standard` writes the profile into ODCS with no columns and the declaration in `fluidExtras`, and, with `--format odps-v4.1`, into ODPS as an output port of type `data_profile`. The Bitol ODPS (`odps-bitol`, also what `odps` means) lists it as an ordinary output port of its platform, with the declaration in the paired ODCS document. None of them carries statistics. The ODCS and ODPS importers do not read a profile back yet.

## Not built yet

The design is in forge-cli's [`RFC-data-profile-port.md`](https://github.com/Agenticstiger/forge-cli/blob/main/RFC-data-profile-port.md). Its later steps are not built: the profile state format and its announcement over OpenLineage, a reference profiler that computes states, and the check in `fluid verify` that the newest state is fresh and bound to its declaration.
