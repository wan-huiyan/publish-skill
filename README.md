# Publish Skill - Claude Code Skill
[![GitHub release](https://img.shields.io/github/v/release/wan-huiyan/publish-skill)](https://github.com/wan-huiyan/publish-skill/releases) [![Claude Code](https://img.shields.io/badge/Claude_Code-skill-orange)](https://claude.com/claude-code) [![license](https://img.shields.io/github/license/wan-huiyan/publish-skill)](LICENSE) [![last commit](https://img.shields.io/github/last-commit/wan-huiyan/publish-skill)](https://github.com/wan-huiyan/publish-skill/commits)

For anyone sharing a Claude Code skill: it checks that every install line in your README really loads the skill, then walks Claude through packaging and publishing.

## The check

```bash
python3 plugins/publish-skill/scripts/check_repo.py path/to/your/repo    # before you push
python3 plugins/publish-skill/scripts/check_repo.py owner/repo           # what a user gets
```

It runs each install line in an empty, throwaway config folder, then asks Claude Code which skills it loaded. No login and no API call. Run on this repo's own previous README (2.6.0), it found a broken line ([full output](docs/proof/readme-2.6.0.txt)):

```
FAIL  README.md:122  git clone https://github.com/wan-huiyan/publish-skill.git ~/.claude/skills/publish-skill
      the commands ran, but Claude finds no skill; SKILL.md ended up at
      ~/.claude/skills/publish-skill/plugins/publish-skill/SKILL.md
```

Each line gets `PASS`, `FAIL` or `COULD-NOT-RUN`. It also checks that the version fields agree and that the newest published release matches the README or CHANGELOG history.

## Proof

[One loose SKILL.md made into a repo, then broken three ways](docs/proof/three-faults.txt). Each fault fails for its own reason:

<img src="docs/proof/three-faults.svg" alt="Terminal output: the packaged repo passes all four install lines; a command that does not exist, a misplaced marketplace.json and a wrong source field each fail" width="698">

Also measured: [trigger phrases cut off in five popular skill repos](docs/proof/listing-limit.md) (none in 460 skills, with one before and after on an invented description), and [the drift report over 57 public repos](docs/proof/drift-report-example.txt).

## Install

In Claude Code, as two separate commands:

```
/plugin marketplace add wan-huiyan/publish-skill
/plugin install publish-skill@wan-huiyan-publish-skill
```

Without plugins:

```bash
git clone --depth 1 https://github.com/wan-huiyan/publish-skill.git /tmp/publish-skill
mkdir -p ~/.claude/skills && cp -R /tmp/publish-skill/plugins/publish-skill ~/.claude/skills/publish-skill
```

Cursor (not tested by the check): `npx skills add wan-huiyan/publish-skill --global`.

Then ask: "publish this skill", "why can't I install my own skill?" or "check my install lines".

## What else is in it

- A publish checklist: private data, the 1,536-character description limit, repo layout, README, tests, release.
- `drift_report.py`: a read-only list of installed, repo and bundled copies of a skill that differ.
- Notes on install failures and their error messages, checked against Claude Code 2.1.339.
- A note on [trigger tests that report 0% recall](plugins/publish-skill/references/trigger-tests.md).

## What the check does not do

- It reads fenced code blocks only, and runs only `git clone`, `mkdir`, `cp`, `ln`, `cd` and `claude plugin marketplace add` / `install`. No line goes through a shell.
- `PASS` means Claude Code lists a new skill, command or agent. It does not show the skill works or triggers.
- It checks Claude Code only. Cursor, Codex and `npx` lines are `COULD-NOT-RUN`.
- On a local folder it tests the last commit, without tags or history; `--live` installs from GitHub.
- The throwaway folder is not a security sandbox. `git clone` and `claude plugin install` fetch whatever the README names, so check repos you trust.

## Requirements

`python3` 3.8+, `git`, and the `claude` command. `gh` is used to read releases when present. Creating repos needs `gh`.

## Tests

`npm test` covers the manifests, the eval suite, the description cap, the check (on broken and working fixture repos, which needs `claude` installed) and the drift report.

## Related

- [skill-anonymizer](https://github.com/wan-huiyan/skill-anonymizer): look for private data before you publish.
- [agent-review-panel](https://github.com/wan-huiyan/agent-review-panel): review a README from several angles.
- skill-creator, from [claude-plugins-official](https://github.com/anthropics/claude-plugins-official): write a new skill.

History: [CHANGELOG.md](CHANGELOG.md). Trigger wording was improved with [schliff](https://github.com/Zandereins/schliff).

## License

MIT
