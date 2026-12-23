# Companion skills and contract

## Companion skills (optional)

- **skill-anonymizer** looks for client data before you publish (Step 0).
  `git clone --depth 1 https://github.com/wan-huiyan/skill-anonymizer.git /tmp/skill-anonymizer && mkdir -p ~/.claude/skills && cp -R /tmp/skill-anonymizer/plugins/skill-anonymizer ~/.claude/skills/skill-anonymizer`
- **data-provenance-verifier** checks data files that ship with a skill.
  `git clone --depth 1 https://github.com/wan-huiyan/data-provenance-verifier.git /tmp/data-provenance-verifier && mkdir -p ~/.claude/skills && cp -R /tmp/data-provenance-verifier/plugins/data-provenance-verifier ~/.claude/skills/data-provenance-verifier`
- **repo-hygiene**: pre-publish clean-up (stale files, secrets, .gitignore, caches). Run before Step 1.
- **schliff** scores a skill's quality. Run it before Step 0.
- **agent-review-panel** reviews the README from several angles.

### Input / Output Contract

**Input:** A target skill path (e.g., `~/.claude/skills/{name}/SKILL.md`) containing valid
frontmatter with `name` and `description` fields. The skill must exist locally before publishing.

**Output:** A complete GitHub repository with `SKILL.md`, `README.md`, `LICENSE`, `plugin.json`,
`marketplace.json`, and optionally `docs/` with demo screenshots. Returns the GitHub repo URL
and (optionally) the awesome-claude-skills PR URL.

### Idempotency

Safe to re-run on the same skill. Running publish-skill twice produces the same repo structure.
Updating an already-published skill is an explicit supported workflow (version bump + push).
No destructive side effects on the local skill installation.

### Namespace

All generated files are scoped to the `publish-skill` workflow namespace:
`plugin.json`, `marketplace.json`, and repo structure under `{skill-name}/`. Does not modify
files outside the target repo directory or `~/.claude/skills/{name}/`.
