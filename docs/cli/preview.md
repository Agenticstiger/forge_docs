# `fluid preview`

*(since 0.56.0, [forge-cli #1562](https://github.com/Agenticstiger/forge-cli/pull/1562))* Make a private Snowflake copy of a product for one pull request, let reviewer roles read the objects they can read on the source, and drop it when the pull request closes.

`fluid preview create` makes `<SOURCE>__PR_<number>` for each database the product binds: a TRANSIENT database with `DATA_RETENTION_TIME_IN_DAYS = 0` that holds a zero-copy clone of each schema the contract binds. A preview is for reading. It cannot yet be planned, applied or built against: see [Environment names `pr-<number>` are reserved](#reserved-environment-names).

## Syntax

```bash
fluid preview create CONTRACT --pr N [--from-env ENV] [--ttl TTL] [--reviewer-role ROLE] [--at TIME] [--allow-governance-role] [--reuse] [--json]
fluid preview list [CONTRACT] [--from-env ENV] [--live] [--json]
fluid preview destroy CONTRACT --pr N [--from-env ENV] [--json]
fluid preview sweep CONTRACT --expired [--from-env ENV] [--dry-run] [--json]
```

## Before the first preview

Apply the product first: the running role must see every table and view the contract binds. The role also needs a warehouse that it may use with secondary roles off. `create` checks that before it makes anything and refuses with `preview_warehouse_unusable`: set a warehouse for the role and grant it `USAGE` there.

A preview is tagged, and the tags live in the product's tag home, the first schema the product owns. Create them once, with the role that owns that schema. `create` writes nothing outside the preview, so when a tag is missing it refuses with `preview_tags_missing` and prints the statements:

```sql
CREATE TAG IF NOT EXISTS "LIBRARY"."LENDING"."FLUID_PREVIEW" ALLOWED_VALUES 'true';
CREATE TAG IF NOT EXISTS "LIBRARY"."LENDING"."FLUID_PREVIEW_PR";
CREATE TAG IF NOT EXISTS "LIBRARY"."LENDING"."FLUID_PREVIEW_SOURCE";
CREATE TAG IF NOT EXISTS "LIBRARY"."LENDING"."FLUID_PREVIEW_EXPIRES_AT";
```

## Who runs it

The role that deploys the product, signed in as the contract's Snowflake settings say. It needs `CREATE DATABASE` on the account, USAGE and SELECT on what it clones, and the right to set the four tags. Every `fluid preview` command runs with secondary roles off, so only the privileges of the running role and of the roles it holds count. `create` refuses:

- `ACCOUNTADMIN`, `ORGADMIN` and `SECURITYADMIN`, held directly or through another role (`preview_role_refused`);
- a role that holds `APPLY MASKING POLICY`, `APPLY ROW ACCESS POLICY` or `APPLY TAG` on the account, unless you pass `--allow-governance-role` (`preview_governance_role`).

It also warns when the running role owns a masking or row access policy of the preview: that role could change the policy there.

## Make a preview

```bash
fluid preview create contract.fluid.yaml --from-env prod --pr 123 --reviewer-role LIBRARY_REVIEW
```

```text
✅ LIBRARY__PR_123: 1 schemas of LIBRARY cloned
  expires 2026-12-27T21:34:58Z; record /work/loans/.fluid/previews/library.loans-332ca116/pr-123.json
  reviewers LIBRARY_REVIEW: SELECT on 1 objects
```

Without `--reviewer-role` the last line is `no reviewer role: only the running role can read the preview`.

`--ttl` (1h to 14d, 72h by default) sets when `sweep` may drop the preview. Nothing drops it on its own.

`--at` clones every schema as it was at one UTC time, within the source's Time Travel retention. Without it, each schema is cloned at its own moment. `--reuse` clones only the schemas the preview lacks, so `--at` does not move the others to another time: destroy the preview and create it again. `--at` with a time before the source's last [row expiry](../providers/snowflake.md#row-expiry) run brings back rows that the source has already deleted.

## What is copied

`create` clones each schema the contract binds, with what a Snowflake schema clone holds: tables and their data, views, functions, procedures, tasks (suspended; with `--at`, Snowflake does not copy them), and the masking policies, row access policies and tags kept in those schemas. A policy kept in a schema that is not cloned stays a reference to the original.

Not copied: schemas the contract does not bind, the database's own grants and database roles, external tables, the files of internal named stages, and objects the running role cannot see. Snowflake's [`CREATE ... CLONE` page](https://docs.snowflake.com/en/sql-reference/sql/create-clone) says that external tables are not cloned and that a storage lifecycle policy is not applied to a clone. `create` names the source tables and views that the running role sees and the preview lacks.

A preview does not carry a table's [storage lifecycle policy](../providers/snowflake.md#row-expiry), so it keeps rows that the source table deletes later. A table with `lifecycle.expire: true` can still be given to a reviewer: with `--reviewer-role`, `create` and `list` name such tables. Those rows go when the preview is destroyed. A preview expires at most 14 days after the last `create` on it, and `fluid preview sweep --expired` then drops it.

Some things in a copy still reach outside it:

- A cloned view, task or procedure keeps its text, so one that names the source database reads, or writes, the source. `create` lists the views that do. It does not look through functions, tasks or procedures.
- A semantic view still reads the source's tables, so a change made in the preview does not show in it. `create` and `list` name it.
- External functions, and functions and procedures with an external access integration, call the same endpoint as the originals. `create` lists them.
- A cloned external stage points at the same cloud location, and a table whose sequence is in a schema that is not cloned keeps using the source's sequence.

## Who can read a preview

A new preview is readable only by the running role and the roles that hold it: the new database and its schemas carry only their owner's grants, and a schema clone brings no database role. A clone does copy the grants on the objects inside, so before any reviewer gets access `create` revokes every grant on the preview database, its schemas and their objects, from every role: tables and views, functions, procedures, stages, sequences, file formats, streams, tasks, alerts, pipes, semantic views, secrets, tags, and masking and row access policies. It then reads the grants again, and stops if a grant on the database, a schema, a table or a view is left, or if it cannot see who owns one of them. Where it cannot read or revoke a grant on another object of a schema, reviewers get no USAGE on that schema, and `create` and `list` say why.

Each `--reviewer-role` then gets USAGE on the preview and on the schemas it can use on the source, and SELECT only on tables and views it can read there, so it reads no object in the preview that it cannot read on the source. The masking and row access policies are cloned with the schema and name the same roles. A role that cannot use the source database gets nothing, not even USAGE, and a role that is not a reviewer is granted nothing.

### When a reviewer gets no SELECT

`create` gives SELECT on an object only where it can confirm that the copy matches the source as it is now:

- the running role, or a role it holds, owns the object and its source;
- both carry the same policies, on the same columns, with the same signature, return type and body;
- a view has the same text on both;
- no policy or view is one that can answer differently in the preview with the same text;
- `create` can account for every policy and tag on both;
- the source carries the masking policies and the row access policy that `apply` attaches for the column restrictions and row filters of the contract. A build that makes a table again leaves it without them until the next `apply`: run `fluid apply`, then `fluid preview destroy` and `create`;
- the copy has no column that the source no longer has, which can happen with `--reuse` or an earlier `--at`: run `destroy` and `create`.

While one object of a preview database does not match its source, no view of that database gets SELECT. Event tables and semantic views never get it.

**Text that can answer differently.** A schema clone copies a mapping table with the schema, and a name written without its database then means the copy. So `create` reads the text of every policy and view, and holds SELECT back for:

- a policy that names a table without its database, or a table of a preview;
- a view that asks who is reading (`CURRENT_ROLE` and the like) and names a table in that way;
- either of them when it asks for a tag, the current database, a database role or anything else whose answer depends on the database, calls a function that forge does not know as one of Snowflake's, or cannot be read.

The masks and row filters that forge writes pass. For an object held back because a policy or view names a table without its database, write the database of every table there on the source (`LIBRARY.ACCESS.MEMBERS`, not `ACCESS.MEMBERS`), then run `destroy` and `create`: `--reuse` keeps the copies it has. A view written this way reads the source's tables, not the preview's copies.

**Tags.** No object of a schema whose tags differ from its source's gets SELECT, and no object at all when the source database carries tags of its own: a tag-based policy that hangs on them would not apply in the preview. Where Snowflake shows the running role a placeholder in place of a policy's or a tag's name in a definition, or the definition cannot be read, SELECT is held back. A role without both `APPLY MASKING POLICY` and `APPLY ROW ACCESS POLICY` on the account does not see which masking policies hang on a tag. For such a role, only the tags that say whose an object is pass, the ones `apply` and `create` set in the product's tag home: the four preview tags and the cost-attribution and product tags, such as `FLUID_PRODUCT_ID` and `FLUID_OWNER_TEAM`. Any other tag holds SELECT back, `FLUID_CLASSIFICATION`, `FLUID_SENSITIVITY`, `FLUID_TAGS` and the tags made from labels included.

To let reviewers read an object that carries a governance tag, run `create` as a role that owns the product's objects, holds both APPLY privileges on the account and may use the schemas of the policies and tags, with `--allow-governance-role`, or let the reviewers read the source.

`create` and `list` warn with the first five objects held back, each with its reason and the reviewers it concerns. The record's `notes`, also in the `--json` output, hold all of them.

## A preview does not follow the source

A preview is the source as it was when it was made: a row deleted from the source after the clone stays in the preview until `destroy`. `create --reuse` keeps the copy: it clones only schemas the preview lacks. It moves the expiry to `--ttl` from now, takes every grant away, compares the copies with their sources again, and grants only the reviewers named in that run, so pass every `--reviewer-role` each time. A reviewer then keeps SELECT only on objects whose copy still matches. For newer data, destroy the preview and create it again.

A grant taken from a reviewer on the source, or a mask or row filter added there, does not reach a preview until `create --reuse` or `destroy`.

## When a create stops

A refusal before the first change makes nothing, and with `--reuse` the existing preview and its grants stay as they were. After the first change, a failure ends with `preview_create_incomplete`. `create` revokes what the preview carries again, USAGE on its database and schemas first, reads it back, records the run as failed, and says who can read the preview now:

```text
❌ preview_create_incomplete  [ERR_PREVIEW_CREATE_INCOMPLETE]
  error: fluid preview create stopped after it began making pr-123: <the error>. The preview's databases, schemas, tables and views carry no grant now, so only the running role can read it. The preview's record says its privacy step failed.
```

The error then gives the `create` command to run again, with `--reuse` and this run's `--from-env`, `--ttl` (when not `72h`), `--at`, `--reviewer-role` and `--allow-governance-role`, and the `destroy` command. `create` makes a new preview's database before it clones the schemas, so an `--at` outside the source's Time Travel retention ends this way too: `destroy` drops the database that is left. When a grant may be left, the message reads instead `Its grants could not all be revoked again and checked, so a role that was given access before may still read LIBRARY__PR_123`: run `destroy`.

After Ctrl-C `create` does the same, and prints a warning with the `destroy` command when a grant may be left.

A run that is killed, such as a cancelled CI job, revokes nothing. The preview may exist half cloned, tagged since its first statement, and a new one's record says `pending`. A new preview is readable by the running role, and by its reviewers if `create` had started to grant them. In a killed `--reuse` run, roles given access before may keep it. Run `create --reuse` again or `destroy`; `sweep` drops it once it has expired.

## The record

`create` writes `.fluid/previews/<product>/pr-<number>.json` in the project: the databases and schemas, the reviewer roles, the expiry, what was held back, and `privacy`, which is `pending`, `done` or `failed`. Only its owner can read the file. `destroy` and `sweep` work without it, through the contract and the tags, so a CI job on a fresh checkout can drop a preview.

## List, destroy and sweep

```bash
fluid preview list contract.fluid.yaml --from-env prod --live
fluid preview destroy contract.fluid.yaml --from-env prod --pr 123
fluid preview sweep contract.fluid.yaml --from-env prod --expired --dry-run
```

`list` prints the previews the project has records of, with what each held back and its semantic views. `--live` also reads Snowflake for the databases named like a preview of the product, with each one's expiry and whether forge would drop it:

```text
live LIBRARY__PR_123: pr-123, expires 2026-12-27T21:34:58Z, guard ok
```

`destroy` drops the preview of one pull request. With a record it drops what the record names, and refuses another `--from-env`. Without one, pass the `--from-env` the preview was made with. When it finds nothing and has no record, it exits 1 with `preview_not_found`.

`sweep --expired` drops every expired preview of the databases the contract binds for `--from-env`. `--dry-run` lists them and drops nothing. Where the project has records of previews made with another `--from-env`, they are named, to be swept with it.

```text
✅ dropped LIBRARY__PR_123 (expired 2026-12-27T21:34:58Z)
```

### What is dropped

The only drop `fluid preview` issues is `DROP DATABASE` of a preview, and only when all of these hold, read from Snowflake just before it:

- the name is `<SOURCE>__PR_<number>` for a database that the record names or, without a record, one that this contract binds;
- it is no source database, of this contract or of any preview record in the project;
- its `FLUID_PREVIEW`, `FLUID_PREVIEW_PR` and `FLUID_PREVIEW_SOURCE` tags, in the product's tag home, say it is that preview;
- it is TRANSIENT.

A database that fails any of them, or that Snowflake will not drop, is left and reported: `destroy` fails with `preview_guard_refused`, and `sweep` exits 1, also with `--dry-run` when it lists a database the guard refuses.

Snowflake refuses to drop a database whose tag carries a masking policy of another database, and a cloned tag keeps its policy. `destroy` and `sweep` then revoke every grant on the preview database, read that back, take the policy off the preview's own copy of the tag with `ALTER TAG ... UNSET MASKING POLICY`, check the guard again and drop. When a grant stays, the policy stays on. When the running role cannot take the policy off, the message names the tag and the statement to run, and the record is kept. No statement touches the source's tags. `create` refuses a new preview (`preview_could_not_be_dropped`) when it can see such a policy and the running role could not take it off.

## In CI

- `create --reuse` when a pull request opens and on each push, with the same `--from-env` and `--reviewer-role` options;
- `destroy` when it closes;
- `sweep --expired` on a schedule, for previews a job missed.

`destroy` and `sweep` need no record from an earlier job: pass the same `--from-env`.

## Time and cost

A preview is a zero-copy clone, so it adds no storage when it is made. Data that the source replaces or drops afterwards stays stored, and billed, while the preview holds it, and data changed in the preview is stored for the preview. A preview is TRANSIENT with a retention of 0 days, so it keeps no Time Travel and has no Fail-safe. Give it a short `--ttl` and destroy it when the pull request closes.

`create` reads every object of the preview, and each table and view on the source as well. With `--reviewer-role` that takes a few seconds per table. It also reads every grant the running role holds (`SHOW GRANTS TO ROLE`), but not the grants of the database roles of Snowflake's own `SNOWFLAKE` database, whose privileges stay inside it. In one measurement, about 14 objects took about 5 minutes: the running role held about 3,000 grants, and reading them alone took about 4 minutes. A role with fewer grants waits less.

<a id="reserved-environment-names"></a>

## Environment names `pr-<number>` are reserved

Every command that reads a contract for an environment refuses one named `pr-<number>`, in any case, with `contract_env_reserved`, whether or not an overlay of that name exists. `fluid validate` reports it as `contract_load_failed` with the same message, and `fluid generate ci --fluid-env-default` refuses such a name too. Without the refusal, `--env pr-7` would load the base contract and reach the databases it binds.

## Options

| Option | Commands | Description |
| --- | --- | --- |
| `CONTRACT` | all | The contract file. `list` reads `contract.fluid.yaml` when you give none. |
| `--pr N` | `create`, `destroy` | The pull request number, 1 to 999999999. |
| `--from-env ENV` | all | The environment the preview copies, whose overlay is applied. Use the same one for every command on a preview. |
| `--ttl TTL` | `create` | How long until `sweep` may drop it: `1h` to `14d`. Default `72h`. |
| `--reviewer-role ROLE` | `create` | A role that may read the preview as much as it reads the source. An upper-case unquoted name. Repeat for more. |
| `--at TIME` | `create` | Clone the source as it was at this UTC time, `YYYY-MM-DDTHH:MM:SSZ`. |
| `--allow-governance-role` | `create` | Run with a role that holds an account-level APPLY privilege. |
| `--reuse` | `create` | Keep an existing preview of this pull request. |
| `--live` | `list` | Also read the previews from Snowflake. |
| `--expired` | `sweep` | Required: drop the previews whose expiry has passed. |
| `--dry-run` | `sweep` | List them and drop nothing. |
| `--json` | all | Print JSON. |

## Refusals

| Event | What to do |
| --- | --- |
| `preview_tags_missing` | Run the printed `CREATE TAG` statements once. |
| `preview_warehouse_unusable` | Set a warehouse for the running role and grant it `USAGE` there. |
| `preview_role_refused` | Run as the deploy role, not as an administrator role. |
| `preview_governance_role` | Run as the deploy role, or pass `--allow-governance-role`. |
| `preview_role_unsupported` | Run as a role whose name is upper-case and unquoted. |
| `preview_role_hierarchy_too_deep` | A role holds more than 500 roles. Use one that holds fewer. |
| `preview_reviewer_unreadable` | The running role cannot read the reviewer role's grants. Name a role it can see. |
| `preview_source_missing` | Apply the product first, and run as the deploy role. |
| `preview_contract_unsupported` | See [Limits](#limits); the message names the binding. |
| `preview_could_not_be_dropped` | A tag of the product carries a masking policy from outside its schema. Run as a role that owns the tag and holds `APPLY MASKING POLICY` on the account, with `--allow-governance-role`, or keep the tag in a schema the product does not bind. |
| `preview_exists` | Pass `--reuse`, or destroy the preview first. |
| `preview_exists_unguarded` | A database of that name exists that forge did not make. Pick another number, or check it and drop it by hand. |
| `preview_env_mismatch` | Use the `--from-env` the preview was made with. |
| `preview_contract_changed` | The contract no longer binds a database or schema the preview holds. Run `destroy`, then `create`. |
| `preview_at_invalid`, `preview_at_out_of_retention` | Pick a past UTC time within the source's Time Travel retention. On a new preview, a time outside retention ends as `preview_create_incomplete`: see [When a create stops](#when-a-create-stops). |
| `preview_options_invalid`, `preview_pr_invalid` | `--ttl` is outside 1h to 14d, a reviewer role is not an upper-case unquoted name, or `--pr` is out of range. |
| `preview_not_found` | Pass the `--from-env` the preview was made with. |
| `preview_guard_refused` | `destroy` did not drop a database: the message says why. |
| `preview_env_unreadable` | `destroy` cannot read the contract for the record's `--from-env`. Restore that overlay, or check the preview's tags and drop it by hand. |
| `preview_record_invalid` | A file in `.fluid/previews` is not a record `create` wrote. Remove it: `destroy` also works without it. |
| `preview_create_failed`, `preview_list_failed`, `preview_sweep_failed`, `preview_destroy_failed` | The sign-in failed or Snowflake refused a statement; the message is Snowflake's. |

## Limits

- Every expose of the product must be bound to Snowflake, with upper-case unquoted database, schema and table names.
- A product bound to a shared or pooled database or schema cannot be previewed, and neither can one bound to the `SNOWFLAKE` database. Schemas the contract does not bind are not copied.
- A product bound to a schema named `PUBLIC` cannot be previewed: every new database already has one. `create` refuses the contract (`preview_contract_unsupported`) before it asks Snowflake.
- A preview cannot be planned, applied or built.
- When another role the running role holds owns the preview, that role can read it too.
- Without the record, a preview database whose source the contract no longer binds is not found. Run `destroy` with a contract that still binds that source.
- With `--reviewer-role`, a grant that a reviewer role holds, directly, through a role it holds or through `PUBLIC`, on a table or view with a quoted or lower-case name stops `create` (`preview_create_incomplete`). Destroy the preview, and rename the object before you grant on it again.
- A grant of a role that is not a reviewer on a kind of object not listed above, such as a model, a Git repository or a policy that is neither a masking nor a row access policy, is not revoked if Snowflake copies the object with its schema.
- An object of the preview that the running role cannot see at all, because another role owns it and the running role holds no privilege on it, is in no list: `create` can neither name it nor revoke a grant on it.
- Snowflake does not tell a role without the account's APPLY privileges that a masking policy hangs on a tag. Do not hang one on a tag that only says whose an object is: `create` run by such a role does not see it.
- A policy or a view that calls a function forge does not know as one of Snowflake's gets no SELECT, though it may read no table.
- For a conditional mask, a change of its `USING` columns is not seen when Snowflake lists no argument columns for it.
- Reading the policies of an event table is not verified. If Snowflake rejects that read, `create` with a `--reviewer-role` stops with `preview_create_incomplete` before any reviewer gets access.
- Two limits come from Snowflake's documentation ([`CREATE ... CLONE`](https://docs.snowflake.com/en/sql-reference/sql/create-clone), [cloning considerations](https://docs.snowflake.com/en/user-guide/object-clone)) and were not tested with forge: a schema that holds a hybrid table cannot be cloned, so its preview fails, and a Snowflake-managed Iceberg table is cloned only between transient objects, so a preview of a product with a permanent one may fail too.
