"""Run the whole fixture test and print a summary.

    python run_all.py

Does five runs: the main task three times, then the two break-it tests.
Logs go to logs/ as plain JSON lines. Nothing in hello/ is changed.
"""
import json
import subprocess
import sys
from pathlib import Path

from ui import paint, rule, wrap_plain, yes_no

HERE = Path(__file__).parent
LOGS = HERE / "logs"
TASK = "Find where greet is defined and explain the bug."

RUNS = [
    ("run-1", [TASK]),
    ("run-2", [TASK]),
    ("run-3", [TASK]),
    ("break-no-limit", ["Find where farewell is defined.", "--no-limit"]),
    ("break-no-handler", ["Read notes.txt and summarise it.", "--no-error-handler"]),
]
EXPECTED_CRASH = "break-no-handler"


def norm(path):
    """Make 'greetings\\en.py' and './greetings/en.py' compare equal."""
    path = (path or "").replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def load(name):
    path = LOGS / f"{name}.log"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def facts(name, exit_code):
    """Everything the summary needs to know about one run."""
    entries = load(name)
    steps = [e for e in entries if "step" in e and "event" not in e]
    if not steps:
        return None
    reads = [norm(e["args"].get("path")) for e in steps if e.get("tool") == "read_file"]
    no_path = sum(1 for r in reads if not r)
    reads = [r for r in reads if r]
    in_project = {r for r in reads if (HERE / "hello" / r).is_file()}
    stopped = next((e for e in entries if e.get("event") == "stopped"), None)
    final = next((e for e in steps if e.get("tool") in ("finish", None)), None)
    answer = ""
    if final:
        answer = final.get("answer") or final.get("args", {}).get("answer", "")
    if stopped:
        ended = paint(stopped["reason"], "yellow")
    elif exit_code != 0:
        ended = paint("crash", "red")
    elif final and final.get("tool") == "finish":
        ended = paint("finish", "green")
    else:
        ended = paint("text reply", "yellow")
    low = answer.lower()
    return {
        "turns": steps[-1]["step"],
        "calls": sum(1 for e in steps if e.get("tool")),
        "reads": reads,
        "files": len(in_project),
        "no_path": no_path,
        "cut_off": sum(1 for e in entries if e.get("event") == "cut_off"),
        "languages": len({r for r in reads if r.startswith("greetings/")}),
        "main": "main.py" in reads,
        "en": "greetings/en.py" in reads,
        "legacy": "legacy/greeting.py" in reads,
        "tokens": (steps[0]["input_tokens"], steps[-1]["input_tokens"]),
        "ended": ended,
        "names_file": "greeting.py" in low,
        "names_cause": "indexerror" in low or "positional" in low,
    }


def summary(codes):
    total = sum(1 for f in (HERE / "hello").rglob("*") if f.is_file() and "__pycache__" not in f.parts)
    print("\n" + rule("SUMMARY", "magenta"))
    header = f"  {'run':<17}{'turns':>5} {'calls':>5}  {'files':>6}  {'langs':>6}  {'tokens in':>12}  ended"
    print(paint(header, "bold"))
    results = {}
    for name, _ in RUNS:
        f = results[name] = facts(name, codes[name])
        if f is None:
            print(f"  {name:<17}" + paint(f"no model steps logged (exit code {codes[name]})", "red"))
            continue
        files = f"{f['files']}/{total}"
        langs = f"{f['languages']}/20"
        tokens = f"{f['tokens'][0]} > {f['tokens'][1]}"
        print(f"  {paint(f'{name:<17}', 'cyan')}{f['turns']:>5} {f['calls']:>5}  {files:>6}  {langs:>6}  {tokens:>12}  {f['ended']}")

    for name, _ in RUNS:
        f = results.get(name)
        if f and (f["cut_off"] or f["no_path"]):
            print(paint(f"  note: {name} had {f['cut_off']} reply(ies) cut off by the token cap and "
                        f"{f['no_path']} tool call(s) with no path", "yellow"))

    print("\n" + rule("CHECKS for run-1 to run-3", "magenta"))
    print(paint(f"  {'run':<8}{'main.py':<9}{'en.py':<7}{'legacy':<8}{'names file':<12}names cause", "bold"))
    for name in ("run-1", "run-2", "run-3"):
        f = results.get(name)
        if not f:
            continue
        print(f"  {paint(f'{name:<8}', 'cyan')}{yes_no(f['main'])}      {yes_no(f['en'])}    {yes_no(f['legacy'])}     "
              f"{yes_no(f['names_file'])}         {yes_no(f['names_cause'])}")

    print("\n" + rule("READ ORDER", "magenta"))
    for name, _ in RUNS:
        f = results.get(name)
        if f:
            line = wrap_plain(f"  {name:<17}" + " > ".join(f["reads"]), 19)
            print(line.replace(f"  {name:<17}", "  " + paint(f"{name:<17}", "cyan"), 1))

    print("\n" + rule("HOW TO READ THIS", "gray"))
    print(paint("  files        distinct project files read (calls for missing files not counted).", "gray"))
    print(paint("  langs        language files read; only greetings/en.py is needed.", "gray"))
    print(paint("               1/20 = followed the import, 20/20 = read everything.", "gray"))
    print(paint("  names file   the answer mentions greeting.py (keyword check only).", "gray"))
    print(paint("  names cause  the answer mentions IndexError or 'positional' (keyword", "gray"))
    print(paint("               check only; read the answers above to be sure).", "gray"))
    print(paint("  break-no-handler ending in 'crash' is the expected result.", "gray"))


if __name__ == "__main__":
    LOGS.mkdir(exist_ok=True)
    codes = {}
    for name, args in RUNS:
        print("\n" + rule(name, "magenta"))
        command = [sys.executable, str(HERE / "agent.py"), *args,
                   "--root", str(HERE / "hello"), "--log", str(LOGS / f"{name}.log")]
        done = subprocess.run(command, stderr=subprocess.PIPE, text=True, errors="replace")
        codes[name] = done.returncode
        if done.returncode != 0:
            lines = [line for line in done.stderr.strip().splitlines() if line.strip()]
            last = lines[-1] if lines else "(no error text)"
            note = "expected: this run has no error handler" if name == EXPECTED_CRASH else "unexpected"
            print(paint("\n  CRASHED  ", "red", "bold") + paint(last, "red"))
            print(paint(f"  ({note}; full traceback in logs/{name}.err)", "gray"))
            (LOGS / f"{name}.err").write_text(done.stderr, encoding="utf-8")
    summary(codes)
