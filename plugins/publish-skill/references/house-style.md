# House style

This maintainer's own conventions. Change them for your repos.

## Layout

Default to Pattern B (`plugins/<plugin>/skills/<skill>/SKILL.md`) for new repos, even single-skill
ones, so the plugin can grow without moving files.

## Phase Numbering in SKILL.md Workflows

For 7+ phase workflows, use named stages (Gather/Analyze/Apply/Finalize) with sequential numbering. Avoid decimal sub-phases (1.5, 3.5) — they imply sub-phases are secondary and accumulate confusingly. Fix numbering early (pre-v2.0).

## Commit Message Convention

```bash
git commit -m "$(cat <<'EOF'
{type}: {description}

{body explaining what and why}

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>
EOF
)"
```

Types: `feat:` (new feature), `docs:` (README/docs), `fix:` (bug fix), `chore:` (packaging)
