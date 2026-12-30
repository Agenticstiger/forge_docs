# `fluid odcs`

Convert between FLUID contracts and the Open Data Contract Standard (ODCS) from Bitol.io, in either direction. The exporter writes v3.1.0 (default) or, *(since 0.37.0)*, v3.2.0. *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* Stage 3 (`fluid generate artifacts` and `fluid ship`) writes v3.2.0 unless told otherwise.

## Syntax

```bash
fluid odcs export CONTRACT [--output PATH] [--format FMT] [--no-quality] [--no-sla] [--odcs-version VERSION]
fluid odcs import ODCS_FILE [--output PATH] [--format FMT] [--force]
fluid odcs validate ODCS_FILE [--report PATH] [--roundtrip] [--no-vowl]
fluid odcs info
```

## Key options

### `odcs export`

| Option | Description |
| --- | --- |
| `CONTRACT` | Path to FLUID contract file. |
| `--output`, `-o` | Output file path. Default: the contract file's name without its last extension, plus `-odcs` and the format. `contract.fluid.yaml` writes `contract.fluid-odcs.yaml`. |
| `--format`, `-f` | Output format: `yaml` or `json`. Default `yaml`. |
| `--no-quality` | Exclude quality checks from the output. |
| `--no-sla` | Exclude SLA properties from the output. |
| `--odcs-version` | `3.1.0` (default) or `3.2.0`. *(since 0.37.0)* See [ODCS versions](#odcs-versions). Any other value is `ERR_ODCS_VERSION_UNSUPPORTED` (exit 2). |

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The document `--output` names is written where it is named: a symbolic link at its name is replaced unless it leads to a file in the same folder or below, a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).

The export carries what a published document may carry: see [What an export carries](#what-an-export-carries).

### `odcs import`

| Option | Description |
| --- | --- |
| `ODCS_FILE` | Path to ODCS contract file. |
| `--output`, `-o` | Output file path. Default: the input file's name without its last extension, plus `-fluid` and the format. `contract.fluid-odcs.yaml` writes `contract.fluid-odcs-fluid.yaml`. |
| `--format`, `-f` | Output format: `yaml` or `json`. Default `yaml`. |
| `--force` | *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* Overwrite an output file that holds something else. |

*(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* When the output file exists and holds something else than the import would write, the command stops, exits `1` and writes nothing, so a contract you worked on stays. A file that already holds the same content is reported `Unchanged`. A directory as `--output` is refused. A script that imports into the same file again and again needs `--force`.

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The contract `--output` names is written where it is named: a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file). *(since 0.56.0, [forge-cli #1606](https://github.com/Agenticstiger/forge-cli/pull/1606))* A symbolic link at its name is refused, with `--force` too; before, it was replaced or followed.

What the import reads from an ODCS document's own fields is in [Reading a document back](#reading-a-document-back).

### `odcs validate`

| Option | Description |
| --- | --- |
| `ODCS_FILE` | Path to an ODCS file to validate against the JSON schema of the version its `apiVersion` declares (v3.1.0 or v3.2.0). *(since 0.37.0)* |
| `--report PATH` | Write a structured JSON validation report to this path (for CI gates). *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* A file that is not valid YAML, or that the [YAML limits](./validate.md#yaml-limits) refuse, is reported too, as a failed `parse` pass. |
| `--roundtrip` | Also verify the contract round-trips losslessly through `OdcsProvider.import_contract` → `render` and report any diff. Requires `deepdiff`, which ships only in the `dev` extra — without it the pass reports `ModuleNotFoundError`. |
| `--no-vowl` | Skip the vowl second-pass even if installed. |

*(since 0.52.0, [forge-cli #1374](https://github.com/Agenticstiger/forge-cli/pull/1374))* The `--report` file is written where it is named: a symbolic link at its name is replaced unless it leads to a file in the same folder or below, a folder link below the working folder that leads outside it is refused with `output_path_leads_outside`, and a missing folder is made. See [Where a command writes a file](../cli/README.md#where-a-command-writes-a-file).

### `odcs info`

No options. Prints exporter info: the default version, the versions it writes (`--odcs-version`, *since 0.37.0*), the spec URL and schema status.

## Examples

```bash
fluid odcs export contract.fluid.yaml
fluid odcs export contract.fluid.yaml -o contract.json -f json --no-sla
fluid odcs import third-party-contract.yaml -o my-contract.fluid.yaml
fluid odcs validate contract.odcs.yaml
fluid odcs export contract.fluid.yaml --odcs-version 3.2.0
```

## ODCS versions

*(since 0.37.0)* The exporter writes v3.1.0 by default and v3.2.0 on request. `--odcs-version 3.1.0|3.2.0` is accepted by:

- `fluid odcs export`;
- [`fluid generate standard --format odcs`](./generate.md) (an error with any other format);
- [`fluid datamesh-manager publish`](./datamesh-manager.md), for the per-port contracts `--with-contract` sends;
- *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* [`fluid generate artifacts`](./generate-artifacts.md#standard-versions) and [`fluid ship`](./ship.md#standard-versions), which write 3.2.0 when it is left out.

`fluid odcs info` lists the versions. `fluid odcs validate`, an import and the round-trip check read the document's own `apiVersion` and hold it to that version's schema. A version the exporter does not write is `ERR_ODCS_VERSION_UNSUPPORTED`, which names the ones it does. It exits 2 for every command, including `fluid odcs export`, where it is a usage error.

v3.1.0 stays the default of every command but stage 3, because a v3.1.0 validator refuses `apiVersion: v3.2.0` and a server type outside its closed list. Entropy Data validates each document against the schema of the version it declares, and an organization can pin v3.1.0, so `fluid datamesh-manager publish` stays on v3.1.0 unless you ask for 3.2.0.

### The `iceberg` server

Under v3.2.0, an expose bound to an Iceberg table is written as an `iceberg` server when the catalog is known:

- Glue: `location.catalog: glue`, or the default on `aws` and `confluent`.
- A REST-family catalog the binding names (`location.catalog` of `rest`, `lakekeeper`, `polaris` or `unity`) or locates (`location.uri`).

| Server field | Value |
| --- | --- |
| `catalog` | The warehouse name for Lakekeeper, Polaris and Unity; otherwise the catalog kind. |
| `catalogUrl` | The binding's `location.uri`; for Glue, the regional endpoint `https://glue.<region>.amazonaws.com/iceberg`; otherwise the placeholder `${ICEBERG_CATALOG_URL}`. |
| `namespace` | The database or dataset. |
| `warehouse` | `location.warehouse`; for Glue, the table's S3 base. |

Catalog rules:

- An Iceberg table in a warehouse's own catalog (Snowflake-managed, BigQuery) keeps its platform server. So does an Iceberg binding that names no catalog on `gcp`, `azure`, `databricks` or `local`.
- Glue's regional endpoint is written for commercial regions only (`xx-name-N`). `cn-*`, `us-gov-*` and `us-iso-*` regions get the `${ICEBERG_CATALOG_URL}` placeholder, because those partitions use other endpoints.
- `catalogUrl` never carries a user or password. They are cut from the text, so a URL with a bad port loses them too. A `uri` that still has an `@` after the cut is not written, and the placeholder takes its place.

### Limits

- A document imported from ODCS 3.2.0 and exported at the default 3.1.0 keeps its servers as they were. An `iceberg` server is invalid under 3.1.0: export it with `--odcs-version 3.2.0`.
- *(since 0.53.0, [forge-cli #1407](https://github.com/Agenticstiger/forge-cli/pull/1407))* `fluid generate artifacts --emit odcs` and `fluid ship` write v3.2.0, and `--odcs-version 3.1.0` keeps v3.1.0. Through 0.52.x they wrote v3.1.0 and took no version option. Unlike the two ODPS documents, ODCS has no environment variable that pins its version.
- The other v3.2.0 additions are not written: map and vector types, `semanticType`, `deprecated`, `enum` and nine more server types. *(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* `synonyms` and `context.instructions` are written: see [Native fields](#native-fields).
- `status` is optional in v3.2.0, and the exporter still writes it.
- `fluid odcs validate` and `ODCS_VOWL_VALIDATE=true` skip the optional vowl pass, and say so, for a version the installed vowl does not read (vowl 0.0.2 reads up to v3.1.0). The JSON schema pass is the check for v3.2.0 meanwhile.

## Native fields

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* Through 0.51.x, a value that ODCS has a field for was carried only in FLUID's own `fluidExtras` custom property, which a catalog that reads plain ODCS ignores. The export now writes it into the ODCS field as well, so a catalog sees it without reading `fluidExtras`:

| FLUID | ODCS field | Notes |
| --- | --- | --- |
| A column's `sensitivity` | The property's `classification` | Both versions. |
| A column's `labels.example` | The property's `examples`, one entry | Both versions. |
| A column's `labels.references` | A `relationships` entry `{type: foreignKey, to: ...}` | Written where the reference has the shape the version accepts: `table.column` at 3.1.0, and more parts at 3.2.0. Any other reference stays in `fluidExtras`. |
| A column's `labels.synonyms` | The property's `synonyms`, `[{synonym: ...}]` | 3.2.0 only. At 3.1.0 the label stays in `fluidExtras`. |
| A string column's one `regex` validation rule | The property's `logicalTypeOptions.pattern` | Both versions. The rule's quality check is written as before. Several regex rules name no single pattern, so none is written. |
| An expose's `policy.authz` readers and writers | The document's `roles`, `{role, access: read}` or `{role, access: write}` | Both versions. With several exposes in one document, each entry's `description` names the expose. |
| `metadata.owner.slack` | A `support` entry `{channel, tool: slack}` | Both versions. |
| An expose's `ai-instructions` semantics label | The schema object's `context.instructions` | 3.2.0 only. At 3.1.0 the label stays in `fluidExtras`. |

A value that holds a credential (a webhook URL as the Slack channel, a `{{ secret.* }}` reader) is written into no native field, as it is not written into `fluidExtras`. See [What an export carries](#what-an-export-carries).

Taking the contract's `branch` column with `sensitivity: internal`, `labels.example`, `labels.references` and `labels.synonyms`, `fluid generate standard contract.fluid.yaml --format odcs --odcs-version 3.2.0` writes (measured on 0.52.0):

```yaml
  - name: branch
    logicalType: string
    classification: internal
    examples:
    - Central
    relationships:
    - type: foreignKey
      to: branches.branch_id
    synonyms:
    - synonym: library branch
    logicalTypeOptions:
      pattern: ^[A-Za-z ]+$
    # other fields of the property (physicalType, required, quality) left out
```

At `--odcs-version 3.1.0` the same document has no `synonyms` entry, and the `synonyms` label stays under `fluidExtras` instead.

## Reading a document back

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* `fluid odcs import` reads each native field above back into FLUID, so `fluidExtras` keeps only what ODCS cannot state, and FLUID to ODCS to FLUID is lossless at both versions, the lineage of a nested column included:

- A `classification` in FLUID's sensitivity vocabulary becomes the column's `sensitivity`. Any other classification stays where it was.
- A single string example, a single foreign key with only `type` and `to`, and a single synonym with only `synonym` become the column's `labels.example`, `labels.references` and `labels.synonyms`. A value in any other shape stays in the round-trip bucket, as before.
- A document's one plain `{channel, tool: slack}` support entry becomes `metadata.owner.slack` when the document names a `team`. With no `team`, or with two such entries, the entries stay where they were.
- The description of a schema object or a property may be an object `{purpose, ...}` where ODCS and FLUID want text: the import reads its `purpose`, and the export writes text.

Two fields are read back only from a document that `fluid` wrote, which is a document with the `fluidExtras` property:

- The plain `{role, access: read|write}` entries of `roles`, in a document with one schema object, become that expose's `policy.authz` readers and writers.
- A `context.instructions` becomes the expose's `ai-instructions` semantics label.

What FLUID wrote is named in the `nativeFromFluid` list of `fluidExtras`. A document that a third party wrote, or one that was imported from a third party and published again, never lists it, so the `roles` of a third party's document stay inert: importing one grants nothing.

*(since 0.56.0, [forge-cli #1553](https://github.com/Agenticstiger/forge-cli/pull/1553))* The import no longer reads ODCS `latency` or `frequency` as FLUID promises: `latency` is the delay until data is available, not the response time `qos.latencyP95` states, and `frequency` is how often data is updated, not the time since the last write that `qos.freshnessSLO` limits. Both are kept as they came, under `qos.labels` and in the verbatim copy, so a round trip writes them unchanged. The export writes `qos.latencyP95` as the property `latencyP95`, not as `latency`, and the import reads it back. A contract imported from ODCS before 0.56.0 can hold a `qos.latencyP95` or `qos.freshnessSLO` that came from `latency` or `frequency`: check those values.

`fluid odcs import` of a contract exported by 0.52.0 or later restores each build in its reduced form, not whole (see below). Keep the bundle or the source contract for the full builds.

## What an export carries

*(since 0.52.0, [forge-cli #1402](https://github.com/Agenticstiger/forge-cli/pull/1402))* An ODCS document is made to leave the machine, for a catalog, a release archive or a consumer. The FLUID blocks it carries in the `fluidExtras` custom property are reduced to what a published document may hold. The same rules apply to the other exports and to every publish that sends one: [`fluid generate artifacts`](./generate-artifacts.md), [`fluid generate standard`](./generate.md#fluid-generate-standard), the per-port contracts of `--emit odps-bitol`, the [ODPS v4.1 export](./odps.md#what-the-odps-v4-1-export-carries), and the catalog publishes in [`fluid publish`](./publish.md#what-a-publish-carries).

- **A build keeps only allow-listed fields:** its `id`, `description`, `pattern`, `engine`, `outputs` and `dependencies`, the `kind`, `mode` and `streams` of its source, and the `type`, `schedule` and `timezone` of its trigger. Its connection, SQL, credentials and runtime settings stay in the bundle. A contract's `schemaSignature` digest, and the `secretEnv` and `secretKeyring` names a masking policy reads its key from, are kept.
- **Any other block carried verbatim** (a binding, governance, a consumed product) loses a key that names a secret, names where one lives, or names a connection, and a string that holds a `{{ secret.* }}` placeholder, a `{{ env.* }}` placeholder of a credential-shaped variable, the user and password of a URL, a signed link (a signature, token or key in its query or fragment), or any other credential. A key is read in a plain form *(since 0.53.0, [forge-cli #1412](https://github.com/Agenticstiger/forge-cli/pull/1412))*: a full-width or other compatibility letter is its plain letter, an accent is its letter, and an invisible character (a zero width space, a soft hyphen) or a combining mark inside a word is not there. The Linux Foundation ODPS sanitiser also decodes a percent-escape in a key (`%70assword`), as the other rules did. The key itself is never changed, so an ordinary key that is not ASCII (`café_total`, a Japanese column name) is written as it was. Through 0.52.x only full-width letters were folded. A key that ends in a connection word (`oracleConnection`, `connectString`, `db_dsn`) is left out like `connection` unless its value is a plain name.
- **`servers[]` and `physicalName` follow the same rule.** What `servers[]` takes from `binding.location` (the endpoint, host, path, bucket, catalog URI, warehouse and the rest) and a schema object's `physicalName` hold no `user:password@`, no secret or credential-named environment placeholder and nothing the shared redactor masks. A required server field then takes its usual deploy-time placeholder. A file or table whose name holds an `@` is left out of the published document, and the bundle keeps it.
- **An alert route keeps the id of its `connection`** *(since 0.53.0, [forge-cli #1412](https://github.com/Agenticstiger/forge-cli/pull/1412))*. `alerts.routes[].connection` names the scheduler connection that holds a route's address, URL or key, and the schema says a route carries no secret, so the id is not one. Through 0.52.x the rule that keeps a connection out of a published document dropped the key whatever it held, and an ODCS document imported again no longer validated (`connection is required for a webhook route`). The id now stays in ODCS (`fluidExtras`), the Linux Foundation ODPS (`x-fluid`), Bitol's ODPS and the FLUID Spec a catalog holds, when `connection` is the key of a route in the list under `alerts.routes` (at the root of the block, or under `customFields`) and its value is a plain id that does not read as a key. `hooks_conn`, `slackOpsProd` and `awsS3Eu1Prod` stay: a name in camelCase or PascalCase is words, however often its case switches. A block, a URL, a host with a port or a path, an address with a user, hex, a UUID, a random token and a vendor key that a `.`, `_` or `-` cuts into pieces (`SG.<...>.<...>`, `key-<hex>`, `npm_<...>`) are left out, as before. A `connection` anywhere else (a build's source, a binding, another `alerts` block) is judged as before.
- **A key that only describes a secret keeps a plain value** *(since 0.53.0, [forge-cli #1419](https://github.com/Agenticstiger/forge-cli/pull/1419))*. A key was read as naming a secret when one of its words was `auth`, `pass`, `token`, `sig`, `cookie`, `sas`, `jwt` or a longer word of a secret, so `auth_type`, `pass_rate`, `token_count_source`, `auth_required`, `secrets_policy` and `signature_required` reached no catalog. A key whose last word is a flag, a count, a kind, a policy or where something comes from (`required`, `optional`, `enabled`, `count`, `rate`, `total`, `limit`, `ttl`, `type`, `kind`, `mode`, `method`, `scheme`, `algorithm`, `format`, `provider`, `level`, `policy`, `source`, `strategy` and a few like them) says something about a secret and holds none. It stays when its value is a flag, a number, a date or a plain label: up to 64 characters of words of letters and digits joined by `-`, `_`, `.`, `/` or a space (`oauth`, `HS256`, `rotate-90d`, `AWS Secrets Manager`). A word of letters may end in up to three digits (`oauth2`, `x509`) and a word may open with digits (`90d`, `2fa`), but no word holds digits inside its letters (`s3cr3t`), and four words with digits in a row, or three that hold nine digits (`1234-5678-9012-3456`, `123-45-6789`), are no label. The standard names that hold digits inside (`k8s`, `argon2id`, `A256GCM`, `secp256k1`) are listed. A number written as text (`-1`, `0.95`, `95%`), a duration (`PT26H`, `1h30m`) and a date or a moment (`2026-12-31`, `2026-12-31T23:59:59Z`) stay too. A random token, a run of hex, an encoded credential, a password with a symbol in it (`Hunter2!Summer`), a URL, a placeholder, a sentence with punctuation, a block or a list under such a key is left out. Every key that names a secret (`password`, `token`, `token_value`, `password_hash`, `api_key`) is left out as before, and so is a key with `PAT` as a word (`github_pat`) *(since 0.53.0, [forge-cli #1416](https://github.com/Agenticstiger/forge-cli/pull/1416))*, as one with `PASS` is. A label and value pair and a URL parameter of such a name follow the same rule in every export, and the Linux Foundation ODPS export reads a command-line flag and a query written as text the same way: `--auth-type oauth` stays, and `--secret-source s3cr3tP4ss` goes with its value. A signed link is still told by its signature parameter.
- **The export says how many values it left out, never which**, because a key can be the secret itself:

  ```text
  ODCS export (fluidExtras) left out 1 value(s) that can hold a credential or a connection
  ```

- **An imported document, exported again,** keeps its own custom properties, roles, servers and other pass-through fields only where they hold no credential. An item of a list that holds a credential (a custom property, a role, a server, a quality check) is left out whole, and so is a custom property whose name is a secret, such as `dbPassword`. What holds no credential is written as it was, in the same place and order.

::: warning Rotate the credentials after an earlier export
If an export or a publish from a version before 0.52.0 went to a catalog or another shared place, rotate the credentials that the contract's bindings use.
:::

Limits to know:

- A URL that holds a user and no password (`ssh://git@host/repo.git`) is left out as one that holds a password is. So is a URL value (under a `url` key or in a location) whose query holds an `@`, such as an e-mail parameter, and free text that holds a URL with a host that has no dot, a port and, later, an `@`. Each leaves out a value that holds no credential.
- An alert route's `connection` that reads as a plain id is kept, so a short secret of letters, or of one word and a few digits, pasted there is kept too. The schema says a route holds no secret: keep the address, URL or key in the scheduler connection the id names. Through 0.52.x every route `connection` was left out.
- A secret of letters alone, or of one word and up to three digits (`hunter2`), cannot be told from a label by its shape. Under a key that describes a secret (`auth_type`) it stays, so keep a secret out of such a key.
- A label or metadata key with a word such as `auth`, `pass`, `token` or `sig` that does not end in one of the describing words (`auth_header`) is still left out, whatever it holds. The bundle keeps it.
- A path segment that reads as a credential assignment, such as `token=web` in a partition path, makes the ODCS server location fall back to its bucket.

## Quality rules in the export

*(since 0.31.0, [forge-cli #910](https://github.com/Agenticstiger/forge-cli/pull/910))* A FLUID `dq.rules` threshold is the share of rows that **pass**. ODCS `nullValues`, `duplicateValues` and `invalidValues` count the rows that **fail**. Up to 0.30.1 the exporter copied the threshold across, so `threshold: 1.0` with `operator: ">="` came out as "at least one null". Every ODCS export is affected, among them the contracts [`fluid publish --target datamesh-manager`](./publish.md) sends. The export now mirrors the share:

| `dq.rules` rule | Exported as |
| --- | --- |
| `completeness`, threshold 1.0 | `nullValues` with `mustBe: 0` |
| `completeness`, a partial share, as in `>= 0.95` | The null share, as a percentage: `nullValues` with `mustBeLessOrEqualTo: 5` and `unit: percent` |
| `uniqueness`, threshold 1.0 | `duplicateValues` with `mustBe: 0` |
| `uniqueness` over several columns, threshold 1.0 | *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* One object-level `duplicateValues` with `arguments.properties` naming the columns, and `mustBe: 0` |
| `uniqueness`, a partial share | Not exported, with a warning: no ODCS metric equals a share of distinct values over the non-null ones |
| `valid_values` with no threshold, `>=` `0`, or a threshold of 1.0 or more | `invalidValues` with `mustBe: 0`, as `fluid test` checks it |
| `valid_values`, `>=` or `>` with a threshold below 1 (except `>=` `0`) | *(since 0.57.0)* Not exported, with a warning that says why: the share counts the rows with a value, and ODCS `invalidValues` counts over all rows. The rule stays in `fluidExtras` |
| `freshness` | A `text` rule, as before |
| `condition` | *(since 0.49.0, [forge-cli #1279](https://github.com/Agenticstiger/forge-cli/pull/1279))* A `sql` rule whose query returns the percentage of covered rows that violate `check`, with `mustBeLessOrEqualTo` as the band; a `group` is a window over the declared columns the rule reads. A rule that covers no row holds. The rule itself is also carried in `fluidExtras`. See [Condition rules](./test.md#condition-rules).  |
| `accuracy`, `anomaly_detection`, whatever the selector | Not exported: the exporter maps neither type to an ODCS metric. ODCS v3.1.0 has none that equals a bound over values, and a `'*'` row count is not mapped to `rowCount` either. The export logs a warning that names the rule, and the rule is carried verbatim under `customProperties.fluidExtras`, as for a partial uniqueness share. A rule that `fluid test` reports as not executed ([Rules that are not executed](./test.md#rules-that-are-not-executed)) is carried the same way |

A threshold with no `operator` reads as `>=`, as `fluid test` reads it. A threshold that is not a number from 0 to 1 is not exported. The SodaCL exporter already worked this way.

*(since 0.31.0, [forge-cli #921](https://github.com/Agenticstiger/forge-cli/pull/921))* **A rule lands on the columns it checks.** Up to 0.30.1 a completeness rule on `"a, b"`, or with no selector, was exported as an object-level `nullValues` check that named no column. Now:

- `completeness` and `valid_values` give one check for each listed column, matched in any case;
- `uniqueness` gives one check, for one column. *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A `uniqueness` rule over several columns gives one check on the expose's schema object, which names the columns;
- a rule that selects no column, or a column the schema does not declare, or (for `uniqueness`, through 0.45.0) several columns, is **not exported**. The export logs a warning that names the rule and the reason, and the rule is still carried verbatim under `customProperties.fluidExtras`.
- A document that was exported before and imported again no longer doubles the rule.

Seen on 0.31.0, for a contract with `completeness` rules on `order_id` (threshold 1.0), on `email` (`>= 0.95`, severity `warn`) and on the selector `"order_id, email"`, a `uniqueness` rule at `>= 0.99`, and a rule on a column the schema lacks. The `email` property gets:

```yaml
- id: email_mostly
  description: completeness check on email
  dimension: completeness
  severity: warning
  type: library
  unit: percent
  metric: nullValues
  mustBeLessOrEqualTo: 5
```

and the two rules the export cannot express are named:

```text
dq rule 'id_unique' (type 'uniqueness') on expose 'orders' has no ODCS v3.1.0 quality form: its threshold >= 0.99 is a partial uniqueness share (distinct over non-null values), which no ODCS duplicateValues count or percent equals; only full uniqueness (threshold 1.0 with >= or ==) is expressible. It is NOT exported as ODCS quality; it rides along verbatim under customProperties.fluidExtras so nothing is lost. ...
dq rule 'ghost' (type 'completeness') on expose 'orders' has no ODCS v3.1.0 quality form: it selects 'nosuchcol', which the expose's schema does not declare. It is NOT exported as ODCS quality; it rides along verbatim under customProperties.fluidExtras so nothing is lost. ...
```

*(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* A composite rule, `selector: "site_id,changed_at"` at threshold 1.0, is exported as one check on the object, beside the properties:

```yaml
quality:
- id: site_change_unique
  description: The combination of site_id, changed_at must be unique; rows with
    a NULL key column are not counted
  dimension: uniqueness
  severity: error
  type: library
  metric: duplicateValues
  arguments:
    properties:
    - site_id
    - changed_at
  mustBe: 0
```

A consumer that read the old export, such as a data quality engine or a catalog that seeds assertions from `quality`, sees thresholds that mean the opposite of what it saw. Re-export and re-publish.

## Declared invariants as quality rules

*(since 0.33.0, [forge-cli #970](https://github.com/Agenticstiger/forge-cli/pull/970))*

On a `fluidVersion: 0.7.7` contract, the export writes each rule the contract declares as an executable ODCS quality rule: each `exposes[].contract.invariants[]` entry, each identifier format and placeholder declaration, each `sharedColumns` entry and each member of a `sharedAttribute`. See [Rules about valid data](../concepts/data-rules.md) for how to declare them. Both [`fluid generate standard --format odcs`](./generate.md) and `fluid odcs export` write them.

| Declaration | ODCS rule |
| --- | --- |
| A check, a derived column, a summary over child rows, a functional dependency (once for each direction with `bothWays`), a shared attribute | A `sql` rule on the schema object. The query returns the violating rows, or with `unit: percent` the violating rows times 100 divided by the covered rows. The rule keeps the invariant's own operator and unit. |
| An identifier format | `logicalTypeOptions.pattern` on the property, and an `invalidValues` rule with `arguments.pattern` |
| Placeholders, with an operator that bounds them | A `sql` rule on the property that counts placeholder rows |
| Placeholders, with none | A `text` rule |
| A derived column | `transformLogic` and `transformSourceObjects` on the property, where it has none |

The query is printed from the parsed expression, in the dialect of the expose's platform:

| The expose's binding | Dialect |
| --- | --- |
| `local` | DuckDB |
| `snowflake` | Snowflake |
| `gcp` (a BigQuery table) | BigQuery |
| `databricks` | Databricks |
| `postgres`, `pgvector` | PostgreSQL |
| `aws` with `athena_table`, `glue_table` or `iceberg` | Athena |

The rule's own table is `${table}`, as in the other `sql` rules of this export. A linked expose is named by its quoted binding location. A link joins to the target rows whose key occurs once, so a missing or ambiguous link reads as NULL and no row is counted twice.

This is the rule written for `gross_from_net`, a derived column, on a Snowflake table:

```yaml
- id: gross_from_net
  name: gross_from_net
  dimension: consistency
  severity: error
  type: sql
  query: SELECT "violating" FROM (SELECT COUNT(*) AS "covered", COUNT(CASE WHEN
    (NOT (CAST("t"."gross" AS NUMBER(38, 2)) IS NOT DISTINCT FROM CAST(ROUND(("t"."net"
    * (1 + "t"."tax_rate")), 2) AS NUMBER(38, 2)))) THEN 1 END) AS "violating" FROM
    ${table} AS "t") AS "fluid_counts"
  mustBe: 0
  unit: rows
  description: gross is ROUND(net * (1 + tax_rate), 2)
  customProperties:
  - property: fluidGenerated
    value: true
```

The same contract bound to BigQuery quotes names with backticks and casts to `BIGNUMERIC(38, 2)`, where Snowflake casts to `NUMBER(38, 2)`. A percent rule divides as `FLOAT64` on BigQuery and `DOUBLE` on Snowflake.

*(since 0.46.0)* The scale of such a cast is the largest a value of the operands can hold, so a `ROUND` to more places than its argument holds casts at the argument's scale: `ROUND(i, 2) = i` over an integer `i` reads `DECIMAL(38, 0)` where 0.45.0 wrote `DECIMAL(38, 2)`. No verdict changes, but a query text that you pinned or digested changes, so re-export and re-publish a contract that has such a rule. See [Exact numbers and scales](../concepts/data-rules.md#exact-numbers-and-scales).

**What has no exact SQL becomes a text rule.** A declaration on a platform with no dialect (a Redshift table, for example), a link to an expose whose binding names no table to quote, a link to another platform, and a declaration `fluid validate` refuses each become a `text` rule that says why, and the export logs a warning. Nothing is dropped or approximated.

```text
gross is ROUND(net * (1 + tax_rate), 2). Not executable here: its binding is aws (redshift_table), which forge writes no FLUID SQL/1 dialect for (it writes duckdb, snowflake, bigquery, databricks, postgres, athena)
```

**Round trip.** Every generated rule carries `customProperties` `{property: fluidGenerated, value: true}`. The declarations also ride in `fluidExtras`, and an import that restores them from there drops the marked rules. So FLUID to ODCS to FLUID loses no declaration, a generated rule never comes back as a hand-written one, and a re-export is unchanged. With `ODCS_FLUID_EXTRAS=false` there is nothing to restore from, so the generated rules stay in an import as ordinary rules, and the text rules are the only record of what the export could not write as SQL.

**Placeholders.** A placeholder value is exempt from the `invalidValues` rules the export already wrote: the placeholders join an enum's `validValues` and extend a regex rule's pattern, and an enum on a column that declares placeholder prefixes becomes a `sql` rule. For example, a column with the identifier format `INV` plus five digits, the placeholder `XXXXX` and the placeholder prefix `TBD_` gets the pattern `^((INV[0-9]{5})|XXXXX|TBD_.*)$`.

## Notes

- *(since 0.46.0)* A contract on schema 0.7.7 can state its own `version`. The ODCS export writes it as the document's `version`, and a per-port contract still shows the port's own `exposes[].version` first. A contract that states none keeps the default `1.0.0`. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* An export followed by an import gives a contract that states no version none: ODCS requires a version, so the export marks the `1.0.0` it wrote with one more `fluidExtras` key, `defaultedVersion`, and the import leaves the root `version` out while the marker and the document agree. A version the contract states, and one from a document written by another tool, are kept. An import writes the document's `version` back as the contract's root `version` when the schema version the document records has one (0.7.7) and the value is a semantic version; otherwise it stays in the round-trip bucket, as before. On export, a root `version` you edited wins over the bucket's copy. See [Versioning](../concepts/contract.md#versioning-the-schema-and-the-product-evolve-separately).
- ODCS is bidirectional: `export` goes FLUID -> ODCS, `import` goes ODCS -> FLUID. The underlying exporter was modularised under `providers/odcs/` in `v0.8.3` with paired `to_fluid()` / `to_odcs()` mappers and per-level `odcs_passthrough` buckets for lossless round-trip. As of `0.10.0`, ODCS is a spec exporter (surfaced by [`fluid exporters`](./exporters.md)), not a registered cloud provider — it is not listed by [`fluid providers`](./providers.md).
- Validation uses the bundled ODCS JSON Schema for the version in use (v3.1.0 by default) from Bitol.io. Validation runs by default on every export (`ODCS_VALIDATE=true`); failures warn rather than raise. Hard-fail via `ODCS_VALIDATE_STRICT=true`. *(since 0.15.0)* That schema is now validated with the 2019-09 dialect it declares rather than with Draft 7, which **ignored** the nine `unevaluatedProperties: false` guards it carries — so an export that validated clean on `0.14.1` may now warn. Same change, same cause, as [`fluid validate-artifacts` → Schema dialect](./validate-artifacts.md#schema-dialect-since-0-15-0).
- **`description` field mapping.** ODCS models `description` as an object of string fields (`purpose`, `limitations`, `usage`); FLUID models it as a single string, so converting needs a type check in both directions. *(since 0.15.0)* The exporter mirrors the importer: a mapping passes through as siblings under `description`, a string is still wrapped as `{purpose: <string>}`, and an empty mapping emits no `description` key at all. Previously the exporter wrapped **unconditionally**, so a mapping came out as `description.purpose: {purpose: …, limitations: …, usage: …}` — an object where the schema declares a string, i.e. invalid ODCS written with only a warning (or, on installs carrying the optional `vowl` validator via `data-product-forge[odcs-strict]`, an aborted `fluid generate artifacts` that wrote no artifacts at all). Round-trips never saw it, because the import path stashes the original object in metadata passthrough and the exporter reads it back; only a caller rendering a document it had not imported reached the broken branch. The old shape was already schema-invalid, so only a consumer written against the bug breaks.
- *(since 0.21.0, [forge-cli #725](https://github.com/Agenticstiger/forge-cli/pull/725))* `validate` and `import` read YAML through the same [limits](./validate.md#yaml-limits) as FLUID contracts, and report a file they refuse, or one that is not valid YAML, as a failed validation or import with exit 1. A `.YAML` or `.YML` suffix in upper case is read as YAML.
- The unified [`fluid odps`](./odps-bitol.md#unified-fluid-odps-since-v0-8-3) command also accepts a lone ODCS file under `fluid odps import` — useful when you want one entry point for both spec families.
- For Bitol.io's data-product variant (ODPS-Bitol), use [`fluid odps-bitol`](./odps-bitol.md). For the official ODPS (Open Data Product Initiative), use [`fluid odps`](./odps.md).
- To publish ODCS contracts to Entropy Data alongside a data product, see [`fluid datamesh-manager publish --with-contract`](./datamesh-manager.md).
