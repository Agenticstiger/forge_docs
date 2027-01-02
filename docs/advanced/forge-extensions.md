---
title: Forge's own parts in a FLUID 0.8.0 contract
description: "Where the parts of FLUID 0.7.7 that belong to Forge stand in a 0.8.0 contract: the extension for rules about data, requiredExtensions, the JSON Schema, what exports leave out, the error codes and an example."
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

Forge reads one extension today, `io.github.agenticstiger.forge.data-rules`, the rules about data.
The place is below `extensions.io.github.agenticstiger.forge.data-rules` of the object named.

| Part in 0.7.7 | Object that takes it | Member of the extension |
| --- | --- | --- |
| `contract.invariants` | an output (`exposes[]`) | `invariants` |
| `contract.dq.rules` of type `condition` | an output | `conditions`, and `conditionPositions` for their places in the list |
| `semantics.entities[].lifecycle` | an output | `lifecycle`, by the name of the entity |
| `semantics.relationships[].minChildren` | an output | `minChildren`, by the name of the relationship |
| `identifierFormat` of a column | a column | `identifierFormat` |
| `sharedAttribute` of a column | a column | `sharedAttribute` |
| *The other parts that 0.8.0 leaves out (second half of 0.60.0)* | | |

Without `conditionPositions`, the conditions stand after the other quality rules of the output.
See [Rules about valid data](../concepts/data-rules.md) for what each part says. `fluid validate`,
`plan`, `apply`, `test` and `generate` read the extension as they read the parts of 0.7.7, and a
finding names the place in your file. `fluid diff --baseline` grades a change of these rules as the
same change in 0.7.7, and a move of a contract to the extension removes no rule.

A part written at its old place in a 0.8.0 contract is refused, with the new place:

```text
/exposes/0/contract/invariants: in fluidVersion 0.8.0-preview.1 this part (invariants) stands in the extension io.github.agenticstiger.forge.data-rules, at /exposes/0/extensions/io.github.agenticstiger.forge.data-rules/invariants.
```

An entry of the [`environments` block](../concepts/environments-and-overlays.md#the-environments-block)
says where an output is, not its rules, so it cannot hold this extension. An overlay file can.

[`fluid contract upgrade`](../cli/contract.md#fluid-contract-upgrade) moves the parts for you.

## `requiredExtensions`

An extension that stands in the contract is read where the version of Forge knows it. A version that
does not know it passes over it. **0.59.0 passes `fluid validate` on an upgraded contract and runs none
of its rules.** List the extension at the top where nobody may pass over it:

```yaml
requiredExtensions: [io.github.agenticstiger.forge.data-rules]
```

0.59.0 and earlier releases that read 0.8.0 then refuse the contract:

```text
The contract lists requiredExtensions 'io.github.agenticstiger.forge.data-rules', and this data-product-forge does not know any required extension.
```

Nothing asks for the entry: `fluid contract upgrade` does not write it. A required extension that
Forge does not know stops every command that would act on the contract, and one that the contract
does not use is not consistent.

## The JSON Schema

The schema of the extension ships with the package, as
`fluid_build/schemas/fluid-extension-io.github.agenticstiger.forge.data-rules.json`. The table above
is `fluid_build/schemas/forge-extensions.json`. To print the folder:

```bash
python -c "import fluid_build, pathlib; print(pathlib.Path(fluid_build.__file__).parent / 'schemas')"
```

## What an export leaves out

Exports, catalog entries, the page of a plan, the record beside a table and what the MCP server hands
a model leave out the content of every extension. An export says so:

```text
The ODCS export left out the content of the extension(s) io.github.agenticstiger.forge.data-rules (at exposes[0].contract.schema[1], exposes[0])
```

`plan.json`, bundles, digests and what `fluid publish` sends hold the contract as you wrote it.

## Two error codes

| Code | When |
| --- | --- |
| [`contract_extension_not_read`](./error-codes.md#contract-extension-not-read) | A Forge extension holds something that cannot be read, or stands where it does not belong. Nothing is built. |
| [`contract_extension_unread`](./error-codes.md#contract-extension-unread) | A warning: a name that looks like a Forge extension and is none. It has no effect. |

For a wrong member, `fluid validate` names the place:

```text
/exposes/0/extensions/io.github.agenticstiger.forge.data-rules/invariants/0/chek: Additional properties are not allowed ('chek' was unexpected)
```

For a misspelt name:

```text
/exposes/0/extensions/io.github.agenticstiger.forge.data-rule: this version of Forge reads no extension of this name, so it has no effect. Did you mean io.github.agenticstiger.forge.data-rules?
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
