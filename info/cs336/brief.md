---
slug: cs336
title: Stanford CS336 Llama Adaptation
status: complete
completed_date: "2026-12"
repo_url: "https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation"
tags:
  - llm-pretraining
  - pytorch
  - modal-8xh100
  - fine-tuning
  - scaling-laws
one_liner: "Trained three language models from random weights across 3 tracks: 22.7M on TinyStories (Colab T4), 124.7M on 10B FineWeb-Edu tokens (Colab L4), and a 1.38B model reaching GPT-2 XL's CORE score on Modal 8xH100 for USD 156.10."
starter_questions:
  - "Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?"
  - "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?"
  - "Why did learning-rate decay matter so much in the 124M FineWeb-Edu run?"
  - "How did the 124M model compare to OpenAI's GPT-2 on HellaSwag and SST-5?"
assets:
  - file: stage2_training_curves.png
    caption: "Track 2 (Llama 124M, 10B FineWeb-Edu tokens on Colab L4): warmup-stable-decay loss curves comparing the 3.0B Stage 1 branch (3.136) against the final 2.0B decay drop (3.157 to 2.994; 2.984 full split)."
  - file: track3_core.png
    caption: "Track 3 (1.38B, 6.93B ClimbMix tokens on Modal 8xH100): DCLM CORE 0.2584 next to GPT-2 XL's 0.256525, with nanochat's seven runs of the same recipe (0.251 to 0.268) for scale."
  - file: lr_sweep.png
    caption: "Track 2 learning-rate sweep (210M tokens per candidate): 2e-3 won on validation loss (4.220) and stability while 3e-3 spiked near 130M tokens."
  - file: inference_progress.png
    caption: "Checkpoint progression across 10B tokens vs. OpenAI GPT-2 124M: validation loss, HellaSwag acc_norm (reaching 31.19% vs. 29.65%), factual probes, and distinct-2."
  - file: track3_cost.png
    caption: "Track 3 cost on Modal: USD 126.64 through pretraining plus USD 29.46 for the chat models, USD 156.10 in total against a USD 300 cap."
  - file: track3_chat.png
    caption: "Track 3 chat models on the five ChatCORE tasks: SFT (0.2096 overall, model of record) against DPO (0.2029)."
  - file: sst5_accuracy.png
    caption: "SST-5 five-class sentiment accuracy across zero-shot, linear probe, LoRA (0.2% of parameters), and full fine-tuning (52.2% tie with GPT-2 124M)."
  - file: tinystories_curves.png
    caption: "Track 1 (22.7M Transformer on 327.68M TinyStories tokens, Colab T4): validation loss dropping below the 1.45 handout reference to 1.4099."
---

# Stanford CS336 Llama Adaptation

**Status:** Complete (December 20, 2026). Hands-on study of Stanford CS336 (Language Modeling from Scratch) and CMU 11-711 (Advanced NLP), progressing from a 22.7M Transformer on Colab T4 to a 1.38B chat model pretrained from random weights on an 8xH100 node on Modal.

**Links:**
- Repository: https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation
- Colab results & guide (Tracks 1 and 2): https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation/blob/main/CS336_Colab/README.md
- Track 3 plan & budget: https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation/blob/main/docs/Plan.md
- Modal infrastructure journal: https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation/blob/main/docs/cloud-walker-Modal.md
- Track 3 chat transcripts (mistakes marked): https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation/blob/main/notebooks/Track3_Chat_Transcripts_2026-12-20.md
- Hugging Face SFT model (model of record): https://huggingface.co/xqzr200/Llama-CS336-Track3-1.4B-SFT
- Hugging Face DPO model: https://huggingface.co/xqzr200/Llama-CS336-Track3-1.4B-DPO
- Track 2 final release (CPU-verifiable): https://github.com/xqzr2000/Stanford-CS336-Llama-Adaptation/releases/tag/fineweb-edu-124m-v1

## Three tracks at a glance

| Track | Model & data | Hardware & time | Verified headline result |
| --- | --- | --- | --- |
| **1. Learn** | 22.7M Transformer (4 layers, width 512, 10k BPE) on 327.68M TinyStories tokens | Colab T4, ~2.1 h | **1.4099** full-split validation loss (perplexity 4.10; handout ref 1.45) |
| **2. Practice** | 124.7M Llama-style GQA model (12 layers, width 768, 32k BPE) on 10.0B FineWeb-Edu tokens | Colab L4, 73.9 h | **2.984** full-split validation loss (ppl 19.8); **31.19%** HellaSwag vs. 29.65% GPT-2 124M; **52.2%** SST-5 fine-tuned |
| **3. Challenge** | 1.38B depth-24 model (0.73B scaling params) on 6.93B ClimbMix tokens + SFT/DPO chat | Modal 8xH100, 2.46 h | **DCLM CORE 0.2584** vs. 0.256525 GPT-2 XL; 0.6998 val bpb; **USD 156.10** total (USD 126.10 paid) |

## Track 1: 22.7M Transformer on TinyStories (Colab T4)
- Implemented a decoder-only Transformer (22,696,448 parameters: RMSNorm, RoPE, causal attention, SwiGLU) and byte-level BPE tokenizer (10,000 vocab, 256 context) trained from random weights in FP16 mixed precision.
- A five-rate learning-rate sweep (40.96M tokens each) selected `3e-3` (validation loss 1.6544).
- Scaling 8x to 40,000 steps (**327.68M tokens**, ~14 tokens/param) lowered full-split validation loss to **1.4099** (perplexity 4.10) and turned broken sentences into grammatical children's stories, though continuity mistakes remained.

## Track 2: 124.7M Llama-style model on 10B FineWeb-Edu tokens (Colab L4)
- Adapted CMU 11-711's Llama architecture (124,668,672 parameters, grouped-query attention with 12 query / 4 KV heads, 32k FineWeb-Edu BPE vocab, 1,024 context, bf16) using a **warmup-stable-decay (WSD)** schedule and hourly resumable Drive checkpoints.
- **LR sweep (210M tokens/candidate):** `2e-3` won on validation loss (**4.220** at step 400) and stability, while `3e-3` spiked near 130M tokens.
- **Why WSD decay mattered:**
  - Stage 1 branched at 2.5B tokens (Chinchilla 20x ratio) and decayed over 0.5B tokens (**3.0B total**, 20.9 h on L4) to **3.126** full-split validation loss (3.136 on 512 fixed windows).
  - Continuing the main run at constant LR to 8.0B tokens reached only 3.157 (still above decayed Stage 1's 3.136). The final 2.0B-token decay then dropped validation loss by **0.163 nats** to **2.994** (full split **2.984**, perplexity 19.8) across **10.0B tokens** (80 tokens/param, **73.9 h** on L4).
- **Checkpoint comparison vs. OpenAI GPT-2 124M (same evaluation code):**
  - HellaSwag `acc_norm` (all 10,042 examples): **31.19%** (Final 10B) vs. **29.65%** (GPT-2 124M); Stage 1 (3B) scored 28.62%, and mid-run step 11,539 (6.05B) scored 29.47% despite higher loss than Stage 1.
  - 30 factual probes (top-1): **73%** (Final 10B) vs. **37%** (GPT-2 124M).
- **SST-5 sentiment fine-tuning (5 classes, 3 seeds, majority baseline 23.1%):**
  - Zero-shot: 27.1% (Final 10B) vs. 33.3% (GPT-2 124M)
  - Linear probe: 46.2% +/- 0.9 (Final 10B) vs. 46.7% +/- 0.3 (GPT-2 124M)
  - LoRA (0.2% of parameters): 50.8% +/- 1.2 (Final 10B) vs. 50.2% +/- 1.9 (GPT-2 124M)
  - Full fine-tuning: **52.2% +/- 1.3** (Final 10B), tying **GPT-2 124M** (**52.2% +/- 1.0**)
- **CPU-verifiable releases:** `scripts/verify_release.py` checks SHA-256 hashes and reproduces the 124.7M validation loss on CPU (**2.9934** vs. 2.9936 logged, ~10 min on 2 CPU cores) and SST-5 LoRA release accuracy (**51.58%** fp32 vs. 51.6% fp16 on T4).

## Track 3: 1.38B GPT-2 XL-level model & chat post-training on Modal 8xH100
- **Data & code first (December 19, 2026):** Tokenized 220 NVIDIA ClimbMix shards into **11.85B training tokens** (11,851,623,260) on Modal CPUs (first 190 shards in ~8 minutes for USD 0.85, plus 30 extra shards for <USD 0.30). All training, Muon optimizer, CORE eval, SFT, DPO, and Modal launcher code was written and CPU-tested before spending on GPUs.
- **Operational failure & recovery (December 20, 2026):** The first full 8xH100 run (`full-d24`) was cancelled at step 342 (~USD 7.60) when Codespaces closed because the local entrypoint blocked on `.remote()`. Fixed by launching detached via Modal `spawn`, checkpointing every 15 minutes instead of 30 with immediate Volume commits, and passing a low-cost CPU `--action detach-test` with the Codespace closed before relaunch.
- **Full pretraining run:** 1,384,122,122 parameters (depth 24; 729,810,624 counted for scaling) trained on **6.93B ClimbMix tokens** (6,612 steps x 1,048,576 tokens) in **2.46 hours** on one Modal 8xH100 node: median **1.28 s/step**, ~**818,000 tokens/s**, **49% MFU**, **54.1 GB/GPU**, zero loss spikes.
- **Benchmark result:** **DCLM CORE 0.2584** across all 22 tasks (every example), against GPT-2 XL's **0.256525** reference, and **0.6998** validation bits per byte.
- **Post-training (SFT vs. DPO) & Hugging Face release (CC BY-NC 4.0):**
  - `Llama-CS336-Track3-1.4B-SFT`: **ChatCORE 0.2096** (chosen as model of record).
  - `Llama-CS336-Track3-1.4B-DPO`: **ChatCORE 0.2029** (learned preferences, scored slightly lower on ChatCORE, so SFT remained model of record).
  - Per task, SFT vs. DPO (500 problems each, 164 for HumanEval): ARC-Easy 60.8% vs. 60.6%, ARC-Challenge 47.2% vs. 45.8%, MMLU 34.2% vs. 35.4%, HumanEval 11.0% vs. 11.0%, GSM8K 4.2% vs. 1.4%. Gaps of about 3 points are within noise; GSM8K (21 vs. 7 correct) is the one clear difference.
  - Both run reproducibly on a free Colab T4 via `notebooks/Track3_Chat.ipynb`.
- **Total cost discipline:** **USD 156.10** total across all Track 3 phases (USD 126.64 through pretraining + USD 29.46 for Phase 6 chat models; **USD 126.10 paid** after Modal's USD 30 monthly credit), finishing well under the **USD 300** hard cap.

## Key lessons & honest limitations
- **Reached GPT-2 XL's level, not "beats GPT-2 XL":** Track 3's 0.2584 CORE score is a single run, 0.002 above GPT-2 XL's 0.256525 and squarely inside nanochat's seven-run spread (0.251 to 0.268, mean 0.257).
- **Fluent prose is not dependable knowledge:** The 124M model defines a prime number as "divisible by more than 10" and loops under greedy decoding; the 1.38B chat models give well-structured replies but still make confident factual errors and struggle with arithmetic (documented transparently in `Track3_Chat_Transcripts_2026-12-20.md`).
- **Budget vs. modern open models:** Track 3 used 5.0 to 9.5 tokens/parameter to reach a learning milestone, whereas modern small open models like SmolLM2-1.7B train on ~6,500 tokens/parameter.
- **Not a controlled scaling-law exponent study:** Datasets, tokenizers, and architectures changed across Tracks 1, 2, and 3, so validation losses across tracks are not directly comparable; Track 2's HellaSwag comparison against GPT-2 124M compares two models on different training data and tokenizers.
- **Dropped ablation:** A planned per-head attention gate A/B was dropped before Track 3's full run, so the gate stayed off.
- **How it was built:** Russell worked with AI agents who wrote most of the code while Russell chose the three-track plan, ran the training jobs, enforced hard budgets, debugged cloud failures, and verified all metrics.
