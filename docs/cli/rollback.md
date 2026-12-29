# `fluid rollback`

Restore a table from a snapshot recorded in `.fluid/rollback-state.json`. *(since 0.56.0, [forge-cli #1531](https://github.com/Agenticstiger/forge-cli/pull/1531))* No `fluid apply` takes a snapshot today, so this command restores only what an earlier release recorded in that file.

Added in `0.8.0`.

::: warning Do not count on this to undo a destructive apply
`fluid rollback` restores from a state file. It does not create backups, and no apply does: the clouds apply through OpenTofu, which has no snapshot step, and the local provider takes none. The data-loss gate ([the mode gate](./apply.md#the-mode-gate) on the `apply` page) says so before it lets you proceed with `replace`.

Back up the target yourself before a destructive apply. [Evolve a live product](../recipes/evolve-a-live-product.md#breaking-changes-replace-and-rollback) walks through a `replace` and what to check first. The rest of this page describes what `fluid rollback` does when a state file is present.
:::

## Syntax

```bash
# Restore
fluid rollback --env ENV --product PRODUCT_ID [--snapshot NAME] [--dry-run] [--yes]

# Discovery (read-only)
fluid rollback --list [--env ENV] [--product PRODUCT_ID]
```

## Options

### Restore mode

| Option | Description |
| --- | --- |
| `--env` | Environment the product was applied to, matched against the `env` recorded in each snapshot. Required for restore. |
| `--product` | Product ID from the contract (its `id` field). Required for restore. |
| `--snapshot` | Name of the snapshot to restore, as shown in the `backup_name` column of `--list`. Default: the newest snapshot that matches `--env` and `--product`; see [Which snapshot is "latest"](#which-snapshot-is-latest). |
| `--state-file` | Path to the rollback state file. Default `.fluid/rollback-state.json` relative to the current directory. |
| `--dry-run` | Print the chosen snapshot and the restore statement without running it. |
| `--yes` | Confirm the destructive restore. Required unless `--dry-run` is set. |

### Discovery mode

| Option | Description |
| --- | --- |
| `--list` | List the snapshots in the state file and restore nothing. Narrow with `--env` and `--product`. Read-only. |

## The state file

`.fluid/rollback-state.json` is a JSON object with a `version` and a list of `snapshots`. An entry that an earlier release recorded has this shape:

```json
{
  "version": "1",
  "snapshots": [
    {
      "backup_name": "BACKUP_SUBSCRIBER360_1790600000",
      "captured_at": "2026-09-28T12:53:20Z",
      "env": "prod",
      "product_id": "silver.telco.subscriber360_v1",
      "provider": "snowflake",
      "location": {
        "database": "TELCO_LAB",
        "schema": "BRONZE",
        "table": "SUBSCRIBER360",
        "backup_table": "BACKUP_SUBSCRIBER360_1790600000"
      },
      "ddl": [
        "CREATE OR REPLACE TABLE TELCO_LAB.BRONZE.SUBSCRIBER360 CLONE TELCO_LAB.BRONZE.BACKUP_SUBSCRIBER360_1790600000"
      ]
    }
  ]
}
```

The `ddl` array is stored for the record and never executed. `fluid rollback` rebuilds the restore statement from `location` after checking that each part is a valid identifier. A state file is plain data that teams commit and review in pull requests, so a crafted `ddl` entry cannot make a restore run arbitrary SQL, and a `location` value with a space, quote or semicolon is rejected.

### Per-provider restore

The `provider` recorded in a snapshot picks the restore:

| `provider` | Restore statement | Notes |
| --- | --- | --- |
| `snowflake` | `CREATE OR REPLACE TABLE <db>.<schema>.<table> CLONE <db>.<schema>.<backup_table>` | A zero-copy table clone, one table per snapshot. Runs through the Snowflake provider, so the Snowflake driver must be installed. |
| `gcp`, `bigquery` | ``CREATE OR REPLACE TABLE `<project>.<dataset>.<table>` AS SELECT * FROM `<project>.<dataset>.<backup_table>` `` | BigQuery has no clone, so the restore copies the backup. Runs with the BigQuery client library under your default credentials. `location.database` holds the project and `location.schema` the dataset. |
| `redshift` | Not implemented | Fails with `rollback_redshift_not_implemented` and exit `2`. Restore by hand: `TRUNCATE` the live table and `INSERT INTO <live> SELECT * FROM <backup>` inside a transaction. |
| `aws` | Not accepted | A snapshot with `provider: aws` fails with `rollback_unknown_provider`. It is deliberately not routed to the Redshift restorer. |

Any other `provider` value fails the same way, and the error lists the supported ones.

## Which snapshot is "latest"

*(since 0.56.0, [forge-cli #1531](https://github.com/Agenticstiger/forge-cli/pull/1531))* A restore without `--snapshot` takes the newest matching snapshot, by the `captured_at` time in the state file. Through 0.55.0 it took the oldest one, and `--list` showed no time.

With two snapshots recorded for the same product, `--dry-run` selects the newer one:

```bash
fluid rollback --env prod --product silver.telco.subscriber360_v1 --dry-run
```

```text
[rollback] env=prod product=silver.telco.subscriber360_v1 provider=snowflake snapshot=BACKUP_SUBSCRIBER360_1790600000 timestamp=2026-09-28T12:53:20Z dry-run=True
[rollback] snowflake CLONE plan:
    CREATE OR REPLACE TABLE TELCO_LAB.BRONZE.SUBSCRIBER360 CLONE TELCO_LAB.BRONZE.BACKUP_SUBSCRIBER360_1790600000;
[rollback] ✔ dry-run complete; no state mutated.
```

`--list` prints newest first, so the first row is the one a restore takes by default.

## Examples

### Discovery before a restore

`--list` reads the state file and never touches a provider:

```bash
fluid rollback --list
```

```text
  #  timestamp                   env       mode                  product_id                                  backup_name
------------------------------------------------------------------------------------------------------------------------
  1  2026-09-28T12:53:20Z        prod      —                     silver.telco.subscriber360_v1               BACKUP_SUBSCRIBER360_1790600000
  2  2026-09-21T14:13:20Z        prod      —                     silver.telco.subscriber360_v1               BACKUP_SUBSCRIBER360_1790000000

[rollback] 2 snapshot(s). Restore with: fluid rollback --env <ENV> --product <ID> --snapshot <BACKUP_NAME> --yes
```

Narrow it:

```bash
fluid rollback --list --env prod
fluid rollback --list --product silver.telco.subscriber360_v1
```

`--list` exits `0` when the state file does not exist. A workspace with no snapshots is not a failure.

### Preview a restore

`--dry-run` prints the statement without running it, and needs no database credentials:

```bash
fluid rollback --env prod --product silver.sales.orders_v1 --state-file multi.json --dry-run
```

```text
[rollback] env=prod product=silver.sales.orders_v1 provider=gcp snapshot=BACKUP_orders_1790000000 timestamp=None dry-run=True
[rollback] bigquery CTAS restore plan:
    CREATE OR REPLACE TABLE `demo-proj.sales.orders` AS SELECT * FROM `demo-proj.sales.BACKUP_orders_1790000000`;
[rollback] ✔ dry-run complete; no state mutated.
```

Run a dry run before every restore on a production environment, and read the statement it prints.

### Restore a named snapshot

```bash
fluid rollback \
  --env prod \
  --product silver.telco.subscriber360_v1 \
  --snapshot BACKUP_SUBSCRIBER360_1790600000 \
  --yes
```

Copy the `backup_name` from `fluid rollback --list`. Without `--yes` and without `--dry-run`, the command refuses and exits `2`:

```text
CLI command error
❌ rollback_confirmation_required  [ERR_ROLLBACK_CONFIRMATION_REQUIRED]
  hint: rollback is destructive (overwrites the current product state). Re-run with --yes to confirm, or --dry-run to preview the plan.
```

### When the snapshot does not exist

A `--snapshot` that matches nothing for that `--env` and `--product` lists the names that do:

```text
❌ rollback_snapshot_name_not_found  [ERR_ROLLBACK_SNAPSHOT_NAME_NOT_FOUND]
  name: nope
  env: prod
  product_id: silver.telco.subscriber360_v1
  available: ['BACKUP_SUBSCRIBER360_1790000000', 'BACKUP_SUBSCRIBER360_1790600000']
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | A restore, a dry run or a listing finished. |
| `2` | The command refused or failed: missing `--env` or `--product`, no `--yes`, no state file, no matching snapshot, an unsupported or unimplemented provider, an identifier that fails validation, or the restore statement failed. |

## Safety properties

- **A confirmation gate.** A restore without `--yes` and without `--dry-run` exits `2` and changes nothing.
- **Restore statements are rebuilt, not replayed.** The statement comes from `location` after identifier validation, never from the stored `ddl`.
- **One statement.** The restore runs the single statement `--dry-run` shows. It does not touch grants, policies or other resources.
- **Read-only discovery.** `--list` returns before any provider call.

## Notes

- `.fluid/rollback-state.json` is a record of destructive operations. Commit it to the product repository for an audit trail, or keep it local and rely on warehouse-level retention.
- The snapshots themselves are tables in your warehouse (`BACKUP_<table>_<unix timestamp>`, in the table's own schema or dataset). The state file only records where they are, so deleting a backup table makes the matching entry unusable.
- For how destructive modes and the data-loss gate work, see [`fluid apply`](./apply.md) and [Production troubleshooting](../advanced/production-troubleshooting.md#apply-data-loss-gate).
