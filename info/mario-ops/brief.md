---
slug: mario-ops
title: Mario Ops
status: complete
completed_date: "2026-12"
repo_url: "https://github.com/xqzr2000/Mario_Ops"
reflection_url: "https://github.com/xqzr2000/Russell-Study-ML/blob/main/Project_Reflections/Mario_Ops.md"
tags:
  - reinforcement-learning
  - vision-agents
  - aws
  - experiment-design
  - pytorch
one_liner: "Compared a 1.7M-parameter Double DQN trained on Colab with zero-shot vision-language agents across 21 controlled Super Mario Bros. World 1-1 games."
starter_questions:
  - "Walk me through Mario Ops: what was the main finding?"
  - "Did the in-game notes actually help Astra reach the flag?"
  - "Why can the small Double DQN play live while GPT-6.3 Astra cannot?"
  - "How did Mario Ops move from Colab notebooks to Docker and AWS?"
assets:
  - file: comparison.png
    caption: "Three Marios on World 1-1: Double DQN (left), GPT-6.3 Astra without in-game notes (middle), and Astra with in-game notes (right)."
  - file: v3_loop.svg
    caption: "V3 vision-agent harness loop: screenshots, measurements, movement log, and six editable in-game notes."
  - file: ddqn.png
    caption: "Double DQN trained 18 hours in Colab (~0.8 ms per decision, fast enough for live play)."
  - file: astra-notes-on.png
    caption: "GPT-6.3 Astra with in-game notes enabled (2 of 3 flags in controlled trials)."
  - file: astra-notes-off.png
    caption: "GPT-6.3 Astra with in-game notes disabled (1 of 3 flags; run_0004 finished with no notes)."
  - file: run1_landing.png
    caption: "Run 1 failure mode: clearing one hazard and landing directly onto two Goombas."
---

# Mario Ops

**Status:** Complete (December 2026). Russell's first reinforcement-learning project and the turning point that moved his work from notebooks into containers, cloud infrastructure, and controlled agent evaluation.

**Links:**
- Repository: https://github.com/xqzr2000/Mario_Ops
- Vision-agent experiments & logs: https://github.com/xqzr2000/Mario_Ops/blob/main/Mario_OpenAI/README.md
- Cloud-Walker AWS journal: https://github.com/xqzr2000/Mario_Ops/blob/main/Mario_AWS/docs/cloud-walker-AWS.md
- Personal reflection: https://github.com/xqzr2000/Russell-Study-ML/blob/main/Project_Reflections/Mario_Ops.md
- Released Double DQN checkpoint: https://github.com/xqzr2000/Mario_Ops/releases/tag/colab-ddqn-v1

## Core question

What happens when a general-purpose vision-language model plays Super Mario Bros. World 1-1 on its first and only life, compared against a small neural network trained specifically for that level? And when the vision model succeeds, is the credit due to a clever harness (in-game notes) or the underlying model?

## Three stages of the project

### 1. Double DQN in Google Colab (`Mario_Colab`)
- Built and trained a ~1.7M-parameter Double DQN from PyTorch's tutorial foundations, fixing OOM crashes with a preallocated replay buffer, adjusted exploration schedule, and resumable Google Drive checkpoints.
- **Training record:** ~18 hours on Colab, 18,800 episodes, 4.36 million environment steps.
- **First flag recorded:** July 14, 2026.
- **Inputs & actions:** 4 stacked 84x84 grayscale frames; 2 actions (walk right, jump right).
- **Speed:** ~0.8 ms per decision within a 66.7 ms game budget (decides every 4 NES frames, 15 times per second). **Fast enough to play live.**

### 2. Leaving Jupyter: Codespaces, Docker, and AWS (`Mario_AWS`)
- Profiling revealed that the Colab T4 GPU sat mostly idle because the CPU-bound NES emulator was the true bottleneck ("profile first, identify the bottleneck, then design the experiment").
- Designed a parallel-environment training loop with multiple CPU emulator workers and batched learning.
- **Verified AWS execution (August 5, 2026):** configured IAM roles, built and ran the Docker image on an EC2 CPU builder, completed a 20-episode smoke test with 2 parallel emulators, pushed the image to ECR, and cleaned up all resources.
- **Honest limitation:** Large-scale 64-vCPU AWS execution, GPU AWS training, and live S3/CloudWatch scaling were intentionally deferred and are not claimed as tested results.

### 3. Vision-Language Agent Harness & 21 Controlled Games (`Mario_OpenAI`)
- Connected the NES emulator to general-purpose vision models with zero Mario-specific training: up to 3 color screenshots (6 NES frames apart), basic game measurements, a 12-segment movement log, and structured JSON action plans (up to 4 timed inputs per decision).
- In the V3 harness, added six editable 180-character **in-game notes** that persisted only within a single life (wiped when the game ended).
- Early wins (two consecutive flags in 20.217 s and 19.517 s of game time) made the notes look like the decisive breakthrough. Controlled ablation trials tested that assumption directly.

#### Controlled 21-game results (3 games per setup)

| Model | Harness | Thinking | Flags | Mean final x | Median time/call | Model time per s of play | Est. cost/game |
| --- | --- | --- | :---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | V3 + in-game notes | high | **2 of 3** | 2,703 | 5.0 s | 26x | $3.17 |
| GPT-6.3 Astra | V3, notes off | high | **1 of 3** | 1,931 | 4.8 s | 25x | $1.99 |
| GPT-6.3 Astra | V2 | high | **2 of 3** | 2,766 | 3.7 s | 22x | $3.15 |
| `deepseek-flash` | V3 + in-game notes | low | 0 of 3 | 705 | 16.2 s | 117x | $0.17 |
| `deepseek-flash` | V3, notes off | low | 0 of 3 | 807 | 9.1 s | 57x | $0.09 |
| `glm-5.3-flash` | V3 + in-game notes | low | 0 of 3 | 637 | 4.3 s | 18x | $0.01 |
| `glm-5.3-flash` | V3, notes off | low | 0 of 3 | 1,108 | 4.0 s | 22x | $0.03 |

## Key findings & lessons

1. **The model mattered; the notes did not show a measurable gain.** GPT-6.3 Astra reached the flag in **5 of 9** games across all three harness variants (`run_0004` finished with notes completely off). On the exact same V3 harness, two smaller vision models reached the flag **0 of 12** times (Fisher's exact test, p ≈ 0.006).
2. **Failure analysis ("clear one hazard, land on the next").** Every one of Astra's eight recorded deaths across runs happened in mid-air after clearing one hazard and landing onto a Goomba in the same three zones (x ≈ 678, x ≈ 1,786 to 1,799, and x ≈ 1,955 to 1,977).
3. **Capability and deployment suitability are separate questions.** GPT-6.3 Astra brings zero-shot visual reasoning with no Mario training, but ~5 s per API call (~26x slower than game time, requiring the emulator to pause) makes it **too slow to play live**. The tiny 1.7M-parameter Double DQN runs in ~0.8 ms per decision and plays live, though it is narrow to World 1-1.
4. **Knowing when to stop:** Each stage answered the question it set out to test, and the unanswered question ("how do vision tokens actually enter a language model?") became the motivation for the later SmolOCR study.

## Limitations & caveats
- Sample sizes in the 21-game comparison are small (3 games per arm); they show no convincing evidence that notes helped Astra here, not a universal proof that harnesses never help.
- Overall flag rate of the released Double DQN checkpoint was not formally benchmarked across many seeds.
- 64-vCPU AWS scaling remains untested and deferred.
