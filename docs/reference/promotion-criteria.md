---
title: Promoting a schema version to stable
description: "The checklist a preview contract schema meets before it becomes the stable version: a hold window, labelled follow-ups, a structural diff, a fixture per version, regenerated reference pages and a Command Center check."
---

# Promoting a schema version to stable

A new FLUID schema version starts as a **preview**. A contract opts in by declaring it in `fluidVersion`, the CLI bundles its schema, and the schema can still change from one release to the next. A promotion makes the preview the **stable** version and opens the next version as the new preview. This page is the checklist for that step. It answers two questions: when does a preview stop moving, and what must a maintainer show before promoting it.

The checklist is adapted from the graduation criteria in the [Kubernetes enhancement proposal template](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md) and from the checks the 0.7.6 promotion ran ([forge-cli #768](https://github.com/Agenticstiger/forge-cli/pull/768)). The CLI's source describes a preview in Kubernetes terms: like an alpha feature behind a feature gate, it is served but never the default, and removing it from the gate is the promotion. FLUID has two stages where Kubernetes has [three](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/#feature-stages), so one step carries what the template asks of both beta and GA. Everything functional is finished before the hold window starts, and the window adds nothing.

## What a promotion changes

A promotion takes the version out of `FluidSchemaManager.PREVIEW_VERSIONS`, and the same forge-cli pull request opens the next preview. The rest follows from that.

- The newest bundled version that is not a preview becomes the stable one. `fluid version --format json` reports it as `spec_versions.default`, and lists the previews under `spec_versions.preview`.
- The stable version is the one the CLI falls back to when a contract names none. It is also the one the commands that write contracts declare: the importers, `fluid product-new`, `fluid init --discover` and the `fluid forge --scaffold` templates. A fence test fails on a version typed into such code, so a promotion moves all of them. The template files `fluid init` copies keep the version written in them.
- A contract that declares its `fluidVersion` is unaffected. It validates against the version it names, before and after. [Contracts do not need a new `fluidVersion`](../upgrading.md#contracts-do-not-need-a-new-fluidversion) says this to users.
- The next version opens as the new preview. Up to 0.7.7 it was identical to the new stable at open: only `$id`, `title`, `description`, the `fluidVersion` list of allowed values and that property's own description differ. The promoted schema's own title and description stop calling it a preview, and nothing it validates changes. 0.8.0 is written in the [FLUID repository](https://github.com/open-data-protocol/fluid/tree/main/source) and appears in numbered previews, which are different from 0.7.7 from the start.
- The promotion pull request carries upgrade notes: what the CLI now writes differently.

## The checklist

Copy this block into the promotion pull request and link the evidence on each line.

```markdown
- [ ] Hold window: the preview schema file is unchanged across at least two releases
- [ ] Follow-ups: each open one is closed, or labelled blocking or not blocking, with a reason
- [ ] Structural diff: old stable against the preview shows no narrowed enum, removed property or newly closed object
- [ ] Fixtures: every bundled version has a compatibility fixture, the next preview's included
- [ ] Reference docs: regenerated for the promoting release, and the prose swept for stable and preview wording
- [ ] Command Center: its checks pass against the release candidate
```

| # | Check | Where it runs | Evidence |
| --- | --- | --- | --- |
| 1 | Hold window | forge-cli release tags | Identical digests of the preview schema file |
| 2 | Follow-ups | The promotion pull request | One line per follow-up |
| 3 | Structural diff | The FLUID specification repository | `scripts/check-compat.py` output |
| 4 | Fixtures | forge-cli tests | `tests/test_schema_version_coverage.py` passes |
| 5 | Reference docs | This repository | `gen_contract_reference.py --check` passes, and the prose sweep |
| 6 | Command Center | Command Center | A green run against the release candidate |

### 1. Hold window

The preview adds nothing for at least two consecutive releases. A release that changes the preview schema file restarts the count. The window is two releases because a release that follows another leaves no time to try the preview or to report a bug in it. The Kubernetes template generally waits at least two releases between beta and GA for the same reason.

Show it with the schema file itself: byte-identical in those releases. This clone reads the 0.7.6 file at three release tags, without checking anything out:

```bash
git clone --filter=blob:none --no-checkout https://github.com/Agenticstiger/forge-cli.git
cd forge-cli
for tag in v0.24.0 v0.25.0 v0.26.0; do
  printf '%s  ' "$tag"
  git show "${tag}:fluid_build/schemas/fluid-schema-0.7.6.json" | shasum -a 256
done
```

The first two digests are equal. The third differs, because the release that promoted 0.7.6 rewrote the strings that called it a preview. For the current preview, use its file name and the last releases. A change that only edits description text is recorded in the promotion pull request with its diff, and does not restart the count.

### 2. Follow-ups

Every follow-up that an earlier pull request deferred to this version is either closed or listed in the promotion pull request as **blocking** or **not blocking**, with its reason. Nothing stays implicit.

A follow-up blocks when a contract that is valid under the preview fails, or does the wrong thing, in a command because of something the schema declares. `fluid apply` once read a binding's `platform` as a provider name, so a valid Kafka binding failed with `provider_unknown`. That was fixed before the promotion ([forge-cli #766](https://github.com/Agenticstiger/forge-cli/pull/766)).

A follow-up does not block when:

- the same behaviour exists on the old stable, so the preview did not cause it;
- it concerns a command around the schema, not what the schema declares;
- the change would only describe the schema to tools, with no change in behaviour.

Each not-blocking line gives its reason and its evidence, such as the command it was checked with and the commit it was checked at.

### 3. Structural diff

Compare the old stable with the preview, schema to schema. No document that is valid under the old stable may become invalid under the preview. That rules out a removed enum value, a property removed from a closed object, and an object that is newly closed. The same pass flags a new required member, a tightened bound and a changed type. Additions are fine.

The FLUID specification repository has the gate. `scripts/check-compat.py` walks both schemas and classifies every difference as additive or narrowing. It then runs the old version's conformance corpus against the new schema. Run it in a checkout of [open-data-protocol/fluid](https://github.com/open-data-protocol/fluid), after the release candidate's schemas are vendored there:

```bash
git clone https://github.com/open-data-protocol/fluid.git
cd fluid
python3 scripts/check-compat.py --from 0.7.5 --to 0.7.6
```

The second step needs the `jsonschema` package. Without it the script runs the static pass alone and adds a finding of kind `skipped` to the additive count, so install it first. It prints one block per pair, for example:

```text
0.7.5->0.7.6: compatible
  0 breaking, 0 waived, 5 additive
```

The exit code is 0 when every pair is compatible or waived, 1 when a release breaks the promise or a schema file is missing, and 2 on a usage error. `--format json` lists every finding. A narrowing that the maintainers decide to ship is recorded in `scripts/compat-waivers.txt` with the evidence for it. Read every waiver recorded for the pair again at promotion: a preview may carry one, and a stable version should not. The waivers for 0.7.1 to 0.7.4 record the narrowings that did ship.

### 4. Fixtures

Every bundled schema version has a minimal contract in forge-cli, `tests/fixtures/contracts/compatibility/minimal_` followed by the version without dots, such as `minimal_077.yaml`. A test validates each fixture against its own schema and fails when a bundled version has none:

```bash
pytest tests/test_schema_version_coverage.py
```

The promotion adds the fixture for the version that opens as the next preview. It starts as a copy of the stable's fixture under the new version tag.

### 5. Reference docs

The contract reference pages are generated from the release that carries the promotion. After that release is on PyPI, and installed as `data-product-forge`, in this repository:

1. Bump `docs/.vuepress/cli-version.json` to the release, including `supportedFluidContractVersion`.
2. Run `python scripts/gen_contract_reference.py`. It writes the page for the new stable, and a delta page for a preview of 0.7 (a numbered preview of 0.8.0 has its field list on the FLUID site), and removes the generated pages that are now stale. `--check` is the CI form.
3. Fix every link to a removed page name: the sidebar in `docs/.vuepress/config.ts`, the [contract reference](./README.md) and [Fields that need 0.7.6](./preview-fields.md).
4. Sweep the prose. No gate reads sentences such as "0.7.6 is a preview" or "0.7.5 is the latest stable". Search for both the old stable and the new version number next to those words, and read every hit:

```bash
grep -rn -i -E "0\.7\.[67][^|.]{0,60}(stable|preview|opt-in|default)" docs --include='*.md'
```

### 6. Command Center

Command Center takes its default schema version from the CLI's engine, so a promotion changes what it serves and what its generated schema models read. Before the release, the maintainers run Command Center's own checks against the release candidate: its example contracts validate, and its generated models are current. The promotion pull request links the green run.

## The 0.7.6 promotion as an example

| Check | What the 0.7.6 promotion showed |
| --- | --- |
| Hold window | The 0.7.6 schema file last changed in 0.24.0 and shipped unchanged in 0.25.0. The promotion shipped in 0.26.0: one quiet release, where the checklist now asks for two. |
| Follow-ups | Eight were listed. Two were closed, and six were recorded as not blocking, each with its reason. |
| Structural diff | 0.7.5 to 0.7.6 narrowed no enum, removed no property and closed no object. The specification repository's gate reports no breaking and no waived finding for the pair. |
| Fixtures | `minimal_077.yaml` came with the promotion, for the version that opened as the next preview. |
| Reference docs | The 0.26.0 pin bump regenerated the pair of pages: the 0.7.6 reference and the 0.7.7 preview delta. |

[Changes in 0.25.0 and 0.26.0](../upgrading.md#changes-in-0-25-0-and-0-26-0) lists what the promotion changed for users.

## Related

- [Contract reference](./README.md): stable and preview, and how the pages are generated.
- [Fields that need 0.7.6](./preview-fields.md): the fields the 0.7.6 preview added, by CLI release.
- [Contracts do not need a new `fluidVersion`](../upgrading.md#contracts-do-not-need-a-new-fluidversion): what an upgrade changes for a contract.
- [FLUID specification](https://open-data-protocol.github.io/fluid/): the vendor-neutral spec, with its own compatibility gate.
