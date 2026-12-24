#!/usr/bin/env python3
"""check_repo.py - can a stranger install this skill repo, and do its versions agree?

    check_repo.py <repo folder | owner/repo> [--live] [--no-install] [--no-versions] [--json]

Install lines: every install command in the README's code blocks is run in an empty,
throwaway HOME and CLAUDE_CONFIG_DIR. Then Claude Code is started just far enough to
report which skills it loaded (no login, no API call). Each line gets PASS, FAIL or
COULD-NOT-RUN. A line only passes if the command worked AND, where it should add a
skill, Claude lists one that was not there before.

With a folder, GitHub addresses of that repo are redirected to its last commit, so you
can test before you push. --live installs from GitHub, which is what a user gets.

Versions: the version fields in the repo must agree, and the newest published release
must match the manifest and the README's version history.

Commands are never passed to a shell. Only git clone, mkdir, cp, ln, cd and
"claude plugin marketplace add / install" are run, and only on paths inside the
throwaway folder. Everything else is reported as COULD-NOT-RUN.

Exit codes: 0 no failures; 1 something failed; 2 usage error or nothing could be checked;
3 no failures, but the result is incomplete: something this script needs was missing, or
none of the install lines could be run.
"""

import argparse
import glob
import json
import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

PASS, FAIL, SKIP, WARN = "PASS", "FAIL", "COULD-NOT-RUN", "WARN"
COMMAND_TIMEOUT = 90
PROBE_TIMEOUT = 45

SHELL_LANGS = {"", "bash", "sh", "shell", "zsh", "console", "shellsession", "text"}
PLUGIN_LINE = re.compile(r"^(?:/plugin|claude\s+plugins?)\s+(?:marketplace\s+add|install|i)\s")
# At the start of the line, or after "&&": a quoted command in sample output is not an install line.
CLONE_LINE = re.compile(r"^(?:[^&;|]*&&\s*)*git\s+(?:-\S+\s+)*clone\s")
HELPER_LINE = re.compile(r"^(?:mkdir|cp|ln|cd)\s")
# Commands people write in READMEs that Claude Code does not have.
NO_SUCH_COMMAND = re.compile(r"^(?:claude\s+(?:skills?\s+(?:install|add)|install-skill|install\s+skill)|/skills?\s+install)\b")
OTHER_INSTALL = re.compile(
    r"^(?:npx|bunx|pnpm\s+dlx)\s.*\b(?:add|skills?)\b"
    r"|\b(?:curl|wget)\b.*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b"
    r"|^(?:(?:ba|z)?sh\s+|\./)\S*install\S*"
)
# A variable other than $HOME: usually the body of a "for" loop, which needs a shell.
SHELL_VARIABLE = re.compile(r"\$(?!HOME\b|\{HOME\})\{?[A-Za-z_]")
PLACEHOLDER = re.compile(r"<[A-Za-z][\w ./|-]*>|(?<!\$)\{[A-Za-z_][\w -]*\}")
# Folders Claude Code reads. A path under one of these should make something appear.
CLAUDE_TARGET = re.compile(r"\.claude/(?:skills|commands|agents|plugins)\b")
OTHER_AGENT = re.compile(r"\.(?:cursor|codex|agents|gemini|opencode|kimi)/")
NETWORK_ERROR = re.compile(
    r"Could not resolve host|Failed to connect|Connection timed out|Network is unreachable"
    r"|Connection refused|rate limit", re.I)


class Missing(Exception):
    """The checker itself could not do its job (not a fault in the repo)."""


class Unsupported(Exception):
    """A README line this script will not run."""


# --------------------------------------------------------------------------- README

def code_blocks(text):
    """Yield [(line number, line), ...] for each shell-like fenced block."""
    fence, lang, block = None, "", []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = re.sub(r"^\s*(?:>\s?)*\s*", "", line)
        if fence is None:
            opening = re.match(r"(`{3,}|~{3,})\s*([\w+-]*)", stripped)
            if opening:
                fence, lang, block = opening.group(1), opening.group(2).lower(), []
        elif stripped.startswith(fence) and not stripped.strip(fence[0] + " \t"):
            if lang in SHELL_LANGS and block:
                yield block
            fence = None
        else:
            block.append((number, stripped))


def commands(block):
    """Join backslash continuations, drop prompts, comments and blank lines."""
    pending, start = "", 0
    for number, line in block:
        line = line.strip()
        if not pending:
            start = number
            line = re.sub(r"^\$\s+", "", line)
        if line.endswith("\\"):
            pending += line[:-1] + " "
            continue
        command, pending = (pending + line).strip(), ""
        if command and not command.startswith("#"):
            yield start, re.sub(r"\s+#\s.*$", "", command).strip()


def kind_of(command):
    if NO_SUCH_COMMAND.match(command):
        return "no-such-command"
    if PLUGIN_LINE.match(command):
        return "plugin"
    if CLONE_LINE.match(command):
        return "clone"
    if OTHER_INSTALL.search(command):
        return "other"
    if HELPER_LINE.match(command):
        return "helper"
    return None


def install_groups(text):
    """Split the README's install lines into routes. Each route runs in its own empty
    folder, so that one working route cannot hide a broken one."""
    groups = []
    for block in code_blocks(text):
        group, folders = None, []
        for number, command in commands(block):
            kind = kind_of(command)
            if kind is None:
                continue
            item = (number, command)
            if command.startswith("mkdir") and "&&" not in command:
                folders.append(item)
            if kind == "clone":
                # "mkdir -p ~/.claude/skills" before the clone belongs to the clone, and to every
                # later clone in the same block: a reader pastes the block as a whole.
                if not (group and group["kind"] == "files"
                        and all(c.startswith("mkdir") for _, c in group["lines"])):
                    group = {"kind": "files", "lines": list(folders)}
                    groups.append(group)
            elif kind == "plugin":
                local_source = re.search(r"\sadd\s+(?:\.|~|/)", command)
                if not (group and (group["kind"] == "plugin"
                                   or (group["kind"] == "files" and local_source))):
                    group = {"kind": "plugin", "lines": []}
                    groups.append(group)
            elif kind == "helper":
                if not (group and group["kind"] == "files"):
                    if not (CLAUDE_TARGET.search(command) or OTHER_AGENT.search(command)):
                        continue
                    group = {"kind": "files", "lines": []}
                    groups.append(group)
            else:
                groups.append({"kind": kind, "lines": [item]})
                group = None
                continue
            group["lines"].append(item)
    return [g for g in groups if not all(c.startswith("mkdir") for _, c in g["lines"])]


# --------------------------------------------------------------------------- sandbox

def own_env(**extra):
    """This process's environment without git's own variables. A git hook sets GIT_DIR, and with it
    `git -C folder commit` would write to the caller's repo instead of that folder."""
    return {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **extra}


def run(argv, cwd, env, timeout):
    """Run one program (no shell) and kill its whole process group on timeout."""
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", start_new_session=True)
    except FileNotFoundError:
        raise Missing(f"`{argv[0]}` is not installed")
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise Missing(f"timed out after {timeout}s")
    return proc.returncode, out


class Sandbox:
    def __init__(self, parent, redirects, claude):
        self.root = Path(tempfile.mkdtemp(prefix="route-", dir=parent)).resolve()
        self.home = self.root / "home"
        self.config = self.home / ".claude"
        self.work = self.root / "work"
        self.tmp = self.root / "tmp"
        for folder in (self.config, self.work, self.tmp):
            folder.mkdir(parents=True)
        self.cwd = self.work
        self.claude = claude
        keep = ("PATH", "LANG", "LC_ALL", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
                "http_proxy", "https_proxy", "no_proxy", "SSL_CERT_FILE")
        self.env = {k: os.environ[k] for k in keep if k in os.environ}
        self.env.update({
            "HOME": str(self.home), "CLAUDE_CONFIG_DIR": str(self.config),
            "TMPDIR": str(self.tmp), "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_SSH_COMMAND": "ssh -o BatchMode=yes -o ConnectTimeout=10",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1",
        })
        if redirects:
            config = "".join(
                f'[url "{target}"]\n' + "".join(f"\tinsteadOf = {a}\n" for a in addresses)
                for target, addresses in redirects.items())
            (self.home / ".gitconfig").write_text(config)

    def path(self, token):
        """Where a README path points inside the sandbox. Outside it: refuse."""
        # One pass: on Linux the throwaway HOME is itself under /tmp and must not be mapped again.
        token = re.sub(r"^(?:(~|\$HOME|\$\{HOME\})|(?:/private)?/tmp)(?=/|$)",
                       lambda m: str(self.home if m.group(1) else self.tmp), token)
        if "$" in token or "`" in token or token.startswith("~"):
            raise Unsupported(f"cannot expand `{token}`")
        full = Path(token) if os.path.isabs(token) else self.cwd / token
        real = os.path.realpath(full)
        if real != str(self.root) and not real.startswith(str(self.root) + os.sep):
            raise Unsupported(f"`{token}` is outside the throwaway folder")
        return str(full)

    def argv(self, words):
        """Turn one README command into the argument list to run."""
        program, rest = words[0], words[1:]
        if program in ("claude", "/plugin"):
            if program == "claude":
                rest = rest[1:]  # drop "plugin"
            if rest[:2] == ["marketplace", "add"] and len(rest) >= 3:
                source = rest[2]
                if source.startswith((".", "~", "/")):
                    source = self.path(source)
                return [self.need_claude(), "plugin", "marketplace", "add", source]
            if rest and rest[0] in ("install", "i") and len(rest) >= 2:
                refs = [w for w in rest[1:] if not w.startswith("-") and w not in ("user",)]
                if len(refs) != 1:
                    raise Unsupported("expected one plugin name")
                return [self.need_claude(), "plugin", "install", refs[0]]
            raise Unsupported("not a marketplace add or plugin install")
        if program == "git":
            if rest[:1] != ["clone"]:
                raise Unsupported("only `git clone` is run")
            flags, places, i = [], [], 1
            while i < len(rest):
                word = rest[i]
                if word in ("--depth", "--branch", "-b"):
                    flags += rest[i:i + 2]
                    i += 2
                    continue
                if word in ("-q", "--quiet", "--single-branch", "--recursive",
                            "--recurse-submodules") or word.startswith(("--depth=", "--branch=")):
                    flags.append(word)
                elif word.startswith("-"):
                    raise Unsupported(f"git clone option `{word}` is not run")
                else:
                    places.append(word)
                i += 1
            if not places or len(places) > 2:
                raise Unsupported("expected a repo address and at most one folder")
            url = places[0]
            if not re.match(r"(?:https?://|ssh://|git@[\w.-]+:)", url):
                url = self.path(url)
            target = places[1] if len(places) == 2 else re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1])
            return ["git", "clone", *flags, url, self.path(target)]
        if program in ("mkdir", "cp", "ln"):
            out = [program]
            for word in rest:
                if word.startswith("-"):
                    if not re.fullmatch(r"-[pRraTfnsv]+", word):
                        raise Unsupported(f"{program} option `{word}` is not run")
                    out.append(word)
                    continue
                if "{" in word:
                    raise Unsupported("brace expansion is not run")
                full = self.path(word)
                matches = sorted(glob.glob(full)) if re.search(r"[*?]", word) else []
                for match in matches:
                    self.path(match)
                trailing = "/" if word.endswith(("/", "/.")) and not matches else ""
                if word.endswith("/."):
                    trailing = "/."
                    full = full[:-2] if full.endswith("/.") else full
                out += matches or [full.rstrip("/") + trailing]
            return out
        raise Unsupported(f"`{program}` is not run by this script")

    def need_claude(self):
        if not self.claude:
            raise Missing("the `claude` command is not installed")
        return self.claude

    def probe(self):
        """What Claude Code would load from this HOME: skills, commands, agents, plugins.

        Claude prints this before it contacts the API. The API address points nowhere,
        hooks and plugin MCP servers are off, and the process is stopped after that line.
        """
        env = dict(self.env, ANTHROPIC_BASE_URL="http://127.0.0.1:9", ANTHROPIC_API_KEY="not-a-key")
        argv = [self.need_claude(), "-p", "hi", "--output-format", "stream-json", "--verbose",
                "--no-session-persistence", "--strict-mcp-config",
                "--settings", '{"disableAllHooks": true}']
        try:
            proc = subprocess.Popen(argv, cwd=self.work, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    text=True, errors="replace", start_new_session=True)
        except FileNotFoundError:
            raise Missing(f"`{argv[0]}` is not installed")
        lines = queue.Queue()

        def pump():
            for line in proc.stdout:
                lines.put(line)
            lines.put(None)

        threading.Thread(target=pump, daemon=True).start()
        deadline = time.time() + PROBE_TIMEOUT
        try:
            while True:
                try:
                    line = lines.get(timeout=max(0.1, deadline - time.time()))
                except queue.Empty:
                    raise Missing("Claude did not report what it loaded in time")
                if line is None:
                    raise Missing("Claude stopped before reporting what it loaded")
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("subtype") == "init":
                    found = set(event.get("skills", [])) | set(event.get("slash_commands", []))
                    found |= {f"agent {a}" for a in event.get("agents", [])}
                    plugins = {p.get("source"): p.get("path") for p in event.get("plugins", [])}
                    return found, plugins
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            proc.wait()


def skill_files(folder):
    """Where SKILL.md files are under a folder, for the failure message."""
    found = []
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
        if "SKILL.md" in files:
            found.append(os.path.relpath(os.path.join(base, "SKILL.md"), folder))
    return sorted(found)


def split_command(command):
    """README line -> list of argument lists, split at &&."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = "#"
    parts = [[]]
    try:
        tokens = list(lexer)
    except ValueError as error:  # an apostrophe in a note after the command, for example
        raise Unsupported(f"cannot read the line: {error}")
    for token in tokens:
        if token == "&&":
            parts.append([])
        elif token and set(token) <= set(";|&<>()"):
            raise Unsupported(f"`{token}` needs a shell, which this script does not use")
        else:
            parts[-1].append(token)
    if command.startswith("/plugin"):
        parts[0][0] = "/plugin"
    return [p for p in parts if p]


class Installer:
    def __init__(self, parent, redirects, claude):
        self.parent, self.redirects, self.claude = parent, redirects, claude
        self._baseline = None

    def baseline(self):
        if self._baseline is None:
            self._baseline = Sandbox(self.parent, {}, self.claude).probe()[0]
        return self._baseline

    def run_group(self, group, earlier_adds):
        """Run one install route and return a result for each of its lines."""
        lines = group["lines"]
        results = [{"line": n, "command": c, "status": None, "note": "", "missing": False}
                   for n, c in lines]

        def settle(status, note, missing=False, only_open=True):
            for result in results:
                if result["status"] is None or not only_open:
                    result.update(status=status, note=note, missing=missing)
            return results

        text = " ".join(c for _, c in lines)
        if group["kind"] == "no-such-command":
            return settle(FAIL, "Claude Code has no such command; use `claude plugin marketplace add owner/repo`, "
                                "then `claude plugin install name@marketplace`")
        if group["kind"] == "other":
            return settle(SKIP, "runs code from outside the repo; this script does not run it")
        if PLACEHOLDER.search(text):
            return settle(SKIP, "has a placeholder a reader must fill in")
        if SHELL_VARIABLE.search(text):
            return settle(SKIP, "uses a shell variable or loop, which this script does not expand")
        if group["kind"] == "files" and not CLAUDE_TARGET.search(text):
            if OTHER_AGENT.search(text):
                return settle(SKIP, "installs for another agent; only Claude Code is checked")
            if ".claude/" not in text:
                return settle(SKIP, "puts nothing where Claude Code looks, so it is not an install")

        sandbox = Sandbox(self.parent, self.redirects, self.claude)
        replay = []
        if group["kind"] == "plugin" and not any(" add " in c for _, c in lines):
            replay = earlier_adds
        current = 0
        try:
            for command in replay:
                for words in split_command(command):
                    run(sandbox.argv(words), sandbox.cwd, sandbox.env, COMMAND_TIMEOUT)
            seen = self.baseline() if group["kind"] == "plugin" else None
            for current, (_, command) in enumerate(lines):
                result = results[current]
                installs = []
                for words in split_command(command):
                    if words[0] == "cd":
                        target = sandbox.path(words[1] if len(words) > 1 else "~")
                        if not os.path.isdir(target):
                            raise RuntimeError(f"no such folder: {words[1]}")
                        sandbox.cwd = Path(target)
                        continue
                    argv = sandbox.argv(words)
                    code, out = run(argv, sandbox.cwd, sandbox.env, COMMAND_TIMEOUT)
                    if code != 0:
                        if NETWORK_ERROR.search(out):
                            raise Missing("network: " + last_line(out))
                        hint = ""
                        if argv[0] == "cp" and "No such file" in out and not (sandbox.config / "skills").exists():
                            hint = " (a fresh machine has no ~/.claude/skills: add `mkdir -p ~/.claude/skills`)"
                        raise RuntimeError(f"exit {code}: {last_line(out)}{hint}")
                    if argv[1:4] == ["plugin", "marketplace", "add"]:
                        known = sandbox.config / "plugins" / "known_marketplaces.json"
                        if not known.is_file() or not json.loads(known.read_text()):
                            raise RuntimeError("exit 0, but no marketplace was registered")
                        result["note"] = "marketplace registered"
                    elif argv[1:3] == ["plugin", "install"]:
                        installs.append(argv[3])
                for ref in installs:
                    found, plugins = sandbox.probe()
                    new = sorted(found - seen)
                    seen = found
                    path = next((p for s, p in plugins.items() if s.split("@")[0] == ref.split("@")[0]), None)
                    if new:
                        result["note"] = "Claude now lists: " + ", ".join(new[:6]) + (" ..." if len(new) > 6 else "")
                    elif path and (os.path.isdir(os.path.join(path, "hooks"))
                                   or os.path.isfile(os.path.join(path, ".mcp.json"))):
                        result["note"] = "plugin loads; it has hooks or MCP servers and no skill"
                    else:
                        raise RuntimeError("installed, but Claude finds no skill, command or agent in it")
                result["status"] = PASS
            if group["kind"] == "files":
                self.check_files(sandbox, text, results)
        except Unsupported as error:
            # Lines that already ran cannot be judged without the rest of the route.
            settle(SKIP, str(error), only_open=False)
        except Missing as error:
            results[current].update(status=SKIP, note=str(error), missing=True)
            settle(SKIP, "an earlier line in this route could not run", missing=True)
        except RuntimeError as error:
            results[current].update(status=FAIL, note=str(error))
            settle(SKIP, "an earlier line in this route failed")
        finally:
            shutil.rmtree(sandbox.root, ignore_errors=True)
        if replay:
            results[0]["note"] = (results[0]["note"] + " (after the marketplace add line above)").strip()
        return results

    def check_files(self, sandbox, text, results):
        """A clone or copy route passes only if Claude now lists something new."""
        if not CLAUDE_TARGET.search(text):
            for result in results:
                result["note"] = result["note"] or "ran; adds no skill, so only the exit code was checked"
            return
        last = results[-1]
        try:
            new = sorted(sandbox.probe()[0] - self.baseline())
        except Missing as error:
            last.update(status=SKIP, note=str(error), missing=True)
            return
        if new:
            last["note"] = "Claude now lists: " + ", ".join(new[:6]) + (" ..." if len(new) > 6 else "")
            return
        skills = sandbox.config / "skills"
        nested = skill_files(skills) if skills.is_dir() else []
        where = ("; SKILL.md ended up at ~/.claude/skills/" + nested[0]) if nested else "; no SKILL.md was copied"
        last.update(status=FAIL, note="the commands ran, but Claude finds no skill" + where)


def last_line(output):
    lines = [l.strip() for l in output.splitlines() if l.strip()]
    return lines[-1][:200] if lines else "no output"


def check_install(repo, slug, live, work, claude):
    readme = next((p for p in (repo / "README.md", repo / "readme.md") if p.is_file()), None)
    if readme is None:
        return [{"line": 0, "command": "README.md", "status": FAIL, "note": "no README", "missing": False}]
    text = readme.read_text(encoding="utf-8", errors="replace")
    groups = install_groups(text)
    if not groups:
        return [{"line": 0, "command": "README.md", "status": SKIP,
                 "note": "no install line found in any code block", "missing": False}]
    if not live and not slug:
        raise Missing("no GitHub address found for this folder: add --slug owner/repo, or --live")
    redirects = {} if live else local_redirects(repo, slug, text, work)
    installer = Installer(work, redirects, claude)
    results, adds = [], []
    for group in groups:
        results += installer.run_group(group, list(adds))
        adds += [c for _, c in group["lines"] if re.search(r"marketplace\s+add\s", c)
                 and not PLACEHOLDER.search(c)]
    return sorted(results, key=lambda r: r["line"])


def addresses(slug):
    return [f"https://github.com/{slug}", f"https://github.com/{slug}.git",
            f"git@github.com:{slug}", f"git@github.com:{slug}.git",
            f"ssh://git@github.com/{slug}", f"ssh://git@github.com/{slug}.git"]


def local_redirects(repo, slug, readme, work):
    """A one-commit copy of the repo, and the git settings that send its GitHub address there."""
    copy = Path(tempfile.mkdtemp(prefix="snapshot-", dir=work))
    env = own_env(GIT_CONFIG_NOSYSTEM="1")
    if (repo / ".git").exists():
        archive = work / "head.tar"
        code, out = run(["git", "-C", str(repo), "archive", "-o", str(archive), "HEAD"], str(work), env, 60)
        if code != 0:
            raise Missing("git archive failed: " + last_line(out))
        shutil.unpack_archive(str(archive), str(copy), "tar")
    else:
        shutil.copytree(repo, copy, dirs_exist_ok=True, symlinks=True)
    identity = ["-c", "user.name=check", "-c", "user.email=check@localhost", "-c", "init.templateDir=",
                "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    for step in (["init", "-q"], ["add", "-A", "-f"], ["commit", "-q", "--allow-empty", "-m", "snapshot"]):
        code, out = run(["git", *identity, *step], str(copy), env, 60)
        if code != 0:
            raise Missing("could not snapshot the repo: " + last_line(out))
    redirects = {copy.resolve().as_uri(): addresses(slug)}
    # Git rewrites by prefix. Keep other repos whose names merely start like this one.
    for other in set(re.findall(r"github\.com[/:]([\w.-]+/[\w.-]+)", readme)):
        other = re.sub(r"\.git$", "", other.rstrip("."))
        if other != slug and other.startswith(slug):
            for address in addresses(other):
                redirects[address] = [address]
    return redirects


# --------------------------------------------------------------------------- versions

def read_json(path):
    """A JSON object, or None if the file is missing or is anything else."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def frontmatter_value(path, key):
    match = re.match(r"---\r?\n(.*?)\r?\n---", path.read_text(encoding="utf-8", errors="replace"), re.S)
    if match:
        value = re.search(rf"(?m)^(?:metadata:\s*\n\s+)?{key}:[ \t]*(.+)$", match.group(1))
        if value:
            return value.group(1).strip().strip("\"'")
    return None


def version_tuple(text):
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(x or 0) for x in match.groups()) if match else None


def history_lines(readme):
    """The lines under a "Version history" style heading."""
    level = None
    for line in readme.splitlines():
        heading = re.match(r"(#{1,6})\s+(.*)", line)
        if heading and not (level and re.match(r"[\[`*v]*(?:\d+\.\d+|\d{4}-\d{2}-\d{2})", heading.group(2))):
            if re.search(r"version history|changelog|release notes|^history", heading.group(2), re.I):
                level = len(heading.group(1))
                continue
            if level and len(heading.group(1)) <= level:
                level = None
        if level:
            yield line


def history_versions(readme):
    """Versions of the entries that start with one: "- **1.7.0** (2026-12-24)"."""
    entries = (re.match(r"\s*(?:[-*]\s+|\|\s*|#{1,6}\s+)[*\[`]*v?(\d+\.\d+(?:\.\d+)?)", line) for line in history_lines(readme))
    return [entry.group(1) for entry in entries if entry]


def dated_versions(readme):
    """Versions named on the latest date, in a history whose entries start with one: "- 2026-12-24: v1.7.0".

    None if no entry starts with a date. Such a line can also name other things (a Python version, another
    plugin), so a match shows the version is listed, but no match does not show that it is missing.
    """
    days = {}
    for line in history_lines(readme):
        entry = re.match(r"\s*(?:[-*]\s+|\|\s*|#{1,6}\s+)[*\[`]*(\d{4}-\d{2}-\d{2})\b(.*)", line)
        if entry:
            number = r"[*`]*v?(\d+\.\d+(?:\.\d+)?)(?!\.?\d)"
            text = entry.group(2)
            # "1.6.0 -> 1.7.0": only the number after the arrow is new.
            named = re.findall(rf"(?:->|→)\s*{number}", text) or (
                re.findall(r"(?<![\d.])v?(\d+\.\d+\.\d+)(?!\.?\d)", text)
                + re.findall(r"(?:\bv|\*\*|\|\s*)(\d+\.\d+)(?!\.?\d)", text))
            days.setdefault(entry.group(1), []).extend(named)
    return days[max(days)] if days else None


def manifests(repo):
    """One entry per plugin: its name and every file that states its version."""
    market = read_json(repo / ".claude-plugin" / "marketplace.json") or {}
    plugins, problems = [], []
    entries = market.get("plugins")
    for entry in entries if isinstance(entries, list) else []:
        source = entry.get("source") if isinstance(entry, dict) else None
        if not isinstance(source, str):
            continue
        folder = repo / source
        fields = {}
        if entry.get("version"):
            fields["marketplace.json"] = entry["version"]
        manifest = read_json(folder / ".claude-plugin" / "plugin.json")
        if manifest:
            if manifest.get("name") != entry.get("name"):
                problems.append(f"marketplace.json calls it `{entry.get('name')}`, plugin.json "
                                f"`{manifest.get('name')}`")
            if manifest.get("version"):
                fields["plugin.json"] = manifest["version"]
        skills = [folder / "SKILL.md"] if (folder / "SKILL.md").is_file() else sorted(folder.glob("skills/*/SKILL.md"))
        if len(skills) == 1 and frontmatter_value(skills[0], "version"):
            fields["SKILL.md"] = frontmatter_value(skills[0], "version")
        plugins.append({"name": entry.get("name"), "folder": folder, "fields": fields})
    if not plugins:
        manifest = read_json(repo / ".claude-plugin" / "plugin.json") or {}
        fields = {}
        if manifest.get("version"):
            fields["plugin.json"] = manifest["version"]
        if (repo / "SKILL.md").is_file() and frontmatter_value(repo / "SKILL.md", "version"):
            fields["SKILL.md"] = frontmatter_value(repo / "SKILL.md", "version")
        plugins.append({"name": manifest.get("name") or repo.name, "folder": repo, "fields": fields})
    if len(plugins) == 1:
        only = plugins[0]
        package = read_json(repo / "package.json") or {}
        if package.get("version"):
            only["fields"]["package.json"] = package["version"]
        if (repo / "VERSION").is_file():
            only["fields"]["VERSION"] = (repo / "VERSION").read_text().strip()
    return plugins, problems


def published_release(slug):
    """Tag of the newest published release, or None if there is none."""
    if shutil.which("gh"):
        code, out = run(["gh", "api", f"repos/{slug}/releases/latest", "--jq", ".tag_name"],
                        os.getcwd(), own_env(), 30)
        if code == 0:
            return out.strip().splitlines()[-1]
        if "HTTP 404" in out:
            return None
        raise Missing("could not read releases: " + last_line(out))
    try:
        with urllib.request.urlopen(f"https://api.github.com/repos/{slug}/releases/latest", timeout=20) as reply:
            return json.load(reply)["tag_name"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise Missing(f"could not read releases: HTTP {error.code}")
    except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
        raise Missing(f"could not read releases: {error}")


def covers(entry, version):
    """A history entry "3.11" stands for 3.11.0, 3.11.1 and so on."""
    entry = entry.split(".")
    return version.lstrip("v").split(".")[:len(entry)] == entry


def check_versions(repo, slug, release=None, claude=None):
    results = []

    def add(status, what, note, missing=False):
        results.append({"check": what, "status": status, "note": note, "missing": missing})

    for path in [repo / "package.json", *sorted(repo.glob(".claude-plugin/*.json")),
                 *sorted(repo.glob("plugins/*/.claude-plugin/*.json"))]:
        if path.is_file() and read_json(path) is None:
            add(FAIL, "manifest", f"{path.relative_to(repo)} is not a valid JSON object")
    plugins, problems = manifests(repo)
    for problem in problems:
        add(FAIL, "plugin names", problem)
    for plugin in plugins:
        fields = plugin["fields"]
        label = f"version fields ({plugin['name']})"
        if not fields:
            continue
        listed = ", ".join(f"{k} {v}" for k, v in fields.items())
        add(PASS if len(set(fields.values())) == 1 else FAIL, label, listed)
        suite = read_json(plugin["folder"] / "eval-suite.json") or (
            read_json(repo / "eval-suite.json") if len(plugins) == 1 else None)
        if suite and suite.get("version") and str(suite["version"]) not in fields.values():
            add(WARN, f"eval-suite.json ({plugin['name']})", f"says {suite['version']}, the plugin says {listed}")

    readme_path = repo / "README.md"
    readme = readme_path.read_text(encoding="utf-8", errors="replace") if readme_path.is_file() else ""
    history, dated, history_file = history_versions(readme), dated_versions(readme), "README"
    if not history and dated is None and (repo / "CHANGELOG.md").is_file():
        log = (repo / "CHANGELOG.md").read_text(encoding="utf-8", errors="replace")
        # A changelog's own title counts as the heading, so look at its version headings too.
        log = "## Changelog\n" + re.sub(r"(?m)^#\s.*$", "", log)
        history, dated, history_file = history_versions(log), dated_versions(log), "CHANGELOG"
    current = None
    if len(plugins) == 1 and plugins[0]["fields"]:
        fields = plugins[0]["fields"]
        current = fields.get("plugin.json") or next(iter(fields.values()))
        if history or dated is not None:
            listed = any(covers(entry, current) for entry in history + (dated or []))
            unsure = "" if dated is None else " in a form this script reads; look at the newest entry"
            add(PASS if listed else FAIL if dated is None else WARN, f"{history_file} version history",
                f"lists {current}" if listed else f"does not list {current}{unsure}")

    if release is None:
        if not slug:
            add(SKIP, "published release", "no GitHub address for this repo")
            release = ""
        else:
            try:
                release = published_release(slug)
            except Missing as error:
                add(SKIP, "published release", str(error), missing=True)
                release = ""
    if release is None:
        if "github/v/release/" in readme:
            add(FAIL, "published release", "the README has a release badge, but nothing is released")
    elif release:
        tag = version_tuple(release)
        newest = max(history, key=version_tuple) if history else None
        if dated is not None:
            listed = any(covers(entry, release) for entry in dated)
            add(PASS if listed else WARN, f"release against {history_file}", f"release {release}, "
                + ("named on the latest date in the history" if listed else "not found on the latest date in the history"))
        elif newest and not covers(newest, release):
            # In a repo with several plugins, the history may list each plugin's own versions.
            add(WARN if len(plugins) > 1 else FAIL, f"release against {history_file}", f"release {release}, its history goes up to {newest}")
        elif newest:
            add(PASS, f"release against {history_file}", f"release {release}, history {newest}")
        if current and version_tuple(current) != tag:
            behind = tag and version_tuple(current) and tag < version_tuple(current)
            add(FAIL, "release against manifest", f"release {release}, manifest {current}"
                + ("; cut the release after merging" if behind else ""))
        elif current:
            add(PASS, "release against manifest", f"release {release}")

    stamps = []
    for doc in sorted(repo.rglob("*.md")):
        if any(part in (".git", "node_modules", "tests") for part in doc.relative_to(repo).parts):
            continue
        for match in re.finditer(r"Last verified against[ :]+([A-Z][\w ]*?v?\d+(?:\.\d+)+)",
                                 doc.read_text(encoding="utf-8", errors="replace")):
            stamps.append((doc.relative_to(repo), match.group(1)))
    installed = None
    if claude and any(s.startswith("Claude Code") for _, s in stamps):
        code, out = run([claude, "--version"], os.getcwd(), own_env(), 30)
        installed = version_tuple(out) if code == 0 else None
    for doc, stamp in stamps:
        old = installed and stamp.startswith("Claude Code") and version_tuple(stamp) < installed
        add(WARN if old else PASS, f"verified stamp ({doc})",
            f"{stamp}; this machine runs {'.'.join(map(str, installed))}, so check again" if old else stamp)
    return results


# --------------------------------------------------------------------------- command line

def repo_slug(repo):
    """owner/name from the git remote, else from the manifest."""
    sources = []
    if (repo / ".git").exists():
        code, out = run(["git", "-C", str(repo), "remote", "get-url", "origin"], str(repo), own_env(), 30)
        sources += [out] if code == 0 else []
    for manifest in [repo / ".claude-plugin" / "plugin.json", *repo.glob("plugins/*/.claude-plugin/plugin.json")]:
        data = read_json(manifest) or {}
        if isinstance(data.get("repository"), str):
            sources.append(data["repository"])
    for source in sources:
        match = re.search(r"github\.com[/:]([\w.-]+/[\w.-]+?)(?:\.git)?/?\s*$", source)
        if match:
            return match.group(1)
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", help="a local folder, or owner/repo on GitHub")
    parser.add_argument("--live", action="store_true", help="install from GitHub, not from the local commit")
    parser.add_argument("--slug", help="owner/repo, if it cannot be read from the folder")
    parser.add_argument("--release", help="compare with this release tag instead of asking GitHub")
    parser.add_argument("--no-install", action="store_true")
    parser.add_argument("--no-versions", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    claude = os.environ.get("CLAUDE_BIN") or shutil.which("claude")

    with tempfile.TemporaryDirectory(prefix="check-repo-") as temp:
        work = Path(temp).resolve()
        repo, live, slug = Path(args.repo).expanduser(), args.live, args.slug
        if not repo.is_dir():
            if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
                parser.error(f"not a folder or owner/repo: {args.repo}")
            slug, live, repo = args.repo, True, work / "clone"
            code, out = run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{slug}.git", str(repo)],
                            str(work), own_env(GIT_TERMINAL_PROMPT="0"), 90)
            if code != 0:
                print(f"check_repo: cannot clone {slug}: {last_line(out)}", file=sys.stderr)
                return 2
        repo = repo.resolve()
        slug = slug or repo_slug(repo)
        report = {"repo": slug or repo.name, "tested": "GitHub" if live else "local last commit",
                  "install": [], "versions": []}
        if not live and (repo / ".git").exists():
            code, out = run(["git", "-C", str(repo), "status", "--porcelain"], str(repo), own_env(), 30)
            report["uncommitted_not_tested"] = len(out.splitlines()) if code == 0 else 0
        try:
            if not args.no_install:
                report["install"] = check_install(repo, slug, live, work, claude)
        except Missing as error:
            report["install"] = [{"line": 0, "command": "setup", "status": SKIP,
                                  "note": str(error), "missing": True}]
        if not args.no_versions:
            report["versions"] = check_versions(repo, slug, args.release, claude)

    everything = report["install"] + report["versions"]
    count = {s: sum(r["status"] == s for r in everything) for s in (PASS, FAIL, SKIP, WARN)}
    report["counts"] = count
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['repo']}  (tested: {report['tested']})")
        if report.get("uncommitted_not_tested"):
            print(f"  {report['uncommitted_not_tested']} uncommitted file(s) are not part of the install test")
        if report["install"]:
            print("Install lines")
            for r in report["install"]:
                print(f"  {r['status']:13}  README.md:{r['line']}  {r['command']}")
                if r["note"]:
                    print(f"                 {r['note']}")
        if report["versions"]:
            print("Versions")
            for r in report["versions"]:
                print(f"  {r['status']:13}  {r['check']}: {r['note']}")
        print("  ".join(f"{k} {v}" for k, v in count.items()))

    if count[FAIL]:
        return 1
    if any(r["missing"] for r in everything):
        return 3
    if not count[PASS]:
        return 2
    if report["install"] and not any(r["status"] == PASS for r in report["install"]):
        return 3  # only the versions were checked
    return 0


if __name__ == "__main__":
    sys.exit(main())
