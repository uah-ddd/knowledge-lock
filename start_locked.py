"""Start a knowledge-locked agent: its own Claude process, in its own folder, with only what it was given.

  python start_locked.py <new folder> <lock.md> --project <root> --module <path in the project> [<path> ...] [options]
  python start_locked.py <folder>     <message.md> --go-on [--show <file> ...]      goes on with the same agent and options

The agent gets the text of the lock as its order, a copy of the module and shared definitions (--give). It reads and writes there; it runs nothing.
When it is done this script runs the tests on what was delivered, in a private copy of the project; the agent does not hear of them.
What the tests make (--back) is kept for the main agent, which can show the agent something with --show: a picture, a measurement.
The original project is never changed.
Beside the folder, in <folder>.log/: ORDER.md, ANSWER.md, REPORT.json, RUN.jsonl, tests/.  Python 3.11+ and Claude Code are needed.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WIN = os.name == "nt"
HEAVY = {".git", "node_modules", ".venv", "venv", "__pycache__"}

def options():
    p = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("lock", type=Path)
    p.add_argument("--project", type=Path)
    p.add_argument("--module", nargs="+", help="folders or files the agent develops; they need not exist yet")
    p.add_argument("--give", nargs="*", default=[], help="shared definitions it may read: types, schema, API description")
    p.add_argument("--hide", nargs="*", default=[], help="file names in the module the agent does not get")
    p.add_argument("--test", nargs="*", default=[], metavar="NAME=COMMAND", help="run on the delivered files, in the root of the private copy")
    p.add_argument("--back", nargs="*", default=[], help="files a test makes that you want to see, e.g. shots/**/*.png")
    p.add_argument("--show", nargs="*", type=Path, default=[], help="files for the agent to look at, from anywhere; it finds them in seen/")
    p.add_argument("--link", nargs="*", default=[], help="folders used in place, not copied: node_modules, .venv")
    p.add_argument("--add", nargs="*", default=[], help="ignored files the tests need, e.g. .env.test; never real credentials")
    p.add_argument("--known", nargs="*", default=[], help="file names in the lock that are fine although the agent has no such file")
    p.add_argument("--prepare", default="", help="one command before the first test, e.g. npm run build:types")
    p.add_argument("--test-minutes", type=float, default=5)
    p.add_argument("--minutes", type=float, default=30)
    p.add_argument("--model", default="")
    p.add_argument("--check", action="store_true", help="only look for traces of other places in the lock")
    p.add_argument("--go-on", action="store_true")
    a = p.parse_args()
    kept = a.folder.resolve().with_name(a.folder.resolve().name + ".log") / "OPTIONS.json"
    if a.go_on and kept.is_file():  # the options of the start still hold, new ones replace them
        p.set_defaults(**json.loads(kept.read_text(encoding="utf-8")))
        a = p.parse_args()
    if not a.project or not a.module:
        p.error("--project and --module are needed")
    a.project = Path(a.project)
    return a


def files_in(root, part):
    """Relative paths of the files of one part of the project."""
    top = root / part
    if top.is_file():
        return [Path(part)]
    found = []
    for folder, dirs, names in os.walk(top):
        dirs[:] = [d for d in dirs if d not in HEAVY and not Path(folder, d).is_symlink() and not is_junction(Path(folder, d))]
        found += [Path(folder, n).relative_to(root) for n in names]
    return found


def is_junction(path):
    return bool(getattr(path, "is_junction", lambda: False)())


def project_files(root):
    """What Git would keep; without Git everything except the heavy folders. Never .env."""
    git = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z", "--", "."],
                         capture_output=True) if (shutil.which("git") and (root / ".git").exists()) else None
    if git and git.returncode == 0:
        found = [Path(x.decode("utf-8")) for x in git.stdout.split(b"\0") if x]
    else:
        found = files_in(root, ".")
    return [f for f in found if (root / f).is_file() and not secret(f.name)]


def secret(name):
    return name.startswith(".env") and not name.endswith((".example", ".sample", ".template"))


def copy(source, target, files):
    for f in files:
        (target / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / f, target / f)


def traces(lock, given, module, new):
    """What in the lock would make the agent think of a place it does not have."""
    found = []
    for n, line in enumerate(lock.splitlines(), 1):
        line = re.sub(r"\bhttps?://\S+", "", line)
        hits = re.findall(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s`\"')]*|(?<![\w.:/])/(?:home|Users|mnt|opt|var|root)/[^\s`\"')]*|\.\./[^\s`\"')]*", line)
        names = re.findall(r"[\w./-]*[\w-]+\.(?:[jt]sx?|vue|svelte|py|go|rs|java|kt|rb|php|cs|cpp|sql|proto|md|html|css|json|ya?ml|toml|sh|ps1|cmd)\b", line)
        # files the agent is to create: below its module, or a bare name when a whole module is new
        hits += [x for x in names if x.split("/")[-1] not in given and not (new and "/" not in x)
                 and not any(x == m or x.startswith(m + "/") for m in module)]
        found += [f"line {n}: {x}" for x in hits]
    return found


def run(command, cwd, minutes, log):
    """A command of the user's project. Returns (exit code, output); nothing it started survives."""
    with log.open("wb") as out:
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if WIN else {"start_new_session": True}
        process = subprocess.Popen(command, cwd=cwd, shell=True, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **extra)
        try:
            code = process.wait(minutes * 60)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            stop(process)
    text = log.read_bytes().decode("utf-8", "replace")
    for form in (str(cwd) + os.sep, cwd.as_posix() + "/", str(cwd)):
        text = text.replace(form, "")
    return code, text if code is not None else text + f"\n(stopped after {minutes:g} minutes)"


def stop(process):
    if WIN:
        if process.poll() is None:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    process.wait()


class Stage:
    """The private copy of the project in which the tests run."""

    def __init__(self, a, folder):
        self.a, self.folder, self.top = a, folder, Path(tempfile.mkdtemp(prefix="locked-")).resolve()
        self.root, self.links = self.top / "project", []
        self.tests = dict(t.split("=", 1) for t in a.test)
        copy(a.project, self.root, project_files(a.project))
        for part in a.add:
            copy(a.project, self.root, files_in(a.project, part))
        for part in a.link:
            source, target = (a.project / part).resolve(), self.root / part
            if not source.is_dir():
                raise SystemExit(f"nothing to link: {source}")
            target.parent.mkdir(parents=True, exist_ok=True)
            if WIN:
                subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(source)], check=True, capture_output=True)
            else:
                target.symlink_to(source, target_is_directory=True)
            self.links.append(target)
        # hidden files stay here, the agent does not know them
        self.mine = [f for m in a.module for f in files_in(self.root, m) if f.name not in a.hide]
        self.kept = {f: (self.root / f).read_bytes() for m in a.module for f in files_in(self.root, m) if f.name in a.hide}
        if a.prepare:
            code, text = run(a.prepare, self.root, a.test_minutes, self.top / "log")
            if code:
                self.close()
                raise SystemExit("--prepare failed:\n" + text[-3000:])

    def test(self, name, keep):
        """Runs one test on the delivered files; its output and the files it made go to keep."""
        for f in self.mine:
            (self.root / f).unlink(missing_ok=True)
        self.mine = [f for m in self.a.module for f in files_in(self.folder, m) if f not in self.kept]
        copy(self.folder, self.root, self.mine)
        for f, content in self.kept.items():
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            (self.root / f).write_bytes(content)
        begin = time.time() - 1
        code, text = run(self.tests[name], self.root, self.a.test_minutes, self.top / "log")
        shutil.rmtree(keep, ignore_errors=True)
        keep.mkdir(parents=True)
        (keep / "output.txt").write_text(text, encoding="utf-8")
        copy(self.root, keep, [f.relative_to(self.root) for pattern in self.a.back for f in self.root.glob(pattern)
                               if f.is_file() and f.stat().st_mtime >= begin])
        return code

    def close(self):
        for link in self.links:  # the link only, never what it points to
            link.rmdir() if WIN else link.unlink()
        shutil.rmtree(self.top, ignore_errors=True)


def order_text(a, lock):
    lines = [f"This folder is your project. You develop: {', '.join(a.module)}."]
    if (new := [m for m in a.module if not (a.folder / m).exists()]):
        lines.append(f"Not there yet, you create it: {', '.join(new)}.")
    if a.give:
        lines.append(f"Shared definitions, to read: {', '.join(a.give)}.")
    lines += ["", "Your work is the code itself: the right design, every case thought through, clear to read. It is written, not executed, here; somebody else tries it out afterwards and comes back to you with what they find. When it is written, read it once more from the top as a strict reviewer who has the text below in hand, and go through the unpleasant cases line by line."]
    return "\n".join(lines) + f"""

{lock.strip()}

# WHAT ONLY SHOWS IN USE
Some things cannot be known by reading: how something looks, sounds or feels, how fast it really is, how a device or a service really answers. Decide as well as you can, and end your answer with TO BE TRIED. Per point: WHAT to look at or measure and in which situation, WHAT YOU EXPECT, and WHERE in the code to turn if it is different. Nothing of the kind, no list.

# IF ANOTHER MODULE SHOULD CHANGE TOO
First make your own part right as things are; what you deliver holds no correction of others.
If a change of another module would make a real difference, write lab/REQUESTS.md. Per wish: MODULE, WHAT should be different seen from here, WHY, HOW MUCH you expect it to bring and how you get to that number. Put your files as they would be then under lab/if/ with their paths (lab/if/{a.module[0]}...), so that it can be tried out. No difference, no wish.
"""


def look_back(a, log):
    """What the agent opened that was not its own, and what it answered."""
    home, temp, result, outside = a.folder.resolve(), Path(tempfile.gettempdir()).resolve(), None, []
    for line in (log / "RUN.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            result = event
        content = (event.get("message") or {}).get("content") if event.get("type") == "assistant" else None
        for part in content if isinstance(content, list) else []:
            if part.get("type") != "tool_use":
                continue
            used = part["input"]
            paths = [str(used[k]) for k in ("file_path", "path") if used.get(k)]
            paths += re.findall(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s\"';|)]*|(?<!\S)/[a-z]+/\S+|\.\./\S*", str(used.get("command", "")))
            for x in paths:
                full = (home / (re.sub(r"^/([a-z])/", r"\1:/", x) if WIN else x)).resolve()
                # its own long outputs and scratch files are its own work, wherever they lie
                if not full.is_relative_to(home) and not full.is_relative_to(temp) and "tool-results" not in x:
                    outside.append({"tool": part["name"], "input": used})
                    break
    return result, outside


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    a = options()
    a.folder, a.project = a.folder.resolve(), a.project.resolve()
    a.module = [Path(m).as_posix().rstrip("/") for m in a.module]
    for path in (a.lock, *a.show, a.project, *[a.project / m for m in a.give + a.add]):
        if not path.exists():
            sys.exit(f"missing: {path}")
    if a.folder.is_relative_to(a.project):
        sys.exit("the folder of the agent must not lie inside the project")
    lock = a.lock.read_text(encoding="utf-8")
    own = [f for m in a.module + a.give for f in files_in(a.project, m) if f.name not in a.hide]
    found = traces(lock, {f.name for f in own + a.show} | set(a.known) | {"REQUESTS.md"},
                   a.module, any(not (a.project / m).exists() for m in a.module))
    if found:
        sys.exit("The lock points to places the agent does not have. Say what is meant instead (or --known <name>):\n  " + "\n  ".join(found[:40]))
    if a.check:
        return print("no traces of another place")
    if a.folder.exists() != a.go_on:
        sys.exit(f"{a.folder} " + ("does not exist" if a.go_on else "exists already; it was left as it is"))
    claude = os.environ.get("LOCKED_CLAUDE") or shutil.which("claude")
    if not claude:
        sys.exit("Claude Code is needed")

    log, lab = a.folder.with_name(a.folder.name + ".log"), a.folder / "lab"
    if not a.go_on:
        copy(a.project, a.folder, own)
        lab.mkdir(parents=True)
        for m in a.module:
            (a.folder / m).parent.mkdir(parents=True, exist_ok=True)
    log.mkdir(exist_ok=True)
    keep = {k: v for k, v in vars(a).items() if k not in ("folder", "lock", "show", "check", "go_on")}
    (log / "OPTIONS.json").write_text(json.dumps({**keep, "project": str(a.project)}, ensure_ascii=False, indent=2), encoding="utf-8")
    start = {f: (a.project / f).read_bytes() for m in a.module for f in files_in(a.project, m) if f.name not in a.hide}
    prompt = lock if a.go_on else order_text(a, lock)
    shutil.rmtree(a.folder / "seen", ignore_errors=True)
    for f in a.show:
        (a.folder / "seen").mkdir(exist_ok=True)
        shutil.copy(f, a.folder / "seen" / f.name)
    if a.show:
        prompt += "\n\nTo look at: " + ", ".join(f"seen/{f.name}" for f in a.show) + "\n"
    (log / "ORDER.md").write_text(prompt, encoding="utf-8")
    command = [claude, "-p", *(["--continue"] if a.go_on else []), "--permission-mode", "acceptEdits",  # edits in the folder only
               "--setting-sources", "project,local", "--strict-mcp-config", "--output-format", "stream-json", "--verbose",
               "--tools", "Read", "Edit", "Write", "Glob", "Grep"] + (["--model", a.model] if a.model else [])
    stage, late, final = Stage(a, a.folder), False, {}
    try:
        with (log / "ORDER.md").open("rb") as text, (log / "RUN.jsonl").open("wb") as out, (log / "errors.txt").open("wb") as err:
            # its order is all it knows: no notes from other sessions
            quiet = {**os.environ, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
            agent = subprocess.Popen(command, cwd=a.folder, env=quiet, stdin=text, stdout=out, stderr=err, **({} if WIN else {"start_new_session": True}))
            try:
                agent.wait(a.minutes * 60)
            except subprocess.TimeoutExpired:
                late = True
            finally:
                stop(agent)
        for name in stage.tests:  # do not believe, look
            final[name] = stage.test(name, log / "tests" / re.sub(r"[^A-Za-z0-9_-]", "_", name))
    finally:
        stage.close()

    result, outside = look_back(a, log)
    now = {f: (a.folder / f).read_bytes() for m in a.module for f in files_in(a.folder, m)}
    changed = sorted(f.as_posix() for f in start.keys() | now.keys() if start.get(f) != now.get(f))
    moved = sorted(f.as_posix() for f, was in start.items() if not (a.project / f).is_file() or (a.project / f).read_bytes() != was)
    refused = [{"tool": d["tool_name"], "input": d["tool_input"]} for d in (result or {}).get("permission_denials", [])]
    report = {"finished": bool(result) and not late, "changed": changed, "tests": final, "outside": outside, "refused": refused,
              "project_changed_meanwhile": moved,
              "cost_usd": (result or {}).get("total_cost_usd")}
    (log / "REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (log / "ANSWER.md").write_text(str((result or {}).get("result", "")), encoding="utf-8")
    if result is None:
        print("NOT FINISHED in time; its work so far is in the folder" if late else
              "Claude did not start properly: " + (log / "errors.txt").read_text(encoding="utf-8", errors="replace")[-1500:])
    else:
        print(result.get("result", ""))
    for wishes in [f for f in (lab / "REQUESTS.md", a.folder / "REQUESTS.md") if f.is_file()]:
        print("\n=== REQUESTS FOR OTHER MODULES ===\n" + wishes.read_text(encoding="utf-8"))
    if (new := [m for m in a.module if not (a.project / m).exists()]):
        print(f"\nnew, not in the project so far: {', '.join(new)}")
    print(f"\n=== CHECKED BY THE SCRIPT ===\nchanged: {', '.join(changed) or 'nothing'}"
          f"\ntests on the delivered files: {', '.join(f'{n} ' + ('ok' if c == 0 else f'FAILED (exit {c})') for n, c in final.items()) or 'none'}"
          f"\nlooks outside: {len(outside)}, refused: {len(refused)}"
          + (f"\nTHE PROJECT CHANGED MEANWHILE: {', '.join(moved)}" if moved else "") + f"\nfolder {a.folder}, log {log}")
    sys.exit(0 if report["finished"] and not (result or {}).get("is_error") and all(c == 0 for c in final.values()) else 1)


if __name__ == "__main__":
    main()
