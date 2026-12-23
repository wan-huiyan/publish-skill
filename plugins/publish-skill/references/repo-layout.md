# Repo layout

Folder layout and manifest templates.

## Step 2: Create Repo Structure

Use Pattern B for new repos, even with one skill (see `house-style.md`). Both patterns load.

### Pattern B (DEFAULT) — multi-skill plugin

```
plugin-name/                            # ← repo root (becomes the marketplace)
├── .claude-plugin/
│   └── marketplace.json               # ← MUST be inside .claude-plugin/
├── plugins/
│   └── plugin-name/                   # ← THE single plugin (same name as repo, by convention)
│       ├── .claude-plugin/
│       │   └── plugin.json            # ← plugin manifest INSIDE plugins/<name>/.claude-plugin/
│       └── skills/
│           ├── skill-1/
│           │   ├── SKILL.md           # ← skill at plugins/<plugin>/skills/<skill>/SKILL.md
│           │   ├── scripts/           # ← skill-specific files alongside SKILL.md
│           │   └── references/
│           ├── skill-2/SKILL.md
│           └── ...
├── docs/                              # ← repo-level (screenshots, case studies)
├── tests/                             # ← repo-level
├── README.md                          # ← repo-level
├── LICENSE                            # ← MIT (see "Why MIT" below)
└── package.json                       # ← optional
```

For a single-skill publication, use this same shape with one entry under `skills/`. Don't collapse to Pattern A — keep room to grow.

### Pattern A (LEGACY — reference only) — 1 skill = 1 plugin

Old shape, used by `dashboard-audit-toolkit`. Documented here so you can read existing repos in this layout, but **do not produce new publishes in this shape**:

```
skill-name/                          # ← repo root (becomes the marketplace)
├── .claude-plugin/
│   └── marketplace.json            # ← lists each skill as a separate plugin entry
├── plugins/
│   └── skill-name/                 # ← each plugin in its own subdirectory
│       ├── .claude-plugin/
│       │   └── plugin.json         # ← plugin manifest INSIDE plugins/<name>/.claude-plugin/
│       ├── SKILL.md                # ← canonical plugin skill location (NO skills/ wrapper)
│       ├── hooks/                  # ← plugin-specific hooks (if applicable)
│       │   └── {hook-name}.sh
│       └── references/             # ← files referenced by SKILL.md
├── docs/                           # ← repo-level (screenshots, case studies)
│   ├── demo-{name}.html
│   └── demo-{name}.png
├── tests/                          # ← repo-level (manifest consistency, etc.)
├── README.md                       # ← repo-level (GitHub browsers see this)
├── LICENSE                         # ← MIT (see "Why MIT" below)
└── package.json                    # ← optional, for npm-based tests
```

When publishing additional skills under a Pattern B plugin, just add another directory under `skills/` and update the README's plugin table — no marketplace or manifest changes needed beyond bumping `version` in `plugin.json`.

> **README link-path gotcha when migrating Pattern A → Pattern B (or starting Pattern B from a Pattern A draft):** the per-skill links in your README must point at `plugins/<plugin>/skills/<skill>/`, NOT `plugins/<skill>/`. If you wrote the README expecting the older one-skill-per-plugin shape and then moved skills under `plugins/<plugin>/skills/`, every per-skill link will 404 on GitHub with "Error loading page" while everything still installs correctly via `claude plugin install`. Verify with: `python3 -c "import re,pathlib; [print('✗',l) for l in re.findall(r'\(plugins/[^)]+\)', pathlib.Path('README.md').read_text()) if not pathlib.Path(l.strip('()')).exists()]"` from the marketplace root.

**Why MIT?** The usual licence for Claude Code skills. Apache 2.0 if patent protection matters; avoid GPL.

**Key rules** (verified against the Claude Code docs at
https://code.claude.com/docs/en/plugin-marketplaces):

1. `marketplace.json` lives at `.claude-plugin/marketplace.json`, not at the repo root.
2. Each plugin lives in `plugins/<plugin-name>/`, so it has its own folder to be copied into the
   cache on install.
3. `source` in marketplace.json starts with `./` and names that folder.
4. The plugin's manifest is `plugins/<plugin-name>/.claude-plugin/plugin.json`.
5. SKILL.md is at `plugins/<plugin-name>/skills/<skill-name>/SKILL.md` (Pattern B) or
   `plugins/<plugin-name>/SKILL.md` (one-skill repos already published that way). Keep one copy:
   a second SKILL.md at the repo root goes stale and is not the one an install loads.

**plugin.json template** (place at `plugins/{skill-name}/.claude-plugin/plugin.json`):
```json
{
  "name": "{skill-name}",
  "description": "{from SKILL.md frontmatter}",
  "version": "{version}",
  "author": { "name": "{user's name}" },
  "repository": "https://github.com/{username}/{skill-name}",
  "license": "MIT",
  "keywords": ["{domain-tags}"]
}
```

**marketplace.json template** (place at `.claude-plugin/marketplace.json` — NOT the repo root):
```json
{
  "$schema": "https://anthropic.com/claude-code/marketplace.schema.json",
  "name": "{username}-{skill-name}",
  "description": "{one-line marketplace description — required by validators}",
  "owner": { "name": "{user's name}" },
  "plugins": [{
    "name": "{skill-name}",
    "source": "./plugins/{skill-name}",
    "description": "{one-line plugin description}",
    "version": "{version}"
  }]
}
```

**CRITICAL — distinguishing names:**

- **Plugin name** (`plugins[0].name`): what users type in the install command, e.g. `skill-name`.
  Must match the `name` field in `plugin.json`.
- **Marketplace name** (top-level `name`): the marketplace identifier, e.g. `{username}-{skill-name}`.
  Can be owner-prefixed to avoid collisions across users publishing plugins with the same name.
- Users install with: `/plugin install {skill-name}@{username}-{skill-name}` — note the `@` separator.

The two names are DIFFERENT. A common mistake is to make them identical or to assume the
install command takes just the marketplace name — both fail.

### Verify the layout locally BEFORE pushing (still Step 2)

After creating the files, verify the install flow works locally before publishing. This
catches the layout bugs in `install-failures.md`. `scripts/check_repo.py` does the same
without touching your own config; the manual steps are:

```bash
# 1. Verify marketplace.json is in .claude-plugin/ (NOT repo root)
test -f .claude-plugin/marketplace.json && echo "✓ marketplace.json in right place" || echo "✗ WRONG PATH"

# 2. Verify plugin.json is inside plugins/<name>/.claude-plugin/
test -f plugins/{skill-name}/.claude-plugin/plugin.json && echo "✓ plugin.json in right place" || echo "✗ WRONG PATH"

# 3. Verify source path in marketplace.json starts with ./plugins/
grep '"source"' .claude-plugin/marketplace.json  # should show "./plugins/{skill-name}", never "." or "./"

# 4. Locally test the marketplace add (requires a committed working tree on a local path)
claude plugin marketplace add ./

# 5. Verify it actually registered
cat ~/.claude/plugins/known_marketplaces.json | grep {marketplace-name}
# If nothing appears, the marketplace add silently failed — the layout is wrong

# 6. Clean up the local test marketplace before pushing
claude plugin marketplace remove {marketplace-name}
```

Alternatively, validate via the built-in CLI (faster, no side effects):

```bash
claude plugin validate .
# or inside a Claude Code session:
# /plugin validate .
```

Do NOT skip this step. The three layout bugs below all pass git/GitHub syntactically but
fail at install, or install without loading anything (see `install-failures.md`).
