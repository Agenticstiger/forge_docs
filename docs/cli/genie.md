---
title: fluid genie
description: One Databricks AI/BI Genie space over several data products, with a join for every foreign key the contracts declare.
---

# `fluid genie`

*(since 0.30.0, [forge-cli #870](https://github.com/Agenticstiger/forge-cli/pull/870))*

Create, update or trash one Databricks AI/BI [Genie](https://docs.databricks.com/aws/en/genie/) space over the tables of several data products, called an estate. People then ask one question that spans and joins the products. A single product's own space comes from [`fluid apply`](./apply.md) instead: see [Genie spaces](../providers/databricks.md#genie-spaces).

## Syntax

```bash
fluid genie apply CONTRACT [CONTRACT ...] --estate ID [--title TITLE] [--env ENV] [--dry-run]
fluid genie remove --estate ID [--dry-run]
```

| Option | Description |
| --- | --- |
| `CONTRACT` | Contract files, glob patterns or folders. A folder is searched at any depth for `*.fluid.yaml`, `*.fluid.yml` and `*.fluid.json` files, past no symlink and into no ignored or build-output folder (`.git`, `node_modules`, `.venv`, `target`). |
| `--estate ID` | The estate's id: 1 to 128 letters, digits, `.`, `_` or `-`, starting with a letter or a digit. The next run finds the space by it. Required. |
| `--title TITLE` | The space's title. Default: the estate id. |
| `--env ENV` | The overlay environment each contract is read with, as for `fluid apply --env`. |
| `--dry-run` | Read the workspace and print what would change. Nothing is written. |

The command signs in like [`fluid apply`](./apply.md): `DATABRICKS_HOST` and a token, an OAuth client or a profile, and `DATABRICKS_WAREHOUSE_ID`. It needs the `[databricks]` extra (`pip install 'data-product-forge[databricks]'`). The Databricks provider has no resource for a Genie space, so this command, like the masks, runs outside OpenTofu.

## What the space holds

- **The tables.** The Databricks tables of every contract given, each with what its contract says: the table's description, and for each column its description (with its business definition, allowed values, range and, for a column that is not sensitive, an example) and its synonyms.
- **Sample questions.** Each product's example questions (`semantics.labels.ai-example-questions`, separated by `|`).
- **One instruction.** A section per product and table (its semantics, metrics and `agentPolicy`), then how access works. Genie takes one instruction. Each metric is in the instruction, with its SQL when it is a simple metric; the space has no measure snippets, because a measure over several tables needs its columns qualified.
- **A join for every declared foreign key** between those tables. These are the keys `fluid apply` declares in Unity Catalog: a column tagged `foreign-key` whose `labels.references` is `<product id>.<column>`, where that column is the primary key of one of the estate's tables (see [The keys task](../providers/databricks.md#the-keys-task)). A join is many-to-one from the referencing table, or one-to-one when the foreign key is that table's own primary key. A reference to a product the estate does not hold, or to a column that is not the primary key of exactly one of that product's tables, is said and left out.

A space holds at most 50 tables.

## Apply the products first

Apply each product with `fluid apply` before the estate. Each run checks that every table exists before it writes, and names the product of each one that does not:

```console
$ fluid genie apply products --estate library --dry-run
Genie estate library: 2 contract(s), 2 table(s), 1 join(s)
  note: CAN_RUN goes only to the principals that read every table of the estate, since the space describes them all; not to analysts (1 of 2).
CLI command error
❌ genie_estate_failed  [ERR_GENIE_ESTATE_FAILED]
  kind: databricks-genie-failed
  error: 2 of the estate's tables do not exist, or this identity cannot read them: main.books.books, main.loans.loans.
  remediation: ['Apply library.books_v1, library.loans_v1 first (fluid apply <contract>), then re-run fluid genie apply.']
```

## Create, update and trash

For two products, `library.books_v1` (table `main.books.books`) and `library.loans_v1` (table `main.loans.loans`, whose `book_id` has `tags: [foreign-key]` and `labels.references: library.books_v1.book_id`):

```console
$ fluid genie apply products --estate library --title Library --dry-run
Genie estate library: 2 contract(s), 2 table(s), 1 join(s)
  note: CAN_RUN goes only to the principals that read every table of the estate, since the space describes them all; not to analysts (1 of 2).

  Databricks Genie space for the estate library (Genie API):
    would create 'Library': 2 table(s), 2 sample question(s), 1 join(s)
    would share it (CAN_RUN) with librarians
    dry-run: no Genie space was created, changed, moved, shared or trashed.

$ fluid genie apply products --estate library --title Library
Genie estate library: 2 contract(s), 2 table(s), 1 join(s)
  note: CAN_RUN goes only to the principals that read every table of the estate, since the space describes them all; not to analysts (1 of 2).

  Databricks Genie space for the estate library (Genie API):
    created 'Library': 2 table(s), 2 sample question(s), 1 join(s) (<space id>)
    note: Genie added 1 join(s) of its own as it made the space, from the tables' Unity Catalog foreign keys; they were taken out, and the space holds the 1 the contracts declare.
    shared: CAN_RUN for librarians

$ fluid genie apply products --estate library --title Library
...
  Databricks Genie space for the estate library (Genie API):
    'Library': no change (<space id>)
```

The second run changes nothing. The space is updated only when what the contracts ask differs from what it holds. It converges to exactly the contracts given: a contract left out of a run leaves the space, and a product added to the folder joins it.

`fluid genie remove --estate ID` trashes the space:

```console
$ fluid genie remove --estate library
  Databricks Genie space for the estate library (Genie API):
    trashed 'Library' (<space id>)

$ fluid genie remove --estate library
  Databricks Genie space for the estate library (Genie API):
    no Genie space in this identity's folder carries [fluid-genie-estate:library]: nothing to trash.
```

*These transcripts come from a run against a local stand-in for the Databricks API, on 0.43.1, with the space id replaced. `products/` held the two contracts above, applied first with `fluid apply`, and the stand-in's own console lines are left out. A run that changes the joins prints the `note:` about Genie's own joins again, with "as it updated the space". No live workspace was used for this page.*

## Who can ask

Genie runs each query as the person asking, under that person's own Unity Catalog grants, so column masks and row filters apply, and the space widens no access (this follows Databricks' documentation and forge-cli's source, and was not tried on a live workspace). The space is shared with `CAN_RUN` only with the principals that read every table of the estate (`SELECT` or `ALL_PRIVILEGES` on each), because its instructions and column descriptions describe every product. Each principal that reads only some of the tables is named in the `note:` line.

## How a run finds its space

There is no local record. The space's description ends with `[fluid-genie-estate:<id>]`, and a run adopts the space that carries it in the deploying identity's own folder only. So a fresh CI runner finds the same space, and a copy someone plants elsewhere is never filled, shared or trashed. Two spaces in that folder that carry one estate's marker stop the run.

## Refusals

An estate id that is not valid is refused before the workspace is contacted, with exit `1`:

```text
CLI command error
❌ genie_estate_refused  [ERR_GENIE_ESTATE_REFUSED]
  kind: databricks-genie-invalid
  error: --estate 'bad id' is not an estate id: 1 to 128 letters, digits, '.', '_' or '-', starting with a letter or a digit (the space's description ends with [fluid-genie-estate:<id>], which is how the next run finds it).
  remediation: ['Name the estate like a product id: --estate tower-management.']
```

A path that names no contract is `contract_file_not_found`, and a folder with no contract file is `genie_estate_no_contracts`. Without `DATABRICKS_WAREHOUSE_ID`, the run is refused with `databricks-warehouse-unset` and says to set it.

## See also

- [Genie spaces](../providers/databricks.md#genie-spaces): the space of one product, from `extensions.databricksGenie`.
- [The keys task](../providers/databricks.md#the-keys-task): the foreign keys a join comes from.
