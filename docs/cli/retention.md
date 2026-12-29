# `fluid retention`

Sweep state-root directories of run records, logs, lineage events and DLQ entries that are older than the retention each product declares.

::: warning Through 0.50.1 the sweeper does not read your contract
Through 0.50.1, `fluid retention sweep` reads no contract and no per-product setting. It applies the same four horizons to every product under the state root: run state 30 days, run logs 90 days, lineage 365 days, DLQ 180 days. A top-level `retention:` block in a contract, such as `runState: P365D`, does not change what the sweep deletes, so a product that declares a longer horizon still loses its run records after 30 days. On those versions, do not run `fluid retention sweep` against a state root that must keep records longer than the defaults.
:::

::: tip Where this fits
`fluid retention` ships with the source-aligned acquisition stack in `0.8.3` (schema `0.7.3`). Earlier releases don't include it.
:::

## Syntax

```bash
fluid retention sweep [CONTRACT ...] [--state-root PATH] [--json]
```

## Example

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* A state root holds a run record about 100 days old for each of two products. `gold.orders_v1` declares `retention.runState: P365D` in `contract.fluid.yaml`. `gold.garden_v1` declares nothing. The bare command, run where the contract is, reads that contract:

```bash
fluid retention sweep --json
```

```json
{
  "by_category": {
    "dlq": 0,
    "lineage": 0,
    "run_logs": 0,
    "run_state": 1
  },
  "bytes_freed": 3,
  "deleted_paths": [
    "/work/.fluid/runs/gold.garden_v1/build/runs/old.json"
  ],
  "policies": {
    "gold.orders_v1": {
      "dlq": "P180D",
      "lineage": "P365D",
      "runLogs": "P90D",
      "runState": "P365D"
    }
  },
  "policy_sources": {
    "gold.orders_v1": "/work/contract.fluid.yaml"
  },
  "problems": {},
  "swept_at_defaults": [
    "gold.garden_v1"
  ]
}
```

The orders record is kept: its contract asks for 365 days. The garden record is deleted at the default 30 days, and `swept_at_defaults` names that product. Through 0.50.1 the same command deleted both records.

A declaration the sweep cannot read leaves its product alone and fails the command. Here the contract writes `runState: 30 days`, which is not an ISO 8601 duration. Without `--json` the report is printed as text, then one line says what was not swept:

```text
deleted_paths:
  - /work/.fluid/runs/gold.garden_v1/build/runs/old.json
bytes_freed: 3
by_category:
  run_state: 1
  run_logs: 0
  lineage: 0
  dlq: 0
policies: {}
policy_sources: {}
problems:
  gold.orders_v1: /work/contract.fluid.yaml retention runState is not an ISO-8601 duration
swept_at_defaults:
  - gold.garden_v1
Not swept: 1 item(s) (see 'problems'): a retention policy that cannot be read, or a state folder that is a link. Fix the file, run `fluid policy-apply` again, or pass --state-root (then name the contracts to read as arguments).
```

The command exits `1`. The orders record is still on disk. The garden record, which declares nothing, was swept at the defaults.

## Subcommands

### `fluid retention sweep`

Walk the state root and delete files older than each product's retention. Emits a structured summary at the end.

| Option | Description |
|---|---|
| `CONTRACT` | *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* Contracts whose `retention` block sets the retention of their product. Zero or more. With none, the command reads `./contract.fluid.yaml` when there is one, unless you pass `--state-root`: it then reads no contract, and only the ones you name count. |
| `--state-root <path>` | State directory to sweep. Default `./.fluid`. *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* Naming it follows a link inside it, as before, and the contract in the working folder is not read. Without it, the sweep stays inside `./.fluid`: see [A bare command stays inside its state folder](#a-bare-command-stays-inside-its-state-folder). |
| `--json` | Emit a JSON summary instead of the human-readable one. |

## Where retention is declared

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* Each product is kept to the retention it declares. A declaration is one of two things:

- The `retention` block of the product's contract: a `CONTRACT` argument, or `./contract.fluid.yaml` when you name none and no `--state-root` (with `--state-root`, the contract in the working folder is not read). A `contract.fluid.yaml` that is a link stops the sweep unless you pass it as an argument.
- The policy file `<state-root>/policies/<product>/retention.json`, a JSON object with the same four keys.

The rules:

- **A period the block leaves out keeps its default.** The defaults are `runState: P30D`, `runLogs: P90D`, `lineage: P365D` and `dlq: P180D`. A contract with no `retention` block is swept at the defaults, and `policy_sources` says `(declares no retention)` after its path.
- **A product with no declaration is swept at the defaults.** `swept_at_defaults` lists the products that have files under `runs/`, `logs/` or `lineage/` and no declaration.
- **A contract and a policy file must agree.** When both exist for a product, they must give the same four periods.

Nothing falls back to the defaults for a declaration the sweep cannot read, because a deletion cannot be taken back. These cases leave that product unswept, record it under `problems`, and make the command exit `1`:

- a policy file that is not valid JSON, or a policy file or contract block that has an unknown key or a period that is not an ISO 8601 duration, is out of range or is zero;
- a contract and a policy file that disagree: the message names both and says `Run fluid policy-apply again, or remove the file`;
- two contracts for one product;
- a policy file that is not a regular file, is too big, or sits in a folder the sweep may not open;
- a product folder whose name matches a declared product only up to case.

Five cases stop the whole sweep, so nothing is deleted and the command exits `1`:

- a contract that cannot be read (one named on the command line, or the working folder's `contract.fluid.yaml`, for example a file that is not valid YAML);
- a contract with no product id: `problems` says `<file> has no product id`, with the file's path in place of `<file>`;
- a `contract.fluid.yaml` in the working folder that is a link and that you did not pass as an argument;
- a `policies/` folder that cannot be listed;
- *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* for a bare command, a `.fluid` folder or a `policies/` folder that is a link: see [A bare command stays inside its state folder](#a-bare-command-stays-inside-its-state-folder).

For a contract that cannot be read, `problems` is keyed by the contract's path, for example `bad.yaml cannot be read (RuntimeError)`.

The bindings file that `fluid policy compile` writes and `fluid policy-apply` reads holds no contract, so that route never writes the policy file. Pass the contract to the sweep instead of relying on the file.

Through 0.50.1, nothing in the CLI reads `.fluid/policies/<id>/retention.json`.

## A bare command stays inside its state folder

*(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* Without `--state-root`, the state root is the `.fluid` folder of the working folder. A checkout controls that folder, and the files that set the periods sit in the same checkout: the contract and the policy files under `.fluid/policies`. So the sweep stays inside it:

- A `.fluid` folder that is a link is not swept. A `runs`, `logs`, `lineage` or `dlq` folder under it that is a link is not followed, whether it leads out of the state root or into another folder of it, and that folder is not swept. A `policies` folder that is a link is not read, so the declarations are unknown and nothing is swept.
- Each of these is listed under `problems`, keyed by the folder and a `/` (`.fluid/`, `runs/`, `policies/`). The message says to pass `--state-root`, and the command exits `1`.
- Every deletion is held to a file whose folder resolves inside the state root.

A state folder that is a link is often your own arrangement, such as run state kept on another volume. Naming the root says so: `--state-root` follows such a link as before. The contract in the working folder is then not read, so pass the contracts to read as arguments.

Here `.fluid/runs` is a link to a folder outside `.fluid`. The bare command sweeps what is under `.fluid` and leaves that folder alone:

```bash
fluid retention sweep --json
```

```json
{
  "by_category": {
    "dlq": 0,
    "lineage": 0,
    "run_logs": 1,
    "run_state": 0
  },
  "bytes_freed": 0,
  "deleted_paths": [
    "/work/.fluid/logs/gold.garden_v1/old.log"
  ],
  "policies": {},
  "policy_sources": {},
  "problems": {
    "runs/": "runs is a link to /work/other/runs: not swept, because a bare command does not follow a link in its own state folder. Pass --state-root /work/.fluid to sweep it as it is; the contract in the working folder is then not read, so name it as an argument"
  },
  "swept_at_defaults": [
    "gold.garden_v1"
  ]
}
```

The command exits `1`. To sweep what the link leads to, name the root and the contract:

```bash
fluid retention sweep --state-root .fluid contract.fluid.yaml
```

Through 0.50.1 the command followed a link in the state folder wherever it led.

## What gets swept

The sweep deletes, by file modification time, every file older than the product's horizon in four directories of the state root:

| Directory | Category in the summary | Default horizon | Key in `retention` |
|---|---|---|---|
| `<state-root>/runs/` | `run_state` | 30 days | `runState` |
| `<state-root>/logs/` | `run_logs` | 90 days | `runLogs` |
| `<state-root>/lineage/` | `lineage` | 365 days | `lineage` |
| `<state-root>/dlq/` | `dlq` | 180 days | `dlq` |

Through 0.50.1 the four horizons were fixed for every product.

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* These details apply:

- **Per product.** Under `runs/`, `logs/` and `lineage/`, each product has its own folder and is swept at its own horizon. A product folder that is a link is not entered. A file that lies directly in the category folder belongs to no product and is held to the default.
- **Dead letters are kept by the product of their run.** A folder `dlq/<run-id>` takes the `dlq` period of the product whose run record it has, found at `runs/<product>/<build>/runs/<run-id>.json`. Run records are swept sooner than dead letters by default, so a folder can outlive its record. A folder with no run record uses the longest `dlq` period any declaration names. It is kept while any declaration cannot be read.
- **Cursor and watermark files under `runs/`** are swept at `runState`, like run records.
- A tree or file the sweep cannot stat or list is kept, and the rest is still swept.

Nothing else in the state root is touched. The contract's own `retention:` block is described under [Top-level retention](../advanced/source-aligned-acquisition.md#top-level-retention), and the [source-aligned walkthrough](../walkthrough/source-aligned-postgres-duckdb.md#retention-in-0-18-1) shows the sweep run against a real state root. A directory that does not exist is skipped. A file the sweep cannot delete is logged as a warning and skipped.

## Output shape

`fluid retention sweep --json` returns the `RetentionSummary` shape. The keys are `snake_case` and sorted alphabetically.

- `deleted_paths`: every file the sweep removed, as an absolute path.
- `bytes_freed`: total bytes reclaimed across all categories.
- `by_category`: per-category count of deleted files.
- `policies`: *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* for each product with a readable declaration, the four periods it was swept at, as ISO 8601 text. A product with no declaration at all is not listed. The object is empty when the sweep was stopped.
- `policy_sources`: *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* for each product in `policies`, where it was declared: the path of its contract, or `policies/<product>/retention.json`.
- `problems`: *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* a product (or the contract or folder that could not be read) mapped to why. Nothing of these products was swept. *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* For a bare command, a state folder that is a link is listed by its name and a `/`: `.fluid/`, `runs/`, `logs/`, `lineage/`, `dlq/` or `policies/`.
- `swept_at_defaults`: *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* the products that have files and no declaration. They were swept at the defaults.

Each deletion is also logged as `retention.delete path=<path>`.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | The sweep ran to the end, with or without deletions. |
| `1` | *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* `problems` is not empty: a declaration could not be read, so that product (or, for an unreadable contract, every product) was not swept. *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* A bare command also exits `1` when it did not follow a state folder that is a link. |

Through 0.50.1 the command returned `0` whenever it completed. A CI step cannot use the exit code to learn whether anything was deleted: read `by_category` from the JSON.

## The `retention:` block and the data-retention fields

Three things carry the word retention:

- **Top-level `retention:`** (schema 0.7.3): `runState`, `runLogs`, `lineage` and `dlq`, each an ISO-8601 duration. The values must be ISO-8601 (`P90D`, not `90d`) to pass `fluid validate`. *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* `fluid retention sweep` reads this block, as [described above](#where-retention-is-declared). Through 0.50.1 it did not consult it.
- **`exposes[].lifecycle.retention`**: how long the data itself is kept. It is a declaration unless the expose also sets `lifecycle.expire: true` (contract schema 0.7.6 or later, selected with `fluidVersion: "0.7.6"`), which turns it into deletion of data in the bucket or table (on Snowflake since 0.56.0, see [Row expiry](../providers/snowflake.md#row-expiry)). The sweeper does not read it, and it is unrelated to the state-root sweep.
- **`exposes[].lifecycle.state` and `deprecationPolicy`**: the lifecycle state of a product (`preview`, `active`, `deprecated`, `retired`) and how it is retired. The sweeper does not read these either.

## Scheduling the sweeper

`fluid retention sweep` is a one-shot command. Schedule it with your own cron, CI scheduler or Kubernetes `CronJob`, running in the directory that holds the `.fluid/` state root or with `--state-root`. *(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* Run it where the contract is, or pass the contract, so the sweep reads the declaration. Check its exit code: `1` means a product or a state folder was not swept. *(since 0.50.2, [forge-cli #1328](https://github.com/Agenticstiger/forge-cli/pull/1328))* In a checkout whose `.fluid` folder, or a folder under it, is a link, name the root and the contracts: `fluid retention sweep --state-root .fluid contract.fluid.yaml`.

## See also

- [Source-Aligned Acquisition → Top-level retention](/forge_docs/advanced/source-aligned-acquisition.html#top-level-retention): the `retention:` block
- [`fluid runs`](/forge_docs/cli/runs.html): what the run records look like before they get swept
- [Typed CLI Errors](/forge_docs/advanced/typed-cli-errors.html): `LockHeldError`, `StaleReplayError`
