// check_repo.py must pass a repo whose install lines work and fail one whose lines do not.
// Fixtures are made at test time. Their GitHub address is redirected to the fixture folder,
// so nothing is downloaded. Needs python3, git and the `claude` command (no login).
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SCRIPT = join(ROOT, "plugins/publish-skill/scripts/check_repo.py");
const SLUG = "example-owner/demo";
const CLONE_URL = `https://github.com/${SLUG}.git`;
const PLUGIN_LINES = [`/plugin marketplace add ${SLUG}`, "/plugin install demo@example-demo"];
const GOOD_CLONE = [
  `git clone --depth 1 ${CLONE_URL} /tmp/demo`,
  "mkdir -p ~/.claude/skills && cp -R /tmp/demo/plugins/demo ~/.claude/skills/demo",
];
const NESTED_CLONE = [`git clone ${CLONE_URL} ~/.claude/skills/demo`];

// A git hook sets GIT_DIR. With it, the commit one test makes would go into the caller's repo.
for (const name of Object.keys(process.env)) if (name.startsWith("GIT_")) delete process.env[name];

let work;
before(() => {
  work = mkdtempSync(join(tmpdir(), "check-repo-test-"));
});
after(() => rmSync(work, { recursive: true, force: true }));

const json = (path, data) => writeFileSync(path, JSON.stringify(data, null, 2));

function fixture(name, { blocks = [PLUGIN_LINES, GOOD_CLONE], market = ".claude-plugin", source = "./plugins/demo",
                         version = "1.0.0", skillVersion = version, history = version } = {}) {
  const dir = join(work, name);
  const plugin = join(dir, "plugins/demo");
  mkdirSync(join(plugin, ".claude-plugin"), { recursive: true });
  mkdirSync(join(dir, market), { recursive: true });
  json(join(dir, market, "marketplace.json"), {
    name: "example-demo",
    owner: { name: "Example Owner" },
    plugins: [{ name: "demo", source, description: "A demo.", version }],
  });
  json(join(plugin, ".claude-plugin/plugin.json"), { name: "demo", version, description: "A demo." });
  writeFileSync(join(plugin, "SKILL.md"),
    `---\nname: demo\nversion: ${skillVersion}\ndescription: Says hello. Use when asked to say hello.\n---\n\nSay hello.\n`);
  const fenced = blocks.map((lines) => "```bash\n" + lines.join("\n") + "\n```").join("\n\n");
  writeFileSync(join(dir, "README.md"),
    `# demo\n\n## Install\n\n${fenced}\n\n## Version history\n\n- ${history}: first release\n`);
  return dir;
}

function check(dir, { env = {}, args = [] } = {}) {
  const run = spawnSync("python3", [SCRIPT, dir, "--slug", SLUG, "--release", "v1.0.0", "--json", ...args],
    { encoding: "utf-8", env: { ...process.env, ...env }, timeout: 180_000 });
  assert.ok(run.stdout.startsWith("{"), `no report (exit ${run.status}): ${run.stderr}`);
  const report = JSON.parse(run.stdout);
  const line = (part) => {
    const hit = report.install.find((r) => r.command.includes(part));
    assert.ok(hit, `no result for a line containing "${part}": ${run.stdout}`);
    return hit;
  };
  const checkNamed = (part) => report.versions.find((r) => r.check.includes(part));
  return { code: run.status, report, line, checkNamed, text: run.stdout };
}

describe("check_repo.py: install lines", () => {
  it("passes every line of a repo that installs", () => {
    const r = check(fixture("good"));
    assert.deepEqual(r.report.install.map((l) => l.status), ["PASS", "PASS", "PASS", "PASS"], r.text);
    assert.match(r.line("/plugin install").note, /demo:demo/);
    assert.match(r.line("cp -R").note, /Claude now lists: demo/);
    assert.equal(r.code, 0, r.text);
  });

  it("passes the same repo when temp folders live under /tmp, as on Linux", () => {
    const r = check(fixture("good-under-tmp"), { env: { TMPDIR: "/tmp" } });
    assert.deepEqual(r.report.install.map((l) => l.status), ["PASS", "PASS", "PASS", "PASS"], r.text);
  });

  it("fails a clone that leaves SKILL.md nested, and says where it ended up", () => {
    const r = check(fixture("nested", { blocks: [NESTED_CLONE] }));
    assert.equal(r.line("git clone").status, "FAIL", r.text);
    assert.match(r.line("git clone").note, /skills\/demo\/plugins\/demo\/SKILL\.md/);
    assert.equal(r.code, 1);
  });

  it("does not let a working plugin install hide a broken clone in the same code block", () => {
    const r = check(fixture("mixed", { blocks: [[...PLUGIN_LINES, "# or", ...NESTED_CLONE]] }));
    assert.equal(r.line("/plugin install").status, "PASS", r.text);
    assert.equal(r.line("git clone").status, "FAIL", r.text);
  });

  it("fails a README line that uses a command Claude Code does not have", () => {
    for (const command of ["claude skill install example-owner/demo", "claude install-skill example-owner/demo",
                           "claude install skill example-owner/demo", "/skill install example-owner/demo"]) {
      const r = check(fixture(`no-such-${command.replace(/\W+/g, "-")}`, { blocks: [[command]] }));
      assert.equal(r.line(command).status, "FAIL", r.text);
      assert.match(r.line(command).note, /no such command/);
      assert.equal(r.code, 1, r.text);
    }
  });

  it("fails when marketplace.json is at the repo root", () => {
    const r = check(fixture("root-marketplace", { market: ".", blocks: [PLUGIN_LINES] }));
    assert.equal(r.line("marketplace add").status, "FAIL", r.text);
    assert.notEqual(r.line("/plugin install").status, "PASS", r.text);
    assert.equal(r.code, 1);
  });

  it('fails when the plugin source is the repo root ("./")', () => {
    const r = check(fixture("root-source", { source: "./", blocks: [PLUGIN_LINES] }));
    assert.ok(r.report.install.some((l) => l.status === "FAIL"), r.text);
    assert.equal(r.code, 1);
  });

  it("fails an install line that names the wrong marketplace", () => {
    const lines = [PLUGIN_LINES[0], "/plugin install demo@wrong-name"];
    const r = check(fixture("wrong-name", { blocks: [lines] }));
    assert.equal(r.line("demo@wrong-name").status, "FAIL", r.text);
  });

  it("does not run a line that would write outside the throwaway folder", () => {
    // Not under /tmp, which the script maps into the throwaway folder. Never created.
    const marker = `/var/tmp/check-repo-escaped-${process.pid}`;
    const lines = [GOOD_CLONE[0], `cp -R /tmp/demo/plugins/demo ${marker} && mkdir -p ~/.claude/skills`];
    const r = check(fixture("escape", { blocks: [lines] }));
    assert.equal(r.line("cp -R").status, "COULD-NOT-RUN", r.text);
    assert.ok(!existsSync(marker), "the line must not have been run");
  });

  it("never hands a line to a shell", () => {
    const marker = join(work, "shell-ran");
    const lines = [`git clone ${CLONE_URL} ~/.claude/skills/demo; touch ${marker}`];
    const r = check(fixture("shell", { blocks: [lines] }));
    assert.equal(r.line("git clone").status, "COULD-NOT-RUN", r.text);
    assert.ok(!existsSync(marker));
  });

  it("reports placeholders, npx and other agents as could-not-run, not as passes", () => {
    const r = check(fixture("skips", {
      blocks: [["git clone https://github.com/{username}/demo.git ~/.claude/skills/demo"],
               [`npx skills add ${SLUG}`], [`git clone ${CLONE_URL} ~/.cursor/skills/demo`]],
    }));
    assert.deepEqual(r.report.install.map((l) => l.status), Array(3).fill("COULD-NOT-RUN"), r.text);
    assert.equal(r.report.counts.FAIL, 0);
  });

  it("is incomplete (exit 3), never passing, when claude is not installed", () => {
    const r = check(fixture("no-claude"), { env: { CLAUDE_BIN: "/nonexistent/claude" } });
    assert.equal(r.line("/plugin install").status, "COULD-NOT-RUN", r.text);
    assert.notEqual(r.line("cp -R").status, "PASS", r.text);
    assert.equal(r.code, 3, r.text);
  });

  it("does not treat a line of sample output that quotes a command as an install line", () => {
    const sample = [`FAIL  README.md:9  git clone ${CLONE_URL} ~/.claude/skills/demo`];
    const r = check(fixture("sample-output", { blocks: [PLUGIN_LINES, sample] }));
    assert.equal(r.report.install.length, 2, r.text);
  });

  it("does not run a line that needs a shell variable, and does not call it a failure", () => {
    const loop = [PLUGIN_LINES[0], "for p in demo; do", '  claude plugin install "$p@example-demo"', "done"];
    const r = check(fixture("loop", { blocks: [loop] }));
    assert.equal(r.line("$p@").status, "COULD-NOT-RUN", r.text);
    assert.equal(r.report.counts.FAIL, 0, r.text);
  });

  it("says to create ~/.claude/skills when a copy fails because it is not there", () => {
    const lines = [GOOD_CLONE[0], "cp -R /tmp/demo/plugins/demo ~/.claude/skills/demo"];
    const r = check(fixture("no-mkdir", { blocks: [lines] }));
    assert.equal(r.line("cp -R").status, "FAIL", r.text);
    assert.match(r.line("cp -R").note, /mkdir -p ~\/\.claude\/skills/);
  });

  it("does not touch the caller's repo when git variables are set, as they are in a git hook", () => {
    const own = join(work, "callers-repo");
    const git = (...args) => spawnSync("git", ["-C", own, "-c", "user.name=a", "-c", "user.email=a@localhost", ...args], { encoding: "utf-8" });
    mkdirSync(own);
    git("init", "-q");
    git("commit", "-q", "--allow-empty", "--no-verify", "-m", "first");
    const r = check(fixture("in a hook"), { env: { GIT_DIR: join(own, ".git") } });
    assert.equal(git("rev-list", "--count", "HEAD").stdout.trim(), "1", "a commit was added to the caller's repo");
    assert.equal(r.code, 0, r.text);
  });

  it("does not crash on a line with an unclosed quote", () => {
    const r = check(fixture("quote", { blocks: [PLUGIN_LINES, [GOOD_CLONE[0], `${GOOD_CLONE[1]}  if it isn't there`]] }));
    assert.equal(r.line("isn't").status, "COULD-NOT-RUN", r.text);
    assert.equal(r.line("/plugin install").status, "PASS", r.text);
  });

  it("does not test GitHub's copy and call it the local one when it knows no address", () => {
    const run = spawnSync("python3", [SCRIPT, fixture("no-address"), "--release", "v1.0.0", "--json"], { encoding: "utf-8" });
    const report = JSON.parse(run.stdout);
    assert.deepEqual(report.install.map((l) => l.status), ["COULD-NOT-RUN"], run.stdout);
    assert.match(report.install[0].note, /--slug/);
    assert.equal(run.status, 3);
  });

  it("is incomplete, not passing, when the versions agree but no install line was run", () => {
    const r = check(fixture("versions-only", { blocks: [["echo hello"]] }));
    assert.equal(r.report.counts.FAIL, 0, r.text);
    assert.equal(r.code, 3);
  });

  it("does not call a README without install lines a pass", () => {
    const r = check(fixture("none", { blocks: [["echo hello"]] }), { args: ["--no-versions"] });
    assert.equal(r.report.install[0].status, "COULD-NOT-RUN", r.text);
    assert.equal(r.code, 2);
  });

  it("gives every clone in a block the folder that the block made first", () => {
    const second = "git clone --depth 1 " + CLONE_URL + " /tmp/again";
    const block = ["mkdir -p ~/.claude/skills",
      `git clone --depth 1 ${CLONE_URL} /tmp/demo`, "cp -R /tmp/demo/plugins/demo ~/.claude/skills/demo",
      second, "cp -R /tmp/again/plugins/demo ~/.claude/skills/again"];
    const r = check(fixture("one-mkdir", { blocks: [block] }));
    assert.equal(r.code, 0, r.text);
    const without = check(fixture("no-mkdir", { blocks: [block.slice(1)] }));
    assert.equal(without.code, 1, without.text);
  });
});

describe("check_repo.py: versions", () => {
  const only = { args: ["--no-install"] };

  it("accepts a short history entry (v1.1) for 1.1.0, but not for 1.2.0", () => {
    const good = check(fixture("short-history", { version: "1.1.0", history: "v1.1" }), { args: ["--no-install", "--release", "v1.1.0"] });
    assert.equal(good.checkNamed("README version history").status, "PASS", good.text);
    assert.equal(good.checkNamed("release against README").status, "PASS", good.text);
    const bad = check(fixture("short-history-old", { version: "1.2.0", history: "v1.1" }), { args: ["--no-install", "--release", "v1.2.0"] });
    assert.equal(bad.checkNamed("README version history").status, "FAIL", bad.text);
  });

  it("reads a history whose entries start with a date", () => {
    const listed = {
      "newest first": "2026-12-24: v1.7.0\n- 2026-12-01: v1.6.0",
      "oldest first": "2026-12-01: v1.6.0\n- 2026-12-24: v1.7.0",
      "old and new number": "2026-12-24: 1.6.0 -> 1.7.0",
      "bold, with an arrow": "**2026-12-24** — `demo` → **v1.7.0**. Needs other-plugin 2.0.0 or later",
      "two entries on one day": "2026-12-24: v1.6.0\n- 2026-12-24: v1.7.0",
      "another bold number": "**2026-12-24** — v1.7.0, needs Python **3.12**",
      "end of a sentence": "2026-12-24: released v1.7.0.",
      "two parts": "2026-12-24: v1.7, faster",
    };
    for (const [name, history] of Object.entries(listed)) {
      const good = check(fixture(`dated-${name.replace(/\W+/g, "-")}`, { version: "1.7.0", history }), { args: ["--no-install", "--release", "v1.7.0"] });
      assert.equal(good.checkNamed("README version history").status, "PASS", name + good.text);
      assert.equal(good.checkNamed("release against README").status, "PASS", name + good.text);
    }
  });

  it("only warns when a dated history does not name the version, because the line may name something else", () => {
    const unclear = {
      "a tool": "2026-12-24: checked against Claude Code 2.1.339\n- 2026-12-20: v1.7.0",
      "an older version": "2026-12-24: v1.6.0",
      "no number": "2026-12-24: small fixes",
    };
    for (const [name, history] of Object.entries(unclear)) {
      const result = check(fixture(`unclear-${name.replace(/\W+/g, "-")}`, { version: "1.7.0", history }), { args: ["--no-install", "--release", "v1.7.0"] });
      assert.equal(result.checkNamed("README version history").status, "WARN", name + result.text);
      assert.equal(result.checkNamed("release against README").status, "WARN", name + result.text);
    }
  });

  it("only warns when a repo with several plugins keeps a history per plugin", () => {
    const dir = fixture("bundle", { version: "0.5.0" });
    json(join(dir, ".claude-plugin/marketplace.json"), {
      name: "example-demo", owner: { name: "Example Owner" },
      plugins: ["demo", "other"].map((name) => ({ name, source: "./plugins/demo", description: "A demo.", version: "0.5.0" })),
    });
    const r = check(dir, only);
    assert.equal(r.checkNamed("release against README").status, "WARN", r.text);
  });

  it("fails when the version fields disagree", () => {
    const r = check(fixture("drifted", { skillVersion: "0.9.0" }), only);
    assert.equal(r.checkNamed("version fields").status, "FAIL", r.text);
    assert.equal(r.code, 1);
  });

  it("fails when the published release is behind the README and the manifest", () => {
    const r = check(fixture("unreleased", { version: "1.1.0" }), only);
    assert.equal(r.checkNamed("release against README").status, "FAIL", r.text);
    assert.equal(r.checkNamed("release against manifest").status, "FAIL", r.text);
  });

  it("fails on a manifest that is not valid JSON or has the wrong shape, without crashing", () => {
    const broken = fixture("broken-json");
    writeFileSync(join(broken, "plugins/demo/.claude-plugin/plugin.json"), '{"name": ');
    assert.match(check(broken, only).checkNamed("manifest").note, /plugin\.json is not a valid JSON/);
    const odd = fixture("odd-shape");
    for (const plugins of [null, ["demo"]]) {
      json(join(odd, ".claude-plugin/marketplace.json"), { name: "example-demo", plugins });
      check(odd, only);
    }
  });

  it("reads the history from CHANGELOG.md when the README has none", () => {
    const dir = fixture("changelog", { version: "1.0.0" });
    writeFileSync(join(dir, "README.md"), "# demo\n");
    writeFileSync(join(dir, "CHANGELOG.md"), "# Changelog\n\n## 1.0.0\n\nFirst release.\n\n## 0.9.0\n");
    const r = check(dir, only);
    assert.equal(r.checkNamed("CHANGELOG version history").status, "PASS", r.text);
    assert.equal(r.checkNamed("release against CHANGELOG").status, "PASS", r.text);
  });

  it("passes when fields, README history and release agree", () => {
    const r = check(fixture("in-step"), only);
    assert.equal(r.report.counts.FAIL, 0, r.text);
    assert.equal(r.code, 0);
  });
});
