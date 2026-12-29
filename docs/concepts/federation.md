---
title: Consuming products from another mesh
description: Pin an upstream contract that lives in another team's repository or catalog, and what fluid apply does when it changes.
---

# Consuming products from another mesh

A `consumes[]` entry names an upstream data product. When that product lives
in the same workspace, the CLI can read its contract directly. When it lives
in another team's mesh (another git repository, another catalog), the
contract records **which** mesh it comes from and a **digest** of the upstream
contract as it was when you built against it. `fluid apply` then gets the
upstream's digest, from the source or from its cache, and warns when it no longer
matches.

::: warning Needs schema 0.7.6
`upstreamWorkspace` and `upstreamDigest` need schema **0.7.6** or later. Set
`fluidVersion: "0.7.6"` to use them. Under 0.7.5, `fluid validate` rejects both
keys.
:::

## Example

Two repositories. The billing team owns `bronze.crm_orders`:

```text
billing-mesh/                      # git repository, reachable by the consumer
└── bronze.crm_orders/
    └── contract.fluid.yaml
```

The analytics team consumes it:

```text
analytics/
├── contract.fluid.yaml
├── data/orders.csv
└── federation/
    └── upstreams.yaml
```

**1. Get the upstream's digest.** Run
[`fluid contract digest`](../cli/contract.md) on the upstream contract, as it is
committed in the upstream repository:

```console
$ fluid contract digest bronze.crm_orders/contract.fluid.yaml
sha256:92280394b3cdf5de3a4bf2725bd079f3fa8210ac15929cfb6ddff0d74e306ba1
```

**2. Declare where the upstream lives.** `federation/upstreams.yaml` lists the
other meshes this workspace reads from:

```yaml
# analytics/federation/upstreams.yaml
workspaces:
  - id: billing
    kind: git_registry
    endpoint: https://github.com/<your-org>/billing-mesh
    auth:
      mode: github_token
      secret_ref: GITHUB_TOKEN     # name of the environment variable holding the token
```

Before you put a real token in CI, read
[Handling the token](#handling-the-token): a variable other than `GITHUB_TOKEN`
or `GH_TOKEN`, or a host other than GitHub, needs an allowlist entry.

**3. Pin it in the consuming contract:**

```yaml
# analytics/contract.fluid.yaml
fluidVersion: "0.7.6"
kind: DataProduct
id: silver.revenue_daily
name: Revenue
domain: analytics
metadata:
  layer: Silver
  owner:
    team: analytics
    email: analytics@example.com
consumes:
  - productId: bronze.crm_orders
    exposeId: orders
    upstreamWorkspace: billing
    upstreamDigest: sha256:92280394b3cdf5de3a4bf2725bd079f3fa8210ac15929cfb6ddff0d74e306ba1
builds:
  - id: revenue
    pattern: embedded-logic
    engine: sql
    properties:
      sql: SELECT SUM(amount) AS revenue FROM read_csv('data/orders.csv')
exposes:
  - exposeId: revenue
    kind: table
    binding:
      platform: local
      format: csv
      location:
        path: out/revenue.csv
    contract:
      schema:
        - { name: revenue, type: DECIMAL }
```

```console
$ fluid validate contract.fluid.yaml
✅ Valid FLUID contract (schema v0.7.6)
```

**4. Apply from the `analytics/` directory.** On the `local` provider the build needs DuckDB: install `data-product-forge[local]` ([DuckDB sandbox](../advanced/duckdb-sandbox.md)). While the upstream is unchanged,
the check passes silently. After the billing team commits a change to
`bronze.crm_orders`, an apply that fetches still runs, and says why it could not
confirm the pin. An apply that finds a cached digest does not fetch, so with a
digest cached before the change it passes silently (see
[The digest cache](#the-digest-cache)):

```console
$ fluid apply contract.fluid.yaml --yes
...
apply_consumes_drift: 1 federated consumes[] entry could not be confirmed in sync (1 drift). Applying anyway. Details: {"counts_by_kind": {"drift": 1}, "drift_count": 1, ... "violation_kind": "drift"}]}
  consumes[0] billing/bronze.crm_orders [drift]: Federated upstream digest drift: pinned 'sha256:92280394b3cdf5de3a4bf2725bd079f3fa8210ac15929cfb6ddff0d74e306ba1', live 'sha256:a374f71e902a79914d4e9a2c02f0d43783e09fb224fa463cdb1f493849fde5bc'. Re-run ``fluid forge`` to refresh the pin or investigate why the upstream changed.
...
✅ Data product deployed successfully
```

To accept the new upstream, review its change, run `fluid contract digest` on
the new version and replace `upstreamDigest`. (The message's advice to re-run
`fluid forge` predates `fluid contract digest`, which is the command that
produces the value.)

The outputs above were captured with the upstream served from a local
`git daemon` (`endpoint: git://127.0.0.1:19418/billing-mesh`, `auth.mode:
none`) rather than GitHub.

## The pin

| Key | Value |
|---|---|
| `upstreamWorkspace` | The `id` of a workspace in `federation/upstreams.yaml` |
| `upstreamDigest` | `sha256:` followed by 64 lowercase hex characters |

Setting `upstreamWorkspace` requires `upstreamDigest`; a contract that names a
workspace without a digest fails validation, and `fluid apply` refuses it the
same way:

```console
$ fluid validate contract.fluid.yaml
❌ Invalid FLUID contract (1 error(s)) (schema v0.7.6)
...
 1. consumes[0]: 'upstreamDigest' is a dependency of 'upstreamWorkspace'
```

A `consumes[]` entry without `upstreamWorkspace` is a local upstream and is not
part of this check.

### What the digest covers

`fluid contract digest` and the apply-time check hash the **parsed** contract,
not its bytes: key order, indentation, quoting, comments and line endings do
not change the digest, and any change to a value does.

Both hash the contract with its `$ref` fragments resolved *(since 0.41.0)*, so
a change inside a fragment changes the digest, and a contract and its split
twin have the same one. A `$ref` that cannot be resolved gives no digest:
`fluid contract digest` fails, and the check reports the upstream as
`unreachable`. For a `git_registry` upstream, a `$ref` reaches files inside the
clone only. Releases before 0.41.0 hashed the root file alone, so re-pin an
upstream that uses `$ref` if its pin is older.

The digest covers the whole contract, so an upstream change that does not
affect you (a new description, a new expose) also shows up as drift.

## `federation/upstreams.yaml`

`fluid apply` reads `federation/upstreams.yaml` from the project directory. For a
YAML contract that is the working directory when the contract is in it or below it
and the directory is writable,
and otherwise the contract's own directory *(since 0.48.0)*. For a `plan.json`, a
bundle or a release folder it is the working directory. A missing file is an empty
list of workspaces.

| Key | Required | Values |
|---|---|---|
| `id` | yes | 1 to 64 of `A-Z a-z 0-9 _ . -`. Used in file and folder names, so other characters are refused. An `id` made only of dots is refused *(since 0.54.0, [forge-cli #1473](https://github.com/Agenticstiger/forge-cli/pull/1473))* |
| `kind` | yes | `git_registry`, `catalog` or `http_registry` |
| `endpoint` | yes | A URL with an explicit scheme. `git_registry` fetches `https`, `http`, `ssh`, `git` and `git+ssh`; `http_registry` and `catalog` fetch `https` and `http`. `git+https` loads but cannot be fetched. A value starting with `-` is refused. So is one that [holds a password](#a-password-in-the-endpoint) *(since 0.54.0, [forge-cli #1468](https://github.com/Agenticstiger/forge-cli/pull/1468))* |
| `auth.mode` | no | `none` (default), or a mode that the row's `kind` sends a credential for (see [How each kind finds the digest](#how-each-kind-finds-the-digest)). Any other value sends no credential |
| `auth.secret_ref` | no | The **name** of an environment variable that holds the secret, read at fetch time. Which variable may go to which host is [the operator's choice](#handling-the-token) |

A row with a bad `id` or `endpoint` is skipped with a
`federation_workspace_rejected` warning; the other rows still load.

### A password in the endpoint

*(since 0.54.0, [forge-cli #1468](https://github.com/Agenticstiger/forge-cli/pull/1468))* A row
whose `endpoint` has a `user:password@` part is refused. The file is committed,
so a password in it is in the repository's history. The message never quotes
the endpoint:

```console
$ fluid apply contract.fluid.yaml --yes
...
federation_workspace_rejected: id=billing error=federation workspace 'billing': endpoint holds a password. Remove the whole 'user:password@' part; an ssh:// endpoint keeps its 'user@'. For an https:// endpoint, auth.secret_ref names the environment variable that holds the credential, and auth.mode says how it is sent. A git endpoint can also use an ssh:// deploy key or a git credential helper.
```

The apply goes on, and the pins on that workspace are not checked. To move the
password out of the file:

1. Take the whole `user:password@` part out of an `https://` endpoint. An
   `ssh://` endpoint keeps its user name (`ssh://git@host/...`).
2. Change the password.
3. Put the new credential in an environment variable, name the variable in
   `auth.secret_ref`, and set `auth.mode`.
   [How each kind finds the digest](#how-each-kind-finds-the-digest) says what
   the variable holds for each `kind`.
4. Allow the variable for the endpoint's host
   ([Handling the token](#handling-the-token)).
5. Delete the workspace's cached clone,
   `~/.cache/fluid/federation-git/<workspace id>`: its `.git/config` can hold
   the old password. Delete its [digest cache](#the-digest-cache) too, so that
   the next apply fetches again.

Forge-cli 0.53.0 and earlier load such a row. Do not count on the refusal to find
every password: in `https://reader:2024/rest@host`, the part before the `/` reads
as a port number, and the row loads.

Up to 0.55.0 a user name alone was allowed. Since 0.56.0 it is refused, as below.

*(since 0.56.0)* A user name in an endpoint is refused too: `https://name@host/...` in `federation/upstreams.yaml`. An `ssh://` endpoint keeps its `git@`. An endpoint that names no host, or holds a tab or a line break, is refused as well. `fluid apply` refuses the workspace's entry until the endpoint is corrected; it warns that the pinned digest was not checked, and applies anyway.

- If the name is a plain one, delete `name@`. Azure DevOps and Bitbucket put it into the address they offer for cloning. If git needs it, run `git config --global credential.https://<host>.username <name>`.
- If the name is a token, make it invalid. Name the variable that holds a new one in `auth.secret_ref`, and set `auth.mode` (`github_token` or `http_token` for git, `bearer` or `basic` for a catalog or an HTTP registry): without a mode nothing is sent. The endpoint has to be `https://`. For any host but GitHub's, add `NAME@host` to `FLUID_FEDERATION_SECRET_REF_ALLOWLIST`.
- A cached clone keeps the old address in `.git/config` until the next fetch from the corrected endpoint. If you removed the workspace, delete `~/.cache/fluid/federation-git/<workspace id>`.

### How each kind finds the digest

| `kind` | Request | Authentication |
|---|---|---|
| `git_registry` | Clones `endpoint` (depth 1) into `~/.cache/fluid/federation-git/<id>`, or fetches and resets an existing clone (to the branch that is the upstream's default now *(since 0.54.0, [forge-cli #1488](https://github.com/Agenticstiger/forge-cli/pull/1488))*), then reads the first of `<productId>/contract.fluid.yaml`, `<productId with dots as slashes>/contract.fluid.yaml`, `<productId>.fluid.yaml` and digests it | `github_token`, `http_token` or `basic`: the variable holds the token itself, sent as an HTTP Basic login with the user name `x-access-token`. For a server that expects another user name, use an `ssh://` deploy key or a git credential helper |
| `http_registry` | `GET <endpoint>/<productId>/<version>/digest`, expecting the digest as plain text | `basic`: `Authorization: Basic <secret>`, where the variable holds the base64 form of `user:password`; `oidc`, `bearer`, `http_token`, `token`: `Authorization: Bearer <secret>` |
| `catalog` | `GET <endpoint>/products/<productId>/versions/<version>`, expecting JSON `{"digest": "sha256:..."}` | `oidc`, `bearer`, `http_token`, `token`, `catalog_token`: `Authorization: Bearer <secret>`. `basic`: as for `http_registry` *(since 0.54.0, [forge-cli #1468](https://github.com/Agenticstiger/forge-cli/pull/1468))* |

For a `catalog`, forge-cli 0.53.0 and earlier send no login with `basic`. Make
the value for `basic` with:

```bash
printf '%s' 'reader:<password>' | base64 | tr -d '\n'
```

As of 0.18.1:

- `<version>` is always `1`: the check reads a `version` key that `consumes[]`
  entries do not have.
- `git_registry` shells out to the `git` binary for every fetch, so `git` must
  be on the `PATH` of the machine that runs `fluid apply`.
- A manifest row may carry `product_path_template`; it is accepted but not
  used. The git backend tries the three paths above.

*(since 0.54.0, [forge-cli #1473](https://github.com/Agenticstiger/forge-cli/pull/1473))* A cached
clone is used only from the folder named after the workspace's `id`, directly
inside `~/.cache/fluid/federation-git/`. When a link stands in its place, nothing
is fetched, and the upstream reads as `unreachable` unless the
[digest cache](#the-digest-cache) has its digest. Remove the link, and the next
fetch clones into a folder there. The cache folder itself may be a link. On
Windows, do not end an `id` in a dot: the system drops that dot from a folder
name.

Each git operation is bounded by `FLUID_FEDERATION_TIMEOUT_SECONDS` (default
30; a non-numeric, zero, negative or infinite value falls back to 30). Each
HTTP connect, read and write times out after 15 seconds, with no limit on the
whole fetch, and HTTP fetches do not follow redirects to a private address. An endpoint whose host resolves to a private, loopback, link-local or
cloud-metadata address is refused for `http_registry` and `catalog` unless the
host is listed in `FLUID_FEDERATION_HOST_ALLOWLIST` (comma-separated host
suffixes). See [Network safety](../advanced/network-safety.md).

*(since 0.56.0)* For a catalog or an HTTP registry whose host is not in `FLUID_FEDERATION_HOST_ALLOWLIST`, the digest is fetched from the address that was checked. Three cases can behave differently: of a name with several addresses only the first is tried, an IPv4 one if there is any; behind `HTTP_PROXY`, the proxy is asked for the address of an `http://` endpoint, with the name in the `Host` header (use `https://` if the proxy filters by name); and a cookie that a registry sets on a redirect is not sent to the next address. If one of these stops you, list the host in the allowlist. Its address is then not checked, so list only a host you trust.

### Handling the token

`federation/upstreams.yaml` names a variable and a host, and the job that runs
`fluid apply` decides whether the one may be sent to the other *(since 0.20.0)*:

| `secret_ref` | Sent to |
|---|---|
| `GITHUB_TOKEN`, `GH_TOKEN` | `github.com`, `api.github.com` and `raw.githubusercontent.com`, with nothing to set |
| Any variable listed as `NAME@host` in `FLUID_FEDERATION_SECRET_REF_ALLOWLIST` | That host, on any port. `GITHUB_TOKEN` and `GH_TOKEN` keep the three GitHub hosts as well |
| Any variable listed as `NAME` | Any host an `endpoint` names |
| Anything else | Nowhere: a fetch that would send it is refused |

```bash
export FLUID_FEDERATION_SECRET_REF_ALLOWLIST=CATALOG_LOGIN@catalog.example.com
```

The list is comma-separated. Write the host in full and without a port. Set it
in the shell or the CI job: while a `.env` or `.env.*` file in the project gives
it a value, the variable is ignored. A refused fetch sends nothing, and the
finding says what to add:

```console
  consumes[0] billing/bronze.crm_orders [unreachable]: federation workspace 'billing': auth.secret_ref 'CATALOG_LOGIN' may not be sent to host 'catalog.example.com'. GITHUB_TOKEN and GH_TOKEN are sent only to api.github.com, github.com, raw.githubusercontent.com; any other variable or host must be listed in FLUID_FEDERATION_SECRET_REF_ALLOWLIST (recommended form: CATALOG_LOGIN@catalog.example.com). The credential was not sent. The pinned digest was NOT checked.
```

::: warning How the token travels
- **Only over `https://`.** An `http://` or `git://` endpoint whose `auth` would
  send a credential is refused in the same way. An `ssh://` endpoint uses your
  SSH keys and is never sent the token.
- **Git.** forge-cli hands the token to `git` in that process's environment. It
  is not in the clone URL, on the command line or in the cached clone's
  `.git/config`. This needs git 2.31 or later. With a token, git follows no
  redirect: a renamed repository reads as `unreachable` until `endpoint` names
  its current URL.
- **HTTP and catalog.** The secret goes out in an `Authorization` header. A
  redirect to another host, port or scheme drops the header, and a redirect from
  `https://` to `http://` is refused.
- **Clones from before 0.20.0.** Those releases wrote the token into the clone
  URL, and git kept it in `.git/config` under
  `~/.cache/fluid/federation-git/<workspace id>/`. The next fetch
  that reaches git removes it. An apply that reads the digest cache, or that
  refuses the credential, leaves it there, so delete the folder to be sure.

Prefer `NAME@host` to a bare `NAME`, which lets any change to the file send that
variable to any host. Review every `endpoint` and `secret_ref` change like a
change to a credential, and give the token read-only access to the one
repository it must clone. For a git upstream you can do without a token in
forge-cli: use an SSH deploy key
(`endpoint: ssh://git@github.com/<your-org>/billing-mesh.git`) or a git
credential helper, with `auth.mode: none`.
:::

## What `fluid apply` does

The check runs during `fluid apply`, after the contract is validated and
before the apply changes anything. `fluid plan` and `fluid validate` do not
fetch upstream digests.

The check runs on the native engine, which the `local` provider uses, and
*(since 0.41.0)* on the OpenTofu engine that `aws`, `gcp` and `snowflake` use,
and in the build modes such as `--mode amend-and-build`. Three kinds of apply do
not run it:

- `--mode reconcile` and `--mode maintain`, which deploy nothing;
- a dry run of a sealed release directory;
- a contract with nothing in it but
  [managed Flink](../advanced/managed-flink-iceberg.md) builds and the exposes
  they write.

Each federated `consumes[]` entry ends in one of these:

| `violation_kind` | Meaning |
|---|---|
| (none) | The upstream digest matches the pin |
| `drift` | The upstream digest differs from the pin |
| `unreachable` | The fetch failed (network, authentication, missing file, failed clone), or the credential may not be sent to that endpoint. The pin was **not** checked |
| `unknown-workspace` | `upstreamWorkspace` is not an `id` in `federation/upstreams.yaml`, or its row there was refused. For a refused row with a valid `id`, the line gives the reason *(since 0.54.0, [forge-cli #1468](https://github.com/Agenticstiger/forge-cli/pull/1468))* |
| `not-wired` | The workspace's `kind` is not one of the three above |
| `unpinned` | `upstreamDigest` is missing. Schema validation refuses this first, so a valid contract does not reach it |

**The check warns; it does not stop the apply.** Every finding is logged at
`WARNING` as one `apply_consumes_drift` line with a JSON payload
(`kind: upstream-mismatch`, `violations[]`, `counts_by_kind`), followed by one
line per entry, and the apply continues with its normal exit code. A gate that
another team's registry outage could fail would end up permanently bypassed,
which is why it reports instead of blocking. In CI, match `apply_consumes_drift`
in the apply log to fail a pipeline on drift.

An unreachable upstream does not hide drift in another one: the entries are
checked one by one and each reports its own result.

If the check itself fails, `fluid apply` logs `federation_gate_error` and the
pins were not verified for that apply. In CI, match both `federation_gate_error`
and `apply_consumes_drift`.

```console
$ fluid apply contract.fluid.yaml --yes        # upstreamWorkspace: payments, not in the manifest
...
  consumes[0] payments/bronze.crm_orders [unknown-workspace]: Federated workspace 'payments' not declared in federation/upstreams.yaml. Add it to the manifest before referencing in consumes[].

$ fluid apply contract.fluid.yaml --yes        # registry down
...
federation_git_clone_failed: workspace=billing err=CalledProcessError — git clone failed (authentication or remote error); refusing to echo the command line
federation_fetch_failed: workspace=billing product=bronze.crm_orders err=FederationFetchError
  consumes[0] billing/bronze.crm_orders [unreachable]: Could not reach federated upstream 'billing' to verify the pin (FederationFetchError). The pinned digest was NOT checked -- this is not a statement that the upstream is unchanged.
```

`--no-verify-federation` skips the check and logs that it did:

```console
$ fluid apply contract.fluid.yaml --yes --no-verify-federation
...
--no-verify-federation: federation digest gate was SKIPPED. Federated consumes[] entries with drifted upstreams will apply against stale data. Make sure this is recorded in the change log.
```

### The digest cache

Each fetched digest is stored in
`.fluid/federation/<workspace id>.digest-cache.json` under the project
directory:

```json
{
  "__digest_of": "composed-contract",
  "__updated_at": "2026-10-05T00:18:07Z",
  "bronze.crm_orders@1": "sha256:92280394b3cdf5de3a4bf2725bd079f3fa8210ac15929cfb6ddff0d74e306ba1"
}
```

As of 0.18.1 a cached entry has no expiry, and a later apply uses it **instead
of fetching**. Once a digest is cached, a change the upstream makes afterwards
is not seen by applies that use that cache file until the cache file is deleted. In the
example above, the apply right after the upstream's change passed silently
because the first apply had cached the old digest; the drift warning appeared
only after:

```bash
rm .fluid/federation/billing.digest-cache.json
```

On a CI runner that starts from a clean checkout each time, the cache does not
survive between builds and every apply fetches.

*(since 0.54.0, [forge-cli #1488](https://github.com/Agenticstiger/forge-cli/pull/1488))* A refresh of an existing clone reads the branch that is the upstream's default now. Earlier releases read the branch that was the default when the clone was made. If an upstream changed its default branch, delete its digest cache file once: a cached digest can be the one of the old branch.

### Upgrading pins made before 0.15.0

0.15.0 changed how a `git_registry` digest is computed (from the raw file to
the parsed contract), so a pin taken on 0.14.x reads as `drift`. Re-pin with
`fluid contract digest` and delete the cache files, which still hold the old
value. `catalog` and `http_registry` read the digest from the remote and are
not affected.

## Related

- [Consume one contract from another](../recipes/consumes-contract-to-contract.md):
  `consumes[]` within one workspace.
- [`fluid apply`](../cli/apply.md#safety-gates): the other apply gates and their
  waivers.
- [`fluid contract`](../cli/contract.md): the `contract` subcommands.
- [Network safety](../advanced/network-safety.md): the host allowlists.
