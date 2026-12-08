# FLUID Forge Contract GPT Packet

> **Building a custom GPT or plugin around Fluid Forge?** This section collects the artifacts you need to spin one up: the FLUID 0.7.6 schema knowledge file, validation reference, plan reference, conversation starters, and the upload manifest. **End users running `fluid forge` from the CLI can safely skip this section**: those workflows live under [`fluid forge`](../../cli/forge.md) and the [Forge Copilot guides](../forge-copilot-discovery.md).

---

This folder is a self-contained builder packet for a ChatGPT custom GPT (or other plugin) that drafts and reviews FLUID Forge contracts.

It is designed around these rules:

- Default to FLUID `0.7.6`
- Ask for provider before drafting, and for the region when a residency rule names none
- Output `contract.fluid.yaml` first
- Add `Assumptions`, `Open questions`, and `Validation next steps`
- Treat every response as `Draft` until `fluid validate --strict` and `fluid plan --out plan.json` have been reviewed

## What To Use

Use these files in the GPT builder:

- [`GPT_INSTRUCTIONS.md`](./GPT_INSTRUCTIONS.md): paste into the GPT Instructions field
- [`CONVERSATION_STARTERS.md`](./CONVERSATION_STARTERS.md): paste into Conversation starters
- [`CHATGPT_BUILDER_CHECKLIST.md`](./CHATGPT_BUILDER_CHECKLIST.md): follow this while configuring the GPT
- [`UPLOAD_MANIFEST.md`](./UPLOAD_MANIFEST.md): use this to upload the curated knowledge pack

Upload these as GPT knowledge:

- [`FORGE_GPT_STYLE_GUIDE.md`](./FORGE_GPT_STYLE_GUIDE.md)
- [`FORGE_GPT_REVIEW_CHECKLIST.md`](./FORGE_GPT_REVIEW_CHECKLIST.md)
- [`FORGE_GPT_FEW_SHOTS.md`](./FORGE_GPT_FEW_SHOTS.md)
- Everything in `knowledge/`: [`02_FLUID_VALIDATION_REFERENCE.md`](./knowledge/02_FLUID_VALIDATION_REFERENCE.md), [`03_FLUID_PLAN_REFERENCE.md`](./knowledge/03_FLUID_PLAN_REFERENCE.md), [`04_FORGE_OVERVIEW.md`](./knowledge/04_FORGE_OVERVIEW.md), plus the bundled `01_FLUID_SCHEMA_0.7.6.json` and the three `0.7.6` example contracts

## Keeping The Packet Current

A GPT is only as good as the contracts it was taught from. The three example contracts in `knowledge/` validate against schema 0.7.6 on CLI 0.46.0 (`fluid validate` exits 0), and the GCP example also passes `fluid plan --check-sovereignty`. They keep `example.com` owner addresses, which `fluid validate` reports as warnings, so `--strict` exits 1 until a real address replaces each one. Re-run this check whenever the CLI version this site documents changes:

```bash
for f in docs/advanced/chatgpt-forge-contract-gpt/knowledge/0[567]_*.yaml; do
  fluid validate "$f"
done
```

Then validate the full contracts in `FORGE_GPT_FEW_SHOTS.md` the same way. The few-shot snippets that start at `binding:` or `sovereignty:` are fragments for review practice and are not meant to validate on their own.

The `knowledge/` files named `01_`, `05_`, `06_` and `07_` carry the schema version in their file names. They were `*_0.7.3.*`, then `*_0.7.5.*`, before this site moved its default to schema 0.7.6, and are now `*_0.7.6.*`. If you uploaded the packet earlier, upload these four again under their new names and remove the old ones. Six more files name the default version, so replace them too, and update the GPT's description from `CHATGPT_BUILDER_CHECKLIST.md`: paste `GPT_INSTRUCTIONS.md` and `CONVERSATION_STARTERS.md` into the builder again, and upload `FORGE_GPT_STYLE_GUIDE.md`, `FORGE_GPT_REVIEW_CHECKLIST.md`, `FORGE_GPT_FEW_SHOTS.md` and `knowledge/04_FORGE_OVERVIEW.md` again.

## Source Material

This packet is documented in `forge_docs`, but it was grounded in source-of-truth assets from the sibling `forge-cli` repository:

- `forge-cli/fluid_build/schemas/fluid-schema-0.7.6.json`
- `forge-cli/README.md`
- `forge-cli/examples/01-hello-world/contract.fluid.yaml`
- `forge-cli/examples/05-data-quality-validation/contract.fluid.yaml`
- `forge-cli/examples/customer360/contract.fluid.yaml`
- `forge_docs/docs/cli/validate.md`
- `forge_docs/docs/cli/plan.md`

## Quick Start

1. Open ChatGPT and create a new GPT in configuration view.
2. Paste `GPT_INSTRUCTIONS.md` into Instructions.
3. Add the starters from `CONVERSATION_STARTERS.md`.
4. Upload the files listed in `UPLOAD_MANIFEST.md`.
5. Keep the GPT private or workspace-only.
6. Preview with the smoke tests in `CHATGPT_BUILDER_CHECKLIST.md`.

This packet does not create the GPT automatically in ChatGPT. It gives you the exact builder inputs and upload set so the GPT can be created quickly and consistently.
