---
title: Masking that keeps a column's type
description: The scale, shift and permute masking strategies move numbers, dates and levels while the column keeps its type and the contract's rules still hold. The secret, families, bands, fluid mask, what they protect against, and the fluid verify limit.
---

# Masking that keeps a column's type

*(since 0.60.0, not released yet)* In a 0.8.0 contract, the masks `scale`, `shift` and `permute`,
`contributorKey`, `perturbation` and `sensitiveSums` stand in the output's extension `io.github.agenticstiger.forge.privacy`. See
[Forge's parts in a 0.8.0 contract](../advanced/forge-extensions.md).

*(since 0.46.0, schema 0.7.7)*

The string strategies of [`policy.privacy.masking`](./governance-policy.md#masking-policy-privacy-masking) (`hash`, `mask`, `tokenize` and `encrypt`) land a string, whatever the column was. Three more strategies, `scale`, `shift` and `permute`, keep the column's type:

| Strategy | What it does | Column types |
| --- | --- | --- |
| `scale` | Multiplies a number by a factor drawn from a secret and rounds the result to the column's scale. By default the factor moves a value by 5 % to 15 % before rounding. | An integer, a decimal of at most 28 digits or a float |
| `shift` | Moves a date or a timestamp without a time zone by a whole number of days drawn from the secret. By default every date moves by 3 to 60 days. | A date, a timestamp without a time zone |
| `permute` | Relabels the column's declared levels with a permutation drawn from the secret. | A column with at least three declared levels: an `enum(...)` type or a `validationRules` enum |

A masked `fee` is still a `decimal(8,2)`, a masked `visit_date` is still a `date`, and a masked `plan` is still one of the plans the contract declares. A contract's [rules about valid data](./data-rules.md) keep their meaning on the masked records, because a column a rule ties to a distorted one is recomputed, and the columns a rule relates move together (see [Families](#families)).

The fields on this page need `fluidVersion: "0.7.7"`. A 0.7.6 or older contract that sets one of them fails `fluid validate`. See [Schema 0.7.7](../reference/contract-0.7.7.md).

## A small example

A gym keeps one row per visit. This contract declares a fee, a date and a plan, one invariant that the fee is positive, and one rule for each strategy. Every rule names a `family`, and `member_id` is the contributor key (both are explained below).

```yaml
fluidVersion: "0.7.7"
kind: DataProduct
id: gym.visits
name: Gym visits
version: 1.0.0
metadata:
  layer: Silver
  owner:
    team: gym-data
exposes:
  - exposeId: visits
    version: 1.0.0
    kind: table
    binding:
      platform: local
      format: parquet
      location:
        path: runtime/out/visits.parquet
    contract:
      schema:
        - name: visit_id
          type: string
        - name: member_id
          type: string
        - name: plan
          type: enum('basic', 'plus', 'premium')
        - name: fee
          type: decimal(8,2)
        - name: visit_date
          type: date
      invariants:
        - id: fee_positive
          check: fee > 0
    policy:
      privacy:
        contributorKey: [member_id]
        masking:
          - column: fee
            strategy: scale
            params:
              family: money
          - column: visit_date
            strategy: shift
            params:
              family: calendar
          - column: plan
            strategy: permute
            params:
              family: tiers
```

`fluid validate` accepts it and says what the three strategies cannot do:

```text
✅ Valid FLUID contract (schema v0.7.7)
Validation completed in 0.020s

Validation Notes:
=================
 1. exposes[visits].policy.privacy.masking: permute, scale, shift protects against casual reading, not against analysis of structured data: values in whole thousands reveal a scale factor, calendar patterns reveal a shift, and level frequencies invert a permute; a contributorKey and a wider band make scale and shift stronger, and permute has neither
```

The records to mask are a Parquet file named after the expose, `records/visits.parquet`, with six visits by three members:

```text
visit_id member_id    plan  fee visit_date
      v1        m1   basic 30.0 2026-03-02
      v2        m1   basic 30.0 2026-03-09
      v3        m2    plus 45.5 2026-03-03
      v4        m2    plus 45.5 2026-03-10
      v5        m3 premium 80.0 2026-03-04
      v6        m3 premium 80.0 2026-03-11
```

Set a secret and mask them:

```bash
export FLUID_DISTORTION_SECRET="$(openssl rand -base64 32)"
fluid mask contract.fluid.yaml --in records --out masked
```

```text
mask: wrote 1 expose(s) to masked
  visits: 6 row(s), 3 column(s) treated
  rules: 1 held on input and result, 0 already failing on the input, 0 not
measured
```

`masked/visits.parquet` has the same five columns with the same types (`DECIMAL(8,2)` for `fee`, `DATE` for `visit_date`, read back with DuckDB), and the values moved:

```text
visit_id member_id    plan   fee visit_date
      v1        m1 premium 27.95 2026-04-15
      v2        m1 premium 27.95 2026-04-22
      v3        m2    plus 47.98 2026-02-22
      v4        m2    plus 47.98 2026-03-01
      v5        m3   basic 74.51 2026-04-19
      v6        m3   basic 74.51 2026-04-26
```

Your numbers differ, because they come from your secret. Three things in this output follow from the rules:

- Each member has their own factor and their own offset, because of the contributor key. Both of member `m1`'s visits went from 30.00 to 27.95 and 44 days later, so a member's trend over time survives while their level is hidden. Member `m2` moved by +5.5 % and 9 days earlier.
- The two dates of a member are still seven days apart, and `fee_positive` still holds. `fluid mask` measured the rule on the input and on the result, and reports it as held on both.
- `plan` was relabelled as a whole: every `basic` became `premium` and every `premium` became `basic`. A level that maps to itself (here `plus`) is allowed, but the permutation as a whole is never the identity.

`masking.json` in the output directory records what was applied: the strategy, the column and the family of each rule, and for each `scale` column how many non-null values came back unchanged.

```json
{
  "exposes": {
    "visits": {
      "columns": [
        {
          "column": "visits.fee",
          "family": "money",
          "kind": "scale",
          "unchanged": 0
        },
        {
          "column": "visits.plan",
          "family": "tiers",
          "kind": "permute"
        },
        {
          "column": "visits.visit_date",
          "family": "calendar",
          "kind": "shift"
        }
      ],
      "rows": 6
    }
  },
  "rules": {
    "alreadyFailing": [],
    "checked": 1,
    "held": [
      "fee_positive"
    ],
    "notMeasured": []
  }
}
```

## What each strategy does

**`scale`.** A value whose change is below the column's rounding unit stays as it is, which happens to small integers: 3 scaled by 7 % is still 3 in an integer column. A percentage has at most seven decimal places, since a factor is held to nine, and a finer bound is refused.

**`shift`.** When any date or timestamp column of an expose is shifted, every one of that expose is, by the same offset, so every interval within the expose survives. With `policy.privacy.contributorKey`, each contributor has their own offset. A timestamp with a time zone is refused, because its local clock would show the offset: land it as a timestamp. A date that would leave the years 1 to 9999 is refused too.

**`permute`.** The levels come from the type (`enum('basic', 'plus', 'premium')`) or from a `validationRules` enum. A draw that leaves every level where it was is replaced by the next draw. A column with fewer than three levels is refused, since two levels have one permutation that moves both and it is known without the key, and so is an enum that reads as different lists at commas and at pipes. The refusal names the column and never a level. `fluid validate` shows a note, naming the column, for such a column ahead of the run that would refuse it. A `permute` has no band and no contributor key.

**Columns a rule ties to a distorted one.** A column a `derive` or an equality `check` (`column = expression`) ties to a distorted column is recomputed from the distorted inputs, so a derived total still follows its inputs and a summary still sums its rows. A `check`, `when` or summary `filter` that relates a distorted column to another column of its class that is neither distorted nor recomputed refuses the run before any write, and so does a `permute` column that a rule compares by order or with a text literal.

## The secret

A distortion draws every parameter from a secret, which is never in the contract. It reads the secret from one of two places:

| Where | How to name it |
| --- | --- |
| An environment variable | `FLUID_DISTORTION_SECRET` by default, or the variable `params.secretEnv` names, which must be `FLUID_DISTORTION_` and then upper case letters, digits and `_` (1 to 100 characters), such as `FLUID_DISTORTION_GYM`. |
| The OS keyring | `params.secretKeyring` names an entry of the `fluid-cli` keyring service, and the entry must be named `distortion.<name>` (for example `distortion.gym`). |

`secretEnv` and `secretKeyring` are not allowed together on one rule. The secret must be at least 32 bytes, and it is stretched with scrypt before any parameter is derived. A secret that is unset, empty or too short refuses the run, and `fluid mask` refuses without it:

```text
CLI command error
❌ mask_rule_refused  [ERR_MASK_RULE_REFUSED]
  detail: the distortion secret in environment variable FLUID_DISTORTION_SECRET is unset, empty or shorter than the 32 bytes required. Set it where the run reads it (python -c "import secrets; print(secrets.token_urlsafe(32))" makes one); it never goes in the contract.
```

The keyring also holds stored credentials, so `params.secretKeyring` accepts only an entry named `distortion.<name>`. The schema refuses any other entry, and so does the rule reader. The refusal names the field and never the entry.

The environment variable is held to a name of its own kind. *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* `params.secretEnv` must match `^FLUID_DISTORTION_[A-Z0-9_]{1,100}$`, and the default `FLUID_DISTORTION_SECRET` does. Any other name, such as an operator's cloud key or a token, is refused by the schema, by `fluid validate` and when a landing reads the rule, by field only: the name is never repeated. A contract that someone else wrote can no longer key a distortion on a credential in your environment. Through 0.46.0 the rule took any upper-case name. The variable's name is not part of the key derivation, only the secret's bytes are, so renaming a variable keeps the distorted values as they were. A renamed contract has another digest, so make a saved plan again.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* The secret is read only from the operator's own environment. `FLUID_DISTORTION_SECRET` and every `FLUID_DISTORTION_*` name are protected like `FLUID_ACTOR_*`: `fluid apply`, `fluid verify` and `fluid publish` skip them in a project's `.env` with the one-time warning, which names the file and says to export the variable. Move the secret from `.env` to the shell, CI, the secrets file named by `FLUID_SECRETS_FILE`, or a `distortion.` keyring entry (`secretKeyring`). The value is the same, so the output does not change. `fluid profile` reads the shell and the keyring only, and its help says so.

A contract's `{{ env.NAME }}` does not render a `FLUID_DISTORTION_*` or `FLUID_PII_*` variable, whatever its last word: they are the operator's masking and distortion secrets. The placeholder stays as written, with the existing warning.

With `secretEnv: MY_CLOUD_KEY_TEST` on the `fee` rule of the example above, `fluid validate` refuses the contract and repeats the name in neither message:

```text
❌ Invalid FLUID contract (2 error(s)) (schema v0.7.7)

Validation Errors:
==================
 1. exposes[0].policy.privacy.masking[0].params.secretEnv: does not match '^FLUID_DISTORTION_[A-Z0-9_]{1,100}$' (value not shown)
 2. exposes[visits].policy.privacy.masking: params.secretEnv for column 'fee' must be the NAME of an environment variable that starts with 'FLUID_DISTORTION_' (then upper case letters, digits and _, 1 to 100 characters), not a secret and not the name of any other credential; the name given is not repeated here
```

The contract's product `id` enters the key of every family, so two products with different ids that share a secret draw different parameters. A distortion refuses a contract whose `id` is missing, empty or not a string. The id is NFC-normalised, so changing its case or spelling re-keys every parameter, and two products that state the same id share their parameters by design.

## Families

Columns that the contract's rules relate share one parameter, so a derived total still follows its inputs, a summary still sums its rows and every date order holds. `params.family` names a family, which joins columns that no rule relates. Two names in one already-related family are refused, and the columns of one family state one band.

Name your families. A family left without a `params.family` takes its key from its smallest distorted column, so a rule added or removed elsewhere in the contract can change that column and, with it, the family's parameters. A named family keeps its parameters across edits of the contract. `fluid validate` warns once per distortion rule without `params.family`, and under `--strict` that warning fails validation.

A family name starts with a letter and has letters, digits and underscores, at most 63 characters.

## Bands and contributors

The default band is 5 % to 15 % for `scale` and 3 to 60 days for `shift`. Four params change it:

| Param | Strategy | Allowed |
| --- | --- | --- |
| `minPercent` | `scale` | 5 to 99 |
| `maxPercent` | `scale` | 15 up to, not including, 100 |
| `minDays` | `shift` | 3 to 3649 |
| `maxDays` | `shift` | 60 to 3650 |

A band may widen and never narrow: the defaults are also the floors, and the spread, `maxPercent` minus `minPercent`, is at least 10 percentage points, and `maxDays` minus `minDays` is at least 57 days. `fluid validate` reports a band that narrows the default one.

`policy.privacy.contributorKey` lists the columns of an expose (one to eight) that name the party a record belongs to. A `scale` rule then draws one factor per contributor, and a `shift` rule one offset per contributor, so every record of a contributor moves the same way. A `permute` has neither a band nor a contributor key.

A wider band and a contributor key make `scale` and `shift` stronger against the analysis described under [What it protects against](#what-it-protects-against).

## Masking records you already hold

`fluid mask` applies every masking rule of a contract to records you hold, with no landing:

```bash
fluid mask CONTRACT --in DIR --out DIR [--expose X]
```

- `--in` is a directory of record files named after the exposes, and `--out` is the directory the masked records go to. `--out` may use a backslash as a separator.
- It measures the contract's rules before and after, and refuses the write, naming a rule, when a rule that held on the input fails on the result.
- It writes `masking.json` beside the records, lists every rule it applied, and lists the rules it could not measure with their reason.
- It also writes every expose that a distortion forces it to write (a summary's rows or total, the exposes of a shared family), with its whole masking policy.
- It prints counts to the console. How many non-null values of a scaled column came back unchanged is a count per column and appears only in `masking.json` and in the output of `--json`.
- `--expose X` masks that expose alone. Without it, `fluid mask` masks every expose that has a rule. `--expose` is repeatable.

An expose with no masking rule that no distortion recomputes or relates to a distorted column would be copied as it was and could pass for masked records. `--expose X` refuses it, with exit status 1, before any record is read or written:

```text
CLI command error
❌ mask_no_rules  [ERR_MASK_NO_RULES]
  detail: expose classes declares no masking rule, so masking it would write its records unchanged
  next: name an expose that has a masking rule
```

Name an expose that declares a rule, or leave `--expose` out.

*(since 0.60.0, not released yet)* In a 0.8.0 contract, a member of `params` that `scale`, `shift` or
`permute` does not have, such as `salt` or `maxFactor`, is refused by the schema of the extension. The
schema of 0.7.7 takes it, and there only `fluid validate` and a landing refuse it.

## At landing

The DuckDB runner applies the same rules when it lands data, and refuses what it cannot keep equal one expose at a time.

- A landing reads the secret of, and plans, only the families that touch the expose it writes.
- It measures the expose's own rules on the source and on the distorted records before the first file is written, and fails the run when a row bound for the dead-letter queue cannot be distorted.
- A landing with several streams describes every stream before the first one lands, so a column that a rule cannot take refuses the run before any file is written.
- No engine message that could hold a distorted value goes into the run record. A run records the strategy, the column and the family, and never a factor, an offset, a permutation or the secret. The redaction of logs and run records also masks `distortion_key` and `distortionKey`. *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* The local, GCP and AWS provider loggers mask them too, as an assignment, a JSON member or a YAML line (the shared redactor and the Snowflake logger already did). A masked JSON member keeps its quotes, so the logged line still parses.
- The run record carries a `masking` section only when masked output was written, for every masking strategy. *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* It is recorded once a stream's masked write, or a masked dead-letter row, has landed, whatever a later step makes of the stream. Through 0.46.0 a stream whose masked file was written and that then failed (the cursor could not be saved, say) counted as not written and left the section out. A landing refused before anything was written still records no `masking` section.
- A local, non-partitioned file is written to a hidden temporary file, `.<file>.<token>.fluid-append`, beside the target and renamed over it, so a failed write leaves the previous file whole. A run killed during a full refresh leaves a hidden `.<file>.<run>.fluid-append` beside the target: delete it. A later incremental append removes such a file once it is a day old; in 0.46.0 a full refresh does not. *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))* A full refresh removes such a file once it is a day old too. A temp younger than a day is kept, since a run still writing may own it. Only a regular file of that exact name shape beside this target is removed: another target's temp, a symbolic link, a directory and a file of another shape are left as they are. A landing path that is a symbolic link is replaced by a regular file, and the file the link pointed to is left as it was.

## Keys that differ only in case

*(since 0.60.0, not released yet)* Where the contract masks or restricts a column, keys of a source that
differ only in case are one column, for contracts of every version. A `duckdb` build takes the first one
and leaves the others out: of `mail` and `Mail` in the records of a JSON source, in the header of a CSV
file, in a Parquet file or in a Postgres table, `mail` lands. This holds for the rules of every output of
the build, and for the rows that a quality gate rejects. A name that a header has twice counts as well.
DuckDB calls the second one `Mail_1`:

```text
duckdb.columns.another_spelling stream=members column 'Mail_1': left out. It is another spelling of a column that the contract masks or restricts, or cannot be told from one. Keys that differ only in case are one column, of which the first one is taken. Write the key in one way in the source, or give this column a rule of its own.
```

A source can have a column of that name too, which lands: the build asks each header, each schema or
every record for it, and where that cannot be read, leaves the column out and names it. `Mail_1` also
lands where the contract gives it a rule of its own.

Where each record lands as a whole in a column `json`, such as with more than 200 keys, and the contract
has no rule for that column, the keys that it masks or restricts are left out of it, in any spelling:

```text
duckdb.json.keys_left_out stream=members: a record lands in one column 'json', without the keys that the contract masks or restricts.
```

A record that is no object and holds such a key, such as in a list, stops the load. A mask still needs a
column of its name.

An incremental load adds rows to a file as it is. Where the file has a column from an earlier run that
can be another spelling, the run says so. A run with `mode: full_refresh` writes the file without it.
Partitions, tables, files in a bucket and the keys inside of a column `json` are not looked at for it.

```text
duckdb.columns.stay_in_the_file stream=members column 'mail_1': the file has it from an earlier run and keeps it. It can be another spelling of a column that the contract masks or restricts. A run with mode full_refresh writes the file without it.
```

## What a distortion refuses

A distortion refuses, before any write, what it cannot keep safe:

- A copy of one fact that does not move with its original or holds another kind of value: a relationship's shared column, key pair or `asOf` column, or a shared attribute.
- A landing whose rule reads another expose and is not a plain column set against a plain column of one family. `fluid mask` measures such a rule.
- A scaled pair compared other than by `<=`, `>=` or `=`, or declared with two types. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A copy declared `FLOAT(p)` is classed by the width the engine stores: 32 bits for `p` up to 24 and 64 bits above, as the SQL standard and DuckDB read it. A `FLOAT` copy and a `FLOAT(53)` copy of one fact are two types, and `FLOAT(53)` and `DOUBLE` are one. `real`, `float4`, `float8` and `double precision` are unchanged.
- A column recomputed from a distorted one that is set against a column that does not move.
- A dead-letter row it cannot distort, a shifted date outside years 1 to 9999, and a `shift` of a timestamp with a time zone.
- A rule over an expose a distortion touches that the contract SQL cannot parse, for example a derived column that uses a function the dialect lacks. The refusal names the expose and the rule, and comes before any read or write, instead of releasing the derived column unmoved beside the column it is derived from.
- An unreadable input gives a message without engine text.

## What it protects against

These strategies protect against casual reading, not against analysis of structured data. Each family holds one keyed constant, and what survives is what a reader can use:

- **`scale`.** Values in whole thousands reveal the factor, and every ratio within a family survives. In the example above, a reader who knows one original fee of member `m1`, 30.00, divides the 27.95 beside it and reads `m1`'s factor.
- **`shift`.** Calendar patterns, such as month ends and business days, reveal the offset, and every interval within an expose survives.
- **`permute`.** Level frequencies survive, so the frequency rank inverts it. A `permute` is no stronger than its levels are many and evenly used.

A contributor key and a wider band make `scale` and `shift` stronger. A `permute` has neither. If the reader you worry about is an analyst with other data to compare against, these strategies are not enough.

## Checking with verify

`fluid verify` checks the values of a `permute` column against its declared levels, and counts the values that are not one. It cannot check a `scale` or a `shift` column from the data, because no value keeps a shape that shows the rule was applied, so it reports those columns as not checkable instead of a pass, and counts a masking dimension of only such columns apart from a match. The run record of the landing says whether a rule was applied. The console names each such rule: see [Masking rules that cannot be checked](../cli/verify.md#masking-rules-that-cannot-be-checked).

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `fluid verify --strict` and `--fail-on-warning` pass an expose with a `scale`, `shift` or `permute` rule when a run record that this machine wrote vouches for the file. The DuckDB runner records the SHA-256 and size of each local file it landed under such a rule (`facets.landed.files`) and signs the record with this machine's key. The rule counts as applied when a run that succeeded and replaced the file (`full_refresh`) lists the file with its current digest and size, names the expose, and lists the rule's column with its strategy. This is `fluid verify contract.fluid.yaml --strict --expose visits` on a file that a landing wrote under a `scale` rule, which exits with status 0:

```text
   🔍 Dimension 2: Masking
      ✅ PASS - applied at landing, as the run record of the landing says for this file: fee (scale)
```

In the report the rule has `status: pass` and an `evidence` object (`source`, `run_id`), and the expose counts under `match`. The record is evidence that forge wrote that file, not proof against someone who can edit both. It names a rule's strategy and column, not its parameters or its secret.

Still not checkable, so `--strict` still fails them: a missing record, a record that another machine or an earlier release wrote or that was edited or copied in, a file changed after landing, an unmasked copy, an `append` run's record, and a table that is not a local file (an object store, BigQuery, Athena). `verify` says once per run that it found a record it does not use. This is the output of a file that was never masked, with no record, under `--strict`, which exits with status 1:

```text
❌ --strict: 3 masking rule(s) cannot be checked from the data (visits.fee
(scale), visits.visit_date (shift), visits.plan (permute)); a file that was
never masked would pass them. Check the run record of the landing, or pass
--warn-only if the rule is expected to stay unchecked (in a generated pipeline,
which passes no --warn-only, set VERIFY_STRICT=false).
```

Rebuild once on the machine that runs `verify`, so the record carries the check. When the build and `verify` run in separate jobs, containers or pods, both need the same persisted `FLUID_USER_HOME`, or the check never holds. After that, `--warn-only` and `VERIFY_STRICT=false` are no longer needed for these rules. For the cases that still fail:

| Where | Switch | What it also relaxes |
| --- | --- | --- |
| A generated pipeline | `VERIFY_STRICT=false` | It runs the stage without `--strict`, so critical drift, verification errors and a run that verified nothing stop failing it too. |
| A direct call | `--warn-only` | It keeps `--strict` but downgrades this failure, the nothing-verified failure, and the drift, freshness and reconcile failures to warnings. The same call exits 0 and prints `--warn-only: 3 masking rule(s) cannot be checked from the data ... Not failing the build.` |

The MCP output-port gateway drops every column a masking rule names, whatever its strategy, from what it serves.

## Known issues

These are the issues of 0.48.0 that touch masking. The rest are in [Changes in 0.48.0](../upgrading.md#changes-in-0-48-0).

- **`fluid verify --strict` passes a `scale`, `shift` or `permute` rule only where a run record that this machine wrote vouches for the file.** A missing record, one that another machine or an earlier release wrote or that was edited or copied in, a file changed after landing, an unmasked copy, an append run's record, and a table that is not a local file still fail `--strict` and `--fail-on-warning`, in `fluid ship` stage 9 and in a generated pipeline too. The record names a rule's strategy and column, not its parameters or its secret, so a file landed under other settings of the same rule is not told apart. For the cases that fail, `--warn-only` on a direct call or `VERIFY_STRICT=false` in a pipeline get past the gate; each also relaxes other checks, as the table above lists.
- **`fluxsim init` of flux-sim-engine 0.16.0 refuses a 0.7.7 contract with fields its bundled schema does not have.** A `scale`, `shift` or `permute` masking rule, a consumer that states `audience` or `clearance`, `contributorKey` and `sensitiveSums` each fail the engine's 0.7.7 schema with `FLX-3105`, so a profile cannot go to the engine together with such a contract. The engine reads a profile of every tier and does not read its `confidentiality` block.

## Where to look next

- [Governance and policy](./governance-policy.md#masking-policy-privacy-masking): the string strategies and where masking sits among the other policies.
- [Rules about valid data](./data-rules.md): the rules that a distortion keeps true.
- [Changes in 0.46.0](../upgrading.md#changes-in-0-46-0): the upgrade notes for the three strategies, `fluid mask` and the `verify` gate.
- [Changes in 0.48.0](../upgrading.md#changes-in-0-48-0): the verify gate that a run record can pass, and where the distortion secret is read.
- [Changes in 0.47.0](../upgrading.md#changes-in-0-47-0): the variable name a secret may have, the check of masked columns on a local apply and the release tiers of `fluid profile`.
- [Schema 0.7.7](../reference/contract-0.7.7.md): every param, with its allowed values.
