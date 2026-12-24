# Trigger phrases past the limit: five popular skill repos

Measured on 2026-12-24.

Claude Code shows at most **1,536 characters** of a skill's `description` and `when_to_use` in the list Claude chooses from. Longer text is cut there, and a trigger phrase after the cut cannot be seen. The figure is the one in the [skills documentation](https://code.claude.com/docs/en/skills.md) on 2026-12-24, and the setting is `skillListingMaxDescChars`.

## Result: nothing was cut

| Repo | Commit read | Licence | Skills | Over the limit | Quoted trigger phrases | Past the limit | Longest |
|---|---|---|---|---|---|---|---|
| anthropics/skills | `719bc4d` | Apache-2.0 file in 18 of 19 skill folders | 20 | 0 | 12 | 0 | 1,068 |
| obra/superpowers | `522986d` | MIT | 15 | 0 | 3 | 0 | 375 |
| anthropics/claude-plugins-official | `c9308d8` | Apache-2.0 | 62 | 0 | 176 | 0 | 996 |
| wshobson/agents | `dcc9d91` | MIT | 186 | 0 | 9 | 0 | 650 |
| K-Dense-AI/scientific-agent-skills | `e4e38c1` | MIT | 177 | 0 | 126 | 0 | 1,014 |
| **All** | | | **460** | **0** | **326** | **0** | **1,068** |

So the per-skill limit is not a common problem in these repos. It is still worth a check before publishing a long description, as the example below shows.

The five were chosen for their popularity before the check was run, and none was swapped afterwards. Their files were only read; nothing from them is copied here.

To run it again:

```bash
git clone https://github.com/obra/superpowers && git -C superpowers checkout 522986d
python3 plugins/publish-skill/scripts/check_skill_descriptions.py superpowers --triggers
```

## What this does not measure

- **The total size of the list.** Claude Code also limits the whole list to a share of the context window, and drops descriptions of little-used skills when it is over. That is a different limit, and installing many of these skills at once can reach it.
- **Whether a skill triggers.** Seeing a phrase is not the same as acting on it.
- Trigger phrases are counted only when written in double quotes. With no description over the limit, this does not change the "cut" result.

The first run of this check read one of the 460 descriptions as empty, because it started on the line below `description:`. The checker was fixed and the figures above are from the fixed version.

## One trim, on an invented description

[before.md](trim-example/before.md) is made up for this page. It explains itself at length and puts its trigger phrases at the end. [after.md](trim-example/after.md) puts them first and says the rest briefly.

| | Characters | Trigger phrases past the limit |
|---|---|---|
| Before | 1,750 | 6 of 7 |
| After | 540 | 0 of 7 |

```bash
G=plugins/publish-skill/scripts/check_skill_descriptions.py
python3 $G docs/proof/trim-example/before.md --triggers
python3 $G --compare docs/proof/trim-example/before.md docs/proof/trim-example/after.md
```

The second command reports six phrases as added: they were in the old text, but past the cut, so Claude never saw them. It reports none dropped or narrowed.
