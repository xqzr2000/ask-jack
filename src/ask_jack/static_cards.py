"""Verified static Spotlight Cards and dataset builder for GitHub Pages preview.

Every number, metric, limitation, and asset filename here is grounded directly in
info/*/brief.md and checked by tests/test_static_site.py via find_ungrounded_claims.
"""

from __future__ import annotations

from typing import Any

from ask_jack.agent import IDENTITY_REPLY
from ask_jack.cache import normalize_question
from ask_jack.cards import AnswerCard, CardMetric, build_identity_card, build_off_topic_card
from ask_jack.portfolio import PortfolioLibrary, ProjectBrief
from ask_jack.scope import OFF_TOPIC_HEADLINE

GITHUB_PROFILE_URL = "https://github.com/xqzr2000"
GITHUB_DISCUSSIONS_URL = "https://github.com/xqzr2000/ask-jack/issues"


def _rewrite_asset_url(url: str, *, relative: bool) -> str:
    if not relative:
        return url
    return f".{url}" if url.startswith("/") else url


def _pick_assets(
    brief: ProjectBrief,
    filenames: list[str],
    *,
    relative: bool,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    all_assets = [
        {
            "file": a.file,
            "caption": a.caption,
            "url": _rewrite_asset_url(a.url, relative=relative),
        }
        for a in brief.assets
    ]
    by_name = {a["file"]: a for a in all_assets}
    spotlight = [by_name[name] for name in filenames if name in by_name]
    return spotlight, all_assets


def _make_project_card(
    brief: ProjectBrief,
    *,
    headline: str,
    metrics: list[tuple[str, str]],
    bullets: list[str],
    details: str,
    asset_files: list[str],
    follow_ups: list[str],
    relative_urls: bool,
) -> AnswerCard:
    spotlight, all_assets = _pick_assets(brief, asset_files, relative=relative_urls)
    return AnswerCard(
        headline=headline,
        metrics=[CardMetric(label=lbl, value=val) for lbl, val in metrics],
        bullets=bullets,
        details=details,
        project_slug=brief.slug,
        project_title=brief.title,
        repo_url=brief.repo_url,
        reflection_url=brief.reflection_url,
        spotlight_assets=spotlight,
        all_assets=all_assets,
        follow_ups=follow_ups,
    )


def build_static_contact_card(library: PortfolioLibrary) -> AnswerCard:
    """Zero-backend Contact Card for GitHub Pages static preview."""
    starters = [
        q
        for brief in library.projects.values()
        for q in brief.starter_questions[:1]
    ]
    return AnswerCard(
        headline="Reach Russell via GitHub while the live Message Board is in preview.",
        metrics=[
            CardMetric(label="Mode", value="GitHub Pages static"),
            CardMetric(label="Live board", value="Coming on GCP"),
        ],
        bullets=[
            f"Browse Russell's repositories, notebooks, and contact links on his profile: [github.com/xqzr2000]({GITHUB_PROFILE_URL}).",
            f"Want to leave feedback or a public note right now? Open a note on [ask-jack Issues]({GITHUB_DISCUSSIONS_URL}).",
            "The built-in moderated Message Board and live AI Q&A run on the full FastAPI / Google Cloud Run version of Ask Jack.",
        ],
        details=(
            "GitHub Pages serves static HTML, CSS, and curated JSON files with no server database "
            "or live model API keys. Use the Message Board button below to view the direct GitHub links."
        ),
        follow_ups=starters[:3],
        action={"type": "open_board", "label": "View GitHub contact links"},
    )


def build_static_freeform_card(library: PortfolioLibrary) -> AnswerCard:
    """Honest static-mode reply when a visitor types a custom question on GitHub Pages."""
    starters: list[str] = []
    for brief in library.projects.values():
        starters.extend(brief.starter_questions[:2])
    return AnswerCard(
        headline="Static showcase mode: live Ask Jack AI is not connected on GitHub Pages yet.",
        metrics=[
            CardMetric(label="Mode", value="Static preview"),
            CardMetric(label="Curated cards", value=f"{sum(len(p.starter_questions) for p in library.projects.values())} ready"),
        ],
        bullets=[
            "Every **floating starter card** and **follow-up chip** opens a complete, verified Spotlight Card with real metrics, plots, and caveats.",
            "Freeform AI answers require the live backend (Z.ai or Google Gemini on Cloud Run), which is kept off this static `.github.io` preview.",
            f"Tap a curated question below, or open Russell's full repositories at [github.com/xqzr2000]({GITHUB_PROFILE_URL}).",
        ],
        details=(
            "This static build is generated directly from `info/*/brief.md` and verified visuals so "
            "visitors can browse the showcase instantly at zero token cost."
        ),
        follow_ups=starters[:3],
    )


def build_curated_static_cards(
    library: PortfolioLibrary,
    *,
    relative_urls: bool = True,
) -> dict[str, dict[str, Any]]:
    """Build verified Spotlight Cards keyed by normalized starter question."""
    cards: dict[str, dict[str, Any]] = {}

    mario = library.get("mario-ops")
    if mario is not None:
        mario_specs = [
            (
                "Walk me through Mario Ops: what was the main finding?",
                "The model mattered; the in-game notes did not show a measurable gain.",
                [
                    ("Astra flags", "5 of 9"),
                    ("Smaller models", "0 of 12"),
                    ("DQN vs Astra", "0.8 ms vs ~5 s"),
                ],
                [
                    "**Model over harness:** GPT-6.3 Astra cleared World 1-1 in **5 of 9** games across all setups, while two smaller vision models went **0 of 12** on the same V3 harness (Fisher's exact test, p ≈ 0.006).",
                    "**Notes ablation:** Astra finished `run_0004` with in-game notes completely off, challenging the early assumption that notes drove the wins.",
                    "**Deployment trade-off:** The 1.7M-parameter Double DQN plays live (~0.8 ms/step), while Astra needs ~5 s per API call (~26x slower than game time).",
                ],
                (
                    "All 8 of Astra's recorded deaths happened mid-air after clearing one hazard and "
                    "landing onto a Goomba in the same three zones (x ≈ 678, 1,786 to 1,799, and 1,955 to 1,977). "
                    "Honest caveats: 3 games per arm is a small sample, the released Double DQN checkpoint's "
                    "overall flag rate was not formally benchmarked across many seeds, and 64-vCPU AWS scaling remains deferred."
                ),
                ["comparison.png"],
                [
                    "Did the in-game notes actually help Astra reach the flag?",
                    "Why can the small Double DQN play live while GPT-6.3 Astra cannot?",
                    "How did Mario Ops move from Colab notebooks to Docker and AWS?",
                ],
            ),
            (
                "Did the in-game notes actually help Astra reach the flag?",
                "Controlled ablation found no measurable gain from the six in-game notes.",
                [
                    ("V3 + notes", "2 of 3 flags"),
                    ("V3 notes off", "1 of 3 flags"),
                    ("V2 (no notes)", "2 of 3 flags"),
                ],
                [
                    "**Why notes looked decisive at first:** Two early consecutive flags (20.217 s and 19.517 s game time) made the six editable 180-character in-game notes look like the breakthrough.",
                    "**What controlled trials showed:** Across 21 games (3 per setup), Astra cleared World 1-1 on V2 (2 of 3, mean x 2,766), V3 with notes (2 of 3, mean x 2,703), and V3 with notes off (1 of 3, `run_0004`).",
                    "**Smaller models on the same harness:** Both `deepseek-flash` and `glm-5.3-flash` went **0 of 3** with notes on and **0 of 3** with notes off.",
                ],
                (
                    "Estimated API cost per game was $3.17 (V3 + notes), $1.99 (V3 notes off), and $3.15 (V2) "
                    "for GPT-6.3 Astra, versus $0.01 to $0.17 for the smaller models. "
                    "Caveat: 3 games per arm shows no convincing evidence that notes helped Astra here, not a "
                    "universal proof that harnesses never help."
                ),
                ["v3_loop.svg", "astra-notes-off.png"],
                [
                    "Walk me through Mario Ops: what was the main finding?",
                    "Why can the small Double DQN play live while GPT-6.3 Astra cannot?",
                    "How did Mario Ops move from Colab notebooks to Docker and AWS?",
                ],
            ),
            (
                "Why can the small Double DQN play live while GPT-6.3 Astra cannot?",
                "Capability and real-time deployment fit are two separate engineering questions.",
                [
                    ("Double DQN", "~0.8 ms/step"),
                    ("Live NES budget", "66.7 ms"),
                    ("Astra API call", "~5.0 s (26x)"),
                ],
                [
                    "**Live play on tiny weights:** The ~1.7M-parameter Double DQN reads 4 stacked 84x84 grayscale frames and decides every 4 NES frames (15 times/s) in **~0.8 ms**, well inside the 66.7 ms budget.",
                    "**Zero-shot reasoning needs pause:** GPT-6.3 Astra needs no Mario training, but ~5.0 s median latency per call (~26x slower than game time) requires pausing the emulator between decisions.",
                    "**The trade-off:** Double DQN took ~18 hours on Colab (18,800 episodes, 4.36M steps; first flag July 14, 2026) and only knows World 1-1, while Astra generalizes zero-shot at ~$1.99 to $3.17/game.",
                ],
                (
                    "Double DQN used a preallocated replay buffer to fix Colab OOM crashes and resumable "
                    "Google Drive checkpoints. Honest caveat: the released Double DQN checkpoint (`colab-ddqn-v1`) "
                    "reached the flag but its overall win rate across many seeds was not formally benchmarked."
                ),
                ["ddqn.png", "comparison.png"],
                [
                    "Walk me through Mario Ops: what was the main finding?",
                    "Did the in-game notes actually help Astra reach the flag?",
                    "How did Mario Ops move from Colab notebooks to Docker and AWS?",
                ],
            ),
            (
                "How did Mario Ops move from Colab notebooks to Docker and AWS?",
                "Profiling showed the CPU NES emulator, not the Colab T4 GPU, was the bottleneck.",
                [
                    ("Colab baseline", "~18 h / 4.36M steps"),
                    ("AWS EC2 smoke", "20 ep / 2 workers"),
                    ("64-vCPU scale", "Deferred"),
                ],
                [
                    "**Profile first:** Measuring the Colab T4 run showed the GPU sat mostly idle waiting on the CPU-bound NES emulator.",
                    "**Containerized parallel loop (`Mario_AWS`):** Built a parallel-environment trainer with multiple CPU emulator workers and batched learning in Codespaces and Docker.",
                    "**Verified AWS execution (August 5, 2026):** Configured IAM roles, built and ran the Docker image on an EC2 CPU builder (20-episode smoke test with 2 parallel emulators), pushed to ECR, and cleaned up all resources.",
                ],
                (
                    "Honest limitation: large-scale 64-vCPU AWS execution, GPU AWS training, and live "
                    "S3/CloudWatch scaling were intentionally deferred and are not claimed as tested results. "
                    "Full operational notes are recorded in `cloud-walker-AWS.md` inside the repository."
                ),
                ["ddqn.png"],
                [
                    "Walk me through Mario Ops: what was the main finding?",
                    "Did the in-game notes actually help Astra reach the flag?",
                    "Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?",
                ],
            ),
        ]
        for q, headline, metrics, bullets, details, files, follow_ups in mario_specs:
            card = _make_project_card(
                mario,
                headline=headline,
                metrics=metrics,
                bullets=bullets,
                details=details,
                asset_files=files,
                follow_ups=follow_ups,
                relative_urls=relative_urls,
            )
            cards[normalize_question(q)] = card.to_dict()

    cs336 = library.get("cs336")
    if cs336 is not None:
        cs336_specs = [
            (
                "Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?",
                "Three tracks climbed GPT-2's ladder from Colab T4 to Modal 8xH100.",
                [
                    ("Track 1 (22.7M)", "1.4099 loss"),
                    ("Track 2 (124.7M)", "31.19% HellaSwag"),
                    ("Track 3 (1.38B)", "0.2584 CORE"),
                ],
                [
                    "**Track 1 (Colab T4, ~2.1 h):** Trained a 22.7M Transformer and 10k BPE tokenizer from random weights on 327.68M TinyStories tokens, reaching **1.4099** full-split validation loss (perplexity 4.10).",
                    "**Track 2 (Colab L4, 73.9 h):** Trained a 124.7M Llama-style GQA model on 10.0B FineWeb-Edu tokens (**2.984** loss, **31.19%** HellaSwag vs. 29.65% GPT-2 124M, **52.2%** SST-5 tie), with CPU-verifiable releases.",
                    "**Track 3 (Modal 8xH100, 2.46 h):** Trained a 1.38B depth-24 model on 6.93B ClimbMix tokens to **DCLM CORE 0.2584** (GPT-2 XL reference: 0.256525), then released SFT and DPO chat models on Hugging Face for **USD 156.10** total.",
                ],
                (
                    "Honest caveats: datasets and tokenizers changed across tracks, so validation losses across "
                    "Tracks 1, 2, and 3 are not directly comparable. Fluent prose is not dependable knowledge: "
                    "the 124M model defines a prime number as 'divisible by more than 10', and the 1.38B chat "
                    "models still make confident factual errors and struggle with arithmetic."
                ),
                ["stage2_training_curves.png", "tinystories_curves.png"],
                [
                    "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?",
                    "Why did learning-rate decay matter so much in the 124M FineWeb-Edu run?",
                    "How did the 124M model compare to OpenAI's GPT-2 on HellaSwag and SST-5?",
                ],
            ),
            (
                "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?",
                "ClimbMix data + Muon on Modal 8xH100 hit GPT-2 XL's CORE in 2.46 hours.",
                [
                    ("DCLM CORE", "0.2584 vs 0.256525"),
                    ("8xH100 speed", "~818k tok/s (49% MFU)"),
                    ("Total Modal cost", "USD 156.10"),
                ],
                [
                    "**Code & data first:** Prepared 220 ClimbMix shards (11.85B tokens) on Modal CPUs for under USD 1.15 and CPU-tested all training, Muon optimizer, CORE, SFT, and DPO code before renting GPUs.",
                    "**Pretraining run (December 20, 2026):** Trained 1,384,122,122 parameters (0.73B scaling params) on **6.93B tokens** (6,612 steps, 1.28 s/step, 54.1 GB/GPU, zero loss spikes) to **0.2584 CORE** and 0.6998 val bpb.",
                    "**Chat release & budget discipline:** SFT (**ChatCORE 0.2096**, model of record) and DPO (0.2029) finished at **USD 156.10** total (**USD 126.10 paid** after USD 30 credit), well under the USD 300 cap.",
                ],
                (
                    "Operational lesson: the first full run (`full-d24`) was cancelled at step 342 (~USD 7.60) "
                    "when Codespaces closed because the local entrypoint blocked on `.remote()`. Switching to "
                    "Modal `spawn`, 15-minute checkpoints, immediate Volume commits, and a cheap CPU `--action detach-test` "
                    "fixed it. Caveat: 0.2584 is one run inside nanochat's 0.251 to 0.268 spread, so it shows the "
                    "model reached GPT-2 XL's level, not that it beats GPT-2 XL."
                ),
                [],
                [
                    "Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?",
                    "Why did learning-rate decay matter so much in the 124M FineWeb-Edu run?",
                    "How did the 124M model compare to OpenAI's GPT-2 on HellaSwag and SST-5?",
                ],
            ),
            (
                "Why did learning-rate decay matter so much in the 124M FineWeb-Edu run?",
                "The final 2.0B-token decay delivered most of the visible validation gain.",
                [
                    ("At 8.0B stable", "3.157 val loss"),
                    ("After 2.0B decay", "2.994 (2.984 full)"),
                    ("LR sweep winner", "2e-3 (4.220)"),
                ],
                [
                    "**LR sweep first (210M tokens/run):** `2e-3` won on validation loss (4.220 at step 400) and stability, while `3e-3` spiked near 130M tokens.",
                    "**Stable phase vs. decay:** After 8.0B tokens at constant LR, validation loss (3.157) was still above the decayed 3.0B Stage 1 branch (3.136 on 512 windows; 3.126 full split).",
                    "**Sharp drop during decay:** Decaying LR over the final 2.0B tokens dropped validation loss by **0.163 nats** to **2.994** (**2.984** full split, perplexity 19.8) over 10.0B tokens (73.9 h on Colab L4).",
                ],
                (
                    "Both phases mattered: decaying from 8.0B tokens instead of 2.5B ended 0.142 nats lower on "
                    "the full validation split. Reproducibility: `scripts/verify_release.py` verifies SHA-256 "
                    "hashes and recomputes 2.9934 vs. 2.9936 logged on 2 CPU cores in ~10 minutes."
                ),
                ["stage2_training_curves.png", "lr_sweep.png"],
                [
                    "How did the 124M model compare to OpenAI's GPT-2 on HellaSwag and SST-5?",
                    "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?",
                    "Walk me through CS336: how did the 3 tracks scale from 22.7M to 1.38B?",
                ],
            ),
            (
                "How did the 124M model compare to OpenAI's GPT-2 on HellaSwag and SST-5?",
                "The 10B 124M model led GPT-2 on HellaSwag and tied it on SST-5 fine-tuning.",
                [
                    ("HellaSwag", "31.19% vs 29.65%"),
                    ("SST-5 full FT", "52.2% tie"),
                    ("LoRA (0.2% params)", "50.8%"),
                ],
                [
                    "**HellaSwag (10,042 examples):** The Final 10B model scored **31.19%** `acc_norm` vs. **29.65%** for OpenAI's GPT-2 124M on the same evaluation code (Stage 1 3B: 28.62%; factual probes top-1: 73% vs. 37%).",
                    "**SST-5 fine-tuning (3 seeds, 23.1% majority baseline):** Full fine-tuning reached **52.2% +/- 1.3**, tying GPT-2 124M (**52.2% +/- 1.0**), while LoRA reached **50.8%** training only 0.2% of parameters.",
                    "**Where GPT-2 led:** GPT-2 124M still beat the Final 10B model at zero-shot SST-5 prompting (**33.3%** vs. 27.1%), and every model (GPT-2 included) looped under greedy decoding.",
                ],
                (
                    "Caveat: the 124.7M Llama-style model and OpenAI's GPT-2 124M differ in training datasets "
                    "and tokenizers, so this compares two models rather than controlled recipes. The dev-chosen "
                    "SST-5 LoRA release (`fineweb-edu-124m-sst5-v1`) verifies on CPU at 51.58% fp32 vs. 51.6% fp16."
                ),
                ["inference_progress.png", "sst5_accuracy.png"],
                [
                    "Why did learning-rate decay matter so much in the 124M FineWeb-Edu run?",
                    "How did the 1.38B Track 3 model reach GPT-2 XL's CORE score for $156?",
                    "Walk me through Mario Ops: what was the main finding?",
                ],
            ),
        ]
        for q, headline, metrics, bullets, details, files, follow_ups in cs336_specs:
            card = _make_project_card(
                cs336,
                headline=headline,
                metrics=metrics,
                bullets=bullets,
                details=details,
                asset_files=files,
                follow_ups=follow_ups,
                relative_urls=relative_urls,
            )
            cards[normalize_question(q)] = card.to_dict()

    return cards


def build_static_bundle_data(library: PortfolioLibrary) -> dict[str, Any]:
    """Assemble static-data.json consumed by web/app.js on GitHub Pages."""
    projects = []
    for summary in library.list_summaries():
        item = dict(summary)
        if item.get("hero_asset"):
            hero = dict(item["hero_asset"])
            hero["url"] = _rewrite_asset_url(hero["url"], relative=True)
            item["hero_asset"] = hero
        item["assets"] = [
            {**a, "url": _rewrite_asset_url(a["url"], relative=True)}
            for a in (item.get("assets") or [])
        ]
        projects.append(item)

    return {
        "mode": "static",
        "github_profile_url": GITHUB_PROFILE_URL,
        "github_discussions_url": GITHUB_DISCUSSIONS_URL,
        "projects": projects,
        "cards": build_curated_static_cards(library, relative_urls=True),
        "identity_card": build_identity_card(IDENTITY_REPLY, library).to_dict(),
        "contact_card": build_static_contact_card(library).to_dict(),
        "off_topic_card": build_off_topic_card(OFF_TOPIC_HEADLINE, library).to_dict(),
        "freeform_card": build_static_freeform_card(library).to_dict(),
    }
