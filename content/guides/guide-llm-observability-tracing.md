---
slug: guide-llm-observability-tracing
order: 11
kicker: OBSERVABILITY & TELEMETRY
track: Evals & Training
title: LLM Observability, Tracing & Production Telemetry: OpenTelemetry GenAI, Cost Attribution, and Eval Flywheels
subtitle: How to instrument multi-step LLM and agent workloads with vendor-neutral OpenTelemetry spans, accurate token economics, PII redaction, and closed-loop online evaluations.
reading_time: 7 min read
updated_at: "2026-12-02"
description: Engineering guide to LLM observability and tracing: OpenTelemetry GenAI semantic conventions, trace hierarchies, cache-aware cost attribution, PII scrubbing, and eval flywheels.
keywords: observability, tracing, opentelemetry, telemetry, latency, ttft, cost attribution, eval flywheel, monitoring
---

## Why Traditional APM Fails for LLM and Agent Workloads

Standard application performance monitoring (APM) tracks HTTP status codes, CPU utilization, and P95 request latency. For Generative AI systems, those signals miss the majority of production failures. An inference endpoint can return `HTTP 200 OK` in 1.2 seconds while hallucinating a policy citation, silently dropping a required tool call, suffering a 0% prompt-cache hit rate that triples monthly spend, or entering a five-turn retry loop inside an agent harness.

Effective LLM observability treats every user request as a **hierarchical execution graph** rather than a flat RPC call. At minimum, production telemetry must answer four operational questions within minutes of an alert:

1. **Where did latency go?** Separate retrieval latency, grammar compilation time, Time to First Token (TTFT), inter-token latency (ITL), and downstream tool execution time.
2. **Where did spend go?** Attribute prompt tokens, cached-read tokens, cache-write tokens, reasoning tokens, and output tokens to specific tenants, features, and prompt versions.
3. **Why did quality drift?** Correlate dips in user acceptance or groundedness against upstream model snapshots, retrieval index refreshes, or prompt template deployments.
4. **Can we reproduce the exact failure?** Capture enough structured metadata—without leaking sensitive user data—to turn production anomalies into regression test cases.

## Designing a Trace Hierarchy with OpenTelemetry GenAI

Vendor-proprietary tracing SDKs lock your telemetry schema into a single SaaS backend. Adopting **OpenTelemetry (OTel) GenAI semantic conventions** keeps instrumentation portable across Datadog, Grafana Tempo, Honeycomb, Langfuse, Arize Phoenix, or an internal ClickHouse cluster.

Model every agentic or RAG request as a four-level span tree:

- **Root Span (`workflow.run`)**: Represents the end-to-end user task. Carries `tenant_id`, `feature_name`, `prompt_bundle_version`, `session_id`, and final outcome status.
- **Phase Spans (`retrieval.search`, `rerank.score`, `guardrail.check`)**: Captures non-LLM pipeline stages with corpus version, candidate count, and top-k score distributions.
- **Generation Spans (`gen_ai.client.operation`)**: Wraps each model invocation with standardized attributes: `gen_ai.system`, `gen_ai.request.model`, `gen_ai.response.model` (the exact resolved snapshot), `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read_input_tokens`, `gen_ai.usage.cache_creation_input_tokens`, and `gen_ai.response.finish_reasons`.
- **Tool Spans (`tool.execute`)**: Records tool name, latency, exit status, and payload byte size—keeping full tool arguments scrubbed or stored out-of-band.

Always record both the **requested model alias** (such as `claude-sonnet-4`) and the **resolved provider snapshot ID** returned in the response headers or body. Silent upstream checkpoint swaps are a recurring cause of subtle formatting and latency regressions.

## Telemetry Architecture Comparison

| Signal Layer | Primary Storage | Retention Window | Sampling Strategy | Primary Use Case |
| --- | --- | --- | --- | --- |
| **Aggregated Metrics** | Prometheus / VictoriaMetrics | 90–365 days | 100% (no sampling) | SLO alerting on TTFT, error rates, cache hit rate, spend |
| **Structured Trace Spans** | OTel Collector -> ClickHouse / Tempo | 14–30 days | Tail-based (100% errors/slow, 5–10% baseline) | Latency waterfalls, retry-loop diagnosis, tool failure debugging |
| **Redacted Prompt/Output Payloads** | Object Storage (S3/GCS) with KMS | 7–30 days (policy-bound) | 1–5% stratified + 100% flagged/thumbs-down | Offline replay, judge calibration, dataset curation |
| **Online Eval Scores** | Warehouse (BigQuery / Snowflake) | 180+ days | Async 2–10% stratified sample | Quality trendlines, shadow-model A/B comparisons |

Decoupling **lightweight span metadata** from **heavy prompt/completion blobs** is essential. Writing 50KB system prompts into every span overwhelms trace collectors and inflates observability bills until they rival inference spend. Instead, hash immutable system prompts (`prompt_sha256`), store the template once in a versioned registry, and reference only the hash plus delta variables on hot spans.

## Instrumenting Cache-Aware Cost and Latency Metrics

Naive cost accounting multiplies `input_tokens * list_price` and misses two realities of modern serving: prompt caching discounts (often 75% to 90% off cached reads, with a write surcharge) and hidden reasoning tokens billed at output rates.

Emit structured span attributes and a single cost calculation in your inference gateway so dashboards stay consistent across providers:

```python
from opentelemetry import trace
import time

tracer = trace.get_tracer("genai.gateway")

def traced_llm_call(client, request: dict, tenant_id: str, feature: str) -> dict:
    start = time.perf_counter()
    first_token_ms = None

    with tracer.start_as_current_span("gen_ai.chat.completions") as span:
        span.set_attributes({
            "gen_ai.system": request["provider"],
            "gen_ai.request.model": request["model"],
            "app.tenant_id": tenant_id,
            "app.feature": feature,
            "app.prompt_template_sha": request["prompt_sha256"],
        })

        chunks = []
        usage = {}
        for event in client.stream_chat(request):
            if event.get("delta") and first_token_ms is None:
                first_token_ms = (time.perf_counter() - start) * 1000.0
                span.set_attribute("gen_ai.latency.ttft_ms", round(first_token_ms, 2))
            if event.get("delta"):
                chunks.append(event["delta"])
            if event.get("usage"):
                usage = event["usage"]

        total_ms = (time.perf_counter() - start) * 1000.0
        in_tok = usage.get("input_tokens", 0)
        cached_tok = usage.get("cache_read_input_tokens", 0)
        out_tok = usage.get("output_tokens", 0)
        cache_hit_ratio = (cached_tok / in_tok) if in_tok > 0 else 0.0

        span.set_attributes({
            "gen_ai.response.model": usage.get("resolved_model", request["model"]),
            "gen_ai.usage.input_tokens": in_tok,
            "gen_ai.usage.cache_read_input_tokens": cached_tok,
            "gen_ai.usage.output_tokens": out_tok,
            "gen_ai.cache.hit_ratio": round(cache_hit_ratio, 4),
            "gen_ai.latency.total_ms": round(total_ms, 2),
        })
        return {"text": "".join(chunks), "usage": usage}
```

Track **P50, P95, and P99** separately for TTFT, total latency, and cache hit ratio per feature. A sudden drop in `gen_ai.cache.hit_ratio` from 0.82 to 0.05 is often the earliest indicator that someone injected a dynamic timestamp or unsorted JSON key into a system prompt prefix.

## Privacy, PII Redaction, and Sampling Hygiene

Logging raw prompts and completions straight into third-party observability SaaS is a compliance liability. Customer emails, API keys, medical records, and proprietary source code routinely enter user prompts and tool outputs.

Enforce telemetry hygiene inside the **OpenTelemetry Collector or inference gateway** before spans leave your VPC:

- **Default-off payload logging**: Record structural metrics (token counts, latencies, finish reasons, tool names, schema validation pass/fail) for 100% of traffic, and enable content capture only on explicitly opted-in environments or after scrubbing.
- **Deterministic PII and secret scrubbing**: Run regex and NER redactors (such as Microsoft Presidio or fast Rust/Go gateway filters) for bearer tokens, AWS keys, emails, phone numbers, and SSNs before persisting payloads to object storage.
- **Tail-based sampling**: Drop 90% to 95% of healthy, low-latency baseline traces at the collector while retaining 100% of traces with HTTP errors, schema parse failures, guardrail triggers, retry counts above 1, or latency above P95.

## Closing the Loop: The Production Eval Flywheel

Observability only pays for itself when production traces feed directly back into offline evaluation harnesses. Build an automated weekly flywheel with three stages:

1. **Asynchronous online grading**: Sample 2% to 10% of production traces asynchronously (never on the user's critical path) and score them with deterministic checks (citation validity, JSON schema conformance, latency SLO) plus calibrated LLM-as-a-judge rubrics for groundedness and instruction adherence.
2. **Failure clustering and triage**: Group low-scoring traces, user thumbs-down signals, and high-retry agent runs by failure mode (stale retrieval chunk, ambiguous tool schema, context truncation, refusal over-triggering).
3. **Golden dataset promotion**: Redact and promote representative failure traces into your versioned CI regression suite. Before any prompt, retrieval, or model change ships, it must pass these real production failure cases without regressing existing scores.

Teams that maintain this trace-to-eval pipeline catch silent quality regressions in hours rather than discovering them weeks later through customer churn.

## Production Checklist

- [ ] Instrument all LLM, retrieval, guardrail, and tool calls using OpenTelemetry GenAI semantic conventions.
- [ ] Log both requested model alias and resolved provider snapshot ID on every generation span.
- [ ] Track TTFT, inter-token latency, cache hit ratio, and cache-adjusted USD cost per tenant and feature.
- [ ] Store immutable prompt templates by SHA-256 hash instead of duplicating multi-kilobyte system prompts on every span.
- [ ] Apply PII and credential redaction in the gateway or OTel collector before any payload leaves your VPC.
- [ ] Use tail-based sampling to retain 100% of errors, schema failures, and P95+ latency outliers while bounding storage costs.
- [ ] Run asynchronous online evaluators on a stratified sample and alert on rolling 24-hour quality drift.
- [ ] Promote redacted production failure traces into your CI golden dataset every sprint.
