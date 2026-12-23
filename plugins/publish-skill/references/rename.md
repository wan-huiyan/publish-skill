# Renaming a published skill

A rename breaks the install line for existing users, so ask before doing it.

## Steps

Order matters: repo first, then contents, then local, then references.

1. **`gh repo rename <new> -R <owner>/<old> --yes`** — GitHub 301-redirects old URLs (web, clone,
   API), so existing clones and old README links keep resolving.
2. **Internal identifiers — the name lives in ~6 places** (Pattern B layout):
   `.claude-plugin/marketplace.json` (BOTH the owner-prefixed `name` AND `plugins[0].name` +
   `plugins[0].source`), the `plugins/<name>/` dir and nested `skills/<name>/` dir (`git mv`),
   `plugin.json` (`name` + `repository`), `package.json`, the tests' `PLUGIN` constant, and the
   README (title, badges, install strings, prose). A blanket `sed s/old/new/g` over those files
   plus two `git mv` covers it; then `grep -r old-name .` must return NOTHING before commit.
3. **MAJOR version bump** — the install string changes (`/plugin install <new>@<owner>-<new>`),
   which is breaking for existing installs. Bump plugin.json + marketplace.json + package.json +
   SKILL.md frontmatter together (the Step 5c manifest-consistency tests enforce agreement — run
   them), push, cut a release titled "renamed to <new>" carrying the new install string, and
   `gh repo edit --description` to lead with the new name.
4. **README breadcrumb**: one italic line — *Formerly `<old>` — old GitHub links redirect here.*
5. **Local skill**: `mv ~/.claude/skills/<old> ~/.claude/skills/<new>`, update frontmatter
   `name:`, append a rename note; the session catalog picks the new name up immediately.
6. **Cross-reference sweep — grep BOTH separator variants**: `grep -r "old-name"` AND
   `grep -r "old_name"` across `~/.claude` — memory-file slugs use underscores, so a hyphen-only
   grep silently misses MEMORY.md index lines. Update active skills/memories with
   "`<new>` (formerly <old>)" where version-pinned references matter; leave archives/`*.bak`
   untouched; NEVER rewrite verbatim human quotes that contain the old name — annotate after the
   quote instead ("(that tool is now named <new>)").
