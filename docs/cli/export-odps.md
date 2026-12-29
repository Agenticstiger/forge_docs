# `fluid export-opds` (deprecated alias)

::: warning Deprecated
`fluid export-opds` is the historical letter-swap name for the Open Data Product Specification v4.1 (ODPS v4.1) export. It still runs
in 0.18.1 and prints a deprecation warning. Prefer
[`fluid generate standard --format odps-v4.1`](./generate.md) in new scripts.

Note the earlier spelling `fluid export-odps` (ODPS, letters not swapped) is **not** a registered
command in 0.18.1 and exits 2. And `fluid generate standard --format odps` writes
**Bitol's** Open Data Product Standard v1.0.0, a different standard that shares the acronym.
:::

Export a FLUID contract to an Open Data Product Specification v4.1 (ODPS v4.1, Linux Foundation) JSON file in one shot.

## Syntax

```bash
fluid export-opds CONTRACT [--env ENV] [--out PATH]
```

The successor form:

```bash
fluid generate standard CONTRACT --format odps-v4.1 [--env ENV] [--out PATH]
```

`--out` / `-o` takes a **file** path, not a directory. There is no `--output` spelling.

## Key options

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to the FLUID contract (typically `contract.fluid.yaml`). |
| `--env` | Overlay environment to apply before exporting. |
| `--out` | Output file path for the generated JSON. Default `runtime/exports/product.odps-v4.1.json`. |

## Examples

```bash
fluid export-opds contract.fluid.yaml
fluid export-opds contract.fluid.yaml --out my-product.odps-v4.1.json
fluid export-opds contract.fluid.yaml --env prod --out prod-product.json
```

The same output from the successor command:

```bash
fluid generate standard contract.fluid.yaml --format odps-v4.1 --out my-product.odps-v4.1.json
```

## Notes

- *(since 0.56.0, [forge-cli #1553](https://github.com/Agenticstiger/forge-cli/pull/1553))* The export states only what the contract says. Service levels and quality targets are written for each output, no update frequency is derived from a schedule, and `created` and `updated` are not filled with the day of the export. The command names on stderr what it left out. A document written again from the same contract can lose or change values.
- *(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The file `--out` names is written where it is named: a symbolic link at its name is replaced unless it leads to a file in the same folder or below, and a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).
- *(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* The header states the contract's own values (`productVersion`, `categories`, the schema URL), the freshness objective is the declared one, and the build blocks in `x-fluid` keep only allow-listed fields. See [What the ODPS v4.1 export carries](./odps.md#what-the-odps-v4-1-export-carries).
- *(since 0.50.1, [forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297))* The document follows the specification's schema, as it does for `fluid generate standard --format odps-v4.1`. This command does not exit 1 for a document that does not conform; `fluid generate standard` does. See [Does the document conform?](./generate.md#does-the-document-conform).
- This is a thin convenience wrapper that always writes to a file. For interactive workflows, validation, spec selection, or stdout output use [`fluid odps`](./odps.md) instead.
- Internally invokes the ODPS exporter's `render()` and writes the first artifact from the returned envelope.
- The output directory is created automatically.
- See also [`fluid odps-bitol`](./odps-bitol.md) for explicit Bitol Open Data Product Standard v1.0.0 export and [`fluid odcs`](./odcs.md) for the Open Data Contract Standard.
