#!/usr/bin/env python3
"""Verify forge_docs is in sync with the installed `fluid` CLI.

Six checks:

1. The CLI version reported by ``fluid --version`` matches the
   ``supportedCliVersion`` recorded in ``docs/.vuepress/cli-version.json``.
2. Every top-level subcommand registered by the CLI's argparse parser has a
   matching ``docs/cli/<command>.md`` page (and vice versa), modulo the
   explicit exceptions in ``scripts/cli-docs-allowlist.yml``. Doc pages are
   enumerated recursively and keyed on their path relative to ``docs/cli/``,
   so pages in subdirectories (``catalogs/``, ``tasks/``) are visible to both
   halves of the check.
3. ``fluid init --quickstart`` emits the fluidVersion pinned as
   ``quickstartScaffoldVersion`` (so the docs can't silently drift from what
   the quickstart actually scaffolds — the quickstart/customer-360 template is
   pinned independently of the latest factory-path schema).
4. cli-version.json's own contract pins exist in the pinned CLI's bundled
   schema set.
5. FLAG ORACLE: every ``fluid ...`` invocation inside a fenced code block in
   ``docs/**/*.md`` uses flags and subcommand names the pinned CLI actually
   registers. Options are diffed against the resolved subparser's
   ``option_strings`` (recursing into nested subparsers via ``choices``), and
   positionals that declare ``choices`` are checked against them.
6. VERSION SWEEP: no page claims a CLI version or a contract ``fluidVersion``
   that contradicts ``cli-version.json`` / the pinned CLI's bundled schemas.
7. RELEASE MARKER SWEEP: no page calls a forge-cli pull request "unreleased"
   that a release already contains, against the record in
   ``scripts/forge-cli-releases.json`` and forge-cli's own ``CHANGELOG.md``.
   This is the one check that looks outside the installed package, because the
   claim it checks is about forge-cli's release history rather than its code.

We introspect the argparse parser directly (via
``fluid_build.cli.build_parser``, falling back to
``fluid_build.cli.bootstrap.register_core_commands``) rather than parsing
``fluid --help`` text, because the CLI ships a heavily customized Rich help
formatter that only shows promoted commands.

Exit code is non-zero on any failure so this can be wired straight into CI.


The historical marker
---------------------
The version sweep is about what the docs tell a reader to run *today*. Pages
legitimately discuss older releases ("GA since CLI v0.8.0", "new in CLI
0.8.9"). Two things keep those out of the results: the sweep matches only
*baseline* phrasings (see ``_VERSION_PATTERNS``), and any line that slips
through can be marked historical.

The marker is an HTML comment, so it never renders:

    <!-- cli-version: historical -->

Three scopes:

* On the same line as the version — exempts that line::

      | CLI | 0.9.0 -> 0.10.0 | Released. | <!-- cli-version: historical -->

* On a line of its own — exempts the next non-blank line, and if that line
  opens a fenced code block, the whole block. Use this for fenced snippets,
  where an inline HTML comment would be shown to the reader verbatim::

      <!-- cli-version: historical -->
      ```bash
      pip install data-product-forge==0.8.4
      ```

* ``<!-- cli-version: historical-file -->`` anywhere in a file exempts the
  whole file. Use it for pages that are entirely about a past release.

``RELEASE_NOTES_*.md`` is excluded from the sweep unconditionally; those pages
are a permanent record of what a past release shipped and are never rewritten.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = REPO_ROOT / "docs" / ".vuepress" / "cli-version.json"
DOCS_DIR = REPO_ROOT / "docs"
CLI_DOCS_DIR = DOCS_DIR / "cli"
ALLOWLIST_FILE = REPO_ROOT / "scripts" / "cli-docs-allowlist.yml"

# Directories under docs/ that are build output or vendored, never prose.
_SKIP_DIR_PARTS = {"node_modules", ".vuepress"}

ALLOWLIST_KEYS = (
    "undocumented_ok",
    "docs_only_ok",
    "flag_oracle_ok",
    "version_sweep_ok",
)


def load_supported_version() -> str:
    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    version = data.get("supportedCliVersion")
    if not version:
        sys.exit(f"ERROR: {VERSION_FILE} is missing 'supportedCliVersion'")
    return str(version)


def load_supported_install_spec() -> str:
    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    version = data.get("supportedCliVersion")
    install_spec = data.get("supportedCliInstallSpec")
    if install_spec:
        return str(install_spec)
    if not version:
        sys.exit(f"ERROR: {VERSION_FILE} is missing 'supportedCliVersion'")
    return f"data-product-forge=={version}"


def load_quickstart_scaffold_version() -> str | None:
    """The fluidVersion ``fluid init --quickstart`` is expected to emit.

    Pinned in cli-version.json as ``quickstartScaffoldVersion``. The quickstart
    is an alias for ``--template customer-360``, whose bundled contract is
    pinned independently of the latest schema (factory paths such as
    ``--discover`` / ``forge`` / ``product-new`` emit the newer
    ``supportedFluidContractVersion``). Returns None if not pinned.
    """
    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    value = data.get("quickstartScaffoldVersion")
    return str(value) if value else None


def load_supported_contract_version() -> str | None:
    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    value = data.get("supportedFluidContractVersion")
    return str(value) if value else None


def load_allowlist() -> dict[str, set[str]]:
    """Tiny YAML reader covering only the shape we use here.

    Avoids requiring PyYAML in CI. Supported syntax: top-level
    ``key:`` followed by ``- value`` list items. Comments after ``#``
    are stripped. Anything else triggers a clear error.
    """
    result: dict[str, set[str]] = {key: set() for key in ALLOWLIST_KEYS}
    current: set[str] | None = None

    if not ALLOWLIST_FILE.exists():
        return result

    for raw_lineno, raw_line in enumerate(
        ALLOWLIST_FILE.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line.startswith(" ") and line.endswith(":"):
            key = line[:-1].strip()
            if key not in result:
                sys.exit(
                    f"ERROR: {ALLOWLIST_FILE}:{raw_lineno}: unknown allowlist key "
                    f"{key!r}. Known keys: {', '.join(ALLOWLIST_KEYS)}."
                )
            current = result[key]
            continue
        stripped = line.lstrip()
        if stripped.startswith("- ") and current is not None:
            current.add(stripped[2:].strip())
            continue
        sys.exit(
            f"ERROR: {ALLOWLIST_FILE}:{raw_lineno}: unsupported syntax "
            f"({raw_line!r}). Allowlist supports only 'key:' headers and "
            "'- value' list items."
        )

    return result


def run_fluid(*args: str) -> str:
    try:
        result = subprocess.run(
            ["fluid", *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        sys.exit(
            "ERROR: `fluid` not found on PATH. Install the pinned CLI with "
            "`pip install data-product-forge==<supportedCliVersion>` first."
        )
    except subprocess.CalledProcessError as exc:
        sys.exit(
            f"ERROR: `fluid {' '.join(args)}` failed (exit {exc.returncode}).\n"
            f"stdout: {exc.stdout}\nstderr: {exc.stderr}"
        )
    return result.stdout


_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+(?:[\w.+-]*)?)")


def installed_cli_version() -> str:
    raw = run_fluid("--version").strip()
    match = _VERSION_RE.search(raw)
    if not match:
        sys.exit(f"ERROR: could not parse a version from `fluid --version` output: {raw!r}")
    return match.group(1)


# ---------------------------------------------------------------------------
# Parser introspection
# ---------------------------------------------------------------------------


_PARSER_CACHE: argparse.ArgumentParser | None = None


def build_cli_parser() -> argparse.ArgumentParser:
    """Return the pinned CLI's real root argparse parser.

    ``fluid_build.cli.build_parser`` is the parser the CLI actually dispatches
    on, so it carries the global options (``--provider``, ``--profile``, ...)
    that apply only *before* the subcommand name. Subparsers do not inherit
    them, which is why ``fluid verify --provider local`` is an error even
    though ``fluid --provider local verify`` is not. We fall back to assembling
    a parser from ``register_core_commands`` for CLI releases that do not
    export ``build_parser``.
    """
    global _PARSER_CACHE
    if _PARSER_CACHE is not None:
        return _PARSER_CACHE

    try:
        from fluid_build.cli import build_parser  # type: ignore
    except ImportError:
        pass
    else:
        _PARSER_CACHE = build_parser()
        return _PARSER_CACHE

    try:
        from fluid_build.cli.bootstrap import register_core_commands  # type: ignore
    except ImportError as exc:
        sys.exit(
            "ERROR: could not import fluid_build.cli. Install the pinned CLI "
            f"first (`pip install data-product-forge==<version>`). {exc}"
        )

    parser = argparse.ArgumentParser(prog="fluid")
    sp = parser.add_subparsers(dest="cmd")
    register_core_commands(sp)
    _PARSER_CACHE = parser
    return _PARSER_CACHE


def _subparsers_action(
    parser: argparse.ArgumentParser,
) -> argparse._SubParsersAction | None:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action
    return None


def _option_strings(parser: argparse.ArgumentParser) -> set[str]:
    return {opt for action in parser._actions for opt in action.option_strings}


def _option_nargs(parser: argparse.ArgumentParser) -> dict[str, object]:
    """Map every option string on ``parser`` to that action's nargs."""
    out: dict[str, object] = {}
    for action in parser._actions:
        for opt in action.option_strings:
            out[opt] = action.nargs
    return out


def list_cli_subcommands() -> set[str]:
    """Return the set of top-level subcommands registered by the CLI parser.

    Inspects the registered ``_SubParsersAction.choices`` directly. This
    catches every command the CLI installs - including ones the custom Rich
    ``--help`` formatter chooses to hide (deprecated, hidden, profile-gated).
    """
    sp = _subparsers_action(build_cli_parser())
    if sp is None:
        sys.exit("ERROR: the CLI root parser registers no subparsers.")
    commands = {str(name) for name in sp.choices.keys()}
    if not commands:
        sys.exit("ERROR: the CLI root parser produced an empty subcommand set.")
    return commands


def bundled_schema_versions() -> set[str] | None:
    """Contract schema versions the pinned CLI ships, straight from the CLI.

    Returns None when the CLI does not expose the manager (older releases), in
    which case the fluidVersion sweep falls back to cli-version.json's pins.
    """
    try:
        from fluid_build.schema_manager import FluidSchemaManager  # type: ignore
    except ImportError:
        return None
    versions = getattr(FluidSchemaManager, "BUNDLED_VERSIONS", None)
    if not versions:
        return None
    return {str(v) for v in versions}


def latest_bundled_schema_version() -> str | None:
    try:
        from fluid_build.schema_manager import FluidSchemaManager  # type: ignore
    except ImportError:
        return None
    getter = getattr(FluidSchemaManager, "latest_bundled_version", None)
    if getter is None:
        return None
    try:
        return str(getter())
    except Exception:  # pragma: no cover - defensive
        return None


# ---------------------------------------------------------------------------
# Doc page enumeration
# ---------------------------------------------------------------------------


def _iter_doc_files(root: Path) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*.md")):
        if _SKIP_DIR_PARTS & set(path.relative_to(root).parts):
            continue
        out.append(path)
    # The repo-root README is a docs surface with the widest audience of all -
    # it is what GitHub shows first - but it lives outside docs/, so the sweep
    # never saw it. It sat seven releases stale (0.8.11 against a 0.15.0 pin)
    # while every in-tree page was green.
    if root == DOCS_DIR:
        root_readme = REPO_ROOT / "README.md"
        if root_readme.is_file():
            out.append(root_readme)
    return out


def list_doc_pages() -> set[str]:
    """Doc page keys, relative to docs/cli/ and without the .md suffix.

    ``glob("*.md")`` here was non-recursive, which hid every page under
    ``docs/cli/catalogs/`` and ``docs/cli/tasks/`` from both the missing-docs
    and the orphan-docs halves of the check. Keys carry their subdirectory
    (``catalogs/bigquery``) so a nested page never silently satisfies a
    top-level command name.
    """
    if not CLI_DOCS_DIR.is_dir():
        sys.exit(f"ERROR: missing docs directory {CLI_DOCS_DIR}")
    return {
        str(p.relative_to(CLI_DOCS_DIR).with_suffix("")) for p in _iter_doc_files(CLI_DOCS_DIR)
    }


def _allowed_doc_page(key: str, allowlist: set[str]) -> bool:
    """Allowed by an exact key, or by a directory entry such as ``tasks/``."""
    if key in allowlist:
        return True
    return any(entry.endswith("/") and key.startswith(entry) for entry in allowlist)


# ---------------------------------------------------------------------------
# Checks 1, 3, 4: versions of the CLI itself
# ---------------------------------------------------------------------------


def check_version_only() -> int:
    expected = load_supported_version()
    actual = installed_cli_version()
    if expected != actual:
        install_spec = load_supported_install_spec()
        print(
            f"FAIL: supportedCliVersion is {expected!r} but `fluid --version` "
            f"reports {actual!r}.\n"
            f"  Either bump {VERSION_FILE.relative_to(REPO_ROOT)} or "
            f"`pip install {install_spec}`.",
            file=sys.stderr,
        )
        return 1
    print(f"OK: fluid CLI version matches docs ({expected}).")
    return 0


_FLUIDVERSION_RE = re.compile(r"""fluidVersion:\s*["']?(\d+\.\d+\.\d+)""")


def check_scaffold_version() -> int:
    """Assert ``fluid init --quickstart`` emits the pinned quickstartScaffoldVersion.

    Runs the real scaffold in a temp dir and reads the emitted ``fluidVersion``,
    so the docs can never silently drift from what the quickstart actually
    writes. Passes (no-op) when the pin is absent.
    """
    expected = load_quickstart_scaffold_version()
    if not expected:
        print("OK: no quickstartScaffoldVersion pinned - skipping scaffold check.")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(
                ["fluid", "init", "proj", "--quickstart", "--yes"],
                check=True,
                capture_output=True,
                text=True,
                cwd=tmp,
            )
        except FileNotFoundError:
            sys.exit("ERROR: `fluid` not found on PATH for the scaffold check.")
        except subprocess.CalledProcessError as exc:
            print(
                f"FAIL: `fluid init --quickstart` exited {exc.returncode}.\n"
                f"stdout: {exc.stdout}\nstderr: {exc.stderr}",
                file=sys.stderr,
            )
            return 1
        contract = Path(tmp) / "proj" / "contract.fluid.yaml"
        if not contract.exists():
            print(
                f"FAIL: `fluid init --quickstart` produced no {contract.name}.",
                file=sys.stderr,
            )
            return 1
        match = _FLUIDVERSION_RE.search(contract.read_text(encoding="utf-8"))
        actual = match.group(1) if match else None
    if actual != expected:
        print(
            f"FAIL: `fluid init --quickstart` emits fluidVersion {actual!r} but "
            f"cli-version.json pins quickstartScaffoldVersion={expected!r}.\n"
            "  The quickstart/customer-360 template version changed - reconcile "
            "the pin and every doc page that states the quickstart's fluidVersion.",
            file=sys.stderr,
        )
        return 1
    print(f"OK: `fluid init --quickstart` emits fluidVersion {expected} (matches pin).")
    return 0


def check_pins_against_cli() -> int:
    """cli-version.json's contract pins must exist in the pinned CLI."""
    bundled = bundled_schema_versions()
    if bundled is None:
        print("OK: CLI exposes no bundled schema set - skipping pin cross-check.")
        return 0

    rc = 0
    latest = latest_bundled_schema_version()
    supported = load_supported_contract_version()
    if supported and latest and supported != latest:
        rc = 1
        print(
            f"FAIL: cli-version.json pins supportedFluidContractVersion={supported!r} "
            f"but the pinned CLI's latest stable bundled schema is {latest!r}.",
            file=sys.stderr,
        )
    quickstart = load_quickstart_scaffold_version()
    if quickstart and quickstart not in bundled:
        rc = 1
        print(
            f"FAIL: cli-version.json pins quickstartScaffoldVersion={quickstart!r}, "
            f"which the pinned CLI does not bundle "
            f"(bundled: {', '.join(sorted(bundled))}).",
            file=sys.stderr,
        )
    if rc == 0:
        print(
            f"OK: contract pins agree with the CLI's bundled schemas "
            f"({', '.join(sorted(bundled))}; latest stable {latest})."
        )
    return rc


# ---------------------------------------------------------------------------
# Check 5: the fence-flag oracle
# ---------------------------------------------------------------------------

_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})\s*(\S*)")

# Fence languages whose lines are real shell invocations. Deliberately narrow:
# a `fluid ...` inside a ```python or ```json block is a string literal or a
# comment, not something a reader will paste into a terminal.
SHELL_FENCE_LANGS = {
    "",
    "bash",
    "sh",
    "shell",
    "shell-session",
    "console",
    "zsh",
    "groovy",  # Jenkinsfile examples
    "yaml",  # CI workflow examples carrying `run: fluid ...`
    "yml",
    "dockerfile",
    "makefile",
    "make",
}

# Leading noise to peel off before the `fluid` token: shell prompts, CI `run:`
# keys, Jenkins `sh`, Dockerfile `RUN`.
_PREFIX_RE = re.compile(
    r"""^\s*
        (?:[-*]\s+)?                                   # yaml list dash
        (?:(?:run|sh|cmd|command|entrypoint)\s*:\s*)?  # CI step key
        (?:[$%>]\s+)?                                  # shell prompt
        (?:(?:RUN|sh|bash)\s+)?                        # Dockerfile RUN / Jenkins sh
        (?:['"]\s*)?                                   # opening quote of sh '...'
    """,
    re.VERBOSE,
)

_INVOCATION_RE = re.compile(r"^fluid\s+[-\w]")

# Tokens that end the command: a comment, a redirect, or a pipe.
_TERMINATORS = {"|", "||", "&&", ";", ">", ">>", "2>", "2>&1", "<", "#", "\\"}

# A token containing any of these is a documentation placeholder, not a literal.
_PLACEHOLDER_CHARS = set("<>{}|$*")

# ALL-CAPS tokens are usage metavariables (`fluid export-odps CONTRACT --out
# PATH`), never literal values. Treating them as placeholders is what keeps
# every synopsis line in docs/cli/*.md out of the results.
_METAVAR_RE = re.compile(r"[A-Z][A-Z0-9_-]+$")


def _iter_shell_lines(path: Path) -> list[tuple[int, str]]:
    """Yield (lineno, logical_line) for every shell-ish fenced code line.

    Backslash line continuations are joined, so a multi-line invocation is
    checked as one command and reported at its first line.
    """
    out: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    include = False

    pending: list[str] = []
    pending_lineno = 0

    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        m = _FENCE_RE.match(raw)
        if m and not in_fence:
            in_fence = True
            fence_char = m.group(1)[0]
            fence_len = len(m.group(1))
            info = m.group(2).strip().lower()
            # ```bash{1,3} / ```console:no-line-numbers -> take the bare word
            lang = re.split(r"[{\s:]", info, maxsplit=1)[0] if info else ""
            include = lang in SHELL_FENCE_LANGS
            pending = []
            continue
        if m and in_fence and m.group(1)[0] == fence_char and len(m.group(1)) >= fence_len:
            in_fence = False
            include = False
            pending = []
            continue
        if not (in_fence and include):
            continue

        stripped = raw.rstrip()
        if stripped.endswith("\\"):
            if not pending:
                pending_lineno = lineno
            pending.append(stripped[:-1].strip())
            continue
        if pending:
            pending.append(stripped.strip())
            out.append((pending_lineno, " ".join(pending)))
            pending = []
            continue
        out.append((lineno, raw))

    return out


def _segments(line: str) -> list[str]:
    """Split a shell line on command separators so `cd x && fluid y` is seen."""
    parts = re.split(r"\s(?:\|\||&&|;|\|)\s", line)
    return [p for p in parts if p.strip()]


def _tokenize(tail: str) -> list[str]:
    tokens: list[str] = []
    for tok in tail.split():
        if tok in _TERMINATORS or tok.startswith("#"):
            break
        # Strip markdown / usage decoration, but keep placeholder markers so
        # the placeholder test below can still see them.
        tok = tok.strip("`'\",")
        tok = re.sub(r"^\[|\]$", "", tok)
        if tok:
            tokens.append(tok)
    return tokens


def _is_placeholder(tok: str) -> bool:
    if tok in {"...", "--"}:
        return True
    if _PLACEHOLDER_CHARS & set(tok):
        return True
    return bool(_METAVAR_RE.fullmatch(tok))


def _resolve_option(flag: str, options: set[str]) -> tuple[str, str | None]:
    """Mirror argparse's option lookup, abbreviation included.

    Returns (status, detail) where status is 'ok', 'unknown' or 'ambiguous'.
    argparse accepts an unambiguous long-option prefix by default, so the
    oracle has to accept one too or it reports invocations that really work.
    """
    if flag in options:
        return "ok", None
    if flag.startswith("--"):
        matches = sorted(o for o in options if o.startswith(flag))
        if len(matches) == 1:
            return "ok", None
        if len(matches) > 1:
            return "ambiguous", ", ".join(matches)
    return "unknown", None


def _consume_option(
    parser: argparse.ArgumentParser,
    tokens: list[str],
    i: int,
    path: list[str],
    problems: list[str],
) -> int:
    """Validate tokens[i] as an option; return the next index to read."""
    raw = tokens[i]
    flag, _, inline_value = raw.partition("=")
    if _is_placeholder(flag):
        return i + 1
    options = _option_strings(parser)
    status, detail = _resolve_option(flag, options)
    if status == "unknown":
        known = ", ".join(sorted(o for o in options if o.startswith("--"))) or "(none)"
        problems.append(f"unknown flag {flag!r} for `{' '.join(path)}` (has: {known})")
        return i + 1
    if status == "ambiguous":
        problems.append(f"ambiguous flag {flag!r} for `{' '.join(path)}` (matches {detail})")
        return i + 1
    if inline_value:
        return i + 1

    nargs_map = _option_nargs(parser)
    if flag in nargs_map:
        nargs = nargs_map[flag]
    else:  # resolved by abbreviation
        nargs = next(
            (n for opt, n in nargs_map.items() if opt.startswith(flag)),
            None,
        )
    if nargs == 0:
        return i + 1
    if isinstance(nargs, int) and nargs > 0:
        return i + 1 + nargs
    if nargs in ("*", "+", "?", argparse.REMAINDER):
        return i + 1
    # nargs None on a plain store action: exactly one value, but only if the
    # next token is not itself a flag.
    if i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
        return i + 2
    return i + 1


def _check_positional_choices(
    parser: argparse.ArgumentParser, path: list[str], supplied: list[str]
) -> list[str]:
    """Check documented positional values against declared argparse choices.

    Deliberately narrow: only when every positional on the parser takes exactly
    one value, so index alignment between declaration order and the supplied
    tokens is exact.
    """
    positionals = [
        a
        for a in parser._actions
        if not a.option_strings and not isinstance(a, argparse._SubParsersAction)
    ]
    if not positionals or any(p.nargs is not None for p in positionals):
        return []
    problems = []
    for action, tok in zip(positionals, supplied):
        if action.choices is None or _is_placeholder(tok):
            continue
        choices = [str(c) for c in action.choices]
        if tok not in choices:
            problems.append(
                f"invalid value {tok!r} for `{' '.join(path)}` positional "
                f"{action.dest!r} (choices: {', '.join(choices)})"
            )
    return problems


def _check_invocation(root: argparse.ArgumentParser, tokens: list[str]) -> list[str]:
    """Return human-readable problems with one `fluid ...` token list."""
    problems: list[str] = []
    parser = root
    path: list[str] = ["fluid"]

    i = 0
    # Global flags written before the subcommand are checked against the root.
    while i < len(tokens) and tokens[i].startswith("-") and len(tokens[i]) > 1:
        i = _consume_option(parser, tokens, i, path, problems)

    # Walk down nested subparsers as far as the tokens go.
    while i < len(tokens):
        sp = _subparsers_action(parser)
        if sp is None:
            break
        tok = tokens[i]
        if tok.startswith("-") or _is_placeholder(tok):
            break
        if tok not in sp.choices:
            # Only report a plain word. A path or a filename in this slot is a
            # positional argument for a parser whose subcommand is optional.
            if "/" not in tok and "." not in tok:
                problems.append(
                    f"unknown subcommand {tok!r} for `{' '.join(path)}` "
                    f"(choices: {', '.join(sorted(sp.choices))})"
                )
                # No parser to check the rest of the line against; reporting the
                # remaining flags against the parent would be three findings for
                # one defect.
                return problems
            break
        parser = sp.choices[tok]
        path.append(tok)
        i += 1

    positional_tokens: list[str] = []
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("-") and len(tok) > 1:
            i = _consume_option(parser, tokens, i, path, problems)
            continue
        positional_tokens.append(tok)
        i += 1

    problems.extend(_check_positional_choices(parser, path, positional_tokens))
    return problems


def _flag_oracle_exempt(rel: str, command: str, allowlist: set[str]) -> bool:
    """Match ``<path glob>`` or ``<path glob>::<invocation substring>``."""
    for entry in allowlist:
        page, _, invocation = entry.partition("::")
        if not fnmatch.fnmatch(rel, page.strip()):
            continue
        if not invocation.strip():
            return True
        if invocation.strip() in command:
            return True
    return False


def check_doc_flags(allowlist: set[str]) -> int:
    root = build_cli_parser()
    findings: list[str] = []
    scanned = 0

    for path in _iter_doc_files(DOCS_DIR):
        rel = str(path.relative_to(REPO_ROOT))
        # Release notes record the surface a past release shipped. The commands
        # in them were real at the time and the pages are never rewritten.
        if path.name.startswith("RELEASE_NOTES_"):
            continue
        for lineno, line in _iter_shell_lines(path):
            for segment in _segments(line):
                stripped = _PREFIX_RE.sub("", segment).strip()
                if not _INVOCATION_RE.match(stripped):
                    continue
                tokens = _tokenize(stripped[len("fluid") :])
                if not tokens:
                    continue
                scanned += 1
                command = "fluid " + " ".join(tokens)
                if _flag_oracle_exempt(rel, command, allowlist):
                    continue
                for problem in _check_invocation(root, tokens):
                    findings.append(f"  {rel}:{lineno}: {problem}\n      {command}")

    if findings:
        print(
            f"FAIL: {len(findings)} documented `fluid` invocation(s) do not match the "
            f"pinned CLI:\n"
            + "\n".join(findings)
            + "\n  Fix the page, or add an entry to "
            f"{ALLOWLIST_FILE.relative_to(REPO_ROOT)} (flag_oracle_ok) if the page "
            "documents a genuinely unreleased capability.",
            file=sys.stderr,
        )
        return 1
    print(f"OK: all {scanned} documented `fluid` invocations match the pinned CLI.")
    return 0


# ---------------------------------------------------------------------------
# Check 6: the version sweep
# ---------------------------------------------------------------------------

HISTORICAL_MARKER = "<!-- cli-version: historical -->"
HISTORICAL_FILE_MARKER = "<!-- cli-version: historical-file -->"

_V = r"[`'\"]?v?(\d+\.\d+\.\d+)"

# Only *baseline* claims - statements about the release a reader should be
# running right now. Historical phrasing ("GA since CLI v0.8.0", "new in CLI
# 0.8.9", "As of CLI 0.10.0, apply hooks ...") is deliberately not matched:
# those sentences are true and rewriting them would be wrong. See the module
# docstring for the marker that covers anything these patterns catch by
# accident.
_VERSION_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "install spec",
        # `[extras]` allowed: `data-product-forge[local]==0.18.1` is the common form.
        re.compile(r"data-product-forge(?:\[[^\]]*\])?==(\d+\.\d+\.\d+)"),
        "cli",
    ),
    (
        "current-release claim",
        re.compile(r"(?i)\bcurrent\s+(?:CLI\s+)?release\b\W{0,8}" + _V),
        "cli",
    ),
    (
        "documents-CLI claim",
        re.compile(r"(?i)\bdocuments\s+CLI\s+" + _V),
        "cli",
    ),
    (
        "pip install result",
        # Only on a line that also tells the reader to `pip install`.
        re.compile(r"(?i)(?=.*\bpip\s+install\b).*?\bgives\s+you\s+" + _V),
        "cli",
    ),
    (
        "fluid version box",
        # The rich box `fluid version` prints. A bare "Version: 0.7.5" (contract
        # schema output, no box character) must not match.
        re.compile(r"│\s*Version:\s*" + _V),
        "cli",
    ),
    (
        "docs baseline banner",
        re.compile(r"(?i)docs\s+baseline\W{0,4}\s*CLI\s*" + _V),
        "cli",
    ),
    (
        "baseline claim",
        re.compile(
            r"(?i)\b(?:tracks|tracking|verified\s+against|baseline|pinned\s+to|"
            r"ships\s+at)\b[^.\n]{0,40}?\bCLI\b[^.\n]{0,24}?" + _V
        ),
        "cli",
    ),
    (
        "CLI release bullet",
        # Tolerates words between "CLI release" and the version - the repo-root
        # README writes "Current CLI release documented here: `x.y.z`", which the
        # tighter form missed, letting it sit seven releases stale.
        re.compile(r"(?i)^\s*[-*]\s*(?:current\s+)?CLI\s+release\b[^.\n]{0,32}?" + _V),
        "cli",
    ),
    (
        "fluid --version banner",
        re.compile(r"(?i)FLUID\s+Forge\s+CLI\s+" + _V),
        "cli",
    ),
    (
        "contract fluidVersion",
        re.compile(r"""fluidVersion:\s*["']?(\d+\.\d+\.\d+(?:-preview(?:\.\d+)?)?)"""),
        "contract",
    ),
)


def _historical_lines(lines: list[str]) -> set[int]:
    """0-indexed line numbers exempted by a standalone historical marker."""
    exempt: set[int] = set()
    for idx, line in enumerate(lines):
        if line.strip() != HISTORICAL_MARKER:
            continue
        j = idx + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j >= len(lines):
            continue
        exempt.add(j)
        fence = _FENCE_RE.match(lines[j])
        if fence:
            char, length = fence.group(1)[0], len(fence.group(1))
            k = j + 1
            while k < len(lines):
                exempt.add(k)
                close = _FENCE_RE.match(lines[k])
                if close and close.group(1)[0] == char and len(close.group(1)) >= length:
                    break
                k += 1
    return exempt


def check_doc_versions(allowlist: set[str]) -> int:
    expected_cli = load_supported_version()
    bundled = bundled_schema_versions()
    if bundled is None:
        bundled = {
            v
            for v in (load_supported_contract_version(), load_quickstart_scaffold_version())
            if v
        }

    findings: list[str] = []
    for path in _iter_doc_files(DOCS_DIR):
        rel = str(path.relative_to(REPO_ROOT))
        if path.name.startswith("RELEASE_NOTES_"):
            continue
        if any(fnmatch.fnmatch(rel, entry) for entry in allowlist):
            continue
        text = path.read_text(encoding="utf-8")
        if HISTORICAL_FILE_MARKER in text:
            continue
        lines = text.splitlines()
        exempt = _historical_lines(lines)

        for idx, line in enumerate(lines):
            if idx in exempt or HISTORICAL_MARKER in line:
                continue
            # Two patterns can match the same claim ("**Docs Baseline:** CLI
            # `0.9.0`" is both a banner and a baseline claim). Report it once.
            seen: set[tuple[str, str]] = set()
            for label, pattern, kind in _VERSION_PATTERNS:
                for match in pattern.finditer(line):
                    found = match.group(1)
                    if (kind, found) in seen:
                        continue
                    seen.add((kind, found))
                    if kind == "cli":
                        if found == expected_cli:
                            continue
                        findings.append(
                            f"  {rel}:{idx + 1}: {label} says CLI {found}, pin is "
                            f"{expected_cli}\n      {line.strip()[:140]}"
                        )
                    else:
                        if found in bundled:
                            continue
                        findings.append(
                            f"  {rel}:{idx + 1}: {label} {found} is not bundled by the "
                            f"pinned CLI ({', '.join(sorted(bundled))})"
                            f"\n      {line.strip()[:140]}"
                        )

    if findings:
        print(
            f"FAIL: {len(findings)} version claim(s) contradict "
            f"{VERSION_FILE.relative_to(REPO_ROOT)}:\n"
            + "\n".join(findings)
            + f"\n  Update the page, or mark the line historical with "
            f"`{HISTORICAL_MARKER}` (scripts/check_cli_docs.py documents the "
            "three marker scopes).",
            file=sys.stderr,
        )
        return 1
    print(f"OK: every version claim in docs/ agrees with the pin (CLI {expected_cli}).")
    return 0


# ---------------------------------------------------------------------------
# RELEASE MARKER SWEEP
# ---------------------------------------------------------------------------
#
# A page that marks a change "unreleased" is making a claim about the world
# outside this repo, and it is the one claim nothing here could check: the
# release that contains the work ships in forge-cli, and the page keeps
# saying "unreleased" until somebody notices. An audit on 2026-10-26 found
# 152 such lines across 37 pages naming 14 pull requests, every one of them
# already shipped - the oldest in 0.20.0, eleven days earlier. A reader could
# not tell which documented behaviour their install has.
#
# So the sweep is the same shape as the version sweep above: a committed
# record of what the world looked like when a human last checked it
# (scripts/forge-cli-releases.json, the sibling of cli-version.json for this
# one fact), and a check that fails when the world has moved past it.
#
# Two halves, and the first needs no network:
#
#   1. EXACT. A marker naming a pull request that `releaseOfPr` maps to a
#      release fails, naming the file, the line and that release. This is the
#      half that would have caught all 152 lines.
#   2. FRESH. When a marker names a pull request the map does not know, the
#      claim is taken at face value - but only up to the release recorded in
#      `reviewedThroughRelease`. If forge-cli's own CHANGELOG.md shows a newer
#      release, the sweep fails: that release may well contain the work, and
#      nobody has looked. With no surviving markers there is nothing to go
#      stale, so this half stays quiet.
#
# A marker must name its pull request (`forge-cli/pull/<n>`), because a marker
# the sweep cannot resolve is a marker that cannot expire. Three structural
# exemptions keep the honest uses out of the results, so no path allowlist is
# needed: fenced code blocks (a page showing a `## [Unreleased]` changelog
# template), the word inside a link target (Apache Polaris publishes its
# in-development docs under /unreleased/), and RELEASE_NOTES_*.md, which the
# version sweep already excludes as a permanent record. Anything else is
# exempted line by line with the same `<!-- cli-version: historical -->`
# marker the version sweep uses, documented in the module docstring.
#
# In-process canaries run before the sweep and fail the check if the matcher
# stops working, because a matcher that silently stops matching reports a
# clean tree. They are in-process rather than a separate CI step on purpose: a
# separate step can be deleted while the gate keeps reporting green.

RELEASES_FILE = REPO_ROOT / "scripts" / "forge-cli-releases.json"

# "unreleased", "not yet in a release", "not yet on `main` or in a release".
# A heading "Not in a release yet" names no PR and is deliberately not matched.
_MARKER_WORD_RE = re.compile(
    r"(?i)\bunreleased\b|\bnot\s+yet\s+(?:in\s+a\s+release\b|on\s+[^.\n]{1,40}?\s+or\s+in\s+a\s+release\b)"
)
_MARKER_PR_RE = re.compile(r"forge-cli/pull/(\d+)")
_LINK_TARGET_RE = re.compile(r"\]\([^)\s]+\)")
_BARE_URL_RE = re.compile(r"https?://\S+")
_CHANGELOG_RELEASE_RE = re.compile(r"^##\s*\[?v?(\d+\.\d+\.\d+)\]?", re.M)
_RELEASE_COMMIT_RE = re.compile(r"^chore\(release\)[^\n]*?v?(\d+\.\d+\.\d+)")

# docs/ has 256 pages. A sweep that walked a handful of them inspected
# nothing, whatever it reported.
_MARKER_PAGE_FLOOR = 100


def _release_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _url_spans(line: str) -> list[tuple[int, int]]:
    """Character ranges of this line that are a link target or a bare URL."""
    spans = [m.span() for m in _LINK_TARGET_RE.finditer(line)]
    spans += [m.span() for m in _BARE_URL_RE.finditer(line)]
    return spans


def _enclosing_group(line: str, pos: int) -> tuple[int, int] | None:
    """The `(...)` group containing ``pos``, skipping nested markdown links."""
    depth = 0
    start = None
    for i in range(pos, -1, -1):
        char = line[i]
        if char == ")":
            depth += 1
        elif char == "(":
            if depth == 0:
                start = i
                break
            depth -= 1
    if start is None:
        return None
    depth = 0
    for j in range(start + 1, len(line)):
        char = line[j]
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                return start, j
            depth -= 1
    return None


def _adjacent_prs(line: str, hit: re.Match[str]) -> tuple[str, ...]:
    """PRs next to a marker phrase that sits outside any parenthesis.

    "not yet in a release ([forge-cli #1](...))" names its PR after the phrase;
    "([forge-cli #1](...)), not yet on `main` or in a release" names it before.
    """
    after = re.match(r"[\s,;:\u2014-]*\(", line[hit.end() :])
    if after:
        grp = _enclosing_group(line, hit.end() + after.end() - 1)
        if grp:
            found = _MARKER_PR_RE.findall(line[grp[0] : grp[1] + 1])
            if found:
                return tuple(sorted(set(found), key=int))
    before = [m for m in _MARKER_PR_RE.finditer(line[: hit.start()])]
    if before and hit.start() - before[-1].end() <= 60:
        return (before[-1].group(1),)
    return ()


@dataclass(frozen=True)
class Marker:
    """One `unreleased` claim a page makes, and the PRs it names."""

    rel: str
    line_no: int
    prs: tuple[str, ...]
    text: str


def find_markers(path: Path, rel: str) -> tuple[list[Marker], dict[str, int]]:
    """Every live `unreleased` claim in one page, plus why the rest were skipped."""
    skipped: dict[str, int] = {}

    def skip(reason: str) -> None:
        skipped[reason] = skipped.get(reason, 0) + 1

    if path.name.startswith("RELEASE_NOTES_"):
        text = path.read_text(encoding="utf-8")
        for _ in _MARKER_WORD_RE.finditer(text):
            skip("release notes")
        return [], skipped

    text = path.read_text(encoding="utf-8")
    if HISTORICAL_FILE_MARKER in text:
        for _ in _MARKER_WORD_RE.finditer(text):
            skip("historical file")
        return [], skipped

    lines = text.splitlines()
    exempt = _historical_lines(lines)
    markers: list[Marker] = []
    fence: tuple[str, int] | None = None
    for idx, line in enumerate(lines):
        opener = _FENCE_RE.match(line)
        if fence is not None:
            if opener and opener.group(1)[0] == fence[0] and len(opener.group(1)) >= fence[1]:
                fence = None
            for _ in _MARKER_WORD_RE.finditer(line):
                skip("fenced code")
            continue
        if opener and opener.group(1):
            fence = (opener.group(1)[0], len(opener.group(1)))
            for _ in _MARKER_WORD_RE.finditer(line):
                skip("fenced code")
            continue

        hits = list(_MARKER_WORD_RE.finditer(line))
        if not hits:
            continue
        if idx in exempt or HISTORICAL_MARKER in line:
            for _ in hits:
                skip("marked historical")
            continue
        urls = _url_spans(line)
        for hit in hits:
            if any(lo <= hit.start() < hi for lo, hi in urls):
                skip("inside a URL")
                continue
            group = _enclosing_group(line, hit.start())
            if group:
                scope = line[group[0] : group[1] + 1]
                prs = tuple(sorted(set(_MARKER_PR_RE.findall(scope)), key=int))
            else:
                # Outside any parenthesis, the marker names the PR beside it,
                # not every PR on the line: one line can carry a released
                # "(since 0.28.0, #837)" next to "not yet in a release (#881)".
                prs = _adjacent_prs(line, hit)
            if not prs:
                prs = tuple(sorted(set(_MARKER_PR_RE.findall(line)), key=int))
            markers.append(Marker(rel, idx + 1, prs, line.strip()))
    return markers, skipped


def load_releases() -> dict[str, Any]:
    try:
        data = json.loads(RELEASES_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(
            f"ERROR: {RELEASES_FILE.relative_to(REPO_ROOT)} is missing; "
            "the release-marker sweep needs it"
        )
    except json.JSONDecodeError as exc:
        sys.exit(f"ERROR: {RELEASES_FILE.relative_to(REPO_ROOT)} is not valid JSON: {exc}")
    for key in ("repo", "changelogUrl", "reviewedThroughRelease", "releaseOfPr"):
        if key not in data:
            sys.exit(f"ERROR: {RELEASES_FILE.relative_to(REPO_ROOT)} is missing '{key}'")
    return data


def changelog_releases(text: str) -> list[str]:
    """Release versions named by `## [x.y.z]` headings, newest first."""
    found = {m.group(1) for m in _CHANGELOG_RELEASE_RE.finditer(text)}
    return sorted(found, key=_release_key, reverse=True)


def _read_forge_changelog(explicit: str | None) -> tuple[str, str] | tuple[None, str]:
    """forge-cli's CHANGELOG.md text, and where it came from.

    A path beats a checkout beats the network, so CI can fetch it once and a
    maintainer with the repo beside this one needs no network at all. Only an
    absent source is tolerated; a source that is present but unreadable, or
    that names no release, is a failure - it is how a check stops checking.
    """
    candidates: list[tuple[str, Path]] = []
    if explicit:
        candidates.append(("--forge-cli-changelog", Path(explicit)))
    env_file = os.environ.get("FORGE_CLI_CHANGELOG")
    if env_file:
        candidates.append(("FORGE_CLI_CHANGELOG", Path(env_file)))
    env_repo = os.environ.get("FORGE_CLI_REPO")
    if env_repo:
        candidates.append(("FORGE_CLI_REPO", Path(env_repo) / "CHANGELOG.md"))
    for label, path in candidates:
        if not path.is_file():
            return None, f"{label} names {path}, which is not a file"
        return path.read_text(encoding="utf-8"), f"{label} ({path})"
    return None, "no forge-cli CHANGELOG.md was offered"


def check_release_markers(forge_changelog: str | None = None) -> int:
    canary_problems, canary_census = _marker_canaries()
    if canary_problems:
        print(
            "FAIL: the release-marker sweep's own canaries failed, so its "
            "result means nothing:\n" + "\n".join(f"  - {p}" for p in canary_problems),
            file=sys.stderr,
        )
        return 1

    releases = load_releases()
    released: dict[str, str] = {str(k): str(v) for k, v in releases["releaseOfPr"].items()}
    reviewed = str(releases["reviewedThroughRelease"])

    pages = 0
    markers: list[Marker] = []
    skipped: dict[str, int] = {}
    for path in _iter_doc_files(DOCS_DIR):
        pages += 1
        found, page_skipped = find_markers(path, str(path.relative_to(REPO_ROOT)))
        markers.extend(found)
        for reason, count in page_skipped.items():
            skipped[reason] = skipped.get(reason, 0) + count

    if pages < _MARKER_PAGE_FLOOR:
        print(
            f"FAIL: the release-marker sweep walked {pages} pages, fewer than the "
            f"{_MARKER_PAGE_FLOOR} this tree has; it inspected nothing.",
            file=sys.stderr,
        )
        return 1

    stale: list[str] = []
    unresolvable: list[str] = []
    pending: list[Marker] = []
    for marker in markers:
        shipped = sorted(
            {released[pr] for pr in marker.prs if pr in released}, key=_release_key
        )
        if shipped:
            prs = ", ".join(
                f"forge-cli #{pr} ({released[pr]})" for pr in marker.prs if pr in released
            )
            stale.append(
                f"  {marker.rel}:{marker.line_no}: calls {prs} unreleased, but "
                f"{shipped[0]} contains it\n      {marker.text[:140]}"
            )
        elif not marker.prs:
            unresolvable.append(
                f"  {marker.rel}:{marker.line_no}: says unreleased but names no "
                f"forge-cli pull request, so nothing can tell when it expires"
                f"\n      {marker.text[:140]}"
            )
        else:
            pending.append(marker)

    rc = 0
    if stale:
        print(
            f"FAIL: {len(stale)} page line(s) call a forge-cli pull request "
            "unreleased that a release already contains:\n"
            + "\n".join(stale)
            + "\n  Replace the marker with the release, in this repo's own form: "
            "`*(since 0.20.0, [forge-cli #714](<url>))*`.",
            file=sys.stderr,
        )
        rc = 1
    if unresolvable:
        print(
            f"FAIL: {len(unresolvable)} page line(s) claim something is unreleased "
            "without naming the pull request:\n"
            + "\n".join(unresolvable)
            + "\n  Link the pull request (https://github.com/"
            f"{releases['repo']}/pull/<n>), or, if the line is not such a claim, "
            f"mark it `{HISTORICAL_MARKER}`.",
            file=sys.stderr,
        )
        rc = 1

    changelog, source = _read_forge_changelog(forge_changelog)
    newest = None
    if changelog is not None:
        found = changelog_releases(changelog)
        if not found:
            print(
                f"FAIL: the forge-cli CHANGELOG.md from {source} names no "
                "`## [x.y.z]` release, so the freshness half cannot run.",
                file=sys.stderr,
            )
            return 1
        newest = found[0]

    if pending:
        if newest is None:
            print(
                f"FAIL: {len(pending)} page line(s) still call a pull request "
                f"unreleased, and {source}, so the claim cannot be checked:\n"
                + "\n".join(
                    f"  {m.rel}:{m.line_no}: forge-cli "
                    + ", ".join(f"#{pr}" for pr in m.prs)
                    for m in pending
                )
                + "\n  Pass --forge-cli-changelog <file>, or set FORGE_CLI_REPO to a "
                "forge-cli checkout.",
                file=sys.stderr,
            )
            return 1
        if _release_key(newest) > _release_key(reviewed):
            print(
                f"FAIL: forge-cli has released {newest} since these markers were "
                f"checked against {reviewed}, and {len(pending)} page line(s) still "
                "call a pull request unreleased:\n"
                + "\n".join(
                    f"  {m.rel}:{m.line_no}: forge-cli "
                    + ", ".join(f"#{pr}" for pr in m.prs)
                    for m in pending
                )
                + "\n  Re-check each against forge-cli's CHANGELOG.md, then "
                "`python scripts/check_cli_docs.py --refresh-releases <forge-cli checkout>`.",
                file=sys.stderr,
            )
            return 1

    census = ", ".join(f"{count} {reason}" for reason, count in sorted(skipped.items()))
    if rc == 0:
        print(
            f"OK: no page calls a released forge-cli pull request unreleased "
            f"({pages} pages, {len(markers)} live marker(s), {len(pending)} still "
            f"pending; skipped: {census or 'none'}; "
            f"canaries: {canary_census}; forge-cli newest release "
            f"{newest or 'not offered'}, reviewed through {reviewed})."
        )
    return rc


def _version_canaries() -> list[str]:
    """Self-checks for the version sweep: each pattern must still match its sample.

    Negatives are the historical phrasings and contract-schema output the sweep
    must leave alone.
    """
    positives = {
        "install spec": 'pip install "data-product-forge[local]==0.18.1"',
        "current-release claim": "::: tip Current release \u2014 `0.18.1`, schema **0.7.5**",
        "documents-CLI claim": "This site documents CLI `0.26.0`",
        "pip install result": "`pip install data-product-forge` gives you `0.18.1`",
        "fluid version box": "\u2502 Version: 0.18.1",
    }
    patterns = {label: pat for label, pat, _ in _VERSION_PATTERNS}
    problems: list[str] = []
    for label, sample in positives.items():
        m = patterns[label].search(sample)
        if not m or not m.group(1):
            problems.append(f"version pattern '{label}' no longer matches {sample!r}")
    for sample in (
        "Version: 0.7.5",
        "since 0.18.1",
        "fixed in 0.18.2",
        "new in CLI 0.8.9",
        "gives you 0.18.1",  # no `pip install` on the line
    ):
        for label, pat, _ in _VERSION_PATTERNS:
            if pat.search(sample):
                problems.append(f"version pattern '{label}' wrongly matches {sample!r}")
    return problems


def _marker_canaries() -> tuple[list[str], str]:
    """Run the matcher over a synthetic tree whose verdicts are known.

    Every case here is one the real tree holds, or held before this check
    existed: a shipped marker in each of the two phrasings the pages use, two
    on one line, a marker inside a fenced changelog template, the word inside
    a link target, a line turned off with the historical marker, and a claim
    naming no pull request.
    """
    pull = "https://github.com/Agenticstiger/forge-cli/pull"
    page = "\n".join(
        [
            "# Canary",
            "",
            f"*([forge-cli #714]({pull}/714), unreleased)* trailing form.",
            f"*(unreleased, [forge-cli #714]({pull}/714))* leading form.",
            f"| a ([forge-cli #707]({pull}/707), unreleased) and "
            f"([forge-cli #715]({pull}/715), unreleased; see x) |",
            f"See [Identity Providers]({pull}/../in-dev/unreleased/idp.md) upstream.",
            f"*([forge-cli #714]({pull}/714), unreleased)* "
            f"{HISTORICAL_MARKER}",
            "This behaviour is unreleased.",
            f"*On forge-cli `main`, not yet in a release ([forge-cli #861]({pull}/861)).*",
            f"*([forge-cli #864]({pull}/864)), not yet on `main` or in a release.*",
            f"*(since 0.28.0, [forge-cli #837]({pull}/837))* x. "
            f"*On forge-cli `main`, not yet in a release ([forge-cli #881]({pull}/881)).*",
            "## Not in a release yet",
            "",
            "```markdown",
            "## [Unreleased]",
            "```",
            "",
        ]
    )
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "canary.md").write_text(page, encoding="utf-8")
        (root / "RELEASE_NOTES_0.0.1.md").write_text(
            "Work that was unreleased at the time.\n", encoding="utf-8"
        )
        markers, skipped = find_markers(root / "canary.md", "canary.md")
        notes, notes_skipped = find_markers(
            root / "RELEASE_NOTES_0.0.1.md", "RELEASE_NOTES_0.0.1.md"
        )

    got = sorted((m.line_no, m.prs) for m in markers)
    want = [
        (3, ("714",)), (4, ("714",)), (5, ("707",)), (5, ("715",)), (8, ()),
        (9, ("861",)), (10, ("864",)), (11, ("881",)),
    ]
    if got != want:
        problems.append(f"matcher found {got}, expected {want}")
    if skipped.get("fenced code") != 1:
        problems.append(f"fenced-code exemption counted {skipped.get('fenced code')}, expected 1")
    if skipped.get("inside a URL") != 1:
        problems.append(f"URL exemption counted {skipped.get('inside a URL')}, expected 1")
    if skipped.get("marked historical") != 1:
        problems.append(
            f"historical exemption counted {skipped.get('marked historical')}, expected 1"
        )
    if notes or notes_skipped.get("release notes") != 1:
        problems.append(f"RELEASE_NOTES_ page gave {notes} / {notes_skipped}, expected 0 / 1")

    problems.extend(_version_canaries())

    releases = changelog_releases(
        "## [Unreleased]\n\n## [0.22.0] — 2026-10-22\n\n## [0.9.0] - 2026-06-25\n"
    )
    if releases != ["0.22.0", "0.9.0"]:
        problems.append(f"changelog parser gave {releases}, expected ['0.22.0', '0.9.0']")

    return problems, (
        f"{len(markers)} markers and {sum(skipped.values()) + 1} exemptions over "
        f"{len(want)} expected cases"
    )


def refresh_releases(checkout: str, ref: str = "origin/main") -> int:
    """Rebuild scripts/forge-cli-releases.json from a forge-cli checkout.

    Ancestry, never dates: #725 merged on 2026-10-19 and 0.21.0 was cut on
    2026-10-19, so a date comparison has to guess and git does not.
    """
    repo = Path(checkout)
    if not (repo / ".git").exists():
        sys.exit(f"ERROR: {repo} is not a git checkout of forge-cli")

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            sys.exit(
                f"ERROR: git {' '.join(args)} failed in {repo}: {result.stderr.strip()}"
            )
        return result.stdout

    changelog = git("show", f"{ref}:CHANGELOG.md")
    versions = changelog_releases(changelog)
    if not versions:
        sys.exit(f"ERROR: {ref}:CHANGELOG.md in {repo} names no `## [x.y.z]` release")

    release_commits: list[tuple[str, str]] = []
    for line in git(
        "log", ref, "--first-parent", "--format=%H|%s", "--grep=^chore(release)"
    ).splitlines():
        sha, _, subject = line.partition("|")
        match = _RELEASE_COMMIT_RE.match(subject)
        if match and match.group(1) in set(versions):
            release_commits.append((match.group(1), sha))
    # 0.24.0-0.26.0 were not cut by a `chore(release)` commit: 0.24.0 and 0.25.0
    # were tagged on ordinary feature/fix commits and 0.26.0 on
    # `release: cut v0.26.0 changelog entry`. For a changelog release the subject
    # rule did not find, the tag `v<version>` is the release; accept it only when
    # it sits on the ref's first-parent line, like every other release commit.
    found = {version for version, _ in release_commits}
    first_parent = set(git("log", ref, "--first-parent", "--format=%H").split())
    for version in versions:
        if version in found:
            continue
        probe = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"v{version}^{{commit}}"],
            capture_output=True,
            text=True,
            check=False,
        )
        tagged = probe.stdout.strip()
        if probe.returncode == 0 and tagged in first_parent:
            release_commits.append((version, tagged))
    release_commits.sort(key=lambda item: _release_key(item[0]))
    if not release_commits:
        sys.exit(f"ERROR: found no `chore(release)` commit on {ref} in {repo}")

    data = load_releases()
    wanted = set(data["releaseOfPr"])
    for path in _iter_doc_files(DOCS_DIR):
        markers, _ = find_markers(path, str(path.relative_to(REPO_ROOT)))
        for marker in markers:
            wanted.update(marker.prs)

    resolved: dict[str, str] = {}
    unresolved: list[str] = []
    for pr in sorted(wanted, key=int):
        shas = git(
            "log", ref, "--first-parent", "--format=%H", f"--grep=(#{pr})$"
        ).split()
        if not shas:
            unresolved.append(f"#{pr}: no merge commit on {ref}")
            continue
        for version, release_sha in release_commits:
            check = subprocess.run(
                ["git", "-C", str(repo), "merge-base", "--is-ancestor", shas[0], release_sha],
                capture_output=True,
                text=True,
                check=False,
            )
            if check.returncode == 0:
                resolved[pr] = version
                break
        else:
            unresolved.append(f"#{pr}: merged, in no release on {ref} yet")

    kept: list[str] = []
    for pr, version in data["releaseOfPr"].items():
        if str(pr) not in resolved:
            # Dropping it would quietly weaken the check: a page could call that
            # pull request unreleased again and nothing would fail.
            resolved[str(pr)] = str(version)
            kept.append(f"#{pr}: kept {version} from the existing file")
    unresolved = [line for line in unresolved if not any(line.startswith(k.split(':')[0] + ':') for k in kept)]
    unresolved += kept
    data["releaseOfPr"] = dict(sorted(resolved.items(), key=lambda item: int(item[0])))
    data["reviewedThroughRelease"] = release_commits[-1][0]
    RELEASES_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {RELEASES_FILE.relative_to(REPO_ROOT)}: {len(resolved)} pull "
        f"request(s) mapped, reviewed through {data['reviewedThroughRelease']} "
        f"(from {ref} in {repo})."
    )
    for line in unresolved:
        print(f"  left unmapped - {line}")
    return 0


# ---------------------------------------------------------------------------
# Drivers
# ---------------------------------------------------------------------------


def check_docs_coverage(allowlist: dict[str, set[str]]) -> int:
    rc = 0
    cli_commands = list_cli_subcommands()
    doc_pages = list_doc_pages()

    missing_docs = {
        name
        for name in cli_commands - doc_pages
        if not _allowed_doc_page(name, allowlist["undocumented_ok"])
    }
    orphan_docs = {
        key
        for key in doc_pages - cli_commands
        if not _allowed_doc_page(key, allowlist["docs_only_ok"])
    }

    if missing_docs:
        rc = 1
        print(
            "FAIL: the following CLI commands have no docs/cli/<name>.md page:\n"
            + "\n".join(f"  - {name}" for name in sorted(missing_docs))
            + "\n  Either add a doc page or list the command in "
            f"{ALLOWLIST_FILE.relative_to(REPO_ROOT)} (undocumented_ok)."
        )
    if orphan_docs:
        rc = 1
        print(
            "FAIL: the following doc pages have no matching CLI command:\n"
            + "\n".join(f"  - {key}.md" for key in sorted(orphan_docs))
            + "\n  Either delete the page or list the path in "
            f"{ALLOWLIST_FILE.relative_to(REPO_ROOT)} (docs_only_ok)."
        )
    if rc == 0:
        print(
            f"OK: all {len(cli_commands)} CLI subcommands are documented "
            f"(docs/cli/ has {len(doc_pages)} pages, subdirectories included)."
        )
    return rc


# ---------------------------------------------------------------------------
# Check: the releases page, the upgrade sections and the companion pins
# ---------------------------------------------------------------------------

# Releases before this one are listed with gaps (several were never published
# or never got a page), so the completeness checks start here. From 0.30.0 on,
# every release has a row in docs/releases.md and a "Changes in" section in
# docs/upgrading.md.
FIRST_TRACKED_RELEASE = "0.30.0"

RELEASES_PAGE = DOCS_DIR / "releases.md"
UPGRADING_PAGE = DOCS_DIR / "upgrading.md"

_RELEASE_ROW_RE = re.compile(r"^\|\s*\[`(\d+\.\d+\.\d+)`\]", re.M)
_CHANGES_HEADING_RE = re.compile(r"^##\s+Changes in\s+(.+?)\s*$", re.M)
_PLAIN_VERSION_RE = re.compile(r"\d+\.\d+\.\d+")

# The two companion packages whose pins live in cli-version.json, as
# (JSON key stem, PyPI name). The pinned CLI declares what range of each it
# accepts, and the pins must sit inside that range.
COMPANIONS = (
    ("Sdk", "data-product-forge-sdk"),
    ("CustomScaffold", "data-product-forge-custom-scaffold"),
)


def release_page_problems(
    releases_text: str,
    upgrading_text: str,
    changelog_versions: list[str] | None,
    supported: str,
) -> list[str]:
    """What is wrong with the releases table and the upgrade sections.

    Pure: takes the page texts and the release list, returns messages. The
    release list is the one the marker sweep already reads (the `## [x.y.z]`
    headings of forge-cli's CHANGELOG.md); None means it was not offered, and
    only the half that needs no list runs.
    """
    problems: list[str] = []
    floor = _release_key(FIRST_TRACKED_RELEASE)

    rows = _RELEASE_ROW_RE.findall(releases_text)
    if not rows:
        problems.append(
            "docs/releases.md has no release rows, so nothing can be checked. "
            "Each row starts `| [`x.y.z`](...) | date | what changed |`."
        )
    else:
        if rows[0] != supported:
            problems.append(
                f"docs/releases.md lists {rows[0]} as its newest row, but "
                f"supportedCliVersion is {supported}. Add the {supported} row at the top "
                "of the table (or fix the pin in docs/.vuepress/cli-version.json)."
            )
        newest_row = max(rows, key=_release_key)
        if newest_row != rows[0]:
            problems.append(
                f"docs/releases.md has {newest_row} below {rows[0]}: keep the table "
                "newest first."
            )

    sections: set[str] = set()
    for heading in _CHANGES_HEADING_RE.findall(upgrading_text):
        sections.update(_PLAIN_VERSION_RE.findall(heading))

    if changelog_versions is not None:
        tracked = [v for v in changelog_versions if _release_key(v) >= floor]
        for version in tracked:
            if version not in rows:
                problems.append(
                    f"docs/releases.md has no row for forge-cli {version}. Add "
                    f"`| [`{version}`](./upgrading.md#changes-in-{version.replace('.', '-')}) "
                    "| YYYY-MM-DD | one sentence |` from the CHANGELOG.md section of that "
                    "version, newest first."
                )
            if version not in sections:
                problems.append(
                    f"docs/upgrading.md has no `## Changes in {version}` section. Write "
                    f"one from the [{version}] section of forge-cli's CHANGELOG.md, in "
                    "version order, and add the version to the 'You run' table."
                )
    else:
        # No release list: the supported version is the one release every page
        # must at least cover.
        if _release_key(supported) >= floor and supported not in sections:
            problems.append(
                f"docs/upgrading.md has no `## Changes in {supported}` section. Write one "
                "from forge-cli's CHANGELOG.md."
            )
    return problems


def check_release_pages(forge_changelog: str | None = None) -> int:
    supported = load_supported_version()
    changelog, source = _read_forge_changelog(forge_changelog)
    versions: list[str] | None = None
    if changelog is not None:
        versions = changelog_releases(changelog)
        if not versions:
            print(
                f"FAIL: the forge-cli CHANGELOG.md from {source} names no `## [x.y.z]` "
                "release, so the releases table cannot be checked.",
                file=sys.stderr,
            )
            return 1
    problems = release_page_problems(
        RELEASES_PAGE.read_text(encoding="utf-8"),
        UPGRADING_PAGE.read_text(encoding="utf-8"),
        versions,
        supported,
    )
    if problems:
        print(
            f"FAIL: {len(problems)} problem(s) with docs/releases.md or docs/upgrading.md:\n"
            + "\n".join(f"  - {p}" for p in problems),
            file=sys.stderr,
        )
        return 1
    if versions is None:
        print(
            f"OK: docs/releases.md and docs/upgrading.md cover {supported}; the full "
            f"release list was not checked, because {source}."
        )
    else:
        tracked = [v for v in versions if _release_key(v) >= _release_key(FIRST_TRACKED_RELEASE)]
        print(
            f"OK: docs/releases.md has a row, and docs/upgrading.md a section, for each "
            f"of the {len(tracked)} forge-cli release(s) from {FIRST_TRACKED_RELEASE} "
            f"to {versions[0]}; the newest row is {supported}."
        )
    return 0


def _companion_requirements(dist: str, name: str) -> list[Any]:
    """Every requirement the installed CLI declares on `name` (one per extra)."""
    from importlib.metadata import PackageNotFoundError, requires

    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    try:
        declared = requires(dist) or []
    except PackageNotFoundError:
        return []
    out = []
    for line in declared:
        req = Requirement(line)
        if canonicalize_name(req.name) == canonicalize_name(name):
            out.append(req)
    return out


def companion_pin_problems(data: dict[str, Any], requirements: dict[str, list[Any]]) -> list[str]:
    """Pins in cli-version.json against what the pinned CLI declares.

    `requirements` maps a PyPI name to the requirements the CLI declares on it.
    """
    from packaging.specifiers import InvalidSpecifier, SpecifierSet
    from packaging.version import InvalidVersion, Version

    problems: list[str] = []
    cli = data.get("supportedCliVersion")
    for stem, name in COMPANIONS:
        version_key = f"supported{stem}Version"
        spec_key = f"supported{stem}InstallSpec"
        raw_version = data.get(version_key)
        raw_spec = data.get(spec_key)
        if not raw_version or not raw_spec:
            problems.append(f"cli-version.json is missing '{version_key}' or '{spec_key}'.")
            continue
        try:
            pinned = Version(str(raw_version))
        except InvalidVersion:
            problems.append(f"cli-version.json {version_key}={raw_version!r} is not a version.")
            continue
        # The install spec a page tells readers to use must admit the pinned version.
        spec_text = str(raw_spec).replace(name, "", 1).strip()
        try:
            if pinned not in SpecifierSet(spec_text):
                problems.append(
                    f"cli-version.json {version_key}={raw_version} is outside its own "
                    f"{spec_key}={raw_spec!r}. Make the two agree."
                )
        except InvalidSpecifier:
            problems.append(f"cli-version.json {spec_key}={raw_spec!r} is not a requirement.")
        declared = requirements.get(name, [])
        if not declared:
            problems.append(
                f"the pinned CLI {cli} declares no requirement on {name}, so "
                f"{version_key} cannot be checked. Remove the pin, or fix the CLI install."
            )
            continue
        for req in declared:
            if not req.specifier.contains(pinned, prereleases=True):
                extra = f" (extra {req.marker})" if req.marker else ""
                problems.append(
                    f"cli-version.json {version_key}={raw_version} does not satisfy "
                    f"{req.name}{req.specifier} that forge-cli {cli} declares{extra}. Move "
                    f"{version_key} and {spec_key} to a release inside that range, and update "
                    f"every page that quotes the old one."
                )
            try:
                spec_set = SpecifierSet(spec_text)
            except InvalidSpecifier:
                continue
            # A spec wider than the CLI's would let a reader install a version
            # the CLI refuses; compare the floor, which is what drifts.
            floors = [x.version for x in req.specifier if x.operator in (">=", ">")]
            spec_floors = [x.version for x in spec_set if x.operator in (">=", ">")]
            if floors and spec_floors:
                if max(Version(v) for v in spec_floors) < max(Version(v) for v in floors):
                    problems.append(
                        f"cli-version.json {spec_key}={raw_spec!r} allows a version below "
                        f"the {max(floors, key=Version)} that forge-cli {cli} requires. Raise "
                        "its lower bound."
                    )
    return problems


def check_companion_pins() -> int:
    try:
        import packaging  # noqa: F401
    except ImportError:
        print(
            "FAIL: the companion-pin check needs the `packaging` library "
            "(`pip install packaging`; it ships with pip).",
            file=sys.stderr,
        )
        return 1
    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    requirements = {name: _companion_requirements("data-product-forge", name) for _, name in COMPANIONS}
    problems = companion_pin_problems(data, requirements)
    if problems:
        print(
            f"FAIL: {len(problems)} companion pin problem(s) in docs/.vuepress/cli-version.json:\n"
            + "\n".join(f"  - {p}" for p in problems),
            file=sys.stderr,
        )
        return 1
    print(
        "OK: the SDK and custom-scaffold pins satisfy what the pinned CLI declares ("
        + "; ".join(
            f"{name} {data[f'supported{stem}Version']}"
            for stem, name in COMPANIONS
        )
        + ")."
    )
    return 0


def check_full(forge_changelog: str | None = None) -> int:
    allowlist = load_allowlist()
    rc = check_version_only()
    if check_docs_coverage(allowlist) != 0:
        rc = 1
    if check_scaffold_version() != 0:
        rc = 1
    if check_pins_against_cli() != 0:
        rc = 1
    if check_doc_flags(allowlist["flag_oracle_ok"]) != 0:
        rc = 1
    if check_doc_versions(allowlist["version_sweep_ok"]) != 0:
        rc = 1
    if check_release_markers(forge_changelog) != 0:
        rc = 1
    if check_release_pages(forge_changelog) != 0:
        rc = 1
    if check_companion_pins() != 0:
        rc = 1
    return rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check forge_docs against the pinned fluid CLI."
    )
    parser.add_argument(
        "--version-only",
        action="store_true",
        help="Only check the installed CLI version against the pinned value.",
    )
    parser.add_argument(
        "--scaffold-only",
        action="store_true",
        help="Only check that `fluid init --quickstart` emits the pinned fluidVersion.",
    )
    parser.add_argument(
        "--flags-only",
        action="store_true",
        help="Only run the fence-flag oracle over docs/**/*.md.",
    )
    parser.add_argument(
        "--versions-only",
        action="store_true",
        help="Only run the version sweep over docs/**/*.md.",
    )
    parser.add_argument(
        "--markers-only",
        action="store_true",
        help="Only run the release-marker sweep over docs/**/*.md.",
    )
    parser.add_argument(
        "--releases-only",
        action="store_true",
        help="Only check docs/releases.md and docs/upgrading.md cover every release.",
    )
    parser.add_argument(
        "--companions-only",
        action="store_true",
        help="Only check the SDK and custom-scaffold pins against the pinned CLI.",
    )
    parser.add_argument(
        "--forge-cli-changelog",
        metavar="FILE",
        help=(
            "forge-cli's CHANGELOG.md, for the release-marker sweep. Also read "
            "from FORGE_CLI_CHANGELOG, or CHANGELOG.md inside FORGE_CLI_REPO."
        ),
    )
    parser.add_argument(
        "--refresh-releases",
        metavar="FORGE_CLI_CHECKOUT",
        help=(
            "Rebuild scripts/forge-cli-releases.json from a forge-cli git "
            "checkout and exit. Writes the file; runs no other check."
        ),
    )
    parser.add_argument(
        "--refresh-ref",
        default="origin/main",
        metavar="REF",
        help="The forge-cli ref --refresh-releases reads (default: origin/main).",
    )
    args = parser.parse_args(argv)

    if args.refresh_releases:
        return refresh_releases(args.refresh_releases, args.refresh_ref)

    if args.version_only:
        return check_version_only()
    if args.scaffold_only:
        return check_scaffold_version()
    if args.flags_only:
        return check_doc_flags(load_allowlist()["flag_oracle_ok"])
    if args.versions_only:
        return check_doc_versions(load_allowlist()["version_sweep_ok"])
    if args.markers_only:
        return check_release_markers(args.forge_cli_changelog)
    if args.releases_only:
        return check_release_pages(args.forge_cli_changelog)
    if args.companions_only:
        return check_companion_pins()
    return check_full(args.forge_cli_changelog)


if __name__ == "__main__":
    raise SystemExit(main())
