// drift_report.py lists what differs and writes nothing.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, rmSync, symlinkSync, readdirSync, readFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SCRIPT = join(ROOT, "plugins/publish-skill/scripts/drift_report.py");

let work;
function skill(folder, name, version, body = "Say hello.") {
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, "SKILL.md"), `---\nname: ${name}\nversion: ${version}\ndescription: d\n---\n\n${body}\n`);
}
function run(installed, ...repos) {
  const r = spawnSync("python3", [SCRIPT, "--installed", installed, "--json", "--repos", ...repos], { encoding: "utf-8" });
  return { code: r.status, rows: r.stdout.startsWith("[") ? JSON.parse(r.stdout) : [], err: r.stderr };
}
function snapshot(folder) {
  return readdirSync(folder, { recursive: true }).sort().map((f) => {
    const path = join(folder, f);
    return statSync(path).isFile() ? `${f}:${readFileSync(path, "utf-8")}` : f;
  });
}

before(() => {
  work = mkdtempSync(join(tmpdir(), "drift-test-"));
  skill(join(work, "repo/plugins/alpha"), "alpha", "1.0.0");
  skill(join(work, "repo/plugins/beta"), "beta", "1.0.0");
  skill(join(work, "repo/plugins/gamma"), "gamma", "2.0.0");
  skill(join(work, "bundle/plugins/gamma"), "gamma", "1.0.0", "Old text.");
  skill(join(work, "installed/alpha"), "alpha", "1.0.0");
  skill(join(work, "installed/beta"), "beta", "1.0.0", "Edited by hand.");
});
after(() => rmSync(work, { recursive: true, force: true }));

describe("drift_report.py", () => {
  it("reports in sync, edited copies and a bundle that ships an old copy, writing nothing", () => {
    const before = snapshot(work);
    const r = run(join(work, "installed"), join(work, "repo"), join(work, "bundle"));
    const of = (status) => r.rows.filter((row) => row.status === status).map((row) => row.skill);
    assert.deepEqual(of("IN SYNC"), ["alpha"], r.err);
    assert.deepEqual(of("DIFFERS"), ["beta"]);
    assert.deepEqual(of("COPIES DIFFER"), ["gamma"]);
    assert.equal(r.code, 1);
    assert.deepEqual(snapshot(work), before, "the report must not change anything");
  });

  it("says a symlinked install is the same folder as the repo", () => {
    mkdirSync(join(work, "linked"), { recursive: true });
    symlinkSync(join(work, "repo/plugins/alpha"), join(work, "linked/alpha"));
    const r = run(join(work, "linked"), join(work, "repo"));
    assert.equal(r.rows.find((row) => row.skill === "alpha").status, "SAME FOLDER", r.err);
    assert.equal(r.code, 0);
  });

  it("flags an installed folder whose SKILL.md is nested", () => {
    skill(join(work, "nested-install/alpha/plugins/alpha"), "alpha", "1.0.0");
    const r = run(join(work, "nested-install"), join(work, "repo"));
    assert.equal(r.rows[0].status, "NOT LOADED", r.err);
    assert.equal(r.code, 1);
  });

  it("exits 2, not 0, when a repo folder does not exist", () => {
    assert.equal(run(join(work, "installed"), join(work, "nope")).code, 2);
  });
});
