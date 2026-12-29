# `fluid odps`

Unified command for the two standards that share the initials ODPS. Dispatches between:

- **Bitol's Open Data Product Standard v1.0.0**: used for Entropy Data / Data Mesh Manager marketplace integrations (`--spec bitol-1.0.0`, which is also the default when `--spec` is omitted).
- **The Open Data Product Specification v4.1 (Linux Foundation)**: `--spec odps-4.1`. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* `fluid odps export --spec` does not write 4.2. [`fluid generate artifacts --emit opds`](./generate-artifacts.md#standard-versions) and [`fluid ship`](./ship.md#standard-versions) write it by default: see [The ODPS 4.2 export](#the-odps-4-2-export).
- **The Open Data Product Specification 4.3 development draft**, not released: `--spec odps-4.3-draft`. *(since 0.56.0)* See [The 4.3 development draft](#the-4-3-development-draft).

## Syntax

```bash
fluid odps export CONTRACT  [--spec SPEC] [--out PATH] [--out-dir DIR] [-f FORMAT] [--env ENV] [--no-validate-strict] [--compact]
fluid odps import PATH       [--spec SPEC] [--allow-remote] [--lenient] [-f FORMAT] [-o OUTPUT] [--force]
fluid odps validate FILE     [--spec SPEC] [--no-full-schema]
fluid odps info              [--spec SPEC] [--json]
```

## Key options

### `odps export`

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to FLUID contract file (YAML/JSON). |
| `--spec` | `bitol-1.0.0` (the default) or `odps-4.1` (the Open Data Product Specification v4.1). `odpi-4.1` is still accepted as a deprecated alias that warns. Note: `fluid generate standard` spells the same spec `--format odps-v4.1`. `odps-4.3-draft` (since 0.56.0) writes the 4.3 development draft, which is not released. No default or short form such as `4.3` selects it. The draft has [its own options](#the-4-3-development-draft). |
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
| `--force` | *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* Overwrite an output file that holds something else. |

*(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* When the `--out` file exists and holds something else than the import would write, the command stops, exits `1` and writes nothing. A file that already holds the same content stops nothing. A directory as `--out` is refused, and so is a symbolic link at that path, with `--force` too; before, a link was replaced or followed. A script that imports into the same file again and again needs `--force`.

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The contract `--out` names is written where it is named: a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).

### `odps validate`

| Option | Description |
| --- | --- |
| `FILE` | Path to an ODPS JSON/YAML file. |
| `--spec` | Spec to validate against. Default `bitol-1.0.0`. `odps-4.1` reads a Linux Foundation document of either version, 4.1 or 4.2. `odps-4.3-draft` validates a document of the 4.3 development draft. A document that declares version `4.3` is checked against the draft's schema. |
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

*(since 0.56.0, [forge-cli #1553](https://github.com/Agenticstiger/forge-cli/pull/1553))* **The document states only what the contract says.** This holds for 4.1 and 4.2.

**Service levels.**

- A contract with one output keeps `SLA.availability.target` (its `qos.availability`) and `SLA.freshness` with `slo`, `format` and `maxAgeHours`, all from `qos.freshnessSLO`. `maxAgeHours` is written only for a whole number of hours.
- A contract with several outputs has neither, because they name no output. The export names `freshnessSLO` on stderr as left out. Read the dimensions under `SLA.declarative`, and `qos.freshnessSLO` in the FLUID contract.
- No `SLA.freshness.schedule`, no `maxAgeHours` from a build schedule and no `updateFrequency` dimension are written. A schedule is named on stderr.
- `SLA.declarative` has one definition for each output that declares `qos.availability`, as dimension `uptime`. It is named like the output's data access profile (`default` for the first).

**Quality targets.** `dataQuality.declarative` has one definition for each output with a rule that states a target, and each entry names its output and column. A target is written only when it is a whole percentage, the operator is `>=` (or `== 1`) and `selector` names a column of the output. Only `completeness` and `uniqueness` ask for all rows without a `threshold`. An `accuracy` rule never gets a target. A target that is left out is named on stderr.

**Header values and ports.**

- `details.created` and `details.updated` are left out. The export reads them from `metadata.created_at` and `metadata.updated_at`, which the contract schema does not have, so a contract that passes `fluid validate` cannot state them.
- `details.status` comes from `lifecycle.state`: `active` is `production`, `deprecated` is `sunset` and `retired` is `retired`. `preview` is `draft`, and so is a contract without a state.
- A required value that the contract does not state is a default (`visibility: private`, `type: dataset`, `status: draft`), and each is named on stderr.
- A `binding.format` of `http_api` is port type `API`, `grpc_api` is `gRPC`, and `redshift_serverless` and `redshift_external_schema` are `SQL`, whatever the location says. `binding.location.baseUrl` is written as `accessURL`.
- A data access profile has no `name` or `description` that the contract does not give. An output without a profile is named on stderr.

Existing documents change the next time they are written: a document written again from the same contract can lose or change these values.

For this contract:

```yaml
fluidVersion: 0.7.6
kind: DataProduct
id: gold.library_loans_v1
name: Library loans
domain: Lending
metadata:
  productType: ADP
  owner:
    team: library-team
lifecycle:
  state: active
exposes:
- exposeId: loans
  version: 1.2.0
  kind: table
  binding:
    platform: local
    format: parquet
    location:
      path: data/loans.parquet
  contract:
    schema:
    - name: loan_id
      type: STRING
      required: true
    dq:
      rules:
      - id: loan_id_complete
        type: completeness
        selector: loan_id
        severity: error
  qos:
    availability: 99.5%
    freshnessSLO: PT26H
builds:
- id: load
  pattern: embedded-logic
  engine: sql
  properties:
    sql: SELECT 1
  execution:
    trigger:
      type: schedule
      schedule: 0 6 * * *
  outputs:
  - loans
```

`fluid odps export contract.fluid.yaml --spec odps-4.1` writes `details.status: "production"` and these values (measured on 0.56.0, the rest of the document left out):

```json
{
  "dataAccess": {
    "default": {
      "name": {
        "en": "loans"
      },
      "outputPortType": "file"
    }
  },
  "SLA": {
    "availability": {
      "target": "99.5%"
    },
    "freshness": {
      "slo": "PT26H",
      "format": "ISO8601",
      "maxAgeHours": 26
    },
    "declarative": {
      "default": {
        "description": {
          "en": "Service levels of the output loans."
        },
        "dimensions": [
          {
            "dimension": "uptime",
            "objective": "99.5",
            "unit": "percent",
            "description": "Output loans. The contract states no measurement period."
          }
        ]
      }
    }
  },
  "dataQuality": {
    "declarative": {
      "default": {
        "description": {
          "en": "Quality targets of the output loans. Targets, not measurements."
        },
        "dimensions": [
          {
            "dimension": "completeness",
            "objective": 100,
            "unit": "percentage",
            "description": "Output loans, column loan_id. Share of rows in which the column has a value."
          }
        ]
      }
    }
  }
}
```

On stderr it names `/builds/0/execution/trigger` as left out, and `visibility: private` and `type: dataset` as defaults.

**What `x-fluid` carries.** The FLUID blocks in `x-fluid` are reduced as the ODCS export reduces `fluidExtras`: a build keeps only its allow-listed fields (its connection, SQL, credentials and runtime settings stay in the bundle), and any other block loses a key or a string that names or holds a credential. The export warns how many values it left out, never which. [What an export carries](./odcs.md#what-an-export-carries) has the rules and the known limits. The data access URL of the document and the Bitol ODPS output ports of `--spec bitol-1.0.0` write none of those values. *(since 0.53.0, [forge-cli #1412](https://github.com/Agenticstiger/forge-cli/pull/1412), [forge-cli #1419](https://github.com/Agenticstiger/forge-cli/pull/1419))* The `connection` id of an alert route stays in `x-fluid`, and a key that only describes a secret (`auth_type`, `pass_rate`) stays with a plain value: see [What an export carries](./odcs.md#what-an-export-carries).

## The ODPS 4.2 export

*(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* `fluid generate artifacts --emit opds` and `fluid ship` write 4.2 unless told otherwise (`--odps-lf-version 4.1`, or an `ODPS_VERSION` pin: see [Standard versions](./generate-artifacts.md#standard-versions)). `--spec odps-4.1` and `fluid generate standard --format odps-v4.1` keep writing 4.1. The document is checked against the schema the specification publishes at `https://opendataproducts.org/v4.2/schema/odps.json`, which forge vendors byte for byte and pins by hash, and its `schema` is that URL. The header, the service levels, the quality targets and the reduction of the FLUID blocks above hold at both versions.

A 4.2 document names its data access interfaces and its data contracts in profiles:

- **Profiles.** `product.dataAccess` and `product.contract` are objects keyed by profile. The first expose that has a profile is `default`, which 4.2 requires. Each later one is keyed by its expose id, made unique with `-2`, `-3` and so on when two collide. *(since 0.56.0, [forge-cli #1553](https://github.com/Agenticstiger/forge-cli/pull/1553))* An output named like a secret keeps its profiles, which are named by position (`port2`), and their text names the output.
- **`outputPortType`.** Every data access item states `file`, `SQL` or `API`, read from the binding's location, or from `binding.format` for the API and Redshift formats above. An expose that says none of the three has no profile in a 4.2 document, because 4.2 requires the type and the contract does not state one. The ODCS contract of that expose is still written.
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

## The 4.3 development draft

*(since 0.56.0, [forge-cli #1628](https://github.com/Agenticstiger/forge-cli/pull/1628))* The Open Data Product Specification 4.3 is a **development draft, not released. It can change**, so a document written today can stop validating. Do not depend on it in production. It is written only when you ask for it by name: `--spec odps-4.3-draft`.

The draft lets a document name a FLUID contract and its build:

```bash
fluid bundle contract.fluid.yaml --format tgz --out product.tgz

fluid odps export contract.fluid.yaml --spec odps-4.3-draft \
  --contract-url https://example.org/contracts/product.fluid.yaml \
  --build product.tgz --build-url https://example.org/builds/product.tgz \
  --visibility organisation --product-status draft --product-type "derived data" \
  --out product.odps.json --report product.origin.yaml
```

| Option (draft only) | What it gives |
| --- | --- |
| `--contract-url URL` | The address the FLUID contract is published at. |
| `--odcs-url EXPOSE=URL` | The address of one output's ODCS contract. Repeatable. |
| `--build FILE` | The `.tgz` of the build. Its SHA-256 is written. Needs `--build-url`. |
| `--build-url URL` | The address the build archive is published at. |
| `--visibility WORD` | Who can see the product, such as `private` or `organisation`. Without it `private`: FLUID has no field for it. |
| `--product-status WORD` | The status of the product. Without it, from `lifecycle.state` (`active` is `production`, `deprecated` is `sunset`, `retired` is `retired`), else `draft`. |
| `--product-type WORD` | The type of the product, such as `derived data`. Without it `dataset`: the kinds of FLUID do not say the type. |
| `--odcs-version VERSION` | The version an ODCS profile names. Default `3.1.0`. |
| `--language XX` | Two small letters for names and descriptions. Default `en`: FLUID has no field for a language. |
| `--report FILE` | Where each value comes from, and what was left out. |

Any other `--spec` refuses these options.

An address is `http` or `https`, without a user, password, query or fragment. The export makes up no address.

**What the document holds.**

- One contract profile for the FLUID contract (`product.contract.default`, `scope: product`), with the build archive and its checksum when you give them.
- One contract profile for each output whose contract id can be written (`scope: data`). Its type is ODCS for an output named with `--odcs-url`, else FLUID. A data access profile points to the profile of its output.
- The data access, service levels and quality targets the contract states.

The export names on stderr each part of the contract it left out, with the reason, and each default it wrote. The `--report` file marks each value as `declared`, `inferred`, `supplied` or `default`. A name ending in `.json` is written as JSON, else as YAML.

`fluid generate artifacts contract.fluid.yaml --emit opds --odps-lf-version 4.3-draft` writes a draft document too. It takes none of the options above, so it holds no address and no build.

The checksum identifies the bytes of the archive. It does not show who made the archive or that a build ran. To stop a plan for any other archive, see [`fluid plan --odps`](./plan.md#planning-the-archive-a-document-names).

The draft is export-only: `fluid odps import` refuses it.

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
| `odps-4.3-draft` | Open Data Product Specification 4.3, development draft, not released | Linux Foundation | Trying out the draft |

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
