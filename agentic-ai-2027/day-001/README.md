# Day 001 - An agent is a while-loop: what the model actually decides

## Goal
Show which parts of a working agent are decided by the model and which by plain code.

## Why it matters
Most agent failures get blamed on "the model". Knowing which half owns each decision (tool choice, batching and stopping vs. the loop,
memory, permissions, limits and error handling) tells you where to fix things.

## Hypothesis
The model decides three things: which tools to call (with arguments), how many to call in one turn, and when it has read enough to stop.
Loop, limits, memory and error handling are all code. How much it reads follows the task: a handful of files to explain a bug,
every file to prove something is absent.

## What is in this folder
| Path | What it is |
|---|---|
| `code/agent.py` | the agent (194 lines): one loop, three tools (`list_dir`, `read_file`, `finish`), a 15-step limit, a JSON log line per model decision |
| `code/run_all.py` | runs the five tests below and prints a summary |
| `code/ui.py` | terminal colours only (not counted in the line count) |
| `code/pyproject.toml`, `code/uv.lock` | the one package it needs (`anthropic`, pinned to the version used for the run) and the exact locked versions of everything it pulls in |
| `code/requirements.txt` | the same single pin, for pip users |
| `code/hello/` | the test project, 24 files. `greet()` is defined twice: a live one and an unused one in `legacy/`. `greetings/` holds 20 one-line templates, one per language; the program uses only `greetings/en.py`, the one with the planted bug. Do not edit it. |
| `runs/console.html` | the full console output of my run, in colour (download and open in a browser) |
| `runs/console.txt` | the same output as plain text |

The console shows one coloured line per tool call and summary tables at the end. The files in `logs/` stay plain JSON, one line per
model decision, so they can be analysed by a script. Colours switch off when output is piped; set `NO_COLOR=1` to switch them off yourself.

## Setup
| Item | Value |
|---|---|
| Needs | [uv](https://docs.astral.sh/uv/) (it fetches Python and the one package `anthropic`), or Python 3.10+ with pip |
| Model | `claude-sonnet-5-6` by default; set `MODEL` to try another |
| Auth | `ANTHROPIC_API_KEY` in the current shell only, from a key with a low monthly spend limit; or Google Cloud (below) |
| Record | Python version, `anthropic` version (`uv pip show anthropic`), model id, date |

Updated on 2 January 2027: `uv.lock` now pins newer versions of helper packages (anyio, cryptography, requests, urllib3) with security fixes, and the minimum Python is 3.10 (3.9 gets no more fixes). `anthropic` is still 0.121.0, the version used for the run.
| Cost | a few cents: my five runs used about 23,000 input tokens in total |

Never paste the key into a file in this folder or into a chat.

## Steps
**Windows PowerShell** (one window; the key exists only there)

1. `$env:ANTHROPIC_API_KEY="sk-ant-..."`
2. Check it was stored (prints a length, not the key): `$env:ANTHROPIC_API_KEY.Length`
3. `cd` into `code/`, then `uv run run_all.py` (the first run creates `.venv` from `uv.lock`)

**macOS / Linux**

1. `export ANTHROPIC_API_KEY=sk-ant-...`
2. `cd code && uv run run_all.py`

**Google Cloud instead of a key** (used only when `ANTHROPIC_API_KEY` is not set): run `uv run --extra vertex run_all.py` instead, after you set
`ANTHROPIC_VERTEX_PROJECT_ID` (and optionally `CLOUD_ML_REGION`, default `global`), and enable Claude in your project's Model Garden.

**Without uv:** `pip install -r requirements.txt`, then `python run_all.py` (on Windows `py run_all.py` if `python` is not recognised).

### What it runs
| Run | Task | Expect |
|---|---|---|
| run-1, run-2, run-3 | Find where greet is defined and explain the bug. | several turns, then an answer |
| break-no-limit | Find where farewell is defined. (No step limit; hard cap 40.) | it gives up on its own or hits the cap |
| break-no-handler | Read notes.txt and summarise it. (No error handler.) | the program crashes if the model asks for the missing file |

### If something goes wrong
* 401 authentication error: the key is incomplete; set it again.
* Credit balance error: add credit in the Console's Billing page.
* 404 model not found: set another model with `MODEL`.
* The last run ending in a red `CRASHED ... FileNotFoundError` line is expected.

## What to measure
* correctness: the answer names `greeting.py` as the live definition and explains the positional `{}` vs keyword `name=` mismatch
* language files read out of 20 (1 = followed the import, 20 = read everything), for the bug task and for the absent function
* tool calls per turn, turns to finish, read order across the three runs
* input tokens at the first and the last turn
* without the step limit: did it stop by itself, and when? Without the error handler: crash or recovery?
* decisions I did not predict

## Results (`claude-sonnet-5-6`)
| Run | Turns | Tool calls | Files read | Language files | Input tokens first > last | Ended |
|---|---:|---:|---:|---:|---|---|
| run-1 | 4 | 9 | 5/24 | 1/20 | 602 > 1,461 | finish |
| run-2 | 5 | 11 | 7/24 | 3/20 | 602 > 1,818 | finish |
| run-3 | 5 | 11 | 7/24 | 3/20 | 602 > 1,772 | finish |
| break-no-limit | 5 | 28 | 24/24 | 20/20 | 597 > 3,359 | finish |
| break-no-handler | 1 | 1 | 0/24 | 0/20 | 600 > 600 | crash |

* All three bug runs named the live file, the cause and the unused legacy copy.
* Largest batch: 5 calls in one turn on the bug task, 19 reads in one turn on the absent-function task (every language file it had not read yet).
* Read order was almost identical across runs: the entry files and README first, then `greetings/en.py` and `legacy/greeting.py`.
  Runs 2 and 3 then opened `fr.py` and `de.py` to check that the proposed fix matched the other templates.
* Without the step limit it still stopped by itself after 5 turns (cap: 40).
* Without the error handler the program crashed on turn 1: the model asked for `notes.txt` directly, without listing the folder first.
* No reply was cut off by the 4,096-token reply cap.

## Conclusions
* The model decided which tools to call, how many at once, how much to read and when to stop, and the amount it read followed the task:
  1 to 3 language files to explain the bug, all 20 to prove a function was missing.
* It also made decisions outside my hypothesis: it read the README, cross-checked two other languages before proposing a fix,
  reported the `greet` bug while asked about `farewell`, and said it had not run the code.
* Reliability lived in plain code: the loop, the path check, the step limit, the error handler and the memory (a Python list).
  Removing the error handler turned one missing file into a crash. Removing the step limit changed nothing on this task, which is
  not proof that it is unnecessary.

## What I learnt
* **Reliability lives in the harness, not the model.** The model chose what to read and when to stop; whether a run survived
  was decided by the loop, the limits and the error handler. I will come back to this on Day 2, to put a number on what
  happens to reliability when steps chain.
* **"Done" is still the model's opinion.** It stopped by itself every time, even with 40 steps allowed, but nothing checked that
  the answer was right. I will come back to this on Day 5, replacing the model's "I'm done" with a check the code can verify.
* **Cost grows faster than the steps.** Input tokens went from 597 to 3,359 in five turns, because the whole history is resent
  every turn. I will come back to this on Day 6, to measure how that snowball grows.
* **Thoroughness is a product decision.** Opening two extra languages made the fix safer and the run dearer. How much of that to
  allow is a dial, not a switch; I will come back to this on Day 7, from the product side: how much autonomy to give.

## Next experiments
- Day 2: why long loops fail, error compounding (a step is one model turn, which can hold several tool calls).
- Day 5: replace "the model says it is done" with a machine-checkable stop condition.
- Day 6: the token snowball, measured.

## Sources
- [Erik Schluntz](https://www.linkedin.com/in/erik-schluntz-530a9053/), [Barry Zhang](https://www.linkedin.com/in/barry-z) (Anthropic), *Building effective agents*: https://www.anthropic.com/research/building-effective-agents
- [Lilian Weng](https://www.linkedin.com/in/lilianweng/), *LLM Powered Autonomous Agents*: https://lilianweng.github.io/posts/2023-06-23-agent/

---
Learning in public, not teaching: a personal project on my own time, not connected to my employer. All code, text and visuals are generated with AI (Claude, Gemini) under my direction and may contain mistakes; nothing here is guaranteed.
