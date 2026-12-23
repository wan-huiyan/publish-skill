# Writing the README

Structure, badges, what to avoid, and hooks.

## Step 3: Write the README

Follow this structure (order matters for first-time visitor conversion):

1. **Title + one-line descriptor** — what it IS, factual. Not a scenario.
1b. **Badge row** — immediately after the title. Provides at-a-glance trust signals.

   **Prefer dynamic badges** (auto-update from GitHub API) over static ones:

   ```markdown
   [![GitHub release](https://img.shields.io/github/v/release/{USERNAME}/{SKILL_NAME})]({REPO_URL}/releases)
   [![license](https://img.shields.io/github/license/{USERNAME}/{SKILL_NAME})](LICENSE)
   [![last commit](https://img.shields.io/github/last-commit/{USERNAME}/{SKILL_NAME})]({REPO_URL}/commits)
   [![python](https://img.shields.io/badge/python-{PY_VERSIONS}-yellow)](https://www.python.org/)
   [![Claude Code](https://img.shields.io/badge/Claude_Code-skill-orange)](https://claude.com/claude-code)
   ```

   **Dynamic badges** (no manual updates needed):
   - `github/v/release` — reads from GitHub Releases (create a release first!)
   - `github/license` — reads from repo metadata
   - `github/last-commit` — shows repo activity (signals maintenance)

   **Static badges** (update manually or via skill-sync):
   - `badge/python-{PY_VERSIONS}-yellow` — no GitHub API source
   - `badge/Claude_Code-skill-orange` — constant marker
   - `badge/eval_assertions-{N}_passed-brightgreen` — if eval-suite.json exists
   - `badge/grounded_in-{N}%2B_papers-blueviolet` — if references/ with bibliography

   **Important:** Dynamic version badge requires a GitHub Release. Create one:
   ```bash
   gh release create v{VERSION} --title "v{VERSION}" --notes "Release notes"
   ```

   **Where to get values:**
   - `{USERNAME}/{SKILL_NAME}`: GitHub owner/repo (e.g., `wan-huiyan/causal-impact-campaign`)
   - `{PY_VERSIONS}`: from SKILL.md description or requirements (e.g., "3.9--3.12")
   - `{N}` assertions: count entries in eval-suite.json `assertions` array
   - `{N}` papers: count entries in references/bibliography.md

2. **Screenshot** (if visual output) — above the fold. This is the #1 adoption driver.
3. **Quick Start** — conversation example showing usage flow
4. **Installation** — plugin lines first, as two separate commands. Check both names against
   `.claude-plugin/marketplace.json`.

   **Claude Code:**
   ```bash
   /plugin marketplace add {username}/{repo}
   /plugin install {plugin}@{marketplace}
   ```

   **Without plugins** (copy the folder that holds SKILL.md):
   ```bash
   git clone --depth 1 https://github.com/{username}/{repo}.git /tmp/{repo}
   mkdir -p ~/.claude/skills && cp -R /tmp/{repo}/{path to the folder holding SKILL.md} ~/.claude/skills/{skill}
   ```

   Do not write `git clone <url> ~/.claude/skills/{skill}` for a repo with this layout. The clone
   succeeds, SKILL.md lands several folders down, and Claude Code never lists the skill. That form
   is only right when SKILL.md is at the repo root.

   **Cursor** (2.4+, not checked by `check_repo.py`): `npx skills add {username}/{repo} --global`,
   or the same clone-and-copy with `~/.cursor/skills/{skill}` as the target.

   `claude install-skill` is not a command. Never put it in a README.

   After writing the section, run `scripts/check_repo.py` on the repo.
5. **Suggested Hook** (if applicable) — skills that benefit from automatic triggering should
   include a ready-to-use hook config. See "Bundling Hooks with Skills" below.
6. **What You Get** — concrete, tangible outputs
7. **Comparison table** — "Typical Ad-Hoc vs With Skill" (realistic baseline, not strawman)
8. **How It Works** — step table
9. **Key Design Decisions** — the non-obvious architectural choices
10. **Limitations** — what it does NOT do. Builds trust with technical audiences.
11. **Dependencies** — required vs optional. Explain what happens *without* each.
12. **Quality Checklist** in `<details>` — what the skill guarantees
13. **Related Skills** — cross-link companion skills with hyperlinks
14. **Research/References** in `<details>` — citations with hyperlinks, if applicable
15. **Version History** — even 3 lines. Trust signal that it's maintained.
16. **License** — MIT

### README Anti-Patterns (from review panels)

- No screenshot for a visual-output skill — "disqualifying" per Devil's Advocate
- Domain-specific examples that confuse general audiences (use SaaS churn, e-commerce)
- Thresholds presented as universal truths without provenance
- "Without" column that strawmans incompetence ("you'd just eyeball it")
- Missing limitations section — every serious tool documents what it can't do
- Installation buried below 5 sections of detail
- "Refuses to proceed" language — sounds adversarial. Use "asks" instead.
- Removed Quality Checklist — it was the only place answering "what does this guarantee?"
- No Version History — signals abandoned/untested tool
- **Pitfalls section too narrow/implementation-focused** — leading with XGBoost `.fillna(0)` tips when the skill's real value is "safe training window extension" makes it look like a niche tool. Visitors scan pitfalls to decide "is this for me?" — implementation details don't answer that question.

### Pitfalls / "What This Catches" Section

Structure pitfalls in two tiers:
- **Tier 1: Strategic pitfalls** (lead) — broad problems that cost weeks, model-agnostic. Answer "do I need this?"
- **Tier 2: Implementation pitfalls** (follow) — code-level traps, framework-specific. Answer "is this thorough?"

Apply this strategic-first ordering to ALL list/table sections (pitfalls, "what worked", "key lessons", "what you get"). If the README already has strong narrative sections, keep them but add a scannable "What This Catches" list as a quick entry point.

### Narrative Sections ("Journey", "Case Study")

Frame narratives as methodology, not anecdote. The intro must show the story illustrates the skill's *systematic process*, not one lucky outcome. Bad: "we achieved X." Good: "Every analysis follows this pattern — here's one run."

### Decision Criteria Tables with Provenance

If the skill uses numeric thresholds, visually distinguish grounded vs heuristic:

```markdown
Thresholds in **bold** are grounded in published sources.
Thresholds in *italic* are practitioner heuristics — adjust for your domain.

| Criterion | Threshold | Source |
|-----------|-----------|--------|
| Gain ratio | **Rank-based** | [Quinlan (1993)](link) |
| Coverage gaps | *>20%* | Heuristic |
```

### Bundling Hooks with Skills

Some skills benefit from automatic triggering via Claude Code hooks. If your skill can
enhance existing workflows without user invocation (e.g., post-commit checks, post-write
formatting, pre-tool validation), include a suggested hook configuration.

**When to include a hook:**

| Skill type | Hook event | Example |
|---|---|---|
| Git workflow tools | `PostToolUse` on `Bash` (filter for `git commit`) | Squash hint after trivial commits |
| Code quality tools | `PostToolUse` on `Write\|Edit` | Auto-lint, type-check, or validate |
| Safety/audit tools | `PreToolUse` on `Bash` | Block dangerous commands |
| Session lifecycle | `Stop` or `SessionStart` | Save learnings, load context |

**What to include in the published skill:**

1. **A `hooks/` directory** with the ready-to-use script(s). Users copy to `~/.claude/hooks/`.
2. **A "Suggested Hook" section in SKILL.md** with:
   - The `settings.json` snippet (hook config JSON)
   - Explanation of what it does and when it fires
   - Merge note: "If you already have PostToolUse hooks, add to the existing array"
3. **A brief mention in README** (between Installation and What You Get) with an example
   of what the hook output looks like, linking to SKILL.md for the full setup.

**Hook design principles:**

- **Passive, not active.** Hooks should suggest, not act. A squash hint is fine; auto-squashing
  without confirmation is dangerous.
- **Fast.** Hooks run on every matching tool call. Keep them under 5 seconds (set `timeout: 5`).
- **Silent on non-match.** If the hook doesn't apply (e.g., the Bash command wasn't `git commit`),
  exit immediately with no output. Don't print "no action needed."
- **Use `hookSpecificOutput.additionalContext`** to inject suggestions into the conversation
  (the model sees it). Use `systemMessage` for user-visible warnings.
- **Merge-friendly.** Document that users should add your hook entry to existing arrays,
  not replace them. Show the minimal JSON snippet, not a full settings.json.

**Example from git-squash skill:**

```json
// In settings.json — PostToolUse array
{
  "matcher": "Bash",
  "hooks": [{
    "type": "command",
    "command": "~/.claude/hooks/squash-hint.sh",
    "timeout": 5,
    "statusMessage": "Checking commit..."
  }]
}
```

The hook script checks if the command was `git commit`, scores the last commit on message/diff/timing
heuristics, and injects a `/squash` suggestion if the score is 60+.
