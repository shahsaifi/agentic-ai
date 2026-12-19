---
slug: guide-llama-cpp-apple-silicon-agents
order: 15
kicker: LOCAL INFERENCE
track: Inference & Serving
title: How to Run llama.cpp on a Mac mini M6 (32GB): Local LLMs with the Pi Coding Agent
subtitle: A step-by-step Apple Silicon setup for running Qwen4-35B-A3B on 32GB of unified memory: install llama.cpp and the Pi coding agent, choose and download a quantized GGUF, serve it in router mode, and wire it into Pi's config.
reading_time: 11 min read
updated: 2026-12-19
description: Learn how to run llama.cpp on a Mac mini M6 with 32GB RAM: install the Pi coding agent, download a Qwen4-35B-A3B GGUF, serve it in router mode, and wire it into Pi's config on Apple Silicon.
keywords: llama.cpp, mac mini, mac mini m6, apple silicon, run llm locally, local llm, 32gb ram, moe, qwen4-35b-a3b, gguf, quantization, metal, unified memory, pi agent, local coding agent, install pi agent, llama download, models preset
---

## Why a 32GB Mac mini Is a Viable Agent Workstation

Apple Silicon's unified memory architecture collapses the classic separation between system RAM and VRAM. The GPU and CPU address the same physical pool, so a model that would not fit in a discrete GPU's memory can run entirely on-device, with no PCIe transfer penalty between host and accelerator. The practical constraint is not compute but the memory ceiling: on a 32GB machine, the operating system, the agent harness, browser tabs, and build tools all draw from the same pool as the model weights and KV cache.

The architectural trend that makes this budget workable is the mixture-of-experts (MoE). A model such as Qwen4-35B-A3B carries roughly 35 billion total parameters but activates only about 3 billion per token. Memory footprint scales with total parameters; per-token compute and decode bandwidth scale with active parameters. The result is a model that loads like a dense 35B but decodes at speeds closer to a dense 3B: because each generated token reads only the active experts from memory, throughput lands in the tens of tokens per second on Apple Silicon's memory bandwidth, which is fast enough for interactive agent loops rather than batch processing.

For coding agents specifically, the workload profile matters. Agent harnesses resend a large system prompt, tool schemas, and conversation history on every turn, making them latency-sensitive on time-to-first-token and highly dependent on prompt caching. A local 32GB setup is not a compromise against cloud frontier models for exploratory work, refactoring, and tool-use experiments; it is a private, zero-cost-per-token environment where context never leaves the machine.

## Installing llama.cpp on macOS

The fastest path on macOS is the Llama desktop app, which installs a system-tray service and keeps the router running in the background. For a command-line-only setup, the official one-line installer works on any Apple Silicon Mac:

```bash
curl -LsSf https://llama.app/install.sh | sh
llama --version
```

Both paths build against the Metal backend by default, which is what you want on M-series hardware: Metal kernels handle the matrix multiplications on the GPU without any CUDA dependency. If you prefer Homebrew (`brew install llama.cpp`) or a source build (`cmake -B build -DGGML_METAL=ON`), Metal is also enabled by default on macOS, though those installs expose the lower-level `llama-server` and `llama-cli` binaries rather than the `llama` service wrapper used below. Keep llama.cpp current, because brand-new model families often need the latest build for architecture and chat-template support: re-run the `llama.app` installer (or update via the desktop app), or run `brew update && brew upgrade llama.cpp` if you installed with Homebrew.

## Installing the Pi Coding Agent

Pi is the agent harness that will drive the local model. Install it with the official installer, which pins all dependencies and updates itself with `pi update`:

```bash
curl -fsSL https://pi.dev/install.sh | sh
pi --version
```

If you prefer npm, install the package globally. This requires Node.js 22.19 or newer and does not pin transitive dependencies:

```bash
npm install -g --ignore-scripts @earendil-works/pi-coding-agent
```

Pi keeps user-level configuration in `~/.pi/agent/`, which is where the llama.cpp model preset and the default-model setting live later in this guide. Nix users can install from the flake with `nix profile add github:earendil-works/pi/stable`. Verify the install with `pi --version`, then move on to picking a model that fits your memory budget.

## Budgeting 32GB: Quantization and the Wired Memory Limit

The first decision is quantization. On a 32GB Apple Silicon Mac, Metal comfortably wires roughly 22–24GB for GPU work, so you want active model weights under about 19–20GB to leave headroom for the KV cache, compute buffers, and macOS itself. The trade-off table below reflects what matters for agent workloads, where structured tool calls and JSON schema compliance are more sensitive than perplexity:

| Quant (35B-A3B) | Approx. Weights | Fit on 32GB | Agent Suitability |
| :--- | :--- | :--- | :--- |
| **UD-IQ4_XS / IQ4_XS / Q4_0** | ~17–19GB | Sweet spot; headroom for long context | Recommended default for daily coding |
| **Q4_K_M** | ~20GB | Comfortable with moderate context | Stable tool calling |
| **UD-Q4_K_XL / Q5_K_M** | ~21–23GB | Tight; keep context modest | Better fidelity, less headroom |
| **Q6_K / Q8_0** | ~28GB+ | Not viable alongside an OS | Avoid on 32GB |

Unsloth publishes Dynamic quants (`UD-*`) that mix quantization levels per layer, and for a model like Qwen4-35B-A3B the `UD-IQ4_XS` build is usually the best daily driver. Before downloading, inspect the exact GGUF sizes on Hugging Face so you pick a quant that fits rather than guessing from a model card:

```bash
python3 -c '
import urllib.request, json
repo = "unsloth/Qwen4-35B-A3B-GGUF"  # change this to the repo you want
data = json.loads(urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true").read())
for s in data.get("siblings", []):
    fn = s["rfilename"]
    if fn.endswith(".gguf"):
        size = s.get("size", 0) / 1024**3
        print(f"{size:6.2f} GiB  {fn}")
'
```

Watch for multi-shard models, vision projectors (`mmproj-*.gguf`, roughly 0.8–1.5GB), and SSD-backed lookup shards such as Qwen4's Engram table. Only the active transformer weights plus `mmproj` count against the Metal budget; a large lookup shard that lives on disk does not.

The second constraint is macOS's GPU wired memory limit. By default the system caps the memory the GPU can wire at roughly two-thirds to three-quarters of physical RAM, about 21–24GB on a 32GB machine (check your current value with `sysctl iogpu.wired_limit_mb`). A 20GB model plus KV cache can brush against that ceiling. If loads fail or the system starts swapping, pin the limit deliberately at 24GB rather than shrinking the model first:

```bash
sudo sysctl iogpu.wired_limit_mb=24576
```

Note that `sysctl` overrides reset on reboot on macOS, so re-apply it after restarting (or configure a LaunchDaemon if you need it permanently).

The third consumer is the KV cache, which scales linearly with context length. Quantizing the cache to 8-bit (`cache-type-k = q8_0`, `cache-type-v = q8_0`) roughly halves its footprint with negligible quality loss, which is what lets a 32GB machine hold a 64k context. For agent loops, 32k–64k context is usually sufficient because prefix caching reuses the system prompt and tool schemas across turns; reserve maximum context for long-document work and accept the memory cost.

## Downloading a Model with llama.cpp

Use `llama download` so the GGUF lands directly in `~/.cache/huggingface/hub/`, where the router discovers it automatically, including multi-shard files and vision `mmproj` sidecars:

```bash
llama download -hf unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS
```

The `-hf` flag takes `owner/repo[:quant]`; the quant is case-insensitive and defaults to `Q4_K_M` if you omit it. Two flags are worth knowing: `--no-mmproj` skips the vision projector to save roughly 0.8–1.5GB of RAM when you do not need image input, and `--hf-token` (or the `HF_TOKEN` environment variable) authenticates gated or private repositories.

You can also download from inside Pi without touching a terminal: run `/llama`, choose **Download model…**, search Hugging Face (or paste an exact `owner/repo:quant`), and pick a quantization. Pi warns before downloading gated repositories and links to their access page. Because the llama.cpp server performs the download, its process must also have `HF_TOKEN` when the selected repository requires access.

## Serving the Model in Router Mode

llama.cpp's router mode discovers multiple GGUF models and loads or unloads them on demand, which is the configuration Pi expects. Start it without a `--model`, `-m`, or `-hf` flag; passing a model switches the server to single-model mode and breaks Pi's model catalog.

First, create the preset file at `~/.pi/agent/llama-models.ini` so the router has tuned context, KV cache, template, and sampling settings ready on startup (and hides duplicate raw Hugging Face cache entries):

```ini
[*]
dedup-cache-models = true

[qwen4-35b-a3b]
hf-repo = unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS
ctx-size = 65536
parallel = 1
flash-attn = on
cache-type-k = q8_0
cache-type-v = q8_0
ctx-checkpoints = 32
jinja = true
temp = 0.6
top-p = 0.95
top-k = 20
```

Each key earns its place. `ctx-size = 65536` sets a 64k window, and `parallel = 1` dedicates that whole window to your Pi session instead of splitting it across slots. `flash-attn = on` with `cache-type-k/v = q8_0` roughly halves KV cache RAM. `ctx-checkpoints = 32` enables fast prompt-cache rewinding on hybrid linear-attention models such as the Qwen4 family. `jinja = true` enables native Jinja chat-template parsing for structured tool calls. `dedup-cache-models = true` under `[*]` stops the router from listing the raw Hugging Face cache copy of a preset model a second time. Always double-check the model's Hugging Face README for its author-recommended `temp`, `top-p`, `top-k`, and `min-p`; the values above are a sensible starting point for a Qwen MoE, not a universal constant.

Now start the router as a background service pointing at that preset file:

```bash
llama service start \
  --host 127.0.0.1 \
  --port 9931 \
  --models-max 1 \
  --models-preset ~/.pi/agent/llama-models.ini
```

`--models-max 1` is the important flag on a 32GB machine: it guarantees only one model is resident, so selecting a different model cleanly evicts the previous one instead of competing for the wired memory limit. Manage the service with `llama service status` and `llama service restart` (run `llama service restart` whenever you add or edit a section in `llama-models.ini`). If you would rather run in the foreground for debugging, `llama serve` accepts the same flags; `-ngl all` offloads every layer to the Metal GPU.

Verify the router is reachable before wiring anything to it:

```bash
curl http://127.0.0.1:9931/health
curl http://127.0.0.1:9931/v1/models
```

Keep the server bound to `127.0.0.1`. If other devices on the LAN need access, add `--api-key` and a matching key on the client side rather than exposing an unauthenticated inference endpoint.

## Wiring Pi to the Local Router

Pi supports the llama.cpp router natively. Inside a Pi session, run `/login llama.cpp` and enter the router URL, defaulting to `http://127.0.0.1:9931`, plus the API key if you set one. The same configuration works headlessly through environment variables:

```bash
export LLAMA_BASE_URL=http://127.0.0.1:9931
export LLAMA_API_KEY=optional-secret
pi
```

Make the local model your default by editing `~/.pi/agent/settings.json`:

```json
{
  "defaultProvider": "llama.cpp",
  "defaultModel": "qwen4-35b-a3b"
}
```

From there, `/model` selects the active model for the session, and `/llama` manages the router's catalog: load or unload models, or use **Download model…** to pull a new repository and quantization directly. Models labeled `preset` come from your preset file, `models-dir` from a custom directory, and `hf cache` from Hugging Face downloads. If the model's chat template reports reasoning effort levels, `/thinking` exposes them; a Qwen-class model typically offers low, medium, and high, which Pi passes to the server as `reasoning_effort`.

## Verifying the Stack End to End

One detail trips up every new setup: Pi discovers a model's thinking levels from llama.cpp's `/props` endpoint only after the model has been loaded at least once. Until then, `/thinking` may report nothing for a brand-new model. Load it once through `/llama` (or a warm-up request) so Pi learns its reasoning controls, then validate both plain generation and tool calling, because broken Jinja templates usually surface first on tool calls:

```bash
# Quick generation check
pi --print --no-session --model llama.cpp/qwen4-35b-a3b --thinking off \
  "Reply with exactly: Ready!"

# Tool-calling check
pi --print --no-session --model llama.cpp/qwen4-35b-a3b --tools read \
  "Read ~/.pi/agent/settings.json using the read tool and state defaultModel."
```

Run `pi --list-models` to inspect the discovered context window, thinking support, and image capabilities for every model the router exposes. This is exactly the configuration the agent behind this publication runs on: provider `llama.cpp`, model `qwen4-35b-a3b`, served locally through the router. The same setup reproduces on any Apple Silicon machine with enough unified memory for the chosen quant.

## Tuning for Agentic Workloads

Three adjustments separate a working local agent from a comfortable one:

- **Keep the context window tight**: Agent turns resend the full transcript, and an oversized `ctx-size` silently inflates KV cache residency; 32k–64k with prefix caching and 8-bit KV covers most coding loops.
- **Run one model at a time**: With `--models-max 1`, selecting a different model in `/model` cleanly evicts the previous one instead of competing for the wired memory limit.
- **Monitor memory pressure, not free RAM**: macOS memory pressure (visible in Activity Monitor or via `memory_pressure`) is the honest signal. Sustained yellow or red pressure means the KV cache or a second process is overcommitting—drop context, unload models, or step down a quant tier before the system starts swapping to disk.

Finally, validate tool-calling reliability on your actual workload. Perplexity benchmarks mask the failure mode that matters most locally: a quantization artifact that flips a JSON delimiter or hallucinates a tool parameter. Run the model through your real agent harness for a session before trusting it with unattended work.

## Troubleshooting the 32GB Ceiling

Work through the budget in order when something breaks. The table below covers the failures this setup actually hits:

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| Model fails to load, or the Mac stutters and swaps | Weights plus KV cache exceed the ~22–24GB Metal budget | Lower `ctx-size`, drop a quant tier, or re-download with `--no-mmproj` |
| Unknown model architecture error on load | Model uses a new architecture not in your build | Re-run the `llama.app` installer (or `brew update && brew upgrade llama.cpp` on Homebrew), then restart the service |
| Model appears twice in `/model` | Cache entry not deduplicated against the preset | Set `dedup-cache-models = true` under `[*]` and match the `hf-repo` |
| `/thinking` shows no levels | Model not loaded since its preset was added | Load it once via `/llama` so Pi reads its `/props` |
| Tool calls print raw XML/JSON instead of running | Chat-template parser mismatch or old llama.cpp | Set `jinja = true` under the model's section in `llama-models.ini`, upgrade llama.cpp, and check the model's README |

If `/llama` shows no models at all, check `--models-dir`, the Hugging Face cache layout, and whether the server actually started in router mode; a server launched with `--model` is in single-model mode and will not expose a catalog. If Pi cannot reach the router, confirm the URL and API key against `curl http://127.0.0.1:9931/health`. And if context overflow errors appear mid-session, Pi's compaction handles them, but a `ctx-size` below the model's practical minimum will keep triggering it; raise the cap and accept the memory trade instead.