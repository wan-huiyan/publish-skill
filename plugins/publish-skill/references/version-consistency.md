# Keeping versions and copies in step

## One copy, linked

Do not copy files between an installed skill and its repo. Clone the repo where you keep code and
link the folder that holds SKILL.md into Claude's skills folder:

```bash
ln -s ~/code/{repo}/plugins/{plugin} ~/.claude/skills/{skill}
```

Edit in the checkout; commit and open a pull request as for any code. Claude Code loads a linked
folder (checked on 2.1.339). If the plugin is also installed, uninstall it, or you have two copies.

To find copies that are not linked, run the read-only report:

```bash
python3 "$SCRIPTS/drift_report.py" --repos ~/code/{repo} ~/code/{other-repo}
```

It lists installed skills that differ from the repo, repo copies that differ from each other (a
bundle shipping an old copy), and installs where SKILL.md is nested too deep to load. It never
writes, commits or pushes. It compares with your checkouts, so pull them first.

## Where a version number lives

`check_repo.py` compares the first five and the published release:

1. `plugins/{plugin}/.claude-plugin/plugin.json`
2. `.claude-plugin/marketplace.json`, the plugin's entry
3. SKILL.md frontmatter
4. `package.json` and `VERSION`, in one-plugin repos
5. README version history
6. `eval-suite.json` (reported as a warning only)

Check by hand: static README badges, `CHANGELOG.md`, `references/changelog.md`, `ROADMAP.md`, and
any second copy of the skill in another repo.

A `github/v/release` badge reads GitHub Releases, not `plugin.json`. Bumping the manifest without
cutting a release leaves the badge showing the old number. Automate the release from a `VERSION`
file (see `tests-and-ci.md`), or cut it by hand after the merge.

When you search for a stale version string, use `grep -F`, and first check the pattern matches a
line you know is there. An empty result and a broken pattern look the same.

## "Last verified against version X"

A skill can match its repo and still be wrong, because the tool it describes has moved on: a
command-line flag, a config schema, a payload, an install behaviour.

For any skill that documents something it does not control, put one line next to the claim:

```
Last verified against {Tool name} {version}
```

To re-verify, capture the thing as it is now (run the command, dump the payload), compare it with
what the skill says, fix the text, then change the version. Do not change the version without doing
the comparison. `check_repo.py` lists these lines and warns when a Claude Code one is older than the
Claude Code on your machine.

## Same name, different on purpose

If two copies are meant to differ (a general skill and a specialised one), give them different
names and point each at the other. Two skills with one name cannot be told apart.
