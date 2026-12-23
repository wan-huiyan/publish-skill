# Private data: the full checklist

The long form of Step 0 in `../SKILL.md`.

## Step 0: Client Data Audit (CRITICAL — do this FIRST)

If `skill-anonymizer` is installed, run `/skill-anonymizer` first — it automates this step.

Scan for client-identifying data before publishing. Combination risk: even innocuous details (campaign type + currency + dates + industry) can identify a client when combined.

**Scan targets:** SKILL.md, README.md, demo screenshots/HTML, marketplace.json (no employer email), supporting files (references/, docs/, examples/).

**Sanitization checklist:**
- [ ] Replace client/institution names with generic labels
- [ ] Change specific amounts to synthetic numbers AND switch currency
- [ ] Replace employer email with personal email or remove
- [ ] Regenerate screenshots from sanitized HTML source
- [ ] Clean git history via orphan branch + force-push (old commits expose prior versions)
- [ ] Add disclaimer: "All examples use synthetic data"
- [ ] Check demo screenshots for identifiable field names
- [ ] Verify demo scenario is domain-distant from real client work

**Demo domain selection:** Use common domains (e-commerce, churn, retail, SaaS) or public datasets (NYC taxi, MovieLens). Avoid niche verticals where your team has few clients. Even sanitized data in the same domain as client work raises questions.
