---
slug: baseagent
title: "Russell's BaseAgent"
status: active
completed_date: ""
repo_url: "https://github.com/xqzr2000/Russells_BaseAgent"
reflection_url: "https://github.com/xqzr2000/Russells_BaseAgent/blob/main/docs/review-and-reflection-20261223.md"
tags:
  - data-analysis-agents
  - evaluation
  - text-to-sql
  - experiment-design
  - python
one_liner: "A small Python agent framework, and the record of improving its data analyst step by step: 51% to 79% on 450 public questions, then an honest test on databases it had never seen."
starter_questions:
  - "Walk me through BaseAgent: did the agent really get better?"
  - "How do you improve an agent?"
assets:
  - file: lesson.png
    caption: "The data analyst at work: he explains a benchmark question, solves it step by step, and submits. This one was right; another in the same recording was wrong."
  - file: dabstep_two_runs.png
    caption: "The same code run twice on 450 DABStep questions: changed answers fell from 42 (version 4) to 16 (version 5)."
  - file: dabstep_versions.png
    caption: "DABStep, five versions and seven full runs: one skill made the big jump, and later runs overlap."
  - file: spider_held_out.png
    caption: "Spider 2.0-Lite: better on the 45 questions we worked on, not shown on 90 questions about new databases."
---

# Russell's BaseAgent

**Status:** Active. The first three benchmark and dataset tasks are closed (December 2026).

**Links:**
- Repository: https://github.com/xqzr2000/Russells_BaseAgent
- DABStep results: https://github.com/xqzr2000/Russells_BaseAgent/blob/main/showcase/02-dabstep/RESULTS.md
- Spider 2.0-Lite results: https://github.com/xqzr2000/Russells_BaseAgent/blob/main/showcase/03-spider/RESULTS.md
- Lessons, the data analyst on video: https://github.com/xqzr2000/Russells_BaseAgent/tree/main/showcase/04-lessons
- Reflection after three tasks: https://github.com/xqzr2000/Russells_BaseAgent/blob/main/docs/review-and-reflection-20261223.md

## Core question

Can we improve an agent in a way that can be measured, and can we tell a real gain from luck? The project is about the experience of improving an agent. It does not try to beat the best agent on the market.

## What was built

A small ReAct agent framework in Python with typed tools, memory, logging and a web chat room. Jack, the coordinator, hands work to specialists such as a data analyst and a data scientist. All benchmark runs below used one model (GPT-6 Luna) unless stated, and the model was never fine-tuned: the agent improves only through its tools, checks and written skills.

## Task 1: DABStep (closed December 13, 2026)

450 public data analysis questions over documents and tables. Five versions, seven full runs.

| Version | Right, of 450 | Rate |
| --- | ---: | ---: |
| v1 | 230 | 51.1% |
| v2 | 341 | 75.8% |
| v3 | 347 | 77.1% |
| v4, run twice | 339 and 349 | 75.3% and 77.6% |
| v5, run twice | 354 and 360 | 78.7% and 80.0% (mean 79.3%) |

- **The first fix made most of the gain.** The two largest causes of wrong answers in v1 were about matching fee rules. One written skill for that added 24.7 points.
- **Then we measured luck.** With nothing changed, 42 of 450 questions changed result between two runs of v4. A one-run difference under about 15 questions is evidence of nothing.
- **Version 5 made the agent consistent.** Questions that changed between identical runs fell from 42 to 16, and questions right in both runs rose from 323 to 349. The number it could get right at least once stayed at 365.
- **A prediction was written before the v5 runs.** 18 of its 24 rows held.

## Task 2: Spider 2.0-Lite, SQLite part (closed December 23, 2026)

135 text-to-SQL questions, split by database before the first run: 45 to work with, 90 held back.

- **On the 45 questions we worked with:** 78% to 89% over four versions, beyond the noise.
- **On the 90 held-back questions:** 59% before and 57% after, inside the noise. The gain is not shown to carry over to new databases.
- **The crash:** a check we had added failed on one held-back database and refused all 8 of its answers. Rerunning only those 8 gives 62%, still inside the noise. The score with the crash is reported first.

## Limitations & caveats
- Every DABStep run used the same 450 questions, and each version was designed from the last one's mistakes on them. That gain still needs a test on new questions.
- The first three DABStep rounds were read from single runs, before the size of the luck was known.
- Version 5 combined two skill edits with several tool changes, so the runs can't say which one helped most.
- Two held-back runs per version can't see a small gain, so "not shown" does not mean "none".
