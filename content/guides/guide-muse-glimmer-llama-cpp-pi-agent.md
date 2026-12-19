---
slug: guide-muse-glimmer-llama-cpp-pi-agent
order: 16
kicker: LOCAL INFERENCE
track: Inference & Serving
title: How to Run Muse-Glimmer-1.5-30B with llama.cpp: Pi Coding Agent Setup, DFlash Speculative Decoding, and Use Cases
subtitle: Step-by-step local setup for Meta's meta-models/Muse-Glimmer-1.5-30B GGUF with llama.cpp, DFlash speculative decoding, and vision mmproj—wired into the Pi coding agent with four real-world workflows.
reading_time: 10 min read
updated: 2026-12-19
description: Run meta-models/Muse-Glimmer-1.5-30B locally with llama.cpp, GGUF quants, DFlash speculative decoding, vision mmproj, and the Pi coding agent on Mac or GPU.
keywords: meta-models/Muse-Glimmer-1.5-30B, Muse-Glimmer-1.5-30B, Muse-Glimmer-1.5-30B GGUF, run Muse-Glimmer-1.5-30B locally, Muse-Glimmer-1.5-30B llama.cpp, Muse-Glimmer-1.5-30B DFlash, llama.cpp speculative decoding, llama.cpp mmproj vision, Pi coding agent local LLM, Meta Muse Glimmer 30B, local multimodal coding agent, llama-server router mode, Apple Silicon local LLM, 24GB GPU 30B LLM, Unsloth Muse-Glimmer GGUF
---

## Why Muse-Glimmer-1.5-30B Stands Out for Local Coding Agents

Most local coding setups today lean on mixture-of-experts (MoE) models such as Qwen4-35B-A3B because activating only 3B parameters per token keeps decode fast on unified memory. Meta Superintelligence Labs' `meta-models/Muse-Glimmer-1.5-30B` (Apache 2.0) takes a different architectural bet: a ~29.6B-parameter dense causal language model paired with an integrated ~1.8B ViT-G/14 perception encoder (`mmproj`) and a native 1M+ token context window.

Three properties make it compelling inside a local coding agent like Pi:

1. **Native multimodal vision and video**: Because the perception encoder is trained alongside the backbone rather than bolted on afterward, you can hand the agent UI screenshots, architecture diagrams, terminal captures, or build-failure graphs in the same session where it reads and edits source files.
2. **DFlash block-diffusion speculative decoding**: Dense 30B models read all ~30B weights per generated token, making raw autoregressive decode memory-bandwidth bound. Meta ships a companion `dflash` drafter model that proposes blocks of tokens in a single forward pass for parallel verification by the 30B backbone, recovering interactive token-per-second speeds without changing the output distribution.
3. **Terminal and multi-step tool reliability**: Muse-Glimmer-1.5-30B is tuned specifically for long-horizon agent trajectories and terminal coding harnesses, holding schema discipline across deep tool-call loops where smaller dense models drift.

## Hardware Requirements and GGUF Quantization Budget (16GB–64GB)

A dense 30B model has a slightly smaller total weight footprint than a 35B MoE at the same bit width, so 4-bit builds fit comfortably on a 24GB discrete GPU (such as an RTX 4090) or a 32GB–36GB Apple Silicon Mac. However, you need to budget for three separate artifacts if you enable everything: the main GGUF weights, the optional vision projector (`mmproj`, roughly 1.2–1.8GB), and the optional `dflash` drafter (~1–2GB).

| Quant (`Muse-Glimmer-1.5-30B`) | Approx. Weights | Recommended Hardware | Best For |
| :--- | :--- | :--- | :--- |
| **UD-IQ2_XXS / IQ3_XS** | ~10–13GB | 16GB VRAM/RAM (8k–16k ctx) | Tight budgets; expect weaker JSON tool accuracy |
| **INT4-Q4_K / IQ4_XS** | ~15.7–17GB | 24GB GPU or 32GB Mac (32k–64k ctx) | Recommended default with `mmproj` + `dflash` |
| **UD-Q4_K_XL / Q4_K_M** | ~18–19GB | 24GB GPU (modest ctx) or 32–36GB Mac | Strong tool calling and reasoning fidelity |
| **Q6_K / Q8_0** | ~24–31GB | 48GB–64GB+ unified memory or dual GPU | Maximum fidelity and 128k+ context |

Before downloading, inspect the exact file sizes in either Meta's official GGUF repository (`meta-models/Muse-Glimmer-1.5-30B-GGUF`) or Unsloth's dynamic-quant mirror (`unsloth/Muse-Glimmer-1.5-30B-GGUF`):

```bash
python3 -c '
import urllib.request, json
repo = "meta-models/Muse-Glimmer-1.5-30B-GGUF"
data = json.loads(urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true").read())
for s in data.get("siblings", []):
    fn = s["rfilename"]
    if fn.endswith(".gguf"):
        size = s.get("size", 0) / 1024**3
        print(f"{size:6.2f} GiB  {fn}")
'
```

On a 32GB Apple Silicon Mac, keep the combined weights + `mmproj` + `dflash` under ~20GB so Metal's ~22–24GB wired memory budget still leaves room for an 8-bit KV cache and macOS itself. If you only need text-based coding, omitting `mmproj` immediately frees over a gigabyte for context.

## Installing llama.cpp and the Pi Coding Agent

Because Muse-Glimmer-1.5 uses a newer architecture and DFlash speculative decoding support, an outdated `llama.cpp` binary will fail on load with an unknown architecture error (`'muse-glimmer'`). Install or update to a current build first:

```bash
# Official llama.app CLI + background router service (macOS / Linux)
curl -LsSf https://llama.app/install.sh | sh
llama --version
```

If you prefer Homebrew (`brew install llama.cpp && brew upgrade llama.cpp`) or a CMake source build (`cmake -B build -DGGML_METAL=ON` on macOS, or `-DGGML_CUDA=ON` on NVIDIA GPUs), those builds expose the lower-level `llama-server` and `llama-cli` binaries directly. Make sure your build includes both `muse-glimmer` architecture support and DFlash (`--spec-type draft-dflash`).

If you have not installed the Pi coding agent yet, install it with the pinned official installer:

```bash
curl -fsSL https://pi.dev/install.sh | sh
pi --version
```

## Downloading Muse-Glimmer-1.5-30B GGUF, mmproj, and DFlash Weights

With the `llama` CLI, pull the 4-bit GGUF directly into `~/.cache/huggingface/hub/` so router mode discovers both the language weights and the `mmproj` vision sidecar automatically:

```bash
# Official Meta GGUF (includes mmproj by default)
llama download -hf meta-models/Muse-Glimmer-1.5-30B-GGUF:Q4_K

# Or Unsloth dynamic quant (text-only: add --no-mmproj to save ~1.5GB RAM)
llama download -hf unsloth/Muse-Glimmer-1.5-30B-GGUF:UD-Q4_K_XL
```

If you plan to run `llama-server` directly with DFlash speculative decoding, download the three matching artifacts into a local `models/glimmer/` folder (using `hf download` or `huggingface-cli download`):

```bash
mkdir -p models/glimmer
hf download meta-models/Muse-Glimmer-1.5-30B-GGUF \
  Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  mmproj-Muse-Glimmer-1.5-30B-INT4.gguf \
  dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --local-dir models/glimmer
```

Always pair the main GGUF and the `dflash` drafter from the same release family. Mismatched tokenizers or chat templates cause speculative verification to reject draft blocks and erase the speedup.

## Serving Muse-Glimmer-1.5-30B with llama.cpp and DFlash

You have two ways to serve the model depending on whether you want Pi's multi-model router catalog or a dedicated single-model server with DFlash enabled.

### Option A: Router Mode for Pi (Recommended for Daily Switching)

Router mode lets you keep both `qwen4-35b-a3b` and `muse-glimmer-1.5-30b` configured in `~/.pi/agent/llama-models.ini` and switch between them with `/model` while `--models-max 1` guarantees only one 30B-class model occupies memory at a time:

```bash
llama service start \
  --host 127.0.0.1 \
  --port 9931 \
  --models-max 1 \
  --models-preset ~/.pi/agent/llama-models.ini
```

### Option B: Direct `llama-server` with DFlash Speculative Decoding

When you want maximum single-model throughput using the DFlash drafter and full vision support, launch `llama-server` directly on `127.0.0.1`:

```bash
llama-server \
  -m models/glimmer/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --mmproj models/glimmer/mmproj-Muse-Glimmer-1.5-30B-INT4.gguf \
  --spec-draft-model models/glimmer/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --spec-type draft-dflash \
  --alias muse-glimmer-1.5-30b \
  --jinja \
  -ngl 999 \
  --n-gpu-layers-draft 999 \
  -fa on \
  -np 1 \
  -c 65536 \
  -ctk q8_0 \
  -ctv q8_0 \
  --temp 1.0 \
  --top-p 0.95 \
  --top-k 64 \
  --host 127.0.0.1 \
  --port 9931
```

Notice the sampling defaults: unlike Qwen MoE models that often run at `temp = 0.6`, Meta recommends `temp = 1.0`, `top-p = 0.95`, and `top-k = 64` for Muse-Glimmer-1.5-30B. Keep `--host 127.0.0.1` so the inference endpoint is never exposed to the LAN without `--api-key`. Verify the server before touching Pi:

```bash
curl http://127.0.0.1:9931/health
curl http://127.0.0.1:9931/v1/models
```

## Configuring Muse-Glimmer-1.5-30B in the Pi Coding Agent

Add a `[muse-glimmer-1.5-30b]` section to `~/.pi/agent/llama-models.ini` so Pi sees a clean short model name, locks in Meta's sampling parameters, enables Jinja tool parsing, and quantizes the KV cache to 8-bit:

```ini
[*]
dedup-cache-models = true

[muse-glimmer-1.5-30b]
hf-repo = meta-models/Muse-Glimmer-1.5-30B-GGUF:Q4_K
ctx-size = 65536
parallel = 1
flash-attn = on
cache-type-k = q8_0
cache-type-v = q8_0
jinja = true
temp = 1.0
top-p = 0.95
top-k = 64
```

Restart the router with `llama service restart` so it loads the updated preset. Point Pi at the local endpoint (either interactively via `/login llama.cpp` → `http://127.0.0.1:9931`, or via `LLAMA_BASE_URL=http://127.0.0.1:9931`) and set the default model in `~/.pi/agent/settings.json`:

```json
{
  "defaultProvider": "llama.cpp",
  "defaultModel": "muse-glimmer-1.5-30b"
}
```

Load the model once via `/llama` so Pi queries `/props` and discovers its reasoning-effort levels (`high` and `xhigh` work best for multi-file coding and debugging) and image input support. Then verify generation and tool calling end to end:

```bash
# 1. Plain generation check
pi --print --no-session --model llama.cpp/muse-glimmer-1.5-30b \
  "Reply with exactly: Ready!"

# 2. Tool-calling check (verifies Jinja template + JSON arguments)
pi --print --no-session --model llama.cpp/muse-glimmer-1.5-30b --tools read \
  "Read ~/.pi/agent/settings.json using the read tool and report defaultModel."
```

Run `pi --list-models` to confirm that `muse-glimmer-1.5-30b` reports your configured context window, vision capability (when `mmproj` is loaded), and reasoning controls.

## Four Real-World Use Cases for Muse-Glimmer-1.5-30B and Pi

Once the local loop is verified, Muse-Glimmer-1.5-30B's combination of native vision, long context, and strong terminal tool use unlocks four concrete daily workflows where keeping everything on-device pays off immediately.

### 1. Multimodal UI and Layout Debugging

Because `mmproj` feeds images directly into the same context as your repository files, you can capture a broken mobile Safari screenshot or overlapping CSS grid and ask Pi to inspect both the rendered pixels and the stylesheet in one pass:

```bash
pi --model llama.cpp/muse-glimmer-1.5-30b \
  "Inspect screenshot-mobile-overflow.png alongside docs/assets/style.css. Identify why the table overflows the 66ch column on 390px viewports and patch the CSS rule."
```

The model reads the screenshot to spot the visual defect, uses Pi's `read` and `edit` tools to locate and fix the exact media query or wrapper class, and avoids uploading internal product UI mockups to third-party APIs.

### 2. Long-Context Codebase Audits and Cross-File Refactors

With 64k–128k local context (and 8-bit KV cache + prefix caching), you can keep an entire service's contracts, tests, and call sites resident in a single session instead of fragmenting the refactor across disconnected prompts:

```bash
pi --model llama.cpp/muse-glimmer-1.5-30b --thinking high \
  "Audit all callers of rebuild_docs_site across src/ and tests/. List every implicit coupling to cwd or relative paths, then propose a minimal patch and update the unit tests."
```

Because Pi resends the stable prefix on each turn, llama.cpp reuses the KV cache for the repository context and only computes prefill on the new tool output—keeping turn-to-turn latency low even on large files.

### 3. Private Terminal Incident Triage and Log Analysis

Production stack traces, `.env`-adjacent deployment manifests, and internal Kubernetes or CI logs often cannot leave your laptop. Pairing Pi's shell and file-read tools with Muse-Glimmer-1.5-30B gives you a local incident responder:

```bash
pi --model llama.cpp/muse-glimmer-1.5-30b --thinking high \
  "Read logs/ci-failure.log and pyproject.toml. Isolate the failing test, run pytest on just that test to reproduce locally, and explain the root cause before editing anything."
```

Separating diagnosis from editing ("explain the root cause before editing anything") keeps the agent disciplined and prevents speculative patches when debugging flaky builds or dependency conflicts.

### 4. Automated Pre-Commit Security and Diff Reviews

With DFlash speculative decoding enabled, a dense 30B model is fast enough to act as a local pre-commit reviewer on every feature branch:

```bash
pi --print --no-session --model llama.cpp/muse-glimmer-1.5-30b --tools bash,read \
  "Run git diff --staged and review it for hardcoded credentials, missing rel=noopener on target=_blank links, unescaped HTML, and missing unit tests. Output a concise pass/fail checklist."
```

Running this in `--print --no-session` mode makes it easy to wire into a local shell alias or pre-push check with zero per-token API cost.

## Troubleshooting Muse-Glimmer-1.5-30B in llama.cpp and Pi

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `unknown model architecture: 'muse-glimmer'` | Older `llama.cpp` build predates Glimmer support | Re-run the `llama.app` installer or rebuild `llama.cpp` from latest `main` |
| Slow decode (~4–6 tok/s) on 32GB Mac | Dense 30B running without DFlash or spilling to swap | Enable `--spec-type draft-dflash`, verify `memory_pressure` is green, or drop to `Q4_K` / `IQ4_XS` |
| Images ignored or rejected in Pi | `mmproj` not loaded or downloaded with `--no-mmproj` | Re-download without `--no-mmproj` (or pass `--mmproj` to `llama-server`) and check `pi --list-models` |
| Tool calls print raw JSON/XML instead of executing | Jinja chat-template parsing disabled | Set `jinja = true` in `llama-models.ini` (or `--jinja` on `llama-server`) and restart |
| Out-of-memory error when enabling `mmproj` + `dflash` + 64k ctx | Combined footprint exceeds Metal's ~22–24GB wired limit | Lower `ctx-size` to `32768`, keep `cache-type-k/v = q8_0`, or drop `mmproj` for text-only sessions |

If you run both `qwen4-35b-a3b` and `muse-glimmer-1.5-30b` on the same machine, treat them as complementary tools inside Pi's `/model` picker: use Qwen4-35B-A3B when you want the highest raw MoE decode speed for rapid iteration, and switch to Muse-Glimmer-1.5-30B when you need native vision input, deep terminal tool-calling reliability, or Apache 2.0-licensed long-context reasoning.
