---
slug: guide-post-training-lora-rlvr
order: 12
kicker: POST-TRAINING & ADAPTATION
track: Evals & Training
title: Post-Training & Fine-Tuning in Practice: SFT, LoRA, DPO, and Verifiable-Reward RL (GRPO/RLVR)
subtitle: A practitioner's decision framework for choosing between prompting, LoRA/QLoRA SFT, preference alignment, and verifiable-reward RL—and avoiding dataset collapse.
reading_time: 7 min read
updated_at: "2026-12-02"
description: Engineering guide to LLM post-training and fine-tuning: when to fine-tune vs prompt, LoRA/QLoRA SFT, DPO preference tuning, GRPO/RLVR verifiable rewards, and eval gates.
keywords: post-training, fine-tuning, sft, lora, qlora, dpo, grpo, rlvr, verifiable rewards, distillation
---

## When to Fine-Tune vs. When to Stay on Prompting and RAG

Fine-tuning weights is the highest-maintenance lever in a Generative AI stack. Every custom checkpoint requires a data pipeline, GPU training jobs, regression benchmarks, and dedicated serving capacity (or multi-LoRA adapter hosting). Before training a model, confirm that prompting, structured decoding, and retrieval engineering cannot solve the problem cheaply.

Post-training delivers clear, compounding ROI in four concrete scenarios:

1. **Cost and latency distillation**: A frontier model solves your extraction, classification, or tool-routing task at 96% accuracy, but costs $15/M tokens and takes 2.5 seconds. Distilling 5,000 to 25,000 verified frontier trajectories into a 7B–14B open-weight model routinely preserves 94% to 97% accuracy at one-tenth the cost and one-fourth the latency.
2. **Rigid behavioral or format compliance**: When a model must emit proprietary DSLs, strict multi-step tool protocols, or domain-specific clinical/legal styles without burning 3,000 tokens of few-shot prompt examples on every call.
3. **Verifiable multi-step reasoning**: Tasks with programmatic ground truth—SQL generation against a live schema, unit-test-verified code patches, mathematical derivations, or formal policy checks—respond dramatically to Reinforcement Learning with Verifiable Rewards (RLVR).
4. **Private domain adaptation**: Codebases, telemetry schemas, or internal APIs that never appeared in public pretraining corpora and require deep syntactic fluency rather than surface-level chunk lookup.

Never fine-tune to inject rapidly changing facts (pricing tables, inventory, daily news). Knowledge that expires weekly belongs in retrieval indexes, not in model weights.

## Comparing Post-Training Paradigms

Modern post-training rarely stops at vanilla Supervised Fine-Tuning (SFT). Each method optimizes a different objective and carries distinct data and compute requirements.

| Method | Supervision Signal | Memory & Compute | Best Use Case | Primary Failure Mode |
| --- | --- | --- | --- | --- |
| **LoRA / QLoRA SFT** | Gold `(prompt, response)` pairs | Low (1–4 GPUs; 0.5–2% trainable params) | Format compliance, style, frontier distillation | Memorizing surface phrasing; catastrophic forgetting |
| **Full-Parameter SFT** | Large curated trajectory corpus (50k+ rows) | High (multi-node FSDP / ZeRO-3) | Deep domain shift, new languages or coding DSLs | Overfitting and loss of general instruction following |
| **DPO / SimPO** | Paired `(chosen, rejected)` preference tuples | Moderate (no separate reward model) | Reducing verbosity, refusal tuning, tone calibration | Length bias (favoring verbose outputs) and margin collapse |
| **GRPO / RLVR** | Programmatic verifier reward on G sampled rollouts | High rollout throughput; no critic network | Code, SQL, math, strict schema/tool-use reasoning | Reward hacking against weak or incomplete verifiers |

In practice, teams run a two-stage recipe: **lightweight SFT** to teach the output format and cold-start valid trajectories, followed by **DPO** (for subjective quality/style) or **GRPO/RLVR** (when an executable verifier exists).

## Data Curation and Rejection Sampling Beat Raw Volume

Across nearly all post-training failures, the bottleneck is dataset quality rather than optimizer hyperparameters. One thousand clean, deduplicated, verified examples consistently outperform 50,000 noisy scraped logs.

Apply four strict data-hygiene rules before launching a training run:

- **Deduplicate semantically, not just by exact string**: Near-duplicate prompts dominate gradient updates and cause the checkpoint to regurgitate boilerplate templates. Run MinHash or embedding cosine deduplication (threshold 0.92) across train and eval splits.
- **Filter with rejection sampling**: When distilling from a frontier teacher model, sample 4 to 8 candidates per prompt and keep only trajectories that pass deterministic checks (valid JSON, passing SQL execution, passing unit tests, grounded citations).
- **Preserve a general capability replay mix**: Mix 10% to 20% general instruction-following and safety-refusal examples into narrow domain SFT datasets. Pure narrow fine-tuning degrades basic reasoning and breaks adherence to out-of-distribution system instructions.
- **Enforce zero train-test leakage**: Freeze your held-out evaluation benchmark before generating synthetic data, and strip any training example with high n-gram overlap against eval prompts.

## Practical LoRA SFT and GRPO Configuration

Modern LoRA adapters should target **all linear projection layers** (`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`) rather than attention projections alone; targeting MLP projections recovers most of the accuracy gap against full fine-tuning at a fraction of the VRAM.

```yaml
training_pipeline:
  base_model: Qwen/Qwen2.5-14B-Instruct
  stage_1_sft:
    method: lora
    precision: bf16
    lora_rank: 32
    lora_alpha: 64
    lora_dropout: 0.05
    target_modules: [q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj]
    learning_rate: 1.5e-4
    lr_scheduler: cosine
    warmup_ratio: 0.05
    epochs: 2
    effective_batch_size: 64
    packing: true
    max_seq_len: 8192
  stage_2_rlvr:
    algorithm: grpo
    group_size: 8
    kl_beta: 0.04
    clip_epsilon: 0.2
    max_completion_tokens: 2048
    verifiers:
      - name: sql_syntax_and_exec
        weight: 0.70
        timeout_seconds: 5
      - name: schema_format_exact
        weight: 0.30
    rollout_engine: vllm_colocated
```

For **GRPO (Group Relative Policy Optimization)**, the model generates `G` rollouts (typically 8 to 16) per prompt, scores each rollout with deterministic verifiers, and normalizes advantages within the group—eliminating the memory-heavy value/critic network required by PPO. Keep `kl_beta` non-zero (typically 0.02 to 0.08) early in training so the policy does not drift into unreadable gibberish that still technically satisfies a loose regex verifier.

## Guarding Against Reward Hacking and Capability Regression

Verifiable-reward RL is remarkably effective at finding loopholes in your grading script. If your SQL verifier checks only that the query executes without error and returns the right row count, GRPO will discover trivial `LIMIT` hacks. If your code verifier runs only two happy-path unit tests, the model will hardcode return values.

Defend against reward hacking and regressions with three engineering controls:

1. **Adversarial hidden test suites**: Hold out edge-case assertions (null handling, timezone boundaries, empty tables, negative inputs) inside the verifier and rotate randomized test fixtures during RL rollouts.
2. **Composite format + correctness rewards**: Gate partial credit cleanly—require valid structural tags before awarding full execution reward, and penalize runaway token verbosity.
3. **Dual-track evaluation gates**: Before promoting any checkpoint to serving, evaluate it on both your **target task suite** (must beat the baseline by a statistically significant margin) and a **general regression canary** (instruction following, refusal calibration, structured JSON adherence, and latency/token-length distribution).

## Serving Multi-LoRA Adapters in Production

Deploying a separate full-weight GPU cluster for every fine-tuned task destroys unit economics. Inference engines such as **vLLM** and **SGLang** support **dynamic multi-LoRA serving** (via Punica/SGMV kernels), allowing a single base-model deployment to serve dozens of domain-specific LoRA adapters simultaneously within the same continuous batch.

To keep multi-LoRA serving fast, standardize on a single base model family and consistent adapter rank (`r=16` or `r=32`) across teams, pin adapter versions by immutable artifact hash, and monitor per-adapter TTFT and output token length in production telemetry.

## Production Checklist

- [ ] Confirm prompting, structured decoding, and RAG baselines are exhausted before committing to weight training.
- [ ] Run semantic deduplication and deterministic rejection sampling across all SFT and distillation datasets.
- [ ] Include 10% to 20% general instruction replay data to prevent catastrophic forgetting on out-of-domain prompts.
- [ ] Target both attention and MLP linear projections when configuring LoRA adapters.
- [ ] Harden RLVR/GRPO verifiers with randomized edge-case fixtures and length penalties to prevent reward hacking.
- [ ] Gate checkpoint promotion on both target-task lift and a general capability/safety regression canary.
- [ ] Serve domain adapters via multi-LoRA hosting on a shared base model rather than dedicated per-task GPU replicas.
- [ ] Version every dataset snapshot, verifier commit, and adapter artifact so any production checkpoint is reproducible.
