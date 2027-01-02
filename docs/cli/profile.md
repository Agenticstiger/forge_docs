# `fluid profile`

Profile one expose's records where they live, and write a profile document of output-checked aggregates. A FLUX Simulation pins the document by its digest, so the FLUX engine reads aggregates of the real data and never a record of it.

*(since 0.31.0, [forge-cli #909](https://github.com/Agenticstiger/forge-cli/pull/909), [forge-cli #925](https://github.com/Agenticstiger/forge-cli/pull/925), [forge-cli #946](https://github.com/Agenticstiger/forge-cli/pull/946), [forge-cli #949](https://github.com/Agenticstiger/forge-cli/pull/949), [forge-cli #951](https://github.com/Agenticstiger/forge-cli/pull/951))*

FLUX's statistic registry, `flux-stats`, reads every value and forms every statistic. The fidelity check uses the same registry, so a profile and a check of the same records hold the same numbers.

The `[profile]` extra installs DuckDB and `flux-stats` from PyPI: `flux-stats>=0.6.2,<0.7` through 0.34.0 and, *(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))*, `flux-stats[yaml]>=0.7.0,<0.8` through 0.37.0 and, *(since 0.38.0, [forge-cli #1040](https://github.com/Agenticstiger/forge-cli/pull/1040))*, `flux-stats[yaml]>=0.9,<1` through 0.39.0 and, *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))*, `flux-stats[yaml]>=0.11,<1` through 0.42.0 and, *(since 0.43.0)*, `flux-stats[yaml]>=0.13,<1` through 0.44.0 and, *(since 0.45.0)*, `flux-stats[yaml]>=0.15,<1`: from 0.9 flux-stats is versioned by its own formats and API, so a minor release no longer renames what the profiler imports. 0.9.0 is the first release that holds the profile request reader, a boolean read as a category and profile format 1-2-0. 0.11.0 is the first that holds rank correlations, the follows reach of a release under differential privacy and profile format 1-4-0. 0.13.0 is the first that holds profile format 1-5-0 and profile request format 1-3-0: a noisy history, `nullCount/2` and a noisy query rate with its unit. 0.15.0 is the first that holds profile format 1-6-0 (a history's structural pairs and the cover a private release states) and profile request format 1-4-0, whose `weights` split a private release's budget, and it writes a contract's decimals as numbers in its digest. *(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* The extra then asks for `flux-stats[yaml]>=0.16,<1`: 0.16.0 is the first that holds profile format 1-7-0 and profile request format 1-5-0, which the [release tiers](#release-tiers-tier) write and read. Installing the extra replaces a flux-stats below its lower bound. Without flux-stats, `fluid profile` stops before it reads anything and says what to install:

```text
❌ profile_statistics_unavailable  [ERR_PROFILE_STATISTICS_UNAVAILABLE]
  detail: fluid profile forms every statistic with flux-stats, the statistic registry FLUX shares with its fidelity check, and flux-stats is not installed. It needs flux-stats[yaml]>=0.15,<1; install it with: pip install 'data-product-forge[profile]'
  read: nothing: no record was read
  next: pip install 'data-product-forge[profile]'
```

*(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* In 0.47.0 this message names `flux-stats[yaml]>=0.16,<1`.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A flux-stats older than the floor is refused before any record is read, in `fluid profile` and in `fluid profile --rederive`. The refusal names the installed version, the floor and the upgrade, and nothing is read or written:

```text
❌ profile_statistics_unavailable  [ERR_PROFILE_STATISTICS_UNAVAILABLE]
  detail: fluid profile forms every statistic with flux-stats, the statistic registry FLUX shares with its fidelity check, and flux-stats 0.15.0 is installed; it needs >=0.16. Upgrade it with: pip install -U 'data-product-forge[profile]'
```

A version that is missing or cannot be read passes, as before.

If a `flux-stats` distribution is installed but cannot be imported, the detail names its version instead. PyPI's `flux-stats` 0.0.1 is a placeholder that holds no code, and the extra's range replaces it.

## Before you start

`fluid profile` profiles an expose that a FLUID contract declares. If your data is in a file and you have no contract for it yet, let [`fluid init --discover`](./init.md) write one from the file's schema. It reads files with DuckDB, which the `[profile]` extra installs:

```bash
fluid init orders --discover "file://$PWD/data"
```

It writes one contract per file in `data/`, here `contract.orders.fluid.yaml` for `data/orders.parquet`, with the columns and types it found and no records. The project name, `orders`, goes into the product id. Read the contract and correct what a schema cannot tell, such as which columns are required. Then profile the expose it declares:

```bash
fluid profile contract.orders.fluid.yaml --expose orders --source data/orders.parquet --allow-non-dp-release
```

## Where it runs

The profiler is the one part of FLUX that reads records. It runs inside the environment that holds the data, with that environment's own access to it. Only the profile document leaves: no record, no sample of records, and no per-record value. That is the boundary FLUX keeps, and everything that crosses it has passed the checks below.

## Profiles are releases under differential privacy by default

*(since 0.44.0, [forge-cli #1163](https://github.com/Agenticstiger/forge-cli/pull/1163))* A profile leaves the data owner, so `fluid profile` treats it as a release under differential privacy. A call that asks for no private release (no `--privacy-unit`, and none of its flags) is refused before any record is read:

```text
❌ profile_needs_formal_privacy  [ERR_PROFILE_NEEDS_FORMAL_PRIVACY]
  detail: a profile leaves the data owner, so it is a release under differential privacy by default, and no --privacy-unit is given
  read: nothing: no record was read
  next: release it with --request, --privacy-unit, --rho and --release-record; or, to write the output-checked profile with no differential privacy guarantee, give --allow-non-dp-release
```

To write the output-checked profile on purpose, which holds no formal privacy guarantee, give `--allow-non-dp-release`. Its report says so on its first line. The flag does not go beside the private release's flags (`--privacy-unit`, `--rho`, `--release-record`, `--release-table`, `--unit-key`, `--max-rows-per-unit`, `--max-rows-per-cell`, `--clique-method`, `--follow`, `--rederive` and, *(since 0.45.0)*, `--class-weights` and `--ignore-request-weights`). That is refused before any record is read:

```text
❌ profile_non_dp_with_release  [ERR_PROFILE_NON_DP_WITH_RELEASE]
  detail: --allow-non-dp-release writes the output-checked profile, and the private release's flags ask for a release under differential privacy
  read: nothing: no record was read
  next: leave out --allow-non-dp-release, or the private release's flags
```

A `--request` may go beside `--allow-non-dp-release`. Every command on this page that has no `--privacy-unit` writes the output-checked profile, so it carries the flag from 0.44.0 on. The transcripts below were captured on earlier releases, so they do not show the first line of the report that 0.44.0 adds.

## Syntax

```bash
fluid profile CONTRACT --source SOURCE [--expose ID]... [--table NAME] [--offsets RANGES] [--out FILE] [--fractional-bits N] [--bundle DIR]
               [--request FILE [--row-floor N] [--strict]] [--timings] [--env ENV] [--allow-non-dp-release]
               [--tier TIER[,TIER]... [--review-out FILE]] [--consumer NAME]
               [--privacy-unit EXPOSE --rho R --release-record PATH [--release-table EXPOSE] [--unit-key COL[,COL]]
                [--follow PARENT.COL[,COL]=CHILD.COL[,COL]:MAX]... [--max-rows-per-unit N] [--max-rows-per-cell K]
                [--clique-method aim|mst] [--class-weights CLASS=N[,CLASS=N]... | --ignore-request-weights] [--rederive]]
```

| Argument | What it does |
|---|---|
| `CONTRACT` | The FLUID contract (or a stage-1 bundle `.tgz`) that declares the expose. Its `exposeId` keys the profile's table, and each column's type gives the domain it is read in. |
| `--source` | Where the records live. See [Sources](#sources). *(since 0.36.0, [forge-cli #1024](https://github.com/Agenticstiger/forge-cli/pull/1024))* For several exposes, repeat it as `--source <exposeId>=<location>`, one for each. |
| `--expose`, `--expose-id` | The expose to profile. Optional when the contract has one expose. *(since 0.36.0, [forge-cli #1024](https://github.com/Agenticstiger/forge-cli/pull/1024))* Repeat it to profile several exposes into one document. See [Profiling a whole data product](#profiling-a-whole-data-product). |
| `--table` | The table of a database `--source`, as `name` or `schema.name`. Refused for a file. For several exposes, `--table <exposeId>=<table>`. |
| `--offsets` | The records of a `kafka:` source to read, as `<partition>:<start>-<end>` for every partition, separated by commas. Required for a topic, refused for any other source. For several exposes, `--offsets <exposeId>=<ranges>`. See [Profiling a Kafka topic](#profiling-a-kafka-topic). |
| `--out` | Where to write the document. Default: `<exposeId>.profile.json` in the current directory, or `<contract id>.profile.json` when the call profiles several exposes. |
| `--fractional-bits` | The grid [`mean/1`](#the-mean-1-statistic) is formed on, in steps of 2^-N: 0 to 128, default 16. Set it to the fidelity block's `encoding.fractionalBits`. |
| `--bundle` | *(since 0.32.0, [forge-cli #959](https://github.com/Agenticstiger/forge-cli/pull/959))* A FLUX bundle directory: the profile answers the fidelity block its one Simulation declares for the expose, on the block's grid, and a different `--fractional-bits` is refused. See [Answering a fidelity block](#answering-a-fidelity-block-bundle). |
| `--request` | *(since 0.38.0, [forge-cli #1040](https://github.com/Agenticstiger/forge-cli/pull/1040))* A profile request that `fluxsim init --contract` wrote. See [Answering a profile request](#answering-a-profile-request-request). *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* A workload, a consumer query, a date pair, a calendar, a relationship's dates or an exposure that the profile does not form is now named under `Not measured` with its reason, where it was dropped without a word before. See [Asks the profile does not form](#asks-the-profile-does-not-form-strict). *(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))* A consumer query the request lists is answered with its rate: see [Consumer queries](#consumer-queries). |
| `--privacy-unit`, `--rho`, `--release-record` | *(since 0.38.0, [forge-cli #1040](https://github.com/Agenticstiger/forge-cli/pull/1040))* Release one table under differential privacy. See [Releasing a table under differential privacy](#releasing-a-table-under-differential-privacy). `--release-table`, `--unit-key`, `--max-rows-per-unit`, `--max-rows-per-cell`, `--clique-method`, `--follow`, `--rederive` and, *(since 0.45.0)*, `--class-weights` and `--ignore-request-weights` refine it. |
| `--row-floor` | *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* The row floor of the rank correlations a `--request` asks for: a public count of 2 or more, written as each statistic's `rowFloor` and used to form its value, as the larger of the number of records and N. Without it a rank correlation is formed over its records alone and states no `rowFloor`. In a private release each noisy rank correlation carries `--row-floor` as its public `rowFloor`, 1000 by default. Without `--request` it is refused with `profile_row_floor_needs_request`, and in a private release that releases no rank correlation it is refused with `profile_release_row_floor_unused`. |
| `--strict` | *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* Refuse a `--request` before any record is read when the request or the contract alone shows that an ask cannot be formed. See [Asks the profile does not form](#asks-the-profile-does-not-form-strict). |
| `--timings` | *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* After the report, print how long each table took to read, measure and check, and how long the document took to write. The document is the same bytes without it. Refused with a private release. See [Where the time goes](#where-the-time-goes-timings). |
| `--follow PARENT.COL[,COL]=CHILD.COL[,COL]:MAX` | *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* With `--privacy-unit`, the privacy unit follows its child rows through one declared relationship: at most MAX children of each parent row are kept. Repeat it for each relationship of the tree rooted at `--privacy-unit`. See [Releasing a table under differential privacy](#releasing-a-table-under-differential-privacy). |
| `--clique-method` | *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* `aim` (the default) or `mst`: how a private release chooses its cliques when two or more columns may join them. Both are OpenDP's, from the `[privacy]` extra. |
| `--class-weights` | *(since 0.45.0)* With `--privacy-unit` and a `--request`, split `--rho` among the classes of statistics by these weights, `CLASS=N[,CLASS=N]...`, instead of the request's: every class the request asks, once, each a whole number from 1 to 1,000,000. It also sets the weights for a request that has none. A new release only. See [Splitting the budget by class weights](#splitting-the-budget-by-class-weights). |
| `--ignore-request-weights` | *(since 0.45.0)* Set the request's weights aside, so the release splits `--rho` as it did before weights. A new release only; it conflicts with `--class-weights`. |
| `--allow-non-dp-release` | *(since 0.44.0, [forge-cli #1163](https://github.com/Agenticstiger/forge-cli/pull/1163))* Write the output-checked profile, which holds no differential privacy guarantee. Without it, and without `--privacy-unit`, the call is refused. Not with the private release's flags. See [Profiles are releases under differential privacy by default](#profiles-are-releases-under-differential-privacy-by-default). |
| `--tier` | *(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* `full`, `coarse` or `distorted`, or two joined by a comma (`coarse,distorted`): write the `confidentiality` block of profile format 1-7-0 and, for the last two, hold the sensitive columns to coarser figures or release records the masking rules moved. Refused beside `--rho` and `--privacy-unit`. See [Release tiers](#release-tiers-tier). |
| `--review-out` | *(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* Where a profile released at a tier writes its inside-only review file. The name must end with `.inside-review.json`. Default: `<profile name>.inside-review.json` beside the profile. *(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* A coarse or a distorted profile always writes it, and a full profile only when `--review-out` is given. With no tier at all it is refused. See [The review file](#the-review-file). |
| `--consumer` | *(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* The name of one consumer in the contract's `consumers`: refuse, before any record is read, a release that is above that consumer's clearance, and print the consumer the profile is served to. One consumer per run. The name is the operator's statement of who is served. See [Serving a consumer](#serving-a-consumer-consumer). |
| `--env` | An environment overlay to apply to the contract first. |

Install the extra, which adds DuckDB and flux-stats:

```bash
pip install 'data-product-forge[profile]'
```

`fluid profile` is in 0.31.0 and later.

## Sources

`fluid profile` reads every record of the table once. It does not sample.

| `--source` | Read how |
|---|---|
| a `.ndjson` or `.jsonl` file | As FLUX reads a committed slice: one JSON object per line, blank lines skipped. A number is read exactly, as the decimal it spells. See [Numbers in a JSON-lines source](#numbers-in-a-json-lines-source). |
| a `.csv` file | Through DuckDB, every column as text, so a decimal arrives as the digits the file holds. |
| a `.parquet` file | Through DuckDB, with the file's own types. |
| `postgres://`, `postgresql://`, `mysql://` or `sqlite:///` | Attached read-only, the way `fluid init --discover` attaches a database. Name the table with `--table`. A sqlite path that does not exist is refused, not created. The URI's password is never printed. |
| `kafka:<topic>` | A range of offsets of a Kafka topic whose values are JSON objects, or Avro or JSON records written through a schema registry (since 0.56.0). Needs the `kafka` extra. See [Profiling a Kafka topic](#profiling-a-kafka-topic). |

### Numbers in a JSON-lines source

*(since 0.46.0)* A JSON number is read as the decimal it spells, never as a binary float, so a table written by a tool that writes numbers as numbers (`12.5`, `4e7`) profiles without rewriting every amount as a string. Before 0.46.0 such a number was refused. The same table as JSON lines and as Parquet gives byte-identical profiles.

| Written | Read as |
|---|---|
| `12.50` | `12.50` (the digits written are kept) |
| `4e7` | `40000000` |
| `1.5E-3` | `0.0015` |
| `-0.0` | `0.0` (zero has no sign) |
| `0e999` | `0` (a zero with any exponent is zero) |
| `"12.50"` | the string `"12.50"`, as before |

A column whose type in the contract states a scale takes its numbers at that scale, as a Parquet decimal column holds them. In a `decimal(10,2)` column `12.5` is read as `12.50`, `4` as `4.00` and `1.230` as `1.23`. An integer type, or a decimal of scale 0, takes its numbers as whole numbers, so `7.0` is `7`. A type that states no scale (`decimal`, `money`, a float) leaves a number as it is spelled. A boolean, a null and a string pass untouched.

Three cases are refused, and the message names the column and the line, never the value. The error is `profile_source_unreadable` and nothing is written. [`fluid privacy-audit`](./privacy-audit.md) reads a JSON-lines source the same way and refuses with `privacy_audit_source_unreadable`:

- A number with a fraction digit past the column's scale: `1.234` in a `decimal(10,2)` column, or `2.5` in an integer column. The refusal says the number holds more fraction digits than the scale its type states.
- A number too long to write out: more than 1,000 digits once written without an exponent (`1e999999999` is refused before it is formed). An integer of more than 1,000 digits is refused too.
- `NaN`, `Infinity` and `-Infinity`, as a number that is not a finite number.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A column type whose scale no database holds is refused before any record is read, naming the column (`profile_column_scale_refused`). A scale above the precision (`decimal(5, 50)` or `decimal(10, 999)`) or above 76, the widest any common engine holds (38 for most), is refused, and so is a scale past 1,000. Without the limit such a type made every whole number of a JSON-lines source a 1,000-digit `Decimal` held in memory for the run. Scale 38 reads as before.

A path can be relative, absolute or a `file://` URL. DuckDB runs in the same sandbox as the rest of forge-cli, allowed the one file it reads.

A timestamp value is read as RFC 3339 with an offset (`2026-07-01T10:00:00.000Z`). FLUX's clock counts milliseconds, so a value with finer precision is refused. A database or Parquet timestamp with a zone is read as its UTC instant, and one with no zone as UTC.

A date or timestamp that is infinite (PostgreSQL's `infinity`) is refused, by column, rather than read as the year 9999. Every value of the profiled columns is held in memory while it is measured, so a table larger than the machine's memory is out of reach for now.

A number that needs more than 1,000 digits written out, such as `1E+5000`, is refused by its cell before it is read, as `value class 'over-long number'`: a profile declares no range to bound it. *(since 0.46.0)* A JSON-lines source refuses it earlier, in the reader, as described in [Numbers in a JSON-lines source](#numbers-in-a-json-lines-source). A sum longer than 1,000 digits is refused when the document is checked, and nothing is written.

## Profiling a Kafka topic

*Since 0.55.0.*

`fluid profile` can read a fixed range of a topic's offsets. The profile is the one the same records give when they are stored in a Parquet file.

Install the client and name your brokers:

```bash
pip install 'data-product-forge[kafka]'
export KAFKA_BOOTSTRAP_SERVERS=broker-1.example.org:9093
```

Then name the topic and the offsets to read:

```bash
fluid profile gym.fluid.yaml --expose visits \
  --source kafka:gym.visits --offsets 0:0-1200,1:0-1180 \
  --allow-non-dp-release
```

With 1,200 records in partition 0 and 1,180 in partition 1, and an expose of five columns, it prints:

```text
Reading kafka:gym.visits at --offsets 0:0-1200,1:0-1180
The offsets tell how many records there are, which the profile rounds or withholds: they are for you, not for whoever gets the profile.
Released without differential privacy (--allow-non-dp-release): the output checks alone stand between the records and this profile.
Profiled exposes[visits]: 5 columns, 22 values published, 20 withheld.
Withheld, by the check (CL_CONF_STATUS code): A (small count) 9, D (secondary suppression) 11.
Withheld histogram cells, by the check (CL_CONF_STATUS code): A (small count) 28, D (secondary suppression) 74.
The document writes C for every withheld group and cell of a histogram or a quantile, whatever withheld it, so its code says nothing of its size.
Fidelity statistics: mean/1 of 'visit_id'; quantile/2 of 'visit_id' at level 0.25 over 116 bins; quantile/2 of 'visit_id' at level 0.5 over 116 bins; quantile/2 of 'visit_id' at level 0.75 over 116 bins; levelHistogram/1 of 'room'; marginalHistogram/1 of 'minutes' over bins 0, 50, 100, 150, 200, 250, 300; marginalHistogram/1 of 'fee' over bins 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100; marginalHistogram/1 of 'checked_in' over bins 1772323200000, 1775001600000, 1777593600000, 1780272000000, on fractionalBits 16 (the fidelity block must declare the same).
Rounded extremes: checked_in min to day, max to day.
exposes[visits]: Calendar: 1 of 3 histograms published.
Wrote /home/you/gym/visits.profile.json (readable by you alone; read it before you share it).
Pin it in the FLUX Simulation:
  profile: {digest: sha256:9a76ada7defe588f9d8800a77e36b89f4972482a6eebb94eeb36e5dfe142d934}
```

Your own folder stands in the `Wrote` line. The first line repeats the offsets as numbers, so you can run the same read again.

### Choosing the offsets

A range is `<partition>:<start>-<end>`. The record at `start` is read and the record at `end` is not, so `0:0-1200` reads offsets 0 to 1199 of partition 0.

- **List every partition of the topic.** A partition left out by accident would give a profile of part of the data, so it is refused. To leave one out on purpose, give it an empty range, such as `3:0-0`.
- **`earliest` and `latest`** stand for the first offset the topic still holds and the end of its committed records (while a transaction is open, that is where it begins). Each is turned into a number once, before the first record is read. The numbers are printed, so you can run the same read again.
- **A range outside the topic is refused.** The read never moves a start or an end to fit. If retention deleted the records at your start offset, choose a later one.

Offsets inside a range can be missing, because of transactions or compaction. That is normal, only records that exist are counted, and the command says so. Records of an aborted or open transaction are not read.

If no record arrives for 60 seconds before the range is complete, the command stops with an error and writes no profile.

### What a record must look like

Each value is one JSON object, or an Avro or JSON record with a schema registry's id in front, and holds every column the profile reads. Numbers follow the same rules as in a [JSON-lines source](#numbers-in-a-json-lines-source).

- **The record key is not read.** If the key holds a column you want to profile, the value must hold it too.
- **Headers and the record timestamp are not read.**
- **Schema registry.** *(since 0.56.0, [forge-cli #1527](https://github.com/Agenticstiger/forge-cli/pull/1527))* Avro and JSON values with a schema id in front, as Confluent's serializers write them, are read. An Avro record is read with its writer's schema, and the profile is the one the same rows give in a Parquet file. A `float` or `double` column of an Avro record can't be profiled, nor can a list, a map or a nested record.
- **Not supported yet:** Protobuf, Avro schemas that refer to other schemas or to themselves, schemas with rules, and Avro records with the schema id in a header.
- **A topic with deletes can't be profiled yet.** Kafka marks a deleted key with a record that has no value, and the read stops at the first one. Your data is not damaged. Compacted topics often hold such records, including the entity streams that `fluxsim run --sink kafka` writes.
- **A compacted topic** keeps only the latest records of each key, so its profile describes what the topic still holds and not everything that was ever sent. The command says when offsets of the range hold no record.
- **A value of more than 16 MiB** is refused.

A record that can't be read is named by its topic, partition and offset, and by the column when one is at fault. A value that does not fit its column's type is named by the column and the row, counted over the whole read, as for a file. No refusal shows a value or a key.

### Files and other commands

- **A file whose name starts with `kafka:`** is given as `./kafka:...`, because `--source kafka:...` always means a topic.
- **`fluid privacy-audit` does not read a topic.** Write the records to a Parquet file and audit that.

### Error codes

| Code | What happened |
|---|---|
| `profile_topic_invalid` | The source is not `kafka:` and a topic's name alone. |
| `profile_topic_unpaired` | A topic is given to a name that is no expose of the contract. |
| `profile_offsets_missing` | A topic has no `--offsets`. |
| `profile_offsets_invalid` | `--offsets` is not written as ranges, names a partition twice, or starts a range past its end. |
| `profile_offsets_unpaired` | Several exposes or ranges are given, and an `--offsets` names no expose. |
| `profile_offsets_unused` | `--offsets` names an expose that is not profiled, or one that is not read from a topic. |
| `profile_offsets_repeated` | One expose has more than one `--offsets`. |
| `profile_table_unused` | `--table` is given for a topic. |
| `profile_release_topic` | `--privacy-unit` is used with a topic. |
| `profile_source_unreadable` | The topic, a range of it or a record could not be read. |

### Brokers and credentials

The connection comes from the environment, with the same variables as `fluid apply --provider kafka`:

| Variable | Meaning |
|---|---|
| `KAFKA_BOOTSTRAP_SERVERS` | The brokers, as `host:port` separated by commas. Required. |
| `KAFKA_ENABLE_TLS` | TLS is on by default. Set it to `false` for a broker without TLS, such as one on your own machine. |
| `KAFKA_SASL_MECHANISM` | `plain`, `scram-sha256` or `scram-sha512`. |
| `KAFKA_SASL_USERNAME`, `KAFKA_SASL_PASSWORD` | The credential. Sent over TLS only. For a broker on your own machine, `FLUID_KAFKA_ALLOW_PLAINTEXT_LOOPBACK=1` allows it without TLS. |
| `KAFKA_CA_CERT` | The certificate authority that signed the brokers' certificates: a file's path or the PEM text. |
| `KAFKA_CLIENT_CERT`, `KAFKA_CLIENT_KEY` | A client certificate, when the brokers ask for one. |
| `SCHEMA_REGISTRY_REST_ENDPOINT` | The schema registry, for records written through one (since 0.56.0). A read asks it once for each schema, for up to 100. |
| `SCHEMA_REGISTRY_API_KEY`, `SCHEMA_REGISTRY_API_SECRET` | The registry's login, when it wants one. |

- A broker address in the contract is never contacted, and `--source` takes the topic's name alone.
- Certificate checks can't be turned off: `KAFKA_SKIP_VERIFY` is refused.
- As with every Kafka client, the brokers you name tell the client about the other brokers of the cluster, and it signs in to those with the same credential. Name only brokers you trust.

The account needs permission to describe and read the topic, and no permission on consumer groups. The command joins no group, commits no offset and creates no topic.

### Private releases

`--privacy-unit` does not take a topic yet. The printed offsets would show how many records there are, which a private release must not do. Write the records to a Parquet file and release that instead.

## Profiling a whole data product

*(since 0.36.0, [forge-cli #1024](https://github.com/Agenticstiger/forge-cli/pull/1024))* One call profiles every expose of a contract into one document. Give each expose its records as `--source <exposeId>=<location>`. With no `--expose`, every expose a `--source` names is profiled, in the contract's order:

```bash
fluid profile contract.fluid.yaml \
  --source customers=data/customers.csv \
  --source orders=data/orders.csv --allow-non-dp-release
```

```text
Profiled 2 exposes (customers, orders): 8 columns, 30 values published, 38 withheld.
Withheld, by the check (CL_CONF_STATUS code): A (small count) 26, D (secondary suppression) 12.
The document writes C for every withheld group and cell of a histogram or a quantile, whatever withheld it, so its code says nothing of its size.
exposes[customers]: Fidelity statistics: mean/1 of 'customer_id'; quantile/2 of 'customer_id' at level 0.25 over 116 bins; quantile/2 of 'customer_id' at level 0.5 over 116 bins; levelHistogram/1 of 'segment'; marginalHistogram/1 of 'age' over bins 18, 20, 30, 40, 50, 60, 70, 80, 90, on fractionalBits 16 (the fidelity block must declare the same).
exposes[customers]: Withheld whole, so a run that checks them scores them censored: quantile/2 of 'customer_id' at level 0.75 over 116 bins; quantile/2 of 'signup_date' at level 0.25 over 202 bins; quantile/2 of 'signup_date' at level 0.5 over 202 bins; quantile/2 of 'signup_date' at level 0.75 over 202 bins.
exposes[orders]: Fidelity statistics: mean/1 of 'order_id', 'customer_id'; quantile/2 of 'order_id', 'customer_id' at level 0.25 over 116 bins; quantile/2 of 'order_id', 'customer_id' at level 0.5 over 116 bins; marginalHistogram/1 of 'amount' over bins 0, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000; levelHistogram/1 of 'status', on fractionalBits 16 (the fidelity block must declare the same).
exposes[orders]: Withheld whole, so a run that checks them scores them censored: quantile/2 of 'order_id', 'customer_id' at level 0.75 over 116 bins.
Wrote /work/gold.shop.orders_v1.profile.json (readable by you alone; read it before you share it).
Pin it in the FLUX Simulation:
  profile: {digest: sha256:7fe97b2d1dd22735b13b431a3455481a68c5fc6fb64f42fc6008da2bfbe58934}
```

(Output from 0.38.0 on a two-expose contract with 3,000 customers and 9,000 orders, so your counts and digest differ.) The document's `tables` hold both exposes, `customers` and `orders`. It is written to `<contract id>.profile.json` unless `--out` names it, and is read back whole before the command reports success. A single `--expose` with one bare `--source` works as before.

`--expose` repeats too. Each flag then needs its own `--source <exposeId>=<location>`, so that one expose's records are never read as another's. A database source takes `--table <exposeId>=<table>`:

```bash
fluid profile contract.fluid.yaml \
  --source customers=sqlite:///$PWD/data/shop.db --table customers=customers \
  --source orders=sqlite:///$PWD/data/shop.db --table orders=orders --allow-non-dp-release
```

The same records, read from SQLite and from the two CSV files, wrote the same bytes. Each of these is refused before any record is read, and the run reads nothing and exits 1:

| Call | Refusal |
|---|---|
| `--expose customers --expose orders --source data/customers.csv` | `profile_source_unpaired`: `--expose` is given 2 times and no `--source` names its expose |
| `--expose customers --expose orders --source customers=...` | `profile_source_missing`: `exposes[orders]` has no `--source orders=<location>` |
| `--expose customers --source customers=... --source orders=...` | `profile_source_unused`: `--source` names `exposes[orders]`, which no `--expose` names |
| `--expose customers --expose customers ...` | `profile_expose_repeated`: `--expose` names `customers` twice |
| `--source customers=a.csv --source customers=b.csv` | `profile_source_repeated`: `exposes[customers]` is given more than one `--source` |

With a contract of two exposes and neither `--expose` nor a `<exposeId>=` source, the run stops with `profile_expose_required` and lists the exposes. A database source's password is masked in every refusal.

With `--bundle`, each expose answers its own fidelity block, and the blocks must declare one grid.

## What is profiled

For each column whose FLUID type has a profile domain, the document holds the seven OpenLineage column metrics that apply to it, and the table's `rowCount`:

| Domain | FLUID types | Metrics |
|---|---|---|
| `number` | `integer`, `bigint`, `decimal(p,s)`, `numeric`, `number`, `money`, `year`, ... | `count`, `nullCount`, `distinctCount`, `sum`, `min`, `max`, `quantiles` (0.25, 0.5, 0.75) |
| `timestamp` | `timestamp`, `timestamptz`, `datetime`, `date`, ... | the same, without `sum` (values in milliseconds since the epoch) |
| `category` | `string`, `varchar(n)`, `uuid`, `enum`, ... | `count`, `nullCount`, `distinctCount` |
| `category` | *(since 0.38.0)* `boolean`, `bool`, `bit` | The same. The value is read as the category `false` or `true`. |

These columns are left out and named in the output:
- binary floating point (`float`, `double`, `real`), which FLUX keeps out of every exact path;
- nested values (`json`, `array`, `struct`, ...);
- bytes;
- a bare time of day;
- intervals;
- geospatial values;


## The `mean/1` statistic

For each `number` column the document also holds `mean/1`, the statistic FLUX's fidelity check compares a `mean` property with. Its one group holds `k`, the number of non-null values, and `Sx`, their sum on the document's grid: each value is floored to a multiple of 2^-N and counted in those steps, as the check counts the synthetic rows. flux-stats forms it with the definition the check uses.

```json
"amount": {
  "domain": "number",
  "metrics": {},
  "statistics": [
    {
      "definition": "mean/1",
      "sampleSize": {"min": 598, "max": 602},
      "disclosure": "acro-default",
      "groups": [{"group": "", "k": 600, "Sx": "1818624000", "status": "F"}]
    }
  ]
}
```

That is the `amount` column of the 600 orders in [the FLUX guide](https://agenticstiger.github.io/flux/guide/from-your-data.html), with its metrics left out here. The amounts sum to 27750, so `Sx` is 27750 × 2^16 and the mean is 46.25.

Two things to know about the numbers:
- `k` is rounded to a multiple of 5, as `count` is, so the mean the engine reads is the exact sum over the rounded count. It can be off the records' own mean by up to 2/k of it: 20% at 12 records, at most 1% from 200. An exact mean next to the exact `sum` would give the exact count back.
- Most decimals, cents among them, are not on a binary grid, so each value loses a little when it is floored. Next to the exact `sum`, `Sx` gives the total of those losses, so the mean is withheld when that total would act as a count or show one record: when the records lose at most two different amounts, a loss of nothing counting as one (prices that all end in .99, or half whole numbers and half ending in .99), or when fewer than 10 records lose anything. A column of varied cents publishes its mean. Whole numbers and halves lose nothing.

The grid is the document's `encoding.fractionalBits`, 16 unless you pass `--fractional-bits`. The fidelity block must declare the same `encoding`, or the engine refuses the property with `FLX-5037` and names both grids. A block that declares no `encoding` uses 16. The summary names the grid:

```text
Fidelity statistics: mean/1 of 'amount', on fractionalBits 16 (the fidelity block must declare the same).
```

`mean/1` is written without a `groupBy`, and for number columns only. A timestamp or category column gets no statistic: a mean of timestamps would publish a sum that no metric publishes. `fluid profile` writes no other statistic yet: no histogram, `quantile/1`, `support/1` or `correlation/1`, and no `mean/1` with a `groupBy`. The engine refuses a property that reads one with `FLX-5037`.

*(since 0.32.0, [forge-cli #959](https://github.com/Agenticstiger/forge-cli/pull/959))* [`--bundle`](#answering-a-fidelity-block-bundle) writes the statistic each property of a fidelity block declares, a grouped `mean/1`, the histograms, `support/1` and `quantile/1` among them, and still no `correlation/1`.

## Default statistics without `--bundle`

*(since 0.36.0, [forge-cli #1024](https://github.com/Agenticstiger/forge-cli/pull/1024))* With no `--bundle`, the profile declares a fidelity block from the contract alone, never from the records, and answers it through the same path as a Simulation's block. So the profile carries the statistics `fluxsim init` reads, and flux-stats forms and checks each of them:

| The contract declares | The profile writes |
|---|---|
| an `enum(...)` column | `levelHistogram/1` over every declared level. A level no record holds is listed, its cell withheld as `C`. |
| a number whose `validationRules` give both ends of a range, each inside its type | `marginalHistogram/1` over about ten bins of one width, exact at both ends. |
| any other number of a bounded type, and every date and timestamp | `quantile/2` at 0.25, 0.5 and 0.75, on a ladder fixed by the type. |
| a categorical `semantics.dimensions` entry on an `enum` column | the other `enum` columns' level histograms, grouped by its levels. One column's groupings hold at most 10,000 cells together; a grouping past that is left out and named. |

*(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* A date or timestamp with no declared range gets a month or year histogram in place of those quartiles, and its table gains a calendar. See [Time and structure statistics](#time-and-structure-statistics).

A `range` rule reads as `">= 18 and <= 90"` or `"between 18 and 90"`. A rule in another shape, such as `">= 18, <= 90"`, declares no range, so that number gets `quantile/2` if its type is bounded. A number with neither a two-ended range nor a bounded type, such as a `decimal` without `(p,s)`, gets no such statistic, and the summary says so:

```text
Profiled exposes[notes]: 2 columns, 7 values published, 5 withheld.
Withheld, by the check (CL_CONF_STATUS code): A (small count) 5.
Fidelity statistics: mean/1 of 'weight', on fractionalBits 16 (the fidelity block must declare the same).
Left out of the default statistics: column 'weight': neither its type nor a validationRules range bounds it within 10^38.
Wrote /work/notes.profile.json (readable by you alone; read it before you share it).
Pin it in the FLUX Simulation:
  profile: {digest: sha256:bc4000a1f50cd0a95dcccf073e8c53ec6393de73db4aa87b8923bf56c15a547d}
```

A record outside what the contract declares stops the run and writes nothing: a level its type does not list, a value outside its type or its declared range, a strict bound included. The refusal is `profile_record_outside_declared_domain`. It names the column and the row, never the value:

```text
❌ profile_record_outside_declared_domain  [ERR_PROFILE_RECORD_OUTSIDE_DECLARED_DOMAIN]
  detail: column 'age' row 2: value outside the range its validationRules declare
  written: nothing
  next: the records and the contract disagree: fix the records, or the contract's column type, enum levels or validationRules range, then profile
```

Three more rules keep a count table from pinning a small count: a column that a level histogram counts, or that a grouped statistic groups by, withholds its `distinctCount` under `D`; a number with a default histogram withholds its exact `sum`, `min`, `max`, `quantiles` and `distinctCount` under `D` and has no `mean/1`; and a column gets a histogram or quantiles on the same bins, not both. In the run above, `age` has a histogram, withholds its `sum`, `min`, `max`, `quantiles` and `distinctCount` under `D` and has no `mean/1`, and `segment` withholds its `distinctCount` under `D`. `customer_id` has no histogram, so it keeps `mean/1` and gets `quantile/2`.

A profile that holds a `quantile/2` is format `1-1-0`, which flux-stats reads from 0.7. A profile without `--bundle` of a contract with a bounded number, a date or a timestamp is therefore a `1-1-0` document, and its bytes and digest differ from a 0.35.0 profile of the same records. A contract with only categories and an unbounded `decimal`, like the one above, stays `1-0-0`.

*(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* A default profile of a table with a date or timestamp column moves from format `1-1-0` to `1-3-0`, so its digest changes. It gains more than spans and a calendar: date pairs, a relationship's `dates`, `structural`, `exposure`, `periods` and `per` too, wherever the contract declares what they need, so more contracts change digest. See [Time and structure statistics](#time-and-structure-statistics).

A column the contract types `date` reads a `YYYY-MM-DD` text, from a CSV file too, as that day's midnight in UTC. Anything else in that column is refused as before.

## Answering a fidelity block: `--bundle`

*(since 0.32.0, [forge-cli #959](https://github.com/Agenticstiger/forge-cli/pull/959))*

With `--bundle DIR`, the profile answers the fidelity block of a FLUX Simulation, so the engine can score every property the block declares but a correlation, not only an ungrouped mean. `DIR` is a FLUX bundle directory, the kind `fluxsim init` writes. Exactly one document in its `*.flux.yml` or `*.flux.yaml` files, which may hold several `---` documents, must be the Simulation, and `fluid profile` reads that Simulation's block for the expose:

```yaml
extensions:
  com.agentics.flux/1:
    emits:
      payment_recovery_moment:
        fidelity: {encoding: ..., columns: ..., properties: ...}
```

For each property, the document holds the statistic the engine compares it with:

| Property | What the profile writes, per group |
|---|---|
| `mean` | `mean/1`: the number of values, `k`, and their sum on the grid, `Sx` |
| `marginalHistogram` | `marginalHistogram/1`: a count for each of the property's bins |
| `levelHistogram` | `levelHistogram/1`: a count for each level the column declares |
| `support` | `support/1`: the declared levels the records hold |
| `quantile` | `quantile/1`: the value at the property's `level`, in steps of the grid, with the number of records below it and at or below it, both rounded like every count. *(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))* A `quantile` that declares `bins` is answered with `quantile/2` instead, see below |
| `correlation` | nothing: see below |

A property with a `groupBy` gets one group for each level of that column the records hold, and one without gets a single group. The grid is the block's `encoding.fractionalBits`, 16 when the block declares none, and a `--fractional-bits` that differs is refused with `profile_fractional_bits_conflict`. Each number column still gets the [ungrouped `mean/1`](#the-mean-1-statistic), written once when the block declares that same mean.

The block is read the way the FLUX engine reads it, and the fidelity grammar in flux-stats parses it, so a profile and a check read the same declarations. Before any record is read, `fluid profile` refuses a block the engine would refuse (`profile_bundle_block_refused`, with the engine's code), and a property over a column the profile does not read, or reads in another domain than the property does (`profile_bundle_column_not_profiled`, `profile_bundle_column_domain`). A record value outside the block's declared range for its column is refused with `profile_bundle_record_refused`, and so is a level outside the declared support where a level histogram or a `groupBy` reads the column; nothing is written, and the refusal names the row, never the value. A `support` lists the levels the records hold, as the engine reads them. A bundle that gives no block is refused before any record is read, with `profile_bundle_not_a_directory`, `profile_bundle_no_simulation`, `profile_bundle_many_simulations`, `profile_bundle_no_block` or `profile_bundle_unreadable`. `profile_bundle_unreadable` also refuses a block that holds more than 100,000 values once its YAML aliases are written out, nests deeper than 64 levels, or holds a number of more than 1,000 digits written out, and a bundle whose YAML merge keys (`<<`) copy more than 100,000 pairs.

*(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))* A `quantile` property that declares `bins` is answered with `quantile/2`. The group states the declared bin that holds the order statistic at its level, and the records below that bin and through it, and no witness. A reader checks that the rounded counts still put the order statistic in that bin, and a group whose rounded counts do not is withheld. A profile that holds one names format `1-1-0`, and every other profile keeps `1-0-0` and its bytes. A quantile with bins is published beside a histogram that shares its bins, where a `quantile/1` is withheld.

*(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))* `--bundle` reads the bundle's YAML with flux-stats' exact reader and puts its block in the canonical form with flux-stats, where 0.34.0 used a copy of the engine's code. The bounds hold as before and a refusal still names the file, and the line where the reader reports one, never a value. Its words differ in places: a YAML error names the line and column where the reader found it, the most values a document may write out through its aliases is 1,000,000, and the characters it writes out are bounded too. A histogram or quantile whose bins are not strictly increasing grid points is refused before any record is read, as `profile_bundle_block_refused` (`FLX-5004`), as the fidelity check refuses it.

Through 0.34.0, `--bundle` needed flux-stats 0.6.2 or newer, the first release that holds the fidelity grammar, and the `[profile]` extra asked for `>=0.6.2,<0.7`. *(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))* Every `fluid profile` run needs `flux-stats[yaml]>=0.7.0,<0.8`, the first release that holds the readers and the check below. With an older flux-stats, `fluid profile` stops before it reads anything, whether or not it has `--bundle`:

```text
❌ profile_statistics_unavailable  [ERR_PROFILE_STATISTICS_UNAVAILABLE]
  detail: fluid profile forms every statistic with flux-stats, the statistic registry FLUX shares with its fidelity check, and flux-stats 0.6.2 is installed but cannot be imported (ImportError). It needs flux-stats[yaml]>=0.7.0,<0.8; install it with: pip install 'data-product-forge[profile]'
  read: nothing: no record was read
  next: pip install 'data-product-forge[profile]'
```

### The checks on each group

Each group is checked before it is written, by the [output checks](#what-leaves-the-output-checks) the rest of the document passes:

- A group's `k` is a count of records: it is withheld under 10 records and rounded to a multiple of 5.
- Each group of a grouped mean passes the checks an ungrouped [`mean/1`](#the-mean-1-statistic) passes.
- A histogram's cells are counts, each checked and rounded on its own. A group whose every cell is withheld is withheld whole.
- A support names its members, so each member must be held by at least 10 records, or the group is withheld.
- A quantile's value must be held by at least 10 records, and the rounded counts must still show it is the quantile, or the group is withheld. Few values of a continuous column, such as amounts in cents, are held by 10 records, so expect its quantiles to be withheld.
- When a group of a grouped mean or support is withheld, secondary suppression follows: the document publishes the column's `count` and `sum`, so subtracting the published groups from them would give the withheld one back. *(since 0.45.0)* Only the failing groups and their complements are withheld, where through 0.44.0 every other group was withheld too, under `D`: see [Complements for a grouped mean or support](#complements-for-a-grouped-mean-or-support). The records a null `groupBy` value leaves out of every group count as one more group here, checked and never written.

*(since 0.33.0, [forge-cli #965](https://github.com/Agenticstiger/forge-cli/pull/965), [forge-cli #967](https://github.com/Agenticstiger/forge-cli/pull/967))* Four more checks apply to a quantile and to a grouped histogram:

- A quantile is withheld unless at least 10 records lie below its value and at least 10 lie above it. The records are counted before rounding. The group states how many records lie below its value, and this check keeps that count from being a small one.
- No record below or above counts as a zero. A group whose value is the smallest or the largest of its records has no record on one side, and `acro-default` withholds a zero, so the group is withheld.
- A quantile is published only as its column's one histogram or quantile. Beside another histogram or quantile of the same column, whatever its bins, level or `groupBy`, every group of the quantile is withheld. A histogram beside it is checked on its own, and a second quantile is withheld the same way, so two quantiles of one column are both withheld. A quantile's ranks count records at its own value, an edge that no declaration in the block fixes. Beside a histogram of the column they could give a withheld cell back, and two quantiles of a column give back the records between their values. To keep a quantile, declare no other histogram or quantile on its column.
- When a group of a `groupBy` holds fewer than 10 records with a value in a column, every group of that column's histograms and quantiles by that `groupBy` is withheld too. A grouped statistic states the size of each group, and the column states its count, so the size of a small group would follow from the sizes of the others. Here too the records a null `groupBy` value leaves out of every group count as one more group, checked and never written. If 1 to 9 of them hold a value in the column, or if they cannot be read as the block reads them, they withhold the groups. Another column's groups are checked on their own sizes.

The `quantiles` metric of a number or timestamp column states values and no ranks. None of these checks applies to it, and it is checked as before.

What the checks leave readable, on purpose: a grouped statistic lists every group the records form, published or withheld. Each key is a level the bundle declares, because a record whose `groupBy` value the block does not declare is refused, so a key says only that its level holds at least one record. A withheld histogram cell or quantile group is not suppressed in turn: the rounded counts still bound it, somewhere inside 0 to 9 records.

*(since 0.33.0, [forge-cli #967](https://github.com/Agenticstiger/forge-cli/pull/967), [forge-cli #978](https://github.com/Agenticstiger/forge-cli/pull/978))* One thing changes in that paragraph: a histogram or quantile group withheld for its size now brings secondary suppression, as the checks above say, and its siblings are withheld too. A withheld histogram cell still does not. The checks also leave two more things readable, or open:

- A published `min` shows that no record lies below it, and a published `max` that none lies above it. That is a range of no records, and no check withholds a `min` or a `max` for it. A quantile group whose value is the smallest or the largest of its records shows the same, and `acro-default` holds zeros disclosive, so the group is withheld for that.
- Through 0.34.0 the checks left one gap: a reader could subtract one histogram's published counts from another's, or from a level histogram's group size, and read a withheld cell, a zero included, to within the rounding.

*(since 0.35.0, [forge-cli #1021](https://github.com/Agenticstiger/forge-cli/pull/1021))* `fluid profile` passes every histogram, level histogram and quantile of a column to flux-stats' `check_edge_counts` in one call, and publishes what it lets through. A histogram and a coarser one of one column, or a published cell and the column's count, no longer give a withheld cell back by subtraction, and a cell that does goes with it. A level histogram is checked over its levels as it is over bins, so one small level withholds a neighbour. A histogram that does not sit on the column's one partition of bins is withheld, and so is a group whose rounded counts no longer prove its quantile. The summary counts a cell or group withheld for its size or rounding as `A`, and one withheld so that another cannot be recovered as `D`. The check does not see a column's `support/1`, the group sizes of a statistic grouped by the column, or a declared level that holds no record, which is absent from a grouped statistic.

A `correlation` property is not answered: its moments need the exact number of records, which the checks round. The summary names it, and `fluxsim verify` fails with `FLX-5037`, so a block you check against a profile cannot declare a correlation yet.

### Complements for a grouped mean or support

*(since 0.45.0)* A grouped mean or support no longer withholds every group when one fails its own check. It withholds the failing groups, every level its grouping column's own level histogram withholds, and complements taken in that histogram's level order from the levels it publishes. It adds complements until at least two visible groups are withheld, their sizes pass the count check without the rows a null grouping value leaves out, and their union passes the statistic's own checks as one group. When every group passes its own checks, it still withholds the levels the histogram withholds, with a complement where the count rule needs one. Without a published histogram of the grouping column in the same table that counts the records of every group, with a consumer query grouped by the same column, or where no union passes, every group is withheld as before. Every group size such a statistic publishes is then a count the column's histogram publishes.

In a garden whose `beds` table has five plots, one of them a single bed, the mean of `height` by plot published none of its five groups on 0.44.0. It publishes 3 of the 5 now: the plot of one bed is withheld, and so is the complement that keeps its size from coming back by subtraction.

Of the group sizes of one grouping column that touch a small or zero cell, a grouped consumer query now withholds only the first in level order, after holding the column's published cells, where it withheld them all. Facts, ungrouped queries and view units keep their rule, and the check still repeats until every combination of the published parts is empty by the parts' texts or holds at least `minimumCell` records. A profile that publishes no table whole, a request profile and a private release keep their bytes.

### What it prints

The summary names each statistic the profile publishes, and each one it withholds whole or in part, since a run scores a withheld group as censored. A quantile is named with its level and a histogram with its bins, so two of one column stay apart. Here is a payment-recovery bundle of 400 records in four markets, whose block declares a mean of the amount, a mean by market, a histogram of the amount over three bins, a level histogram and a support of the market, and the amount's median:

```bash
fluid profile bundle/payment-recovery.fluid.yml --source data.csv --bundle bundle --allow-non-dp-release
```

```text
Profiled exposes[payment_recovery_moment]: 4 columns, 13 values published, 16 withheld.
Withheld, by CL_CONF_STATUS code: A (small count) 13, D (secondary suppression) 3.
Fidelity statistics: mean/1 of 'amount'; marginalHistogram/1 of 'amount' over bins 1, 100, 1000, 10000; levelHistogram/1 of 'market', on the fidelity block's fractionalBits 16.
Withheld whole, so a run that checks them scores them censored: mean/1 of 'amount' by 'market'; quantile/1 of 'amount' at level 0.5; support/1 of 'market'.
Wrote /data/payment_recovery_moment.profile.json (readable by you alone; read it before you share it).
Pin it in the FLUX Simulation:
  profile: {digest: sha256:bd2725b5d5da3ec1311579e6b752f26af26b7b343057102e6dbaedd665792a9c}
```

One market, DE, holds 3 of the 400 records. Its group of the mean by market is withheld, and so are the other three markets' groups, under `D`. Its cell of the level histogram is withheld, and the other levels publish. Its member of the support is held by fewer than 10 records, so the support is withheld. The histogram's top bin holds no record, and a zero is withheld, while the two others publish. No amount is held by 10 records, so the median is withheld. When some groups of a statistic publish and others do not, a `Partly withheld` line names it with the number of groups published.

Run with flux-sim-engine 0.6.2 against this profile, `fluxsim verify` passes: the three published statistics score within their margins, the three withheld ones score as censored, and `fluxsim ship --profile` packs the run.

*(since 0.33.0, [forge-cli #965](https://github.com/Agenticstiger/forge-cli/pull/965), [forge-cli #967](https://github.com/Agenticstiger/forge-cli/pull/967))* The summary counts each withheld value by the check that withheld it, because the document no longer names the check for a histogram or a quantile. The line that starts `Withheld, by` now reads `Withheld, by the check (CL_CONF_STATUS code): ...`, where 0.32.0 printed `Withheld, by CL_CONF_STATUS code: ...`, and up to two lines follow it. A bundle of the same shape, with other records, prints:

```text
Withheld, by the check (CL_CONF_STATUS code): A (small count) 11, D (secondary suppression) 3.
Withheld histogram cells, by the check (CL_CONF_STATUS code): A (small count) 2.
The document writes C for every withheld group and cell of a histogram or a quantile, whatever withheld it, so its code says nothing of its size.
```

The `Withheld histogram cells` line counts the histogram cells withheld inside groups that were published: here the empty top bin and the market that holds 3 records. It appears only when there are such cells. The last line appears when any histogram cell, or any group of a histogram or a quantile, is withheld.

## Answering a profile request: `--request`

*(since 0.38.0, [forge-cli #1040](https://github.com/Agenticstiger/forge-cli/pull/1040))* `--request FILE` takes the list of statistics, column metrics and relationships that `fluxsim init --contract` writes for a contract. The profile measures what the request lists and nothing else, under the same output checks: per listed table only the listed columns, metrics and statistics, the row count only when asked, and children per parent only for a listed relationship the contract declares. The request's grid is the profile's. Each listed item the profile cannot answer is named in the report as `Not measured`, with its reason, for example a histogram over a number with no declared range. A listed fact, a rule of the contract's `invariants`, is measured as the rows the rule covers that do not and do satisfy it, and the profile is then format 1-2-0.

*(since 0.43.0)* `fluid profile` reads profile request format 1-3-0. Beside the asks above, a request of that format may ask a table's `history: {}`, with `columns` optionally naming the candidate tracked columns, and a column's `nullCount/2`. A [private release](#releasing-a-table-under-differential-privacy) answers both with noise. An exact profile forms the history of exactly the tables whose request asks for it, from the contract's natural entity and validity window, and names a table with no window, or whose history does not form, under `Not measured` with the reason; a request that asks for no history still writes none. `nullCount/2` has a noisy form only, so an exact profile names the ask under `Not measured` with that reason, and [`--strict`](#asks-the-profile-does-not-form-strict) refuses it. A rule over an aggregate, a dependency or a related row is reported as not measured.

*(since 0.45.0)* `fluid profile` reads profile request format 1-4-0, which can carry `weights`: a whole number from 1 to 1,000,000 for each class of statistic the request asks for. A [private release](#splitting-the-budget-by-class-weights) splits `--rho` by them. An exact profile ignores them. The request's contract digest is checked against the contract file, and the digest now writes each decimal as the number the specification's validator reads, as `fluxsim init` does. A contract that holds a decimal (`completenessTarget: 0.95`) therefore matches the request `fluxsim init` made for it, where on 0.44.0 it did not. A digest that was computed with decimals written as text no longer matches (`profile_request_digest_mismatch`): run `fluxsim init` again on the contract and profile with the request it writes. A contract without a decimal keeps its digest, and a release record keeps the request's digest as the request wrote it, so no record needs rewriting.

### The facts of a table are checked together

*(since 0.39.0, [forge-cli #1066](https://github.com/Agenticstiger/forge-cli/pull/1066))* Each fact's own two cells (the rows that satisfy the rule and the rows that do not) pass the output checks, but facts that overlap give more together than each alone. `A` beside `A OR id = 'x'` differ by the one row `x` when it lies outside `A`, and `A`, `B` and `A OR B` give `|A AND B| = |A| + |B| - |A OR B|` however large each pair's difference is. Rounding does not hide it: counts of 102 and 103 are published as 100 and 105. So the profiler counts every combination of a table's facts' states (not covered by the rule, fails it, holds it) in one pass over the records, on the exact counts before any rounding, and holds every combination to the threshold.

- **A fact that touches a small combination is withheld.** A fact is withheld when it touches a combination of 1 to 9 records (the threshold, 10, less 1), and the combinations of the facts still published are formed again, until none is left. Small cells are settled first, so a fact is not withheld for the empty combinations around a cell that other facts set apart.
- **Where zeros are disclosive** (they are, by default) an empty combination that the rules' texts allow also withholds the facts it differs in, however many single changes it lies from a combination the records hold. What a withheld fact is does not depend on the order of the facts.
- **A fact that leaves too few rows uncovered is withheld too.** The table's `rowCount` less a fact's `k` gives the number of rows its `when` does not cover, so a `when` that leaves fewer than 10 rows uncovered, or none where zeros are disclosive, withholds its fact. A withheld fact with a `when` writes `sampleSize: {"min": 0}`, because the band of the rows it covers would give their number back to a reader who differences it against another fact's `when`.
- **The texts are read as AND, OR and NOT.** `A` TRUE beside `A OR id = 'x'` not TRUE is known to be no row's, so a containment the rules' texts show is not taken for one the records show. What the parts mean (`x > 2` beside `x > 1`) is not read, which errs toward withholding. Rules that share too many parts to be read in 2^17 readings are taken to rule nothing out, which also only withholds more.

A withheld fact is written `C` in the document, as every withheld group of a level histogram is, and the summary counts it as `D` (secondary suppression):

```text
Profiled exposes[orders]: 1 column, 3 values published, 2 withheld.
Withheld, by the check (CL_CONF_STATUS code): D (secondary suppression) 2.
Fact orders.big: withheld by the check (D, secondary suppression).
Fact orders.big_or_x: withheld by the check (D, secondary suppression).
Fact orders.open_status: its share is published, as rounded counts.
```

This is the output of a profile of 301 records, one of which, `x`, lies outside the rule `amount >= 10`, for the facts `amount >= 10`, `amount >= 10 OR id = 'x'` and `status = 'open'`. The two overlapping facts differ by that one record, so both are withheld, and the third is published. 0.38.0 published all three, and a reader could take the one record from the first two.

What this does not cover: a fact's overlap with a histogram's cells, a column's counts or a relationship's counts, and facts of two exposes that the data owner reads from the same records, which it takes for two tables. A threshold makes differencing harder and cannot rule it out. Noise does, and [a release under differential privacy](#releasing-a-table-under-differential-privacy) is the way to publish counts with noise. A profile that lists facts may therefore differ from one that 0.38.0 wrote, and its digest with it: see [Changes in 0.39.0](../upgrading.md#changes-in-0-39-0).

A request is refused before any record is read, each with its own event code, when it is used beside `--bundle`, `--env` or `--expose`, when the contract is a stage-1 bundle archive, when the request file is not a regular file, is too large, is not UTF-8 or is refused by flux-stats, when its contract digest is not the contract file's (run `fluxsim init` again), when a table, column or domain is not shared by the contract and the profile, when `--fractional-bits` differs from the request's, and when a listed table has no `--source` or a `--source` names a table the request does not list.

### Consumer queries

*(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))* A request of format 1-1-0 can list consumer queries (PROFILE-REQUEST-SPEC 1-1-0, section 6). Through 0.41.0 the profile named each under `Not measured` and answered none. Now it answers a query with its rate, in a `queries` section of the document: how many of its unit's records the query keeps.

A query lists a `name`, its `sql`, a `unit` and, optionally, a `groupBy`. This request, written by hand, asks the share of a library's membership cards held at the `family` tier:

```yaml
"queries":
  - "name": "family_cards"
    "sql": "SELECT member_id FROM cards WHERE tier = 'family'"
    "unit":
      "table": "cards"
```

```bash
fluid profile contract.yaml --source cards=cards.ndjson --request request.yml --out library.profile.json --allow-non-dp-release
```

```text
Queries: 1 of 1 published whole.
```

The document answers it with one `levelHistogram/1` over `false` and `true`. `k` is the unit's records and the `true` count is the rows the query returns, each published as a count rounded to a multiple of 5 like any other:

```json
{"name": "family_cards", "statistics": [{"definition": "levelHistogram/1", "levels": ["false", "true"],
  "groups": [{"group": "", "k": 910, "levelCounts": [595, 310], "status": "F"}], ...}]}
```

The table held 908 records, 311 of them at the `family` tier. With a `groupBy`, the histogram has one group for each level of that column, and a profile that holds a grouped query is format 1-3-0:

```json
"groups": [{"group": "basic", "k": 320, "levelCounts": [230, 90], "status": "F"},
           {"group": "family", "k": 310, "levelCounts": [215, 95], "status": "F"},
           {"group": "plus", "k": 280, "levelCounts": [195, 85], "status": "F"}]
```

That is the query `SELECT member_id, tier FROM cards WHERE valid_to IS NULL` with `"groupBy": "tier"`: the cards still open, by tier.

**What a query may be.** A query is answered when it keeps some of its unit's records and changes none:

- It is one outer `SELECT` of columns, from exactly its unit, with at most one `WHERE`. A join, `DISTINCT`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, a window, an aggregate, a set operation or a subquery in the `WHERE` is not answered.
- Its `unit` is a table of the request, or a view that itself only keeps some of one table's rows (`SELECT ... FROM table [WHERE ...]`). A query over a view carries the view as its one `WITH` entry. This one counts the open cards that are at the `plus` tier, out of the open cards (`k` is 265, and the `true` count 85):

```yaml
  - "name": "open_plus_cards"
    "sql": "WITH \"v\" AS (SELECT * FROM cards WHERE valid_to IS NULL) SELECT \"v\".\"member_id\" AS \"member_id\" FROM \"v\" AS \"v\" WHERE \"v\".\"tier\" = 'plus'"
    "unit":
      "sql": "SELECT * FROM cards WHERE valid_to IS NULL"
```

- Its `groupBy` names a column of the unit's records that the query also returns under the same name, and whose type declares its levels (an `enum(...)` or a boolean). The groups are those levels, whatever the records hold.
- A condition must not be able to fail on a row's value. A cast, arithmetic, a `CASE` or a function off the allowed list is refused. Compare columns with constants of their own type, joined by `AND`, `OR` and `NOT`.
- A unit may aggregate only when it counts entities: one table's rows grouped by the child column of a declared `many_to_one` relationship, as in `SELECT branch_id, count(*) AS n FROM cards GROUP BY branch_id`. Its records are then the relationship's parents, and a query over it is checked together with the relationship's children-per-parent bins. Any other aggregate unit is not answered.
- A request holds at most 1,024 queries, and at most 64 are answered over one unit.

What is not answered is named under `Not measured`, with its reason, and the rest of the profile is written. These lines are from requests run on `main`. The first query groups its rows, the second joins a table the request does not list, the third casts a column, the fourth groups by a column with no declared levels, the fifth is the 65th over its unit, and the last one's unit aggregates by a column that keys no relationship:

```text
Not measured: query per_member: fluid profile answers a query that keeps some of its unit's records: it groups its rows.
Not measured: query joined: the check refuses the query: the query names the table 'branches', which is not one of the tables the request lists (['cards']) and not a WITH entry.
Not measured: query cast_cond: a condition of its query or its unit's view could raise an error that depends on a row's value, so fluid profile does not run it: compare columns with constants of their own type, joined by AND, OR and NOT.
Not measured: query by_branch: its groupBy branch_id is a column whose type declares no levels.
Not measured: query q64: past the 64 queries over one unit that fluid profile answers.
Not measured: query busy_branches: a unit that aggregates is answered only when it groups one table's rows by an entity they belong to.
```

The report counts the queries: `Queries: N of M published whole.`, with `, K in part.` when a grouped query publishes some of its groups.

**The queries of a unit are checked together.** A query's two cells pass the output checks as a fact's do. Queries over one unit, and the facts of the same table, are then checked as one set, since two queries that differ by one record give that record back by differencing. Each published cell of the table's columns is held in the set too: an ungrouped level histogram, an ungrouped histogram of a number or timestamp column, or the rows with a value where a column's `count` or `nullCount` is published. A query that would give back a small cell is withheld with `D`. Two queries that differ only by the cards of one member, `valid_to IS NULL` and `valid_to IS NULL OR member_id = 7`, are both withheld:

```text
Queries: 0 of 2 published whole.
Query open_cards: withheld by the check (D, secondary suppression).
Query open_or_member_7: withheld by the check (D, secondary suppression).
```

A table's records are counted one way in a run: as its rows, as its entities by one column, or as the parents of one relationship's children. A query whose unit counts a table another way than a fact or an earlier query does is named, and not answered.

**Before any record is read.** Whether a query is answered, with the shape, `groupBy`, condition and bound rules above, is decided before any record is read. [`--strict`](#asks-the-profile-does-not-form-strict) refuses a request with such a query. What only the records decide (a withheld cell, a statement that failed) is named and never refused. If a statement fails because of the records (an error, a time-out, running out of memory, a value that does not load), every query of the run is withheld with one message, so the run says at most that some statement failed.

**How a query runs.** The query's text is untrusted. It is parsed and checked against closed lists of expression classes and functions, and bounds. It is then built again from the checked tree, and that text is checked a second time. Only the rebuilt text runs, in a DuckDB process of its own: a bare environment with no inherited descriptors, file-size, CPU and memory limits, an in-memory database that cannot reach files, load extensions or change its settings, one `SELECT` per statement, and only counts and bits come back. A request from a source you do not trust still belongs in a container.

**A private release answers a query with noise.** *(since 0.43.0)* Through 0.42.0 a private release named each query under `Not released`. Now a query that passes the checks above gets a `queries` entry whose rate is two noisy cells (`false`, then `true`) for each group, and which states its `unit`. See [Queries answered with noise](#queries-answered-with-noise).

### Asks the profile does not form: `--strict`

*(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* The request is read whole. An ask that `fluid profile` does not form is named in the report under `Not measured` (under `Not released` with `--privacy-unit`), with its reason, and the rest of the profile is written. A listed query is named, never printed: its text is not kept.

`--strict` turns that into a refusal before any record is read. It refuses a request when the request or the contract alone shows that an ask cannot be formed:

- a workload;
- a consumer query that `fluid profile` does not answer. *(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))* A query is answered where it can be: see [Consumer queries](#consumer-queries). Through 0.41.0 every consumer query was refused;
- a metric, statistic, rank correlation, grouping, date pair, calendar, relationship date or exposure over a column the profile does not read, over a key of a counted relationship, or over a column whose type rules it out;
- a fact whose rule `fluid profile` cannot measure;
- more entries than a profile holds;
- any ask of a relationship the contract does not declare or the profile does not read.

With `--privacy-unit`, `--strict` refuses instead the kinds a private release does not form: a workload, date pairs, a calendar, relationship dates and exposure. *(since 0.43.0)* A consumer query is no longer one of them.

An ask that only the records leave unanswered, such as a small cell, a column with no published date span or a value that is not a whole day, is named under `Not measured` and never refused. Without `--request`, `--strict` is refused.

The command exits 1, names each ask and its reason, and writes nothing. This request asks for the children per parent of `waterings(watering_id)` to `beds(bed_id)`, a relationship the contract does not declare:

```text
CLI command error
❌ profile_request_not_formed  [ERR_PROFILE_REQUEST_NOT_FORMED]
  detail: --strict: the request asks for 1 item fluid profile does not form
  the contract declares no such relationship: children per parent of waterings(watering_id) to beds(bed_id)
  read: nothing: no record was read
  next: leave --strict out to profile what fluid profile forms, with each of these named under Not measured, or write the request without them
```

Without `--strict`, the same request is profiled, and the report says:

```text
Not measured: children per parent of waterings(watering_id) to beds(bed_id): the contract declares no such relationship.
```

With `--privacy-unit`, a request for date pairs and a calendar is refused the same way:

```text
CLI command error
❌ profile_request_not_formed  [ERR_PROFILE_REQUEST_NOT_FORMED]
  detail: --strict: the request asks for 3 items fluid profile does not form
  a private release forms no date pair: date pair planted to sprouted of beds; date pair planted to harvested of beds
  a private release forms no calendar: calendar of beds.planted
  read: nothing: no record was read
  next: leave --strict out to profile what fluid profile forms, with each of these named under Not measured, or write the request without them
```

`--strict` with no `--request` is refused:

```text
CLI command error
❌ profile_strict_needs_request  [ERR_PROFILE_STRICT_NEEDS_REQUEST]
  detail: --strict refuses a request that asks for what fluid profile does not form, and --request names none
  read: nothing: no record was read
  next: give --request, or leave --strict out
```

## Releasing a table under differential privacy

*(since 0.60.0, not released yet)* In a 0.8.0 contract, the rules for releases (`privacy`) stand in
the contract's extension `io.github.agenticstiger.forge.privacy`. See
[Forge's parts in a 0.8.0 contract](../advanced/forge-extensions.md).

*(since 0.38.0, [forge-cli #1040](https://github.com/Agenticstiger/forge-cli/pull/1040))* With `--privacy-unit`, `--request`, `--rho` and `--release-record`, the profile is a release of one table's requested statistics under zero-concentrated differential privacy, a profile of format 1-2-0, or 1-4-0 once it holds a rank correlation or a follow, or, *(since 0.43.0)*, 1-5-0 once it holds a null count, a noisy history or a noisy query, or, *(since 0.45.0)*, 1-6-0 once a history holds structural pairs. It holds a noisy level histogram of each required `enum` column the request lists, a noisy histogram of each required number, date or timestamp column on public bins, and noisy clique marginals chosen with OpenDP's AIM or, with `--clique-method mst`, its MST. *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* A request can also ask for noisy rank correlations, and a clique can hold a number or timestamp column. The selection needs the `[privacy]` extra, `pip install 'data-product-forge[profile,privacy]'`, and only when a selection runs.

```bash
fluid profile contract.fluid.yaml --request orders.request.json \
  --source orders=./orders.csv --privacy-unit orders --unit-key customer_id \
  --max-rows-per-unit 3 --rho 1 --release-record orders.release-record.json
```

- **The privacy unit is an entity.** *(since 0.39.0, [forge-cli #1066](https://github.com/Agenticstiger/forge-cli/pull/1066))* `fluid profile --help` says so too. One row of `--privacy-unit`, or with `--release-table` a child table through one declared relationship, or with `--unit-key COL[,COL]` the rows of one table that share a key. Each entity contributes at most `--max-rows-per-unit` rows and counts at most `--max-rows-per-cell` in one cell, so the stated loss holds for each entity and for each row of it.
- **A `--rho` above 1 is refused.** *(since 0.44.0, [forge-cli #1163](https://github.com/Agenticstiger/forge-cli/pull/1163))* `--rho` takes a number above zero and at most 1. A larger value is refused before any record is read, from `--rho` or from the record under `--rederive`, and no flag lets it through. Through 0.43.1 a `rho` above 1 printed a warning and the release went ahead.

  ```text
  ❌ profile_release_rho_above_ceiling  [ERR_PROFILE_RELEASE_RHO_ABOVE_CEILING]
    detail: rho 2 is above 1, the most total privacy loss a release may state
    written: nothing
    next: give --rho 1 or less; 0.25 or less is the usual choice for a profile that seeds generated data
    read: nothing: no record was read
  ```

  A release record that states a `rho` above 1 is refused by `--rederive` with `the release record states rho 2 is above 1, ...`, and the next step is a new release at `--rho 1` or less, with a new release record. The first release example in `fluid profile --help` uses `0.25`.
- **A rank correlation carries a row floor.** *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* Each noisy rank correlation carries `--row-floor` as its public `rowFloor`, 1000 by default. Its sensitivity for one row is 4 / (floor + 1) for Kendall's tau and 9 / (floor + 1) for Spearman's rho, times the rows one unit contributes, counted as at least two in a keyed or related release.
- **The cliques are chosen with AIM or MST.** *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* `--clique-method mst` chooses them with OpenDP's MST instead of its AIM. The profile records the method, the OpenDP version and the tenth of `rho` the choice cost in `cliqueSelection`. A clique that holds a number or timestamp column is released as `cliqueMarginal/2` on the public bins of the column's declared range, and the bins are never chosen from the data.
  - *(since 0.44.0, [forge-cli #1136](https://github.com/Agenticstiger/forge-cli/pull/1136))* MST measures every column's one-way marginal first, with half of the selection share, and so pairs the columns that depend on each other. Its selection step runs on the largest budget whose composed loss fits its share, so it chooses cliques for up to the 32 columns a release offers a selection, and the choice still costs at most a tenth of `rho`. Through 0.43.1, from six columns on, OpenDP 0.16.0 (the `[privacy]` extra's pin) could refuse MST's selection step, and the release stopped with `profile_release_selection_failed`. An MST release can choose other cliques than on 0.43.1. AIM, the default, is unchanged, and so is a release re-derived from its record.
  - *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* AIM no longer stops on a model fit that holds a non-finite number. AIM scores each candidate clique against a model it re-fits after every measurement, and on a wide table with many levels a fit could return finite potentials and non-finite marginals, so OpenDP stopped with `profile_release_selection_failed` after minutes of work and released nothing. The estimator AIM is given now repeats such a fit from scratch, then with mbi's stable message passing, and uses the first finite model. It reads only the noisy measurements OpenDP has already taken and the public domain, never the records, and makes no query, so it is post-processing: `--rho`, the selection share (a tenth of it), the budget of every measurement and every noise scale are unchanged, and a fit that is finite is returned exactly as before.
  - *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* On some tables, such as one with many levels in several columns, AIM's first round admits no pair at the model size it allows and chooses no clique. The release then holds one-way marginals only and prints a `WARNING` line after the cliques line that names `--clique-method mst`. The warning says that a new release with `--clique-method mst` chooses a tree of pairs on the same budget and spends a new privacy loss on the same records. The release record already states the empty list. A re-derivation prints no warning, and AIM's rounds and size cap are unchanged.
  - *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A failed selection names the method that failed (`choosing the cliques with aim failed`) and, for AIM, that `--clique-method mst` runs on the same budget and scores lower on the NIST CRC benchmark. OpenDP's own text is still never printed.
  - *(since 0.45.0)* The selection keeps the programs JAX compiles, in `~/.cache/fluid/jax` (or under `XDG_CACHE_HOME`), a directory it creates mode 0700 and uses only while it is the user's, mode 0700 and not a link. The programs hold no values taken from the data. On a repeat selection of a table of the same shape the CPU time fell from 51 s to 33 s in the measurement. `FLUID_JAX_CACHE_DIR` names another directory and `FLUID_JAX_CACHE=off` turns the cache off: see [Environment variables](../advanced/environment-variables.md).
- **The unit can follow its child rows.** *(since 0.40.0, [forge-cli #1074](https://github.com/Agenticstiger/forge-cli/pull/1074))* `--follow PARENT.COL[,COL]=CHILD.COL[,COL]:MAX` makes the unit a row of the privacy unit's expose with at most MAX of its children through that relationship. Repeat it for a tree. The profile names the follows in `privacy.privacyUnit.follows` (format 1-4-0), and the tree is checked before any record is read. `--follow` is not combined with `--release-table`, `--unit-key` or `--max-rows-per-unit`. This unit is an account with up to 3 invoices, each with up to 2 lines:

  ```bash
  fluid profile billing.fluid.yaml --request billing.profile-request.yml \
    --source account=./account.csv --source invoice=./invoice.csv --source line=./line.csv \
    --privacy-unit account --follow account.id=invoice.account_id:3 \
    --follow invoice.invoice_id=line.invoice_id:2 --rho 1 --release-record billing.record.json
  ```

- **A request can ask a table's noisy null counts.** *(since 0.43.0)* For each column whose `nullCount/2` the request lists, and that is not a key, the release writes one `nullCount/2` of two noisy cells, the known records and then the NULL ones. It is a count table of its own, charged like any count table of its table (`m_T`, so the cap of a followed table counts), and it joins no clique. A release whose request asks for none is byte for byte what it was.
- **A request can ask a followed table's noisy history.** *(since 0.43.0)* When the request asks a table's `history: {}` and the unit follows into that table (the unit's own expose has none), the release writes the table's `versionsPerEntity`, `firstStart`, `versionLength`, `chain`, `lastVersion`, each tracked column's `initial` and `transitions`, and `reasons`, on the same public ladders an exact history uses. Each member is a count table over the followed table, charged `m_T`, with an equal share of the budget of its own, and every cell is published: nothing is withheld. Under one parent row the cap is spent on whole entities. An entity is kept with all of its versions or dropped with all of them, by a priority that reads only that parent's rows, and an entity with more versions than the cap is not described. A release whose records put one entity's versions under two parent rows is refused (`profile_release_entity_units`) before anything is written. The unit's own expose, a table the unit does not reach and a table with no validity window are named under `Not released` with the reason.
- **A history can follow a key into a public table.** *(since 0.45.0, [forge-cli #1165](https://github.com/Agenticstiger/forge-cli/pull/1165))* When the request asks a followed table's history and counts a relationship out of it (`marginalHistogram/1`) into a table the contract marks `Public`, the unit does not reach and the exact profile would [publish whole](#reference-tables-published-whole), the history tracks the foreign key by that table's keys, with noisy `initial` and `transitions` like any tracked column. The table is written whole in the profile's `references` section, read from its own `--source` after the source and output checks. Its rows are the same in every neighbouring data set and cost no privacy loss, but a profile that holds `references` is graded below P3: the report and the release record say so and name the tables, and `--rederive` computes that statement again.
  - **Never written whole:** a table the unit reaches, and a table that declares a relationship, or an aggregate invariant over another table's rows, leading through any chain of them into a table the unit reaches. A key into one, into a table the exact profile leaves out, or of more than one relationship is named under `Not released` with the reason. A key whose history part the cell cap leaves out publishes no table and states no grade.
  - **Refused before anything is read:** a contract that repeats an `exposeId` (`profile_release_expose_repeated`), and a public table's `--source` at the location of another table the release reads (`profile_release_reference_source_shared`). A value of the key that is none of the table's keys refuses, naming the column and the row.
- **A request's consumer queries are answered with noise.** *(since 0.43.0)* See [Queries answered with noise](#queries-answered-with-noise).
- **The budget.** A tenth of `rho` chooses the cliques, and the rest is split equally over the count tables. *(since 0.45.0)* A request of format 1-4-0 that carries `weights` splits it by class instead: see [Splitting the budget by class weights](#splitting-the-budget-by-class-weights). The report names the unit, the loss and its split, each table's noise scale, the cliques, an informational conversion to (epsilon, delta), and every requested item that is not released, with the reason.
- **The release record.** The noise is drawn from a seeded randomness source that is recorded in `--release-record`, created readable by its owner alone, and the file must not exist for a new release. Keep it inside the data owner's boundary: with the record and the profile, the noise can be taken off. `--rederive` with the existing record draws the release again and writes the profile only when its digest is the recorded one. *(since 0.45.0)* The record gains a `weights` block: see [Splitting the budget by class weights](#splitting-the-budget-by-class-weights).
- **Nothing that depends on the records** is printed, logged or recorded outside the noise. A refusal names a column and a row, never a value or a count.

### Splitting the budget by class weights

*(since 0.45.0)* A profile request of format 1-4-0 can carry `weights`: a whole number from 1 to 1,000,000 for each class of statistic it asks for. The nine classes are `cliques`, `columns`, `dates`, `history`, `linked`, `nullCounts`, `queries`, `rankCorrelations` and `relationships`. `fluid profile --privacy-unit` splits `--rho` by them, where 0.44.0 gave every part the same share.

Before any record is read, each noisy part of the plan gets a class, decided by the plan alone (a clique column's histogram counts as `cliques` only when its table selects cliques, else as `columns`). Then:

- A class with at least one part gets `floor(weight * rho / W)` at 12 decimal places, where `W` is the sum of the weights of the classes that have a part. A class that has no part takes no share, so it does not enter `W`.
- The class's share is split equally between its parts. When the class serves a clique selection, a tenth of it goes to the selection first (a follow release divides that tenth between the tables that select).
- A part the cell cap leaves out keeps its share unspent: nothing moves to another class.
- A class whose part share is zero at 12 places is refused before any record is read (`profile_release_rho_too_small`), naming the class and `rho`.

For a gym release at `--rho 1` whose request weighs `columns` 3 and `history` 1, and that holds only those two classes, `W` is 4: `columns` gets 0.75 and `history` 0.25, and each share is divided equally between that class's parts.

**The data owner decides.** `--class-weights CLASS=N[,CLASS=N]...` replaces the request's weights, or sets weights for a request that has none. It names every class the request asks, once, each a whole number from 1 to 1,000,000, and anything else is refused with `profile_release_class_weights`, which lists the classes the request asks. `--ignore-request-weights` sets the request's weights aside, and the release splits as before.

```bash
fluid profile gym.fluid.yaml --request gym.profile-request.json   --source members=./members.csv --privacy-unit members --unit-key member_id   --max-rows-per-unit 3 --rho 1 --class-weights columns=3,history=1   --release-record gym.release-record.json
```

- The two flags conflict: `--class-weights` with `--ignore-request-weights` is refused with `profile_release_weights_conflict`.
- Both belong to a new private release. With `--rederive` they are refused with `profile_release_rederive_disagrees`, because `--rederive` takes the weights from the record.
- Both are flags of the private release, so a call that gives them without `--privacy-unit` is refused before any record is read, and `--allow-non-dp-release`, which writes no private release, refuses them with `profile_non_dp_with_release`.

**What the report says.** Before anything is read, the report and standard error carry a `Budget by class` line that holds names, weights and shares and no count: `Budget by class (the request's weights): columns rho 0.75, history rho 0.25.` With `--class-weights` it reads `(the owner's weights, --class-weights)`, and with `--ignore-request-weights` it says the request's weights are set aside and `rho` is split as it is without weights. A request without weights, with neither flag, is split and recorded exactly as before.

**The release record.** The record gains a `weights` block: its source (`request`, `owner` or `none`) and each class's weight and `rho`. `--rederive` computes the split again from the record and the request and refuses any difference (`profile_release_record_mismatch`). A record that holds a `weights` key is refused by an older fluid, so re-derive a record made by 0.45.0 or later with 0.45.0 or later. A record written without a `weights` block, as every record 0.44.0 wrote, re-derives only against a request that holds no weights. Against one that does, `--rederive` refuses it as a mismatch, and the way on is a new release, with `--ignore-request-weights` for the split 0.44.0 used.

### What a private release states about its noise

*(since 0.45.0)* A private release that follows into a table whose history tracks a column with a [ruled-out move](#moves-a-contract-rules-out) lists the moves as `structural` pairs and writes each pair's cell as the text `0`. The noise of that cell is drawn and discarded, so every other cell keeps the draw it has without the rule and the charge is unchanged. Records that hold a ruled-out move refuse the release (`profile_history_move_ruled_out`), checked over every record read and again over the rows the bounding keeps, naming the table and the column and nothing else, and nothing is written. A release with no ruled-out move is byte identical to before.

The profile's `privacy` block also states what the noise covers, as `covers`:

- `covers: full` when the document holds nothing published without noise.
- `covers: partial` with `leavesOut` when it does, naming each such part: a reference table the unit reaches, a statistic without noise, a grouping by a column that is not a category, a sample size band of one value. It never names a value or a count. A reference table the unit does not reach and that relates into no table it reaches is fixed public data and needs no entry.

A document of format 1-6-0 whose `privacy` block states no consistent cover (no `covers`, a `leavesOut` without `partial` or the reverse, or a `leavesOut` that is not 1 to 64 distinct texts of 1 to 256 characters with no control character) is refused when it is written.

Where the scan cannot classify something in the document, the release is written as before (the earlier format, no pairs, no cover), and its record carries `cover: "unstated"` among its options, so `--rederive` can compute the grade again. `--rederive` accepts such a record of a follow release and computes its grade again. It also checks a follow release's record options against the ones it writes for the document it drew: a record that states a cover or a grade the data does not give is refused with `profile_release_record_mismatch`. Any other option a record does not know is still refused.

### Queries answered with noise

*(since 0.43.0)* A consumer query that passes the same checks as for an exact profile gets a `queries` entry in a private release. Its rate is two noisy cells for each group, the records of its unit the query does not return (`false`) and those it does (`true`). It is a count table of its own, with a share of the budget of its own, and it states its `unit`:

- `{table: T}`: the query counts the records of `T`, or of a view that keeps some rows of `T`. It is charged `m_T`, so `T` must be a table the unit reaches.
- `{table: T, by: [columns]}`: the query counts groups of `T`'s rows. The columns are the child columns of a relationship the unit follows, and the charge is `m_P` of the parent, or they are the natural entity of `T` where the release holds `T`'s history, and the charge is `m_T`.

A query that cannot be charged is named under `Not released` with its reason, and never a count. A statement that fails because of the records withholds every query of the release, each named with the reason. The disclosure checks of an exact profile do not apply to a noisy release, since noise stands in for them, and an exact profile writes no `unit`. The release record re-derives the same bytes.

## The contract's `privacy` block

*(since 0.45.0)* A contract of schema 0.7.7 can state the owner's privacy rules for a release in a top-level `privacy` block. `fluid profile` and [`fluid privacy-audit`](./privacy-audit.md) enforce it. Each rule tightens forge's defaults, except `formalDpRequired: false`, the owner's explicit opt-in to an output-checked release.

| Member | What it says |
|---|---|
| `unit` | The privacy unit: its `expose`, and a `key` column when one entity spans several rows. |
| `maxRho` | The most total privacy loss one release may state, at most 1. |
| `formalDpRequired` | Whether a release must hold a formal differential privacy guarantee. True by default. |
| `minimumCell` | The smallest cell an output-checked release may publish, at least 10. |
| `sensitiveColumns` | The columns that leave only under the formal guarantee. |

```yaml
privacy:
  unit: {expose: members, key: member_id}
  maxRho: 0.5
  formalDpRequired: true
  minimumCell: 20
  sensitiveColumns:
    - {expose: members, column: postcode}
```

Every refusal comes before any record is read and names the block's member and the flag, never a count of records:

- **An output-checked profile needs two opt-ins.** The owner's `formalDpRequired: false`, which permits it, and `--allow-non-dp-release`, which asks for it. The report names both. A block that leaves `formalDpRequired` out, or sets it true, refuses the profile (`profile_policy_needs_formal_privacy`) whatever the flags say. A contract without the block keeps the `--allow-non-dp-release` opt-in alone.
- **`minimumCell` raises the output check's threshold of 10.** The document states the raised rule under the name `contract-privacy`.
- **A sensitive column is left out.** It is taken out of the contract the output-checked profile is planned from, so no statistic, relationship, fact, consumer query, history or table released whole reads it. The report names the columns the block leaves out, an ask that reads one is not measured, and a fidelity block (`--bundle`) that names one is refused naming the block. An expose whose every column is sensitive is refused (`profile_policy_withholds_every_column`). A column the contract ties to a sensitive one is withheld with it, and named: the other side of a relationship key, a column a relationship's `sharedColumns` copies, the columns that carry one `sharedAttribute`, the other end of a validity chain, the entity's `lifecycle.activation` column and the window's start, the `to` columns of a functional dependency whose `from` column is listed (and the reverse with `bothWays`), the target of a `derive` that reads it, and the column a bare `derive` or a named aggregate copies. Correlation the contract does not declare is not followed. A public table that holds a sensitive column is never copied whole, by an output-checked profile or by a private release that follows a key into it.
- **A private release is held to `maxRho` and the unit.** A release above `maxRho` is refused (`profile_release_rho_above_policy`), and so is one re-derived from a record that states more. When the block names `unit`, a release names that expose as `--privacy-unit` (`profile_release_unit_not_policy`). When it also names a `key`, the release takes the unit's own rows by `--unit-key` with that one column. Without a key, a unit of several rows of the expose, or one that follows its child rows, is taken: it is larger than one row.
- **An `--env` overlay may not change it.** An overlay that changes, adds or removes the block is refused (`profile_privacy_policy_overlay`, `privacy_audit_privacy_policy_overlay`): only the contract itself sets it. So is an overlay that adds an expose or a column the contract does not declare, or that takes away a tie to a listed column, such as a rewritten relationship key. `fluid bundle --env` refuses such an overlay before it writes (`bundle_privacy_policy_overlay`), in every bundle format.
- **A bundle built with `--env`.** `fluid bundle --env` compares the overlaid contract with the contract alone and, when the block, every tie to a column it lists, and the exposes and columns it was written for are unchanged and the block is enforceable on both, writes `"privacyBlock": "unchanged"` into the `source` block of `MANIFEST.json`, beside `env` and outside the merkle root. A bundle without that record, of a contract that carries the block, is refused with a hint to rebuild it. A bundle of a contract without a `privacy` block is unchanged.
- **A block that cannot be enforced as written** (a member the schema does not have, a value of the wrong type or range, an expose or column the contract does not declare) refuses the profile (`profile_privacy_policy_invalid`) and the audit (`privacy_audit_privacy_policy_invalid`). `fluid validate` checks the block, says when it could not, and adds a note for each column the block withholds because the contract ties it to a listed one. A note does not fail `--strict`.

An ask over a column the block withholds ends under `Not measured` with the column and the block's reason. A history ask over a withheld column is refused when the profile is planned, so `fluid profile --strict` stops on it before any record is read.

## What leaves: the output checks

Every value is checked before the document is written. The checks are ACRO's defaults (ACRO 1.1.0, from the SACRO project). The document names them as the rule `acro-default`:

| Check | Rule | A withheld value's code |
|---|---|---|
| Threshold | a count of 1 to 9 records is withheld | `A` |
| Zeros | a count of zero is withheld | `A` |
| Rounding | every published count is a multiple of 5, and a positive count that would round to 0 is withheld | `A` |
| Contributors | a sum is withheld when fewer than 10 records hold a non-zero value: a sum of 0s and 1s is a count | `A` |
| Two values or fewer | a sum is withheld when its records hold at most two values: with `min` and `max` published, it would give each count back | `C` |
| Dominance (2, 0.90) | a sum is withheld when 1 or 2 records make up 90% of it | `O` (one), `T` (two) |
| p-ratio 0.10 | a sum is withheld when what is left after the 2 largest records is below 10% of the largest | `M` |
| Order statistics | a `min`, `max` or quantile is published only when at least 10 records hold that exact value | `A` |
| Means | a `mean/1` is published only when the column's `count` and `sum` are, and when its values on the grid pass the `sum` checks too, because values less than one grid step apart floor to one value. Next to the exact `sum`, `Sx` also gives the total of what the values lose below their grid points, so that total must pass the `sum` checks as well. Its `k` is rounded like every count | the code of the check that failed |

A withheld value keeps its SDMX `CL_CONF_STATUS` code and carries no value: a withheld `mean/1` group holds its code and no `k` or `Sx`, and FLUX scores it as censored, never as zero. Every metric also carries `sampleSize`, the band its number of records lies in. For a withheld count the band is `0` to `9`, and for a published one it is the counts that round to it. Neither says more than the code or the rounded count.

*(since 0.33.0, [forge-cli #965](https://github.com/Agenticstiger/forge-cli/pull/965), [forge-cli #967](https://github.com/Agenticstiger/forge-cli/pull/967))* A withheld group or cell of a histogram, and a withheld group of a `quantile/1`, is written `C`, whatever withheld it. A code that names the check tells a reader a range: `A` says that a cell holds fewer than 10 records. In the worst case a reader knows the group's total and the exact size of each published cell, and then cells of 10, 9, 9 and 10 records written `F`, `A`, `A` and `F` give both withheld cells as 9. A histogram group with a withheld cell, whose count is `null`, and a withheld quantile group read like this in the document, shown here with spaces added and each object taken from its own `groups` list:

```text
{"binCounts": [40, 360, null], "cellStatus": ["F", "F", "C"], "group": "", "k": 400, "status": "F"}
{"group": "", "status": "C"}
```

So `C` has two meanings in a document, a sum over at most two values and any withheld value of a histogram or a `quantile/1`, and the statistic it sits in tells them apart. The summary still counts each withheld value by the check that withheld it, which the document does not say. Every other statistic, and every column metric (`min`, `max` and `quantiles` among them), keeps the code of its check.

A profile that 0.32.0 wrote still reads, because flux-stats' reader accepts every `CL_CONF_STATUS` code.

Two consequences to expect:
- A column with 1 or 2 distinct values withholds its `distinctCount`: it rounds to 0, and a published 0 would read as a zero cell.
- If any one quantile level's value is held by fewer than 10 records, the whole `quantiles` metric is withheld.

::: warning No privacy guarantee
These are output-checking conventions only. No privacy or anonymity guarantee is made or implied. ACRO's tools assist human output checkers and do not replace them: read the document before you share it.
:::

### Rounded date extremes

*(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))* The order-statistics rule publishes a `min` or `max` only when at least 10 records hold that exact value. One record often holds a date or timestamp column's earliest or latest value, so through 0.41.0 such an end was withheld. Now an end that fewer than 10 records hold is rounded to a calendar unit and published.

- The units are the UTC calendar day, the month and the year, finest first. A column the contract types `date` has no day unit, since its exact value already is a day.
- The first unit whose bucket holds at least 10 records gives the end. For a `min` the bucket is the one that holds the column's smallest value, and for a `max` the one that holds its largest.
- A `min` is published as the first value of the bucket. A `max` is published as the last value of it: its last day for a `date` column, its last millisecond for a timestamp column. The value has status `F`, as any published value has. The document carries no mark that an end was rounded, and the report names it.
- When no bucket up to the year holds 10 records, the end stays withheld.
- A `range` rule on the column clips a rounded end, so a `max` is never published past the declared end, nor a `min` before the declared start. When a record lies outside the declared range, the end stays withheld and is not clipped. A range rule the profiler does not read leaves the column's ends unrounded.
- A `min` or `max` that is withheld for what a histogram of the same column withholds (`D`) is not rounded.

A published end says that its bucket holds at least 10 records and that no record lies beyond it. It does not say that a record holds that value: a `min` of 2019-01-01 can sit beside an earliest record of 2019-01-02.

The examples use a `visits` table with a timestamp column `visited_at` and a `date` column `visit_day` that hold the same days. Each row of the table below adds 12 visits a day for 60 consecutive days from 2024-06-01 to the records it names. Each row was profiled on forge-cli `main`:

| The records at the end | `visited_at` (timestamp) | `visit_day` (date) | Report |
|---|---|---|---|
| Earliest: 3 visits at 09:00 on 2024-03-02 and 9 more at 15:00 the same day | `min` 2024-03-02T00:00:00.000Z | `min` 2024-03-02, exact: 12 records hold it | `visited_at min to day` |
| Latest: 3 visits on 2024-12-30, and 11 more on 2024-12-05 | `max` 2024-12-31T23:59:59.999Z | `max` 2024-12-31 | `visited_at max to month; visit_day max to month` |
| Latest: 3 visits on 2024-12-30, and 11 more on 2024-10-05 | `max` 2024-12-31T23:59:59.999Z | `max` 2024-12-31 | `visited_at max to year; visit_day max to year` |
| Latest: 3 visits on 2024-12-10 and 11 more on 2024-12-05, and the contract declares a range ending `2024-12-20` | `max` 2024-12-20T00:00:00.000Z | `max` 2024-12-20 | `visited_at max to month; visit_day max to month` |
| The contract declares a range ending `2024-12-15`, and 3 visits lie on 2024-12-30 with 11 more on 2024-12-05 | `max` withheld, status `A` | `max` withheld, status `A` | none |

A range is declared on the column as a rule, for example `validationRules: [{type: range, constraint: "<= '2024-12-20'"}]` on the `date` column. A timestamp column's constraint names an instant, such as `"<= '2024-12-20T00:00:00Z'"`.

The report names each rounded end and its unit, per table, in the summary of a default profile, of a [`--request`](#answering-a-profile-request-request) and of a [`--bundle`](#answering-a-fidelity-block-bundle) table:

```text
exposes[cards]: Rounded extremes: valid_from min to year; valid_to min to year.
```

In the library profile of [Reference tables published whole](#reference-tables-published-whole), the earliest `valid_from` is 2019-01-02 and only 7 records start in January 2019, so no month holds 10 and the `min` is the first day of the year, which 166 records start in. In the document that is `"status": "F"` and `"value": "1546300800000"`, the milliseconds since the epoch of 2019-01-01T00:00:00Z. The `max` of the same column stays withheld (`"status": "A"`), since the year of its largest value holds 1 record. Through 0.41.0 both ends were withheld.

### A table with a contributor key

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* An expose that lists `policy.privacy.contributorKey` (one or more columns that say whose records they are: a member who borrows many times, a club that pays dues many times) is profiled by contributor. Every magnitude check of that table reads one total per contributor instead of one value per record: the `sum`, the ungrouped `mean/1` and each grouped mean (dominance, the p-ratio and the minimum cell, which then counts contributors).

```yaml
policy:
  privacy:
    contributorKey: [member_id]
```

- **The names.** A statistic checked this way names the rule `<rule>-by-contributor` in its `disclosure` field, and `disclosureRules` carries it with the same fields. On the 400 loans, with the key, `disclosureRules` holds `acro-default` and `acro-default-by-contributor`, and the `sum` of `fee` and both `mean/1` statistics carry `"disclosure": "acro-default-by-contributor"`. `count`, `min`, `max`, `distinctCount`, `nullCount` and `quantiles` stay `acro-default`. Without a key only `acro-default` is named.
- **A key only adds strictness.** Every check on the records runs first, as without a key, so records that offset one another inside a contributor never relax it. The checks on the contributors' totals run after. A group withheld without a key stays withheld with one, and a keyed and an unkeyed profile of the same records never differ by a published figure.
- **A negative total withholds the statistic** (`C`) and is named under `Not measured`, for a statistic the profile would otherwise release:

```text
Not measured: loans.fee mean/1: a contributor's total is negative.
Not measured: loans.fee sum: a contributor's total is negative.
```

- **An undeclared key is refused before any record is read.** `fluid validate` does not check this; `fluid profile` does:

```text
❌ profile_contributor_key_refused  [ERR_PROFILE_CONTRIBUTOR_KEY_REFUSED]
  detail: exposes[loans].policy.privacy.contributorKey names patron_id, which the expose does not declare
  read: nothing: no record was read
```

- **A key column read only for the key is never published,** even a column the privacy block withholds. A key column the profile reads anyway is profiled as it would be without a key. A key value that is a list or a map is refused by name, as in any column, and a NaN key part counts as a null one.
- **`activeDays` of a keyed parent table is checked by contributor.** When the parent table of a relationship declares a key, the days each contributor is active are summed first, and the dominance checks and the minimum cell read those totals. The statistic names `<rule>-by-contributor`, and a minimum cell checked this way says that fewer than N contributors (not records) contribute.
- **A distorted profile refuses a `scale` or `shift` rule on a declared key column,** by name and before any record is read, since it would regroup the contributors after the distortion. A `permute` rule on it is accepted:

```text
❌ profile_distorted_key_moved  [ERR_PROFILE_DISTORTED_KEY_MOVED]
  detail: column 'member_id' of 'loans' is the table's contributor key and a scale rule moves it, which would regroup the contributors after the distortion: permute is the one rule a key may carry
  read: nothing: no record was read
```

A table without a key writes the bytes it wrote before.

### Sums of a sensitive column: `sensitiveSums: perturb`

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* Where one or two contributors make up a sum, the output checks withhold it. `policy.privacy.sensitiveSums: perturb` is the owner's opt in to release such a sum of a sensitive number column with keyed noise instead. It is a disclosure control, not a private release, and it exists in forge only: the FLUX engine has no code for it.

```yaml
policy:
  privacy:
    contributorKey: [member_id]
    sensitiveSums: perturb
    perturbation:
      groupBy: [branch]
      basePercent: 20
      secretEnv: FLUID_DISTORTION_LIBRARY
```

The `perturbation` block is optional, and its members are `groupBy`, `basePercent`, and `secretEnv` or `secretKeyring`. A `perturbation` block without `sensitiveSums: perturb` is refused.

- **What it needs.** A `contributorKey`, a secret of at least the usual length (32 bytes), and a sensitive column whose type states a scale: `decimal(p,s)`. A `double`, or a `decimal` with no scale, is refused.
- **Where the secret comes from.** The same places as a distortion's, under the same naming rules: `perturbation.secretEnv` must be a `FLUID_DISTORTION_` variable (`FLUID_DISTORTION_` and then upper case letters, digits and `_`, 1 to 100 characters), and `perturbation.secretKeyring` a `distortion.` entry, so a contract cannot make a run read an operator's other credentials. A name outside them is refused by field, without repeating it. A secret that is unset, empty, too short or not valid UTF-8 text gets one refusal text, and nothing is read:

```text
❌ profile_perturbation_secret_missing  [ERR_PROFILE_PERTURBATION_SECRET_MISSING]
  detail: the distortion secret in environment variable FLUID_DISTORTION_LIBRARY is unset, empty or shorter than the 32 bytes required. Set it where the run reads it (python -c "import secrets; print(secrets.token_urlsafe(32))" makes one); it never goes in the contract.
  read: nothing: no record was read
```

- **What it releases.** The sum and the mean of the column by the declared groups. The total of a grouping is the exact sum of its released cells and carries no noise of its own. The profile is written at the distorted tier in the block (`confidentiality.tier` lists `distorted`), and each perturbed statistic is marked `perturbed`.
- **The bounds.** A cell that is not dominated moves by at most `basePercent` of its largest contributor: 10 by default, never lower. A dominated cell moves by a draw sized from the output rule (the ACRO default, p-ratio 0.10), keyed on the secret, the group, the largest contributor and that contributor's total, so it can move by more than `basePercent`. Every released cell is audited before it is written.
- **When a grouping falls back whole.** Every sum of the column is withheld when a cell is too small or holds at most two values, when a contributor holds a negative amount, or when a released cell does not clear the audit:

```text
Not measured: loans.fee cell perturbation: the cell is too small or holds at most two values, so every sum of the column is withheld.
```

- **Repeated releases are not free.** The same data and secret give the same figures. A change in a contributor other than the largest keeps the cell's draw. The largest contributor of a dominated cell is the natural attacker, since it knows its own change, so the draw is keyed on its total: a change of that total draws afresh, and two releases cannot be differenced into the cell's total. Two draws of one cell still narrow the interval the largest contributor's total is bounded to, which is the known limit of noise infusion. Use one output rule and one secret for a source.
- **Two exposes over one source must agree.** A run refuses two exposes over one source that treat a sensitive column differently, or that disagree on the grouping, key, secret, base share or scale. Two spellings of one dataset that are not linked (for example `s3://b/dues/` and `s3://b/dues/*.csv`), and spellings that differ only in case when the file is absent at validate time, are read as two sources: keep one spelling for a source.
- **A run also refuses** a sensitive column that a `scale`, `shift` or `permute` rule also moves, a sensitive number above the most or the precision, and an output rule that leaves the noise no room.
- **`fluid validate` reports what a run would refuse** from the contract alone. For a contract with no `contributorKey`: `exposes[loans].policy.privacy.sensitiveSums is perturb and the expose declares no contributorKey: declare the primary key columns as contributorKey, so that each record is its own unit`. Each of these findings carries its own `fix`.
- **Without the opt in the bytes do not change.** The review file holds each statistic's distance from the measured figure, stays with the owner and is never published.

An example on 400 invented library loans, where the branch `orchard` is dominated by one member and `yew` by two. Without the opt in, the mean of `fee` by `branch` withholds `orchard` (status `O`), `yew` (`T`) and, by secondary suppression, the other twelve (`D`). With it, all 14 groups are released (`F`). The released sum of a group beside the measured one, which only the owner knows:

| Group | Without the opt in | Released sum | Measured sum |
|---|---|---|---|
| `orchard` | withheld (`O`) | 1755.26 | 2609.50 |
| `yew` | withheld (`T`) | 1173.52 | 1051.00 |
| `meadow` | withheld (`D`) | 497.95 | 496.00 |

The released cells, each read at the column's 2-decimal scale, add to 9236.28, which is the released `metrics.sum`. The measured total is 9977.50. Here `orchard` moved by 34.8 percent of its largest contributor's total with a `basePercent` of 20, because it is a dominated cell.

## Release tiers: `--tier`

*(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* `--tier` adds a `confidentiality` block to the profile and writes it as profile format 1-7-0. The block says how sensitive the source is, which statistics involve a sensitive column and, for the `coarse` and `distorted` tiers, what the profile did to them. The tiers are `full`, `coarse` and `distorted`, and `coarse,distorted` names two. Without `--tier` the profile holds no block and keeps its format and its bytes (its `_producer` line names the forge-cli version that wrote it), and the sensitivity a contract declares changes nothing in it. The examples use 400 invented library loans in `data/loans.csv`, with `member_id`, `branch`, `fee` and `borrowed_on` marked `sensitivity: confidential` in the contract.

`--tier` belongs to the output-checked profile. Beside `--rho` or `--privacy-unit` it is refused before any record is read:

```text
❌ profile_tier_with_release  [ERR_PROFILE_TIER_WITH_RELEASE]
  detail: --tier states what the output-checked profile's owner did before the release, and the private release's flags ask for a release under differential privacy, which does not write the confidentiality block yet
  read: nothing: no record was read
  next: leave out --tier, or the private release's flags
```

### The confidentiality block

```bash
fluid profile contract.loans.fluid.yaml --expose loans --source data/loans.csv --allow-non-dp-release --tier full --out loans.json
```

The block holds the contract's `classification` (the highest of its tables', from `policy.classification` or `metadata.classification`, else `internal`), each column's declared sensitivity under `tables`, the `tier`, and `sensitiveStatistics`: every statistic and column metric anywhere in the document that involves a sensitive column, as an RFC 6901 pointer sorted by pointer, with the columns it involves (its own, the other column of a pair, and the column it groups by). A column is sensitive when its own sensitivity, or its table's classification, is `confidential` or `restricted`. The `tables` of the profile are the same with and without the tier. A consumer query is listed under the sensitive columns it reads, filters on or groups by, a fact under the sensitive columns its rule reads, a calendar entry under its column, a date pair under its start, its end and the column its statistics group by, and a history under its entity, start, end and tracked columns, and under no other. A query whose reads are not known is listed with every sensitive column the profile holds, and a fact whose columns are not known with every sensitive column of its table that the profile holds.

```text
{
 "classification": "confidential",
 "sensitiveStatistics": [
  {"at": "/tables/loans/calendar/0/dayOfWeek", "columns": [{"column": "borrowed_on", "table": "loans"}]},
  {"at": "/tables/loans/calendar/0/month", "columns": [{"column": "borrowed_on", "table": "loans"}]},
  {"at": "/tables/loans/columns/borrowed_on/metrics/count", "columns": [{"column": "borrowed_on", "table": "loans"}]},
  ... 40 more
 ],
 "tables": {"loans": {"columns": {"borrowed_on": "confidential", "branch": "confidential", "fee": "confidential", "member_id": "confidential"}}},
 "tier": ["full"]
}
```

The table is classified `confidential` here, so the list has 43 entries, 11 of them `loan_id`'s although `loan_id` states no sensitivity of its own. With the classification `internal` and the same four columns, the list has 32 entries and none is `loan_id`'s. A contract with no sensitive column and no classification gets `{"classification": "internal", "tier": ["full"]}` and no list.

### Coarse

```bash
fluid profile contract.loans.fluid.yaml --expose loans --source data/loans.csv --allow-non-dp-release --tier coarse --out loans.json
```

`--tier coarse` holds the sensitive columns to coarser figures than the output checks give. The limits are at most 5 bins, 10 levels and `other`, and histogram cells (a bin's or a level's count) in multiples of `max(roundingBase, ceil(0.05 * k))`, where `k` is the group's published count. The block states them in `coarsening`, as `{"maxBins": 5, "maxLevels": 10, "shareStep": "0.05"}`. They are applied before the output checks, so the checks run on the released cells. With the 400 loans:

- `branch` has 14 levels. The 10 most frequent stay (ties by code point) and the rest fold into `other`. Each count is a multiple of 20, since `k` is 400: 20 for each kept level and 120 for `other`. A declared level named `other` is refused before any record is read.
- The histogram of `fee` has 5 bins where it had 10, with counts `80, 80, 80, 80, 60`.
- `member_id` and `borrowed_on` lose their `distinctCount` and `quantiles`. A coarse profile forms no `quantile/1`, `quantiles` or `distinctCount` of a sensitive column, and no statistic over two sensitive columns.

The step also applies to the three counts of a `quantile/2` of a sensitive column (`k`, `binBelow` and `binThrough`), which are differences of such cells. A `quantile/2` group whose coarser counts no longer place the order statistic in its bin is withheld. Every other count stays at the rounding base: a group's own `k` and `sampleSize`, and the counts of a mean's or a support's groups. A rank correlation states its group's `k` exactly. A sensitive foreign key into a table of more keys than the level limit lists the most frequent keys and `other`, as a category's levels are. What the contract's `privacy` block withholds stays withheld, and a sensitive column that block withholds keeps the block's reason.

What a coarse profile does not form is named under `Not measured`, with a reason, and [`--strict`](#asks-the-profile-does-not-form-strict) refuses such an ask before any record is read. These are not formed for a sensitive column: its calendar; a date pair that names it; the dates and exposure of a relationship over it; the monthly means over it when it is a date column; a fact that reads it; the history of a table that holds it; a consumer query that reads, filters on or groups by it; and a statistic grouped by it (a two-way statistic of `cliqueColumns`, a relationship's `groupBy` or `linked` column, and a grouping the contract's dimensions give). With the 400 loans and no request, one line is added:

```text
Not measured: calendar of loans.borrowed_on: a sensitive column of a coarse profile, whose calendar it does not release.
```

A request that asks for quantiles, a number of distinct values and a calendar of sensitive columns gets four such lines, and `--strict` refuses it:

```text
❌ profile_request_not_formed  [ERR_PROFILE_REQUEST_NOT_FORMED]
  detail: --strict: the request asks for 4 items fluid profile does not form
  a coarse profile states no unbinned figure of a sensitive column: no quantiles, no number of distinct values and no quantile without bins: quantiles of loans.fee; distinctCount of loans.fee; distinctCount of loans.member_id
  a sensitive column of a coarse profile, whose calendar it does not release: calendar of loans.borrowed_on
  read: nothing: no record was read
  next: leave --strict out to profile what fluid profile forms, with each of these named under Not measured, or write the request without them
```

A column the contract derives from a sensitive one, and that states no sensitivity of its own, is refused before any record is read, because a coarse profile cannot tell whether it is sensitive. A FLUID SQL `derive` expression or summary counts as a derivation; a `check` equality does not. Any sensitivity FLUID knows is accepted as the label, `confidential` or `restricted` to hold the column to the coarse limits, or a level that is not sensitive to say that it is not:

```text
❌ profile_coarse_derived_not_sensitive  [ERR_PROFILE_COARSE_DERIVED_NOT_SENSITIVE]
  detail: loans.total is derived from a sensitive column and states no sensitivity, so a coarse profile cannot tell whether it is sensitive
  read: nothing: no record was read
  next: label it in the contract ...
```

A coarse profile with `--bundle` is refused before reading, and so is one with a sensitive column when the contract's model cannot be built. A finished document that breaks a limit, or that holds a consumer query or a fact over a sensitive column, is refused rather than written.

### Distorted

`--tier distorted` releases a profile of records that the contract's `scale`, `shift` and `permute` masking rules have moved. The records are read as for any profile, moved in memory by the keyed distortion, and measured. The secret is read as `fluid mask` reads it: from `FLUID_DISTORTION_SECRET`, from the variable that a rule's `params.secretEnv` names (a `FLUID_DISTORTION_` variable), or from a keyring entry named `distortion.<name>`. It must be at least 32 bytes, and it is never written. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `fluid profile` reads the secret from the shell and the keyring only: it reads no project `.env`, and its help says so. The contract needs `exposes[].policy.privacy.masking` rules of those strategies: see [`fluid mask`](./mask.md). These strategies protect against casual reading, not against analysis of structured data: see [Masking that keeps a column's type](../concepts/masking-distortions.md). In the examples below the contract declares `scale` on `fee`, `shift` on `borrowed_on` and `permute` on `branch`, and a `total` column that it derives from `fee` and a `months` column.

```bash
export FLUID_DISTORTION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
fluid profile contract.loans.fluid.yaml --expose loans --source data/loans.csv --allow-non-dp-release --tier distorted --out loans_distorted.json
```

```text
Inside-only review: loans_distorted.inside-review.json. It holds how far the released figures lie from the measured ones, for you alone: never share or ship it.
```

The block lists `distorted` in its `tier` and the `transforms`, sorted, each with its `table`, `column`, `kind` and `family`. A column that the contract derives from a scaled one is listed as a `scale` of the same family:

```text
{"column": "borrowed_on", "family": "loans.borrowed_on", "kind": "shift", "table": "loans"}
{"column": "branch", "family": "loans.branch", "kind": "permute", "table": "loans"}
{"column": "fee", "family": "loans.fee", "kind": "scale", "table": "loans"}
{"column": "total", "family": "loans.fee", "kind": "scale", "table": "loans"}
```

Each entry of `sensitiveStatistics` for a scaled column carries a `distortion` band: `under2`, `2to5` or `5andOver`, in percent. It is the largest relative distance of the statistic's quantities (a sum, a mean, a minimum, a maximum, quantiles, a witness, a bin edge) from the same statistics measured on the unmoved records, computed exactly. Counts and histogram cells are not among those quantities, so a distance of `0.000000` beside moved cells does not mean that nothing moved. Every statistic of one scaled column carries the same band, the column's largest, so a figure that rounded back to its measured value does not show it. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* A scaled column whose value statistics the release withholds has no quantity to compare, so its own distance would be 0 and each entry would read `under2`, beside a column derived from it that could be several percent off. Such a column takes the band of the largest distance in its family (the columns scaled by one factor), and the farthest band, `5andOver`, when no column of the family has a figure to compare. In the owner's review file these entries carry `columnDistanceFrom`: `family`, with the family's `columnDistance`, or `none` when nothing could be compared. Entries of other columns keep their two keys. A band reads `5andOver` on a sum of the derived `total` here, and `under2` on `fee`, whose sum, minimum, maximum and quantiles the output checks withheld in this data:

```text
{"at": "/tables/loans/columns/total/metrics/sum", "columns": [{"column": "total", "table": "loans"}], "distortion": "5andOver"}
```

A column that is recomputed only where a `when` holds is moved in some rows only, and its sums beside a scaled column would let the factor be estimated. The profile leaves it out and names it, and a column derived from it is refused:

```text
Not profiled: column 'total': it is moved in some rows only (where its condition holds), and its sums beside a moved column would reveal the factor.
```

[`fluid mask`](./mask.md) lists such a column as `derived_when` in `masking.json`.

Two dates that the rules moved apart (one shifted and one not, or two shift families) are not paired in a relationship's dates or exposure, and are named among what the profile does not measure. `--tier coarse,distorted` writes both `coarsening` and `transforms`.

#### The review file

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* Every release tier writes an inside-only review file. A coarse or a distorted profile (and a profile request that makes the release either) writes `<profile name>.inside-review.json` beside it, or the name that `--review-out` gives, which must end with `.inside-review.json`. A full profile writes one only when `--review-out` is given. The file is readable by its owner alone (`-rw-------`), created atomically and never through a link. It holds `"insideOnly": true`, the profile's digest and, for each statistic of a sensitive column that the profile releases, the relative distance between the released figure and the exact one measured on the same records. The figure is not rounded for the comparison, and nothing is merged or folded in it. The distance is the same on every tier: counts rounded to the base or to a share of their group, bins merged, levels folded into `other`, and values distorted. A full profile's count rounded to the base shows its distance too, and the count of a distorted profile is measured against the exact count, as on every other tier. A statistic the profile withholds is not listed. The layout is the one a distorted profile wrote before, so one reader serves every tier. Each distance is written as a string of six decimal places.

The file is never part of the profile, and a bundle, a sealed release archive and a release's copied files refuse a file whose name contains `.inside-review.json` (a pending or temporary copy of a review included, whatever its case) or that holds `"insideOnly": true`, read in any regular file of up to 8 MiB whose content is a JSON object, whatever its name or extension. `fluid init` and the scaffolds ignore `*.inside-review.json` in the `.gitignore` they write.

With the 400 invented library loans, `--tier coarse` writes the review beside the profile, and `--tier full` writes none unless `--review-out` names one:

```text
Inside-only review: coarse.inside-review.json. It holds how far the released figures lie from the measured ones, for you alone: never share or ship it.
```

The review file is written to a temporary file beside its path, as the profile is, and only then are the two renamed into place, one right after the other. The review is written before the profile is put in place. A review that cannot be written is refused as a file that could not be written, with nothing written, and a review target in a folder that cannot be written is refused before any record is read. A failure before the first rename, an interrupt included, removes both temporary files, leaves a previous profile and review as they were, and says that nothing was written. A failure or an interrupt between the two renames leaves the new profile beside the previous review, or none, and the message says so, naming the file that was written and the one that was not. The review path is checked again just before the write, so a path that has come to name the profile's own file in between is refused.

With no tier at all, `--review-out` is refused before any record is read, as `profile_review_needs_tier` (it replaces `profile_review_needs_distorted`):

```text
❌ profile_review_needs_tier  [ERR_PROFILE_REVIEW_NEEDS_TIER]
  detail: --review-out is where a profile released at a tier writes its inside-only review file, and the profile has no tier: no --tier is given and a request names none
  read: nothing: no record was read
  next: give --tier (full, coarse, distorted or coarse,distorted), name a tier in the request, or leave --review-out out
```

These are refused by name before any record is read, and nothing is written:

| Code | When |
| --- | --- |
| `profile_review_name` | `--review-out` does not end with `.inside-review.json` |
| `profile_review_needs_tier` | `--review-out` on a profile that has no tier: no `--tier` and a request that names none |
| `profile_review_is_the_profile` | the review file and the profile are one file |
| `profile_distorted_secret_missing` | the distortion secret (by default in `FLUID_DISTORTION_SECRET`) is unset, empty, shorter than 32 bytes or not valid UTF-8 text. It gets one refusal text, so it does not tell the reader of a contract which of these it is; the value is never printed |
| `profile_distorted_member_not_sensitive` | a column of a family of distorted columns is not sensitive: mark it `confidential` or `restricted`, or its table so |
| `profile_distorted_no_rule` | the contract declares no `scale`, `shift` or `permute` masking rule |

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* A distorted profile makes every check the contract alone decides (a rule on the contributor key, a family, a rule the plan cannot apply) before it reads a secret, so those refusals read the same whether the secret is unset, empty, short or usable.

A family label that is not an id, an expose that a summary reads with no `--source`, a shift of a timestamp with a time zone, a profile whose every distorted column the privacy block withholds, and a bundle beside the tier are refused the same way. A scale that takes a figure past its column's declared precision, or a shift past the date range, is refused after the records are read, naming the table and the column, with nothing written and no value quoted.

### A tier in a request

A profile request of format 1-5-0 can ask for a tier, limits and transforms, and the profile answers it. A profile request that names `tier: coarse` makes the release coarse, and one that names `transforms` makes it distorted: the profile states each transform the profile request names and every other rule of the contract as well, never fewer. `--tier` and the profile request are read together and the profile is released at the stricter of the two, so a `--tier` weaker than the profile request, `--tier full` beside a coarse profile request for example, is refused before any record is read. A profile request that names the `tier` key at all, even as `full`, writes the confidentiality block, and one that names none of `tier`, `coarsening` and `transforms` writes none and keeps its bytes. The limits are the stricter of the profiler's (5 bins, 10 levels, a share step of 0.05) and the `coarsening` of the profile request: a limit it leaves out is the profiler's, and a looser one is ignored. Each transform must be covered by a masking rule of the contract of the same kind on that column, and not withheld by the privacy block, or the profile is refused before reading, naming the table and the column. A private release refuses a profile request that names a tier, limits or transforms.

### Serving a consumer: `--consumer`

*(since 0.47.0, [forge-cli #1255](https://github.com/Agenticstiger/forge-cli/pull/1255))* A contract of schema 0.7.7 can state, for each entry of `consumers[]`, an `audience` (`internal` or `external`) and a `clearance` (`public`, `internal`, `confidential` or `restricted`):

```yaml
fluidVersion: 0.7.7
consumers:
  - name: patron_portal
    type: application
    audience: external
    clearance: internal
    exposeIds: [loans]
  - name: branch_desk
    type: application
    audience: internal
    clearance: confidential
```

`fluid profile --consumer NAME` checks, before any record is read and before anything is written, that what the profile serves is not above that consumer's clearance. The check is made at the stricter of `--tier` and the profile request's tier, which is full when neither names one. A consumer that states neither field is served as before, and without the flag the bytes are what they were. `--consumer` is the operator's statement of who is served: the clearance check reads only the contract, and nothing binds the name to who runs the command.

- **At full, or at a distorted tier that leaves a sensitive column unmoved,** what is served is the higher of the table's classification and the highest level of a column it serves. A consumer cleared `internal` is refused a table of `confidential` columns, and one cleared `public` is refused a restricted column of a public table.
- **A tier serves a table one level below that higher level** only when the higher level is `confidential` or `restricted`: a restricted column of a public or internal table is served as confidential, and a confidential one as internal. A coarse tier does so for every table. A distorted tier alone does so only when it moves every sensitive column of the table, each named by a `scale`, `shift` or `permute` masking rule or derived as a stated transform of moved columns, recomputed in every row, since the distortion measures every other column from the real records. A derived column under a `when` counts as moved only when an arm with no `when` recomputes every row.
- **An external consumer** is served no sensitive column at full fidelity (a column of sensitivity `confidential` or `restricted`, or any column of a confidential or restricted table), and no tier of a restricted expose or of a table that holds a restricted column. For an internal table whose sensitive columns no distortion rule moves, those unmoved sensitive columns keep the distorted tier from serving an external consumer. A consumer that lists `exposeIds` is served those tables only.
- **A 0.7.6 contract that sets `audience` or `clearance` is refused.** *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Both fields belong to the 0.7.7 schema, and `fluid validate` and `fluid plan` already refuse them on an older contract. `fluid profile --consumer` and `fluid mcp output-port serve --consumer` now stop with the same text (set the contract's `fluidVersion` to 0.7.7) before any record is read or the server starts. In 0.47.0 they read the fields and ran the clearance check. To keep serving a consumer with a clearance, set `fluidVersion` to 0.7.7. A consumer that states neither field is served as before, and a 0.7.7 contract is unchanged.
- **A column that states no sensitivity** but is derived from a sensitive column of another table (a `derive` expression or a summary, through any chain) counts at that column's level, and the refusal names it. Give the column a level (`none`, `internal`, `confidential` or `restricted`) and that level is read as stated.

```bash
fluid profile contract.loans.fluid.yaml --expose loans --source data/loans.csv --allow-non-dp-release --consumer patron_portal --tier coarse --out loans.json
```

A refusal names the consumer, the expose, the classification and the tiers that would be served. No tier is picked for the caller. An external consumer cleared `internal`, asked at the full tier for an expose whose `fee` column is confidential:

```text
❌ profile_consumer_above_clearance  [ERR_PROFILE_CONSUMER_ABOVE_CLEARANCE]
  detail: exposes[loans] is served as confidential and consumer 'patron_portal' is cleared internal, and the profile is asked at tier full
  read: nothing: no record was read
  next: give --tier coarse or --tier coarse,distorted
```

An external consumer cleared `confidential` is still refused a sensitive column at full fidelity (`profile_consumer_external_sensitive_full`). A distorted tier alone, with a sensitive column unmoved, is refused with the expose, the consumer and the unmoved column names, and the same `next` line. A name the contract does not list is refused as `profile_consumer_unknown`, and two entries of one name as `profile_consumer_ambiguous`.

An entry is read as the schema states it. These are refused before anything is read, naming the consumer and the field, as `profile_consumer_declaration_invalid`: a key the schema does not know (a misspelt `clearence` used to leave the consumer unchecked), an `audience` or `clearance` that is present and null, a value not spelled as the schema spells it (`Public` and `External` are refused, not folded to lower case), and a `consumers` block that is not a list:

```text
❌ profile_consumer_declaration_invalid  [ERR_PROFILE_CONSUMER_DECLARATION_INVALID]
  detail: consumer 'branch_desk' holds a field the schema does not know (clearence): a misspelt audience or clearance would leave the consumer unchecked
  read: nothing: no record was read
```

When the check passes, the report names the consumer, its audience and the tier the written profile holds (`distorted` when a full release perturbed a sum, whatever tier was asked):

```text
Served to the consumer patron_portal (external, cleared internal) at tier coarse.
```

Clearance, `sensitiveSums` and a consumer's audience exist in forge only: the FLUX engine has no code for them. [`fluid mcp output-port serve --consumer`](./mcp.md) makes the same check for an MCP client.

### Older flux-stats

The tiers need flux-stats 0.16 or later, which holds format 1-7-0 and request format 1-5-0. Through 0.47.0, with 0.15.0 installed, a profile with no tier is written as before, and each tier is refused after the records are read, with nothing written, and a message that does not name the upgrade:

```text
❌ profile_document_refused  [ERR_PROFILE_DOCUMENT_REFUSED]
  detail: FLX-5036: profile document refused -- profile: unknown key 'confidentiality'
  written: nothing
  next: report it with your forge-cli and flux-stats versions
```

A request of format 1-5-0 is refused before any record is read, as `profile_request_refused` (FLX-5038). *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* `fluid profile` now checks the installed version first and refuses an older flux-stats before any record is read, as `profile_statistics_unavailable`. Upgrade both packages together with `pip install --upgrade 'data-product-forge[profile]'`.

## Children per parent

*(since 0.37.0)* When one call profiles both exposes of a `semantics.relationships` entry, without `--bundle`, the document's `relationships[]` entry holds how many child rows each parent has. Each parent row counts once, in one of these bins: 0, 1, 2, 3 to 4, 5 to 9, 10 to 19, and 20 or more. Keys are matched as the registry reads them, and a null key matches none.

To keep a count from showing more than it should, the child's foreign-key columns withhold their `distinctCount`, `sum`, `min`, `max` and `quantiles`, and form no `mean/1`. Next to the parents' row count, the number of parents that have a child would give the number that have none, and the key's own values would describe each parent's children one key at a time. The key columns of a counted relationship also take no default statistic of their own.

A relationship is named in the summary and left out when:

- its target is not profiled in the call;
- it declares a validity window;
- its keys are read in different domains.

The histogram goes through its own output check. Treat it as one more table about the same parents: other tables over them (an `enum` column's level histogram, another relationship's cells) bound the numbers, and so do the children's own counts.

## Time and structure statistics

*(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* The profile publishes the date and structure members of FLUX's profile format 1-3-0, which `fluxsim init` reads to place dates and shape relationships: date spans, date pairs, a relationship's dates, structural classes and exposure, a table's calendar and periods, and statistics counted per entity. They go through the same output checks as every other value, and a private release forms none of them and names each one it was asked for.

The examples on this page use a small synthetic garden. The `beds` expose has the columns `bed_id`, `planted`, `sprouted` and `harvested`, the last three typed `date`. Its contract says a bed does not sprout or get harvested before it is planted, and a bed is harvested only after it sprouted. The `waterings` expose has a `bed_id` that its relationship `bed` ties to `beds`.

```bash
fluid profile contract.json --source beds=./beds.ndjson --source waterings=./waterings.ndjson --out garden.profile.json --allow-non-dp-release
```

```text
Profiled 2 exposes (beds, waterings): 6 columns, 35 values published, 38 withheld.
Withheld, by the check (CL_CONF_STATUS code): A (small count) 23, D (secondary 
suppression) 15.
Withheld histogram cells, by the check (CL_CONF_STATUS code): A (small count) 2,
D (secondary suppression) 2.
The document writes C for every withheld group and cell of a histogram or a quantile, whatever withheld it, so its code says nothing of its size.
exposes[beds]: Fidelity statistics: mean/1 of 'bed_id'; marginalHistogram/1 of 'planted' over bins 1672531200000, 1704067200000; marginalHistogram/1 of 'sprouted' over 12 bins; marginalHistogram/1 of 'harvested' over bins 1672531200000, 1704067200000, 1735689600000, on fractionalBits 16 (the fidelity block must declare the same).
exposes[beds]: Left out of the default statistics: column 'bed_id': a key of a counted relationship, which its children per parent describe.
exposes[waterings]: Fidelity statistics: mean/1 of 'watering_id'; quantile/2 of 'watering_id' at level 0.25 over 116 bins; quantile/2 of 'watering_id' at level 0.5 over 116 bins, on fractionalBits 16 (the fidelity block must declare the same).
exposes[waterings]: Withheld whole, so a run that checks them scores them censored: quantile/2 of 'watering_id' at level 0.75 over 116 bins.
exposes[waterings]: Left out of the default statistics: column 'bed_id': a key of a counted relationship, which its children per parent describe.
Children per parent of exposes[beds] in exposes[waterings] (bed): withheld whole.
exposes[beds]: Date pairs: 2 of 3 published.
Exposure of exposes[beds] in exposes[waterings]: 1 of 6 published.
exposes[beds]: Calendar: 4 of 6 histograms published.
Not measured: days of date pair planted to harvested of beds: its first or last day bin holds fewer than the least cell, so its days have no outer edge to publish.
Wrote /work/garden.profile.json (readable by you alone; read it before you share it).
Pin it in the FLUX Simulation:
  profile: {digest: sha256:3c1886305cc3a0b15f8fb170e8c58a27be81ffebb8bc54c2fab60ce45e38560d}
```

The document names format 1-3-0. A profile of a table with a date or timestamp column moves from format 1-1-0 to 1-3-0 even with no date pair or relationship in it, so its digest changes. `fluxsim` 0.10.0 is the first release that reads format 1-3-0, and 0.9 and older refuse it. Profile again after upgrading, and pin the new digest wherever the old one was pinned.

### Date spans

A date or timestamp column with no declared range gets a `marginalHistogram/1` over calendar months. When its first or last month holds fewer than the minimum cell, or the span is longer than 240 months, it is over calendar years instead. It runs from the start of the first month (or year) that holds a record to the start of the month (or year) after the last, so its outer edges cover every record, and `fluxsim init` can take a run window from them. The histogram takes the place of the column's quartiles, so a column has a histogram or quartiles, never both on one set of bins. A request that lists both gets the histogram, and the quartiles are named under `Not measured`.

The grain is published only when its first and last bin each hold at least the output check's minimum cell (10 under ACRO) and the span is at most 240 bins. Otherwise the column keeps the quartiles on the type's ladder, and the report says why. This is the line for a `tasks` expose whose `due` column holds one date years after the rest:

```text
tasks.due: no date span: its first or last month and year hold fewer than 10 records; its quartiles stay on the type's ladder.
```

A column with both ends of a range declared, a column a request groups by or is grouped by, and a key of a counted relationship are unchanged.

### Date pairs and a relationship's dates

Each pair of date columns of a table gets a histogram of the whole days from the earlier to the later, on one fixed ladder of bins trimmed to the bins from the first one that holds a record to the last, and the order of the two: after, before or same. A request lists the pairs it wants, and a table holds at most 1024 of them. The days and the order are checked together in one pass on the same outer edges.

- The days are published only when each of the two end bins holds at least the minimum cell, so no single record places an outer edge. With no day histogram the order is checked alone.
- A cell that a contract rule empties is published as a zero only when the records leave it empty. In the garden, the rule `sprouted IS NULL OR sprouted >= planted` empties "before" for the pair `planted` to `sprouted`, and the published order reads after 270, before 0, same 30. The rule never makes a zero out of data, and a rule the records break changes nothing.
- A pair with a timestamp column, or a value that is not a whole day, is named under `Not measured` with its reason (`--strict` refuses a pair whose column type rules it out). The `planted` to `harvested` pair above is named because its end day bins are too small, as the first bullet says.
- A pair that no record holds both dates of is written like a small one, with its order withheld whole, so the list of pairs says nothing about it.

Each declared relationship gets the same for every pair of a parent's and a child's date columns, under `dates`, at most 1024 of them.

### Structural classes and exposure

A relationship states `structural: ["childless"]` only when its children per parent are counted, the disclosure rule treats zeros as disclosive, the contract states that every parent has a child, and no parent lacks a child. The contract states it by a derived count of the children checked at least 1 or, *(since 0.45.0)*, by a relationship that declares `minChildren` of 1 or more (schema 0.7.7).

An `exposure` holds the child rows whose parent's start is known, and the days those parents are active inside a window. The window comes from the start column's published date span or the range the contract declares for it. A relationship holds at most 1024 exposures.

A parent table publishes the exposure of one lifetime, the same under every relationship into it: among the lifetimes formed, the first with an end, else the first date column alone, in the schema's order. The lifetime is chosen from the contract, the request and the published document, never from the records. Every other lifetime's exposure is written withheld whole, with the code `D`, because sums over the same parents can be added and subtracted to give one parent's date back. In the garden profile the six exposures are the three date columns alone and the three pairs, and only `planted` to `sprouted` carries its numbers:

```text
Exposure of exposes[beds] in exposes[waterings]: 1 of 6 published.
```

The output checks hold within one run. The tier does not protect across runs, so separate runs that request different lifetimes can be combined.

### Calendar, periods and statistics per entity

Each date and timestamp column gets `month`, `dayOfWeek` and, on a timestamp only, `hourOfWeek`, each a `levelHistogram/1` read in UTC. A request lists the columns it wants, and a table's calendar holds at most 1024 columns. `dayOfWeek` is numbered as ISO 8601 numbers it, Monday 1 to Sunday 7. The hours and the days of the week are checked in one call, since a day is 24 hours.

A calendar histogram is published only when no statistic on the column withholds a group or a cell, and every statistic cuts the records only at the start of its unit: a month, a day or an hour. Otherwise it is withheld whole. A declared range's quantile edges, which fall mid-month, withhold the month.

A table that declares `semantics.defaultAggTimeDimension` gets, without `--request`, the mean of each number column that is not a key and has no histogram over a declared range, in each calendar month from the first to the last of the time column's published span or declared range. These are the table's `periods`. They are withheld whole unless the time column's edge statistics all cut at month starts and withhold nothing.

A column that a contract `dependency` sets from an entity key gets its histogram counted per entity, each entity at the value its rows most often hold, under `per`. It is withheld whole when the cells it withholds are not the cells the column's row-level histogram withholds, or when no entity holds a known value.

### Asking for these members, and what stays withheld

A profile request asks for the members in the table's `datePairs` (entries of `start` and `end`) and `calendar` (a list of columns), and in a relationship's `dates` (entries of `parent` and `child`) and `exposure` (entries of `start`, and `end` for a lifetime). A default profile forms them from the contract. On a public profile a request's date pairs, calendar, relationship dates and exposure are formed. A workload is named, not formed, and so was a consumer query through 0.41.0. *(since 0.42.0, [forge-cli #1112](https://github.com/Agenticstiger/forge-cli/pull/1112))* A consumer query is [answered](#consumer-queries) where it can be. Event lags are not formed: neither the request format nor the profile format has a member for them yet.

- **What a withheld cell leaves readable.** Where a date statistic chooses between a published zero and a withheld cell (an order level a contract rule empties, `childless`, the end bins that set a span's or a pair's grain), the choice reads the records. A withheld cell there, a missing `childless` or a coarser grain tells a reader that at least one record lies there, never how many beyond what the check's code says, and never a value.
- **A relationship's day histogram counts child rows.** The children of one parent can fill an end bin, so a published outer edge bounds the days from that parent's date to its children's to the bin, an interval, as a row threshold does in any histogram.
- **`fluxsim init` reads an exposure in one case.** It uses an exposure only when its start and end are the lifetime it reads from the table's date pairs, the pair whose order holds on the most rows. The fixed order matches that when the pair is the table's first pair with an end. Otherwise `fluxsim init` uses none of the table's exposures.

### What the report says

Each line names tables, columns and how many entries were published, never a count of records.

| Line | Counts |
|---|---|
| `exposes[beds]: Date pairs: 2 of 3 published.` | A table's date pairs. A pair published in part is counted apart: `N of M published whole, K in part.` |
| `Dates of exposes[parent] in exposes[child]: ...` | A relationship's dates, counted the same way. |
| `Structural classes of exposes[parent] in exposes[child]: childless, stated by the contract.` | The classes a relationship states. |
| `Exposure of exposes[parent] in exposes[child]: 1 of 6 published.` | A relationship's exposures. |
| `exposes[beds]: Calendar: 4 of 6 histograms published.` | A table's calendar histograms. |
| `exposes[beds]: Periods: N of M monthly groups published.` | A table's monthly periods. |
| `exposes[beds]: Per-entity statistics: N of M published.` | The statistics counted per entity. |
| `tasks.due: no date span: ...` | A date column that kept its quartiles, with the reason. |

## Reference tables published whole

*(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))* A small table that its contract marks `Public` is written whole, under the profile's top-level `references` (PROFILE-SPEC section 5b, format 1-3-0), when it passes the gate below. Its rows are not counts: every value of every column is in the document. A table the gate does not pass is left out, and named. Mark an expose `Public` only when you mean to release all of its rows.

The examples use a small synthetic library. `branches` is a table of its six branches, marked `Public`. `cards` holds a membership card for each version of a member's membership: it has a validity window (`valid_from`, `valid_to`), a `tier` and a foreign key `branch_id` into `branches`. The records are 360 members and 908 cards.

```yaml
fluidVersion: 0.7.7
kind: DataProduct
id: library.members
exposes:
  - exposeId: branches
    kind: table
    policy:
      classification: Public
    contract:
      schema:
        - {name: branch_id, type: string}
        - {name: city, type: string}
  - exposeId: cards
    kind: table
    semantics:
      entities:
        - {name: member, type: natural, expr: member_id}
      dimensions:
        - name: valid_from
          type: time
          typeParams: {timeGranularity: day, validityParams: {isStart: true}}
        - name: valid_to
          type: time
          typeParams: {timeGranularity: day, validityParams: {isEnd: true, chain: nextStart}}
      relationships:
        - name: home_branch
          to: branches
          fromColumns: [branch_id]
          toColumns: [branch_id]
          cardinality: many_to_one
    contract:
      schema:
        - {name: member_id, type: integer}
        - {name: valid_from, type: date}
        - {name: valid_to, type: date}
        - {name: branch_id, type: string}
        - {name: tier, type: "enum('basic','plus','family')"}
```

```bash
fluid profile contract.yaml --source branches=branches.ndjson --source cards=cards.ndjson --out library.profile.json --allow-non-dp-release
```

The lines of the report that matter here (the others are left out):

```text
Profiled 2 exposes (branches, cards): 7 columns, 36 values published, 30 withheld.
exposes[cards]: Rounded extremes: valid_from min to year; valid_to min to year.
Children per parent of exposes[branches] in exposes[cards] (home_branch): withheld whole.
exposes[cards]: History: 5 of 10 members published whole, 2 in part.
Published whole, as the contract marks them Public: branches
```

### The gate

A table is written whole only when every one of these holds:

1. **The expose marks itself public.** Its own `policy.classification` is `Public`, spelled so. A lowercase `public`, an expose with no classification, and a `metadata.classification` of the whole product do not count: a product-wide label would publish every table.
2. **A relationship the profile counts reaches it.** It is the parent of a relationship whose [children per parent](#children-per-parent) the profile counts, so a table nothing references is never written, whatever its label.
3. **It is not a versioned table.** No counted relationship reaches it by the natural entity of a table with a validity window, since the keys of such a table repeat.
4. **It holds at most 64 rows.**
5. **It states no row restriction.** It has no `policy.authz.rowFilters` and no `policy.privacy.rowLevelPolicy`.
6. **None of its columns is labelled.** No column has a `sensitivity` other than `none`, a tag or a `labels` key or value with a part `pii`, `phi` or `sensitive` in any case (so `pii-email` and `contains-pii` count), a `sensitivity` label other than `none`, a `semanticType` that names personal data, or a `policy.authz.columnRestrictions` or `policy.privacy.masking` entry. One labelled column keeps the whole table out: it is all or none. *(since 0.42.0, [forge-cli #1124](https://github.com/Agenticstiger/forge-cli/pull/1124))* That covers the labels, the semantic types and the parts of a tag.
7. **The table is not marked personal.** No tag or label with a part `pii`, `phi` or `sensitive` sits on the expose, its `policy`, `policy.authz` or `policy.privacy`. *(since 0.42.0, [forge-cli #1124](https://github.com/Agenticstiger/forge-cli/pull/1124))*
8. **The profile reads every column and can write every cell.** A table with a column the profile does not read (a floating-point column, for example) is left out, and so is a table with a cell longer than 4,096 characters.
9. **The key is one column, never null, and unique.** This is the column of the table that each counted relationship references.

A `semanticType` names personal data when it is one of a set of personal-data types (an email, a phone number, a person's name, a national or passport id, a card or bank number, an address, a birth date, an IP or MAC address, credentials, health and special-category data, and the types forge's own classifier writes), read case-folded with its separators and camel case split, or a longer name that ends in one, such as `customer_email`. `semanticType` is free text, so the set cannot be complete: label a personal column with `sensitivity` as well.

### What the profile writes

The columns stay in the contract's order, and the rows are sorted by the text of the key (in Unicode NFC code point order), so the bytes never follow the order of the source's rows: the same records in another order give the same document. A cell is spelled as the format spells it: a number as canonical decimal text (`12.5` for `12.50`, `1` for `1.0`), a date as `YYYY-MM-DD`, a timestamp as its milliseconds since the epoch, a boolean as `true` or `false`, and a string as stored.

```json
"references": {
  "branches": {
    "columns": ["branch_id", "city"],
    "disclosure": "public",
    "rows": [["central", "Aldermoor"], ["harbour", "Brookby"], ["hillside", "Corley"],
             ["lakeside", "Dunmere"], ["market", "Elstow"], ["station", "Fenwick"]]
  }
}
```

`disclosureRules` gains `"public": {}` beside `acro-default`. A document that holds `references` names format 1-3-0, so its format changes with its digest: a profile of one contract with no date column went from 1-1-0 to 1-3-0.

### Where it is never written

A [`--request`](#answering-a-profile-request-request) and a table that a [`--bundle`](#answering-a-fidelity-block-bundle) fidelity block answers never write `references`, whatever the contract marks `Public`. A [private release](#releasing-a-table-under-differential-privacy) writes none either, except a table a history's foreign key is followed into (*since 0.45.0, [forge-cli #1165](https://github.com/Agenticstiger/forge-cli/pull/1165)*): see [A history can follow a key into a public table](#releasing-a-table-under-differential-privacy).

### What the report names

The report names each table written whole, and each table marked `Public` that is left out, with the reason. A reason names a table, a column or a kind of rule, and never a key, a value or a count:

```text
Published whole, as the contract marks them Public: branches
```

```text
Not measured: reference table branches: no relationship this profile counts reaches it.
Not measured: reference table branches: it is a versioned table, whose keys repeat.
Not measured: reference table branches: it holds more rows than a table released whole may.
Not measured: reference table branches: a row filter or a row-level policy limits who reads its rows.
Not measured: reference table branches: column 'city' carries a label.
Not measured: reference table branches: column 'area' is not read.
Not measured: reference table branches: column 'notes' cannot be written as a cell.
Not measured: reference table branches: a key it is referenced by holds more than one column.
Not measured: reference table branches: its key 'branch_id' is not unique and never null.
```

A table that is not marked `Public` is not named. A history that follows a foreign key into it says why it did not ([below](#following-a-foreign-key)).

### A foreign key counted per published key

*(since 0.45.0)* In a profile without `--privacy-unit`, a foreign key of a counted relationship into a table the profile writes whole (a table the contract marks `Public`, released as `references`) gets a `levelHistogram/1` whose levels are that table's published keys, in the order it publishes them. It goes through the output check every level histogram goes through, so a small cell is withheld with its complements.

- **Children per parent are withheld.** The relationship's children per parent are then withheld whole, decided by the plan before any count is read, with a note of its own, since each published cell is a parent's own count.
- **Whole-number keys.** A key the contract types as a whole number is read as text, spelled as the table spells its keys. A key a history follows keeps its history.
- **The outside cell.** The rows whose key is none of the published keys, or not one the registry reads, are counted as one more cell that is never written. It sits inside the same edge-count check as the published cells, and the histogram's `k`, its rounding and the column's count include it, so 0, 1 or 9 such rows give the same document. Where zeros are disclosive, that unwritten cell is a zero or small cell whenever fewer than `minimumCell` rows lie outside the keys, so the last published cell is withheld as its complement. With `minimumCell` or more such rows, it is published.
- **A grouped mean or support** also withholds the levels its grouping column's own histogram withholds, so every group size it publishes is a count the histogram publishes: see [Complements for a grouped mean or support](#complements-for-a-grouped-mean-or-support).

A private release counts a foreign key per key only where a history follows it. A plain per-key count in a private release needs a change to which public tables it writes.

## History of a table with a validity window

*(since 0.41.0, [forge-cli #1111](https://github.com/Agenticstiger/forge-cli/pull/1111))* A default profile of a table whose contract declares a validity window publishes the table's `history`. The window is one natural entity and a start and an end, which are both `date` columns or both timestamp columns (see [Versioned tables](../concepts/semantic-layer.md#versioned-tables-window-conventions-and-as-of-reads)). The history says how many versions each entity has, when its first one starts, how long a version lasts, how consecutive versions meet, how the last one ends, and for each categorical column that declares its levels, its first value and its changes. A table that a `--bundle` fidelity block answers writes no history, and neither does a `--request` that does not ask for one. *(since 0.43.0)* A request of format 1-3-0 can ask a table's history: see [Answering a profile request](#answering-a-profile-request-request). A private release writes a [noisy history](#releasing-a-table-under-differential-privacy) for a followed table that its request asks for.

The rows used are those whose entity and start are known. An entity's versions are ordered by start, then end (an open end last). An end is open when it is NULL or equals the `openEnd` the contract declares. The `cards` table of the [library](#reference-tables-published-whole) publishes these members:

| Member | What it counts |
|---|---|
| `versionsPerEntity` | the entities, by their number of versions, on the bins 1, 2, 3, 5, 10 and 20 and up |
| `firstStart` | the entities, by the year of their first version's start |
| `versionLength` | the whole days from a version's start to the next version's start |
| `chain` | each pair of consecutive versions, as `dayBefore`, `gap`, `nextStart` or `overlap` |
| `lastVersion` | the entities, by how their last version ends: `closed` or `open` |
| `columns` | for each categorical column that declares its levels (at most 32 columns of at most 64 levels): `initial`, the value on each entity's first version, and `transitions`, the changes between consecutive versions, grouped by the column's own value |
| `reasons` | with at least two tracked columns, the changes by the one column that moves, or `several` |

Every member goes through the same output checks as any other statistic. The report counts them:

```text
exposes[cards]: History: 5 of 10 members published whole, 2 in part.
```

A member is whole when every group of it is published with no cell withheld, and in part when some cell is published and some is not. Here the ten members are the five fixed ones, `initial` and `transitions` of `branch_id` and `tier`, and `reasons`.

### When a tracked column is published

*(since 0.45.0)* The rule below is the one a version table that passes the output check meets. A table with a small count is no longer withheld whole by it: it is [released count by count](#released-count-by-count). The text below describes the rule as 0.43.1 introduced it, and the examples were measured on that release.

*(since 0.43.1, [GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh))* A tracked column's `initial` and `transitions` are written together or not at all. A reader who holds both, beside the column's own statistics and the table's counts, can work out every count of the column's version table: the first values, every change, every unchanged pair and the last values. So the two are published only when one output check over all of those counts and the column's own statistics publishes every group and every cell, and leaves the column's own statistics as the table wrote them. Otherwise both are written withheld whole, and no note says why: the check decides, not the plan. Under the default rule that happens whenever any count of the version table is zero or small, for example a pair of levels that never follow each other, or a column that changes on every version.

- **No NULL.** A column is published only when none of its values is NULL and either the contract declares it `required` or its published `count` equals the table's published row count. At a rounding base above 1, a published history therefore also shows that the column holds no NULL.
- **A column that a marker names.** A column that a declared `endMarker` or `currentFlag` names is always withheld whole, with a note: see [Zeros the contract states](#zeros-the-contract-states).
- **`reasons`.** It is published only when every tracked column's two members are published, no tracked column holds a NULL on a version the history uses, and one check over its cells and the version pairs where no tracked column changes publishes every one. So a table with a column that a marker names never publishes `reasons`.

In the library, 21 of the 30 ordered pairs of branches see fewer than 10 changes from one to the other (2 from `market` to `lakeside`), so both members of `branch_id` are written withheld whole, and `reasons` with them. Every count of `tier`'s version table passes, and both of its members are published:

```json
"tier": {
  "initial": {
    "groups": [
      {"group": "", "k": 360, "levelCounts": [130, 130, 100], "status": "F"}],
    "levels": ["basic", "family", "plus"], ...},
  "transitions": {
    "groupBy": "tier",
    "groups": [
      {"group": "basic", "k": 70, "levelCounts": [0, 30, 40], "status": "F"},
      {"group": "family", "k": 60, "levelCounts": [25, 0, 35], "status": "F"},
      {"group": "plus", "k": 60, "levelCounts": [35, 25, 0], "status": "F"}],
    "levels": ["basic", "family", "plus"], ...}
}
```

Through 0.43.0 each member was checked on its own, so a reader who combined them with the profile's other counts could work out counts that the check withholds ([GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh)). On 0.43.0 the same records published the `initial` of `branch_id` whole and its `transitions` in part, and the report read `History: 6 of 10 members published whole, 3 in part.` Regenerate exact profiles of tables with a validity window with 0.43.1 before you share them outside your organization, and treat a profile from 0.41.0 to 0.43.0 that holds a history with tracked columns as having shared the bounds the advisory describes. A private release is not affected. A profile whose history tracks no column holds what it held, apart from the release it names in `_producer`.

### Released count by count

*(since 0.45.0)* A tracked column whose version table holds a small count no longer has its `initial` and `transitions` withheld whole. A table that passes the disclosure rule is still published whole. Any other is released one count at a time, in a fixed order. Each decision is read from a model of what a reader of the document holds, and each is solved exactly as an integer program with the HiGHS solver through `highspy`, which the `profile` extra installs and which is imported only when a release runs. A withheld count is one the rule protects, or one withheld whatever it holds, and no publication lets a reader bound a count below `minimumCell`.

- **Withheld whole.** The column is withheld whole, whether its table passes or not, where the tables of the model that fail would give a protected count away, where no model can be built, or where the withheld level cells hold none the rule protects.
- **The moves out of an end marker.** The moves out of a declared `endMarker` level are published as the zeros the contract states.
- **A fixed budget.** The audits read a fixed budget of integer programs, each weighted by the size of its model, which is read from the longest history `versionsPerEntity` publishes. One used up before the first count withholds the column whole.
- **Entities with many versions.** Where `versionsPerEntity` bounds no history (its top bin coded to the ladder's end, or withheld), the release holds each entity to at most 20 versions, and a column with an entity past 20 versions is withheld whole.

An answer of an integer program is used as a table only after it is checked against the facts it was given. One that breaks a fact fails the program, so the release withholds the table whole.

### Withheld a cell at a time

*(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))* `versionsPerEntity`, `versionLength` and `firstStart` are counted on public ladders: versions per entity, whole days, and calendar years. Each is trimmed to the bins that hold records, as a date pair's days are.

- **The ends are coded.** An end bin with fewer than 10 records is joined to the bin beside it, until each end holds at least 10. The coded end then reaches a public bound, which is the ladder's own end, or for `firstStart` and `versionLength` the start column's published extremes. So no outer edge is placed by fewer than 10 records.
- **A cell, not the member.** Each member is checked once, as a set of cells, with complementary suppression: a small cell is withheld, and so is what the check needs beside it, so that no withheld cell comes back by subtraction. A bin inside the ladder that holds no record is a zero, and is withheld with what the check needs beside it. The group and its `k` stay published.
- **A member is withheld whole only when its records together are fewer than 10.** It is then written on the whole public ladder, so its bins say nothing of where records lie.

On the library with six more members of six versions each, `versionsPerEntity` on 0.41.0 and on 0.42.0:

```text
0.41.0: bins 1, 2, 3, 5, 10, 20, and up    cells [85, 90, withheld, withheld, withheld, withheld]
0.42.0: bins 1, 2, 3, and up               cells [85, 90, 190]
```

On 0.41.0 the six members made the bin of 5 to 9 versions small, and the check withheld every bin from 3 up. Now that small end bin is joined to the bin beside it, and the last bin holds the 190 members of 3 versions or more.

`versionLength` of the library has a bin that holds no record, the one of 91 to 180 days, and the check withholds it with the bin beside it. The group's `k` is published:

```json
"versionLength": {"bins": ["8", "31", "91", "181", "366"],
  "groups": [{"binCounts": [175, 210, null, null], "cellStatus": ["F", "F", "C", "C"],
              "k": 550, "group": "", "status": "F"}], ...}
```

A table of 8 members has fewer than 10 entities, so `versionsPerEntity` and `firstStart` are written withheld whole, with `"status": "C"`, on their whole ladders. Its version lengths number 10 or more, so `versionLength` is published, on one bin.

### First starts beside the start and end columns

*(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))* `firstStart` is published. Through 0.41.0 it was always withheld whole.

Every end that is not an entity's last is the next version's start. So the start column's records below a date, less the first starts below it, are the later versions' starts, and the end column's records below it, less those, are the closed last ends. A reader who knows the start and end columns' published counts at a date (a histogram's cells, a quantile's bin, the `min` and `max`) and the first starts there can work out both. Any two of the start column, the first starts and the later versions' starts give the third. Any two of the end column, the later versions' starts and the closed last ends do too.

So the first starts are checked against the two columns. When a count of later versions' starts or of closed last ends that a reader could form only through the first starts is small (or zero, where zeros are disclosive), the two first-start cells beside the date that sets it apart are withheld, until none is left. When only the records' own outer edge sets it apart, `firstStart` is withheld whole. Where the published versions per entity show that every entity has one version, and no row with a start lacks an entity, the later versions' starts are 0 everywhere and count as known.

In the library, 3 entities have a closed last version that ends before 2020, a small count that the end column, the start column and the first starts would give back. So the first starts of 2019 and 2020 are withheld, and those of 2021 and 2022 are published. With 13 such entities in place of 3, all four cells are published.

```json
"firstStart": {"bins": ["1546300800000", "1577836800000", "1609459200000", "1640995200000", "1672531200000"],
  "groups": [{"binCounts": [null, null, 100, 80], "cellStatus": ["C", "C", "F", "F"],
              "k": 360, "group": "", "status": "F"}], ...}
```

The bins are the starts of 2019, 2020, 2021, 2022 and 2023.

*(since 0.45.0)* The first starts are coded out to a public bound before they are withheld whole. The ladder's own ends are read as the ends of the line (no timestamp lies before the first instant or after the last, so a count there is known to every reader). Where only an outer edge of the first starts sets a small cell apart, that end is coded out to the start column's published extreme, else the ladder's own end, and the check runs again, as a small end bin already is. The member is withheld whole only when an end already coded out still sets a cell apart. In 36 test worlds of memberships with a few very early first starts, the first starts were withheld whole in 9 before and in none now. A pinned digest of a request profile moves for that reason.

### Zeros the contract states

*(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))* A contract can declare a `lifecycle` on the natural entity, with an `endMarker` or a `currentFlag` (see [Versioned tables](../concepts/semantic-layer.md#the-natural-entity-s-life-cycle)). Each states zeros:

- An `endMarker` ends an entity with a marked version, and never by closing its last one. `lastVersion` then writes `closed` as 0. In 0.42.0 and 0.43.0 the marker value's `transitions` group was written as zeros too.
- A `currentFlag` marks the last version of an entity, so no change leaves its value. In 0.42.0 and 0.43.0 that value's `transitions` group was written as zeros.

This holds only where the records leave those cells empty, as a declared `chain` already does. Where the records break the statement, the cells are checked like any other.

**The column that a marker names is withheld.** *(since 0.43.1, [GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh))* The `initial` and `transitions` of a column that a declared `endMarker` or `currentFlag` names are always written withheld whole, whatever the records hold and whatever value the marker declares, and the table publishes no `reasons`. The report names the column, with a note that holds no count.

In a library whose members end with a final version marked `lapsed`:

```yaml
entities:
  - name: member
    type: natural
    expr: member_id
    lifecycle:
      endMarker: {column: status, value: lapsed}
```

`lastVersion` is published, `closed` as 0 and `open` as 360 (the count the output check rounds to). The history of `status` is withheld whole, and the report says why:

```text
Not measured: history of cards.status: a declared endMarker or currentFlag names it, so its history is withheld whatever the records hold.
```

In 0.42.0 and 0.43.0 the `lapsed` group of `status` was published as `[0, 0]`. Without the declaration the same records give a zero `closed`, which is withheld, and `lastVersion` is withheld whole. When 40 members end with a closed version that is not marked, `closed` is no zero and is published as any cell is.

### Moves a contract rules out

*(since 0.45.0)* A natural entity's `lifecycle.transitions` lists the (from, to) moves a tracked column may make between consecutive versions (schema 0.7.7). Every other change between two levels of that column is a zero the contract states, so the profile can publish it as one:

```yaml
entities:
  - name: member
    type: natural
    expr: member_id
    lifecycle:
      transitions:
        - {column: tier, from: basic, to: family}
        - {column: tier, from: family, to: plus}
```

- Each model the count-by-count release audits against holds those cells as zeros. They are left out of the output check and of the released counts, written as 0 with status `F`, and listed as the tracked column's `structural` pairs (`{from, to}`), so a reader leaves those cells out of each group's rule.
- A column whose only failing counts were those zeros is no longer withheld whole, and a group whose every change is ruled out is written as zeros.
- Records that hold a ruled-out move refuse the profile (`profile_history_move_ruled_out`), naming the table and the column and no level, move or count.
- A profile names format 1-6-0 only when a history holds structural pairs. Every other profile keeps its format and bytes. flux-stats 0.15 is the first release that reads that format.
- A relationship that declares `minChildren` of 1 or more states the childless class: see [Structural classes and exposure](#structural-classes-and-exposure).

A [private release](#what-a-private-release-states-about-its-noise) that follows into such a table writes each pair's cell as the text `0`.

### `lastVersion` beside the end column's NULLs

*(since 0.42.0, [forge-cli #1119](https://github.com/Agenticstiger/forge-cli/pull/1119))* The end column's NULL ends, less the open last versions, are the rows that have no entity and a NULL end. When that count is small, both levels of `lastVersion` are withheld, since the end column's `nullCount` would give it back. With 3 such rows added to the library, `lastVersion` goes from `[95, 265]` to withheld whole.

### Following a foreign key

*(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))* A history tracks a foreign key into a table that [the profile publishes whole](#reference-tables-published-whole). The levels of the tracked column are that table's keys, in the order it publishes them, and its `initial` and `transitions` pass the same output checks as any tracked column's. Through 0.41.0 the `branch_id` of the library was named under `Not measured` with "the contract declares no levels for it" and not tracked.

A foreign key is tracked when it is one column, the relationship that keys it is counted, and the table it references is published whole. When it is not followed, the report says why, naming no value:

```text
Not measured: history of cards.branch_id: the table it references is not declared public.
Not measured: history of cards.branch_id: the table it references is left out: column 'city' carries a label.
Not measured: history of cards.branch_id: its key is not text or a whole number.
```

**Whole-number keys.** *(since 0.43.0)* A key typed as an integer, or as a decimal of scale 0, is followed as a text key is. Its levels are the published table's keys, spelled as that table spells them, and the column is written in the category domain, from its values' decimal text. It then holds the metrics that domain forms (`count`, `nullCount` and the withheld `distinctCount`); its `sum`, `min`, `max` and `quantiles` are not formed. Through 0.42.0 such a key was named as not followed, and the history carried it as an untracked column, so a generated history held each entity's key constant across its versions. A key that is neither text nor a whole number (a float, a decimal with a scale, a date) is named as not followed, with the reason "its key is not text or a whole number". A key that is not followed keeps its number domain and every metric it had, whatever the reason.

**At least three keys.** *(since 0.43.0)* A history follows a key into a table of at least three keys. With two, the published totals pin the cells, so a table of fewer than three keys is not followed and the profile is byte for byte that of a profile that follows no key. A table that is not published whole, two relationships on the column, a key over the cap, and a key that a statistic the contract declares reads are not followed either. The most columns a history follows is 32, and it counts the candidates, so a column whose values fail the read keeps its place under that cap. That is the one change for a profile that follows no key.

**Decided by the contract.** *(since 0.43.0)* The keys a history follows are the plan's alone: the contract, and the public keys of the tables released whole. A key that a record then proves is no key of its table is still one of them, so it is written as the category it would be followed as, and only its history is left out. Cells of the key's `initial` and `transitions` are checked exactly as for a text key.

**Children per parent are withheld.** *(since 0.43.0)* A published cell of the key's `initial`, the size of a group and a change into or out of a key are each a floor on the children of that key's parent. So whenever the contract makes a history follow a key, the children per parent of the relationship that keys the column are withheld whole, whatever the records hold, and the report says so under `Not measured`, with a note that holds no count and no structural class:

```text
Not measured: children per parent of cards(branch_id) to branches: its key is one a history may follow by the keys of a table published whole, so it is withheld whatever the records hold.
```

The key's `initial` and `transitions` then go through the output check like any tracked column's. *(since 0.43.1, [GHSA-898j-h77w-5phh](https://github.com/Agenticstiger/forge-cli/security/advisories/GHSA-898j-h77w-5phh))* Both are published only when the key holds no NULL and every count of its version table passes, and are otherwise withheld whole: see [When a tracked column is published](#when-a-tracked-column-is-published). In 0.43.0 the check published what it allowed of them, and withholding the children per parent did not close the exact total of the key's changes. The key's levels and the reference table stay published.

*Through 0.42.0 the profile decided from the counts. It withheld the key's `initial` and `transitions` whole where their counts, beside the relationship's children per parent, would bound a withheld cell, and so published the children per parent in some profiles and not in others.* That decision read the counts, which on a very small child table could itself narrow a withheld count. Regenerate such a profile with 0.43.1 before you share it outside your organization: see [When a tracked column is published](#when-a-tracked-column-is-published).

## Where the time goes: `--timings`

*(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* `--timings` prints, after the report and for each table in profile order, how long the table took to read, measure and check, and then how long the document took to write:

```bash
fluid profile contract.json --source beds=./beds.ndjson --source waterings=./waterings.ndjson --out garden.profile.json --timings --allow-non-dp-release
```

```text
Timings for beds: read 0.00 s, measure 0.03 s, check 0.00 s.
Timings for waterings: read 0.00 s, measure 0.05 s, check 0.00 s.
Timings for the document: write 0.01 s; total 0.16 s.
```

Your numbers differ. Read is the source read. Measure forms the table's metrics, statistics, date spans, children per parent, facts and rank correlations. Check is the output checks across a column's statistics and a relationship's counts, and a check made metric by metric counts as measure. Work that spans tables, such as facts and groupings, is shared equally among the tables it names.

The timings are in the report only. The document is the same bytes with and without the flag, so its digest does not change. A private release refuses `--timings` before any record is read, because a duration follows the row count:

```text
CLI command error
❌ profile_timings_with_release  [ERR_PROFILE_TIMINGS_WITH_RELEASE]
  detail: a private release prints nothing that depends on the records outside the noise, and timings follow the row count
  read: nothing: no record was read
  next: leave --timings out of a private release
```

## Output

```bash
fluid profile contract.fluid.yaml --expose payment --source ./payment.parquet --allow-non-dp-release
```

```text
Profiled exposes[payment]: 4 columns, 21 values published, 3 withheld.
Withheld, by CL_CONF_STATUS code: A (small count) 3.
Not profiled: column 'raw': a nested value has no profile domain.
Not profiled: column 'score': binary floating point has no exact reading (KERNEL-SPEC §2.1).
Wrote /data/payment.profile.json (readable by you alone; read it before you share it).
Pin it in the FLUX Simulation:
  profile: {digest: sha256:32aefe6ed451030bb4961edc5750d8f4cd0ea1b05a741168390abc1faba19285}
```

*(since 0.33.0, [forge-cli #965](https://github.com/Agenticstiger/forge-cli/pull/965))* The second line of this output reads `Withheld, by the check (CL_CONF_STATUS code): A (small count) 3.`

The document is FLUX's profile format `1-0-0`, or `1-1-0` when it holds a `quantile/2` (see [Default statistics without `--bundle`](#default-statistics-without-bundle)), in canonical JSON (RFC 8785), so the file's own sha256 is the digest. *(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* A profile written with `--tier` is format `1-7-0`: see [Release tiers](#release-tiers-tier). The same forge-cli release, given the same records, writes the same bytes, whichever of the four kinds of source they come from. The document names the release in `_producer`, so another release writes another digest. *(since 0.41.0, [forge-cli #1106](https://github.com/Agenticstiger/forge-cli/pull/1106))* A document that holds one of the time and structure members (a calendar, date pairs, a relationship's dates, structural classes, exposure, periods or a statistic counted per entity) is format `1-3-0` (see [Time and structure statistics](#time-and-structure-statistics)). A default profile of a table with a date or timestamp column holds a calendar. A profile that also holds the 0.40.0 rank-correlation or follow members is `1-4-0`. *(since 0.43.0)* A private release that holds a null count, a noisy history or a noisy query is `1-5-0`. *(since 0.42.0, [forge-cli #1121](https://github.com/Agenticstiger/forge-cli/pull/1121))* A profile that holds `references` is `1-3-0`: see [Reference tables published whole](#reference-tables-published-whole). Pin the digest in the Simulation: copy the line the command printed into the `com.agentics.flux/1` namespace of the Simulation's `extensions`, indented to sit beside `emits`:

```yaml
extensions:
  com.agentics.flux/1:
    profile: {digest: sha256:32aefe6ed451030bb4961edc5750d8f4cd0ea1b05a741168390abc1faba19285}
    emits:
      payment:
        # the emit's declarations
```

Nothing is written, and no directory is made, until the profile is formed. The document is written readable by you alone, and never through a symbolic link: a link at the target is refused, and so is an `--out` that names the source file. The default name is `<exposeId>.profile.json` only when the exposeId holds nothing but letters, digits, `_`, `.` and `-`. Otherwise name the file with `--out`.

Each refusal names a stable code, for example `profile_expose_not_found`, `profile_source_unreadable`, `profile_value_refused` or `profile_out_is_a_link`, and nothing is written. A refusal names a column, a row or line number and the kind of value at fault, never the value itself.

*(since 0.47.0, [forge-cli #1250](https://github.com/Agenticstiger/forge-cli/pull/1250))* An output directory that is not writable is refused as `profile_write_failed`, for every profile run, and the message says that nothing was written. Through 0.46.0 the same case read `directory_not_writable`:

```text
❌ profile_write_failed  [ERR_PROFILE_WRITE_FAILED]
  detail: locked/p.json could not be written: its directory is not writable
  written: nothing
```

## Next: FLUX

A FLUX Simulation turns the profile into synthetic rows. [From your data to a synthetic copy](https://agenticstiger.github.io/flux/guide/from-your-data.html) follows the whole path: a contract from a data file, this profile, a Simulation written from the profile's numbers, then rows from the FLUX engine. The engine does not generate rows from a profile yet, so you write the Simulation's declarations from the values the profile published.

The engine checks a run against the profile it pins, from flux-sim-engine 0.6.0. It compares each fidelity property with a statistic the profile carries for it, such as `mean/1` or a histogram. `fluid profile` writes [`mean/1`](#the-mean-1-statistic), so the engine scores a `mean` property over a number column against the profile. With the guide's data and Simulation on flux-sim-engine 0.6.0, the `mean` property lands within its 10% margin, `fluxsim verify` passes and `fluxsim ship --profile` packs the run. A fidelity block whose properties are all such means, each without a `groupBy`, ships the same way when the profile published each of them. Any other property is still refused with `FLX-5037`.

*(since 0.32.0, [forge-cli #959](https://github.com/Agenticstiger/forge-cli/pull/959))* With [`--bundle`](#answering-a-fidelity-block-bundle), the profile answers every property of the block but a correlation, so flux-sim-engine 0.6.2 scores each of them against it, and a property whose groups the checks withheld scores as censored.

*(since 0.47.0, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* The `[profile]` extra asks for `pytz`. *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* It asks for `duckdb>=1.5.0,<3`, so DuckDB 2.x, which the engine's `sql` and `calibrate` extras need, can share an environment with forge. Installing each CLI in its own environment, with `uv tool install` or `pipx`, still works. The profile is a JSON file, and that file is the handoff from `fluid profile` to `fluxsim`. See [Installing next to the FLUX engine](../getting-started/README.md#installing-next-to-the-flux-engine).

The rest of the FLUX documentation is at [agenticstiger.github.io/flux](https://agenticstiger.github.io/flux/).
