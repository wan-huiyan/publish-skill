$ git archive ba4fc94 | tar -x -C /tmp/before
$ python3 plugins/publish-skill/scripts/check_repo.py /tmp/before --slug wan-huiyan/publish-skill --no-versions
wan-huiyan/publish-skill  (tested: local last commit)
Install lines
  PASS           README.md:116  /plugin marketplace add wan-huiyan/publish-skill
                 marketplace registered
  PASS           README.md:117  /plugin install publish-skill@wan-huiyan-publish-skill
                 Claude now lists: publish-skill:publish-skill
  FAIL           README.md:122  git clone https://github.com/wan-huiyan/publish-skill.git ~/.claude/skills/publish-skill
                 the commands ran, but Claude finds no skill; SKILL.md ended up at ~/.claude/skills/publish-skill/plugins/publish-skill/SKILL.md
  COULD-NOT-RUN  README.md:138  npx skills add wan-huiyan/publish-skill --global
                 runs code from outside the repo; this script does not run it
  COULD-NOT-RUN  README.md:143  git clone https://github.com/wan-huiyan/publish-skill.git ~/.cursor/skills/publish-skill
                 installs for another agent; only Claude Code is checked
PASS 2  FAIL 1  COULD-NOT-RUN 2  WARN 0
exit code 1
