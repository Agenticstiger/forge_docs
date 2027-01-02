---
title: fluid mask
description: Apply a contract's masking rules, including scale, shift and permute, to records you already hold, and measure the contract's rules before and after.
---

# `fluid mask`

*(since 0.46.0)* Apply every masking rule of a contract (`exposes[].policy.privacy.masking`) to records you already hold, without landing them. Use it to mask a file you were handed, or to mask records before they leave the machine. The strategies are described in [Masking that keeps a column's type](../concepts/masking-distortions.md) (`scale`, `shift` and `permute`) and [Governance and policy](../concepts/governance-policy.md#masking-policy-privacy-masking) (`hash`, `mask`, `tokenize` and `encrypt`).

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

## Syntax

```bash
fluid mask CONTRACT --in DIR --out DIR [--expose ID]... [--json]
```

| Argument | What it does |
| --- | --- |
| `CONTRACT` | The FLUID contract that declares the masking rules. |
| `--in` | A directory of record files, one for each expose, named after its `exposeId` (`records/visits.parquet`). |
| `--out` | The directory the masked records go to. A backslash in it is a separator. |
| `--expose ID` | An `exposeId` to mask. Repeatable. Default: every expose that has a masking rule. |
| `--json` | Print the masking record as JSON, which is the content of `masking.json`. |

## What it does

- It measures the contract's rules on the records before and after masking, and refuses the write, naming a rule, when a rule that held on the input fails on the result.
- It writes the masked records and `masking.json` into `--out`. `masking.json` lists every rule it applied, and lists the rules it could not measure with their reason. *(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* A column that an invariant derives from a masked one (`derive: total`, `expr: ROUND(fee * months, 2)`) is listed with `"kind": "derived"`, and with `"kind": "derived_when"` when the invariant has a `when` (`when: status = 'paid'`), because the column is then recomputed only where that holds. A reader that branches on `derived` must read `derived_when` too.
- It writes every expose that a distortion forces it to write (a summary's rows or total, the exposes of a shared family), with its whole masking policy.
- It prints counts to the console. How many non-null values of a scaled column came back unchanged is a count per column and appears only in `masking.json` and in `--json`.
- A distortion needs a secret of at least 32 bytes in `FLUID_DISTORTION_SECRET`, in the variable `params.secretEnv` names, which must start with `FLUID_DISTORTION_` *(since 0.47.0, [forge-cli #1249](https://github.com/Agenticstiger/forge-cli/pull/1249))*, or in a keyring entry named `distortion.<name>`. Without it the run is refused (`mask_rule_refused`).

*(since 0.60.0, not released yet)* Keys that differ only in case are one column where the contract masks
or restricts it, as [at a landing](../concepts/masking-distortions.md#keys-that-differ-only-in-case).
`fluid mask` takes the first one, names the others in its report, and lists them in `masking.json` under
`leftOut` of the expose:

```text
mask: wrote 1 expose(s) to masked
  members: 1 row(s), 1 column(s) treated
  members: column 'Mail_1' left out. It is another spelling of a column that the contract masks or restricts, or cannot be told from one. Keys that differ only in case are one column, of which the first one is taken. Write the key in one way in the source, or give this column a rule of its own.
```

Where it reads each record as a whole, as one map, and the map holds a key that the contract masks or
restricts, it stops with `mask_rule_refused`:

```text
members.jsonl: each record is read as one column json, as a map of its keys, and holds a key that the contract masks or restricts
next: write a record with at most 200 keys, and put those that are data into an object of it
```

## Refusals

`--expose X` is refused, with `mask_no_rules` and exit status 1 before any record is read or written, when X has no masking rule and no distortion recomputes it or relates it to a distorted column. Such an expose would have been copied as it was and passed for masked records.

```text
CLI command error
❌ mask_no_rules  [ERR_MASK_NO_RULES]
  detail: expose classes declares no masking rule, so masking it would write its records unchanged
  next: name an expose that has a masking rule
```

Name an expose that declares a rule, or leave `--expose` out: a run without `--expose` still masks every expose that has a rule. The other refusals a distortion makes are listed in [What a distortion refuses](../concepts/masking-distortions.md#what-a-distortion-refuses).

## See also

- [Masking that keeps a column's type](../concepts/masking-distortions.md): the strategies, the secret, families, bands, and what they protect against.
- [`fluid verify`](./verify.md): checks the shape of masked values, and cannot check a `scale` or `shift` column from the data.
