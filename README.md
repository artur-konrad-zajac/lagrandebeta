# la grande beta

**Where agent loops meet product loops.**

One small, reproducible AI agent experiment a day for a year. Each day is posted on LinkedIn (#LaGrandeBeta);
this repo holds what you need to repeat it: the experiment code, its README and the console log of my run.

> Learning in public, not teaching: a personal project on my own time, not connected to my employer. All code, text and visuals are generated with AI (Claude, Gemini) under my direction and may contain mistakes; nothing here is guaranteed.

## Run a day
Days live in `agentic-ai-2027/day-NNN/`; each has its own README with the exact commands. Most days use [uv](https://docs.astral.sh/uv/):

```
cd agentic-ai-2027/day-001/code
uv run run_all.py
```

## Days
| Day | Date | Experiment |
|---|---|---|
| [1](agentic-ai-2027/day-001) | 2027-01-01 | An agent is a while-loop |

## Licences
* **Code** (everything runnable): Apache License 2.0, see [`LICENSE`](LICENSE).
* **Content** (README texts, console logs): CC BY 4.0, see [`LICENSE-CONTENT.txt`](LICENSE-CONTENT.txt).
  Credit example: *"Based on la grande beta, Day 1, by Artur Konrad Zając (CC BY 4.0)"* with a link to this repo.
* Product names (Claude, Claude Code, Gemini, Google Antigravity, ...) belong to their owners and are used only to describe what was tested.
