---
name: publish-skill
version: 2.8.1
description: |
  Publish a Claude Code skill to GitHub and prove every README install line loads it; diagnose
  `claude plugin install` failures. Use when the user says "publish this skill", "put this on
  GitHub", "share this skill with my team", "release this skill publicly", "open source my skill",
  "make this skill installable by other users", "create a GitHub repo for my skill", "package this
  skill for the marketplace", "submit to awesome-claude-skills", "add my skill to the awesome list",
  "how do I let others install my skill?", "I finished my skill, now what?", "push my skill to a
  public repo", "generate a README and publish", "bump the version and republish", "rename a
  published skill repo", "turn my local skill into a polished repo", "check my install lines",
  "are my skills in sync?", "which skills are out of date?", or wants to update a published repo.
  Covers awesome-list submission. Also on install failures: `Plugin X not found in marketplace Y`, `Invalid schema:
  plugins.0.source: Invalid input`, `Failed to parse marketplace file`, "my plugin install is
  silently failing", "why can't I install my own skill?", "marketplace add works but install fails",
  "debug plugin install", "wrong marketplace.json path or source field". Do NOT use for creating
  new skills (use skill-creator), improving triggers or quality (use schliff), code deployment, or
  non-skill READMEs and packages.
---

# Publish Skill to GitHub

Turn a local skill into a public repo that a stranger can install, and prove it with one command
before and after you push.

## Check a repo

Run this first on a broken repo, and last on every publish.

```bash
# This plugin's own scripts folder: plugin install, copied skill, or the plugin cache.
SCRIPTS="${CLAUDE_PLUGIN_ROOT:+${CLAUDE_PLUGIN_ROOT}/scripts}"
[ -f "$SCRIPTS/check_repo.py" ] || SCRIPTS="$HOME/.claude/skills/publish-skill/scripts"
[ -f "$SCRIPTS/check_repo.py" ] || SCRIPTS="$(find -L "$HOME/.claude/plugins/cache" -mindepth 5 -maxdepth 5 \
    -path '*/publish-skill/*/scripts/check_repo.py' 2>/dev/null \
  | awk -F/ '{print $(NF-2)"\t"$0}' | sort -V -k1,1 | tail -1 | cut -f2- | xargs -I{} dirname {})"

python3 "$SCRIPTS/check_repo.py" .                   # the last commit, before you push
python3 "$SCRIPTS/check_repo.py" owner/repo          # what a user gets from GitHub
```

It runs each install line in the README's code blocks in an empty, throwaway `HOME` and
`CLAUDE_CONFIG_DIR`, then asks Claude Code which skills it loaded (no login, no API call).

| Result | Meaning |
|---|---|
| `PASS` | the command worked and, where it should add a skill, Claude lists a new one |
| `FAIL` | the command failed, it worked and no skill appeared, or Claude Code has no such command |
| `COULD-NOT-RUN` | a placeholder, `npx`, another agent's folder, a path outside the sandbox, or a missing tool |

It also compares the version fields, the README history and the newest published release. Exit 0
means no failures; 1 a failure; 2 nothing could be checked; 3 incomplete: a tool was missing, or no
install line could be run.
Do not report a repo as installable on exit 2 or 3. Commands are never passed to a shell, but
`git clone` and `claude plugin install` do fetch what the README names, so check repos you trust.

## When to Use

- "publish this skill", "share this skill", "put this on GitHub", or updating a published repo
- submitting a skill to awesome-claude-skills, or renaming a published skill
- a **broken install** on a published skill. The errors people paste:
  - "my plugin install is failing" / "debug plugin install" / "why can't I install my own skill?"
  - "claude plugin marketplace add is silently failing" / "marketplace add appears to work but install fails"
  - "plugin not found in marketplace" / "wrong marketplace.json path" / "wrong plugin source field"
  - `Plugin "X" not found in any configured marketplace` / `Plugin X not found in any configured marketplace`
  - `Plugin "X" not found in marketplace "Y"` / `Plugin X not found in marketplace Y`
  - `Invalid schema: plugins.0.source: Invalid input`
  - `Failed to add marketplace: Failed to parse marketplace file`

For an install failure: run the check, then read `references/install-failures.md`.

## Step 0: Private data (do this first)

A public repo keeps its history. Before the first push:

- Run `/skill-anonymizer` if installed, and [gitleaks](https://github.com/gitleaks/gitleaks) for keys.
- Read SKILL.md, README, references, examples, screenshots and manifests for client names, project
  ids, real figures and work email addresses. Figures and dates together can identify a client even
  with the name gone.
- Use invented data and say that it is invented.
- If history already holds something private, rewrite it before publishing, with the user's consent.

The full checklist, including how to pick a demo domain: `references/private-data.md`.

## Step 1: Locate the Skill

Usually `~/.claude/skills/{skill}/SKILL.md`. Read `name`, `description` and `version`.

## Description Cap Gate (REQUIRED)

Claude Code cuts a skill's listing entry at 1,536 characters. Trigger phrases past the cut never
fire and nothing says so. Run the gate that ships with this plugin before packaging:

```bash
# $CLAUDE_PLUGIN_ROOT/scripts/check_skill_descriptions.py, or $SCRIPTS from above
python3 "$SCRIPTS/check_skill_descriptions.py" . --no-color --triggers
```

Exit 0 is clean; 1 is over the cap or a word broken by line wrapping; 2 a bad path. If the script
or `python3` is missing, report the gate as BLOCKED, never as passed. How to trim without losing
triggers: `references/description-cap-gate.md`.

## Step 2: Build the repo

```
repo/
├── .claude-plugin/marketplace.json          # inside .claude-plugin/, not at the root
├── plugins/{plugin}/
│   ├── .claude-plugin/plugin.json
│   └── skills/{skill}/SKILL.md              # plugins/{plugin}/SKILL.md also loads
├── tests/
├── README.md
└── LICENSE                                   # MIT unless patents matter
```

`source` in marketplace.json is `./plugins/{plugin}`. Plugin name and marketplace name differ:
users type `/plugin install {plugin}@{marketplace}`. Templates and rules:
`references/repo-layout.md`.

## Step 3: Write the README

The first screen says what the skill does, for whom, and shows proof. Then install:

```bash
/plugin marketplace add {username}/{repo}
/plugin install {plugin}@{marketplace}
```

```bash
git clone --depth 1 https://github.com/{username}/{repo}.git /tmp/{repo}
mkdir -p ~/.claude/skills && cp -R /tmp/{repo}/{path to the folder holding SKILL.md} ~/.claude/skills/{skill}
```

Cloning straight into `~/.claude/skills/{skill}` only works when SKILL.md is at the repo root. With
the layout above it installs nothing. Structure and the rest: `references/readme.md`.

## Step 5c: Tests and CI

Generate tests for the manifests and the eval suite, plus `tests/skill-description-cap.test.mjs`,
vendor `check_skill_descriptions.py` inside the plugin folder, and give CI an
`actions/setup-python` step. Details, release automation and how to prove a test can fail:
`references/tests-and-ci.md`.

## Step 6: Publish

1. Run `check_repo.py` on the committed repo. Fix every `FAIL`.
2. Ask before creating the public repo, then:
   `gh repo create {username}/{repo} --public --description "{one line}" --source . --push`
3. Set topics: `gh api repos/{username}/{repo}/topics -X PUT -f "names[]=claude-code" -f "names[]=claude-code-skill"`
4. Cut the release: `gh release create v{version} --title "v{version}" --notes "{what changed}"`
5. Run `check_repo.py {username}/{repo}` once more against GitHub.

## Updating a published skill

Keep one copy: link the checkout into `~/.claude/skills/` instead of copying files back and forth.
`drift_report.py` finds copies that differ, without changing any. Version fields, release badges and
the "Last verified against version X" line for skills that describe outside tools:
`references/version-consistency.md`.

## Optional

| When | Read |
|---|---|
| Screenshots, checking claims and links, PDF output, README review | `references/before-you-push.md` |
| Default branch, topics and fork contributions | `references/publishing.md` |
| Companion skills, inputs and outputs | `references/companions.md` |
| Submitting to an awesome list | `references/awesome-list.md` |
| Renaming a published skill | `references/rename.md` |
| skill-creator's trigger test shows 0% recall | `references/trigger-tests.md` |
| This maintainer's conventions | `references/house-style.md` |

### Dependencies

- `git`, and `gh` for creating the repo and releases
- `python3` 3.8+ for `check_repo.py`, `drift_report.py` and the description cap gate (required)
- the `claude` command for the install check; without it those lines are `COULD-NOT-RUN`
- `npm` for the generated tests, and `puppeteer` for screenshots, both optional

### Error Handling

- No SKILL.md at the given path: ask for the right path.
- The gate exits 1: trim per `references/description-cap-gate.md`, then run it again.
- `gh` fails: give the manual git and web steps.
- The repo already exists: offer the update flow instead of creating it again.

## Scope

Publishing and updating skill repos, and fixing their installs. Not for writing new skills
(skill-creator), tuning triggers or quality (schliff), deploying code, or non-skill packages.
