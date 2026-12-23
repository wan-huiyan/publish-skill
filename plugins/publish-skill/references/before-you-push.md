# Optional checks before you push

Screenshots, claim checking, portability, links and PDF output.

## Step 4: Generate Demo Screenshots

For skills that produce visual output (HTML slides, diagnostics, reports):

1. Create demo HTML at `docs/demo-{name}.html` using a **generic use case**
   (SaaS churn, e-commerce conversion — never your own work's domain or a client's name)
2. Install puppeteer and screenshot:
```bash
cd /tmp/{repo} && npm install puppeteer
```
```javascript
const puppeteer = require('puppeteer');
const browser = await puppeteer.launch({ headless: 'new' });
const page = await browser.newPage();
await page.setViewport({ width: 900, height: 1200, deviceScaleFactor: 2 });
await page.goto(`file://${htmlPath}`, { waitUntil: 'networkidle0' });
await new Promise(r => setTimeout(r, 2000)); // wait for fonts

const element = await page.$('.panel'); // or '.slide', '.section'
const box = await element.boundingBox();
await page.screenshot({
  path: 'docs/demo-screenshot.png',
  clip: { x: box.x - 20, y: box.y - 10, width: box.width + 40, height: box.height + 20 },
});
```
3. **Multi-section screenshots** — for skills with rich, sectioned output (conference notes,
   dashboards, multi-step reports), capture 2–4 focused screenshots of different sections rather
   than a single hero image. This lets viewers see the variety of output without scrolling through
   a massive single screenshot. Example sections: header+themes, session detail with research panel,
   prioritised next steps. Name them `demo-header.png`, `demo-session.png`, `demo-actions.png` etc.
   Use element-targeted clips (`page.$('#section-id').boundingBox()`) for each.
4. Clean up `node_modules/`, `package.json`, `package-lock.json` before committing

## Step 5: Verify Claims and Thresholds

If the skill uses numeric thresholds or cites academic papers, run parallel
research agents to verify each claim:

```
Launch 1 agent per threshold/claim in parallel. Each agent searches for:
- Does the cited paper actually specify this threshold?
- Is this a ranking metric used with a fixed cutoff (likely wrong)?
- What do popular implementations use as defaults?
```

**Common findings (from verifying ML thresholds across 5 skills):**

| Threshold | Verdict | What to do instead |
|-----------|---------|-------------------|
| Gain ratio >0.3 | **Invented.** Quinlan uses ranking only. | Rank-based: above-average info gain filter |
| AUC >0.005 | **Invented.** No paper defines this. | DeLong test p<0.05 (DeLong 1988) |
| Conditional MI >50% | **Invented.** Brown et al. uses ranking. | Rank-based: JMI/CMIM scoring |
| PSI <0.10/0.25 | **Industry convention.** Siddiqi 2006. | Keep but note sample-size dependent (Yurdakul 2018) |
| Population >200 | **Misattributed.** Van der Ploeg = 200 EPV. | 20-300 range (LightGBM docs) |

**Rule:** Label honestly. Bold for published, italic for heuristic.

If the skill ships with data files (CSV, JSON, examples/), run `data-provenance-verifier`
to ensure all data is genuine and has provenance documentation before publishing.

## Step 5b: Portability Check (Skills Built from Project Work)

For each piece of guidance, ask: "Would this apply with a different database/language/framework?" If not, abstract further.

**Checklist:**
- [ ] No vendor-specific table/column names (unless skill is explicitly vendor-scoped)
- [ ] Patterns described by what they solve, not the specific tool
- [ ] Specific technology references include the general pattern for other stacks

## Step 6b: Verify All Links (REQUIRED)

Before pushing, verify every link in the README actually works and points to the
correct source. This catches two common problems:

**1. Broken links (404s):** Schliff, Claudeception, and other tools get forked and
moved. The repo you linked last month may not exist today.

```bash
# Extract all GitHub repo links and check each one
grep -oP 'https://github\.com/[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+' README.md | sort -u | while read url; do
  repo=$(echo "$url" | sed 's|https://github.com/||')
  if gh api "repos/$repo" --jq .full_name 2>/dev/null > /dev/null; then
    echo "OK: $url"
  else
    echo "BROKEN: $url"
  fi
done
```

**2. Wrong attribution (fork instead of upstream):** When you install a skill from
someone else's repo, your README should link to the ORIGINAL author's repo, not your
own fork. Common mistakes:
- `brainstorming` / `using-superpowers` → should link to `obra/superpowers`, not your fork
- `schliff` → should link to `Zandereins/schliff`, not any fork
- `claudeception` → built-in skill, no separate repo (don't link to a random repo)

**Rule of thumb:** If you didn't write the skill, link to the upstream repo. Check
with `gh api repos/OWNER/REPO --jq .fork` — if it returns `true`, find the parent.

## PDF Output for HTML-Generating Skills

If the skill generates HTML (slides, reports, diagnostics), add PDF as an output.
Key CSS rules for clean page breaks:

```css
@media print {
  .section, .card, .callout { break-inside: avoid; }
  p { break-inside: avoid; }
  h1, h2, h3 { break-after: avoid; }
  .section-header + .section-desc { break-before: avoid; }
  .page-break-before { break-before: page; }
}
```

- `flex-wrap: nowrap` on flow diagrams prevents node wrapping to second row
- `break-inside: avoid` on paragraphs prevents text splitting mid-sentence
- Explicit page breaks between major sections via `.page-break-before` class

## Step 6: Review Panel for README (Recommended)

Run `/agent-review-panel` on the README before publishing:

```
Review the README at {path}. Evaluate whether it would attract a first-time
visitor to install this Claude Code skill. Use 3 reviewers
(Clarity Editor, Completeness Checker, Devil's Advocate).
```

Common panel findings across 5 repo reviews:
- Missing demo screenshot (#1 issue for visual tools)
- Threshold inconsistency between README and SKILL.md
- Overclaiming in comparison tables
- Missing limitations section
- Quality Checklist removed (it was the quality contract)
- Opening hook excludes non-target audiences

If Puppeteer fails or is not installed, skip the screenshots and say so in the README.
