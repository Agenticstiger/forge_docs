# `fluid exporters`

List the spec-export formats — the open standards a FLUID contract can be serialized to.

::: tip Where this fits
`fluid exporters` ships in `0.10.0`. Exporters serialize a contract to a SPEC — they are not cloud providers (see [`fluid providers`](./providers.md) for deployment targets).
:::

## Syntax

```bash
fluid exporters [--json]
```

There are no subcommands — bare invocation lists the formats.

## Key options

| Option | Description |
| --- | --- |
| `--json` | Emit machine-readable JSON. |

## Examples

```bash
fluid exporters
fluid exporters --json
```

## Output (human)

*(since 0.50.1, [forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297))*

```text
📤 FLUID spec exporters (contract → standard):

  odcs         Bitol Open Data Contract Standard v3.1.0 (default) or v3.2.0
               https://github.com/bitol-io/open-data-contract-standard
               fluid generate standard --format odcs

  odps         Bitol Open Data Product Standard v1.0.0
               https://github.com/bitol-io/open-data-product-standard
               fluid generate standard --format odps | odps-bitol

  odps-v4.1    Open Data Product Specification v4.1 (Linux Foundation)
               https://github.com/Open-Data-Product-Initiative/v4.1
               fluid generate standard --format odps-v4.1
               deprecated alias(es): opds — prefer --format odps-v4.1

Exporters serialize a contract to a SPEC — they are not cloud providers (see
`fluid providers` for deployment targets).
```

## Output (JSON)

```json
[
  {
    "name": "odcs",
    "spec": "Bitol Open Data Contract Standard v3.1.0 (default) or v3.2.0",
    "url": "https://github.com/bitol-io/open-data-contract-standard",
    "formats": [
      "odcs"
    ],
    "deprecatedFormats": []
  },
  {
    "name": "odps",
    "spec": "Bitol Open Data Product Standard v1.0.0",
    "url": "https://github.com/bitol-io/open-data-product-standard",
    "formats": [
      "odps",
      "odps-bitol"
    ],
    "deprecatedFormats": []
  },
  {
    "name": "odps-v4.1",
    "spec": "Open Data Product Specification v4.1 (Linux Foundation)",
    "url": "https://github.com/Open-Data-Product-Initiative/v4.1",
    "formats": [
      "odps-v4.1"
    ],
    "deprecatedFormats": [
      "opds"
    ]
  }
]
```

## Formats at a glance

| Format | Standard | Governed by | Invocation |
| --- | --- | --- | --- |
| `odcs` | Bitol Open Data Contract Standard v3.1.0 (default) or v3.2.0 | [Bitol.io](https://bitol.io) | `fluid generate standard --format odcs` |
| `odps` | Bitol Open Data Product Standard v1.0.0 (v1.1.0 on request) | [Bitol.io](https://bitol.io) | `fluid generate standard --format odps` (alias `odps-bitol`) |
| `odps-v4.1` | Open Data Product Specification v4.1 | Linux Foundation | `fluid generate standard --format odps-v4.1` (deprecated alias `opds`) |

## Notes

- *(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* Every exporter keeps only what a published document may hold of a contract's builds and bindings, and the ODCS exporter writes a value into the ODCS field that exists for it. See [What an export carries](./odcs.md#what-an-export-carries) and [What the ODPS v4.1 export carries](./odps.md#what-the-odps-v4-1-export-carries).
- **Exporters are not providers.** Spec-export formats serialize a contract to an open standard; they do not deploy infrastructure. That is why they have their own command — list deployment targets with [`fluid providers`](./providers.md) instead.
- **The per-format export commands are unchanged and fully supported.** See [`fluid odps`](./odps.md), [`fluid odps-bitol`](./odps-bitol.md), [`fluid odcs`](./odcs.md), [`fluid export-odps`](./export-odps.md), and [`fluid generate standard`](./generate.md#fluid-generate-standard) `--format odps|odcs|odps-v4.1`.
- **Bitol ODPS v1.1.0 is available on request since `0.13.1`.** The listing shows the v1.0.0 default; `fluid odps-bitol export --api-version v1.1.0` emits the v1.1.0 shape instead, which adds the RFC 0029 top-level `type` (`sourceAligned` / `aggregate` / `consumerAligned`, mapped from `metadata.productType`). Bitol released v1.1.0 on 2026-09-08. v1.0.0 stays the default because the emitted `apiVersion` is what every existing consumer parses, so the default moves with a schema bump rather than silently.
- **Stage 3 writes the newest version of each standard.** *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The versions above are the defaults of `fluid generate standard` and the per-format commands. `fluid generate artifacts` and `fluid ship` write ODCS 3.2.0, Bitol ODPS `v1.1.0` and ODPS 4.2 unless `--odcs-version`, `--odps-bitol-version` or `--odps-lf-version` says another. See [Standard versions](./generate-artifacts.md#standard-versions).
- **`odps-bitol` is an alias, not a stricter mode.** `fluid generate standard --format odps` and `--format odps-bitol` wrote byte-identical files in 0.18.1; only the default output filename differs.
- **Naming realigned in `0.11.0`.** `--format odps` now emits the Bitol standard (explicit alias `odps-bitol`); the Open Data Product Specification v4.1 moved to `--format odps-v4.1`, with `opds` kept as a deprecated letter-swap alias.
- **Reclassified in `0.10.0`.** `odps` and `odcs` were reclassified from providers to exporters; [`fluid providers`](./providers.md) no longer lists them.
