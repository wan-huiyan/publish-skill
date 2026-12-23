# Description cap gate

The full notes behind the required gate in `../SKILL.md`.

## Description Cap Gate (REQUIRED)

Runs after Step 1 (the skill is located) and before Step 2 (the repo is built).
Named rather than numbered on purpose — see "Phase Numbering in SKILL.md Workflows"
below, which forbids decimal sub-phases.

Claude Code injects every model-invocable skill's `name` + `description` into context
on **every turn**, capped per skill by `skillListingMaxDescChars` (default **1536**).
Over the cap the harness keeps `full[:1535]` and appends an ellipsis. It does **not**
truncate intelligently — it cuts mid-word.

The listing entry is measured as `len(name) + 4 + len(description [+ " - " + whenToUse])`.
`description` and `whenToUse` are joined with `" - "` and share ONE cap.

**Why this matters more than it looks:** a description IS trigger text. Every
`"..."` phrase past char 1535 is already dead — the skill cannot fire on it, and
nothing reports the loss. Publishing a 2,400-char description does not give you a
2,400-char description; it gives you a 1,535-char one chosen by character position
instead of by you.

Run the gate before packaging. **The gate ships inside this plugin** at
`scripts/check_skill_descriptions.py`, next to this SKILL.md — resolve it through
`CLAUDE_PLUGIN_ROOT`, which Claude Code exports as the plugin's install directory:

```bash
# Resolve THIS plugin's own copy, across all three install roots in order.
# CLAUDE_PLUGIN_ROOT is frequently unset in the shell a step actually runs in, and a
# plugin install never creates ~/.claude/skills/publish-skill/ — the plugin lives at
# ~/.claude/plugins/cache/<marketplace>/publish-skill/<version>/.
REL="scripts/check_skill_descriptions.py"
GATE="${CLAUDE_PLUGIN_ROOT:+${CLAUDE_PLUGIN_ROOT}/$REL}"
[ -f "$GATE" ] || GATE="$HOME/.claude/skills/publish-skill/$REL"
# Scope the search to publish-skill and rank on the VERSION segment. A bare
# `find "$HOME/.claude" -name check_skill_descriptions.py -print -quit` matches the FIRST
# copy in traversal order, and this gate is vendored into several other plugins — on one
# machine that resolved to agent-review-panel/roundtable's copy, i.e. a different plugin's
# fork, with 19 copies present at 8 distinct hashes. A gate that silently runs someone
# else's version can pass a description this one would fail.
[ -f "$GATE" ] || GATE="$(find -L "$HOME/.claude/plugins/cache" -mindepth 5 -maxdepth 5 \
    -path "*/publish-skill/*/$REL" 2>/dev/null \
  | awk -F/ '{print $(NF-2)"\t"$0}' | sort -V -k1,1 | tail -1 | cut -f2-)"

if [ ! -f "$GATE" ]; then
  echo "check_skill_descriptions.py: not found — tried \$CLAUDE_PLUGIN_ROOT/$REL," \
       "\$HOME/.claude/skills/publish-skill/$REL, and" \
       "\$HOME/.claude/plugins/cache/*/publish-skill/*/$REL"
else
  python3 "$GATE" . --no-color --triggers   # `.` = the skill repo being published
  # exit 0 = clean · 1 = over cap OR line-wrap corruption · 2 = bad path
fi
```

Say **"not found — tried \<paths\>"**, never a bare "not installed": a failed lookup is
not evidence about install state.

**`BROKEN BY LINE-WRAP` is a separate failure from `OVER CAP`, and the char count
cannot see it.** `description: >` and `description: |` join their lines with a
SPACE, and `textwrap.wrap()` breaks on hyphens by default, so re-wrapping a trimmed
description silently turns `token-efficient` into `token- efficient` in the text the
harness actually injects. The length is unchanged, so no cap check fires. Re-wrap
with `break_on_hyphens=False` and re-run the gate until that section is empty.

`python3` is REQUIRED here (see Dependencies). If it is missing, install it and
re-run — do **not** skip the step. Skipping produces a green publish over a
description the model can only half-read, which is the exact failure this gate exists
to catch.

If it fails:

1. **Compress synonym runs, do not delete concepts.** Ten literal synonyms for one
   concept is waste; two or three representative ones generalize fine. Keep every
   DISTINCT concept.
2. **Cut prose, not trigger vocabulary.** Implementation detail ("documents the three
   bug layers with symptoms and fixes") belongs in the body. The description's only
   job is to make the model reach for the skill.
3. **Keep the NOT-for list.** It is precision — it stops false firing. It is also
   almost always the first thing truncation eats, because it sits at the end.
4. **Measure with a committed harness, do not assume.** With an `eval-suite.json`, run
   the scorer that ships next to the gate — never a throwaway one-off, because a
   coverage figure a reviewer cannot re-run is not evidence:
   ```bash
   python3 "$(dirname "$GATE")/score_trigger_coverage.py" \
     --old main:<path/SKILL.md> --new <path/SKILL.md> --eval eval-suite.json
   ```
   The baseline is `old_description[:1535]` (what the model ACTUALLY saw), not the full
   old source, which includes text nobody read.
5. **Track separation, not just positive coverage.** The scorer also scores the NEGATIVE
   prompts. A trim that raises positive coverage by adding generic words also raises
   false firing. `--strip-not-list` gives the pessimistic reading: word overlap counts a
   restored `Do NOT use for ...` clause as evidence FOR the excluded topics.
6. **Diff the trigger surface, not just the word set.** Word overlap is blind to a
   trigger that gained a precondition — the word set is identical. Run
   `python3 "$GATE" --compare main:<path/SKILL.md> <path/SKILL.md>` and read every
   `DROPPED` / `NARROWED` / `REWORDED` row by hand. Do not clear them with a metric.

   **`--compare` only sees double-quoted spans.** `extract_triggers()` matches `"..."`
   and `“...”` and nothing else, so **backticked literals are invisible to it** — error
   strings, flags, file paths. An empty `DROPPED` table is not proof that no trigger was
   lost. This repo's own 2,385 → 1,503 trim silently removed three of them
   (`Plugin X not found in any configured marketplace`, the `Failed to add marketplace:`
   prefix, and `.claude-plugin/marketplace.json`) and `--compare` reported 0 dropped.
   Diff the backticked spans by hand as well. Scope it to the **description**, not the
   whole file — the body usually still carries every literal, so a whole-file diff
   reports nothing and reads as a clean bill of health:
   ```bash
   desclit() { python3 -c '
   import re,sys
   t=open(sys.argv[1]).read() if len(sys.argv)>1 else sys.stdin.read()
   fm=re.match(r"^---\n([\s\S]*?)\n---",t).group(1)
   d=re.search(r"(?m)^description:\s*[|>]-?\s*\n((?:[ \t]+.*\n?)*)",fm).group(1)
   d=" ".join(l.strip() for l in d.split("\n") if l.strip())
   print("\n".join(sorted(set(re.findall(r"`([^`\n]{3,90})`",d)))))
   ' "$@"; }

   diff <(git show main:<path/SKILL.md> | desclit) <(desclit <path/SKILL.md>)
   ```
7. **Leave 30–50 chars of headroom.** Landing at cap−2 is one edit away from breaking.

**Under the cap is NOT the same as visible.** The per-skill cap is only the first
gate. `skillListingBudgetFraction` (default 0.01) sizes a SHARED listing budget at
`context × 4 × 0.01` chars across every model-invocable skill; when the total
overflows, the harness collapses whichever entries no longer fit down to bare names,
ranked by usage rather than by length. Clearing the cap means "no longer truncated
mid-word", not "guaranteed to be read". Check the budget line the gate prints, and
remember it moves with whatever else the user has installed.

Running the gate once is not enough — the description drifts back over the cap on the
next feature commit. Step 5c vendors this same gate — and this same scorer — into the
repo you are publishing and wires the gate into that repo's tests and CI, so the check
keeps running after you leave.
