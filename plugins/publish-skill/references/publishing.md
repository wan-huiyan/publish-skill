# Publishing details

Default-branch, topic and fork cases for the publish step in `../SKILL.md`.

## Create the repo and push

```bash
gh repo create {username}/{skill-name} --public \
  --description "{one-line}" --source . --push
```

Set default branch to `main` if created as `master`:
```bash
gh api repos/{username}/{skill-name} -X PATCH -f default_branch=main
git branch -m master main && git push origin main
git push origin --delete master
```

Set topics:
```bash
gh api repos/{username}/{skill-name}/topics -X PUT --input - <<'EOF'
{"names":["claude-code","claude-code-skill","{domain-1}","{domain-2}"]}
EOF
```

**Fork contributions:** `gh repo edit` and the topics API require admin/owner access.
If you're contributing via a fork PR (not the repo owner), you cannot set topics programmatically.
Instead, include a "Suggested repo settings" section in the PR description listing recommended
topics for the owner to add manually.
