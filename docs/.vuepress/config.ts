import { defineUserConfig } from 'vuepress'
import { classicTheme } from '@vuepress/theme-classic'
import { viteBundler } from '@vuepress/bundler-vite'
import { slimsearchPlugin } from '@vuepress/plugin-slimsearch'
import { markdownChartPlugin } from '@vuepress/plugin-markdown-chart'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const __dirname = dirname(fileURLToPath(import.meta.url))

// Deployment origin and base, kept as separate values on purpose.
//
// `hostname` must be the BARE ORIGIN, with no base path in it. Both
// @vuepress/plugin-seo and @vuepress/plugin-sitemap build absolute URLs as
// `hostname + base + path` (seo's getUrl; sitemap's robots.txt line is
// `Sitemap: ${hostname}${base}${sitemapFilename}`), so a hostname that already
// carries `/forge_docs/` doubles the base. That is what produced the 404ing
// `.../forge_docs/forge_docs/sitemap.xml` in robots.txt.
//
// The sitemap's <loc> entries were correct even with the doubled hostname,
// because the `sitemap` package resolves the root-relative `/forge_docs/x.html`
// against the origin and discards the hostname's own path. They stay correct
// with the bare origin, which is the same resolution with nothing to discard.
const HOSTNAME = 'https://agenticstiger.github.io'
const BASE = '/forge_docs/'

// Origin + base with no trailing slash. plugin-seo builds each canonical as
// `removeEndingSlash(canonical) + page.path`, and page.path excludes the base.
const CANONICAL_ROOT = `${HOSTNAME}${BASE.replace(/\/$/, '')}`

export default defineUserConfig({
  lang: 'en-US',
  title: 'Fluid Forge',
  description: 'Declarative data products for local and multi-cloud delivery with a contract-first CLI.',

  base: BASE,

  // Loads client.ts so <CliCast> is registered globally for markdown pages
  // and the branded NotFound layout overrides the theme's default 404.
  clientConfigFile: resolve(__dirname, './client.ts'),

  // Monaco's CSS ships to every page. That is a RECORDED DECISION to leave it
  // alone, not an oversight.
  //
  // Measured on a fresh build, 2026-10-27, monaco-editor 0.57.0: the site
  // emits exactly ONE stylesheet, assets/style-<hash>.css, 275,966 bytes,
  // linked render-blocking from all 237 pages. Monaco is 186,201 of those
  // bytes (67.5%), about 27 KB of the file's 43 KB gzipped. The editor is used
  // on ONE page: `<Playground>` appears only in docs/playground/README.md.
  //
  // Monaco's JAVASCRIPT is split correctly, and that contrast is the whole
  // point. Playground.vue reaches it through `await import('monaco-editor')`,
  // so editor.api, vs and the four language workers land in async-only chunks
  // totalling 13.1 MB that NO prerendered page references or prefetches (the
  // shouldPrefetch filter below skips them by name). A visitor who never opens
  // /playground/ fetches none of it. Only the CSS leaks.
  //
  // Cause: @vuepress/bundler-vite 2.0.0-rc.31 hard-sets `cssCodeSplit: false`
  // inside its `build` block at
  // node_modules/@vuepress/bundler-vite/dist/index.js:108. That is not a Vite
  // default and not exposed as a bundler option. With CSS splitting off Vite
  // has nowhere else to put style reachable only through an async-only chunk,
  // so Monaco's sheet is concatenated into the single entry stylesheet even
  // though its JS never is.
  //
  // Two fixes were considered and both declined:
  //
  // 1. Override it — viteBundler({ viteOptions: { build: { cssCodeSplit: true } } }).
  //    This does work mechanically: the bundler's own `vuepress:user-config`
  //    plugin is `enforce: 'post'`, so viteOptions win over line 108. Declined
  //    because it fights a deliberate framework choice about style ordering
  //    under static rendering. With one sheet, the prerendered HTML carries the
  //    <link> and cascade order is fixed at build time. Split per chunk, an
  //    async chunk's CSS is injected by the chunk loader after hydration and is
  //    referenced from no prerendered HTML, so theme-vs-editor precedence
  //    becomes load-order dependent and /playground/ shows an unstyled editor
  //    until its chunk lands.
  //
  // 2. Load Monaco's CSS at runtime — keep it out of the bundle and inject a
  //    <link> from Playground.vue. Declined because it means hand-managing what
  //    the bundler currently guarantees: emitting the file, hashing it for
  //    cache-busting, and ordering it after the theme.
  //
  // Before changing this, RE-MEASURE rather than trusting the numbers above.
  // They move with every monaco-editor bump: earlier passes recorded 58.6%,
  // 65.9% and 64.3% for what is 67.5% today.
  //
  //   rm -rf docs/.vuepress/dist && npm run docs:build
  //   # one stylesheet, on every page -> 237
  //   grep -rl 'assets/style-.*\.css' --include='*.html' docs/.vuepress/dist | wc -l
  //   # Monaco's JS still async-only -> 0 pages reference a Monaco chunk
  //   grep -rlE 'assets/(editor\.api-|[a-z]+\.worker-)' --include='*.html' docs/.vuepress/dist | wc -l
  //   # Monaco's share of the sheet -> total, Monaco bytes, percent
  //   python3 -c "import glob;p=glob.glob('docs/.vuepress/dist/assets/*.css')[0];s=open(p,'rb').read();b=s.index(b'.monaco-aria-container');print(len(s),len(s)-b,round(100*(len(s)-b)/len(s),1))"
  //
  // That last command assumes Monaco's block is CONTIGUOUS and runs to EOF,
  // which holds today: nothing after byte 89,765 contains `--vp-` and nothing
  // before it contains `--vscode-`. Verify that assumption before believing
  // the percentage, because an interleaved bundle would make it silently
  // undercount and read as an improvement. Then confirm /playground/ still
  // paints a styled editor with no flash.
  bundler: viteBundler({
    // SSR only; the client stylesheet above is unaffected. Since 2.0.0-rc.137,
    // @vuepress/plugin-slimsearch's client imports @vuepress/search-helper/client,
    // whose config chunk imports a .css file, but the plugin adds only
    // @vuepress/helper and fflate to ssr.noExternal. Vite therefore leaves
    // search-helper external in the server build, Node imports it raw, and
    // "Rendering pages" dies on ERR_UNKNOWN_FILE_EXTENSION ".css". Upstream's
    // own build never hits it: its packages are workspace links, which Vite
    // never externalizes. Drop this once the plugin lists search-helper itself.
    //
    // Since @vuepress/theme-classic 2.0.0-rc.142 the theme's client also
    // imports @vuepress/theme-helper/client, which bundler-vite does not know
    // as a plugin or client package. Left external, Node imports it raw and
    // it in turn imports @vuepress/client, which cannot resolve
    // @internal/routes outside the bundle ("Rendering pages" fails with
    // ERR_MODULE_NOT_FOUND). Inline it as well.
    viteOptions: {
      ssr: { noExternal: ['@vuepress/search-helper', '@vuepress/theme-helper'] },
    },
  }),

  // Both of these default to TRUE in VuePress. They were set to false in the
  // initial commit with no rationale, and the cost is paid on every single
  // navigation: with prefetch off the built HTML carries zero
  // `<link rel="prefetch">`, so clicking through to a page blocks on fetching
  // that page's chunk. Measured on the built site: 0 prefetch links across 213
  // pages, against 310 chunks.
  //
  // Turning prefetch fully back on is not right either. Of 19 MB of chunks,
  // 12.4 MB is Monaco - the `ts` / `css` / `html` / `json` workers plus
  // `editor.api` and `vs` - and that is reachable only from /playground/.
  // Prefetching it for every visitor would trade one problem for a worse one.
  //
  // So: prefetch the route chunks (299 of the 310 are under 100 KB), and skip
  // the editor. The remaining page chunks are what make navigation feel
  // instant.
  shouldPrefetch: (file, type) => {
    if (type !== 'script') return false
    return !/(?:ts|css|html|json)\.worker-|editor\.api-|(?:^|\/)vs-/.test(file)
  },

  // Preload only covers files the CURRENT page needs, so the default is simply
  // correct - including on /playground/, where Monaco genuinely is needed.
  shouldPreload: true,

  head: [
    // Favicon. This was `logo.png`, which is 69,734 bytes at 256x139 — a
    // full wordmark lockup shipped to every visitor on all 213 pages to
    // fill a 16px tab slot, and referenced from nowhere else in the site.
    //
    // favicon-32.png is that same file scaled down, nothing else:
    //   sips -Z 32 docs/.vuepress/public/logo.png \
    //        --out docs/.vuepress/public/favicon-32.png
    //
    // 2,076 bytes, 32x17, alpha preserved. Deliberately NOT padded to a
    // square: sips can only pad with an opaque colour, and a white pad
    // would put a white box behind the mark on dark tab bars, where the
    // browser currently letterboxes it transparently. Aspect and alpha are
    // unchanged, so it renders identically to what shipped before — the
    // browser was already downscaling the 256px original to the same size.
    //
    // logo.png stays in public/ as the full-size brand asset. It is now
    // unreferenced by the site, so it costs dist size but no page weight.
    ['link', { rel: 'icon', href: '/forge_docs/favicon-32.png' }],
    ['meta', { name: 'theme-color', content: '#050813' }], // brand deep-navy
    ['meta', { name: 'apple-mobile-web-app-capable', content: 'yes' }],
    ['meta', { name: 'apple-mobile-web-app-status-bar-style', content: 'black' }],

    // Open Graph — static social card only.
    //
    // og:title, og:description, og:url, og:type and og:site_name are NOT set
    // here: @vuepress/plugin-seo (registered by the theme, see `hostname`
    // below) emits all five per page. A site-wide copy of any of them is not
    // just redundant, it is wrong on 212 of 213 pages — the old hard-coded
    // og:url pointed every page at the homepage — and og:type genuinely varies
    // (the plugin emits `article` for content pages, `website` for the home
    // page), so a fixed `website` would contradict the plugin's own tag.
    //
    // og:image stays static and site-wide: it is the branded 1200x630 card,
    // and the plugin only emits an og:image of its own when a page declares a
    // frontmatter cover or embeds an image, which no page here does.
    ['meta', { property: 'og:image', content: `${CANONICAL_ROOT}/og-card.png` }],
    ['meta', { property: 'og:image:width', content: '1200' }],
    ['meta', { property: 'og:image:height', content: '630' }],

    // Twitter / X. Only the card type and image are set here; X falls back to
    // each page's og:title and og:description for the rest.
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ['meta', { name: 'twitter:image', content: `${CANONICAL_ROOT}/og-card.png` }],

    ['meta', { name: 'keywords', content: 'fluid forge, data products, declarative data engineering, duckdb, bigquery, snowflake, aws, cli' }],
  ],

  theme: classicTheme({
    // The theme gates BOTH its bundled @vuepress/plugin-seo and its bundled
    // @vuepress/plugin-sitemap on exactly this option
    // (`hostname && (themePlugins.seo ?? true) ? seoPlugin({ hostname }) : []`
    // in @vuepress/theme-classic 2.0.0-rc.142 dist/node/index.js). Without it
    // neither plugin was ever registered, which is why every page carried the
    // same hand-written og:url and none carried a canonical.
    hostname: HOSTNAME,

    themePlugins: {
      // The theme already registers @vuepress/plugin-links-check; by default it
      // only warns. `build: 'error'` makes the build itself throw on a dead
      // internal link, so a broken link fails CI natively instead of relying on
      // a workflow that greps the build log for a warning string.
      linksCheck: { build: 'error' },

      // plugin-seo emits rel="canonical" only when `canonical` is set; passing
      // `hostname` alone gives per-page og:* but no canonical at all.
      // fallBackImage and author fill JSON-LD `image` and `author`, which were
      // empty on every page.
      seo: {
        canonical: CANONICAL_ROOT,
        fallBackImage: `${CANONICAL_ROOT}/og-card.png`,
        author: { name: 'Agentics Transformation Pty Ltd', url: 'https://fluidhq.io' },
      },
    },

    // Dark is the brand default (matches agenticstransformation.com).
    // The navbar toggle still switches to the refined light theme.
    // The theme hides the .vp-site-name span whenever logoAlt resolves equal to
    // the site title (VPNavbarBrand: navBarLogoAltMatchesTitle), which is what
    // `logoAlt ?? title` gives when no logo is configured - leaving the brand
    // anchor with no unhidden child and an EMPTY accessible name on every page.
    // An explicit logoAlt breaks that equality so the wordmark stays readable.
    logoAlt: 'Fluid Forge home',
    colorMode: 'dark',
    colorModeSwitch: true,

    // No `logo`: the current logo.png has a baked-in white background
    // that reads as a bright box on the dark theme. The navbar shows the
    // "Fluid Forge" wordmark instead (and still links home, so a "Home"
    // navbar item is redundant). Add a transparent `logo` / `logoDark`
    // asset later to bring the mark back.
    //
    // `logoAlt: ''` is what gives the brand/home link an accessible name,
    // and it is load-bearing despite there being no logo to describe.
    // VPNavbarBrand computes
    //   logoAlt        = themeLocale.logoAlt ?? siteLocale.title
    //   aria-hidden    = logoAlt.toUpperCase().trim() === title.toUpperCase().trim()
    // on the <span class="vp-site-name"> that holds the wordmark. The
    // intent is to stop a screen reader saying "Fluid Forge" twice when an
    // <img alt="Fluid Forge"> already sits next to the text. With no logo
    // there is no img, so the guard compared the title against itself,
    // resolved true, and hid the anchor's ONLY child: the link came out as
    // `<a href="/forge_docs/"><span aria-hidden="true">Fluid Forge</span></a>`,
    // an interactive element with an empty accessible name on all 213 pages
    // (WCAG 2.1 SC 2.4.4 Link Purpose, SC 4.1.2 Name/Role/Value).
    //
    // '' is not ?? -coalesced away (?? only falls back on null/undefined), so
    // it survives as the alt, compares unequal to the title, and the wordmark
    // is exposed. It is also the correct alt for the logo if one is ever
    // added back: a mark sitting beside its own wordmark is decorative.
    logoAlt: '',

    // Information architecture (Diátaxis). The navbar and the sidebar follow the
    // same reading path: get started -> tutorials -> how-to guides -> concepts
    // (in reading order) -> reference -> operations -> releases.
    //
    // Only the menus are organised here. Page paths are frozen: the CLI prints
    // some of these URLs in its own output (error links, --help, init comments),
    // so a page is never moved or renamed to fit the menu.
    navbar: [
      {
        text: 'Get started',
        children: [
          { text: 'Quickstart', link: '/getting-started/' },
          { text: 'Try FLUID 0.8.0', link: '/try-fluid-0.8.0.html' },
          { text: 'Snowflake quickstart', link: '/getting-started/snowflake.html' },
          { text: 'Azure Databricks setup', link: '/getting-started/azure-databricks-setup.html' },
          { text: 'Why Fluid Forge', link: '/why.html' },
          { text: 'See it run', link: '/see-it-run.html' },
          { text: 'CLI demos', link: '/demos/' },
          { text: 'Playground', link: '/playground/' },
          { text: 'FAQ', link: '/faq/' }
        ]
      },
      {
        text: 'Tutorials',
        children: [
          { text: 'All tutorials', link: '/walkthrough/' },
          { text: 'Local (DuckDB)', link: '/walkthrough/local.html' },
          { text: 'Source-aligned (Postgres → DuckDB)', link: '/walkthrough/source-aligned-postgres-duckdb.html' },
          { text: 'Google Cloud (BigQuery)', link: '/walkthrough/gcp.html' },
          { text: 'Snowflake team review', link: '/walkthrough/snowflake.html' },
          { text: 'The 11-stage pipeline', link: '/walkthrough/11-stage-pipeline.html' },
          { text: 'Jenkins CI/CD', link: '/walkthrough/jenkins-cicd.html' },
          { text: 'Declarative Airflow', link: '/walkthrough/airflow-declarative.html' },
          { text: 'MCP output port', link: '/walkthrough/mcp-output-port.html' },
          { text: 'AI forge and data models', link: '/walkthrough/ai-forge-data-model.html' }
        ]
      },
      {
        text: 'Guides',
        children: [
          { text: 'Recipes', link: '/recipes/' },
          { text: 'CLI by task', link: '/cli/tasks/' },
          { text: 'One contract, two clouds', link: '/recipes/one-contract-two-clouds.html' },
          { text: 'Per-environment overlays', link: '/recipes/per-environment-overlays.html' },
          { text: 'Change a live data product', link: '/recipes/evolve-a-live-product.html' },
          { text: 'Consume a data product', link: '/data-products/consume.html' }
        ]
      },
      { text: 'Concepts', link: '/concepts/' },
      {
        text: 'Reference',
        children: [
          { text: 'CLI reference', link: '/cli/' },
          { text: 'Contract schema', link: '/reference/' },
          { text: 'Environment variables', link: '/advanced/environment-variables.html' },
          { text: 'Error codes', link: '/advanced/error-codes.html' },
          { text: 'API stability', link: '/advanced/api-stability.html' },
          { text: 'Contract loading API', link: '/advanced/contract-loading-api.html' },
          { text: 'FLUID specification', link: 'https://open-data-protocol.github.io/fluid/' }
        ]
      },
      {
        text: 'Providers',
        children: [
          { text: 'Overview', link: '/providers/' },
          { text: 'Architecture', link: '/providers/architecture.html' },
          { text: 'GCP (BigQuery)', link: '/providers/gcp.html' },
          { text: 'AWS (S3 + Athena)', link: '/providers/aws.html' },
          { text: 'Snowflake', link: '/providers/snowflake.html' },
          { text: 'Databricks', link: '/providers/databricks.html' },
          { text: 'Local (DuckDB)', link: '/providers/local.html' },
          { text: 'Kafka', link: '/providers/kafka.html' },
          { text: 'Custom providers', link: '/providers/custom-providers.html' },
          { text: 'Cost attribution keys', link: '/providers/cost-attribution-keys.html' },
          { text: 'Roadmap', link: '/providers/roadmap.html' }
        ]
      },
      {
        text: 'AI & Agents',
        children: [
          { text: 'Agent policy (concept)', link: '/concepts/agent-policy.html' },
          { text: 'MCP server', link: '/advanced/mcp.html' },
          { text: 'AI-assisted authoring', link: '/advanced/custom-llm-agents.html' },
          { text: 'LLM providers', link: '/advanced/llm-providers.html' }
        ]
      },
      {
        text: 'Operate & extend',
        children: [
          { text: 'Advanced topics', link: '/advanced/' },
          { text: 'Operating in CI', link: '/advanced/operating-in-ci.html' },
          { text: 'Production troubleshooting', link: '/advanced/production-troubleshooting.html' },
          { text: 'Governance & compliance', link: '/advanced/governance.html' },
          { text: 'SDK & Plugins', link: '/sdk-and-plugins/' },
          { text: 'SDK quickstart', link: '/sdk-and-plugins/quickstart.html' }
        ]
      },
      {
        text: 'Releases',
        children: [
          { text: 'All releases', link: '/releases.html' },
          { text: 'Upgrading', link: '/upgrading.html' }
        ]
      }
    ],

    sidebar: {
      '/': [
        {
          text: 'Get started',
          children: [
            { text: 'Home', link: '/' },
            '/getting-started/',
            '/try-fluid-0.8.0.md',
            '/getting-started/snowflake.md',
            '/getting-started/azure-databricks-setup.md',
            '/why.md',
            '/see-it-run.md',
            '/demos/',
            '/playground/',
            '/faq/'
          ]
        },
        // Tutorials: learning by doing, in the order a newcomer meets them.
        {
          text: 'Tutorials',
          collapsible: true,
          children: [
            '/walkthrough/',
            '/walkthrough/local.md',
            '/walkthrough/source-aligned-postgres-duckdb.md',
            '/walkthrough/gcp.md',
            '/walkthrough/snowflake.md',
            '/walkthrough/11-stage-pipeline.md',
            '/walkthrough/jenkins-cicd.md',
            '/walkthrough/airflow-declarative.md',
            '/walkthrough/export-orchestration.md',
            '/walkthrough/universal-pipeline.md',
            '/walkthrough/mcp-output-port.md',
            '/walkthrough/ai-forge-data-model.md',
            '/walkthrough/catalog-forge-end-to-end.md'
          ]
        },
        // How-to guides: one task each, for a reader who already has a contract.
        {
          text: 'How-to guides',
          collapsible: true,
          children: [
            '/recipes/README.md',
            '/recipes/per-environment-overlays.md',
            '/recipes/switch-clouds.md',
            '/recipes/one-contract-two-clouds.md',
            '/recipes/add-a-quality-rule.md',
            '/recipes/tag-pii.md',
            '/recipes/consumes-contract-to-contract.md',
            '/data-products/consume.md',
            '/recipes/evolve-a-live-product.md',
            {
              text: 'CLI by task',
              collapsible: true,
              children: [
                '/cli/tasks/README.md',
                '/cli/tasks/switch-clouds.md',
                '/cli/tasks/add-quality-rules.md',
                '/cli/tasks/agent-governance.md',
                '/cli/tasks/debug-failed-run.md'
              ]
            }
          ]
        },
        // Concepts: explanation, in the order concepts/README.md reads them.
        {
          text: 'Concepts',
          collapsible: true,
          children: [
            '/concepts/README.md',
            '/concepts/contract.md',
            '/concepts/fragments.md',
            '/concepts/contract-refs.md',
            '/concepts/builds-exposes-bindings.md',
            '/concepts/providers-vs-platforms.md',
            '/concepts/workspaces.md',
            '/concepts/environments-and-overlays.md',
            '/concepts/state.md',
            '/concepts/quality-sla-lineage.md',
            '/concepts/governance-policy.md',
            '/concepts/masking-distortions.md',
            '/concepts/governance-parity.md',
            '/concepts/sovereignty.md',
            '/concepts/agent-policy.md',
            '/concepts/semantic-layer.md',
            '/concepts/data-rules.md',
            '/concepts/data-profile-port.md',
            '/data-products/product-type.md',
            '/concepts/federation.md',
            '/concepts/command-center.md',
            '/concepts/vs-alternatives.md'
          ]
        },
        {
          text: 'Contract & runtime reference',
          collapsible: true,
          children: [
            '/reference/README.md',
            '/reference/contract-0.7.6.md',
            '/reference/contract-0.7.7-preview.md',
            '/reference/preview-fields.md',
            '/reference/promotion-criteria.md',
            '/advanced/environment-variables.md',
            '/advanced/error-codes.md',
            '/advanced/typed-cli-errors.md',
            '/advanced/typed-errors.md',
            '/advanced/api-stability.md',
            '/advanced/contract-loading-api.md'
          ]
        },
        {
          text: 'CLI reference',
          collapsible: true,
          children: [
            '/cli/README.md',
            // Core workflow — the validate -> plan -> apply lifecycle.
            {
              text: 'Core workflow',
              children: [
                '/cli/init.md',
                '/cli/demo.md',
                '/cli/forge.md',
                '/cli/validate.md',
                '/cli/plan.md',
                '/cli/apply.md',
                '/cli/diff.md',
                '/cli/status.md'
              ]
            },
            {
              text: 'Build & ship',
              collapsible: true,
              children: [
                // bundle and split are inverses; they sit together here.
                '/cli/bundle.md',
                '/cli/split.md',
                '/cli/generate.md',
                '/cli/generate-artifacts.md',
                '/cli/generate-pyspark-schema.md',
                '/cli/validate-artifacts.md',
                '/cli/verify-signature.md',
                '/cli/generate-iac.md',
                '/cli/generate-airflow.md',
                '/cli/generate-pipeline.md',
                '/cli/generate-vector.md',
                '/cli/viz-graph.md',
                '/cli/publish.md',
                '/cli/ship.md',
                '/cli/rollback.md',
                '/cli/preview.md',
                '/cli/schedule-sync.md'
              ]
            },
            {
              text: 'AI & agent commands',
              collapsible: true,
              children: [
                '/cli/ai.md',
                '/cli/agents.md',
                '/cli/mission.md',
                '/cli/mcp.md',
                '/cli/memory.md',
                '/cli/stats.md',
                '/cli/skills.md'
              ]
            },
            {
              text: 'Quality & governance',
              collapsible: true,
              children: [
                '/cli/test.md',
                '/cli/verify.md',
                '/cli/profile.md',
                '/cli/privacy-audit.md',
                '/cli/mask.md',
                '/cli/contract-tests.md',
                '/cli/contract-validation.md',
                '/cli/policy.md',
                '/cli/policy-check.md',
                '/cli/policy-compile.md',
                '/cli/policy-apply.md'
              ]
            },
            {
              text: 'Standards & interoperability',
              collapsible: true,
              children: [
                '/cli/odps.md',
                '/cli/odps-bitol.md',
                '/cli/odcs.md',
                '/cli/export.md',
                '/cli/export-odps.md',
                '/cli/exporters.md',
                '/cli/import.md',
                '/cli/market.md',
                '/cli/datamesh-manager.md'
              ]
            },
            {
              text: 'Project & workspace',
              collapsible: true,
              children: [
                '/cli/product-new.md',
                '/cli/product-add.md',
                '/cli/workspace.md',
                '/cli/contract.md',
                '/cli/config.md',
                '/cli/compute.md',
                '/cli/providers.md',
                '/cli/plugins.md',
                '/cli/provider-init.md',
                '/cli/auth.md',
                '/cli/secrets.md',
                '/cli/ide.md',
                '/cli/scaffold-ci.md',
                '/cli/scaffold-composer.md',
                '/cli/scaffold-ide.md',
                '/cli/docs.md',
                '/cli/runs.md',
                '/cli/retention.md',
                '/cli/describe.md',
                '/cli/doctor.md',
                '/cli/roadmap.md',
                '/cli/version.md'
              ]
            },
            {
              // These adapters READ a source catalog (forge from source).
              // Publishing to a catalog is `fluid publish` and
              // `fluid datamesh-manager`, under Build & ship and Standards.
              text: 'Catalog adapters (read a source)',
              collapsible: true,
              children: [
                '/cli/catalogs/README.md',
                '/cli/catalogs/overview.md',
                '/cli/catalogs/bigquery.md',
                '/cli/catalogs/snowflake.md',
                '/cli/catalogs/unity.md',
                '/cli/catalogs/dataplex.md',
                '/cli/catalogs/glue.md',
                '/cli/catalogs/datahub.md',
                '/cli/catalogs/datamesh-manager.md',
                '/cli/catalogs/openmetadata.md'
              ]
            }
          ]
        },
        {
          text: 'Providers',
          collapsible: true,
          children: [
            '/providers/README.md',
            '/providers/architecture.md',
            '/providers/gcp.md',
            '/providers/aws.md',
            '/providers/snowflake.md',
            '/providers/databricks.md',
            '/providers/local.md',
            '/providers/kafka.md',
            '/providers/custom-providers.md',
            '/providers/cost-attribution-keys.md',
            '/providers/roadmap.md'
          ]
        },
        // Operations and advanced topics. advanced/README.md indexes the
        // same four groups.
        {
          text: 'Operations & advanced',
          collapsible: true,
          children: [
            '/advanced/README.md',
            {
              text: 'Operate & deploy',
              collapsible: true,
              children: [
                '/advanced/operating-in-ci.md',
                '/advanced/production-troubleshooting.md',
                '/advanced/airflow.md',
                '/advanced/importing-existing-pipelines.md',
                '/advanced/blueprints.md',
                '/advanced/source-aligned-acquisition.md',
                '/advanced/managed-flink-iceberg.md',
                '/advanced/spark-iceberg-aws.md',
                '/advanced/schema-registry.md',
                '/advanced/duckdb-sandbox.md'
              ]
            },
            {
              text: 'Govern & secure',
              collapsible: true,
              children: [
                '/governance-compliance-roi.md',
                '/advanced/governance.md',
                '/advanced/network-safety.md',
                '/advanced/credential-resolver.md',
                '/advanced/project-dotenv-trust.md'
              ]
            },
            {
              text: 'AI & agents',
              collapsible: true,
              children: [
                '/forge-data-model.md',
                '/advanced/mcp.md',
                '/advanced/custom-llm-agents.md',
                '/advanced/forge-copilot-discovery.md',
                '/advanced/forge-copilot-memory.md',
                '/advanced/forge-tools.md',
                '/advanced/guided-forge-ux.md',
                '/advanced/llm-providers.md',
                '/advanced/litellm-backend.md',
                '/advanced/capability-warnings.md',
                '/advanced/cost-tracking.md',
                '/advanced/chatgpt-forge-contract-gpt/',
                '/advanced/agentic-primitives.md'
              ]
            },
            {
              text: 'Architecture & project',
              collapsible: true,
              children: [
                '/advanced/v1.5-architecture.md',
                '/vision.md',
                '/contributing.md'
              ]
            }
          ]
        },
        {
          text: 'SDK & Plugins',
          collapsible: true,
          children: [
            '/sdk-and-plugins/README.md',
            '/sdk-and-plugins/quickstart.md',
            {
              text: 'Examples',
              children: [
                '/sdk-and-plugins/examples/README.md',
                '/sdk-and-plugins/examples/hello-scaffold.md',
                '/sdk-and-plugins/examples/gitlab-ci-scaffold.md',
                '/sdk-and-plugins/examples/steward-validator.md',
                '/sdk-and-plugins/examples/apply-hook-prod-key-guard.md'
              ]
            },
            {
              text: 'Journeys',
              children: [
                '/sdk-and-plugins/journeys/README.md',
                {
                  text: 'Your own CI/CD',
                  children: [
                    '/sdk-and-plugins/journeys/your-own-ci.md',
                    '/sdk-and-plugins/journeys/your-own-ci-gitlab.md',
                    '/sdk-and-plugins/journeys/your-own-ci-github.md',
                    '/sdk-and-plugins/journeys/your-own-ci-jenkins.md',
                    '/sdk-and-plugins/journeys/your-own-ci-circleci.md'
                  ]
                },
                '/sdk-and-plugins/journeys/your-own-scaffolding.md',
                '/sdk-and-plugins/journeys/custom-validator.md',
                '/sdk-and-plugins/journeys/apply-hook.md'
              ]
            },
            {
              text: 'Reference',
              children: [
                '/sdk-and-plugins/reference/README.md',
                '/sdk-and-plugins/reference/roles.md',
                '/sdk-and-plugins/reference/entry-points.md',
                '/sdk-and-plugins/reference/trust-model.md',
                '/sdk-and-plugins/reference/packaging.md',
                '/sdk-and-plugins/reference/testing-kit.md',
                '/sdk-and-plugins/reference/companion-packages.md'
              ]
            }
          ]
        },
        // Releases: the index of every release first, then the upgrade guide, then
        // the per-release notes pages, newest first (a page can cover several versions).
        {
          text: 'Releases',
          collapsible: true,
          children: [
            { text: 'All releases', link: '/releases.html' },
            '/upgrading.md',
            { text: '0.18.0 – 0.18.2', link: '/RELEASE_NOTES_0.18.0.html' },
            { text: '0.16.3 – 0.17.0', link: '/RELEASE_NOTES_0.17.0.html' },
            { text: '0.15.1 – 0.16.2', link: '/RELEASE_NOTES_0.16.0.html' },
            { text: '0.14.1 – 0.15.0', link: '/RELEASE_NOTES_0.15.0.html' },
            { text: '0.13.1 – 0.14.0', link: '/RELEASE_NOTES_0.14.0.html' },
            { text: '0.13.0', link: '/RELEASE_NOTES_0.13.0.html' },
            { text: '0.12.0', link: '/RELEASE_NOTES_0.12.0.html' },
            { text: '0.11.0', link: '/RELEASE_NOTES_0.11.0.html' },
            { text: '0.10.0', link: '/RELEASE_NOTES_0.10.0.html' },
            { text: '0.9.0', link: '/RELEASE_NOTES_0.9.0.html' },
            { text: '0.8.11', link: '/RELEASE_NOTES_0.8.11.html' },
            { text: '0.8.10', link: '/RELEASE_NOTES_0.8.10.html' },
            { text: '0.8.9', link: '/RELEASE_NOTES_0.8.9.html' },
            { text: '0.8.8', link: '/RELEASE_NOTES_0.8.8.html' },
            { text: '0.8.7', link: '/RELEASE_NOTES_0.8.7.html' },
            { text: '0.8.6', link: '/RELEASE_NOTES_0.8.6.html' },
            { text: '0.8.5', link: '/RELEASE_NOTES_0.8.5.html' },
            { text: '0.8.4', link: '/RELEASE_NOTES_0.8.4.html' },
            { text: '0.8.3', link: '/RELEASE_NOTES_0.8.3.html' },
            // The catalog-integration work, first stable in 0.8.3.
            { text: 'Catalog integration (0.8.3)', link: '/advanced/v1.5-release-notes.html' },
            { text: '0.8.0', link: '/RELEASE_NOTES_0.8.0.html' },
            { text: '0.7.11', link: '/RELEASE_NOTES_0.7.11.html' },
            { text: '0.7.9', link: '/RELEASE_NOTES_0.7.9.html' },
            { text: '0.7.1', link: '/RELEASE_NOTES_0.7.1.html' }
          ]
        }
      ]
    },

    repo: 'Agenticstiger/forge-cli',
    docsRepo: 'Agenticstiger/forge_docs',
    docsDir: 'docs',
    docsBranch: 'main',
    editLink: true,
    editLinkText: 'Edit this page on GitHub',
    lastUpdated: true,
    contributors: true
  }),

  // Phase 2A foundation plugins.
  // - slimsearch: client-side search ("s" or "/" hotkey). DocSearch was the
  //   original target; client-side keeps us free of external indexing
  //   dependencies and works offline in dev.
  // - markdown-chart: renders ```mermaid blocks at build time so they
  //   show on the live site (without this plugin Mermaid only renders
  //   on github.com READMEs).
  //
  // copy-code is NOT listed here: @vuepress/theme-classic registers it
  // already (themePlugins.copyCode defaults to true). Registering it a
  // second time made the build warn "has been used multiple times".
  //
  // sitemap is NOT listed here either, for the same reason: now that the theme
  // has `hostname` it registers @vuepress/plugin-sitemap itself, with the same
  // single `hostname` option this file used to pass. Keeping the manual
  // registration would have run the plugin twice and left two competing
  // onGenerated hooks writing robots.txt.
  plugins: [
    // slimsearch replaces @vuepress/plugin-search. The old plugin inlined the
    // whole index into the entry chunk as a virtual module, so every visitor
    // downloaded and parsed it on first paint whether or not they ever
    // searched. slimsearch bakes the index into `slimsearch.worker.js` at the
    // site root and fetches it only when the search modal opens, off the main
    // thread. It also indexes section text, not just titles and headings.
    //
    // `hotKeys` MUST be KeyOptions objects, not bare strings. Strings are
    // accepted by the runtime matcher but the SSR key-hint renderer reads
    // `hotKeys[0].key`, and a string there throws during prerender. VuePress
    // swallows that error per page: the build still exits 0 and every page
    // ships with no search box at all.
    //
    // `suggestion: false` is what keeps the worker lazy. With suggestions on,
    // the query-suggestion composable spins the worker up in onMounted, so the
    // index is fetched on every page load and the saving is lost.
    slimsearchPlugin({
      hotKeys: [{ key: 's' }, { key: '/' }],
      suggestion: false,
    }),
    markdownChartPlugin({}),
  ],
})
