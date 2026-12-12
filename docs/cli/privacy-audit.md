# `fluid privacy-audit`

*(since 0.45.0)* Check synthetic records against the records they were made from. The command runs where the records live and writes each check as an audit entry of a privacy statement: its tool, metric, value, threshold, `passesWhen` and result. A value is rounded to three places in the direction that can only make the check stricter.

```bash
fluid privacy-audit contract.fluid.yaml --source real.csv --synthetic synth.csv \
  --holdout holdout.csv --out audits.json
```

The audit needs a contract that declares the expose, the records the profile was released from (`--source`, the training set), and the synthetic records generated from that profile (`--synthetic`). A [`privacy` block](./profile.md#the-contract-s-privacy-block) in the contract is enforced.

## Syntax

```bash
fluid privacy-audit CONTRACT --source SOURCE --synthetic SYNTHETIC [--expose ID] [--holdout HOLDOUT | --without-holdout]
                    [--table NAME] [--related ROLE:EXPOSE=LOCATION]... [--out FILE] [--threshold CHECK=DECIMAL]... [--membership] [--env ENV]
```

| Argument | What it does |
|---|---|
| `CONTRACT` | The FLUID contract that declares the expose. |
| `--expose`, `--expose-id` | The expose to audit. Optional when the contract has one expose. |
| `--source` | The records the profile was released from, the training set: a `.ndjson`, `.jsonl`, `.csv` or `.parquet` file (a path or a `file://` URL), or a `postgres://`, `mysql://` or `sqlite:///` database URI. |
| `--synthetic` | The synthetic records generated from that profile, in the same forms. |
| `--holdout` | Real records of the same expose that the profile never read, at least a quarter as many as the training records. The nearest-record and membership checks compare against them. A run needs `--holdout` or `--without-holdout`. |
| `--without-holdout` | Run without holdout records. Only the exact match runs, and the report says the nearest-record and membership-inference checks were not run. |
| `--table` | The table of records read from a database, as `name` or `schema.name`: bare for every database, or `source=NAME` (the training records), `synthetic=NAME` or `holdout=NAME` for one of them. Each at most once. A related expose's table is `ROLE:EXPOSE=NAME`; a bare `--table` is never its table. |
| `--related ROLE:EXPOSE=LOCATION` | *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Records of an expose the contract links to its `privacy.unit` expose, for the `source` or `synthetic` role, written as `--source` is. Repeatable. The exact match then counts entities, not rows. See [Related tables](#related-tables). |
| `--out` | Where the audit entries go, as JSON. Default: `./<exposeId>.privacy-audit.json`. |
| `--threshold CHECK=DECIMAL` | The threshold of one check, a decimal from 0 to 1 with at most three decimal places: `exact-match`, `nearest-record` or `membership-inference`. One per check. A public choice, never taken from the records. |
| `--membership` | Also run SynthEval's membership inference check. It needs `--holdout` and the `[audit]` extra. |
| `--env` | An environment overlay to apply to the contract first. A contract with a `privacy` block refuses an overlay that changes it. |

## The checks

- **`exact-match`** (always). The share of synthetic rows equal to a row of the records on every column. Passes at most 0.01. A run without `--holdout` is refused unless `--without-holdout` says it is meant, and then only this check runs.
- **`nearest-record`** (with `--holdout`). The metric `closerToTrainingExcess`: how far the share of synthetic rows nearer to the records than to the holdout lies above the share independent rows give by chance. A tie counts for that share, and the distance is a Gower distance over the expose's columns. With `b` the training rows over the training and holdout rows, it is `(share - b) / (1 - b)`: about 0 for rows independent of both tables, 1 for copies of training rows, negative when they sit nearer the holdout. Passes at most 0.2, which is a share of 0.6 at equal sizes.
- **`membership-inference`** (with `--holdout` and `--membership`). SynthEval's membership inference check, its macro F1. Passes at most 0.6. It needs the `[audit]` extra, `pip install 'data-product-forge[audit]'` (SynthEval 1.7.3, pinned), and a missing extra is refused before any record is read.

The distance and membership checks read a sample of at most 20,000 rows of each table, each sampled on its own. Above 20,000 training rows the nearest-record check sees a sample of them, so it finds near copies of the sampled share only, while the exact match reads every row. The nearest-record check can take minutes at 20,000 rows. The sample is the same rows on every run over the same input in the same order with the same DuckDB version.

A boolean column reads `true`, `false`, `1` and `0` in any case as one level, a category is compared after Unicode composition, and a number is compared exactly (digits past the twenty-eighth count) and only as ASCII number text.

*(since 0.46.0)* A JSON-lines source is read as [`fluid profile`](./profile.md#numbers-in-a-json-lines-source) reads it: a number with a fraction or an exponent is read as the decimal it spells, and a column whose type states a scale takes its numbers at that scale. A value that is a number with a fraction, in a column the audit treats as a category, is refused, naming the column and the row and never the value, as a profile refuses it.

## Intervals and verdicts

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Each entry states a 95% interval and a verdict beside its figure. The entry gains two keys:

- **`interval`**: `level` (`0.95`), `method`, `low` and `high`, rounded outward.
- **`verdict`**: `passed` or `failed` when the whole interval lies on one side of the threshold, and `inconclusive` when it lies on both.

`result` and every earlier key keep their meaning, and the thresholds are unchanged. `result` is still that of the stated value alone.

| Check | Method (`interval.method`) |
|---|---|
| `exact-match` | The exact Clopper-Pearson interval of its share of synthetic rows (`clopper-pearson`). |
| `nearest-record` | A percentile bootstrap over the sampled synthetic rows, with a fixed public seed, so a rerun reads the same (`bootstrap-percentile`). |
| `membership-inference` | A Student t interval on the spread of SynthEval's five repeats (`student-t-4df`). When SynthEval reports no spread, the entry has no interval and no verdict. |

An interval covers the sampling of the synthetic rows, or the classifier's own randomness. It does not cover the sampling of the training and holdout records, or the 20,000-row cap. The width of an interval shows the size of a table only roughly. More synthetic rows narrow every interval, and a larger holdout narrows the distance checks.

A threshold set below what an interval of the table's size can reach can never be met. An exact-match threshold of 0 is one: its verdict is `inconclusive` and the run exits 3. Set the threshold the policy means.

The new keys are in the audits file only. A statement that flux-stats 0.16 builds from that file carries the seven earlier keys, with `result` as the stated value.

```text
exact-match: exactMatchShare 0 (passes when at most 0.01): passed
  95% interval 0 to 0.002 (clopper-pearson): passed
```

```json
{
  "interval": {"high": "0.002", "level": "0.95", "low": "0", "method": "clopper-pearson"},
  "metric": "exactMatchShare",
  "name": "exact-match",
  "passesWhen": "atMost",
  "result": "passed",
  "threshold": "0.01",
  "tool": {"name": "data-product-forge", "version": "0.49.0"},
  "value": "0",
  "verdict": "passed"
}
```

## Related tables

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A member's visits, a garden's plots: when the privacy unit spans several tables, rows are not the thing to count. With a `privacy.unit` in the contract, `--related ROLE:EXPOSE=LOCATION` gives the records of an expose whose `relationships[]` chain ends at the unit expose, for the `source` role and the `synthetic` role (the holdout records are compared by row). A database table is named with `--table ROLE:EXPOSE=NAME`.

```bash
fluid privacy-audit contract.fluid.yaml --source members.csv --synthetic members_synth.csv \
  --related source:visits=visits.csv --related synthetic:visits=visits_synth.csv \
  --without-holdout
```

- **The exact match counts entities, not rows.** One entity is a row of the unit expose, or every row sharing the value of `privacy.unit.key` when that is set, together with the related rows that reach it. A synthetic entity matches when its audited columns and the sorted audited columns of each related expose equal a training entity's.
- **Join columns are read to join and are not compared.** A run that passed on them may now fail.
- **The entry keeps its keys.** The figure, its interval and its verdict stay in the entry. The interval is over synthetic entities.
- **The distance checks stay on rows.** The nearest-record and membership-inference checks read the audited expose's own rows only, and the report says the related tables are not part of them.
- **The audited expose defaults to the unit expose** when `--related` is given.
- **Join keys are read as numbers only when plain.** A text key `007` and a text key `7` are two keys; `1`, `1.0` and `'1'` are one.
- **A `privacy.unit.key` alone changes the exact match.** Even without `--related`, a contract whose `privacy.unit` sets a `key` makes the exact match of the unit expose count entities grouped by that key. An audit of another expose stays by row. A run with no `--related` and no `unit.key` is unchanged.

Each related expose needs both roles, and the unit expose too, through `--source` and `--synthetic` when it is the audited expose. A refusal names the case before any record is read.

## Refusals

Every refusal comes before any record is read, except where a check needs the records, and names a column and a row, never a count of records.

| Event | When |
|---|---|
| `privacy_audit_holdout_too_small` | The holdout has fewer than a quarter as many rows as the training records. Hold out at least a fifth of the records, because the figure divides by `1 - b`. |
| `privacy_audit_synthetic_too_small` | Fewer than 1,000 synthetic rows, where chance alone could fail the check. |
| `privacy_audit_threshold_weaker_than_policy` | A `--threshold` above the check's default, in a contract with a `privacy` block. A lower one is taken. Without the block a threshold stays the operator's choice. |
| `privacy_audit_privacy_policy_overlay` | An `--env` overlay changes, adds or removes the contract's `privacy` block. |
| `privacy_audit_privacy_policy_invalid` | The `privacy` block cannot be enforced as written. |
| `privacy_audit_related_*` | *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `--related` or its table is not usable: `no_unit` (the contract has no `privacy.unit`), `not_related` (the expose has no relationship chain to the unit expose), `unit_missing` (the unit expose is not declared with columns), `unit_location_missing` (no location for the unit expose's records of a role), `role_unused` (the `holdout` role is not joined), `repeated` (a role and expose given twice), `incomplete` (a role of a related expose is not given), `chain_incomplete` (an expose on the chain to the unit is not given), `key_column_absent` (a join column is not declared, or not in the records) and `invalid` (not written `ROLE:EXPOSE=LOCATION`). |
| `privacy_audit_failed` | An unexpected error. It names the error's type only. |

The holdout is also refused when it is mostly the training records: its overlap with half of the training sample, less the training sample's own second half's overlap with that half, must not pass a quarter, so a table with few distinct rows is not refused for repeating itself. `--without-holdout` with a `holdout=` table or a threshold of a check that does not run is refused before any read.

## Exit codes

| Exit | Meaning |
|---|---|
| `0` | Every check that ran passed and no verdict is `inconclusive`. |
| `2` | A check failed. The file is still written: a failed check is stated. |
| `3` | *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* No check failed, but a verdict is `inconclusive`: the interval lies on both sides of the threshold, so the figure cannot say the check passed. The file is written. Before 0.48.0 this run exited 0. |
| `1` | A refusal. |

No row count, value or seed appears in the output, a log, an error or the file.
