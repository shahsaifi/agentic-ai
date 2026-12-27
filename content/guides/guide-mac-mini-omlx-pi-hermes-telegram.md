---
slug: guide-mac-mini-omlx-pi-hermes-telegram
order: 17
kicker: LOCAL INFERENCE
track: Inference & Serving
title: Local AI Stack on Mac mini (Apple M6, 32GB): oMLX, Open-Source MLX Models, Pi Agent, Hermes, and Telegram
subtitle: Complete architecture and configuration guide for running Qwen4-35B-A3B and GLM-4.7-Flash locally via oMLX on a 32GB Apple M6 Mac mini—powering both the Pi terminal coding agent and an always-on, Docker-sandboxed Hermes Telegram bot.
reading_time: 14 min read
updated: 2026-12-27
description: Run open-source MLX models (Qwen4-35B-A3B and GLM-4.7-Flash) locally on an Apple M6 32GB Mac mini with oMLX, Pi coding agent, Hermes Agent, and Telegram.
keywords: oMLX Mac mini, Apple M6 32GB local LLM, Qwen4-35B-A3B MLX, GLM-4.7-Flash MLX, oMLX TurboQuant KV cache, oMLX PLE SSD offload, Pi coding agent oMLX, Hermes Agent local LLM, Hermes Telegram bot, local AI agent stack macOS, Docker sandbox AI agent, Apple Silicon MLX serving
---

Most local-LLM setups force an awkward compromise: either run a small model that fits easily in RAM but struggles on multi-file coding, or dedicate your workstation to a single chat window while still paying $200+/month in cloud API bills for everything else.

This guide documents a different pattern: turning a single **32 GB Apple M6 Mac mini** into a shared, always-on inference appliance (`oMLX`) that simultaneously drives an interactive terminal coding agent (`Pi`) and a 24/7, phone-reachable personal assistant (`Hermes` over Telegram with local Whisper voice transcription)—running a **28.74 GiB multimodal MoE model at 64K context** without triggering macOS swap or sending a single byte of code or audio to third-party APIs.

## Architecture Overview and Mac mini Hardware Spec

At runtime, traffic from both your terminal and your phone converges on a single loopback inference endpoint (`http://127.0.0.1:8443/v1`), so both agents share one resident model and a warm NVMe KV prefix cache:

![Local AI Stack Architecture on Mac mini (Apple M6, 32GB): Pi Coding Agent and Hermes Telegram Gateway sharing oMLX v0.8.8 on 127.0.0.1:8443](assets/mac-mini-omlx-architecture.svg)

*Figure 1: Shared loopback MLX architecture on a 32 GB Apple M6 Mac mini. Click diagram to zoom.*

This stack runs on a **Mac mini (`Mac18,5`)** with the following verified hardware and software baseline:

| Component | Specification | Role in Stack |
| :--- | :--- | :--- |
| **Machine** | Mac mini (`Mac18,5`), macOS 27.3.1 | Always-on local AI host |
| **SoC / CPU** | Apple M6 — 12-core CPU (2 Super, 4 Performance, 6 Efficiency) | Prefill scheduling, Docker sandbox, gateway supervision |
| **GPU** | 12-core Apple M6 GPU (Metal 4) | MLX tensor execution and token decode |
| **Unified Memory** | 32 GB (27.0 GB custom oMLX ceiling) | Model weights + TurboQuant KV cache + macOS headroom |
| **Storage** | 512 GB NVMe SSD (~460 GiB APFS volume) | MLX model weights (~44.5 GiB) + 20 GB persistent SSD KV cache |
| **Inference Server** | `oMLX` v0.8.8 (`http://127.0.0.1:8443/v1`) | Shared OpenAI-compatible MLX engine for all clients |
| **Coding Agent** | `Pi` v1.10.0 (`~/.pi/agent/`) | Terminal coding, file editing, multimodal debugging |
| **Personal Agent** | `Hermes Agent` v1.0.8 (`~/.hermes/`) | Always-on assistant, memory, cron jobs, Docker sandbox, Telegram gateway |

### Local Appliance vs. Cloud Subscriptions: Honest Trade-offs

Before replicating this stack, weigh where a 32 GB Mac mini wins decisively and where cloud frontier APIs still hold an edge:

| Dimension | Local Mac mini Stack (oMLX + Pi + Hermes) | Cloud Frontier APIs |
| :--- | :--- | :--- |
| **Marginal Cost** | $0 per token (flat wall power); run cron jobs and pre-commit hooks freely | $100–$300+/month under heavy agentic coding and 24/7 loops |
| **Privacy & Data Residency** | 100% on-device: private repos, voice notes, and internal CSVs never leave the machine | Prompts, files, and audio traverse third-party servers |
| **Concurrency & Latency** | Smooth for 1–2 concurrent local streams (`max_concurrent_requests: 2` + MTP), but cold 64K prefills are slower than H200 clusters and model swaps pause briefly | Instant massive-context prefill and high multi-user parallelism |
| **Autonomy & Reliability** | Zero rate limits, zero unexpected billing spikes, works offline for Pi | Subject to API rate limits, outages, and per-token runaway loops |

## The 28.74 GiB Paradox: 32 GB Unified Memory Budget

At first glance, running a **28.74 GiB** model at **65,536 context** alongside macOS, Docker, Pi, and Hermes inside **32 GB** of unified memory should immediately hit swap. The reason it stays green is a four-part memory architecture inside oMLX:

| Budget Slice | Allocation / Mechanism | Why It Matters |
| :--- | :--- | :--- |
| **macOS + Docker + Agents** | ~5.0 GB reserved headroom | Enforced via `memory_guard_custom_ceiling_gb: 27.0` so Metal never starves the OS or Docker daemon |
| **Model Weights (`qwen4-35b-a3b`)** | < 27.0 GB wired (28.74 GiB on disk) | `qwen4_ple_ssd_offload: true` streams Per-Layer Embedding (PLE) tables from NVMe instead of pinning them in wired RAM |
| **64K KV Cache** | ~50% smaller via 8-bit TurboQuant | `turboquant_skip_last: true` leaves the final attention layer unquantized to protect strict JSON tool-call accuracy |
| **Cross-Agent Prefix Reuse** | 20 GB persistent NVMe store (`~/.omlx/kv-cache`) | Switching between Pi and Hermes reloads KV blocks from SSD instead of re-prefilling thousands of system tokens |

Because `single_model_mode: true` guarantees only one model occupies wired memory at a time, you can pair a flagship multimodal MoE model with a lightweight fast-swap secondary model:

| Model ID | Format & Disk Size | Context Window | KV Cache | Strengths & Role |
| :--- | :--- | :--- | :--- | :--- |
| **`qwen4-35b-a3b`** (default) | `Qwen4-35B-A3B (oQ3e-MTP)` MLX, **28.74 GiB** | 65,536 tokens (32,768 max output) | 8-bit TurboQuant (`skip_last: true`) | Multimodal (`text` + `image`), 35B MoE / 3B active, MTP speculative decode; primary model for both Pi and Hermes |
| **`glm-4.7-flash`** (secondary) | `GLM-4.7-Flash (4-bit MLX)`, **15.71 GiB** | 32,768 tokens | 4-bit TurboQuant (`skip_last: true`) | Fast text-only reasoning and quick edits with ~13 GB lighter RAM footprint |

## Layer 1: Configuring oMLX on Apple Silicon

Install oMLX (macOS app `/Applications/oMLX.app` plus CLI `~/.local/bin/omlx`) and verify the version:

```bash
omlx --version
# 0.8.8
```

### Core Server, Memory, Scheduler, and SSD Cache (`~/.omlx/settings.json`)

> **Why these settings matter:** `single_model_mode: true` and `memory_guard_custom_ceiling_gb: 27.0` protect macOS from swap; `gpu_keep_warm_interval: 0.5` keeps Metal clocks hot between rapid agent tool calls; and `max_concurrent_requests: 2` with `decode_fairness: true` lets Hermes cron jobs run alongside an active Pi terminal session.

```json
{
  "version": "1.0",
  "server": {
    "host": "127.0.0.1",
    "port": 8443,
    "auto_start_on_launch": true,
    "sse_keepalive_mode": "chunk",
    "burst_decode_mode": "aggressive",
    "preserve_mid_system_cache": true,
    "gpu_keep_warm_interval": 0.5,
    "gpu_keep_warm_idle_window": 300.0
  },
  "model": {
    "model_dir": "/Users/<you>/.omlx/models",
    "single_model_mode": true
  },
  "memory": {
    "memory_guard_tier": "custom",
    "memory_guard_custom_ceiling_gb": 27.0,
    "soft_threshold": 0.85,
    "hard_threshold": 0.95
  },
  "scheduler": {
    "max_concurrent_requests": 2,
    "chunked_prefill": true,
    "prefill_priority": "context",
    "concurrent_priority": "balanced",
    "decode_fairness": true
  },
  "cache": {
    "enabled": true,
    "hot_cache_only": false,
    "gdn_ssd_split_enabled": true,
    "gdn_sidecar_precision": "fp32",
    "ssd_cache_dir": "/Users/<you>/.omlx/kv-cache",
    "ssd_cache_max_size": "20GB",
    "initial_cache_blocks": 256
  },
  "auth": {
    "api_key": "sk-omlx-local",
    "skip_api_key_verification": true,
    "allow_unauthenticated_inference": true
  },
  "sampling": {
    "max_context_window": 65536,
    "max_tokens": 32768
  }
}
```

### Per-Model Tuning (`~/.omlx/model_settings.json`)

> **Why these settings matter:** `qwen4_ple_ssd_offload: true` makes the 28.74 GiB MoE fit cleanly in 32 GB RAM, `mtp_enabled: true` speeds up decode via Multi-Token Prediction, `loopcd_enabled: true` halts repetitive reasoning loops, and `ttl_seconds: 1800` reclaims RAM after 30 minutes of idle time.

```json
{
  "version": 4,
  "models": {
    "qwen4-35b-a3b": {
      "display_name": "Qwen4-35B-A3B (oQ3e-MTP)",
      "is_default": true,
      "max_context_window": 65536,
      "temperature": 0.7,
      "top_p": 0.95,
      "top_k": 20,
      "presence_penalty": 0.5,
      "ttl_seconds": 1800,
      "qwen4_ple_ssd_offload": true,
      "preserve_thinking": true,
      "cache_reasoning_output": true,
      "turboquant_kv_enabled": true,
      "turboquant_kv_scheme": "turboquant",
      "turboquant_kv_bits": 8.0,
      "turboquant_skip_last": true,
      "mtp_enabled": true,
      "loopcd_enabled": true,
      "skip_vision_encoder": false
    },
    "glm-4.7-flash": {
      "max_context_window": 32768,
      "temperature": 0.7,
      "top_p": 1.0,
      "min_p": 0.01,
      "ttl_seconds": 1800,
      "preserve_thinking": true,
      "cache_reasoning_output": true,
      "turboquant_kv_enabled": true,
      "turboquant_kv_scheme": "turboquant",
      "turboquant_kv_bits": 4.0,
      "turboquant_skip_last": true,
      "mtp_enabled": false
    }
  }
}
```

Verify oMLX is serving both models before wiring up agents:

```bash
curl -s http://127.0.0.1:8443/v1/models | python3 -m json.tool
```

## Layer 2: Wiring the Pi Coding Agent to oMLX

Pi (`v1.10.0`) acts as the interactive terminal coding agent in your local repositories. Register oMLX as a custom `openai-completions` provider in `~/.pi/agent/models.json`.

> **Why these settings matter:** `chatTemplateKwargs` maps Pi's `/thinking` levels (`off`, `low`, `high`, `xhigh`) cleanly onto oMLX's chat template, and matching `glm-4.7-flash`'s `contextWindow` to `32768` ensures Pi triggers compaction before oMLX's 32K context ceiling.

```json
{
  "$schema": "https://pi.dev/schemas/models.schema.json",
  "providers": {
    "omlx": {
      "name": "oMLX (Apple Silicon)",
      "baseUrl": "http://127.0.0.1:8443/v1",
      "apiKey": "sk-omlx-local",
      "authHeader": true,
      "api": "openai-completions",
      "models": [
        {
          "id": "qwen4-35b-a3b",
          "name": "Qwen4 35B-A3B (oQ3e-MTP MLX)",
          "reasoning": true,
          "thinkingLevelMap": {
            "off": "off",
            "low": "low",
            "high": "high",
            "xhigh": "xhigh"
          },
          "input": ["text", "image"],
          "cost": { "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0 },
          "contextWindow": 65536,
          "maxTokens": 32768,
          "compat": {
            "supportsStore": false,
            "supportsUsageInStreaming": true,
            "supportsStrictMode": false,
            "maxTokensField": "max_tokens",
            "thinkingFormat": "chat-template",
            "chatTemplateKwargs": {
              "enable_thinking": { "$var": "thinking.enabled" },
              "reasoning_effort": { "$var": "thinking.effort" }
            }
          }
        },
        {
          "id": "glm-4.7-flash",
          "name": "GLM-4.7-Flash (4-bit MLX)",
          "reasoning": true,
          "thinkingLevelMap": {
            "off": "off",
            "medium": "medium"
          },
          "input": ["text"],
          "cost": { "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0 },
          "contextWindow": 32768,
          "maxTokens": 16384,
          "compat": {
            "supportsStore": false,
            "supportsUsageInStreaming": true,
            "supportsStrictMode": false,
            "maxTokensField": "max_tokens",
            "thinkingFormat": "qwen-chat-template"
          }
        }
      ]
    }
  }
}
```

Then configure defaults, per-model compaction budgets, and generous local HTTP timeouts in `~/.pi/agent/settings.json`:

> **Why these settings matter:** `httpIdleTimeoutMs: 600000` (10 minutes) stops Pi from aborting long local prefills or `high`/`xhigh` reasoning traces, while `notices.cacheMisses: true` flags prefix-cache invalidations immediately so sessions stay fast.

```json
{
  "$schema": "https://pi.dev/schemas/settings.schema.json",
  "defaultProvider": "omlx",
  "defaultModel": "qwen4-35b-a3b",
  "defaultThinkingLevel": "low",
  "modelThinkingLevels": {
    "omlx/qwen4-35b-a3b": "low",
    "omlx/glm-4.7-flash": "medium"
  },
  "enabledModels": [
    "omlx/qwen4-35b-a3b:low",
    "omlx/glm-4.7-flash:medium"
  ],
  "defaultTools": ["+grep", "+find", "+ls"],
  "compaction": {
    "enabled": true,
    "reserveTokens": 10240,
    "keepRecentTokens": 10240,
    "modelOverrides": {
      "omlx/qwen4-35b-a3b": { "reserveTokens": 10240, "keepRecentTokens": 12288 },
      "omlx/glm-4.7-flash": { "reserveTokens": 8192, "keepRecentTokens": 8192 }
    }
  },
  "cacheWarming": "off",
  "httpIdleTimeoutMs": 600000,
  "notices": { "cacheMisses": true }
}
```

## Layer 3: Hermes Agent, Security Model, and Telegram Gateway

While Pi lives in your terminal for focused coding, **Hermes Agent (`v1.0.8`)** runs continuously on the Mac mini as a persistent assistant with long-term memory, skills, cron scheduling, local speech-to-text (Whisper + Silero VAD), and a Telegram bot gateway.

### Threat Model and Blast Radius

Connecting a remote messaging app (Telegram) to a shell-capable agent on your primary machine requires explicit boundaries. Three independent guardrails confine the blast radius:

| Attack Surface | Threat | Guardrail in This Stack |
| :--- | :--- | :--- |
| **Telegram Bot Handle** | Strangers discovering the bot handle and issuing prompts | `TELEGRAM_ALLOWED_USERS` numeric ID allowlist silently drops all unauthorized traffic |
| **Prompt Injection / Destructive Shell Command** | Agent tricked into deleting host files or reading SSH keys | `terminal.backend: "docker"` + `docker_mount_cwd_to_workspace: false` confines all shell execution strictly to `~/hermes-sandbox:/workspace` |
| **Local Network (LAN)** | Unauthenticated inference endpoint probed from another device on Wi-Fi | oMLX binds strictly to `127.0.0.1:8443` (loopback-only; unreachable over LAN) |

### Model, Sandbox, Memory, and Voice Config (`~/.hermes/config.yaml`)

> **Why these settings matter:** `docker_mount_cwd_to_workspace: false` ensures the host filesystem is never accidentally exposed, `stt.enabled: true` transcribes Telegram voice notes locally with Whisper + Silero VAD, and `cron.catch_up_missed: true` recovers scheduled jobs after reboots.

```yaml
model:
  default: "qwen4-35b-a3b"
  provider: "custom"
  api_key: "sk-omlx-local"
  base_url: "http://127.0.0.1:8443/v1"
  context_length: 65536

terminal:
  backend: "docker"
  cwd: "/workspace"
  docker_image: "nousresearch/hermes-sandbox:desktop"
  timeout: 180
  home_mode: "profile"
  docker_mount_cwd_to_workspace: false
  docker_run_as_host_user: true
  docker_volumes:
    - "/Users/<you>/hermes-sandbox:/workspace"
  lifetime_seconds: 300

memory:
  memory_enabled: true

cron:
  catch_up_missed: true

stt:
  enabled: true

webapp:
  enabled: true
```

### Telegram Credentials and Access Control (`~/.hermes/.env`)

Create a bot with `@BotFather`, retrieve your numeric Telegram user ID, and store credentials in `~/.hermes/.env` (never commit this file to git):

```ini
TELEGRAM_BOT_TOKEN=<YOUR_TELEGRAM_BOT_TOKEN>
TELEGRAM_ALLOWED_USERS=<YOUR_NUMERIC_TELEGRAM_USER_ID>
TELEGRAM_HOME_CHANNEL=<YOUR_TELEGRAM_CHAT_ID>
```

Start the supervised Hermes gateway and confirm Telegram is connected:

```bash
hermes gateway run --external-supervisor

# Verify live gateway health and Telegram connection state
cat ~/.hermes/gateway_state.json | python3 -m json.tool
# Look for: "gateway_state": "running" and "platforms": {"telegram": {"state": "connected"}}
```

## Four Practical Examples on This Stack

### Example 1: Multimodal UI Debugging and Patching in Pi

Because `qwen4-35b-a3b` keeps `skip_vision_encoder: false` in oMLX and `"input": ["text", "image"]` in Pi, you can pass a broken mobile screenshot directly into a terminal coding session:

```bash
pi --model omlx/qwen4-35b-a3b --thinking high \
  "Inspect mobile-bug.png and docs/assets/style.css. Explain why the navigation bar wraps on 390px viewports, patch the CSS, and run .venv/bin/pytest -q."
```

Pi reads both the image and the stylesheet, edits the CSS, and runs your test suite locally while oMLX reuses the SSD KV cache across every tool turn.

### Example 2: Fast Pre-Commit Diff Reviews with `glm-4.7-flash`

For fast, text-only checks where you do not need vision or a 35B MoE, run Pi headlessly in `--print --no-session` mode against `glm-4.7-flash`:

```bash
pi --print --no-session --model omlx/glm-4.7-flash --tools bash,read \
  "Run git diff --staged and check for hardcoded API keys, missing rel=noopener links, and untested edge cases. Output a concise pass/fail checklist."
```

Sample terminal output:

```text
[PASS] Secrets scan: no API keys, bot tokens, or private IPs in staged diff.
[PASS] HTML hardening: all target="_blank" anchors include rel="noopener noreferrer".
[FAIL] Tests: new lightbox helper in markdown_store.py lacks a unit test for ESC dismissal.
Result: 2/3 passed — add a regression test before pushing.
```

Because `single_model_mode` is active, oMLX cleanly swaps `qwen4-35b-a3b` out of unified memory and loads `glm-4.7-flash` without hitting memory pressure.

### Example 3: Remote Voice-Note Coding via Telegram + Docker Sandbox

While away from your desk, send a Telegram voice message to your Hermes bot:

> "Inspect `benchmarks.csv` in `/workspace`, write a Python script to compute p50 and p95 latency by quantization level, and send me the summary table."

Hermes transcribes the audio locally via Whisper + Silero VAD, sends the prompt to `qwen4-35b-a3b` on `127.0.0.1:8443`, executes the script inside `nousresearch/hermes-sandbox:desktop`, and replies in Telegram:

```text
Quantization Latency Summary (/workspace/benchmarks.csv)
- oQ3e-MTP (8-bit KV):  p50 = 41.2 tok/s | p95 = 38.6 tok/s
- 4-bit MLX (4-bit KV): p50 = 58.9 tok/s | p95 = 54.1 tok/s
Executed in Docker sandbox (/workspace/summarize_bench.py, exit 0)
```

No audio, CSV rows, or generated code ever leave your Mac mini.

### Example 4: Scheduled Morning Briefings via Hermes Cron

Use Hermes's built-in cron scheduler with `cron.catch_up_missed: true` and `TELEGRAM_HOME_CHANNEL` to push an automated briefing to your phone every morning:

```text
In Telegram to your Hermes bot:
"Create a daily cron job at 08:30 that checks disk space on /workspace, summarizes any new markdown files added in the last 24 hours, and sends a 5-bullet briefing to my home channel."
```

Sample 08:30 Telegram delivery:

```text
Morning Workspace Briefing (08:30)
- Disk: 209 GiB free on APFS volume; oMLX KV cache at 6.4 / 20.0 GB.
- New files (24h): 2 markdown drafts added under /workspace/notes/.
- Gateway: Telegram connected; 0 missed cron jobs overnight.
- Docker sandbox: clean (0 dangling containers).
- Action item: review draft-eval-harness.md before standup.
```

Even if you are actively coding in Pi at 08:30, oMLX's `max_concurrent_requests: 2` and `decode_fairness: true` keep both streams responsive.

## Operational Checklist and Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| Memory pressure turns yellow during 64K sessions | PLE offload disabled or ceiling raised too high | Confirm `qwen4_ple_ssd_offload: true`, `single_model_mode: true`, and `memory_guard_custom_ceiling_gb: 27.0` in `~/.omlx/` |
| Pi times out on large repository prefills | Default HTTP idle timeout too short | Keep `"httpIdleTimeoutMs": 600000` in `~/.pi/agent/settings.json` |
| Slow repeat turns in Pi or Hermes | KV prefix cache invalidated or SSD cache full | Watch Pi's `cacheMisses` notices and verify `~/.omlx/kv-cache` stays within the 20 GB cap |
| Telegram bot stops responding after reboot | Hermes gateway supervisor not running | Check `~/.hermes/gateway_state.json` and `~/.hermes/logs/gateway.error.log`; restart `hermes gateway run --external-supervisor` |
| Hermes shell tool cannot see host repo files | Docker sandbox isolation working as intended | Place shared files inside `~/hermes-sandbox` (mapped to `/workspace`) rather than disabling `docker_mount_cwd_to_workspace: false` |
