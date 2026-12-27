from __future__ import annotations

from datetime import datetime
from pathlib import Path

from genai_agent.agent import (
    build_fallback_markdown,
    build_synthesis_prompt,
    exclude_previously_published_items,
)
from genai_agent.collectors import deduplicate_items
from genai_agent.models import NewsItem, SourceCategory
from genai_agent.notifiers import chunk_text, render_email_html, save_markdown_digest


def test_deduplicate_items():
    items = [
        NewsItem(
            title="Attention Is All You Need",
            url="https://arxiv.org/abs/1706.03762",
            source="arXiv",
            category=SourceCategory.RESEARCH_PAPER,
        ),
        NewsItem(
            title="Attention is all you need!",
            url="https://arxiv.org/abs/1706.03762/",
            source="Hugging Face",
            category=SourceCategory.RESEARCH_PAPER,
        ),
        NewsItem(
            title="Scaling Test-Time Compute",
            url="https://huggingface.co/papers/2408.03314",
            source="Hugging Face",
            category=SourceCategory.RESEARCH_PAPER,
        ),
    ]
    deduped = deduplicate_items(items)
    assert len(deduped) == 2
    assert deduped[0].title == "Attention Is All You Need"
    assert deduped[1].title == "Scaling Test-Time Compute"


def test_build_synthesis_prompt_and_fallback():
    items = [
        NewsItem(
            title="DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via RL",
            url="https://arxiv.org/abs/2501.12948",
            source="arXiv",
            category=SourceCategory.RESEARCH_PAPER,
            summary="Demonstrates pure reinforcement learning for reasoning models.",
            score=420,
        )
    ]
    prompt = build_synthesis_prompt(items, ["Reasoning Models", "RLHF"], "2026-11-06")
    assert "DeepSeek-R1" in prompt
    assert "Reasoning Models" in prompt
    assert "Technical Deep-Dive" in prompt

    hn_item = NewsItem(
        title="Show HN: Local LLM Runtime in Pure C",
        url="https://example.com/local-llm",
        source="Hacker News",
        category=SourceCategory.COMMUNITY_NEWS,
        summary="Hacker News discussion (850 points, 310 comments). Discussion: https://news.ycombinator.com/item?id=999999",
        score=850,
    )
    fallback = build_fallback_markdown(
        items=[items[0], hn_item],
        focus_topics=["Reasoning Models"],
        date_str="2026-11-06",
        breakdown={"arXiv": 1, "Hacker News": 1},
    )
    assert "DeepSeek-R1" in fallback
    assert "https://arxiv.org/abs/2501.12948" in fallback
    assert "Discussion: https://news.ycombinator.com" not in fallback
    assert "[850 pts on HN](https://news.ycombinator.com/item?id=999999)" in fallback


def test_telegram_chunk_text():
    text = "Paragraph 1\n\n" * 400
    chunks = chunk_text(text, max_chars=1000)
    assert len(chunks) > 1
    assert all(len(c) <= 1000 for c in chunks)


def test_save_markdown_and_render_html(tmp_path: Path):
    md = "# Daily Digest\n\n- **Paper 1**: Great breakthrough."
    ts = datetime(2026, 11, 6, 17, 30)
    saved = save_markdown_digest(md, tmp_path, timestamp=ts)
    assert saved.exists()
    assert (tmp_path / "latest.md").exists()
    assert saved.read_text(encoding="utf-8") == md

    html = render_email_html(md, title="Daily Digest")
    assert "<h1>Daily Digest</h1>" in html
    assert "<strong>Paper 1</strong>" in html


def test_exclude_previously_published_items(tmp_path: Path):
    prev_lines = [
        "# Digest 2026-11-08",
        "### 1. [Old Repeated Story](https://example.com/old-story)",
    ]
    for i in range(4):
        prev_lines.append(f"- **[Old X Thread {i}](https://x.com/researcher/status/{100 + i})** — *X.com*")
    for i in range(3):
        prev_lines.append(f"- **[Old Podcast {i}](https://example.com/pod-{i})** — *Podcast*")
    for i in range(8):
        prev_lines.append(f"- **[Old Tech Talk {i}](https://www.youtube.com/watch?v=talk00{i})** — **Channel**")
    (tmp_path / "2026-11-08_genai_digest.md").write_text("\n".join(prev_lines), encoding="utf-8")

    candidates = (
        [
            NewsItem(
                title="Old Repeated Story",
                url="https://example.com/old-story",
                source="HN",
                category=SourceCategory.COMMUNITY_NEWS,
            )
        ]
        + [
            NewsItem(
                title=f"Fresh Story {i}",
                url=f"https://example.com/fresh-{i}",
                source="arXiv",
                category=SourceCategory.RESEARCH_PAPER,
            )
            for i in range(10)
        ]
        + [
            NewsItem(
                title=f"Old X Thread {i}",
                url=f"https://x.com/researcher/status/{100 + i}",
                source="X",
                category=SourceCategory.SOCIAL_X,
            )
            for i in range(4)
        ]
        + [
            NewsItem(
                title=f"Old Podcast {i}",
                url=f"https://example.com/pod-{i}",
                source="Latent Space",
                category=SourceCategory.PODCAST,
            )
            for i in range(3)
        ]
        + [
            NewsItem(
                title=f"Old Tech Talk {i}",
                url=f"https://www.youtube.com/watch?v=talk00{i}",
                source="Google Cloud Tech",
                category=SourceCategory.TECH_TALK,
            )
            for i in range(8)
        ]
    )

    filtered = exclude_previously_published_items(
        items=candidates,
        output_dir=tmp_path,
        current_date_str="2026-11-09",
    )
    assert all(i.url != "https://example.com/old-story" for i in filtered)
    assert sum(1 for i in filtered if i.category == SourceCategory.SOCIAL_X) == 4
    assert sum(1 for i in filtered if i.category == SourceCategory.PODCAST) == 3
    assert sum(1 for i in filtered if i.category == SourceCategory.TECH_TALK) == 8



def test_reddit_waf_safe_links_and_rss_sanitization():
    from genai_agent.notifiers import markdown_store as ms
    from genai_agent.notifiers.markdown_store import _build_reddit_search_url

    # Synthetic Reddit generators/curated fakes must no longer exist
    for removed_symbol in (
        "_extract_reddit_rss_excerpt",
        "_find_reddit_discussion",
        "CURATED_REDDIT_DISCUSSIONS",
    ):
        assert not hasattr(ms, removed_symbol), f"Synthetic Reddit symbol {removed_symbol} should be removed"

    search_url = _build_reddit_search_url("Random Is Almost Enough: Benchmark Compression via BestRand")
    assert search_url.startswith("https://www.google.com/search?q=site:reddit.com+")
    assert "/comments/1gn" not in search_url
    assert "reddit.com/r/" not in search_url

    fallback_url = _build_reddit_search_url("The and for with from")
    assert fallback_url.startswith("https://www.google.com/search?q=site:reddit.com+")



def test_tech_talks_collector_and_boilerplate_sanitization(monkeypatch):
    from genai_agent.collectors import tech_talks
    from genai_agent.collectors.tech_talks import (
        FEATURED_TECH_TALK_CHANNELS,
        _is_valid_youtube_url,
        _matches_focus_topics,
        _strip_youtube_boilerplate,
        fetch_ai_tech_talks,
    )

    assert not _matches_focus_topics("No AI, 52 min. Build all Linux Files utils in C by Hand", [])
    assert _matches_focus_topics("Deep Dive into LLM Reasoning and RLHF", [])


    expected_channels = {
        "Google Cloud Tech": "UCJS9pqu9BzkAMNTmzNMNhvg",
        "IBM Technology": "UCKWaEZ-_VweaEx1j62do_vQ",
        "The Pragmatic Engineer": "UCPbwhExawYrn9xxI21TFfyw",
        "IBM Developer": "UCUm6InQvGI9-6vo1teGWINA",
        "Stanford Online (CS25)": "UCBa5G_ESCn8Yd4vw5U-gIcg",
        "LangChain": "UCC-lyoTfSrcJzA1ab3APAgw",
    }
    channel_map = {ch["name"]: ch["channel_id"] for ch in FEATURED_TECH_TALK_CHANNELS}
    for ch_name, ch_id in expected_channels.items():
        assert channel_map.get(ch_name) == ch_id

    assert _is_valid_youtube_url("https://www.youtube.com/watch?v=7xTGNNLPyMI")
    assert _is_valid_youtube_url("https://youtu.be/7xTGNNLPyMI")
    assert not _is_valid_youtube_url("https://example.com/watch?v=123")
    assert not _is_valid_youtube_url("javascript:alert(1)")

    raw_desc = (
        "00:00 Intro\n"
        "04:15 Transformer KV Cache Architecture\n"
        "<p>We present a deep dive into speculative decoding and multi-head latent attention for low-latency LLM inference.</p>\n"
        "Subscribe to our channel and join our Discord: https://discord.gg/test\n"
        "Sponsored by ExampleCorp — use code AI2026!\n"
        "#AI #LLMs #DeepLearning"
    )
    cleaned = _strip_youtube_boilerplate(raw_desc)
    assert "speculative decoding" in cleaned
    assert "00:00" not in cleaned
    assert "Subscribe to" not in cleaned
    assert "Sponsored by" not in cleaned
    assert "https://discord.gg" not in cleaned
    assert "#AI" not in cleaned
    assert "<p>" not in cleaned

    monkeypatch.setattr(tech_talks, "fetch_youtube_channel_feeds", lambda **kwargs: [])
    monkeypatch.setattr(tech_talks, "fetch_hn_youtube_tech_talks", lambda **kwargs: [])
    talks = fetch_ai_tech_talks(focus_topics=["LLMs", "AI Agents"], limit=8)
    assert len(talks) == 8
    sources = {item.source for item in talks}
    for ch_name in expected_channels:
        assert ch_name in sources
    for item in talks:
        assert isinstance(item, NewsItem)
        assert item.category == SourceCategory.TECH_TALK
        assert "youtube.com/watch" in item.url or "youtu.be/" in item.url
        assert len(item.summary) > 30



def test_tech_talks_prompt_fallback_and_html_rendering(tmp_path: Path):
    talk_item = NewsItem(
        title="Building Effective AI Agents: Architecture Patterns & Production Evals",
        url="https://www.youtube.com/watch?v=d5EltXhbcfA",
        source="Anthropic",
        category=SourceCategory.TECH_TALK,
        summary="Engineering breakdown of composable agent workflows versus autonomous multi-step loops.",
        published_at="2026-11-04",
        score=620,
    )
    paper_item = NewsItem(
        title="DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via RL",
        url="https://arxiv.org/abs/2501.12948",
        source="arXiv",
        category=SourceCategory.RESEARCH_PAPER,
        summary="Demonstrates pure reinforcement learning for reasoning models.",
        published_at="2026-11-06",
        score=420,
    )

    prompt = build_synthesis_prompt([paper_item, talk_item], ["AI Agents"], "2026-11-09")
    assert "## Tech Talks & Keynotes" in prompt
    assert "Building Effective AI Agents" in prompt

    fallback_md = build_fallback_markdown(
        items=[paper_item, talk_item],
        focus_topics=["AI Agents"],
        date_str="2026-11-09",
        breakdown={"arXiv": 1, "YouTube Tech Talks": 1},
    )
    assert "## Tech Talks & Keynotes" in fallback_md
    assert "- **[Building Effective AI Agents: Architecture Patterns & Production Evals](https://www.youtube.com/watch?v=d5EltXhbcfA)** — **Anthropic** · *2026-11-04*" in fallback_md
    assert "  - Engineering breakdown of composable agent workflows versus autonomous multi-step loops." in fallback_md
    for emoji in ("🚀", "🔥", "🎥", "📺", "▶️", "🎬"):
        assert emoji not in fallback_md

    digests_dir = tmp_path / "digests"
    docs_dir = tmp_path / "docs"
    ts = datetime(2026, 11, 9, 12, 0)
    save_markdown_digest(fallback_md, digests_dir, timestamp=ts, docs_dir=docs_dir)

    # Editorial-first homepage (index.html) + external stylesheet
    css_file = docs_dir / "assets" / "style.css"
    assert css_file.exists()
    css_text = css_file.read_text(encoding="utf-8")
    assert "max-width: 66ch;" in css_text
    assert "font-size: 16px;" in css_text

    index_html = docs_dir / "index.html"
    assert index_html.exists()
    idx_content = index_html.read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="assets/style.css?v=' in idx_content
    assert "<style>" not in idx_content
    assert '<a href="tech-talks.html"' in idx_content
    assert "Tech Talks Index" in idx_content
    assert '<a href="#tech-talks">Tech Talks</a>' not in idx_content
    assert "viewport-fit=cover" in idx_content
    assert 'href="2026-11-09.html"' in idx_content

    # Daily issue page carries full daily sections (Top 10, X threads, Podcasts, Tech Talks)
    daily_html = docs_dir / "2026-11-09.html"
    assert daily_html.exists()
    content = daily_html.read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="assets/style.css?v=' in content
    assert "<style>" not in content
    assert '<meta name="robots" content="noindex, follow">' in content
    assert 'id="tech-talks"' in content
    assert "IV. Tech Talks &amp; Keynotes" in content
    assert '<a href="tech-talks.html"' in content
    assert "Tech Talks Index" in content
    assert '<a href="#tech-talks">Tech Talks</a>' not in content
    assert "Watch on YouTube ↗" in content
    assert "Read Thread on X ↗" in content
    assert "briefing-reddit" not in content
    assert "reddit-comment" not in content
    assert "/comments/1gn" not in content
    assert "Find on Reddit" in content
    assert "https://www.google.com/search?q=site:reddit.com+" in content
    assert 'class="editorial-callout"' in content
    assert "No entries recorded for this issue." not in content.split("II. Researcher Threads on X", 1)[1].split("III. Audio", 1)[0]
    assert 'target="_blank" rel="noopener noreferrer"' in content
    assert "viewport-fit=cover" in content



    tech_talks_html = docs_dir / "tech-talks.html"
    assert tech_talks_html.exists()
    tt_content = tech_talks_html.read_text(encoding="utf-8")
    assert '<a href="tech-talks.html" class="active">Tech Talks Index</a>' in tt_content
    assert "YOUTUBE CHANNEL ↗" in tt_content
    assert "Watch on YouTube ↗" in tt_content


def test_tech_talks_hub_all_13_channels():
    from genai_agent.collectors.tech_talks import (
        _is_valid_youtube_url,
        fetch_detailed_tech_talks_hub,
    )

    expected_all_13 = [
        "Google Cloud Tech",
        "IBM Technology",
        "The Pragmatic Engineer",
        "IBM Developer",
        "Stanford Online (CS25)",
        "LangChain",
        "Andrej Karpathy",
        "Anthropic",
        "OpenAI",
        "Google DeepMind",
        "AI Engineer",
        "Latent Space",
        "Weights & Biases",
    ]
    hub_data = fetch_detailed_tech_talks_hub(videos_per_channel=3, fetch_live=False)
    assert len(hub_data) == 13
    assert [ch["name"] for ch in hub_data] == expected_all_13
    for ch in hub_data:
        assert ch.get("host")
        assert ch.get("channel_url", "").startswith("https://www.youtube.com/")
        videos = ch.get("videos", [])
        assert len(videos) >= 1
        for vid in videos:
            assert _is_valid_youtube_url(vid["url"])
            assert len(vid.get("summary", "")) > 25


def test_published_docs_html_integrity():
    import re

    repo_docs = Path(__file__).resolve().parent.parent / "docs"
    if not repo_docs.exists():
        return

    css_path = repo_docs / "assets" / "style.css"
    assert css_path.exists(), "docs/assets/style.css missing"
    css_text = css_path.read_text(encoding="utf-8")
    assert "max-width: 66ch;" in css_text
    assert "font-size: 16px;" in css_text

    required_channels = (
        "Google Cloud Tech",
        "IBM Technology",
        "The Pragmatic Engineer",
        "IBM Developer",
        "Stanford Online (CS25)",
        "LangChain",
    )
    # Editorial-first homepage checks
    index_text = (repo_docs / "index.html").read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="assets/style.css?v=' in index_text
    assert "<style>" not in index_text
    assert "viewport-fit=cover" in index_text
    assert 'href="guides.html"' in index_text
    assert 'href="weekly.html"' in index_text
    assert 'href="tech-talks.html"' in index_text
    assert "briefing-reddit" not in index_text
    assert "reddit-comment" not in index_text
    assert "/comments/1gn" not in index_text
    index_body = index_text.split("<body", 1)[1]
    ext_links = [u for u in re.findall(r'href="(https?://[^"]+)"', index_body) if not u.startswith("https://jabi.io")]
    assert len(ext_links) < 35, f"index.html has too many external links: {len(ext_links)}"

    # Daily issue pages carry full daily sections and noindex, follow
    for page in ("2026-11-14.html", "2026-11-13.html"):
        html_path = repo_docs / page
        assert html_path.exists()
        text = html_path.read_text(encoding="utf-8")
        assert '<link rel="stylesheet" href="assets/style.css?v=' in text
        assert "<style>" not in text
        assert '<meta name="robots" content="noindex, follow">' in text
        assert 'id="tech-talks"' in text
        assert "IV. Tech Talks &amp; Keynotes" in text
        assert '<a href="tech-talks.html"' in text
        assert "Tech Talks Index" in text
        assert '<a href="#tech-talks">Tech Talks</a>' not in text
        assert "Watch on YouTube ↗" in text
        assert "Read Thread on X ↗" in text
        assert "viewport-fit=cover" in text
        assert "briefing-reddit" not in text
        assert "reddit-comment" not in text
        assert "/comments/1gn" not in text
        assert "Find on Reddit" in text
        assert 'class="editorial-callout"' in text
        tech_talks_section = text.split('id="tech-talks"', 1)[1].split("</section>", 1)[0]
        for channel in required_channels:
            assert channel in tech_talks_section

    latest_daily_text = (repo_docs / "2026-11-14.html").read_text(encoding="utf-8")
    assert "Read Thread on X ↗" in latest_daily_text
    assert "No entries recorded for this issue." not in latest_daily_text
    assert "briefing-reddit" not in latest_daily_text
    assert "reddit-comment" not in latest_daily_text
    assert "Find on Reddit" in latest_daily_text

    for nav_page in ("tech-talks.html", "index.html", "podcasts.html", "2026-11-14.html"):
        nav_path = repo_docs / nav_page
        assert nav_path.exists()
        nav_text = nav_path.read_text(encoding="utf-8")
        assert '<link rel="stylesheet" href="assets/style.css?v=' in nav_text
        assert "<style>" not in nav_text
        assert '<a href="tech-talks.html"' in nav_text
        assert "Tech Talks Index" in nav_text
        assert '<a href="#tech-talks">Tech Talks</a>' not in nav_text
        assert '<a href="#subscribe">Subscribe</a>' in nav_text
        assert 'id="subscribe"' in nav_text
        assert 'class="subscribe-box"' in nav_text
        if nav_page in ("tech-talks.html", "podcasts.html", "2026-11-14.html"):
            assert '<meta name="robots" content="noindex, follow">' in nav_text

    tt_text = (repo_docs / "tech-talks.html").read_text(encoding="utf-8")
    for idx in range(1, 14):
        assert f'id="channel-{idx}"' in tt_text
        assert f">{idx:02d}. " in tt_text
    assert "YOUTUBE CHANNEL ↗" in tt_text
    assert "Watch on YouTube ↗" in tt_text
    assert 'target="_blank" rel="noopener noreferrer"' in tt_text

    cname_path = repo_docs / "CNAME"
    assert cname_path.exists()
    assert cname_path.read_text(encoding="utf-8").strip() == "jabi.io"

    feed_path = repo_docs / "feed.xml"
    assert feed_path.exists()
    feed_xml = feed_path.read_text(encoding="utf-8")
    assert '<rss version="2.0"' in feed_xml
    assert "<link>https://jabi.io/</link>" in feed_xml
    assert "<item>" in feed_xml

    ads_path = repo_docs / "ads.txt"
    assert ads_path.exists()

    privacy_path = repo_docs / "privacy.html"
    assert privacy_path.exists()
    privacy_text = privacy_path.read_text(encoding="utf-8")
    assert "Google AdSense" in privacy_text
    assert "adssettings.google.com" in privacy_text


def test_subscribe_rss_and_adsense_readiness(tmp_path: Path, monkeypatch):
    import xml.etree.ElementTree as ET

    monkeypatch.setenv("GOOGLE_ADSENSE_CLIENT_ID", "ca-pub-1234567890123456")
    monkeypatch.delenv("GOOGLE_ADSENSE_SLOT_ID", raising=False)

    md = (
        "# Generative AI Technical Briefing — 2026-11-14\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Test Frontier Paper](https://arxiv.org/abs/2611.00001)\n"
        "**Research** (arXiv) · 120 pts · *2026-11-14*\n"
        "- Rigorous architectural evaluation of test-time compute scaling.\n"
    )
    digests_dir = tmp_path / "digests"
    docs_dir = tmp_path / "docs"
    save_markdown_digest(md, digests_dir, timestamp=datetime(2026, 11, 14, 9, 0), docs_dir=docs_dir)

    assert (docs_dir / "CNAME").read_text(encoding="utf-8").strip() == "jabi.io"

    ads_txt = (docs_dir / "ads.txt").read_text(encoding="utf-8").strip()
    assert ads_txt == "google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0"

    feed_xml = (docs_dir / "feed.xml").read_text(encoding="utf-8")
    root = ET.fromstring(feed_xml)
    assert root.tag == "rss"
    assert "https://jabi.io" in feed_xml

    privacy_html = (docs_dir / "privacy.html").read_text(encoding="utf-8")
    assert "Google AdSense" in privacy_html
    assert "adssettings.google.com" in privacy_html

    def _is_adsense_allowed(name: str) -> bool:
        return (
            name in ("index.html", "guides.html", "weekly.html")
            or name.startswith("guide-")
            or name.startswith("weekly-")
        )

    trust_pages = ("about.html", "faq.html", "contact.html", "terms.html", "privacy.html")
    all_generated_pages = sorted(p.name for p in docs_dir.glob("*.html"))
    assert "index.html" in all_generated_pages
    assert "2026-11-14.html" in all_generated_pages
    assert "about.html" in all_generated_pages
    assert "guides.html" in all_generated_pages
    assert (docs_dir / "assets" / "style.css").exists()

    # State (a): GOOGLE_ADSENSE_CLIENT_ID set, GOOGLE_ADSENSE_SLOT_ID unset/empty
    for page_name in all_generated_pages:
        page_html = (docs_dir / page_name).read_text(encoding="utf-8")
        assert "<style>" not in page_html, f"{page_name} must not contain inline <style>"
        head_html = page_html.split("</head>", 1)[0]
        css_pos = head_html.find('<link rel="stylesheet" href="assets/style.css?v=')
        assert css_pos != -1, f"{page_name} missing external stylesheet link in <head>"

        # Every page has SEO meta/canonical BEFORE stylesheet link
        for marker in ('<meta name="description"', '<link rel="canonical"'):
            pos = head_html.find(marker)
            assert pos != -1, f"{page_name} missing {marker} in <head>"
            assert pos < css_pos, f"{page_name}: {marker} must appear before stylesheet link"

        if not _is_adsense_allowed(page_name):
            assert "google-adsense-account" not in page_html, f"{page_name} must not include google-adsense-account"
            assert "adsbygoogle.js" not in page_html, f"{page_name} must not include adsbygoogle.js"
        else:
            for marker in (
                '<meta name="google-adsense-account" content="ca-pub-1234567890123456">',
                "adsbygoogle.js?client=ca-pub-1234567890123456",
            ):
                pos = head_html.find(marker)
                assert pos != -1, f"{page_name} missing {marker} in <head>"
                assert pos < css_pos, f"{page_name}: {marker} must appear before stylesheet link"

    for page_name in ("index.html", "2026-11-14.html", "tech-talks.html", "privacy.html"):
        page_html = (docs_dir / page_name).read_text(encoding="utf-8")
        assert 'id="subscribe"' in page_html
        assert '<a href="#subscribe">Subscribe</a>' in page_html
        assert "sibforms.com/serve/" in page_html
        assert 'name="EMAIL"' in page_html
        assert "beehiiv" not in page_html.lower()

    for page_name in ("index.html", "2026-11-14.html", "guide-agent-harness-engineering.html"):
        page_html = (docs_dir / page_name).read_text(encoding="utf-8")
        body = page_html.split("<body", 1)[1]
        assert '<ins class="adsbygoogle"' not in page_html
        assert "editorial-ad-slot" not in body

    # State (b): GOOGLE_ADSENSE_CLIENT_ID set + valid GOOGLE_ADSENSE_SLOT_ID
    monkeypatch.setenv("GOOGLE_ADSENSE_SLOT_ID", "1234567890")
    save_markdown_digest(md, digests_dir, timestamp=datetime(2026, 11, 14, 9, 0), docs_dir=docs_dir)

    for page_name in ("index.html", "guide-agent-harness-engineering.html"):
        page_html = (docs_dir / page_name).read_text(encoding="utf-8")
        body = page_html.split("<body", 1)[1]
        assert '<ins class="adsbygoogle"' in body
        assert 'data-ad-slot="1234567890"' in body
        assert "editorial-ad-slot" in body

    for page_name in trust_pages + ("2026-11-14.html", "tech-talks.html"):
        page_html = (docs_dir / page_name).read_text(encoding="utf-8")
        body = page_html.split("<body", 1)[1]
        assert '<ins class="adsbygoogle"' not in page_html
        assert "editorial-ad-slot" not in body

    # State (c): Invalid GOOGLE_ADSENSE_SLOT_ID values do NOT render <ins class="adsbygoogle"
    for invalid_slot in ("abc", "123", "12345", "123456789012345678901", "123456abc"):
        monkeypatch.setenv("GOOGLE_ADSENSE_SLOT_ID", invalid_slot)
        save_markdown_digest(md, digests_dir, timestamp=datetime(2026, 11, 14, 9, 0), docs_dir=docs_dir)
        for page_name in ("index.html", "guide-agent-harness-engineering.html"):
            page_html = (docs_dir / page_name).read_text(encoding="utf-8")
            body = page_html.split("<body", 1)[1]
            assert '<ins class="adsbygoogle"' not in page_html, f"invalid slot {invalid_slot!r} rendered <ins>"
            assert "editorial-ad-slot" not in body, f"invalid slot {invalid_slot!r} rendered ad wrapper"


def test_adsense_prerequisites_crawlability_and_trust_pages(tmp_path: Path, monkeypatch):
    import re
    import xml.etree.ElementTree as ET

    monkeypatch.setenv("GOOGLE_ADSENSE_CLIENT_ID", "ca-pub-1234567890123456")
    monkeypatch.setenv("GOOGLE_ADSENSE_SLOT_ID", "1234567890")
    monkeypatch.setenv("CONTACT_EMAIL", "")

    md = (
        "# Generative AI Technical Briefing — 2026-11-14\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Test Frontier Paper](https://arxiv.org/abs/2611.00001)\n"
        "**Research** (arXiv) · 120 pts · *2026-11-14*\n"
        "- Rigorous architectural evaluation of test-time compute scaling.\n"
    )
    docs_dir = tmp_path / "docs"
    save_markdown_digest(md, tmp_path / "digests", timestamp=datetime(2026, 11, 14, 9, 0), docs_dir=docs_dir)

    # robots.txt explicitly allows AdSense crawlers + all crawlers and advertises the sitemap
    robots = (docs_dir / "robots.txt").read_text(encoding="utf-8")
    assert "User-agent: Mediapartners-Google" in robots
    assert "User-agent: Google-Display-Ads-Bot" in robots
    assert "User-agent: *" in robots
    assert "Allow: /" in robots
    assert "Sitemap: https://jabi.io/sitemap.xml" in robots
    assert "Disallow" not in robots

    # sitemap is valid XML, deduplicated (excludes latest_date duplicate and legal utility pages),
    # and lists core + editorial/evergreen pages
    sitemap = (docs_dir / "sitemap.xml").read_text(encoding="utf-8")
    root = ET.fromstring(sitemap)
    locs = [el.text for el in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    for expected in (
        "https://jabi.io/",
        "https://jabi.io/about.html",
        "https://jabi.io/faq.html",
        "https://jabi.io/guides.html",
        "https://jabi.io/guide-agent-harness-engineering.html",
        "https://jabi.io/guide-llm-inference-quantization.html",
        "https://jabi.io/guide-rag-context-engineering.html",
        "https://jabi.io/guide-llm-evaluation-benchmarks.html",
        "https://jabi.io/guide-cascaded-model-routing.html",
        "https://jabi.io/guide-mcp-server-security.html",
        "https://jabi.io/guide-prompt-caching-prefix-reuse.html",
        "https://jabi.io/guide-structured-outputs-decoding.html",
        "https://jabi.io/guide-vllm-sglang-serving.html",
        "https://jabi.io/guide-multi-agent-orchestration.html",
        "https://jabi.io/guide-llm-observability-tracing.html",
        "https://jabi.io/guide-post-training-lora-rlvr.html",
        "https://jabi.io/guide-agent-memory-architectures.html",
        "https://jabi.io/guide-multimodal-document-pipelines.html",
        "https://jabi.io/guide-llama-cpp-apple-silicon-agents.html",
        "https://jabi.io/guide-muse-glimmer-llama-cpp-pi-agent.html",
        "https://jabi.io/guide-mac-mini-omlx-pi-hermes-telegram.html",
    ):
        assert expected in locs, f"sitemap.xml missing {expected}"
    for excluded in (
        "https://jabi.io/2026-11-14.html",
        "https://jabi.io/podcasts.html",
        "https://jabi.io/tech-talks.html",
        "https://jabi.io/contact.html",
        "https://jabi.io/terms.html",
        "https://jabi.io/privacy.html",
    ):
        assert excluded not in locs, f"sitemap.xml should exclude {excluded}"

    # trust pages exist and every page footer links to all of them, with proper <head> ordering
    adsense_allowed_pages = {"index.html", "guides.html"}
    trust_pages = ("about.html", "faq.html", "contact.html", "terms.html", "privacy.html")
    for name in trust_pages:
        assert (docs_dir / name).exists()
    every_page = ("index.html", "2026-11-14.html", "tech-talks.html", "guides.html") + trust_pages
    for name in every_page:
        page = (docs_dir / name).read_text(encoding="utf-8")
        assert "<style>" not in page, f"{name} must not have inline <style>"
        for link in ('href="about.html"', 'href="faq.html"', 'href="contact.html"',
                     'href="terms.html"', 'href="privacy.html"'):
            assert link in page, f"{name} missing {link}"
        head = page.split("</head>", 1)[0]
        css_pos = head.find('<link rel="stylesheet" href="assets/style.css?v=')
        assert css_pos != -1, f"{name} missing external stylesheet link"
        for marker in ('<meta name="description"', '<link rel="canonical"'):
            pos = head.find(marker)
            assert pos != -1, f"{name} missing {marker}"
            assert pos < css_pos, f"{name}: {marker} must appear before stylesheet link"
        if name not in adsense_allowed_pages:
            assert "google-adsense-account" not in page
            assert "adsbygoogle.js" not in page
        else:
            for marker in ('<meta name="google-adsense-account"', "adsbygoogle.js?client="):
                pos = head.find(marker)
                assert pos != -1, f"{name} missing {marker}"
                assert pos < css_pos, f"{name}: {marker} must appear before stylesheet link"

    # About and FAQ have substantial original text
    faq_text = re.sub(r"<[^>]+>", " ", (docs_dir / "faq.html").read_text(encoding="utf-8"))
    assert len(faq_text.split()) >= 400
    about_text = re.sub(r"<[^>]+>", " ", (docs_dir / "about.html").read_text(encoding="utf-8"))
    assert len(about_text.split()) >= 400

    # contact page defaults to mailto:editor@jabi.io and respects CONTACT_EMAIL override
    contact_default = (docs_dir / "contact.html").read_text(encoding="utf-8")
    assert "mailto:editor@jabi.io" in contact_default
    assert "github.com" not in contact_default
    assert "shahsaifi/agentic-ai" not in contact_default
    assert "public issue tracker" not in about_text.lower()
    contact_body = contact_default.split("</header>", 1)[1].split("<footer", 1)[0]
    assert 'href="faq.html"' not in contact_body

    monkeypatch.setenv("CONTACT_EMAIL", "editor@example.com")
    save_markdown_digest(md, tmp_path / "digests", timestamp=datetime(2026, 11, 14, 9, 0), docs_dir=docs_dir)
    assert "mailto:editor@example.com" in (docs_dir / "contact.html").read_text(encoding="utf-8")

    # ad slots: never on trust/daily/directory pages, never near the subscribe box or other controls
    for name in trust_pages + ("2026-11-14.html", "tech-talks.html"):
        page = (docs_dir / name).read_text(encoding="utf-8")
        assert "editorial-ad-slot" not in page.split("<body", 1)[1]
        assert '<ins class="adsbygoogle"' not in page
    for name in ("index.html", "guide-agent-harness-engineering.html"):
        body = (docs_dir / name).read_text(encoding="utf-8").split("<body", 1)[1]
        sub_pos = body.find('class="subscribe-box"')
        matches = list(re.finditer(r'<ins class="adsbygoogle"', body))
        assert len(matches) >= 1, f"Expected rendered ad slot in {name} when GOOGLE_ADSENSE_SLOT_ID is valid"
        for m in matches:
            assert abs(m.start() - sub_pos) > 1500


def test_zero_synthetic_reddit_and_x_template_filler(tmp_path: Path, monkeypatch):
    from genai_agent.collectors import social_x
    from genai_agent.notifiers.markdown_store import _clean_excerpt

    # 1. Verify _clean_excerpt strips legacy X template filler
    template_samples = [
        "Technical thread from @karpathy examining nanoGPT scaling, generating active engineering debate across 120 comments (450 pts).",
        "Industry analysis and researcher commentary on X examining DeepSeek R2, reported by VentureBeat.",
        "Researcher and engineering discussion on X examining test-time compute.",
    ]
    for sample in template_samples:
        cleaned = _clean_excerpt(sample)
        assert "Technical thread from @" not in cleaned
        assert "Industry analysis and researcher commentary on X examining" not in cleaned
        assert "Researcher and engineering discussion on X examining" not in cleaned

    # 2. Verify fetch_hn_x_threads never emits template filler
    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "hits": [
                    {
                        "title": "Karpathy on agent harnesses",
                        "url": "https://x.com/karpathy/status/1234567890",
                        "objectID": "999001",
                        "points": 320,
                        "num_comments": 85,
                        "created_at": "2026-11-27T10:00:00Z",
                        "story_text": "",
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, *a, **kw):
            return _FakeResp()

    monkeypatch.setattr(social_x.httpx, "Client", _FakeClient)
    hn_x_items = social_x.fetch_hn_x_threads(limit=2)
    assert len(hn_x_items) == 1
    assert "Technical thread from @" not in hn_x_items[0].summary

    # 3. Verify rendered HTML has zero synthetic Reddit blocks and zero X template filler
    md = (
        "# Generative AI Technical Briefing — 2026-11-27\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Deterministic Agent Harnesses](https://arxiv.org/abs/2611.01234)\n"
        "**Research** (arXiv) · 180 pts · *2026-11-27*\n"
        "- Evaluates bounded tool loops and deterministic verification gates.\n\n"
        "## Notable X Threads\n\n"
        "- **[Karpathy on agent harnesses](https://x.com/karpathy/status/1234567890)** — *X.com (@karpathy)*\n"
        "  - Technical thread from @karpathy examining agent harnesses, generating active engineering debate.\n"
    )
    docs_dir = tmp_path / "docs"
    save_markdown_digest(md, tmp_path / "digests", timestamp=datetime(2026, 11, 27, 9, 0), docs_dir=docs_dir)
    for page in ("index.html", "2026-11-27.html"):
        html = (docs_dir / page).read_text(encoding="utf-8")
        assert "briefing-reddit" not in html
        assert "reddit-comment" not in html
        assert "/comments/1gn" not in html
        if page == "2026-11-27.html":
            assert "Find on Reddit" in html
            assert "https://www.google.com/search?q=site:reddit.com+" in html
        assert "Technical thread from @" not in html
        assert "Industry analysis and researcher commentary on X examining" not in html
        assert "Researcher and engineering discussion on X examining" not in html


def test_excerpt_and_podcast_sanitization():
    from genai_agent.agent import _clean_sentence_excerpt
    from genai_agent.collectors.podcasts import _strip_html
    from genai_agent.notifiers.markdown_store import _clean_excerpt

    # Bare URLs, archive.ph, HTML-encoded URLs, See also, profanity
    junk_cases = [
        "https://archive.ph/abc123",
        "https:&#x2F;&#x2F;archive.ph&#x2F;xyz987",
        "https://example.com/only-a-url",
        "See also: https://news.ycombinator.com/item?id=12345",
        "This shit is completely broken in production.",
        "What the fuck happened to the KV cache benchmark?",
    ]
    for raw in junk_cases:
        assert _clean_sentence_excerpt(raw) == "", f"_clean_sentence_excerpt failed on {raw!r}"
        assert _clean_excerpt(raw) == "", f"_clean_excerpt failed on {raw!r}"

    # Podcast sponsor ad copy
    sponsor_desc = (
        "Show Links • Get the top 80+ AI Models at aibox.ai for $8.99 • "
        "Join our community at https://www.skool.com/ai-box — "
        "In this episode we benchmark FP8 quantization on H200 clusters."
    )
    for fn in (_clean_sentence_excerpt, _clean_excerpt, _strip_html):
        cleaned = fn(sponsor_desc)
        assert "Show Links" not in cleaned
        assert "aibox.ai" not in cleaned
        assert "skool.com" not in cleaned
        assert "$8.99" not in cleaned
        assert "FP8 quantization" in cleaned

    # Clean legitimate technical sentence preserved
    good = "Speculative decoding reduces decode latency by 2.1x without altering output distribution."
    assert _clean_sentence_excerpt(good) == good
    assert _clean_excerpt(good) == good
    assert _strip_html(f"<p>{good}</p>") == good


def test_editorial_synthesis_callout_and_fallback_summary(tmp_path: Path):
    items = [
        NewsItem(
            title="Sparse Attention at 1M Context",
            url="https://arxiv.org/abs/2611.09999",
            source="arXiv",
            category=SourceCategory.RESEARCH_PAPER,
            summary="Demonstrates linear-time sparse attention kernels for million-token prefill.",
            published_at="2026-11-27",
            score=500,
        ),
        NewsItem(
            title="Show HN: Zero-Copy KV Cache Engine in Rust",
            url="https://example.com/kv-rust",
            source="Hacker News",
            category=SourceCategory.COMMUNITY_NEWS,
            summary="Systems breakdown of paged KV cache allocation with zero heap fragmentation.",
            published_at="2026-11-27",
            score=410,
        ),
        NewsItem(
            title="Anthropic Engineering: Deterministic Eval Harnesses",
            url="https://www.anthropic.com/engineering/evals",
            source="Anthropic",
            category=SourceCategory.COMPANY_BLOG,
            summary="Production methodology for grading multi-turn coding agents.",
            published_at="2026-11-27",
            score=350,
        ),
    ]

    fallback_md = build_fallback_markdown(
        items=items,
        focus_topics=["Inference", "AI Agents"],
        date_str="2026-11-27",
        breakdown={"arXiv": 1, "Hacker News": 1, "Anthropic": 1},
    )
    assert "## Executive Summary" in fallback_md
    assert "Lead Technical Signal" in fallback_md
    assert "Engineering & Community Focus" in fallback_md
    assert "Lab & Ecosystem Update" in fallback_md
    assert fallback_md.find("## Executive Summary") < fallback_md.find("## Top 10 Ranked Briefing")

    docs_dir = tmp_path / "docs"
    save_markdown_digest(fallback_md, tmp_path / "digests", timestamp=datetime(2026, 11, 27, 9, 0), docs_dir=docs_dir)
    daily_html = (docs_dir / "2026-11-27.html").read_text(encoding="utf-8")
    body = daily_html.split("<body", 1)[1]
    callout_pos = body.find('class="editorial-callout"')
    sec1_pos = body.find("<h2>I. ")
    assert callout_pos != -1, "2026-11-27.html missing .editorial-callout"
    assert sec1_pos != -1, "2026-11-27.html missing Section I heading"
    assert callout_pos < sec1_pos, "2026-11-27.html: .editorial-callout must appear above Section I"


def test_evergreen_guides_generation_and_standards(tmp_path: Path):
    import html as html_mod
    import json
    import re
    import xml.etree.ElementTree as ET

    emoji_re = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\u2600-\u26FF"
        "\u2700-\u27BF"
        "\uFE0F"
        "]"
    )
    expected_guides = (
        "guide-agent-harness-engineering.html",
        "guide-llm-inference-quantization.html",
        "guide-rag-context-engineering.html",
        "guide-llm-evaluation-benchmarks.html",
        "guide-cascaded-model-routing.html",
        "guide-mcp-server-security.html",
        "guide-prompt-caching-prefix-reuse.html",
        "guide-structured-outputs-decoding.html",
        "guide-vllm-sglang-serving.html",
        "guide-multi-agent-orchestration.html",
        "guide-llm-observability-tracing.html",
        "guide-post-training-lora-rlvr.html",
        "guide-agent-memory-architectures.html",
        "guide-multimodal-document-pipelines.html",
        "guide-llama-cpp-apple-silicon-agents.html",
        "guide-muse-glimmer-llama-cpp-pi-agent.html",
        "guide-mac-mini-omlx-pi-hermes-telegram.html",
    )
    new_guides = {
        "guide-multi-agent-orchestration.html",
        "guide-llm-observability-tracing.html",
        "guide-post-training-lora-rlvr.html",
        "guide-agent-memory-architectures.html",
        "guide-multimodal-document-pipelines.html",
        "guide-llama-cpp-apple-silicon-agents.html",
        "guide-muse-glimmer-llama-cpp-pi-agent.html",
        "guide-mac-mini-omlx-pi-hermes-telegram.html",
    }

    md = (
        "# Generative AI Technical Briefing — 2026-11-27\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Test Frontier Paper](https://arxiv.org/abs/2611.00001)\n"
        "**Research** (arXiv) · 120 pts · *2026-11-27*\n"
        "- Rigorous architectural evaluation of test-time compute scaling.\n"
    )
    docs_dir = tmp_path / "docs"
    save_markdown_digest(md, tmp_path / "digests", timestamp=datetime(2026, 11, 27, 9, 0), docs_dir=docs_dir)

    css_text = (docs_dir / "assets" / "style.css").read_text(encoding="utf-8")
    assert "max-width: 66ch;" in css_text

    guides_index = docs_dir / "guides.html"
    assert guides_index.exists()
    gi_html = guides_index.read_text(encoding="utf-8")
    assert "viewport-fit=cover" in gi_html
    assert '<link rel="stylesheet" href="assets/style.css?v=' in gi_html
    assert "<style>" not in gi_html
    assert not emoji_re.search(gi_html)

    index_html = (docs_dir / "index.html").read_text(encoding="utf-8")
    assert 'href="guides.html"' in index_html
    assert 'id="guides"' in index_html
    sec5 = index_html.split('id="guides"', 1)[1].split("</section>", 1)[0]
    sec5_guide_links = set(re.findall(r'href="(guide-[^"]+\.html)"', sec5))
    assert len(sec5_guide_links) == 6, f"index.html #guides must be capped at 6 unique guides, found {len(sec5_guide_links)}"
    assert "ALL 17 GUIDES" in sec5 and 'href="guides.html"' in sec5

    sitemap_root = ET.fromstring((docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
    sitemap_locs = {el.text for el in sitemap_root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}

    for guide_file in expected_guides:
        path = docs_dir / guide_file
        assert path.exists(), f"Missing generated guide {guide_file}"
        html = path.read_text(encoding="utf-8")
        assert "viewport-fit=cover" in html
        assert '<link rel="stylesheet" href="assets/style.css?v=' in html
        assert "<style>" not in html
        assert not emoji_re.search(html), f"Emoji found in {guide_file}"
        assert 'href="guides.html"' in html
        assert f'href="{guide_file}"' in gi_html
        assert f"https://jabi.io/{guide_file}" in sitemap_locs

        h1s = re.findall(r"<h1\b[^>]*>.*?</h1>", html, flags=re.S)
        assert len(h1s) == 1, f"{guide_file}: expected 1 <h1>, found {len(h1s)}"

        m_title = re.search(r"<title>(.*?)</title>", html, flags=re.S)
        assert m_title, f"{guide_file}: missing <title>"
        title_str = html_mod.unescape(m_title.group(1).strip())
        assert len(title_str) <= 68, f"{guide_file}: <title> exceeds 68 chars ({len(title_str)}): {title_str!r}"

        ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S)
        ld_types: list[str] = []
        for raw_ld in ld_blocks:
            parsed = json.loads(raw_ld)
            for node in parsed.get("@graph", [parsed]):
                if isinstance(node, dict) and "@type" in node:
                    ld_types.append(node["@type"])
        assert "TechArticle" in ld_types and "BreadcrumbList" in ld_types, f"{guide_file}: JSON-LD types={ld_types}"

        body = re.sub(r"<style[^>]*>.*?</style>", " ", html, flags=re.S)
        body = re.sub(r"<script[^>]*>.*?</script>", " ", body, flags=re.S)
        article = body.split("<article", 1)[1].split("</article>", 1)[0]
        word_count = len(re.sub(r"<[^>]+>", " ", article).split())
        min_words = 1150 if guide_file in new_guides else 840
        assert word_count >= min_words, f"{guide_file} has only {word_count} words (< {min_words})"


def test_trust_eeat_seo_hygiene_and_duplicate_issue_canonical(tmp_path: Path, monkeypatch):
    import xml.etree.ElementTree as ET

    monkeypatch.setenv("GOOGLE_ADSENSE_CLIENT_ID", "ca-pub-1234567890123456")
    monkeypatch.delenv("CONTACT_EMAIL", raising=False)

    digests_dir = tmp_path / "digests"
    docs_dir = tmp_path / "docs"
    digests_dir.mkdir(parents=True, exist_ok=True)

    # Create historical digests where 2026-11-07 duplicates 2026-11-06 Top 10, plus a distinct latest 2026-11-14
    dup_body = (
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Shared Paper](https://arxiv.org/abs/2611.00006)\n"
        "**Research** (arXiv) · 120 pts · *2026-11-06*\n"
        "- Technical evaluation of inference scaling laws.\n"
    )
    for d in ("2026-11-06", "2026-11-07"):
        md = f"# Generative AI Technical Briefing — {d}\n\n{dup_body}"
        save_markdown_digest(md, digests_dir, timestamp=datetime.strptime(d, "%Y-%m-%d"), docs_dir=docs_dir)

    latest_md = (
        "# Generative AI Technical Briefing — 2026-11-14\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Fresh Latest Paper](https://arxiv.org/abs/2611.00014)\n"
        "**Research** (arXiv) · 150 pts · *2026-11-14*\n"
        "- Novel sparse attention benchmark.\n"
    )
    save_markdown_digest(latest_md, digests_dir, timestamp=datetime(2026, 11, 14), docs_dir=docs_dir)

    # Duplicate issue 2026-11-07.html carries canonical -> 2026-11-06.html and noindex, follow
    dup_html = (docs_dir / "2026-11-07.html").read_text(encoding="utf-8")
    assert '<link rel="canonical" href="https://jabi.io/2026-11-06.html">' in dup_html
    assert '<meta name="robots" content="noindex, follow">' in dup_html

    # FAQ has no "Reddit brief" and documents Guides + Weekly Synthesis
    faq_html = (docs_dir / "faq.html").read_text(encoding="utf-8")
    assert "Reddit brief" not in faq_html
    assert "Guides" in faq_html or "guides.html" in faq_html
    assert "Weekly Synthesis" in faq_html

    # All daily pages carry noindex, follow
    for dpage in ("2026-11-06.html", "2026-11-07.html", "2026-11-14.html"):
        assert '<meta name="robots" content="noindex, follow">' in (docs_dir / dpage).read_text(encoding="utf-8")

    # sitemap.xml follows strict allowlist: excludes ALL daily pages, directory pages, and legal pages;
    # includes /, about.html, faq.html, guides.html, and all 14 guide-*.html
    root = ET.fromstring((docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
    locs = [el.text for el in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert len(locs) == len(set(locs)), "sitemap.xml contains duplicate URLs"
    assert "https://jabi.io/" in locs
    assert "https://jabi.io/about.html" in locs
    assert "https://jabi.io/faq.html" in locs
    assert "https://jabi.io/guides.html" in locs
    for excluded in (
        "https://jabi.io/2026-11-06.html",
        "https://jabi.io/2026-11-14.html",
        "https://jabi.io/2026-11-07.html",
        "https://jabi.io/podcasts.html",
        "https://jabi.io/tech-talks.html",
        "https://jabi.io/contact.html",
        "https://jabi.io/terms.html",
        "https://jabi.io/privacy.html",
    ):
        assert excluded not in locs, f"sitemap.xml must exclude {excluded}"

    # Strict AdSense allowlist: zero AdSense on daily, directory, trust, and legal pages; editorial pages retain them
    for lp in ("about.html", "faq.html", "contact.html", "terms.html", "privacy.html", "2026-11-06.html", "2026-11-14.html", "tech-talks.html"):
        t = (docs_dir / lp).read_text(encoding="utf-8")
        assert "adsbygoogle.js" not in t
        assert "google-adsense-account" not in t
    for cp in ("index.html", "guides.html", "guide-agent-harness-engineering.html"):
        t = (docs_dir / cp).read_text(encoding="utf-8")
        assert "adsbygoogle.js" in t
        assert "google-adsense-account" in t


def _assert_site_seo_invariants(docs_dir: Path, expected_daily_lead_keywords: dict[str, tuple[str, ...]] | None = None) -> None:
    """Shared SEO invariant assertions for generated and published docs/ sites."""
    import html as html_mod
    import json
    import re
    import xml.etree.ElementTree as ET

    html_files = sorted(p for p in docs_dir.glob("*.html") if p.name != "google1d91ff2686f20108.html")
    assert html_files, f"No HTML files found in {docs_dir}"

    for page_path in html_files:
        name = page_path.name
        text = page_path.read_text(encoding="utf-8")

        # 1. Single <h1> per page (masthead <h1> on index.html; <div class="masthead-title"> + 1 page <h1> on subpages)
        h1_matches = re.findall(r"<h1\b[^>]*>.*?</h1>", text, flags=re.S)
        assert len(h1_matches) == 1, f"{name}: expected exactly 1 <h1>, found {len(h1_matches)}"
        if name == "index.html":
            assert '<h1 class="masthead-title">' in text, "index.html must use <h1 class=\"masthead-title\">"
        else:
            assert '<div class="masthead-title">' in text, f"{name} must use <div class=\"masthead-title\">"

        # 2. Valid Schema.org JSON-LD (application/ld+json)
        ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, flags=re.S)
        ld_types: list[str] = []
        ld_nodes: list[dict] = []
        for raw_ld in ld_blocks:
            parsed = json.loads(raw_ld)
            graph = parsed.get("@graph", [parsed])
            for node in graph:
                if isinstance(node, dict):
                    ld_nodes.append(node)
                    if "@type" in node:
                        ld_types.append(node["@type"])

        if name == "index.html":
            assert "WebSite" in ld_types and "Organization" in ld_types, f"index.html JSON-LD missing WebSite/Organization: {ld_types}"
        elif name.startswith("guide-"):
            assert "TechArticle" in ld_types and "BreadcrumbList" in ld_types, f"{name} JSON-LD missing TechArticle/BreadcrumbList: {ld_types}"
        elif name == "faq.html":
            assert "FAQPage" in ld_types, f"faq.html JSON-LD missing FAQPage: {ld_types}"
            faq_node = next(n for n in ld_nodes if n.get("@type") == "FAQPage")
            entries = faq_node.get("mainEntity", [])
            assert len(entries) >= 3, f"faq.html FAQPage mainEntity too small: {len(entries)}"
            for entry in entries:
                assert entry.get("@type") == "Question"
                assert entry.get("name")
                answer = entry.get("acceptedAnswer", {})
                assert answer.get("@type") == "Answer"
                answer_text = answer.get("text", "")
                assert answer_text
                assert not re.search(r"<[^>]+>", answer_text), f"Raw HTML tag found in FAQ acceptedAnswer.text: {answer_text!r}"
        elif re.match(r"^\d{4}-\d{2}-\d{2}\.html$", name):
            assert "CollectionPage" in ld_types and "BreadcrumbList" in ld_types, f"{name} JSON-LD missing CollectionPage/BreadcrumbList: {ld_types}"
        elif name == "weekly.html":
            assert "CollectionPage" in ld_types and "BreadcrumbList" in ld_types, f"{name} JSON-LD missing CollectionPage/BreadcrumbList: {ld_types}"
        elif re.match(r"^weekly-\d{4}-W\d{2}\.html$", name):
            assert "TechArticle" in ld_types and "BreadcrumbList" in ld_types, f"{name} JSON-LD missing TechArticle/BreadcrumbList: {ld_types}"

        # 3. Titles & Descriptions
        m_title = re.search(r"<title>(.*?)</title>", text, flags=re.S)
        assert m_title, f"{name}: missing <title>"
        page_title = html_mod.unescape(m_title.group(1).strip())
        m_desc = re.search(r'<meta name="description" content="([^"]*)"', text)
        assert m_desc and m_desc.group(1).strip(), f"{name}: missing <meta name=\"description\">"
        page_desc = html_mod.unescape(m_desc.group(1).strip())

        if re.match(r"^\d{4}-\d{2}-\d{2}\.html$", name):
            date_slug = name[:-5]
            assert page_title != f"The GenAI Briefing — {date_slug}", f"{name}: bare title without lead story keywords"
            if expected_daily_lead_keywords and name in expected_daily_lead_keywords:
                lead_title_kw, lead_desc_kws = expected_daily_lead_keywords[name][0], expected_daily_lead_keywords[name]
                assert lead_title_kw in page_title, f"{name}: <title> {page_title!r} missing lead keyword {lead_title_kw!r}"
                for kw in lead_desc_kws:
                    assert kw in page_desc, f"{name}: meta description {page_desc!r} missing lead story {kw!r}"

        if name.startswith("guide-"):
            assert len(page_title) <= 68, f"{name}: guide <title> exceeds 68 chars ({len(page_title)}): {page_title!r}"
            h1_text = html_mod.unescape(re.sub(r"<[^>]+>", "", h1_matches[0]).strip())
            tech_node = next(n for n in ld_nodes if n.get("@type") == "TechArticle")
            assert tech_node.get("headline") == h1_text, f"{name}: JSON-LD headline {tech_node.get('headline')!r} != <h1> {h1_text!r}"
            assert len(h1_text) > len(page_title.split(" — ")[0]), f"{name}: <h1> should preserve full guide title"

        if name == "weekly.html" or re.match(r"^weekly-\d{4}-W\d{2}\.html$", name):
            assert len(page_title) <= 68, f"{name}: weekly <title> exceeds 68 chars ({len(page_title)}): {page_title!r}"

        # 4. Open Graph & Twitter Cards
        for meta_marker in (
            'property="og:title"',
            'name="twitter:card"',
            'name="twitter:title"',
            'name="twitter:description"',
            'name="twitter:image"',
        ):
            assert meta_marker in text, f"{name}: missing {meta_marker}"

        # 5. Canonical Home Links (zero href="index.html")
        assert 'href="index.html' not in text, f"{name}: contains legacy href=\"index.html\""
        assert 'href="/"' in text, f"{name}: missing canonical home link href=\"/\""
        assert 'href="/#archive"' in text, f"{name}: missing canonical archive link href=\"/#archive\""

        # 6. Daily -> Evergreen Guides Cross-Linking
        if re.match(r"^\d{4}-\d{2}-\d{2}\.html$", name):
            assert 'id="evergreen-guides"' in text, f"{name}: missing id=\"evergreen-guides\""
            guides_sec = text.split('id="evergreen-guides"', 1)[1].split("</section>", 1)[0]
            assert 'href="guides.html"' in guides_sec, f"{name}: evergreen-guides missing href=\"guides.html\""
            guide_hrefs = set(re.findall(r'href="(guide-[^"]+\.html)"', guides_sec))
            assert len(guide_hrefs) == 3, f"{name}: evergreen-guides expected 3 unique guide links, got {len(guide_hrefs)}"

    # Valid sitemap.xml and feed.xml
    sitemap_root = ET.fromstring((docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
    sitemap_locs = [el.text for el in sitemap_root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert sitemap_locs and len(sitemap_locs) == len(set(sitemap_locs)), "sitemap.xml empty or has duplicate URLs"

    feed_root = ET.fromstring((docs_dir / "feed.xml").read_text(encoding="utf-8"))
    assert feed_root.tag == "rss"
    assert len(feed_root.findall("./channel/item")) >= 1


def test_technical_seo_upgrades_generated_site(tmp_path: Path):
    md = (
        "# Generative AI Technical Briefing — 2026-11-28\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Sparse Attention at Scale](https://arxiv.org/abs/2611.00001)\n"
        "**Research** (arXiv) · 240 pts · *2026-11-28*\n"
        "- Evaluates sub-quadratic attention kernels for 1M token context windows.\n\n"
        "### 2. [Deterministic Agent Harnesses](https://example.com/agent-harness)\n"
        "**Engineering** (Hacker News) · 180 pts · *2026-11-28*\n"
        "- Production verification loops for multi-step coding agents.\n\n"
        "### 3. [FP8 Calibration Tricks](https://example.com/fp8-calibration)\n"
        "**Systems** (Hugging Face) · 140 pts · *2026-11-28*\n"
        "- Post-training quantization benchmarks on H200 clusters.\n"
    )
    docs_dir = tmp_path / "docs"
    save_markdown_digest(md, tmp_path / "digests", timestamp=datetime(2026, 11, 28, 9, 0), docs_dir=docs_dir)

    _assert_site_seo_invariants(
        docs_dir,
        expected_daily_lead_keywords={
            "2026-11-28.html": ("Sparse Attention at Scale", "Deterministic Agent Harnesses"),
        },
    )


def test_published_docs_technical_seo_integrity():
    repo_docs = Path(__file__).resolve().parent.parent / "docs"
    if not repo_docs.exists():
        return
    _assert_site_seo_invariants(repo_docs)


def test_weekly_qualifying_weeks_filter():
    from genai_agent.weekly import group_qualifying_weeks

    # 2026-W45: 2026-11-06, 2026-11-07 (duplicate), 2026-11-08 -> 2 unique days (< 5, excluded)
    # 2026-W46: 2026-11-09..2026-11-15 -> 7 unique days (>= 5, included)
    # 2026-W47: 2026-11-16..2026-11-20 -> 5 unique days (>= 5, included)
    # 2026-W48: 2026-11-23..2026-11-28 -> 6 unique days (>= 5, included)
    # 2026-W49: 5 dates where 1 is a duplicate -> 4 unique days (< 5, excluded)
    archive_map = {
        "2026-11-06": "md",
        "2026-11-07": "md",
        "2026-11-08": "md",
        "2026-11-09": "md",
        "2026-11-10": "md",
        "2026-11-11": "md",
        "2026-11-12": "md",
        "2026-11-13": "md",
        "2026-11-14": "md",
        "2026-11-15": "md",
        "2026-11-16": "md",
        "2026-11-17": "md",
        "2026-11-18": "md",
        "2026-11-19": "md",
        "2026-11-20": "md",
        "2026-11-23": "md",
        "2026-11-24": "md",
        "2026-11-25": "md",
        "2026-11-26": "md",
        "2026-11-27": "md",
        "2026-11-28": "md",
        "2026-11-30": "md",
        "2026-12-01": "md",
        "2026-12-02": "md",
        "2026-12-03": "md",
        "2026-12-04": "md",
    }
    duplicate_dates = {"2026-11-07", "2026-12-04"}

    qualifying = group_qualifying_weeks(archive_map, duplicate_dates=duplicate_dates, min_days=5)
    assert list(qualifying.keys()) == ["2026-W46", "2026-W47", "2026-W48"]
    assert "2026-W45" not in qualifying
    assert "2026-W49" not in qualifying
    assert len(qualifying["2026-W46"]) == 7
    assert len(qualifying["2026-W47"]) == 5
    assert len(qualifying["2026-W48"]) == 6


def test_weekly_analytics_engine_dedup_clusters_deltas_top5_entities_guides(tmp_path: Path):
    from genai_agent.weekly import WEEKLY_CLUSTERS, analyze_week, build_weekly_reports

    sentinel_summary = "UNIQUE_DAILY_SUMMARY_SENTINEL_NEVER_COPY_VERBATIM_987654"

    # Week 46: tests URL normalization dedup, near-identical title Jaccard dedup, peak_points & days_featured
    w46_days = {
        "2026-11-09": [
            {
                "title": "Anthropic Agent Harness Engineering for Long-Horizon Tool Use",
                "url": "https://www.anthropic.com/engineering/agent-harness?utm_source=hn#top",
                "source": "Anthropic",
                "domain": "anthropic.com",
                "category": "Lab Release",
                "points": "420",
                "summary": sentinel_summary,
            },
            {
                "title": "FP8 Quantization and KV-Cache Compression for Mamba Inference",
                "url": "https://arxiv.org/abs/2611.10001",
                "source": "arXiv",
                "domain": "arxiv.org",
                "category": "Research",
                "points": "260",
                "summary": "Low-bit quantization benchmark.",
            },
        ],
        "2026-11-10": [
            # Same normalized URL (no www, no query, trailing slash) with higher points -> must collapse
            {
                "title": "Anthropic Agent Harness Engineering for Long-Horizon Tool Use",
                "url": "https://anthropic.com/engineering/agent-harness/",
                "source": "Hacker News",
                "domain": "anthropic.com",
                "category": "Engineering",
                "points": "880",
                "hn_url": "https://news.ycombinator.com/item?id=123456",
                "summary": sentinel_summary,
            },
            # Near-identical title (>= 0.72 Jaccard) with different URL -> must collapse into FP8 item
            {
                "title": "FP8 Quantization and KV-Cache Compression for Mamba Inference Models",
                "url": "https://huggingface.co/papers/2611.10001",
                "source": "Hugging Face",
                "domain": "huggingface.co",
                "category": "Research",
                "points": "310",
                "summary": "Mirrored on HF.",
            },
        ],
        "2026-11-11": [
            {
                "title": "World Model Diffusion for 3D Spatial Video Generation",
                "url": "https://deepmind.google/world-model-3d",
                "source": "DeepMind",
                "domain": "deepmind.google",
                "category": "Lab Release",
                "points": "510",
                "summary": "3D spatial video diffusion.",
            },
        ],
        "2026-11-12": [
            {
                "title": "SWE-Bench Coding Agent Benchmark & Safety Evaluation Arena",
                "url": "https://openai.com/evals/swe-safety-arena",
                "source": "OpenAI",
                "domain": "openai.com",
                "category": "Lab Release",
                "points": "390",
                "summary": "Safety evaluation benchmark.",
            },
        ],
        "2026-11-13": [
            {
                "title": "Claude Code Terminal CLI for Autonomous Repository Refactoring",
                "url": "https://github.com/anthropic/claude-code-cli",
                "source": "GitHub",
                "domain": "github.com",
                "category": "Engineering",
                "points": "640",
                "summary": "Autonomous coding agent CLI.",
            },
            {
                "title": "OpenAI GPT-5 Foundation Model Technical Report",
                "url": "https://openai.com/gpt5-report",
                "source": "OpenAI",
                "domain": "openai.com",
                "category": "Lab Release",
                "points": "710",
                "summary": "Frontier lab technical report.",
            },
        ],
    }

    w46 = analyze_week("2026-W46", w46_days, prior_week_stats=None)

    # 8 raw entries across 5 days -> 2 collapsed -> 6 deduplicated items
    assert w46["total_items"] == 6
    assert w46["days_count"] == 5
    assert w46["has_prior_week"] is False

    # Check 6 clusters sum to ~100% and Baseline deltas on first week
    assert len(w46["cluster_stats"]) == len(WEEKLY_CLUSTERS) == 6
    share_sum = sum(c["share"] for c in w46["cluster_stats"])
    assert 99.5 <= share_sum <= 100.5, f"Cluster shares summed to {share_sum}"
    for row in w46["cluster_stats"]:
        assert row["delta"] is None
        assert row["delta_label"] == "Baseline"

    # Top 5 Pivotal Developments: velocity-ranked, tracks days_featured & peak_points, zero verbatim daily summary
    top5 = w46["top5"]
    assert len(top5) == 5
    assert top5[0]["title"] == "Anthropic Agent Harness Engineering for Long-Horizon Tool Use"
    assert top5[0]["days_featured"] == 2
    assert top5[0]["peak_points"] == 880
    assert top5[0]["first_date"] == "2026-11-09"
    assert top5[0]["url"].startswith("https://")
    assert set(top5[0]["sources"]) == {"Anthropic", "Hacker News"}
    # Ensure impact scores are monotonically non-increasing
    scores = [it["impact_score"] for it in top5]
    assert scores == sorted(scores, reverse=True)
    # Top 5 items carry cleaned substantive summary (without internal _classify_summary key)
    for it in top5:
        assert "summary" in it and isinstance(it["summary"], str)
        assert "_classify_summary" not in it

    # Entity & Lab Momentum non-empty and 3 Evergreen Guides matched
    assert len(w46["entity_momentum"]) > 0
    entity_names = {e["entity"] for e in w46["entity_momentum"]}
    assert "Anthropic" in entity_names or "OpenAI" in entity_names
    assert len(w46["related_guides"]) == 3
    assert len({g["slug"] for g in w46["related_guides"]}) == 3

    # Week 47: heavier on Inference & Quantization -> verify signed WoW deltas
    w47_days = {
        "2026-11-16": [
            {
                "title": "Int4 Quantization Kernel for Low-Latency LLM Inference",
                "url": "https://arxiv.org/abs/2611.20001",
                "source": "arXiv",
                "domain": "arxiv.org",
                "category": "Research",
                "points": "520",
                "summary": "Quantization kernel.",
            },
        ],
        "2026-11-17": [
            {
                "title": "Speculative Decoding and KV-Cache Pruning in Mamba Transformers",
                "url": "https://arxiv.org/abs/2611.20002",
                "source": "arXiv",
                "domain": "arxiv.org",
                "category": "Research",
                "points": "480",
                "summary": "Speculative decoding.",
            },
        ],
        "2026-11-18": [
            {
                "title": "Linear Attention DeltaNet State Space Architecture",
                "url": "https://arxiv.org/abs/2611.20003",
                "source": "arXiv",
                "domain": "arxiv.org",
                "category": "Research",
                "points": "330",
                "summary": "Linear attention.",
            },
        ],
        "2026-11-19": [
            {
                "title": "Sparse Mixture-of-Experts FP8 Distillation on NVIDIA GPUs",
                "url": "https://nvidia.com/moe-fp8",
                "source": "NVIDIA",
                "domain": "nvidia.com",
                "category": "Lab Release",
                "points": "410",
                "summary": "Sparse MoE FP8.",
            },
        ],
        "2026-11-20": [
            {
                "title": "MCP Agent Orchestration Sandbox for Multi-Agent Workflows",
                "url": "https://anthropic.com/mcp-sandbox",
                "source": "Anthropic",
                "domain": "anthropic.com",
                "category": "Lab Release",
                "points": "600",
                "summary": "MCP agent sandbox.",
            },
        ],
    }

    w47 = analyze_week("2026-W47", w47_days, prior_week_stats=w46)
    assert w47["has_prior_week"] is True
    w47_share_sum = sum(c["share"] for c in w47["cluster_stats"])
    assert 99.5 <= w47_share_sum <= 100.5

    w46_by_cluster = {c["cluster"]: c["share"] for c in w46["cluster_stats"]}
    for row in w47["cluster_stats"]:
        expected_delta = round(row["share"] - w46_by_cluster[row["cluster"]], 1)
        assert row["delta"] == expected_delta
        assert row["delta_label"] != "Baseline"
        assert row["delta_label"].endswith("%")

    inf_row = next(c for c in w47["cluster_stats"] if c["cluster"] == "Inference, Quantization & Architectures")
    assert inf_row["delta"] > 0
    assert inf_row["delta_label"].startswith("+")

    # End-to-end build_weekly_reports chains WoW deltas and attaches essays
    combined_archive = {d: d for d in list(w46_days.keys()) + list(w47_days.keys())}
    all_day_items = {**w46_days, **w47_days}
    reports = build_weekly_reports(
        archive_map=combined_archive,
        duplicate_dates=set(),
        parse_items_fn=lambda day_key: all_day_items[day_key],
        weekly_dir=tmp_path / "weekly_cache",
        allow_gemini=False,
        min_days=5,
    )
    assert [r["week_id"] for r in reports] == ["2026-W46", "2026-W47"]
    assert reports[0]["has_prior_week"] is False
    assert reports[1]["has_prior_week"] is True
    for rep in reports:
        paragraphs = [p.strip() for p in rep["essay_markdown"].split("\n\n") if p.strip()]
        assert len(paragraphs) == 3


def test_weekly_essay_cache_and_deterministic_fallback(tmp_path: Path):
    from genai_agent.weekly import analyze_week, load_or_generate_weekly_essay

    day_items = {
        f"2026-11-{day:02d}": [
            {
                "title": f"OpenAI Agentic Harness Benchmark Part {day}",
                "url": f"https://example.com/item-{day}",
                "source": "Hacker News",
                "domain": "example.com",
                "category": "Engineering",
                "points": str(100 + day * 20),
                "summary": "Summary text.",
            }
        ]
        for day in range(9, 14)
    }
    stats = analyze_week("2026-W46", day_items, prior_week_stats=None)
    weekly_dir = tmp_path / "digests" / "weekly"

    # 1. Offline deterministic fallback when cache is absent (allow_gemini=False)
    fallback_essay = load_or_generate_weekly_essay(stats, weekly_dir=weekly_dir, allow_gemini=False)
    paragraphs = [p.strip() for p in fallback_essay.split("\n\n") if p.strip()]
    assert len(paragraphs) == 3
    assert "Week 46, 2026" in paragraphs[0]
    assert "baseline distribution" in paragraphs[0]
    assert not (weekly_dir / "2026-W46.md").exists()

    # 2. Cached digests/weekly/{week_id}.md is loaded verbatim (with emojis stripped)
    weekly_dir.mkdir(parents=True, exist_ok=True)
    cached_text = (
        "🚀 Paragraph one cached analytical synthesis for Week 46.\n\n"
        "Paragraph two examining velocity leaders and signal concentration.\n\n"
        "Paragraph three detailing production engineering takeaways."
    )
    (weekly_dir / "2026-W46.md").write_text(cached_text, encoding="utf-8")
    loaded = load_or_generate_weekly_essay(stats, weekly_dir=weekly_dir, allow_gemini=False)
    assert "🚀" not in loaded
    assert loaded.startswith("Paragraph one cached analytical synthesis for Week 46.")
    assert len([p for p in loaded.split("\n\n") if p.strip()]) == 3


def test_weekly_rendered_html_end_to_end_and_zero_verbatim_copy(tmp_path: Path, monkeypatch):
    import html as html_mod
    import re
    import xml.etree.ElementTree as ET

    monkeypatch.setenv("GOOGLE_ADSENSE_CLIENT_ID", "ca-pub-1234567890123456")
    monkeypatch.delenv("GOOGLE_ADSENSE_SLOT_ID", raising=False)

    digests_dir = tmp_path / "digests"
    docs_dir = tmp_path / "docs"
    sentinel_daily_para = "SENTINEL_DAILY_PARAGRAPH_MUST_NOT_APPEAR_IN_WEEKLY_HTML_4242"

    # 2 unique days in 2026-W45 (must be excluded) + 5 unique days in 2026-W46 (must be generated)
    dates_w45 = ["2026-11-06", "2026-11-08"]
    dates_w46 = ["2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13"]

    for idx, d in enumerate(dates_w45 + dates_w46, start=1):
        md = (
            f"# Generative AI Technical Briefing — {d}\n\n"
            f"## Top 10 Ranked Briefing\n\n"
            f"### 1. [Anthropic Agent Harness Evaluation #{idx}](https://example.com/story-{idx})\n"
            f"**Engineering** (Hacker News) · {200 + idx * 50} pts · *{d}*\n"
            f"- {sentinel_daily_para} for day {d}.\n\n"
            f"### 2. [FP8 Quantization Inference Kernel #{idx}](https://arxiv.org/abs/2611.000{idx:02d})\n"
            f"**Research** (arXiv) · {150 + idx * 30} pts · *{d}*\n"
            f"- Evaluates low-bit KV cache quantization on H200 GPUs.\n"
        )
        save_markdown_digest(md, digests_dir, timestamp=datetime.strptime(d, "%Y-%m-%d"), docs_dir=docs_dir)

    assert (docs_dir / "weekly.html").exists()
    assert (docs_dir / "weekly-2026-W46.html").exists()
    assert not (docs_dir / "weekly-2026-W45.html").exists()

    w46_html = (docs_dir / "weekly-2026-W46.html").read_text(encoding="utf-8")
    # Weekly Top 5 renders substantive summaries without "Ranked #" placeholder boilerplate
    assert "Ranked #" not in w46_html
    assert 'class="briefing-summary"' in w46_html
    assert sentinel_daily_para in w46_html
    # Top 5 has primary source link and first_date internal daily link
    assert 'href="https://example.com/story-' in w46_html
    assert 'href="2026-11-13.html"' in w46_html or 'href="2026-11-09.html"' in w46_html

    # Index links to weekly archive and latest weekly synthesis
    index_html = (docs_dir / "index.html").read_text(encoding="utf-8")
    assert 'href="weekly.html"' in index_html
    assert 'href="weekly-2026-W46.html"' in index_html

    # Sitemap includes weekly.html and weekly-2026-W46.html, excludes weekly-2026-W45.html
    root = ET.fromstring((docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
    locs = [el.text for el in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert "https://jabi.io/weekly.html" in locs
    assert "https://jabi.io/weekly-2026-W46.html" in locs
    assert "https://jabi.io/weekly-2026-W45.html" not in locs

    # Full site SEO invariants pass including weekly pages
    _assert_site_seo_invariants(docs_dir)
    m_title = re.search(r"<title>(.*?)</title>", w46_html, flags=re.S)
    assert m_title and len(html_mod.unescape(m_title.group(1).strip())) <= 68


def test_published_docs_weekly_synthesis_integrity():
    import html as html_mod
    import json
    import re
    import xml.etree.ElementTree as ET

    repo_docs = Path(__file__).resolve().parent.parent / "docs"
    if not repo_docs.exists():
        return

    emoji_re = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\u2600-\u26FF"
        "\u2700-\u27BF"
        "\uFE0F"
        "]"
    )

    # Qualifying weeks exist; partial week 2026-W45 does NOT exist
    weekly_index = repo_docs / "weekly.html"
    assert weekly_index.exists(), "docs/weekly.html missing"
    assert not (repo_docs / "weekly-2026-W45.html").exists(), "Partial week docs/weekly-2026-W45.html must not exist"

    css_text = (repo_docs / "assets" / "style.css").read_text(encoding="utf-8")
    assert "max-width: 66ch;" in css_text

    expected_weeks = (
        "weekly-2026-W46.html",
        "weekly-2026-W47.html",
        "weekly-2026-W48.html",
        "weekly-2026-W49.html",
        "weekly-2026-W50.html",
        "weekly-2026-W51.html",
    )
    for wf in expected_weeks:
        path = repo_docs / wf
        assert path.exists(), f"Missing qualifying weekly page docs/{wf}"
        text = path.read_text(encoding="utf-8")

        # Exactly 1 <h1>
        h1s = re.findall(r"<h1\b[^>]*>.*?</h1>", text, flags=re.S)
        assert len(h1s) == 1, f"{wf}: expected 1 <h1>, found {len(h1s)}"

        # <title> <= 68 chars
        m_title = re.search(r"<title>(.*?)</title>", text, flags=re.S)
        assert m_title, f"{wf}: missing <title>"
        title_str = html_mod.unescape(m_title.group(1).strip())
        assert len(title_str) <= 68, f"{wf}: <title> exceeds 68 chars ({len(title_str)}): {title_str!r}"

        # Valid TechArticle + BreadcrumbList JSON-LD
        ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, flags=re.S)
        assert ld_blocks, f"{wf}: missing JSON-LD"
        ld_types: list[str] = []
        for raw_ld in ld_blocks:
            parsed = json.loads(raw_ld)
            for node in parsed.get("@graph", [parsed]):
                if isinstance(node, dict) and "@type" in node:
                    ld_types.append(node["@type"])
        assert "TechArticle" in ld_types and "BreadcrumbList" in ld_types, f"{wf}: JSON-LD types={ld_types}"

        # Open Graph + all 4 Twitter Card tags
        for tag in (
            'property="og:title"',
            'name="twitter:card"',
            'name="twitter:title"',
            'name="twitter:description"',
            'name="twitter:image"',
        ):
            assert tag in text, f"{wf}: missing {tag}"

        # AdSense head snippet
        head = text.split("</head>", 1)[0]
        assert '<meta name="google-adsense-account"' in head, f"{wf}: missing google-adsense-account"
        assert "adsbygoogle.js?client=" in head, f"{wf}: missing adsbygoogle.js"

        # Native Brevo subscribe box
        assert 'id="subscribe"' in text, f"{wf}: missing subscribe section"
        assert "sibforms.com/serve/" in text, f"{wf}: missing Brevo form action"
        assert 'name="EMAIL"' in text, f"{wf}: missing EMAIL input"

        # Swiss/Editorial mobile + external stylesheet & zero emojis & zero "Ranked #"
        assert '<link rel="stylesheet" href="assets/style.css?v=' in text, f"{wf}: missing external stylesheet"
        assert "<style>" not in text, f"{wf}: inline <style> found"
        assert "viewport-fit=cover" in text, f"{wf}: missing viewport-fit=cover"
        assert not emoji_re.search(text), f"{wf}: emoji found in rendered HTML"
        assert "Ranked #" not in text, f"{wf}: 'Ranked #' boilerplate found"

        # Masthead and footer link to weekly.html
        header = text.split("<header", 1)[1].split("</header>", 1)[0]
        footer = text.split("<footer", 1)[1].split("</footer>", 1)[0]
        assert 'href="weekly.html"' in header, f"{wf}: masthead missing href=\"weekly.html\""
        assert 'href="weekly.html"' in footer, f"{wf}: footer missing href=\"weekly.html\""

    # docs/weekly.html archive hub checks
    wi_text = weekly_index.read_text(encoding="utf-8")
    assert len(re.findall(r"<h1\b[^>]*>.*?</h1>", wi_text, flags=re.S)) == 1
    assert "viewport-fit=cover" in wi_text
    assert '<link rel="stylesheet" href="assets/style.css?v=' in wi_text
    assert "<style>" not in wi_text
    assert not emoji_re.search(wi_text)
    for wf in expected_weeks:
        assert f'href="{wf}"' in wi_text, f"weekly.html missing link to {wf}"
    assert "weekly-2026-W45.html" not in wi_text

    # docs/index.html links to latest weekly synthesis and weekly.html
    latest_week_file = sorted(p.name for p in repo_docs.glob("weekly-2026-*.html"))[-1]
    index_text = (repo_docs / "index.html").read_text(encoding="utf-8")
    assert 'href="weekly.html"' in index_text, "index.html missing href=\"weekly.html\""
    assert f'href="{latest_week_file}"' in index_text, f"index.html missing href=\"{latest_week_file}\""

    # docs/sitemap.xml valid XML and includes weekly.html + W46/W47/W48 (excludes W45)
    sitemap_root = ET.fromstring((repo_docs / "sitemap.xml").read_text(encoding="utf-8"))
    locs = [el.text for el in sitemap_root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    assert "https://jabi.io/weekly.html" in locs
    for wf in expected_weeks:
        assert f"https://jabi.io/{wf}" in locs, f"sitemap.xml missing https://jabi.io/{wf}"
    assert "https://jabi.io/weekly-2026-W45.html" not in locs


def test_load_evergreen_guides_from_content_markdown():
    from genai_agent.guides import EVERGREEN_GUIDES, load_evergreen_guides

    expected_slugs = [
        "guide-agent-harness-engineering",
        "guide-llm-inference-quantization",
        "guide-rag-context-engineering",
        "guide-llm-evaluation-benchmarks",
        "guide-cascaded-model-routing",
        "guide-mcp-server-security",
        "guide-prompt-caching-prefix-reuse",
        "guide-structured-outputs-decoding",
        "guide-vllm-sglang-serving",
        "guide-multi-agent-orchestration",
        "guide-llm-observability-tracing",
        "guide-post-training-lora-rlvr",
        "guide-agent-memory-architectures",
        "guide-multimodal-document-pipelines",
        "guide-llama-cpp-apple-silicon-agents",
        "guide-muse-glimmer-llama-cpp-pi-agent",
        "guide-mac-mini-omlx-pi-hermes-telegram",
    ]
    valid_tracks = {
        "Agents & Security",
        "Inference & Serving",
        "Retrieval & Decoding",
        "Evals & Training",
    }

    guides = load_evergreen_guides()
    assert len(guides) == 17
    assert len(EVERGREEN_GUIDES) == 17
    assert [g["order"] for g in guides] == list(range(1, 18))
    assert [g["slug"] for g in guides] == expected_slugs

    for guide in guides:
        assert guide["title"]
        assert guide["subtitle"]
        assert guide["kicker"]
        assert guide["track"] in valid_tracks, f"{guide['slug']}: unexpected track {guide['track']!r}"
        assert guide["reading_time"]
        assert guide["updated_at"]
        assert guide["description"]
        assert isinstance(guide["keywords"], list) and len(guide["keywords"]) >= 3
        assert isinstance(guide["sections"], list) and len(guide["sections"]) >= 3
        assert guide["body_markdown"].strip()


def test_load_evergreen_guides_custom_tmp_dir(tmp_path: Path):
    from genai_agent.guides import load_evergreen_guides

    # Non-existent directory returns empty list cleanly
    assert load_evergreen_guides(tmp_path / "does-not-exist") == []

    # Write two out-of-order custom Markdown frontmatter files
    (tmp_path / "z-second.md").write_text(
        "---\n"
        "slug: guide-custom-second\n"
        "order: 2\n"
        'title: "Second Custom Guide"\n'
        "subtitle: 'Deterministic parsing check'\n"
        "kicker: SYSTEMS NOTE\n"
        "track: Inference & Serving\n"
        "reading_time: 6 min read\n"
        "updated_at: 2026-11-28\n"
        "description: Second guide meta description.\n"
        "keywords: [kv-cache, vllm, quantization]\n"
        "---\n\n"
        "## Architecture Overview\n\n"
        "First paragraph explaining paged attention.\n\n"
        "Second paragraph covering continuous batching.\n\n"
        "## Failure Modes\n\n"
        "- Watch for memory fragmentation under mixed prefill workloads.\n",
        encoding="utf-8",
    )
    (tmp_path / "a-first.md").write_text(
        "---\n"
        "order: 1\n"
        "title: First Custom Guide\n"
        "description: Fallback subtitle from description.\n"
        "keywords: mcp, sandboxing, oauth\n"
        "---\n\n"
        "## Scope\n\n"
        "Minimal frontmatter should default slug to file stem and updated_at cleanly.\n",
        encoding="utf-8",
    )

    loaded = load_evergreen_guides(tmp_path)
    assert len(loaded) == 2

    first, second = loaded
    assert first["order"] == 1
    assert first["slug"] == "a-first"
    assert first["title"] == "First Custom Guide"
    assert first["subtitle"] == "Fallback subtitle from description."
    assert first["kicker"] == "ENGINEERING GUIDE"
    assert first["track"] == "ENGINEERING GUIDE"
    assert first["reading_time"] == "4 min read"
    assert first["keywords"] == ["mcp", "sandboxing", "oauth"]
    assert first["sections"] == [
        ("Scope", ["Minimal frontmatter should default slug to file stem and updated_at cleanly."])
    ]

    assert second["order"] == 2
    assert second["slug"] == "guide-custom-second"
    assert second["title"] == "Second Custom Guide"
    assert second["subtitle"] == "Deterministic parsing check"
    assert second["kicker"] == "SYSTEMS NOTE"
    assert second["track"] == "Inference & Serving"
    assert second["reading_time"] == "6 min read"
    assert second["updated_at"] == "2026-11-28"
    assert second["keywords"] == ["kv-cache", "vllm", "quantization"]
    assert len(second["sections"]) == 2
    assert second["sections"][0][0] == "Architecture Overview"
    assert len(second["sections"][0][1]) == 2
    assert second["sections"][1][0] == "Failure Modes"


def test_published_docs_evergreen_guides_integrity():
    import html as html_mod
    import json
    import re
    import xml.etree.ElementTree as ET

    repo_docs = Path(__file__).resolve().parent.parent / "docs"
    if not repo_docs.exists():
        return

    emoji_re = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\u2600-\u26FF"
        "\u2700-\u27BF"
        "\uFE0F"
        "]"
    )
    expected_guides = (
        "guide-agent-harness-engineering.html",
        "guide-llm-inference-quantization.html",
        "guide-rag-context-engineering.html",
        "guide-llm-evaluation-benchmarks.html",
        "guide-cascaded-model-routing.html",
        "guide-mcp-server-security.html",
        "guide-prompt-caching-prefix-reuse.html",
        "guide-structured-outputs-decoding.html",
        "guide-vllm-sglang-serving.html",
        "guide-multi-agent-orchestration.html",
        "guide-llm-observability-tracing.html",
        "guide-post-training-lora-rlvr.html",
        "guide-agent-memory-architectures.html",
        "guide-multimodal-document-pipelines.html",
        "guide-llama-cpp-apple-silicon-agents.html",
        "guide-muse-glimmer-llama-cpp-pi-agent.html",
        "guide-mac-mini-omlx-pi-hermes-telegram.html",
    )
    new_guides = {
        "guide-multi-agent-orchestration.html",
        "guide-llm-observability-tracing.html",
        "guide-post-training-lora-rlvr.html",
        "guide-agent-memory-architectures.html",
        "guide-multimodal-document-pipelines.html",
        "guide-llama-cpp-apple-silicon-agents.html",
        "guide-muse-glimmer-llama-cpp-pi-agent.html",
        "guide-mac-mini-omlx-pi-hermes-telegram.html",
    }

    guides_hub = repo_docs / "guides.html"
    assert guides_hub.exists(), "docs/guides.html missing"
    hub_text = guides_hub.read_text(encoding="utf-8")
    assert not emoji_re.search(hub_text), "Emoji found in docs/guides.html"

    sitemap_root = ET.fromstring((repo_docs / "sitemap.xml").read_text(encoding="utf-8"))
    sitemap_locs = {el.text for el in sitemap_root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}

    for guide_file in expected_guides:
        path = repo_docs / guide_file
        assert path.exists(), f"Missing published guide docs/{guide_file}"
        text = path.read_text(encoding="utf-8")

        # Exactly 1 <h1>
        h1s = re.findall(r"<h1\b[^>]*>.*?</h1>", text, flags=re.S)
        assert len(h1s) == 1, f"{guide_file}: expected 1 <h1>, found {len(h1s)}"

        # <title> <= 68 chars
        m_title = re.search(r"<title>(.*?)</title>", text, flags=re.S)
        assert m_title, f"{guide_file}: missing <title>"
        title_str = html_mod.unescape(m_title.group(1).strip())
        assert len(title_str) <= 68, f"{guide_file}: <title> exceeds 68 chars ({len(title_str)}): {title_str!r}"

        # Valid TechArticle + BreadcrumbList JSON-LD
        ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, flags=re.S)
        assert ld_blocks, f"{guide_file}: missing JSON-LD"
        ld_types: list[str] = []
        for raw_ld in ld_blocks:
            parsed = json.loads(raw_ld)
            for node in parsed.get("@graph", [parsed]):
                if isinstance(node, dict) and "@type" in node:
                    ld_types.append(node["@type"])
        assert "TechArticle" in ld_types and "BreadcrumbList" in ld_types, f"{guide_file}: JSON-LD types={ld_types}"

        # Zero emojis
        assert not emoji_re.search(text), f"Emoji found in docs/{guide_file}"

        # >= 840 words in <article> (and >= 1,150 words for the 5 new guides)
        body = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.S)
        body = re.sub(r"<script[^>]*>.*?</script>", " ", body, flags=re.S)
        article = body.split("<article", 1)[1].split("</article>", 1)[0]
        word_count = len(re.sub(r"<[^>]+>", " ", article).split())
        min_words = 1150 if guide_file in new_guides else 840
        assert word_count >= min_words, f"docs/{guide_file} has only {word_count} words (< {min_words})"

        # Zero raw LaTeX leaks ($K$, $V$, $-\infty$)
        for raw_latex in ("$K$", "$V$", "$-\\infty$", "$\\infty$"):
            assert raw_latex not in article, f"Raw LaTeX {raw_latex!r} leaked in docs/{guide_file}"

        # Linked in docs/guides.html and listed in docs/sitemap.xml
        assert f'href="{guide_file}"' in hub_text, f"docs/guides.html missing link to {guide_file}"
        assert f"https://jabi.io/{guide_file}" in sitemap_locs, f"docs/sitemap.xml missing https://jabi.io/{guide_file}"


def test_share_and_cite_bar_on_guides_and_weekly_pages():
    import re

    repo_docs = Path(__file__).resolve().parent.parent / "docs"
    if not repo_docs.exists():
        return

    guide_pages = sorted(p.name for p in repo_docs.glob("guide-*.html"))
    weekly_pages = sorted(p.name for p in repo_docs.glob("weekly-2026-*.html"))
    assert len(guide_pages) == 17, f"Expected 17 guide pages, found {len(guide_pages)}"
    assert len(weekly_pages) >= 6, f"Expected at least 6 weekly pages, found {len(weekly_pages)}"

    share_link_re = re.compile(r'<a\s+class="share-link"\s+([^>]+)>')
    for page_name in guide_pages + weekly_pages:
        text = (repo_docs / page_name).read_text(encoding="utf-8")
        assert '<div class="share-bar"' in text, f"{page_name} missing share-bar"
        assert "https://x.com/intent/tweet?" in text, f"{page_name} missing X share intent"
        assert "https://news.ycombinator.com/submitlink?" in text, f"{page_name} missing HN submit link"
        assert "https://www.linkedin.com/sharing/share-offsite/?" in text, f"{page_name} missing LinkedIn share link"
        assert 'onclick="copyShareUrl(this)"' in text, f"{page_name} missing copyShareUrl button"
        assert f'data-copy-url="https://jabi.io/{page_name}"' in text, f"{page_name} copy URL mismatch"

        links = share_link_re.findall(text)
        assert len(links) == 3, f"{page_name}: expected 3 share-link anchors, found {len(links)}"
        for attrs in links:
            assert 'target="_blank"' in attrs, f"{page_name}: share-link missing target=_blank: {attrs}"
            assert 'rel="noopener noreferrer"' in attrs, f"{page_name}: share-link missing rel=noopener noreferrer: {attrs}"

    for utility_page in ("contact.html", "privacy.html", "terms.html"):
        text = (repo_docs / utility_page).read_text(encoding="utf-8")
        assert '<div class="share-bar"' not in text, f"{utility_page} must not render share-bar"
        assert 'onclick="copyShareUrl(this)"' not in text, f"{utility_page} must not render copyShareUrl button"


def test_weekly_rss_feed_xml_and_head_autodiscovery():
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime

    repo_docs = Path(__file__).resolve().parent.parent / "docs"
    if not repo_docs.exists():
        return

    feed_path = repo_docs / "weekly-feed.xml"
    assert feed_path.exists(), "docs/weekly-feed.xml missing"
    xml_text = feed_path.read_text(encoding="utf-8")

    root = ET.fromstring(xml_text)
    assert root.tag == "rss"
    assert root.attrib.get("version") == "2.0"

    channel = root.find("channel")
    assert channel is not None
    atom_ns = "{http://www.w3.org/2005/Atom}"
    self_link = channel.find(f"{atom_ns}link")
    assert self_link is not None, "weekly-feed.xml missing <atom:link rel='self'>"
    assert self_link.attrib.get("rel") == "self"
    assert self_link.attrib.get("type") == "application/rss+xml"
    assert self_link.attrib.get("href") == "https://jabi.io/weekly-feed.xml"

    items = channel.findall("item")
    expected_links = [
        f"https://jabi.io/{p.name}"
        for p in sorted(repo_docs.glob("weekly-2026-*.html"), reverse=True)
    ]
    actual_links = [item.findtext("link") for item in items]
    assert actual_links == expected_links, f"Unexpected weekly-feed.xml items: {actual_links}"

    for item in items:
        assert item.findtext("title")
        assert item.findtext("description")
        guid = item.find("guid")
        assert guid is not None and guid.attrib.get("isPermaLink") == "true"
        pub_date_raw = (item.findtext("pubDate") or "").strip()
        assert pub_date_raw, "Missing <pubDate> in weekly-feed.xml item"
        parsed_dt = parsedate_to_datetime(pub_date_raw)
        assert parsed_dt.tzinfo is not None, f"pubDate missing timezone: {pub_date_raw}"

    expected_head_link = (
        '<link rel="alternate" type="application/rss+xml" '
        'title="The GenAI Briefing — Weekly Synthesis (jabi.io)" '
        'href="https://jabi.io/weekly-feed.xml">'
    )
    for page_name in ("index.html", "weekly.html", "weekly-2026-W48.html", "guide-agent-harness-engineering.html"):
        head = (repo_docs / page_name).read_text(encoding="utf-8").split("</head>", 1)[0]
        assert expected_head_link in head, f"{page_name} <head> missing weekly-feed.xml autodiscovery link"


def test_format_guide_teaser_all_evergreen_guides():
    import re
    from genai_agent.guides import EVERGREEN_GUIDES, format_guide_teaser

    emoji_re = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\u2600-\u26FF"
        "\u2700-\u27BF"
        "\uFE0F"
        "]"
    )
    assert len(EVERGREEN_GUIDES) == 17

    for guide in EVERGREEN_GUIDES:
        teaser = format_guide_teaser(guide)
        words = teaser.split()
        slug = guide["slug"]
        assert 80 <= len(words) <= 180, f"{slug}: teaser word count {len(words)} outside [80, 180]"
        assert not emoji_re.search(teaser), f"{slug}: emoji found in teaser"
        assert guide["title"] in teaser, f"{slug}: title missing from teaser"
        bullet_lines = [line for line in teaser.splitlines() if line.startswith("- ")]
        assert len(bullet_lines) == 3, f"{slug}: expected 3 section bullets, found {len(bullet_lines)}"
        assert f"https://jabi.io/{slug}.html" in teaser, f"{slug}: canonical URL missing from teaser"


def test_guides_ux_features_and_adsense_safety(tmp_path: Path, monkeypatch):
    import re
    from genai_agent.guides import load_evergreen_guides

    monkeypatch.setenv("GOOGLE_ADSENSE_CLIENT_ID", "ca-pub-1234567890123456")
    monkeypatch.setenv("GOOGLE_ADSENSE_SLOT_ID", "1234567890")

    md = (
        "# Generative AI Technical Briefing — 2026-12-02\n\n"
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Test Frontier Paper](https://arxiv.org/abs/2612.00001)\n"
        "**Research** (arXiv) · 120 pts · *2026-12-02*\n"
        "- Rigorous architectural evaluation of test-time compute scaling.\n"
    )
    docs_dir = tmp_path / "docs"
    save_markdown_digest(md, tmp_path / "digests", timestamp=datetime(2026, 12, 2, 9, 0), docs_dir=docs_dir)

    guides = load_evergreen_guides()
    assert len(guides) == 17

    # 1. Track filter pills & data-track attributes on guides.html
    gi_html = (docs_dir / "guides.html").read_text(encoding="utf-8")
    assert 'data-track-pill="all"' in gi_html
    assert "All (17)</button>" in gi_html
    for track_name in (
        "Agents &amp; Security",
        "Inference &amp; Serving",
        "Retrieval &amp; Decoding",
        "Evals &amp; Training",
    ):
        assert f'data-track-pill="{track_name}"' in gi_html, f"guides.html missing pill for {track_name}"
    data_tracks = re.findall(r'class="guide-card"\s+data-track="([^"]+)"', gi_html)
    assert len(data_tracks) == 17, f"Expected 17 guide cards with data-track, found {len(data_tracks)}"

    # 2. Front Page #guides capped at 6 unique guides + ALL 17 GUIDES link
    index_html = (docs_dir / "index.html").read_text(encoding="utf-8")
    sec5 = index_html.split('id="guides"', 1)[1].split("</section>", 1)[0]
    sec5_links = set(re.findall(r'href="(guide-[^"]+\.html)"', sec5))
    assert len(sec5_links) == 6, f"Expected 6 curated guides in #guides, found {len(sec5_links)}"
    assert "ALL 17 GUIDES" in sec5 and 'href="guides.html"' in sec5

    # 3. Per-guide UX features: TOC + anchors, Related Guides (<= 4), Prev/Next nav,
    #    code-block-wrap + Copy, table-scroll, zero raw LaTeX, reading-progress bar, and 1 AdSense slot
    guides_with_code = {
        "guide-multi-agent-orchestration.html",
        "guide-llm-observability-tracing.html",
        "guide-post-training-lora-rlvr.html",
        "guide-agent-memory-architectures.html",
        "guide-multimodal-document-pipelines.html",
        "guide-llama-cpp-apple-silicon-agents.html",
        "guide-muse-glimmer-llama-cpp-pi-agent.html",
        "guide-mac-mini-omlx-pi-hermes-telegram.html",
    }
    for g in guides:
        fname = f"{g['slug']}.html"
        html = (docs_dir / fname).read_text(encoding="utf-8")
        body = html.split("<body", 1)[1]
        article = body.split("<article", 1)[1].split("</article>", 1)[0]

        # Reading progress bar
        assert 'id="reading-progress"' in body, f"{fname} missing #reading-progress"

        # On-page TOC + matching <h2 id="..."> anchors
        m_toc = re.search(r'<nav class="guide-toc"[^>]*>(.*?)</nav>', body, flags=re.S)
        assert m_toc, f"{fname} missing .guide-toc"
        toc_hrefs = re.findall(r'href="#([^"]+)"', m_toc.group(1))
        h2_ids = re.findall(r'<h2\s+id="([^"]+)"', article)
        assert len(toc_hrefs) >= 3, f"{fname}: TOC has fewer than 3 entries"
        assert toc_hrefs == h2_ids, f"{fname}: TOC hrefs {toc_hrefs} != h2 ids {h2_ids}"

        # Smart Related Guides capped at 4 (not dumping all 13)
        assert "Related Engineering Guides" in body, f"{fname} missing Related Engineering Guides"
        rel_sec = body.split("Related Engineering Guides", 1)[1].split("</section>", 1)[0]
        rel_links = re.findall(r'href="(guide-[^"]+\.html)"', rel_sec)
        assert 1 <= len(rel_links) <= 4, f"{fname}: expected 1..4 related guides, got {len(rel_links)}"
        assert fname not in rel_links, f"{fname}: related guides must not link to self"

        # Prev/Next .weekly-nav bar
        m_nav = re.search(r'<nav class="weekly-nav"[^>]*>(.*?)</nav>', body, flags=re.S)
        assert m_nav, f"{fname} missing .weekly-nav"
        assert "All 17 Guides" in m_nav.group(1)
        if g["order"] == 1:
            assert "Start of Series" in m_nav.group(1)
        elif g["order"] == 17:
            assert "End of Series" in m_nav.group(1)
        else:
            nav_guide_links = re.findall(r'href="(guide-[^"]+\.html)"', m_nav.group(1))
            assert len(nav_guide_links) == 2, f"{fname}: middle guide should have both prev and next links"

        # Code block wrapper + Copy button on guides with fenced code blocks
        if fname in guides_with_code:
            assert '<div class="code-block-wrap">' in article, f"{fname} missing .code-block-wrap"
            assert 'onclick="copyCodeBlock(this)"' in article, f"{fname} missing Copy button"
            assert "<pre><code" in article, f"{fname} missing <pre><code>"

        # Table scroll wrapper around every <table>
        table_count = len(re.findall(r"<table\b", article))
        scroll_count = len(re.findall(r'<div class="table-scroll">\s*<table\b', article))
        assert table_count == scroll_count, f"{fname}: {table_count} tables vs {scroll_count} .table-scroll wrappers"

        # Zero raw LaTeX leaks ($K$, $V$, $-\infty$)
        for raw_latex in ("$K$", "$V$", "$-\\infty$", "$\\infty$"):
            assert raw_latex not in article, f"{fname}: raw LaTeX {raw_latex!r} leaked"

        # AdSense safety: exactly 1 editorial-ad-slot per guide page
        ad_slots = re.findall(r'class="editorial-ad-slot"', body)
        assert len(ad_slots) == 1, f"{fname}: expected exactly 1 editorial-ad-slot, found {len(ad_slots)}"

    # Legal/utility pages must have zero ad slots
    for legal_page in ("contact.html", "terms.html", "privacy.html"):
        legal_html = (docs_dir / legal_page).read_text(encoding="utf-8")
        assert "editorial-ad-slot" not in legal_html.split("<body", 1)[1], f"{legal_page} must have 0 ad slots"
        assert '<ins class="adsbygoogle"' not in legal_html, f"{legal_page} must have 0 adsbygoogle <ins>"


def test_hn_ai_relevance_filter_and_collector(monkeypatch):
    from genai_agent.collectors import community
    from genai_agent.collectors.community import fetch_hacker_news_ai, is_ai_relevant_title

    # Off-topic Ask HN / Tell HN / general lifestyle titles must be rejected
    offtopic_titles = [
        "Ask HN: Who is hiring? (December 2026)",
        "Ask HN: Who wants to be hired? (December 2026)",
        "Tell HN: I am burnt out after 10 years in software",
        "Ask HN: Freelancer? Seeking freelancer? (December 2026)",
        "Ask HN: Best mortgage rates for first-time buyers",
        "Senate votes on new regional transit bill",
        "",
    ]
    for title in offtopic_titles:
        assert not is_ai_relevant_title(title), f"Off-topic title should be rejected: {title!r}"

    # Genuine AI engineering titles must be retained
    ai_titles = [
        "Show HN: Local LLM Inference Engine in Rust",
        "DeepSeek-R1: Incentivizing Reasoning Capability in LLMs via RL",
        "Ask HN: How are you evaluating coding agents in production?",
        "vLLM and SGLang FP8 KV-Cache Quantization Benchmarks",
        "MCP Server Sandboxing and OAuth Scoping Patterns",
    ]
    for title in ai_titles:
        assert is_ai_relevant_title(title), f"AI engineering title should be retained: {title!r}"

    # Verify fetch_hacker_news_ai filters out high-point off-topic HN hits and retains AI hits
    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "hits": [
                    {
                        "title": "Ask HN: Who is hiring? (December 2026)",
                        "url": "",
                        "objectID": "900001",
                        "points": 950,
                        "num_comments": 420,
                        "created_at": "2026-12-08T10:00:00Z",
                    },
                    {
                        "title": "Tell HN: Dealing with burnout as a senior engineer",
                        "url": "",
                        "objectID": "900002",
                        "points": 780,
                        "num_comments": 310,
                        "created_at": "2026-12-08T11:00:00Z",
                    },
                    {
                        "title": "Show HN: Zero-Copy KV Cache Engine for vLLM",
                        "url": "https://example.com/kv-cache-engine",
                        "objectID": "900003",
                        "points": 410,
                        "num_comments": 95,
                        "created_at": "2026-12-08T12:00:00Z",
                    },
                ]
            }

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, *a, **kw):
            return _FakeResp()

    monkeypatch.setattr(community.httpx, "Client", _FakeClient)
    items = fetch_hacker_news_ai(days=2, limit=5)
    assert len(items) == 1
    assert items[0].title == "Show HN: Zero-Copy KV Cache Engine for vLLM"
    assert items[0].url == "https://example.com/kv-cache-engine"


def test_parse_top10_balanced_nested_parens_and_nonblank_summary_fallback():
    import re
    from genai_agent.notifiers.markdown_store import _parse_top10_items, _render_top10_ledger_html

    md = (
        "## Top 10 Ranked Briefing\n\n"
        "### 1. [Evaluating Prompt Caching in Production](https://simonwillison.net/2026/Dec/8/prompt-caching/)\n"
        "**Engineering** (Simon Willison (AI)) · 240 pts · *2026-12-08*\n"
        "- Detailed measurements of prefix cache hit rates across multi-turn agent sessions.\n\n"
        "### 2. [Minimal Speculative Decoding Kernel](https://example.com/spec-decode)\n"
        "**Research** (arXiv) · 180 pts · *2026-12-08*\n"
    )
    items = _parse_top10_items(md)
    assert len(items) == 2
    assert items[0]["source"] == "Simon Willison (AI)"
    assert items[1]["summary"] == ""

    rendered = _render_top10_ledger_html(items, allow_network=False)
    assert "Simon Willison (AI)" in rendered
    summaries = re.findall(r'<p class="briefing-summary">(.*?)</p>', rendered, flags=re.S)
    assert len(summaries) == 2
    for s in summaries:
        assert s.strip(), "briefing-summary must never be blank"
    assert "Research item from arXiv (example.com)" in summaries[1]


def test_published_docs_adsense_remediation_invariants():
    import json
    import re
    import xml.etree.ElementTree as ET

    repo_root = Path(__file__).resolve().parent.parent
    repo_docs = repo_root / "docs"
    weekly_dir = repo_root / "digests" / "weekly"
    if not repo_docs.exists():
        return

    emoji_re = re.compile(
        "["
        "\U0001F300-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\u2600-\u26FF"
        "\u2700-\u27BF"
        "\uFE0F"
        "]"
    )

    # 1. External CSS exists with core typography rules, and ZERO inline <style> blocks across all docs/*.html
    css_path = repo_docs / "assets" / "style.css"
    assert css_path.exists(), "docs/assets/style.css missing"
    css_text = css_path.read_text(encoding="utf-8")
    assert "max-width: 66ch;" in css_text
    assert "font-size: 16px;" in css_text

    html_files = sorted(p for p in repo_docs.glob("*.html") if p.name != "google1d91ff2686f20108.html")
    assert html_files

    def _is_adsense_allowed(name: str) -> bool:
        return (
            name in ("index.html", "guides.html", "weekly.html")
            or name.startswith("guide-")
            or re.match(r"^weekly-\d{4}-W\d{2}\.html$", name) is not None
        )

    adsense_pages: list[str] = []
    for p in html_files:
        name = p.name
        text = p.read_text(encoding="utf-8")
        assert "<style" not in text, f"{name} must not contain inline <style>"
        assert '<link rel="stylesheet" href="assets/style.css?v=' in text, f"{name} missing external stylesheet link"

        # Strict AdSense allowlist
        has_adsense = ("adsbygoogle.js" in text) or ("google-adsense-account" in text)
        if _is_adsense_allowed(name):
            assert has_adsense, f"Allowed editorial page {name} missing AdSense head tags"
            adsense_pages.append(name)
        else:
            assert not has_adsense, f"Non-allowlisted page {name} must not carry AdSense tags"
            assert '<ins class="adsbygoogle"' not in text, f"{name} must not render adsbygoogle <ins>"

        # noindex, follow on all daily and directory pages
        if re.match(r"^\d{4}-\d{2}-\d{2}\.html$", name) or name in ("podcasts.html", "tech-talks.html"):
            assert '<meta name="robots" content="noindex, follow">' in text, f"{name} missing noindex, follow"

        # Editorial byline & TechArticle author.name on all guide-*.html and weekly-YYYY-WNN.html
        if name.startswith("guide-") or re.match(r"^weekly-\d{4}-W\d{2}\.html$", name):
            assert "By The GenAI Briefing Editorial Team" in text, f"{name} missing editorial byline"
            ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, flags=re.S)
            tech_nodes = []
            for raw_ld in ld_blocks:
                parsed = json.loads(raw_ld)
                for node in parsed.get("@graph", [parsed]):
                    if isinstance(node, dict) and node.get("@type") == "TechArticle":
                        tech_nodes.append(node)
            assert tech_nodes, f"{name} missing TechArticle JSON-LD"
            assert any(
                isinstance(n.get("author"), dict) and n["author"].get("name") == "The GenAI Briefing Editorial Team"
                for n in tech_nodes
            ), f"{name} TechArticle author.name mismatch"

        # Zero blank briefing-summary paragraphs anywhere
        for m in re.finditer(r'<p class="briefing-summary">(.*?)</p>', text, flags=re.S):
            assert m.group(1).strip(), f"{name} contains blank .briefing-summary"

    expected_guide_count = len(list(repo_docs.glob("guide-*.html")))
    expected_weekly_count = len(list(repo_docs.glob("weekly-2026-*.html")))
    expected_adsense_count = 3 + expected_guide_count + expected_weekly_count
    assert expected_guide_count == 17, f"Expected 17 guides, found {expected_guide_count}"
    assert len(adsense_pages) == expected_adsense_count, (
        f"Expected {expected_adsense_count} AdSense-allowlisted pages, found {len(adsense_pages)}"
    )

    # 2. Homepage external link budget (< 35) and zero external links in #archive
    index_text = (repo_docs / "index.html").read_text(encoding="utf-8")
    index_body = index_text.split("<body", 1)[1]
    body_ext = [u for u in re.findall(r'href="(https?://[^"]+)"', index_body) if not u.startswith("https://jabi.io")]
    assert len(body_ext) < 35, f"index.html body has {len(body_ext)} external links (>= 35)"
    archive_sec = index_text.split('id="archive"', 1)[1].split("</section>", 1)[0]
    assert not re.findall(r'href="https?://', archive_sec), "index.html #archive must have zero external links"

    # 3. Strict docs/sitemap.xml allowlist (zero daily/directory/legal URLs)
    sitemap_root = ET.fromstring((repo_docs / "sitemap.xml").read_text(encoding="utf-8"))
    locs = [el.text for el in sitemap_root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    expected_sitemap_count = expected_adsense_count + 2  # + about.html, faq.html
    assert len(locs) == expected_sitemap_count, (
        f"Expected {expected_sitemap_count} URLs in docs/sitemap.xml, found {len(locs)}"
    )
    assert len(locs) == len(set(locs)), "docs/sitemap.xml has duplicate URLs"
    for loc in locs:
        assert not re.search(r"/\d{4}-\d{2}-\d{2}\.html$", loc), f"Daily URL leaked into sitemap.xml: {loc}"
        for forbidden in ("/podcasts.html", "/tech-talks.html", "/contact.html", "/terms.html", "/privacy.html"):
            assert not loc.endswith(forbidden), f"Forbidden URL leaked into sitemap.xml: {loc}"

    # 4. Weekly essays (2026-W46..2026-W49): present, 500-800 words each, zero emojis, zero "Ranked #" in HTML
    for week_id in ("2026-W46", "2026-W47", "2026-W48", "2026-W49"):
        essay_path = weekly_dir / f"{week_id}.md"
        assert essay_path.exists(), f"Missing weekly essay {essay_path}"
        essay_text = essay_path.read_text(encoding="utf-8")
        wc = len(essay_text.split())
        assert 500 <= wc <= 800, f"{essay_path.name} word count {wc} outside [500, 800]"
        assert not emoji_re.search(essay_text), f"Emoji found in {essay_path.name}"

        weekly_html = (repo_docs / f"weekly-{week_id}.html").read_text(encoding="utf-8")
        assert "Ranked #" not in weekly_html, f"weekly-{week_id}.html contains 'Ranked #' filler"















def test_extract_x_section_ignores_executive_summary_heading():
    """'X' must not match the letter x inside 'Executive Summary' (regression: stale fallback tweets)."""
    from genai_agent.notifiers.markdown_store import _extract_section_markdown, _parse_bullet_notes

    md = (
        "# Digest\n\n"
        "## Executive Summary\n\n- Summary line.\n\n"
        "## Researcher Threads on X\n\n"
        "- **[Fresh thread](https://twitter.com/someone/status/1)** — *X.com (@someone)* (10 pts) · *2026-12-11*\n"
        "  - Desc.\n\n"
        "## Audio & Podcasts\n\n- **[Ep](https://example.com/ep)** — *Show*\n"
    )
    x_md = _extract_section_markdown(md, "X")
    notes = _parse_bullet_notes(x_md, kind="x")
    assert [n["url"] for n in notes] == ["https://twitter.com/someone/status/1"]
    assert "Ep" in _extract_section_markdown(md, "Podcast")
