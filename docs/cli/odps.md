# `fluid odps`

Unified command for the two standards that share the initials ODPS. Dispatches between:

- **Bitol's Open Data Product Standard v1.0.0**: used for Entropy Data / Data Mesh Manager marketplace integrations (`--spec bitol-1.0.0`, which is also the default when `--spec` is omitted).
- **The Open Data Product Specification v4.1 (Linux Foundation)**: `--spec odps-4.1`. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The exporter also writes 4.2, which [`fluid generate artifacts`](./generate-artifacts.md#standard-versions) and [`fluid ship`](./ship.md#standard-versions) now write by default: see [The ODPS 4.2 export](#the-odps-4-2-export).

## Syntax

```bash
fluid odps export CONTRACT  [--spec SPEC] [--out PATH] [--out-dir DIR] [-f FORMAT] [--env ENV] [--no-validate-strict] [--compact]
fluid odps import PATH       [--spec SPEC] [--allow-remote] [--lenient] [-f FORMAT] [-o OUTPUT]
fluid odps validate FILE     [--spec SPEC] [--no-full-schema]
fluid odps info              [--spec SPEC] [--json]
```

## Key options

### `odps export`

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to FLUID contract file (YAML/JSON). |
| `--spec` | `bitol-1.0.0` (the default) or `odps-4.1` (the Open Data Product Specification v4.1). `odpi-4.1` is still accepted as a deprecated alias that warns. Note: `fluid generate standard` spells the same spec `--format odps-v4.1`. |
| `--out` | Output file path, or `-` for stdout. Default stdout. With `bitol-1.0.0`, `--out FILE` writes the product document only; the sibling ODCS contracts are written only with `--out-dir`. |
| `--out-dir` | `bitol-1.0.0` only. Write the product document plus one ODCS contract per output port into this directory. Mutually exclusive with `--out`. |
| `--format`, `-f` | `yaml` (default) or `json`. Sets the format of files written with `--out` or `--out-dir`. Stdout always uses JSON. |
| `--env` | Environment name for overlay application. |
| `--validate-strict` / `--no-validate-strict` | `bitol-1.0.0` only. Validate the emitted documents against the vendored schemas. Default on; `--no-validate-strict` downgrades failures to warnings. |
| `--pretty` / `--compact` | `odps-4.1` only. Pretty-print or compact JSON. Default pretty. |

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* What `--out` and `--out-dir` write is written where it is named: a symbolic link at a file's name is replaced unless it leads to a file in the same folder or below, a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).

The documents carry what a published document may carry: see [What the ODPS v4.1 export carries](#what-the-odps-v4-1-export-carries).

### `odps import`

Accepts three entry shapes: a single ODPS doc, a directory bundle (ODPS product + sibling ODCS files), or a lone ODCS file.

| Option | Description |
| --- | --- |
| `PATH` | Path to an ODPS doc, directory bundle, or ODCS file. |
| `--spec` | `bitol-1.0.0`. `odps-4.1` is export-only. |
| `--allow-remote` | Resolve `contractId` references via HTTP (SSRF-guarded — off by default). |
| `--lenient` | Downgrade an output port whose `contractId` cannot be resolved to a warning. Input ports are always lenient. Without it, an unresolved output-port `contractId` fails the import with exit 1. |
| `-f`, `--format` | `yaml` (default) or `json`. Format of the FLUID contract written. |
| `-o`, `--out` | Write the resulting FLUID contract to this path. Default stdout. |

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The contract `--out` names is written where it is named: a symbolic link at a file's name is replaced unless it leads to a file in the same folder or below, a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).

### `odps validate`

| Option | Description |
| --- | --- |
| `FILE` | Path to an ODPS JSON/YAML file. |
| `--spec` | Spec to validate against. Default `bitol-1.0.0`. `odps-4.1` reads a Linux Foundation document of either version, 4.1 or 4.2. |
| `--full-schema` / `--no-full-schema` | `odps-4.1` only. Full JSON schema validation (requires `jsonschema`) or basic checks. Default full. |

*(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* A Linux Foundation document is checked against the schema of the version it declares in `version` (4.1 or 4.2), and the report names that version. A document that declares none, or a version no schema is vendored for, is checked as 4.1. A Bitol document is read by its `apiVersion` (`v1.0.0` or `v1.1.0`), which the report also names:

```bash
fluid odps validate dist/artifacts/opds/gold.library.loans_v1.opds.json --spec odps-4.1
fluid odps validate dist/artifacts/odps-bitol/gold.library.loans_v1.odps.yaml
```

```text
✓ ODPS v4.2 file is valid: dist/artifacts/opds/gold.library.loans_v1.opds.json
  Schema: https://opendataproducts.org/v4.2/schema/odps.json
✓ Bitol ODPS v1.1.0 file is valid: dist/artifacts/odps-bitol/gold.library.loans_v1.odps.yaml
  Spec: https://github.com/bitol-io/open-data-product-standard
```

A document that fails prints `✗ ODPS v4.2 validation failed (<kind of check>)`, one line for each error, and exits 1. Through 0.52.x every Linux Foundation document was checked as 4.1.

### `odps info`

| Option | Description |
| --- | --- |
| `--spec` | Show info for one spec only. |
| `--json` | Machine-readable JSON output. |

## Examples

```bash
# Bitol's Open Data Product Standard v1.0.0 (the default)
fluid odps export contract.yaml
fluid odps export contract.yaml --out product.odps.yaml
fluid odps export contract.yaml --out-dir ./dist/odps-bundle/

# The Open Data Product Specification v4.1
fluid odps export contract.yaml --spec odps-4.1 --out product.odps.json

# Import a Bitol ODPS bundle (product + sibling ODCS files) back to FLUID
fluid odps import ./dist/odps-bundle/ -o recovered.fluid.yaml
# Import a product document on its own: output ports it cannot resolve become warnings
fluid odps import product.odps.yaml -o recovered.fluid.yaml --lenient

# Validate an existing ODPS file
fluid odps validate product.odps.yaml
fluid odps validate product.odps.json --spec odps-4.1

# List available specs
fluid odps info
fluid odps info --spec bitol-1.0.0 --json
```

## What the ODPS v4.1 export carries

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* `--spec odps-4.1` (and `fluid generate standard --format odps-v4.1`, and the `opds` file of `fluid generate artifacts`) states the contract's own values in its header and its SLA, and reduces what it carries of FLUID's blocks to what a published document may hold.

**Header.** These are measured on 0.52.0 for a contract with `version: 1.2.0` and `domain: Lending`:

```json
{
  "schema": "https://opendataproducts.org/v4.1/schema/odps.json",
  "version": "4.1",
  "product": {
    "details": {
      "en": {
        "name": "Library loans",
        "productID": "gold.library_loans_v1",
        "productVersion": "1.2.0",
        "categories": ["Lending"],
        "...": "..."
      }
    }
  }
}
```

- `productVersion` is the contract's version, or the one version all its exposes state (`1.0.0`, not the `1` an id suffix gives). It is left out when neither names one.
- `categories` is the contract's domain.
- `schema` is the URL the specification publishes its schema at, `https://opendataproducts.org/v4.1/schema/odps.json`. Through 0.51.x it was a moving branch of the specification's repository. `fluid odps info --spec odps-4.1` lists the same URL.
- The `_legacy` block is gone, and with it the crash it caused on contracts whose columns are names: four shipped 0.7.1 examples export now. A reader that used `product._legacy` reads `product.details` instead, and the columns of each output port are in the ODCS contract written beside it.
- `dataHolder` is written only for an owner that names its organisation (`organization`, or `org`). The owner team is not the legal entity that holds the data, so it is kept in `x-fluid.owner`, and `consumes` is kept in `x-fluid.consumes`.
- A description that is an object `{purpose, usage, limitations, ...}` is written as its `purpose`, for the product and for the output ports.

**One freshness objective, the declared one.** `SLA.freshness.maxAgeHours` and the `updateFrequency` dimension come from the expose's `qos.freshnessSLO`, an ISO 8601 duration: `PT26H` is 26 hours. Only when none is declared do they come from the longest wait between two runs of the schedule of the build that writes the port, read from `execution.trigger` (`schedule`, or `cron`), and only for a schedule that states one wait: one that runs every day, or on some days of every week. A schedule restricted to days of the month or to months waits 28 to 31 days and states none. No `measurementWindow` is written, and `SLA.availability.measurementWindow` is no longer written either. An objective the export cannot read is kept as written, not replaced by a guess, and only a value written as an ISO 8601 duration is labelled as one. A `metadata.sla` that replaces the freshness block is the objective the `updateFrequency` dimension states.

For `qos.freshnessSLO: PT26H` the export writes:

```json
"SLA": {
  "availability": { "target": "99.5%" },
  "freshness": { "slo": "PT26H", "format": "ISO8601", "schedule": "0 6 * * *", "maxAgeHours": 26 },
  "declarative": { "default": { "dimensions": [
    { "dimension": "uptime", "objective": "99.5", "unit": "percent" },
    { "dimension": "updateFrequency", "objective": 26, "unit": "hours" }
  ] } }
}
```

With no `freshnessSLO` and the build's schedule `0 6 * * *`, the same contract states `"maxAgeHours": 24`, and `updateFrequency` is 24 hours.

**What `x-fluid` carries.** The FLUID blocks in `x-fluid` are reduced as the ODCS export reduces `fluidExtras`: a build keeps only its allow-listed fields (its connection, SQL, credentials and runtime settings stay in the bundle), and any other block loses a key or a string that names or holds a credential. The export warns how many values it left out, never which. [What an export carries](./odcs.md#what-an-export-carries) has the rules and the known limits. The data access URL of the document and the Bitol ODPS output ports of `--spec bitol-1.0.0` write none of those values. *(since 0.53.0, [forge-cli #1412](https://github.com/Agenticstiger/forge-cli/pull/1412), [forge-cli #1419](https://github.com/Agenticstiger/forge-cli/pull/1419))* The `connection` id of an alert route stays in `x-fluid`, and a key that only describes a secret (`auth_type`, `pass_rate`) stays with a plain value: see [What an export carries](./odcs.md#what-an-export-carries).

## The ODPS 4.2 export

*(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* The exporter writes 4.1 or 4.2. `fluid generate artifacts` and `fluid ship` write 4.2 unless told otherwise (`--odps-lf-version 4.1`, or an `ODPS_VERSION` pin: see [Standard versions](./generate-artifacts.md#standard-versions)). `--spec odps-4.1` and `fluid generate standard --format odps-v4.1` keep writing 4.1. The document is checked against the schema the specification publishes at `https://opendataproducts.org/v4.2/schema/odps.json`, which forge vendors byte for byte and pins by hash, and its `schema` is that URL. The header, the freshness objective and the reduction of the FLUID blocks above hold at both versions.

A 4.2 document names its data access interfaces and its data contracts in profiles:

- **Profiles.** `product.dataAccess` and `product.contract` are objects keyed by profile. The first expose that has a profile is `default`, which 4.2 requires. Each later one is keyed by its expose id, made unique with `-2`, `-3` and so on when two collide.
- **`outputPortType`.** Every data access item states `file`, `SQL` or `API`, read from the binding's location. An expose whose location says none of the three has no profile in a 4.2 document, because 4.2 requires the type and the contract does not state one. The ODCS contract of that expose is still written.
- **`contract.$ref`.** Each data access item points at its data contract with `{"$ref": "#/product/contract/<profile>"}`. The contract entry of that profile holds `id` (the id the ODCS export gives the expose), `type: ODCS` and `contractVersion`, the ODCS version written (`--odcs-version`, default 3.2.0). A document whose `default` profile has no contract id writes no `contract` block at all, and no `$ref`.
- **`format`.** It also reads `JSONL` and `Parquet`. At 4.1 a Parquet file has no `format`, because the 4.1 list has no value for it.
- **`compression`.** `none`, `gzip` or `zstd`, written when the binding states one (`binding.compression`, or `compression` under `binding.properties`).

For a contract with two exposes bound to Parquet files, measured on 0.53.0 (trimmed):

```json
{
  "schema": "https://opendataproducts.org/v4.2/schema/odps.json",
  "version": "4.2",
  "product": {
    "dataAccess": {
      "default": {
        "name": { "en": "loans" },
        "outputPortType": "file",
        "format": "Parquet",
        "contract": { "$ref": "#/product/contract/default" }
      },
      "branches": {
        "name": { "en": "branches" },
        "outputPortType": "file",
        "format": "Parquet",
        "contract": { "$ref": "#/product/contract/branches" }
      }
    },
    "contract": {
      "default": {
        "id": "gold.library.loans_v1.loans",
        "type": "ODCS",
        "contractVersion": "3.2.0"
      },
      "branches": {
        "id": "gold.library.loans_v1.branches",
        "type": "ODCS",
        "contractVersion": "3.2.0"
      }
    }
  }
}
```

[`fluid validate-artifacts`](./validate-artifacts.md) and `fluid odps validate --spec odps-4.1` read a document by the `version` it declares. A consumer that validates 4.1 only keeps working with `--odps-lf-version 4.1`.

## Round trip: export a bundle, import it back

Export to a directory, so the product document and the ODCS contracts its output ports point at land together:

```bash
fluid odps export contract.fluid.yaml --out-dir dist/odps
```

```text
✓ Exported Bitol ODPS v1.0.0: 1 product + 2 ODCS contract(s) → dist/odps
```

```text
dist/odps/
├── gold.customer.analytics_360_v1.odps.yaml
├── gold.customer.analytics_360_v1.customer_360_master.odcs.yaml
└── gold.customer.analytics_360_v1.high_value_customers.odcs.yaml
```

Import the directory:

```bash
fluid odps import dist/odps -o recovered.fluid.yaml
```

```text
✓ Imported dist/odps → recovered.fluid.yaml
```

Importing the product file alone fails, because `--out FILE` wrote no ODCS files beside it for its output ports:

```bash
fluid odps export contract.fluid.yaml --out p.odps.yaml
fluid odps import p.odps.yaml -o r.fluid.yaml
```

```text
❌ Error importing: Could not resolve contractId
'gold.customer.analytics_360_v1.customer_360_master'. Tried:
  gold.customer.analytics_360_v1.customer_360_master.odcs.yaml
  ...
```

The command exits 1. Add `--lenient` to import the document anyway, with each unresolved output port reported as a warning. The recovered contract then has no schema for those ports.

## How a port's `contractId` is resolved

`odps import` replaces each port's `contractId` with the ODCS contract it names. It looks, in order:

1. In a directory bundle, at the directory's ODCS contracts, matched by the `id` each one declares.
2. Beside the product document and in its `contracts/` subdirectory, at `<name>.odcs.yaml`, `<name>.odcs.yml`, `<name>.odcs.json` and `<name>.yaml`, where `<name>` is the whole `contractId`, then its part after the last dot. For `commerce.orders` that is `commerce.orders.odcs.yaml` first and `orders.odcs.yaml` later.
3. Over HTTP, only when the `contractId` is itself a URL and you pass `--allow-remote`.

*(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* A file found in step 2 is used only when it declares the `contractId` as its `id`. An `orders.odcs.yaml` that declares `billing.orders` is skipped for `commerce.orders` with a warning naming both ids, and the search goes on. A bundle that relied on a file named after the port but declaring another id now fails a strict import, or skips the port under `--lenient` (an input port is always skipped). Make the port's `contractId` and the ODCS `id` agree.

*(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* A `contractId` that cannot name a contract is an unresolved one, like a `contractId` no file matches: `--lenient` and input ports skip it with a warning, and a strict import fails with exit 1. That covers a NUL byte, a value that is not a string (`false` and `0` included), a segment longer than a file name may be, and an unparsable URL such as `http://[::1`. A missing or empty `contractId` leaves the port without a contract and no warning, as before.

### Files a directory bundle cannot read

*(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* Every `.yaml`, `.yml` and `.json` file in the directory is read to find the product document, upper-case suffixes such as `PRODUCT.ODPS.YAML` included. A file that does not parse, or that the [YAML limits](./validate.md#yaml-limits) refuse, is skipped with a warning naming it. When no readable ODPS document is left, the import fails rather than importing the ODCS contracts on their own, because the skipped file may be the product:

```text
❌ Error importing: import_directory: found no readable ODPS doc in
dist/odps, and could not read 1 file(s) that may be it:
['dist/odps/product.odps.yaml']
```

Fix or remove the file the error names. An unreadable file next to a readable product document, such as a stray `docker-compose.yaml`, is only skipped.

## Spec at a glance

| `--spec` | Standard | Governed by | Typical use |
| --- | --- | --- | --- |
| `bitol-1.0.0` *(default)* | Open Data Product Standard v1.0.0 | [Bitol.io](https://bitol.io) | Entropy Data / DMM marketplace |
| `odps-4.1` | Open Data Product Specification v4.1 | Linux Foundation | Catalogs that consume the Open Data Product Specification |

::: warning Deprecation — `--spec odpi-4.1`
The old `--spec odpi-4.1` token (note the letter swap) is accepted with a WARNING and redirected to `odps-4.1`. Update any scripts that use `--spec odpi-4.1`.
:::

## Notes

- The default spec (`bitol-1.0.0`) is the one for Entropy Data and the Data Mesh Manager marketplace. Use it for day-to-day DMM publishing workflows.
- *(since 0.50.1, [forge-cli #1297](https://github.com/Agenticstiger/forge-cli/pull/1297))* `--spec odps-4.1` writes the same document as `fluid generate standard --format odps-v4.1` (apart from a final line break), and it follows the specification's schema. Unlike `fluid generate standard`, `fluid odps export` exits 0 for a document that does not conform. See [Does the document conform?](./generate.md#does-the-document-conform).
- *(since 0.46.0)* A contract on schema 0.7.7 can state its own `version`, which the export writes as the product's `version`. A contract that states none keeps the default `1.0.0`. An import writes the product's `version` back as the contract's root `version` when the schema version the document records has one (0.7.7) and the value is a semantic version; otherwise it stays in the round-trip bucket, as before, and a root `version` you edited wins over the bucket's copy. See [Versioning](../concepts/contract.md#versioning-the-schema-and-the-product-evolve-separately).
- If the file passed to `validate` is a wrapped render envelope (contains an `artifacts` key), it is unwrapped automatically.
- `odps import` with a directory bundle resolves sibling ODCS files referenced by `contractId` — useful for round-tripping Bitol bundles produced by `fluid generate standard --format odps`.
- Bitol ODPS **v1.1.0** documents (RFC 0029 top-level `type`) are accepted on import since 0.13.1: `sourceAligned` / `aggregate` / `consumerAligned` map bidirectionally to `metadata.productType` (SDP / ADP / CDP), and custom organisation types round-trip verbatim. To *emit* v1.1.0 from this command, use [`fluid odps-bitol export --api-version v1.1.0`](./odps-bitol.md) or set `ODPS_API_VERSION=v1.1.0`. Bitol released v1.1.0 on 2026-09-08; the default of these commands stays v1.0.0 because the emitted `apiVersion` is what every existing consumer parses, so it moves with a schema bump rather than silently. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* Stage 3 (`fluid generate artifacts` and `fluid ship`) is the exception: it writes v1.1.0 unless told otherwise, and `--odps-bitol-version v1.0.0` keeps the earlier one. See [Standard versions](./generate-artifacts.md#standard-versions).
- For a one-shot export to file, see [`fluid export-odps`](./export-odps.md).
- For the Open Data Contract Standard, use [`fluid odcs`](./odcs.md).
- For ODPS publishing to Entropy Data / Data Mesh Manager, see [`fluid datamesh-manager publish`](./datamesh-manager.md).
