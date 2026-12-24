# Install failures

Symptoms, causes and fixes for `claude plugin` installs.

### Common failure modes (learned the hard way)

These are the three bug layers that v1.x of this skill produced. If you follow the v2.0.0
layout above, you will avoid all of them. If you inherit a v1.x skill repo, expect to hit
them in sequence.

**Layer 1: Deprecated install command in README** — v1.x READMEs sometimes showed
`claude skill install <owner/repo>`. This command DOES NOT EXIST; the deprecated form was
`claude install skill` which was removed. Users get "command not found" or confusing errors.
Fix: always use the two-step flow `claude plugin marketplace add <owner/repo>` then
`claude plugin install <plugin-name>@<marketplace-name>`. `check_repo.py` fails a README line
that uses the missing command.

**Layer 2: marketplace.json at the wrong path** — v1.x placed `marketplace.json` at the
repo root. Claude Code looks for it at `.claude-plugin/marketplace.json`. On 2.1.339,
`claude plugin marketplace add` stops with `Marketplace file not found at …/.claude-plugin/marketplace.json`.
Older versions were reported to fail without saying so, and the next `plugin install` then said
`Plugin "X" not found in marketplace "Y"`, which points at the wrong problem. Either way, check
that your marketplace name is in `~/.claude/plugins/known_marketplaces.json` after the add.

**Layer 3: wrong `source`** — on 2.1.339:

| `source` | What happens |
|---|---|
| `"plugins/x"` (no `./`) | add works; install stops with `source: Invalid string: must start with "./"` |
| `"./plugins/x"` | works, with SKILL.md at `plugins/x/SKILL.md` or `plugins/x/skills/<skill>/SKILL.md` |
| `"./"` or `"."` | add and install both succeed. The skill loads only if SKILL.md is at the repo root or in `skills/<name>/`; if it is under `plugins/`, **no skill appears and nothing says so** |

Older versions were reported to reject `"."` and `"./"` with `Invalid schema: plugins.0.source: Invalid input`.
`claude plugin validate .` passes the last row, which is why `check_repo.py` asks Claude what it
loaded instead of trusting the exit code.

*Last verified against Claude Code 2.1.339.*

**Test-suite gotcha:** If you use the `tests/manifest-consistency.test.mjs` pattern common
in skill repos, check that it uses an ASSERTIVE check (`assert.ok(existsSync(path))`) rather
than a GRACEFUL-DEGRADATION guard (`if (existsSync(path)) describe(...)`). The graceful form
silently skips all marketplace.json assertions when the file is missing, producing green tests
despite a broken repo. This masks the Layer 2 bug indefinitely.

**Additional test-writing rule:** NEVER assert `marketplaceJson.name === pluginJson.name`.
The marketplace name is owner-prefixed (e.g., `wan-huiyan-causal-impact-campaign`) while the
plugin name is unprefixed (e.g., `causal-impact-campaign`). The real invariant to check is
`marketplaceJson.plugins[0].name === pluginJson.name` — that's what users type in the
install command after the `@`.
