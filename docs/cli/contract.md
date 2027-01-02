# `fluid contract`

Work on a contract file: compute the digest that downstream products pin, merge reviewed field suggestions into a contract, fill in the missing `layer` / `productType` twin, and move a contract to the FLUID 0.8.0 preview.

## Syntax

```bash
fluid contract <subcommand> [options]
```

| Subcommand | What it does | Since |
| --- | --- | --- |
| [`digest`](#fluid-contract-digest) | Print the canonical `sha256` of a contract, the value `consumes[].upstreamDigest` pins. | 0.16.0 |
| [`apply-suggestion`](#fluid-contract-apply-suggestion) | Merge a suggestion file into a contract, with per-field provenance gating. | 0.8.3 |
| [`migrate-product-type`](#fluid-contract-migrate-product-type) | Fill the missing twin of `metadata.layer` / `metadata.productType`. | 0.8.3 |
| [`upgrade`](#fluid-contract-upgrade) | Move a contract from FLUID 0.7.7 to the newest preview. | 0.60.0, not released yet |

## Subcommands

### `fluid contract digest`

Print the canonical digest of a contract. A downstream product that federates with this one pins the value in `consumes[].upstreamDigest`, and `fluid apply` checks the pin before it applies.

```bash
fluid contract digest contract.fluid.yaml
```

```text
sha256:c1e5698c3a6e632e0cd1933209da2c3eac339e55dd098264ae08baf2cb277255
```

Pin it in the consuming contract. `upstreamWorkspace` (the id of a federated workspace declared in `federation/upstreams.yaml`) and `upstreamDigest` exist from `fluidVersion: 0.7.6`, and the schema requires `upstreamDigest` whenever `upstreamWorkspace` is set:

```yaml
fluidVersion: "0.7.6"
consumes:
  - productId: gold.customer.analytics_360_v1
    exposeId: customer_360_master
    upstreamWorkspace: <workspace-id>
    upstreamDigest: sha256:c1e5698c3a6e632e0cd1933209da2c3eac339e55dd098264ae08baf2cb277255
```

| Option | Description |
| --- | --- |
| `<contract>` | Required. Path to the contract YAML or JSON. |
| `--json` | Print `{"digest": ..., "path": ...}` instead of the bare digest. |

```bash
fluid contract digest contract.fluid.yaml --json
```

```text
{"digest": "sha256:c1e5698c3a6e632e0cd1933209da2c3eac339e55dd098264ae08baf2cb277255", "path": "contract.fluid.yaml"}
```

The digest is computed over the parsed contract, not the file text, with the same function the federation check in `fluid apply` uses. Reformatting the file (key order, indentation, quoting, comments, line endings) does not change it. Adding a column does.

On a contract with no `$ref` entries you can reproduce the hex digits after `sha256:` outside the CLI: convert the YAML to JSON, then `jq -cSj '.' | shasum -a 256`. With `yq` installed, that is `yq -o=json '.' contract.fluid.yaml | jq -cSj '.' | shasum -a 256`.

*(since 0.41.0)* `fluid contract digest` resolves the `$ref` entries of a fragment-layout contract first (see [`fluid split`](./split.md)), with no environment overlay and with `{{ env.* }}` left as written. So a change inside a fragment changes the digest, and a contract and its split layout have the same one. A `$ref` that cannot be resolved gives no digest. For a `git_registry` upstream, the federation check in `fluid apply` reads the contract the same way; a `catalog` or `http_registry` upstream serves its own digest. Releases before 0.41.0 hashed the root file alone, so take the pin again for an upstream written as fragments if the pin is older.

Errors:

| Event | Cause |
| --- | --- |
| `digest_contract_not_found` | The path is not a file. |
| `digest_contract_empty` | The file is empty or holds only comments. The command refuses rather than print the digest of `{}`. |
| `digest_contract_not_a_mapping` | The file parses to something other than a mapping. |
| `digest_contract_unsafe` | The file exceeds the safe-YAML limits (size, alias expansion). |
| `digest_contract_unreadable` | The file does not parse. |

All of them exit with code `1`.

### `fluid contract apply-suggestion`

Merge a suggestion file into a target contract. Each field in the file names its provenance (`ai`, `introspection`, `template` or `user`). A field with `ai` provenance that lands on a safety-critical path is rejected, and you can accept only the provenance kinds you trust.

```bash
fluid contract apply-suggestion contract.suggested.json \
  --target contract.fluid.yaml \
  --accept-provenance ai user \
  --out contract.next.fluid.yaml
```

The suggestion file is JSON. YAML is not read.

```json
{
  "contract_id": "gold.customer.analytics_360_v1",
  "fields": [
    {
      "path": "description",
      "value": "Customer 360 for the CRM team.",
      "provenance": "ai",
      "rationale": "Drafted from the column names"
    },
    {
      "path": "metadata.owner.team",
      "value": "crm-analytics",
      "provenance": "user"
    },
    {
      "path": "exposes[0].contract.schema[0].description",
      "value": "Stable customer key",
      "provenance": "introspection"
    }
  ]
}
```

`path` is dotted, with `[i]` for a list index (`builds[0].properties.source.streams[1]`). A missing path is created. `provenance` defaults to `ai`; `rationale` is a one-line note for the reviewer.

| Option | Description |
| --- | --- |
| `<suggestion-file>` | Required. Path to the suggestion JSON. |
| `--target <path>` | Required. The contract to merge into, YAML or JSON. |
| `--accept-provenance <list>` | Space-separated provenance kinds to apply: `ai`, `introspection`, `template`, `user`. Default: all. |
| `--out <path>` | Write here instead of overwriting `--target`. |

Without `--out`, the command overwrites `--target` after copying it to `<target>.bak` (`contract.fluid.yaml.bak`). A YAML target is rewritten with `yaml.safe_dump`, which drops comments; key order is kept. In the run above, the two header comment lines of the contract were gone from `contract.next.fluid.yaml`.

#### Paths an `ai` field cannot touch

An `ai` field on any of these paths fails the whole merge with `ai_guardrail_violation` and exit code `1`, and nothing is written:

- `builds[].properties.source.connection`, including `secretRef`
- `builds[].properties.airbyte.deployment.auth`, including `secretRef`
- `exposes[].contract.schema`
- `sovereignty`
- `builds[].properties.airbyte.image_signature`, `builds[].properties.debezium.image_signature` and `builds[].properties.kafka-connect.image_signature`
- `builds[].properties.cost.budget`

```text
AI-mode guardrail violations:
  sovereignty.jurisdiction: AI provenance is not allowed on safety-critical fields (connection details, secrets, sovereignty, image signatures, cost budgets). Source this from introspection or a human-authored template.
```

*(since 0.56.0, [forge-cli #1568](https://github.com/Agenticstiger/forge-cli/pull/1568))* A contract that declares `image_signature` is refused by `fluid validate`, `fluid plan` and `fluid apply`, whoever wrote it. See [`fluid validate`](./validate.md#declarations-refused-since-0-56-0).

The check is on the field's declared provenance. The same path with `introspection`, `template` or `user` provenance is applied. `metadata.classification` and `policy.*` are not on the list, so an `ai` field can change them; review those in the diff.

The guardrail check runs on every field in the file before `--accept-provenance` filters anything, so an `ai` field on a blocked path fails the merge even if you accept only `user`. The closing `Merged N field(s)` line counts every field in the file, including the ones the filter skipped.

No `fluid` command writes suggestion files in 0.18.1: `fluid init --discover` and `fluid forge --refine` do not produce them. The file is yours to write, or a tool's.

### `fluid contract migrate-product-type`

Walk `**/*.fluid.yaml` under a root and fill in the missing twin of `metadata.layer` / `metadata.productType`.

```bash
# Dry run: list what is incomplete, exit 1 if any contract needs changes
fluid contract migrate-product-type --root . --check

# Rewrite in place
fluid contract migrate-product-type --root . --write

# Walk a different directory, skip the prompt
fluid contract migrate-product-type --root ./products --write --yes
```

```text
  ✏️  .../a/x.fluid.yaml: would write layer=Bronze productType=SDP (was layer=Bronze productType=<unset>)
Scanned 1 contract(s) under .../a: 1 would be rewritten, 0 already complete, 0 still missing both twins.
❌ 1 contract(s) need migration; re-run with --write to apply or fix metadata by hand.
```

| Option | Description |
| --- | --- |
| `--root <path>` | Directory to walk. Default: the current directory. Skips `.git`, `__pycache__`, `node_modules`, `.venv` and `venv`. |
| `--check` | Exit `1` if any contract still needs migration or has neither field. |
| `--write` | Rewrite files in place. Without it the command is a dry run. |
| `-y`, `--yes` | Skip the confirmation before `--write` rewrites files. Required without a terminal; ignored without `--write`. |

`--write` re-serialises each changed file with `yaml.safe_dump`: key order is kept, but comments and quoting are dropped. A file with `# keep me` as its first line lost it in the run above. Commit before you run it, and review the diff.

#### Equivalence axiom

| Set on contract | Filled in |
| --- | --- |
| `layer: Bronze` | `productType: SDP` |
| `layer: Silver` | `productType: ADP` |
| `layer: Gold` | `productType: CDP` |
| `productType: SDP` | `layer: Bronze` |
| `productType: ADP` | `layer: Silver` |
| `productType: CDP` | `layer: Gold` |
| `layer: Platinum` | (no productType; Platinum is medallion-only) |

A contract with neither field set is counted as "still missing both twins" and left alone.

::: warning Conflicting twins crash the command
If both fields are set and disagree (`layer: Bronze` with `productType: CDP`), the command should name the contract. As of 0.18.1 it stops with `Unexpected error: metadata.layer='Bronze' and metadata.productType='CDP' are inconsistent`, `CLI unhandled exception` and exit code `2`, and it does not say which file. Fix the contract by hand; [`fluid validate`](./validate.md) reports the conflict per file.
:::

### `fluid contract upgrade`

*(since 0.60.0, not released yet)* Move a contract from FLUID 0.7.7 to the newest preview that this
`data-product-forge` bundles, today `0.8.0-preview.1`. A preview is not for production: see
[Try FLUID 0.8.0](../try-fluid-0.8.0.md).

```bash
fluid contract upgrade contract.fluid.yaml            # show the change
fluid contract upgrade contract.fluid.yaml --write    # change the files
fluid contract upgrade contract.fluid.yaml --out new.fluid.yaml
```

| Option | Description |
| --- | --- |
| `--write` | Change the contract, and the overlays and `$ref` files that hold a part. |
| `--out <file>` | Write the new contract to this file, which must not exist. |

Without one of them, the change is shown as a diff and nothing is written.

**What it moves.** Every part of 0.7.7 that is a tool's moves into its
[Forge extension](../advanced/forge-extensions.md#the-parts-their-extensions-and-places): the rules
about data; streams, mappings, Spark and Kafka settings; alerts, Airflow settings, table upkeep and
compute classes; the rules for releases, the audience and clearance of a consumer and the masks that
distort; placeholders; data profiles; and outside producers. It sets `fluidVersion`, and writes
`requiredExtensions` with the names that have to be there. Where an environment needs another list
than the contract, its overlay file gets the whole list. It changes the contract, its `$ref` files and
its overlays. An object that the move leaves empty goes with it.

**What it keeps.** It changes the text in place, and keeps the other bytes and the comments. Where a
part cannot be moved as text, its object is written anew, or the whole file where that is not enough,
and the command names it and each comment that was not kept:

```text
contract.fluid.yaml: written anew, its layout is not kept: the part at /exposes/0/contract/schema/2
```

**What it never writes.** A new file is written only if the new files say what the old ones said, for
the base, for every overlay and for every environment of the `environments` block, and pass the
checks of the new version as the old ones pass those of 0.7.7. No environment loses a mask or a clearance by the move: where an overlay
could not say the same afterwards, the command names the place and writes nothing. It does the same
for a part that cannot move as it stands, such as the life cycles of two entities with one name.

Take a contract of a library with an identifier format, an invariant and a condition rule. The whole
file, [before and after](../advanced/forge-extensions.md#an-example-before-and-after), is on the
extensions page.

```bash
fluid contract upgrade contract.fluid.yaml --write
```

```text
fluidVersion 0.7.7 -> 0.8.0-preview.1
Parts that move into an extension:
   /exposes/0/contract/schema/1/identifierFormat -> /exposes/0/contract/schema/1/extensions/io.github.agenticstiger.forge.data-rules/identifierFormat
   /exposes/0/contract/invariants -> /exposes/0/extensions/io.github.agenticstiger.forge.data-rules/invariants
   /exposes/0/contract/dq/rules/0 -> /exposes/0/extensions/io.github.agenticstiger.forge.data-rules/conditions/0
Written: contract.fluid.yaml
contract_upgrade_complete
```

Run it again and it says `contract.fluid.yaml is already on fluidVersion 0.8.0-preview.1; nothing to
change.`

**The `environments` block.** 0.7.7 passes over it, and 0.8.0 applies it
([how](../concepts/environments-and-overlays.md#from-fluid-0-8-on)). The command says what changes
with each `--env`, for example:

```text
0.7.7 passes over the environments block of a contract, and 0.8.0-preview.1 applies it. So these change too:
   --env prod: /exposes/0/binding/location/path
```

**Overlays and other contracts in the folder.** An overlay, or a `$ref` file, that holds a part is
changed with the contract, and listed as `Written: overlays/prod.yaml`. A contract beside it under a
bare name, such as `cards.yaml` beside `loans.yaml`, is left alone: upgrade it by a call of its own.
One named `<contract>.<env>.yaml` with the same `id` is upgraded with the contract, and only when that
is right for it by itself too. With another `id` it is left alone, and so are the overlays under its
name.

Forge's own files beside a contract, `fluid.workspace.yaml`, `fluid.compute.yaml` and
`fluid.config.yaml`, are never an environment. A bare `<env>.yaml` that holds parts of a contract, and
with which the contract is not valid today, is left alone and named:

```text
Left alone: prod.yaml is read by --env prod, and the contract is not valid with it today (exposes[1]: 'kind' is a required property), so it is taken for no environment. If you meant it as one, repair it
```

**What stops it.** Nothing is written, and the exit code is `1`:

- a part that cannot move as it stands, such as an Airflow task runner of the whole contract:

  ```text
  Not upgraded: no extension of Forge can take these parts as they stand:
     /orchestration/airflow/taskRunner: a task runner is not read at the contract: it is a field of a build, builds[].extensions.io.github.agenticstiger.forge.operations.airflow.taskRunner
  The contract stays on fluidVersion 0.7.7 until they are changed. Nothing was written.
  ```

  The same holds where an overlay could not say the same mask or clearance afterwards, and for a part
  that stands behind a pointer into a file, such as `$ref: f.yaml#/defs/columns`:

  ```text
  Not upgraded: the new contract would not say the same as the old one: first difference at /exposes/0/contract/schema/1/placeholders, written in f.yaml. Move that part by hand. Nothing was written.
  ```

- a contract before 0.7.7, or one that already holds a Forge extension:

  ```text
  Not upgraded: the contract is on fluidVersion 0.7.6. Move it to 0.7.7 first: set fluidVersion: 0.7.7, then run fluid validate. Nothing was written.
  ```

- an environment that does not compose, such as an entry for an output that the contract does not
  have:

  ```text
  Not upgraded: 0.8.0-preview.1 applies the environments block of the contract, which 0.7.7 passes over, and that would stop: '/environments/prod/exposes/0' names the output 'returns', and the contract has none of that name (it has loans). ...
  ```

- a `$ref` file or an overlay that would be written and that another contract below the folder reads
  too:

  ```text
  Not upgraded: these files have to change and belong to another contract too:
     columns.yaml is read by holds.fluid.yaml
  That contract would stop working. Give loans.fluid.yaml a copy of its own of columns.yaml first, then upgrade it. Nothing was written.
  ```

  A contract in another folder that reads a changed file is not looked for, and the command says so.
  Upgrade it too.

**Before you upgrade a contract**, upgrade every machine and pipeline that reads it. 0.59.0 passes
`fluid validate` on an upgraded contract whose only extension is that of the rules about data, and
runs none of them. To make such a version refuse the contract, write
`requiredExtensions: [io.github.agenticstiger.forge.data-rules]` at the top. To go back, restore the
files from version control.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | The subcommand succeeded. |
| `1` | User error (missing file, bad suggestion, guardrail violation, empty contract), `migrate-product-type --check` found contracts that need migration, or `upgrade` did not upgrade. |
| `2` | `migrate-product-type` met a contract whose `layer` and `productType` disagree (an unhandled exception), or an argument error. |

## See also

- [Product Types — SDP, ADP, CDP](/forge_docs/data-products/product-type.html) — the vocabulary the migrator normalizes
- [`fluid split`](./split.md) and [`fluid bundle`](./bundle.md) — convert between a flat contract and a fragment layout; [Contract fragments](../concepts/fragments.md#digests) explains the digests of a fragment layout
- [Federated upstreams](../concepts/federation.md#the-pin) — where `upstreamDigest` is pinned and checked
- [`fluid apply`](./apply.md) — checks `upstreamDigest` pins before it applies
- [`fluid validate`](./validate.md) — reports inconsistent contracts the migrator cannot fix
