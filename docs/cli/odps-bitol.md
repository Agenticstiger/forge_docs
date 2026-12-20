# `fluid odps-bitol`

Export FLUID contracts to and validate Bitol.io's ODPS (Open Data Product Standard) v1.0 format, used for marketplace integrations such as Entropy Data.

::: tip Use `fluid odps` for new workflows
Since v0.8.4, the unified [`fluid odps`](./odps.md) command dispatches between Bitol 1.0.0 and the Open Data Product Specification 4.1 via `--spec`, and adds an `import` subcommand. `fluid odps-bitol` remains for backward compatibility and more explicit Bitol-only workflows.
:::

## Syntax

```bash
fluid odps-bitol export CONTRACT [--output PATH] [--format FMT] [--no-custom] [--api-version VER]
fluid odps-bitol validate ODPS_FILE
fluid odps-bitol info
```

## Key options

### `odps-bitol export`

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to FLUID contract file. |
| `--output`, `-o` | Output file path. Default: the contract file's name without its last extension, plus `-odps` and the format. `contract.fluid.yaml` writes `contract.fluid-odps.yaml`. |
| `--format`, `-f` | Output format: `yaml` or `json`. Default `yaml`. |
| `--no-custom` | Exclude custom properties from the output. |
| `--api-version` | ODPS `apiVersion` to emit: `v1.0.0` or `v1.1.0`. Both are released Bitol standards. `v1.1.0` (RFC 0029, released 2026-09-08) adds the top-level `type` — `sourceAligned` / `aggregate` / `consumerAligned`, mapped 1:1 and bidirectionally to FLUID SDP / ADP / CDP (`metadata.productType`) — and forge-cli has emitted it on request since v0.13.1. `v1.0.0` stays the default: the emitted `apiVersion` is what every existing consumer parses, so the default moves with a schema bump rather than silently. The `ODPS_API_VERSION` env var sets the default. |

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The document `--output` names is written where it is named: a symbolic link at its name is replaced unless it leads to a file in the same folder or below, a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* The product document and the ODCS contracts of its output ports carry only what a published document may carry: a build keeps only allow-listed fields, and a key or string that names or holds a credential is left out. The export warns how many values it left out, never which. See [What an export carries](./odcs.md#what-an-export-carries). A description given as an object `{purpose, usage, limitations, ...}` is written as its `purpose` for each output port.

### `odps-bitol validate`

| Option | Description |
| --- | --- |
| `ODPS_FILE` | Path to an ODPS-Bitol data product file. |

### `odps-bitol info`

No options. Prints exporter information (version, spec URL, capabilities).

## Examples

```bash
fluid odps-bitol export contract.fluid.yaml
fluid odps-bitol export contract.fluid.yaml -o product.json -f json
fluid odps-bitol export contract.fluid.yaml --api-version v1.1.0
fluid odps-bitol validate product.yaml
fluid odps-bitol info
```

## Unified `fluid odps` (since v0.8.3)

The unified `fluid odps` command dispatches between Bitol 1.0.0 and the Open Data Product Specification 4.1 via `--spec`, and adds an `import` subcommand:

```bash
fluid odps export <contract> [--spec bitol-1.0.0|odps-4.1] [--out PATH] [--out-dir DIR]
fluid odps import <path>     [--spec bitol-1.0.0] [--allow-remote] [-o PATH]
fluid odps validate <file>   [--spec ...]
fluid odps info              [--spec ...]
```

`fluid odps import` accepts three entry shapes — single ODPS doc, directory bundle (ODPS + sibling ODCS files), or a lone ODCS file. Remote `contractId` references are off by default; opt in with `--allow-remote` (SSRF-guarded — see [network safety](/forge_docs/advanced/network-safety.html)).

::: tip `--spec` rename in v0.8.4
`--spec odpi-4.1` (the old token for the Open Data Product Specification 4.1, note the letter swap) is accepted with a WARNING and redirected to `--spec odps-4.1`. Update any scripts that use the old token.
:::

## Notes

- Despite the source file being named `odps_standard.py`, the command name registered in `fluid --help` is `odps-bitol`. This avoids confusion with the Open Data Product Specification 4.1.
- `fluid generate standard --format odps-bitol` is an alias of `--format odps`: both emit the same Bitol v1.0.0 document. Only the default output filename differs. It is not a stricter mode.
- For the unified dispatch (Bitol and the Open Data Product Specification 4.1), use [`fluid odps`](./odps.md).
- For the Open Data Contract Standard (ODCS), use [`fluid odcs`](./odcs.md).
- Validation keys on the document's own `apiVersion` (`v1.0.0` or `v1.1.0`; since v0.13.1), requires `kind: DataProduct`, and verifies output ports have a `name` field. Custom org `type` values round-trip verbatim.
- *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* This command keeps `v1.0.0` as its default. Stage 3 (`fluid generate artifacts` and `fluid ship`) is the exception: it writes `v1.1.0` unless `--odps-bitol-version v1.0.0` or an `ODPS_API_VERSION` pin says otherwise, and [`fluid validate-artifacts`](./validate-artifacts.md#versions) reads each document by its `apiVersion`. See [Standard versions](./generate-artifacts.md#standard-versions).
