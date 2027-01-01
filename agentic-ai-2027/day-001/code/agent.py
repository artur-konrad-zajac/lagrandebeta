"""Minimal tool-calling agent for testing the Day 1 Hello World fixture.

No framework: one loop, three tools (list_dir, read_file, finish).
Every model decision is written to a log file as one JSON line.

Usage:
    python agent.py "Find where greet is defined and explain the bug." --log logs/run-1.log
Flags for the break-it tests:
    --no-limit           drop the 15-step limit (a hard cap of 40 still applies)
    --no-error-handler   let a failing tool crash the program
"""
import argparse
import json
import os
from pathlib import Path

from ui import block, paint, rule

MODEL = os.environ.get("MODEL", "claude-sonnet-5-6")
MAX_STEPS = 15
MAX_REPLY_TOKENS = 4096  # room for a reply that batches many tool calls
HARD_CAP = 40  # safety net for --no-limit, so a runaway loop cannot spend freely

SYSTEM = (
    "You are a code-reading agent. Inspect the project with the tools, "
    "then call finish with your answer. You cannot run code."
)

TOOLS = [
    {
        "name": "list_dir",
        "description": "List the files and folders in a project folder.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Folder, relative to the project root. Use '.' for the root."}},
            "required": ["path"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a text file from the project.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "File path, relative to the project root."}},
            "required": ["path"],
        },
    },
    {
        "name": "finish",
        "description": "End the task and give the final answer.",
        "input_schema": {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
        },
    },
]


def resolve(root: Path, rel: str) -> Path:
    """Keep every path inside the project folder."""
    path = (root / rel).resolve()
    if path != root and root not in path.parents:
        raise ValueError(f"path outside the project: {rel}")
    return path


def list_dir(root: Path, path: str = ".") -> str:
    entries = sorted(resolve(root, path).iterdir())
    return "\n".join(e.name + ("/" if e.is_dir() else "") for e in entries) or "(empty)"


def read_file(root: Path, path: str) -> str:
    return resolve(root, path).read_text(encoding="utf-8") or "(empty file)"


def execute(root: Path, name: str, args: dict) -> str:
    if name == "list_dir":
        return list_dir(root, args.get("path", "."))
    if name == "read_file":
        return read_file(root, args["path"])
    raise ValueError(f"unknown tool: {name}")


TOOL_STYLE = {"list_dir": "cyan", "read_file": "blue", "finish": "green"}


def show(entry):
    """Print one log entry as a readable, coloured line."""
    if entry.get("event") == "start":
        print(paint("  task   ", "gray") + paint(entry["task"], "bold"))
        print(paint(f"  model  {entry['model']}    step limit {entry['limit']}", "gray"))
    elif entry.get("event") == "cut_off":
        print(paint(f"  turn {entry['step']:>2}  the reply hit the {entry['limit']}-token cap; "
                    "its last tool call may be incomplete", "yellow"))
    elif entry.get("event") == "stopped":
        print(paint(f"  STOPPED by the {entry['reason']} after {entry['steps']} turns", "yellow", "bold"))
    else:
        tool = entry.get("tool")
        name = tool or "(text reply)"
        args = entry.get("args") or {}
        detail = "" if tool == "finish" else args.get("path", "")
        if tool in ("list_dir", "read_file") and not detail:
            detail = paint(f"{'(no path given)':<28}", "yellow")
        cut = paint("  CUT OFF", "yellow", "bold") if entry.get("stop_reason") == "max_tokens" else ""
        print(paint(f"  turn {entry['step']:>2}  ", "gray")
              + paint(f"{name:<13}", TOOL_STYLE.get(tool, "yellow"), "bold")
              + f"{detail:<28}"
              + paint(f"{entry['input_tokens']:>6} tokens in", "dim") + cut)


def make_client():
    """Anthropic API key if ANTHROPIC_API_KEY is set; otherwise Google Cloud (ADC)."""
    import anthropic

    if os.environ.get("ANTHROPIC_API_KEY"):
        return anthropic.Anthropic()
    project = os.environ.get("ANTHROPIC_VERTEX_PROJECT_ID")
    if project:
        region = os.environ.get("CLOUD_ML_REGION", "global")
        return anthropic.AnthropicVertex(project_id=project, region=region)
    raise SystemExit("No credentials found. Set ANTHROPIC_API_KEY first (see README.md).")


def run(task, root, log_path, no_limit=False, no_error_handler=False):
    client = make_client()
    root = Path(root).resolve()
    limit = HARD_CAP if no_limit else MAX_STEPS
    messages = [{"role": "user", "content": task}]
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)

    with open(log_path, "w", encoding="utf-8") as log:

        def record(entry):
            log.write(json.dumps(entry) + "\n")  # the log file stays plain JSON
            log.flush()
            show(entry)

        record({"event": "start", "task": task, "model": MODEL, "limit": limit})
        step = 0
        while True:
            if step >= limit:
                reason = "hard cap" if no_limit else "step limit"
                record({"event": "stopped", "reason": reason, "steps": step})
                return None
            step += 1

            reply = client.messages.create(
                model=MODEL, max_tokens=MAX_REPLY_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
            )
            messages.append({"role": "assistant", "content": reply.content})
            tokens = reply.usage.input_tokens
            calls = [block for block in reply.content if block.type == "tool_use"]
            if reply.stop_reason == "max_tokens":
                record({"event": "cut_off", "step": step, "limit": MAX_REPLY_TOKENS})

            if not calls:  # the model answered in plain text instead of calling finish
                text = "".join(b.text for b in reply.content if b.type == "text")
                record({"step": step, "tool": None, "stop_reason": reply.stop_reason,
                        "input_tokens": tokens, "answer": text})
                return text

            results = []
            for call in calls:
                record({"step": step, "tool": call.name, "args": call.input,
                        "stop_reason": reply.stop_reason, "input_tokens": tokens})
                if call.name == "finish":
                    return call.input.get("answer", "")
                if no_error_handler:
                    output = execute(root, call.name, call.input)
                else:
                    try:
                        output = execute(root, call.name, call.input)
                    except Exception as error:
                        output = f"error: {error}"
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": output})
            messages.append({"role": "user", "content": results})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Minimal tool-calling agent")
    parser.add_argument("task")
    parser.add_argument("--root", default="hello", help="project folder the agent may read")
    parser.add_argument("--log", default="logs/run.log")
    parser.add_argument("--no-limit", action="store_true")
    parser.add_argument("--no-error-handler", action="store_true")
    a = parser.parse_args()
    answer = run(a.task, a.root, a.log, a.no_limit, a.no_error_handler)
    print()
    if answer is None:
        print(paint("  No answer: the run was stopped.", "yellow"))
    else:
        print(paint("  ANSWER", "green", "bold"))
        print(block(answer, "green"))
