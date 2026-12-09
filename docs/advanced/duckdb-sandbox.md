---
title: DuckDB sandbox for contract SQL
description: What SQL inside a contract can read and write on the local DuckDB engine, how to grant more, and the limits of the sandbox.
---

# DuckDB sandbox for contract SQL

From CLI 0.18.0, every DuckDB connection the engine opens runs inside
DuckDB's own sandbox. SQL in a contract can read and write the contract's
directory and the locations the contract declares. It cannot read the rest of
the host, fetch a URL other than a declared `s3://` location, attach another
database, install an extension, or change those settings.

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
  action with `Cannot change configuration option "memory_limit" - the
  configuration has been locked`. Remove them from the SQL.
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

The same message (`DuckDB refused it: …`) follows each of these:

| SQL in the contract | DuckDB's error |
|---|---|
| `read_csv('/etc/passwd')`, `read_text(...)`, `read_blob(...)`, `read_parquet(...)`, `read_json(...)`, `glob('/etc/*')` on a path outside the list | `Permission Error: Cannot access file …` |
| `read_csv('../shared/x.csv')`, `<dir>/./../`, a symlink that points outside | `Permission Error: Cannot access file …` |
| `read_csv('https://example.com/x.csv')`, or any `http(s)://`, `gs://` or Azure URL, declared or not (only declared `s3://` locations are readable) | When the build declares no `s3://` location: `File https://example.com/x.csv requires the extension httpfs to be loaded`. When it declares one (so `httpfs` is loaded): `Permission Error: Cannot access file "https://example.com/x.csv" - file system operations are disabled by configuration`, because the URL is outside `allowed_directories` |
| `INSTALL httpfs` | `Permission Error: Cannot access directory "~/.duckdb/extensions/…"` |
| `LOAD httpfs`, or `LOAD` of any extension that is not built in (a built-in one such as `json` still loads) | `Permission Error: Loading external extensions is disabled through configuration` |
| `SET enable_external_access = true`, or any other `SET` or `PRAGMA` that changes a setting (`SET memory_limit='1GB'`, `PRAGMA threads=2`, `SET TimeZone='UTC'`) | `Invalid Input Error: Cannot change configuration option "memory_limit" - the configuration has been locked` |
| `read_xlsx(...)`, `sqlite_scan(...)`, `ST_Read(...)`, `delta_scan(...)`, `iceberg_scan(...)` | `Catalog Error: Table Function with name "read_xlsx" is not in the catalog` |

`ATTACH` of another database file and `COPY … TO` / `COPY … FROM` a location
outside the list are refused the same way. `~/…` is refused unless the
matching file under `$HOME` is itself in the list.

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
| `fluid validate` quality rules, `fluid verify`, `fluid diff` | the one file being checked |
| A reference rule of `fluid test` and `fluid contract-validation` | *(since 0.46.0, [forge-cli #1240](https://github.com/Agenticstiger/forge-cli/pull/1240))* the one file of the referenced product, inside the contract's directory, its workspace, the roots in `FLUID_UPSTREAM_CONTRACTS` and the `FLUID_DUCKDB_ALLOWED_DIRS` directories: see [Reference rules on the local provider](../cli/test.md#reference-rules-on-the-local-provider) |
| Legacy local-provider module `fluid_build.contract_tests` (no `fluid` command uses it) | each declared input file and each output file, each under the working directory or a `FLUID_DUCKDB_ALLOWED_DIRS` directory |
| Discovery (`fluid forge data-model from-source`, `discover`) | the one file or URL being introspected; a JDBC source is attached first |
| MCP output port (DuckDB driver) | the bound file |

## Links inside an allowed folder

<!-- DRAFT(wave1209): lane G facts from the orchestrator, 2026-12-10; verify against the merged code -->
*(on forge-cli `main`, not yet in a release, [forge-cli #PR2](https://github.com/Agenticstiger/forge-cli/pull/PR2))* DuckDB 1.5.x and 2.x are both supported: the `local` and `profile` extras take `duckdb>=1.5.0,<3`.

Before every sandboxed connection, forge checks the links in each allowed folder, without following them or reading file contents. A link must lead inside the allowed folders, at least as deep as the link's own folder. The run is refused, with a named event and the fix, for:
- a link that leads outside the allowed folders, or to a folder above;
- a dangling link;
- a folder forge cannot list;
- a Windows junction that leads outside.

A link that stays inside works. A link another process creates after the check is not covered: create none in an allowed folder while a run goes on.

`FLUID_DUCKDB_LINK_WALK_MAX_ENTRIES` bounds the check (default 250,000 entries). Folders such as `node_modules` and `.venv` count toward it, so keep them out of an allowed folder.

## Statements contract SQL may run

*(on forge-cli `main`, not yet in a release, [forge-cli #PR2](https://github.com/Agenticstiger/forge-cli/pull/PR2))* Contract SQL may use `SELECT`, `CREATE`, `INSERT`, `UPDATE`, `DELETE` and `DROP`. `COPY` in either direction, `ATTACH` and `EXPORT` are refused. To read a file, use `read_csv` in a `SELECT`. For another output, declare an expose.

A declared path with a `..` after a link is refused. Declare the place the link leads to instead.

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

*(on forge-cli `main`, not yet in a release, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* A declared path is checked with `..` collapsed in its text and as the file system resolves it. A path with `..` after a wildcard is refused from the declared text alone, because what the wildcard matches decides where the `..` leads. A text that cannot be read as a path (an unknown `~user`, a NUL character, a name too long for the file system) is refused with the same sandbox error. The other commands that read or write a declared location check it the same way: [`fluid verify`](../cli/verify.md) and the source and destination of the local `copy` action. A reference rule or a `consumes[]` input that names a directory outside the allowed directories is refused with one message, whether or not the path exists, and the message names the path as the contract declares it, not the path it resolves to.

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

  Upgrade with `pip install 'duckdb>=1.5,<2'`, or reinstall
  `data-product-forge[local]`.

  *(on forge-cli `main`, not yet in a release, [forge-cli #1254](https://github.com/Agenticstiger/forge-cli/pull/1254))* The newest DuckDB forge supports is 1.5.x: the `local` and `profile` extras and the verify image ask for `duckdb>=1.5.0,<2`. DuckDB 2.x is not supported yet. With it installed, a build fails with `DuckDB 2.x is not supported yet: install duckdb>=1.5,<2`, and `pip install 'duckdb>=1.5,<2'` moves the install back. A package that needs DuckDB 2.x cannot share an environment with forge: see [Installing next to the FLUX engine](../getting-started/README.md#installing-next-to-the-flux-engine).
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
Output on this page was produced with the 0.18.0 code (forge-cli
[#689](https://github.com/Agenticstiger/forge-cli/pull/689)) and DuckDB 1.5.6.
Only the build block of each run is shown. Long temporary paths are shortened
to `/work` and `$TMPDIR`, `$HOME` is shown as `/home/me`, and long lines are
re-wrapped.
:::
