---
title: DuckDB sandbox for contract SQL
description: What SQL inside a contract can read and write on the local DuckDB engine, how to grant more, and the limits of the sandbox.
---

# DuckDB sandbox for contract SQL

From CLI 0.18.0, every DuckDB connection the engine opens runs inside
DuckDB's own sandbox. SQL in a contract can read and write the contract's
directory and the locations the contract declares. It cannot read the rest of
the host, fetch a URL other than a declared `s3://` location, attach another
database, install an extension, or change those settings. On a DuckDB 2.0
release the first limit has one gap: see
[The path check on DuckDB 2.0](#the-path-check-on-duckdb-2-0).

::: warning Breaking in 0.18.0
- A declared input, output or acquisition source **outside the allowed
  directories is refused before any SQL runs**, including absolute landing
  paths such as `/data/landing/*.csv`. The operator allows a directory with
  [`FLUID_DUCKDB_ALLOWED_DIRS`](#reading-a-file-from-another-directory).
- **Functions DuckDB used to autoload no longer work in contract SQL**:
  `sqlite_scan`, `read_xlsx`, `ST_Read`, `delta_scan`, `iceberg_scan`.
- **Contract SQL can no longer read `http(s)://`, `gs://` or Azure URLs**,
  declared or not. Only declared `s3://` locations are reachable; land other
  remote data with an acquisition build first.
- **`SET` and `PRAGMA` statements that change a DuckDB setting**
  (`memory_limit`, `threads`, `TimeZone`, …) in contract SQL now fail the
  action. Remove them from the SQL.
- The `local` extra requires **`duckdb>=1.5.0`**, and the engine refuses to
  open DuckDB on anything older.

Migration steps are in the [0.18.0 upgrade notes](../RELEASE_NOTES_0.18.0.md).
:::

## Example

The build below reads the contract's own CSV. It works as before:

```yaml
# orders/parts/build.yaml
id: summarise
pattern: embedded-logic
engine: sql
properties:
  sql: SELECT id, amount * 2 AS doubled FROM read_csv('data/orders.csv')
```

```console
$ fluid apply contract.fluid.yaml --mode amend-and-build --yes
🔷 Build 'summarise' (embedded-SQL / local DuckDB)
   ✅ Completed in 0.02s — 1 action(s) executed
   📁 /work/orders/out/summary.csv
```

The same build pointed at a host file is refused by DuckDB:

```yaml
  sql: SELECT * FROM read_csv('/etc/passwd')
```

```console
$ fluid apply contract.fluid.yaml --mode amend-and-build --yes
🔷 Build 'summarise' (embedded-SQL / local DuckDB)
   ❌ Failed: 1 action(s) failed
      Permission Error: Cannot access file "/etc/passwd" - file system operations are
      disabled by configuration DuckDB refused it: contract SQL may only read and write
      the locations the contract declares and its own directory (/work/orders,
      /work/orders/runtime, $TMPDIR/fluid_gxyqoqe4, /work/orders/out/summary.csv).
      Declare the file as an input under the contract's directory or workspace, or move
      it there (the operator can allow another directory with FLUID_DUCKDB_ALLOWED_DIRS).
```

The list in parentheses is exactly what that build's SQL may touch: the
contract's directory, `./runtime`, the run's scratch directory, and the
declared output.

A relative path in SQL is opened relative to the working directory, and
`./runtime` is the working directory's `runtime/`. Run `fluid` from the
contract's directory, as above, or write paths that resolve inside it: the
same build run as `fluid apply orders/contract.fluid.yaml` from the parent
directory is refused (`Cannot access file "data/orders.csv"`), and its list
shows `<cwd>/runtime` rather than `orders/runtime`.

## What SQL is refused

A file DuckDB refuses is followed by `DuckDB refused it: …`. forge refuses some statements itself, before DuckDB runs them, with `DuckDBSandboxError`:

| SQL in the contract | Error |
|---|---|
| `read_csv('/etc/passwd')`, `read_text(...)`, `read_blob(...)`, `read_parquet(...)`, `read_json(...)`, `glob('/etc/*')` on a path outside the list | `Permission Error: Cannot access file …` |
| `read_csv('../shared/x.csv')`, `<dir>/./../`, a symlink that points outside | `Permission Error: Cannot access file …` |
| `read_csv('https://example.com/x.csv')`, or any `http(s)://`, `gs://` or Azure URL, declared or not (only declared `s3://` locations are readable) | On DuckDB 2.x: `Permission Error: Cannot access file "https://example.com/x.csv" - file system operations are disabled by configuration`. On DuckDB 1.5, when the build declares no `s3://` location: `File https://example.com/x.csv requires the extension httpfs to be loaded` |
| `INSTALL httpfs`, or `LOAD` of an extension | `The SQL holds a statement of kind LOAD, which a build's SQL may not hold` |
| `SET` | `The SQL holds a statement of kind SET, which a build's SQL may not hold` |
| `read_xlsx(...)`, `sqlite_scan(...)`, `ST_Read(...)`, `delta_scan(...)`, `iceberg_scan(...)` | `Catalog Error: Table Function with name "read_xlsx" is not in the catalog` |

`ATTACH` and `COPY` are refused too: `The SQL holds an ATTACH statement, which
writes a file or database of its own`, and the same line for `COPY`. `~/…` is
refused unless the matching file under `$HOME` is itself in the list.

*(since 0.50.2, [forge-cli #1315](https://github.com/Agenticstiger/forge-cli/pull/1315))* The session time zone is UTC on the connections that land a build's output and on the local provider's connection. forge sets it before it locks the configuration, so SQL has no need of `SET TimeZone`, which stays refused. A `TIMESTAMPTZ` that a build lands in a CSV carries a `+00` offset on every machine, and `CURRENT_DATE` and a cast of a `TIMESTAMPTZ` to a `DATE` or a `TIMESTAMP` give UTC values. Through 0.50.1 the offset and those values followed the machine's zone.

### Functions that used to autoload

DuckDB used to install and load an extension the first time a query called
one of its functions. With autoloading off, functions from extensions the
engine does not load for that build are not in the catalog, even for a file
inside the contract's directory:

```console
   ❌ Failed: 1 action(s) failed
      Catalog Error: Table Function with name "read_xlsx" is not in the catalog, but it
      exists in the excel extension. ... DuckDB refused it: contract SQL runs with
      extension autoloading off and cannot INSTALL or LOAD one, so functions from
      extensions the engine does not load (sqlite_scan, read_xlsx, ST_Read, delta_scan,
      iceberg_scan) are not available. Read the data as CSV, Parquet or JSON, or land it
      with an acquisition build first.
```

DuckDB's own hint in that message (`INSTALL excel; LOAD excel;` or
`SET autoload_known_extensions=1`) does not apply: contract SQL cannot run
either. Convert the file to CSV, Parquet or JSON, or land the data with an
acquisition build first.

## What each kind of SQL can reach

| Where the SQL runs | It can read and write |
|---|---|
| Embedded-SQL build on the local DuckDB engine (`builds[].properties.sql`) | the contract's directory, the FLUID workspace it sits in (`fluid.workspace.yaml`), `./runtime`, the run's scratch directory, each declared `parameters.inputs[].path`, each resolved `consumes[]` upstream, the expose's landing path, and the `s3://` prefixes those name. A declared local path counts only [inside the allowed directories](#declared-locations-stay-inside-the-allowed-directories). |
| DuckDB acquisition build (`pattern: acquisition`, `engine: duckdb`) | the contract's directory, the declared `source.connection.uri` (or stream paths), and each stream's landing file, each inside the allowed directories. *(since 0.22.0, [forge-cli #740](https://github.com/Agenticstiger/forge-cli/pull/740))* A `postgres` or `mysql` source is attached read-only before the sandbox closes. A `sqlite` source is attached then too, and its file must also be inside the allowed directories. |
| `fluid validate` quality rules, `fluid verify`, `fluid diff` | the one file being checked. *(since 0.54.0)* `diff`, `test` and `contract-validation` read a local output only where `verify` does: the contract's directory (unless that is a home or temp directory or `/`), its workspace with the upstream roots, and the `FLUID_DUCKDB_ALLOWED_DIRS` directories |
| A reference rule of `fluid test` and `fluid contract-validation` | *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* the one file of the referenced product, inside the contract's directory, its workspace, the roots in `FLUID_UPSTREAM_CONTRACTS` and the `FLUID_DUCKDB_ALLOWED_DIRS` directories: see [Reference rules on the local provider](../cli/test.md#reference-rules-on-the-local-provider) |
| Legacy local-provider module `fluid_build.contract_tests` (no `fluid` command uses it) | each declared input file and each output file, each under the working directory or a `FLUID_DUCKDB_ALLOWED_DIRS` directory. *(since 0.54.0, [forge-cli #1479](https://github.com/Agenticstiger/forge-cli/pull/1479))* The working directory counts only when it is a project directory: the filesystem root, a home directory or one that holds it, another account's home, and a system temp directory or one that holds it do not. The operator can list the project's directory or a home or temp directory in `FLUID_DUCKDB_ALLOWED_DIRS`; `/` cannot be listed |
| Discovery (`fluid forge data-model from-source`, `discover`) | the one file or URL being introspected; a JDBC source is attached first |
| MCP output port (DuckDB driver) | the bound file |

## Links inside an allowed folder

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* DuckDB 1.5.x and 2.x are both supported: the `local` and `profile` extras take `duckdb>=1.5.0,<3`. DuckDB 2.x needs Python 3.11 or newer, so Python 3.10 stays on 1.5.x. CI runs the sandbox suites on the 1.5 floor, the newest 1.5.x and the newest 2.x, and `fluid doctor` no longer reports 2.x as unsupported.

Before a sandboxed connection opens, forge lists each folder it may read or write, without following links and without opening a file. A Windows junction counts as a link. The connection is refused, with the link named as it sits below its folder and the fix, when a link inside:

- leads to a directory outside every allowed folder;
- leads to a folder higher up than the link itself. A link to a directory must lead at least as many names down as it sits below its folder, so a link to the root of another allowed folder is refused and one to a folder inside it is not;
- leads to nothing it can name (a dangling link).

A folder that can be entered but not listed is refused too. These are not refused: a link to a file, a link to a place inside that does not exist yet and is deep enough, and a link into a place this process may not enter. The folders above an allowed folder are listed as well (their own entries only), and a link among them that leads outside to a place holding a path like the allowed folder's own is refused. When the contract's own SQL is about to run, the directory of each single granted file is checked the same way.

A broad folder (the file-system root, a home directory or one that holds it, a system temp folder or one that holds it, another account's home) is never walked: where it holds a granted file, only its direct entries are looked at.

A check reads at most 250,000 directory entries in all, counting the folders it walks and the folders above them. Going over the limit refuses the connection. The operator can raise it with `FLUID_DUCKDB_LINK_WALK_MAX_ENTRIES`, which a project `.env` cannot set. Folders such as `node_modules` and `.venv` count toward it, so keep them out of an allowed folder. A clean check stands for 15 seconds for the same folders. A link another process creates after the check is not looked for, and a link outside the folders the check lists is not followed.

A refusal of a local apply carries its `why`, its `fix` and its code (`DuckDBSandboxError`), including the name of `FLUID_DUCKDB_LINK_WALK_MAX_ENTRIES`.

Tools make links of this kind. Keep `node_modules` outside the folder (for pnpm, `--node-linker=hoisted`), keep a dbt local package inside the project and at least as many folders down as `dbt_packages/<name>`, build Bazel with `--symlink_prefix=/`, and build with Nix using `--no-link` or `-o` with a path outside the folder. forge's own OpenTofu runs keep their data directory (`.terraform`) outside the project, in `<user cache>/fluid/tofu-data/`, so a shared plugin cache leaves no links under `.fluid/iac`. For a stack of your own, set `TF_DATA_DIR` to a folder outside the project. The next `init` of a workdir an older release initialised removes the old `.fluid/iac/**/.terraform` and logs `tofu_old_data_dir_removed`.

A declared path that goes up from a folder link, such as `alias/../b.csv` where `alias` is a link, is refused with the fix on every DuckDB version, before a connection opens. Declare the place the link leads to (`data/b.csv`).

## The path check on DuckDB 2.0

*(since 0.51.0, [forge-cli #1349](https://github.com/Agenticstiger/forge-cli/pull/1349))* The DuckDB 2.0 releases (2.0.0 and 2.0.1 so far) check a path against the allowed folders with `..` folded before the links in the path are followed. A path built while a query runs can then pass through a link and name a file outside the allowed folders. [duckdb/duckdb#29765](https://github.com/duckdb/duckdb/pull/29765) changes this, and no DuckDB release carries it yet.

On those releases, a connection that grants local folders or files logs this warning once per run *(its text since 0.56.0)*:

```text
duckdb_path_check_folds_dotdot: DuckDB 2.0.1 checks a file path by its text and can open another one, so its check alone does not hold contract SQL in the allowed folders. forge refuses the links and the names that are known to use this; only DuckDB 1.5 or the strict setting is certain. Pin duckdb<2 (pip install 'duckdb<2'), or set FLUID_DUCKDB_PATH_CHECK=strict to refuse forge's DuckDB connections to local files on this DuckDB.
```

If you run contracts that other people wrote, use one of the two. Run each of them in a container or a virtual machine of its own as well, with every version: the makers of DuckDB advise this for any SQL that you do not trust.

`FLUID_DUCKDB_PATH_CHECK` says what happens:

| Value | On a DuckDB 2.0 release | On another DuckDB |
| --- | --- | --- |
| unset, or `warn` (the default) | The warning, and the connection opens | Nothing |
| `strict` | The connection is refused (`DuckDBSandboxError`) | Nothing |
| anything else | Refused | Refused |

Case and surrounding spaces are ignored, and an empty value counts as unset.

The setting is read only for a connection that grants local folders or files. A connection that grants none, such as pure in-memory work, is not checked. A project `.env` cannot set it. A dbt build opens DuckDB through dbt-duckdb, not through these connections.

To clear the warning, install a 1.5 release with `pip install 'duckdb<2'`.

*(since 0.56.0)* **Names with a backslash.** On macOS and Linux with DuckDB 2, `fluid` gives DuckDB no local path with a backslash, and it runs no contract SQL where the repository holds a folder or a link with one. Rename the folder, or install `duckdb<2`. DuckDB 1.5 and Windows are not affected. Keep contracts in a repository, so that `fluid` can look at all that came with one.

A contract that declares a local path with a backslash, such as `out\orders.csv`, stops on macOS and Linux with every DuckDB version: write it with `/`, which works on Windows too. So does a contract, or a dbt project with a DuckDB database, in a folder with a backslash in its own name, and `fluid mask`, `fluid profile`, `fluid privacy-audit`, `fluid init --discover` and `fluid forge data-model from-source` for a local file or SQLite database in such a folder.

With DuckDB 2, contract SQL and the opening of a DuckDB file that is there stop where there are more than 400,000 files and folders to look at, counted over the repository, the folders opened to the SQL, the folder of a DuckDB database and those of `FLUID_UPSTREAM_CONTRACTS`. Raise `FLUID_DUCKDB_LINK_WALK_MAX_ENTRIES`, for example with the line below, which a project `.env` cannot set, or install `duckdb<2`. They also stop where a folder there can be entered but not listed. With a home folder that is kept in git, run `git init` in a project or database folder that is no repository of its own. After each build and each orchestration step, `fluid` checks the folders again for links that lead out of them, so a large project takes a little longer per step. Where a DuckDB database lies in a large folder that is no repository, such as Documents, a folder of its own for the database helps too.

```bash
export FLUID_DUCKDB_LINK_WALK_MAX_ENTRIES=2000000
```

`fluid test` does not show this reason: it reports a rule as not executed because the engine failed (`DuckDBSandboxError`). Set the variable in your shell and run it again, or run `fluid apply`, which names the limit.

## Statements contract SQL may run

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* The SQL of a local build, of a contract test and of a quality rule is read as statements before any runs. Only `SELECT`, `CREATE`, `INSERT`, `UPDATE`, `DELETE` and `DROP` are allowed, and a `PIVOT` without an `IN` list. Every other kind is refused with the fix: `COPY` in either direction, `EXPORT DATABASE`, `COPY FROM DATABASE`, `ATTACH`, `SET`, `PRAGMA`, `CALL`, `INSTALL`, `LOAD`, `PREPARE`, `EXECUTE`, `EXPLAIN`, `MERGE INTO`, `ALTER`, `BEGIN` and `VACUUM`. A `PRAGMA` that only reads, such as `PRAGMA table_info('t')`, runs on DuckDB 1.5 and is refused on 2.x: use `DESCRIBE`. This holds whether or not the build writes a masked expose.

```text
The SQL holds a COPY statement, which writes a file or database of its own
  why: A build writes only the files the provider writes and checks.
  fix: Keep to SELECT, CREATE, INSERT, UPDATE, DELETE and DROP. Read files with read_csv or read_parquet in a SELECT, or INSERT INTO t SELECT * FROM read_csv(...), and declare an extra output as another expose.
  code: DuckDBSandboxError
```

To read a file, use `read_csv` or `read_parquet` in a `SELECT`. For another output, declare an expose.

Other refusals of the same kind, each with its fix:

- `CREATE SECRET` and `DROP SECRET`, in every spelling (`OR REPLACE`, `TEMPORARY`, `PERSISTENT`, in a statement list), and a call to `duckdb_secrets()` or `which_secret()`. The engine sets up the credentials and endpoints a run reads from before the connection locks, and they stay redacted.
- A call to a function that runs text as SQL or switches on logging, such as `query()`, `histogram_values()` or `enable_logging()`.
- `current_setting`, `duckdb_settings()`, `pg_settings` and `load_aws_credentials()`, and a query that opens with `SHOW`. This holds for the MCP output port's free-form query and its driver guard too.
- An object-store URL (`s3://`, `gs://`, `gcs://`, `r2://`, `abfss://` and the like) with a query string or a fragment, with or without the allow list. Write `scheme://bucket/key` and set the endpoint, region or addressing style in the binding, in the credential secret, or in `AWS_ENDPOINT_URL[_S3]` and `AWS_REGION`.
- SQL that holds a Unicode space or an invisible format character (a no-break space, a zero-width space, a byte order mark) used as white space, when DuckDB reads the statement differently the second time (a quote in a block comment, or an E string with an escaped quote, before it), and, on DuckDB 1.5, in a `PIVOT` without an `IN` list. In a string, a quoted name or a comment these characters are fine.

## Object stores

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* Set `FLUID_OBJECT_STORE_ALLOWLIST` (`s3://bucket,gs://bucket`, operator-only like every `*_ALLOWLIST`) on any machine that runs contracts you did not write. It lists the buckets a contract may open with your credentials. `fluid apply` and `fluid verify` refuse any other bucket by name, before an extension is loaded, a credential secret is created or a request is sent. It covers the DuckDB landing (source and destination), the embedded-SQL build and `fluid verify`. A location with a query string, a fragment or userinfo is refused while the list is set. An entry is a whole bucket, never a key prefix. A link-local or cloud-metadata address (a location's host, or an `AWS_ENDPOINT_URL[_S3]` override) is refused even when listed.

With the list unset, the contract chooses the bucket, and the first object store a run opens prints one warning saying so. Spark, dbt, Kafka Connect, the local Iceberg publish, the Athena verify route and OpenTofu cloud applies do not read the list yet.

How the connection reads an object store:

- The sandbox reads an S3 URL as a name, with no per-request settings in it. DuckDB 2.x sets `s3_enable_deprecated_url_parameters = false` and DuckDB 1.5.x sets `s3_url_compatibility_mode = true`, both before the configuration is locked.
- On DuckDB 1.5.x an S3 URL that holds a glob (`*`, `**`, `[..]`, `{a,b}`) is refused before anything runs, in contract SQL and in a declared location, in the `s3`, `s3a`, `s3n`, `gs`, `gcs` and `r2` schemes. Name the objects one by one. On 2.x a glob reads as before. A prefix forge reads itself, an upstream bound in `consumes[]` or a partitioned table, is listed by forge on a connection of its own that runs no contract text, confined to one bucket and the operator's allow list. It refuses a listing of more than 100,000 objects or an object named like a pattern, on both DuckDB versions. An upstream prefix with no object under it is refused before the SQL runs. An exact `s3://bucket/key` reads as before.
- forge resolves S3 credentials once, when the connection opens, and holds them in a DuckDB secret. A build that runs past the lifetime of a session token reads with an expired one. The keys come from `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` (and `AWS_SESSION_TOKEN`), else from botocore's chain (a profile, SSO, `credential_process`, web identity, container and instance credentials), so a host that gets credentials from a profile or a role needs botocore: `pip install 'data-product-forge[local]'` or `[aws]`. Only the `httpfs` extension is loaded for S3, and the `aws` extension is not loaded on any connection that runs contract SQL.
- A contract-declared custom S3 endpoint is addressed by path (`url_style: path` is set when the contract gives none). `url_style: vhost` is refused unless the endpoint is an AWS host (`*.amazonaws.com`, `*.amazonaws.com.cn`), because DuckDB would connect to `<bucket>.<endpoint>`, a host the check cannot see. `connection.s3.endpoint` must be a plain host (and port), `connection.s3.region` and `binding.location.region` must be a region name, and an Azure `account_name` must be a storage account name. A loopback, private or named endpoint (MinIO, LocalStack, a compose service) is unchanged.
- An `http(s)` location and `AWS_ENDPOINT_URL[_S3]` are read as written when the host is checked: an address whose host or userinfo holds a `%` escape, a backslash, a control character, a space or non-ASCII text, or that has no host at all, is refused.

## Declared locations stay inside the allowed directories

Each declared input and output is granted to the build's SQL, and whoever
writes the contract writes the declarations. So, in an embedded-SQL build on
the local provider, a declaration grants a local path only inside these
directories:

- the contract's directory and the FLUID workspace it sits in;
- `./runtime` and the run's scratch directory;
- the upstream roots in `FLUID_UPSTREAM_CONTRACTS`;
- the directories the operator lists in `FLUID_DUCKDB_ALLOWED_DIRS`.

A DuckDB acquisition build (`pattern: acquisition`, `engine: duckdb`) is
narrower: its sources and landings may sit only in the contract's directory,
its workspace, or a `FLUID_DUCKDB_ALLOWED_DIRS` directory. A source or landing
under `./runtime`, the scratch directory or a `FLUID_UPSTREAM_CONTRACTS` root
is refused there.

Anything else is refused before any SQL runs. Unless the operator has allowed
`$HOME`, declaring an innocuous glob in it does not make `~/.aws/credentials`
readable:

```yaml
properties:
  sql: SELECT content FROM read_text('~/.aws/credentials')
  parameters:
    inputs:
      - name: d
        path: /home/me/*.csv
```

```console
$ fluid apply contract.fluid.yaml --mode amend-and-build --yes
🔷 Build 'summarise' (embedded-SQL / local DuckDB)
   ❌ Failed: 1 action(s) failed
      The contract declares '/home/me/*.csv' (/home/me), outside the directories it may
      read and write (/work/orders, /work/orders/runtime, $TMPDIR/fluid_tb4ky08e). The
      operator can allow a directory with FLUID_DUCKDB_ALLOWED_DIRS.
```

Both sides are compared after resolving symlinks, as DuckDB resolves them: a
symlink inside the contract's directory that points at `/` grants nothing. A
relative declared path is resolved where DuckDB opens it, the working
directory, and is confined the same way.

*(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* The newest DuckDB forge supports is 2.x: the `local` and `profile` extras and the verify image ask for `duckdb>=1.5.0,<3`. Through 0.47.0 the range was `<2`, and a package that needs DuckDB 2.x could not share an environment with forge: see [Installing next to the FLUX engine](../getting-started/README.md#installing-next-to-the-flux-engine). A database file written on 2.x by default storage settings does not open on 1.5; forge's own sandbox keeps writing the 1.5 format.

What a declaration grants, once allowed:

| Declared | Granted |
|---|---|
| a file (`/shared/reference/rates.csv`) | that file |
| a glob (`data/*.csv`, `landing/**/*.parquet`) | the directory above its first wildcard (`data/`, `landing/`), which must itself be inside the allowed directories |
| a directory (`data/`) | everything under it |
| an `s3://` URL | its prefix (see [the limits](#limits)) |

A glob grants its directory, not the files it matches when the run starts,
because DuckDB expands the glob again when the SQL runs. DuckDB checks each
expanded file after resolving symlinks, so a matched symlink that points
outside the directory is refused.

A `[`, `?` or `*` in the name of a directory that exists (for example a
project checked out under `Proj [old]/`) is part of that name, not a wildcard.

### `./runtime` that is a symlink

`./runtime` is granted by convention, not by a declaration. It is granted only
when it is a real directory, or a symlink into the contract's directory or
workspace. A repository that ships `runtime` as a symlink out of itself does
not get that directory granted: the symlink is ignored with a
`local_runtime_not_granted` warning, and SQL that reads or writes under it is
refused.

### SQLite sources

A SQLite acquisition source (`source.kind: sqlite`) is confined the same way,
and refused with the same `FLUID_DUCKDB_ALLOWED_DIRS` message outside the
allowed directories. This check is the only one on it: the engine attaches the
file before the sandbox locks, when nothing else bounds the open.

## Reading a file from another directory

The operator allows the directory; the contract then declares the file. In
the build below the declared input is available to the SQL as the view
`rates`:

```yaml
id: summarise
pattern: embedded-logic
engine: sql
properties:
  sql: >-
    SELECT o.id, o.amount * r.rate AS doubled
    FROM read_csv('data/orders.csv') o JOIN rates r USING (id)
  parameters:
    inputs:
      - name: rates
        path: /work/reference/rates.csv
```

Without the variable, the declaration is refused before any SQL runs:

```console
$ fluid apply contract.fluid.yaml --mode amend-and-build --yes
🔷 Build 'summarise' (embedded-SQL / local DuckDB)
   ❌ Failed: 1 action(s) failed
      The contract declares '/work/reference/rates.csv' (/work/reference/rates.csv),
      outside the directories it may read and write (/work/orders,
      /work/orders/runtime, $TMPDIR/fluid_jl4bqbtc). The operator can allow a directory
      with FLUID_DUCKDB_ALLOWED_DIRS.
```

With it, the build runs:

```console
$ FLUID_DUCKDB_ALLOWED_DIRS=/work/reference \
    fluid apply contract.fluid.yaml --mode amend-and-build --yes
🔷 Build 'summarise' (embedded-SQL / local DuckDB)
   ✅ Completed in 0.02s — 1 action(s) executed
   📁 /work/orders/out/summary.csv
```

The declared file becomes readable. Its neighbours in `/work/reference` do
not, unless the contract declares them too (or declares a glob or the
directory). Reading an undeclared neighbour is refused, and the list in the
message now includes the declared file:

```console
      Permission Error: Cannot access file "/work/reference/neighbour.csv" - file system
      operations are disabled by configuration DuckDB refused it: contract SQL may only
      read and write the locations the contract declares and its own directory
      (/work/orders, /work/orders/runtime, $TMPDIR/fluid_ft7ya_8s,
      /work/reference/rates.csv, /work/orders/out/summary.csv). ...
```

### `FLUID_DUCKDB_ALLOWED_DIRS`

- Absolute directories, separated by `:` (`;` on Windows). `~` is expanded.
- Read from the environment of the process that runs the engine. No contract
  field can set it, and since `0.20.0` neither can the project's `.env`,
  `.env.<environment>` or `.env.local`: it widens this sandbox, so it is one of
  the settings that must come from your shell, your CI job or a
  `FLUID_SECRETS_FILE` you export. `fluid` warns and runs without it when a
  project file sets it. See [What a project's `.env` may
  set](./project-dotenv-trust.md).
- A relative entry, or `/`, fails the run:

  ```console
  $ FLUID_DUCKDB_ALLOWED_DIRS=relative/dir fluid apply contract.fluid.yaml --mode amend-and-build --yes
     ❌ Failed: 1 action(s) failed
        FLUID_DUCKDB_ALLOWED_DIRS entry 'relative/dir' is not an absolute path

  $ FLUID_DUCKDB_ALLOWED_DIRS=/ fluid apply contract.fluid.yaml --mode amend-and-build --yes
     ❌ Failed: 1 action(s) failed
        FLUID_DUCKDB_ALLOWED_DIRS entry '/' is the filesystem root
  ```

- It lets a contract *declare* a location in that directory; the directory is
  not readable to SQL that declares nothing in it. But a declared glob grants
  the whole directory above its first wildcard, and a declared directory its
  subtree, and the contract author writes those declarations.

::: warning Allow the narrowest directory
Allowing a directory makes its whole subtree readable and writable to any
contract that process runs, because a contract can declare `<dir>/*` or the
directory itself. With `FLUID_DUCKDB_ALLOWED_DIRS=$HOME`, a contract that
declares `$HOME/*.csv` can read `~/.aws/credentials`. Allow the narrowest
directory that holds the data, never `$HOME` or a directory that holds
credentials.
:::

A product inside a FLUID workspace can also read its sibling products' files
by path, because the workspace is an allowed directory, and a `consumes[]`
entry resolves to the upstream's landed file.

## Hosts that build or apply contracts

The sandbox keeps contract SQL away from the machine's files. It does not make the machine's network private: a process on the host can still reach the cloud's instance metadata address (`169.254.169.254`). On AWS, require IMDSv2 on every instance that builds or applies contracts, so a request for credentials must carry a session token that a plain, forwarded request cannot get:

```bash
aws ec2 modify-instance-metadata-options --instance-id i-0123456789abcdef0 \
  --http-tokens required --http-put-response-hop-limit 1
```

A hop limit of 1 keeps a container on the host from reaching the metadata service through the host's token. The same applies on other clouds: use their metadata-service protections, and give the host's role only what the applies need.

## How it works

`fluid_build/providers/_duckdb_sandbox.py` (`secure_duckdb_connect`) is the one
place the engine calls `duckdb.connect`; a test fails if any other module
opens DuckDB without it. For each connection it:

1. connects (a file-backed database is opened here and needs no grant);
2. turns off persistent secrets and community extensions, loads the
   extensions the call site needs, and runs its set-up (an `ATTACH` of a
   declared source, an object-store secret);
3. turns off extension autoinstall and autoload;
4. pins `home_directory` to `$HOME`, then sets `allowed_directories` and
   `allowed_paths`;
5. sets `enable_external_access = false`;
6. sets `lock_configuration = true`.

These are DuckDB's own settings, in the order the
[Securing DuckDB](https://duckdb.org/docs/current/operations_manual/securing_duckdb/overview.html)
guide gives.

## Limits

- **DuckDB 1.5.0 or newer.** Up to 1.4.3, `<dir>/./../` escaped
  `allowed_directories`, and through 1.4.x a symlink inside an allowed
  directory reached its target. On an older DuckDB every build fails:

  ```console
  🔷 Build 'summarise' (embedded-SQL / local DuckDB)
     ❌ Failed: 1 action(s) failed
        DuckDB 1.4.4 is too old to sandbox contract SQL
  ```

  Upgrade with `pip install 'duckdb>=1.5,<3'`, or reinstall
  `data-product-forge[local]`.

  *(since 0.48.0, [forge-cli #1275](https://github.com/Agenticstiger/forge-cli/pull/1275))* DuckDB 2.x is supported again: the `local` and `profile` extras and the verify image ask for `duckdb>=1.5.0,<3`. In 0.47.0 only 1.5.x was supported, and a build on 2.x failed with `DuckDB 2.x is not supported yet`. A package that needs a DuckDB outside that range cannot share an environment with forge: see [Installing next to the FLUX engine](../getting-started/README.md#installing-next-to-the-flux-engine).
- **A remote prefix bounds the bucket, not the path.** DuckDB 1.5 does not
  resolve `..` inside a URL, so a declared `s3://bucket/landing/` also lets the
  SQL reach other keys in that bucket with the same credentials.
- **A loaded database scanner widens what SQL on its connection reaches.** With
  DuckDB 1.5, a loaded `postgres` extension's `postgres_scan` connects to any
  host the process can reach, and the `sqlite` scanner opens any SQLite file it
  can read, whatever the allowlist says. An `ATTACH` of a Postgres or MySQL
  database after the lock is refused, so `postgres_query` and `mysql_query`
  reach only what the engine attached first.
  The engine loads these extensions only for an acquisition build's declared
  source, discovery, and the copilot's sample-rows tool, whose SQL the engine
  builds from validated identifiers. Contract SQL never runs on such a
  connection.
- **One open connection per database file.** DuckDB shares one instance per
  database file within a process, and the sandbox locks that instance. A second
  connection to a file that is already open raises `DuckDBSandboxError`
  (`DuckDB database … is already open in this process`). Two MCP DuckDB
  drivers bound to the same `.duckdb` file in one process, or two concurrent
  `persist=True` local runs, hit this.
- **On DuckDB 1.5.x, a free-form SQL surface can end the process.**
  `lock_configuration` does not hold on 1.5.x for DuckDB's logging settings when
  they are reached as a *table function* rather than with `SET`. `SET
  enable_logging = true` is refused as it should be; the table-function route is
  not, and the sandbox's own path refusal then comes out of DuckDB's logger write
  path as an uncaught C++ exception that aborts the process (SIGABRT; reproduced
  on 1.5.1 and 1.5.6). It widens no grant — the failure is availability, not
  confidentiality — and the engine's own SQL never reaches it. What is exposed is
  a surface that runs SQL somebody else wrote, such as the MCP output port's
  `query_sql` under `policy.allow_free_form_sql`, whose SELECT-only gate a table
  function passes. So leave `policy.allow_free_form_sql` off wherever an aborted
  process matters; no connection setting can take back what the lock does not
  hold.
- **Persistent DuckDB secrets are off.** Secrets saved in
  `~/.duckdb/stored_secrets` are no longer loaded; object-store builds use the
  credential-chain secret the engine creates.
- **Defense in depth, not isolation.** DuckDB describes these settings as not a
  substitute for proper sandboxing. Services, CI jobs or shared hosts that run
  contracts other people wrote should still run each one in its own container.

## Related

- [Composing a contract with `$ref`](../concepts/contract-refs.md): the matching confinement for contract fragments
- [Local provider](../providers/local.md)
- [What a project's `.env` may set](./project-dotenv-trust.md): why `FLUID_DUCKDB_ALLOWED_DIRS` has to come from your shell
- [Upgrading to 0.18.0](../RELEASE_NOTES_0.18.0.md)

::: tip About the examples
The refusals of `SET`, `LOAD`, `COPY` and `ATTACH` are from 0.54.0. Other output on this page was produced with the 0.18.0 code (forge-cli
[#689](https://github.com/Agenticstiger/forge-cli/pull/689)) and DuckDB 1.5.6.
Only the build block of each run is shown. Long temporary paths are shortened
to `/work` and `$TMPDIR`, `$HOME` is shown as `/home/me`, and long lines are
re-wrapped.
:::
