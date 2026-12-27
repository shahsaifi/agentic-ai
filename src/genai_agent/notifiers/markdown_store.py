from __future__ import annotations

import hashlib
import html
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import quote, quote_plus, urlparse

import markdown

from genai_agent.collectors.community import is_ai_relevant_title
from genai_agent.collectors.podcasts import FEATURED_PODCAST_SHOWS, fetch_detailed_podcast_hub
from genai_agent.collectors.social_x import CURATED_FALLBACK_X_THREADS
from genai_agent.collectors.tech_talks import (
    CURATED_FALLBACK_TECH_TALKS,
    fetch_detailed_tech_talks_hub,
)
from genai_agent.guides import EVERGREEN_GUIDES
from genai_agent.weekly import build_weekly_reports

EDITORIAL_STYLESHEET_CSS = """/* Default: Warm Archival Paper (FT / Anthropic / Stripe Press inspired) */
:root, [data-theme="sage"] {
  --bg: #F6F4EF;
  --surface: #FDFCF9;
  --surface-alt: #EFECE5;
  --ink: #121211;
  --ink-secondary: #2B2926;
  --ink-muted: #6B6860;
  --border: #DCD7CC;
  --border-strong: #121211;
  --accent: #9E2A2B;
  --accent-hover: #7A1C1D;
  --link: #1D4ED8;
  --font-serif: 'Newsreader', Georgia, serif;
  --font-display: 'Instrument Serif', 'Newsreader', Georgia, serif;
  --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  --font-mono: 'JetBrains Mono', monospace;
  --base-size: 17px;
}

[data-theme="sepia"] {
  --bg: #F2E9D8;
  --surface: #F9F3E6;
  --surface-alt: #E8DEC8;
  --ink: #221B15;
  --ink-secondary: #382E26;
  --ink-muted: #6E5F52;
  --border: #D5C7B0;
  --border-strong: #221B15;
  --accent: #8C2D19;
  --accent-hover: #692010;
  --link: #0F5257;
}

[data-theme="dark"] {
  --bg: #111214;
  --surface: #18191C;
  --surface-alt: #202226;
  --ink: #F2F0EA;
  --ink-secondary: #D0CDC4;
  --ink-muted: #8A877F;
  --border: #2B2D31;
  --border-strong: #F2F0EA;
  --accent: #E07A5F;
  --accent-hover: #F29C85;
  --link: #7AA2F7;
}

* {
  box-sizing: border-box;
  -webkit-tap-highlight-color: transparent;
}
html {
  font-size: var(--base-size);
  scroll-behavior: smooth;
  -webkit-text-size-adjust: 100%;
  text-size-adjust: 100%;
  overflow-x: hidden;
}
body {
  font-family: var(--font-serif);
  background-color: var(--bg);
  color: var(--ink);
  line-height: 1.72;
  margin: 0;
  padding:
    env(safe-area-inset-top, 0px)
    max(20px, env(safe-area-inset-right, 20px))
    calc(72px + env(safe-area-inset-bottom, 0px))
    max(20px, env(safe-area-inset-left, 20px));
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
  overflow-x: hidden;
  overflow-wrap: break-word;
  word-break: break-word;
}

.page-wrap {
  max-width: 900px;
  margin: 0 auto;
  width: 100%;
}

/* Editorial Masthead */
.masthead {
  padding-top: 20px;
  margin-bottom: 32px;
}
.masthead-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 0.72rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--ink-muted);
}
.controls {
  display: inline-flex;
  align-items: center;
  gap: 12px;
}
.ctrl-btn {
  background: none;
  border: none;
  padding: 2px 4px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  cursor: pointer;
}
.ctrl-btn:hover, .ctrl-btn.active {
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 4px;
  font-weight: 600;
}

.masthead-title-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 16px;
  padding: 22px 0 18px;
  border-bottom: 2px solid var(--border-strong);
}
.masthead-title {
  font-family: var(--font-display);
  font-size: 3.1rem;
  font-weight: 400;
  line-height: 1;
  letter-spacing: -0.02em;
  margin: 0;
}
.masthead-title a {
  color: var(--ink);
  text-decoration: none;
}
.masthead-sub {
  font-family: var(--font-sans);
  font-size: 0.85rem;
  color: var(--ink-secondary);
  margin: 0;
}

.masthead-nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  padding: 10px 0;
  border-bottom: 1px solid var(--border);
  font-family: var(--font-sans);
  font-size: 0.8rem;
  font-weight: 500;
}
.nav-links {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
}
.nav-links a {
  color: var(--ink-secondary);
  text-decoration: none;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  font-size: 0.74rem;
  font-weight: 600;
}
.nav-links a:hover, .nav-links a.active {
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 5px;
  text-decoration-thickness: 1.5px;
}

/* Section Headers */
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-top: 1px solid var(--border-strong);
  border-bottom: 1px solid var(--border);
  padding: 10px 0;
  margin: 36px 0 20px;
}
.section-head h2,
.section-head h1.page-h1 {
  font-family: var(--font-mono);
  font-size: 0.78rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin: 0;
  color: var(--ink);
}
.page-h1 {
  font-family: var(--font-display);
  font-size: 2.05rem;
  font-weight: 400;
  line-height: 1.15;
  letter-spacing: -0.015em;
  margin: 0 0 14px;
  color: var(--ink);
}
.editorial-byline {
  font-family: var(--font-mono);
  font-size: 0.74rem;
  letter-spacing: 0.03em;
  color: var(--ink-muted);
  margin: 0 0 16px;
}
.section-head span {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--ink-muted);
}

/* Category Filter Bar */
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0 0 8px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border);
}
.filter-pill {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 5px 11px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--ink-secondary);
  cursor: pointer;
  border-radius: 3px;
  touch-action: manipulation;
}
.filter-pill:hover, .filter-pill.active {
  background: var(--ink);
  color: var(--bg);
  border-color: var(--ink);
  font-weight: 600;
}

/* Editorial Briefing Ledger */
.briefing-list {
  display: flex;
  flex-direction: column;
}
.briefing-item {
  display: grid;
  grid-template-columns: 44px 1fr;
  gap: 16px;
  padding: 22px 0;
  border-bottom: 1px solid var(--border);
}
.briefing-item:last-child {
  border-bottom: none;
}
.briefing-num {
  font-family: var(--font-mono);
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--accent);
  padding-top: 2px;
}
.briefing-content {
  min-width: 0;
}
.briefing-content h3 {
  font-family: var(--font-serif);
  font-size: 1.28rem;
  font-weight: 600;
  line-height: 1.34;
  letter-spacing: -0.01em;
  margin: 0 0 8px;
  max-width: 62ch;
}
.briefing-content h3 a {
  color: var(--ink);
  text-decoration: none;
}
.briefing-content h3 a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.briefing-meta {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--ink-muted);
  margin-bottom: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 8px;
  align-items: center;
  line-height: 1.4;
}
.briefing-tag {
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-weight: 600;
  color: var(--accent);
}
.briefing-summary {
  font-family: var(--font-serif);
  font-size: 1.02rem;
  color: var(--ink-secondary);
  margin: 0 0 10px;
  line-height: 1.68;
  max-width: 66ch;
}
.briefing-summary var {
  font-family: var(--font-serif);
  font-style: italic;
  font-weight: 600;
  color: var(--ink);
}
.briefing-takeaway {
  font-family: var(--font-serif);
  font-size: 0.96rem;
  color: var(--ink-secondary);
  margin: 0 0 10px;
  padding: 6px 12px;
  border-left: 2px solid var(--accent);
  background: var(--surface);
  line-height: 1.6;
  max-width: 66ch;
}
.briefing-takeaway strong {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--accent);
  margin-right: 4px;
}

/* Homepage Lead Guide & Weekly Synthesis Feature Cards */
.lead-guide-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 2px solid var(--border-strong);
  border-left: 3px solid var(--accent);
  padding: 22px 24px;
  margin: 0 0 12px;
}
.lead-guide-card h3 {
  font-family: var(--font-display);
  font-size: 1.95rem;
  font-weight: 400;
  line-height: 1.18;
  letter-spacing: -0.015em;
  margin: 6px 0 10px;
  max-width: 44ch;
}
.lead-guide-card h3 a {
  color: var(--ink);
  text-decoration: none;
}
.lead-guide-card h3 a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 4px;
}
.weekly-feature-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--border-strong);
  padding: 22px 24px;
  margin: 0 0 12px;
}
.weekly-feature-card h3 {
  font-family: var(--font-serif);
  font-size: 1.42rem;
  font-weight: 600;
  line-height: 1.3;
  margin: 6px 0 12px;
  max-width: 58ch;
}
.weekly-feature-card h3 a {
  color: var(--ink);
  text-decoration: none;
}
.weekly-feature-card h3 a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.weekly-excerpt {
  max-width: 66ch;
}
.weekly-excerpt p {
  font-family: var(--font-serif);
  font-size: 1.02rem;
  color: var(--ink-secondary);
  line-height: 1.68;
  margin: 0 0 12px;
}
.weekly-meta-bar {
  font-family: var(--font-mono);
  font-size: 0.74rem;
  color: var(--ink-muted);
  margin: 12px 0 14px;
  padding-top: 10px;
  border-top: 1px solid var(--border);
}
.section-footer-cta {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 0.78rem;
}
.section-footer-cta a {
  color: var(--accent);
  text-decoration: none;
  font-weight: 600;
}
.section-footer-cta a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.guide-list {
  display: flex;
  flex-direction: column;
}
.guide-card {
  padding: 20px 0;
  border-bottom: 1px solid var(--border);
}
.guide-card:last-child {
  border-bottom: none;
}
.guide-kicker {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--accent);
  margin-bottom: 6px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.guide-kicker span.muted {
  color: var(--ink-muted);
}
.guide-card h3 {
  font-family: var(--font-serif);
  font-size: 1.24rem;
  font-weight: 600;
  line-height: 1.34;
  margin: 0 0 8px;
  max-width: 62ch;
}
.guide-card h3 a {
  color: var(--ink);
  text-decoration: none;
}
.guide-card h3 a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.guide-article {
  max-width: 66ch;
  min-width: 0;
}
.guide-article img {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 22px 0;
  border-radius: 8px;
  cursor: zoom-in;
  transition: box-shadow 140ms ease, transform 140ms ease;
}
.guide-article img:hover {
  box-shadow: 0 6px 20px rgba(18, 18, 17, 0.12);
}
.diagram-lightbox {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: none;
  align-items: center;
  justify-content: center;
  padding:
    max(16px, env(safe-area-inset-top, 16px))
    max(16px, env(safe-area-inset-right, 16px))
    max(16px, env(safe-area-inset-bottom, 16px))
    max(16px, env(safe-area-inset-left, 16px));
  background: rgba(18, 18, 17, 0.86);
  -webkit-backdrop-filter: blur(4px);
  backdrop-filter: blur(4px);
  cursor: zoom-out;
}
.diagram-lightbox.open {
  display: flex;
}
.diagram-lightbox img {
  display: block;
  max-width: min(96vw, 1380px);
  max-height: 92vh;
  width: auto;
  height: auto;
  border-radius: 10px;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.45);
  cursor: zoom-out;
}
.diagram-lightbox-close {
  position: fixed;
  top: max(14px, env(safe-area-inset-top, 14px));
  right: max(14px, env(safe-area-inset-right, 14px));
  width: 38px;
  height: 38px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 999px;
  background: rgba(18, 18, 17, 0.72);
  color: #FDFCF9;
  font-family: var(--font-sans);
  font-size: 22px;
  line-height: 1;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.diagram-lightbox-close:hover {
  background: rgba(18, 18, 17, 0.94);
}
.reading-progress {
  position: fixed;
  top: 0;
  left: 0;
  height: 2px;
  width: 0%;
  background: var(--accent);
  z-index: 999;
  pointer-events: none;
  transition: width 60ms linear;
}
.guide-toc {
  margin: 0 0 26px;
  padding: 14px 18px;
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  background: var(--surface);
  border-radius: 3px;
}
.guide-toc-title {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  margin: 0 0 8px;
}
.guide-toc ol {
  margin: 0;
  padding-left: 20px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.guide-toc li {
  font-family: var(--font-sans);
  font-size: 0.86rem;
  line-height: 1.45;
  margin: 0;
  color: var(--ink-muted);
}
.guide-toc a {
  color: var(--ink-secondary);
  text-decoration: none;
}
.guide-toc a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.guide-article h1 {
  font-family: var(--font-display);
  font-size: 2.3rem;
  font-weight: 400;
  line-height: 1.15;
  margin: 8px 0 12px;
  color: var(--ink);
}
.guide-subtitle {
  font-family: var(--font-serif);
  font-size: 1.12rem;
  color: var(--ink-secondary);
  line-height: 1.55;
  margin: 0 0 24px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border);
}
.guide-article h2 {
  font-family: var(--font-serif);
  font-size: 1.4rem;
  font-weight: 600;
  line-height: 1.3;
  margin: 32px 0 12px;
  color: var(--ink);
  scroll-margin-top: 18px;
}
.guide-article h3 {
  font-family: var(--font-sans);
  font-size: 1.02rem;
  font-weight: 600;
  line-height: 1.4;
  margin: 24px 0 10px;
  color: var(--ink);
}
.guide-article p, .guide-article li {
  font-family: var(--font-serif);
  font-size: 1.02rem;
  line-height: 1.72;
  color: var(--ink-secondary);
}
.guide-article p {
  margin: 0 0 16px;
}
.guide-article var {
  font-family: var(--font-serif);
  font-style: italic;
  font-weight: 500;
  color: var(--ink);
}
.guide-article ul, .guide-article ol {
  margin: 0 0 18px;
  padding-left: 22px;
}
.guide-article li {
  margin-bottom: 8px;
}
.guide-article code {
  font-family: var(--font-mono);
  font-size: 0.85em;
  background: var(--surface-alt);
  padding: 1px 5px;
  border-radius: 3px;
}
.code-block-wrap {
  position: relative;
  margin: 18px 0;
  max-width: 100%;
}
.guide-article pre {
  background: var(--surface-alt);
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 34px 16px 14px;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  max-width: 100%;
  margin: 0;
  font-family: var(--font-mono);
  font-size: 0.8rem;
  line-height: 1.55;
  color: var(--ink);
}
.guide-article pre code {
  background: none;
  padding: 0;
  border-radius: 0;
  font-size: inherit;
  color: inherit;
}
.code-copy-btn {
  position: absolute;
  top: 7px;
  right: 8px;
  font-family: var(--font-mono);
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 3px 8px;
  border: 1px solid var(--border);
  border-radius: 3px;
  background: var(--surface);
  color: var(--ink-secondary);
  cursor: pointer;
  touch-action: manipulation;
}
.code-copy-btn:hover {
  border-color: var(--ink);
  color: var(--ink);
}
.code-copy-btn.copied {
  border-color: var(--accent);
  color: var(--accent);
}
.table-scroll {
  width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  margin: 20px 0;
}
.guide-article table {
  width: 100%;
  border-collapse: collapse;
  margin: 20px 0;
  font-family: var(--font-sans);
  font-size: 0.88rem;
}
.table-scroll table {
  margin: 0;
}
.guide-article th, .guide-article td {
  text-align: left;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
.guide-article th {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  border-bottom: 1px solid var(--border-strong);
}
.related-guides-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-width: 66ch;
}
.related-guide-item {
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}
.related-guide-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}
.related-guide-title {
  font-family: var(--font-serif);
  font-size: 1.02rem;
  font-weight: 600;
  line-height: 1.35;
  margin: 0 0 4px;
}
.related-guide-title a {
  color: var(--ink);
  text-decoration: none;
}
.related-guide-title a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.related-guide-sub {
  font-family: var(--font-serif);
  font-size: 0.9rem;
  line-height: 1.5;
  color: var(--ink-secondary);
  margin: 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.briefing-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-top: 8px;
  font-family: var(--font-mono);
  font-size: 0.73rem;
}
.briefing-actions a {
  color: var(--ink-secondary);
  text-decoration: none;
  border-bottom: 1px solid var(--border);
  padding-bottom: 1px;
}
.briefing-actions a:hover {
  color: var(--accent);
  border-bottom-color: var(--accent);
}

/* Two-Column Editorial Split for X Threads & Podcasts */
.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 36px;
  margin-top: 12px;
}
.two-col > section {
  min-width: 0;
}
.note-list {
  display: flex;
  flex-direction: column;
}
.note-item {
  padding: 16px 0;
  border-bottom: 1px solid var(--border);
}
.note-item:last-child {
  border-bottom: none;
}
.note-kicker {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--ink-muted);
  margin-bottom: 4px;
}
.note-kicker strong {
  color: var(--ink);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.note-title {
  font-family: var(--font-sans);
  font-size: 0.96rem;
  font-weight: 600;
  line-height: 1.4;
  margin: 0 0 6px;
}
.note-title a {
  color: var(--ink);
  text-decoration: none;
}
.note-title a:hover {
  color: var(--accent);
  text-decoration: underline;
}
.note-body {
  font-family: var(--font-serif);
  font-size: 0.92rem;
  color: var(--ink-secondary);
  margin: 0 0 8px;
  line-height: 1.55;
  max-width: 66ch;
}
.note-links {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  display: flex;
  gap: 14px;
}
.note-links a {
  color: var(--ink-secondary);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.note-links a:hover {
  color: var(--ink);
}

/* Archive Table */
.archive-table {
  width: 100%;
  border-collapse: collapse;
  font-family: var(--font-sans);
  font-size: 0.88rem;
}
.archive-table th {
  text-align: left;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  padding: 8px 12px 8px 0;
  border-bottom: 1px solid var(--border);
}
.archive-table td {
  padding: 14px 12px 14px 0;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
.archive-date {
  font-family: var(--font-mono);
  font-size: 0.82rem;
  font-weight: 600;
  white-space: nowrap;
  width: 130px;
}
.archive-date a {
  color: var(--ink);
  text-decoration: none;
}
.archive-date a:hover {
  color: var(--accent);
  text-decoration: underline;
}
.archive-leads {
  color: var(--ink-secondary);
  line-height: 1.5;
}
.archive-leads a {
  color: var(--ink);
  text-decoration: underline;
  text-decoration-color: var(--border);
  text-underline-offset: 3px;
}
.archive-leads a:hover {
  text-decoration-color: var(--ink);
}

/* Callout Box for Executive Summary / Concept Deep-Dive */
.editorial-callout {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  padding: 20px 24px;
  margin: 20px 0 28px;
}
.editorial-callout h3 {
  font-family: var(--font-mono);
  font-size: 0.76rem;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--accent);
  margin: 0 0 10px;
}
.editorial-callout ul, .editorial-callout p {
  margin: 0;
  font-size: 0.96rem;
  color: var(--ink-secondary);
}
.editorial-callout li {
  margin-bottom: 8px;
}

/* Free Daily Email Digest Subscribe Box */
.subscribe-box {
  background: var(--surface);
  border: 1px solid var(--border);
  border-top: 2px solid var(--border-strong);
  border-left: 3px solid var(--accent);
  padding: 22px 24px;
  margin: 36px 0 28px;
}
.subscribe-kicker {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--accent);
  margin-bottom: 6px;
}
.subscribe-box h3 {
  font-family: var(--font-serif);
  font-size: 1.24rem;
  font-weight: 600;
  margin: 0 0 6px;
  color: var(--ink);
}
.subscribe-copy {
  font-family: var(--font-serif);
  font-size: 0.95rem;
  color: var(--ink-secondary);
  margin: 0 0 14px;
  line-height: 1.6;
  max-width: 66ch;
}
.subscribe-form {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  margin-bottom: 10px;
}
.subscribe-input {
  flex: 1 1 260px;
  max-width: 380px;
  padding: 9px 12px;
  font-family: var(--font-sans);
  font-size: 16px;
  color: var(--ink);
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 3px;
  outline: none;
}
.subscribe-input:focus {
  border-color: var(--accent);
}
.subscribe-btn {
  padding: 10px 16px;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--bg);
  background: var(--ink);
  border: 1px solid var(--ink);
  border-radius: 3px;
  cursor: pointer;
  touch-action: manipulation;
}
.subscribe-btn:hover {
  background: var(--accent);
  border-color: var(--accent);
}
.subscribe-meta {
  font-family: var(--font-mono);
  font-size: 0.71rem;
  color: var(--ink-muted);
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}
.subscribe-meta a {
  color: var(--ink-secondary);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.subscribe-status {
  font-family: var(--font-mono);
  font-size: 0.75rem;
  color: var(--accent);
  margin-top: 8px;
  display: none;
}

/* Non-intrusive Google AdSense Editorial Sponsorship Slot */
.editorial-ad-slot {
  margin: 56px 0;
  clear: both;
  padding: 14px 18px;
  background: var(--surface);
  border: 1px solid var(--border);
  text-align: center;
}
.editorial-ad-label {
  font-family: var(--font-mono);
  font-size: 0.66rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  margin-bottom: 8px;
}

/* Weekly Synthesis Components */
.weekly-highlight {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px 16px;
  padding: 12px 16px;
  margin: 0 0 24px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--border-strong);
  font-family: var(--font-sans);
  font-size: 0.88rem;
}
.weekly-highlight-kicker {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--accent);
  margin-right: 8px;
}
.weekly-highlight a {
  color: var(--ink);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.weekly-highlight a:hover {
  color: var(--accent);
}
.weekly-table {
  width: 100%;
  border-collapse: collapse;
  font-family: var(--font-sans);
  font-size: 0.88rem;
  margin: 8px 0 20px;
}
.weekly-table th {
  text-align: left;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  padding: 8px 10px 8px 0;
  border-bottom: 1px solid var(--border-strong);
}
.weekly-table td {
  padding: 11px 10px 11px 0;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}
.weekly-table th.num, .weekly-table td.num {
  text-align: right;
  font-family: var(--font-mono);
  font-size: 0.82rem;
  white-space: nowrap;
}
.delta-pos {
  color: var(--ink);
  font-weight: 600;
}
.delta-neg {
  color: var(--accent);
  font-weight: 600;
}
.delta-flat {
  color: var(--ink-muted);
}
.entity-ledger {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 8px 0 12px;
}
.entity-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  padding: 5px 10px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 3px;
  color: var(--ink);
}
.entity-pill span.cnt {
  color: var(--accent);
  font-weight: 600;
}
.weekly-nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 28px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 0.76rem;
}
.weekly-nav a {
  color: var(--ink);
  text-decoration: none;
  border-bottom: 1px solid var(--border);
  padding-bottom: 2px;
}
.weekly-nav a:hover {
  color: var(--accent);
  border-bottom-color: var(--accent);
}

/* Share & Cite Bar */
.share-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 28px 0 8px;
  padding: 14px 0;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}
.share-label {
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  margin-right: 4px;
}
.share-link,
.share-copy-btn {
  display: inline-flex;
  align-items: center;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  letter-spacing: 0.03em;
  padding: 5px 10px;
  border: 1px solid var(--border);
  border-radius: 3px;
  background: var(--surface);
  color: var(--ink-secondary);
  text-decoration: none;
  cursor: pointer;
  line-height: 1.3;
  touch-action: manipulation;
}
.share-link:hover,
.share-copy-btn:hover {
  border-color: var(--ink);
  color: var(--ink);
  background: var(--surface-alt);
}
.share-copy-btn.copied {
  border-color: var(--accent);
  color: var(--accent);
}

.footer {
  margin-top: 56px;
  padding-top: 18px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--ink-muted);
}
.footer a {
  color: var(--ink-secondary);
  text-decoration: none;
}
.footer a:hover {
  text-decoration: underline;
}

/* iPhone & Mobile Safari Optimizations */
@media (max-width: 760px) {
  body {
    padding:
      env(safe-area-inset-top, 0px)
      max(16px, env(safe-area-inset-right, 16px))
      calc(56px + env(safe-area-inset-bottom, 0px))
      max(16px, env(safe-area-inset-left, 16px));
    line-height: 1.6;
  }
  .masthead {
    padding-top: 14px;
    margin-bottom: 22px;
  }
  .masthead-top {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
    padding-bottom: 10px;
  }
  .controls {
    width: 100%;
    justify-content: flex-start;
    flex-wrap: wrap;
    gap: 6px;
  }
  .ctrl-btn {
    min-height: 32px;
    padding: 4px 8px;
    border: 1px solid var(--border);
    border-radius: 3px;
    touch-action: manipulation;
  }
  .ctrl-btn.active {
    border-color: var(--ink);
    background: var(--surface-alt);
    text-decoration: none;
  }
  .masthead-title-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
    padding: 16px 0 14px;
  }
  .masthead-title {
    font-size: 2.2rem;
    line-height: 1.05;
  }
  .page-h1 {
    font-size: 1.65rem;
    line-height: 1.18;
  }
  .masthead-sub {
    font-size: 0.84rem;
    line-height: 1.45;
  }
  .masthead-nav {
    padding: 8px 0;
  }
  .nav-links {
    width: 100%;
    gap: 14px;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
    white-space: nowrap;
    padding-bottom: 2px;
  }
  .nav-links a {
    display: inline-block;
    padding: 4px 0;
  }
  .section-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
    margin: 26px 0 14px;
  }
  .lead-guide-card,
  .weekly-feature-card {
    padding: 16px;
  }
  .lead-guide-card h3 {
    font-size: 1.55rem;
  }
  .weekly-feature-card h3 {
    font-size: 1.2rem;
  }
  .briefing-item {
    grid-template-columns: 28px 1fr;
    gap: 10px;
    padding: 15px 0;
  }
  .briefing-content h3 {
    font-size: 1.12rem;
    line-height: 1.35;
  }
  .briefing-summary {
    font-size: 0.94rem;
    line-height: 1.56;
  }
  .two-col {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  .editorial-callout {
    padding: 14px 16px;
    margin: 14px 0 20px;
  }
  .subscribe-box {
    padding: 16px;
    margin: 24px 0 20px;
  }
  .subscribe-input {
    max-width: 100%;
    width: 100%;
  }
  .subscribe-btn {
    width: 100%;
  }
  /* Stack Archive Table cleanly on iPhone screens */
  .archive-table thead {
    display: none;
  }
  .archive-table, .archive-table tbody, .archive-table tr, .archive-table td {
    display: block;
    width: 100%;
  }
  .archive-table tr {
    padding: 12px 0;
    border-bottom: 1px solid var(--border);
  }
  .archive-table td {
    padding: 2px 0;
    border-bottom: none;
  }
  .archive-date {
    width: auto;
    margin-bottom: 4px;
    color: var(--accent);
  }
  .weekly-table {
    font-size: 0.82rem;
  }
  .weekly-table th, .weekly-table td {
    padding: 8px 6px 8px 0;
  }
  .share-bar {
    gap: 6px;
    padding: 12px 0;
  }
  .share-label {
    width: 100%;
    margin-bottom: 2px;
  }
  .share-link,
  .share-copy-btn {
    min-height: 32px;
    padding: 5px 9px;
  }
  .footer {
    flex-direction: column;
    gap: 8px;
    margin-top: 40px;
  }
}
"""

CSS_VERSION = hashlib.sha256(EDITORIAL_STYLESHEET_CSS.encode("utf-8")).hexdigest()[:8]

EDITORIAL_CSS_AND_JS = (
    f"""
  <meta name="theme-color" id="meta-theme-color" content="#F6F4EF">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <meta name="format-detection" content="telephone=no">
  <link rel="alternate" type="application/rss+xml" title="The GenAI Briefing (jabi.io)" href="https://jabi.io/feed.xml">
  <link rel="alternate" type="application/rss+xml" title="The GenAI Briefing — Weekly Synthesis (jabi.io)" href="https://jabi.io/weekly-feed.xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="assets/style.css?v={CSS_VERSION}">
"""
    + """  <script>
    const THEME_COLORS = {
      sage: '#F6F4EF',
      sepia: '#F2E9D8',
      dark: '#111214'
    };

    function applyThemeColorMeta(theme) {
      const meta = document.getElementById('meta-theme-color');
      if (meta && THEME_COLORS[theme]) {
        meta.setAttribute('content', THEME_COLORS[theme]);
      }
    }

    (function() {
      const savedTheme = localStorage.getItem('genai_theme') || 'sage';
      document.documentElement.setAttribute('data-theme', savedTheme);
      applyThemeColorMeta(savedTheme);
      const savedSize = localStorage.getItem('genai_fontsize');
      if (savedSize) {
        document.documentElement.style.setProperty('--base-size', savedSize + 'px');
      }
    })();

    function setTheme(theme) {
      document.documentElement.setAttribute('data-theme', theme);
      localStorage.setItem('genai_theme', theme);
      applyThemeColorMeta(theme);
      updateControls();
    }

    function adjustFontSize(delta) {
      const current = parseFloat(localStorage.getItem('genai_fontsize') || '16.5');
      const next = Math.min(20, Math.max(14.5, current + delta));
      localStorage.setItem('genai_fontsize', next);
      document.documentElement.style.setProperty('--base-size', next + 'px');
    }

    function updateControls() {
      const theme = document.documentElement.getAttribute('data-theme') || 'sage';
      applyThemeColorMeta(theme);
      document.querySelectorAll('[data-theme-btn]').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-theme-btn') === theme);
      });
    }

    function filterBriefing(cat) {
      document.querySelectorAll('[data-filter-pill]').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-filter-pill') === cat);
      });
      document.querySelectorAll('.briefing-item').forEach(item => {
        const itemCat = item.getAttribute('data-category') || '';
        item.style.display = (cat === 'all' || itemCat === cat) ? '' : 'none';
      });
    }

    function filterGuides(track) {
      document.querySelectorAll('[data-track-pill]').forEach(btn => {
        btn.classList.toggle('active', btn.getAttribute('data-track-pill') === track);
      });
      document.querySelectorAll('.guide-card[data-track]').forEach(card => {
        const cardTrack = card.getAttribute('data-track') || '';
        card.style.display = (track === 'all' || cardTrack === track) ? '' : 'none';
      });
    }

    function copyCodeBlock(btn) {
      const wrap = btn.closest('.code-block-wrap');
      const codeEl = wrap ? wrap.querySelector('pre code, pre') : null;
      const text = codeEl ? (codeEl.innerText || codeEl.textContent || '') : '';
      if (!text) return;
      const done = () => {
        btn.textContent = 'Copied';
        btn.classList.add('copied');
        clearTimeout(btn._copyTimer);
        btn._copyTimer = setTimeout(() => {
          btn.textContent = 'Copy';
          btn.classList.remove('copied');
        }, 1800);
      };
      const fallbackCopy = () => {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); } catch (e) {}
        document.body.removeChild(ta);
        done();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(fallbackCopy);
      } else {
        fallbackCopy();
      }
    }

    function updateReadingProgress() {
      const bar = document.getElementById('reading-progress');
      if (!bar) return;
      const doc = document.documentElement;
      const maxScroll = Math.max(doc.scrollHeight - window.innerHeight, 1);
      const pct = Math.min(100, Math.max(0, (window.scrollY / maxScroll) * 100));
      bar.style.width = pct.toFixed(1) + '%';
    }

    function handleSubscribe(event) {
      const form = event.target;
      const action = (form.getAttribute('action') || '').trim();
      const input = form.querySelector('input[type="email"]');
      const email = input ? input.value.trim() : '';
      if (!action || action === '#' || !email.includes('@')) {
        event.preventDefault();
        return false;
      }
      return true;
    }

    function copyShareUrl(btn) {
      const url = btn.getAttribute('data-copy-url') || window.location.href;
      const done = () => {
        const orig = btn.getAttribute('data-orig-label') || btn.textContent;
        btn.setAttribute('data-orig-label', orig);
        btn.textContent = 'Copied';
        btn.classList.add('copied');
        clearTimeout(btn._copyTimer);
        btn._copyTimer = setTimeout(() => {
          btn.textContent = orig;
          btn.classList.remove('copied');
        }, 1800);
      };
      const fallbackCopy = () => {
        const ta = document.createElement('textarea');
        ta.value = url;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); } catch (e) {}
        document.body.removeChild(ta);
        done();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done).catch(fallbackCopy);
      } else {
        fallbackCopy();
      }
    }

    function initDiagramLightbox() {
      const imgs = document.querySelectorAll('.guide-article img');
      if (!imgs.length) return;
      const overlay = document.createElement('div');
      overlay.className = 'diagram-lightbox';
      overlay.setAttribute('role', 'dialog');
      overlay.setAttribute('aria-modal', 'true');
      overlay.setAttribute('aria-label', 'Zoomed diagram');

      const closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'diagram-lightbox-close';
      closeBtn.setAttribute('aria-label', 'Close zoomed diagram');
      closeBtn.textContent = '\u00d7';

      const zoomed = document.createElement('img');
      overlay.appendChild(closeBtn);
      overlay.appendChild(zoomed);
      document.body.appendChild(overlay);

      const close = () => {
        overlay.classList.remove('open');
        document.body.style.overflow = '';
      };
      const open = (img) => {
        zoomed.src = img.currentSrc || img.src;
        zoomed.alt = img.alt || 'Zoomed diagram';
        overlay.classList.add('open');
        document.body.style.overflow = 'hidden';
      };

      overlay.addEventListener('click', close);
      closeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        close();
      });
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && overlay.classList.contains('open')) close();
      });

      imgs.forEach((img) => {
        img.setAttribute('tabindex', '0');
        img.setAttribute('role', 'button');
        img.setAttribute('title', 'Click to zoom diagram');
        img.addEventListener('click', () => open(img));
        img.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            open(img);
          }
        });
      });
    }

    window.addEventListener('DOMContentLoaded', () => {
      updateControls();
      updateReadingProgress();
      initDiagramLightbox();
    });
    window.addEventListener('scroll', updateReadingProgress, { passive: true });
  </script>
"""
)


def _strip_emojis(text: str) -> str:
    """Remove decorative emoji prefixes from legacy markdown headings and badges."""
    return re.sub(
        r"[🚀⚡🧠📄🏢🛠️🔥🏆🎧🎯✨📅⬆️🎙️🍏📌🌐🎥📺▶️🎬]+\s*",
        "",
        text or "",
    ).strip()


def _harden_rendered_markdown_html(html_text: str) -> str:
    """Strip any raw script tags and enforce target=_blank rel='noopener noreferrer' on external links."""
    if not html_text:
        return ""
    cleaned = re.sub(r"(?is)<script\b[^>]*>.*?</script>", "", html_text)

    def _add_rel(match: re.Match) -> str:
        tag = match.group(0)
        href = match.group(1)
        if href.startswith("https://jabi.io"):
            return tag
        if 'rel="' not in tag and "rel='" not in tag:
            tag = tag[:-1] + ' target="_blank" rel="noopener noreferrer">'
        return tag

    return re.sub(r'<a\s+[^>]*href="(https?://[^"]+)"[^>]*>', _add_rel, cleaned)


_PROFANITY_RE = re.compile(r"\b(shit|fuck|damn|asshole|bitch|crap|wtf)\b", re.IGNORECASE)
_ARCHIVE_URL_RE = re.compile(r"https?://(?:www\.)?archive\.(?:ph|is|today)/\S*", re.IGNORECASE)


def _sanitize_title_profanity(text: str) -> str:
    """Mask explicit profanity in third-party headlines so rendered HTML and RSS remain publisher-safe."""
    if not text:
        return ""
    return _PROFANITY_RE.sub(lambda m: m.group(0)[0] + "***", text)
_LEGACY_X_BOILERPLATE_RES = (
    re.compile(r"^Technical thread from (?:@\S+|AI researchers on X) examining .+", re.IGNORECASE),
    re.compile(r"^Industry analysis and researcher commentary on X examining .+", re.IGNORECASE),
    re.compile(r"^Researcher and engineering discussion(?: on X)? examining .+", re.IGNORECASE),
    re.compile(r"^Technical discussion on X examining .+", re.IGNORECASE),
    re.compile(r"^Trending AI discussion on X covered by [^.]+\.?$", re.IGNORECASE),
)


def _clean_excerpt(text: str, max_chars: int = 300) -> str:
    """Clean raw scraper boilerplate, legacy filler, profanity, sponsor copy, and bare URLs."""
    if not text:
        return ""

    text = html.unescape(text).strip()
    text = re.sub(r"[\u200b\u2060\ufeff]", "", text)
    text = re.sub(r"^\*\*(?:Takeaway|Summary|What happened|What's being discussed|Why listen):\*\*\s*", "", text)
    text = re.sub(r"^🎧\s*[0-9hm:\s]+—\s*", "", text)
    text = re.sub(
        r"Hacker News discussion \([^)]+\)\.\s*Discussion:\s*https?://\S+\s*(\|\s*)?",
        "",
        text,
    ).strip()
    text = re.sub(
        r"See also:\s*[^|]+-\s*https?://news\.ycombinator\.com/\S+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip(" |")
    text = re.sub(r"^See also\b.*$", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(
        r"Viral X thread discussed on Hacker News \([^)]+\)\.\s*HN Thread:\s*https?://\S+",
        "",
        text,
    ).strip()
    text = re.sub(r"\s*HN Thread:\s*https?://\S+", "", text).strip()
    text = re.sub(
        r"^Active engineering discussion thread on \[Hacker News\]\([^)]+\)\.?$",
        "",
        text,
    ).strip()
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1", text)
    text = re.sub(r"\*\*", "", text).strip()

    for pat in _LEGACY_X_BOILERPLATE_RES:
        if pat.match(text):
            return ""

    # Strip podcast sponsor/promo lead-ins and inline promo bullets
    text = re.sub(
        r"Show Links\s*(?:[•\-\*]\s*)?.*?(?=In this episode|Today we|We discuss|Join us|On this episode|$)",
        "",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()
    text = re.sub(
        r"Get the top 80\+ AI Models.*?(?=In this episode|Today we|We discuss|Join us|On this episode|$)",
        "",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()
    text = re.sub(
        r"[•\-\*]?\s*[^•\n]*(?:aibox\.ai|skool\.com|aichatdaily\.com|\$8\.99)[^•\n]*",
        " ",
        text,
        flags=re.IGNORECASE,
    ).strip()

    if _PROFANITY_RE.search(text):
        return ""

    if re.match(r"^https?://\S+$", text, flags=re.IGNORECASE):
        return ""
    text = _ARCHIVE_URL_RE.sub("", text).strip()
    text = re.sub(r"\(?\s*https?://\S+\s*\)?", " ", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = " ".join(text.split()).strip(" •-*|")
    if not text:
        return ""

    # Drop truncated stub fragments left after sponsor stripping (e.g. "In this episode, we explore the.")
    if len(text) < 42 and re.search(r"\b(?:the|a|an|of|to|in|for|and|with)\.$", text, flags=re.IGNORECASE):
        return ""

    # If legacy text was sliced mid-word/mid-sentence with '...', trim back to the last full sentence
    if text.endswith("..."):
        without_dots = text[:-3].rstrip()
        best_sep = -1
        for sep in (". ", "? ", "! "):
            pos = without_dots.rfind(sep)
            if pos > best_sep:
                best_sep = pos
        if best_sep > 40:
            text = without_dots[: best_sep + 1]
        else:
            last_sp = without_dots.rfind(" ")
            text = (without_dots[:last_sp].rstrip(",;:-") + ".") if last_sp > 0 else without_dots + "."

    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    best_sep = -1
    for sep in (". ", "? ", "! "):
        pos = cut.rfind(sep)
        if pos > best_sep:
            best_sep = pos
    if best_sep > 45:
        return cut[: best_sep + 1]
    last_space = cut.rfind(" ")
    return (cut[:last_space].rstrip(",;:-") + ".") if last_space > 0 else cut


def _domain_of(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _parse_top10_items(markdown_text: str) -> List[Dict[str, str]]:
    """Parse numbered `### 1. [Title](URL)` items from a digest Markdown file into structured dicts."""
    lines = markdown_text.splitlines()
    items: List[Dict[str, str]] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = re.match(r"^###\s+(\d+)\.\s+\[(.+)\]\((https?://[^)]+)\)", line)
        if m:
            rank = int(m.group(1))
            title = _sanitize_title_profanity(_strip_emojis(m.group(2)))
            url = m.group(3).strip()
            meta_line = ""
            bullets: List[str] = []
            i += 1
            while i < len(lines):
                sub = lines[i].strip()
                if sub.startswith("### ") or sub.startswith("## ") or sub == "---":
                    break
                if not sub:
                    i += 1
                    continue
                if not meta_line and not sub.startswith("- "):
                    meta_line = sub
                elif sub.startswith("- "):
                    bullets.append(sub[2:].strip())
                i += 1

            # Extract HN discussion URL and points if present
            hn_match = re.search(
                r"https://news\.ycombinator\.com/item\?id=\d+",
                meta_line + " " + " ".join(bullets),
            )
            hn_url = hn_match.group(0) if hn_match else ""
            pts_match = re.search(r"(\d[\d,]*)\s*(?:pts|points|upvotes)", meta_line + " " + " ".join(bullets))
            pts = pts_match.group(1) if pts_match else ""

            cat_match = re.search(r"\*\*([^*]+)\*\*", meta_line)
            cat_raw = _strip_emojis(cat_match.group(1)) if cat_match else "Briefing"
            if "Community" in cat_raw or "Hacker News" in meta_line:
                category = "Engineering"
            elif "Paper" in cat_raw or "arXiv" in meta_line or "Hugging Face" in meta_line:
                category = "Research"
            elif "Blog" in cat_raw or "Lab" in cat_raw:
                category = "Lab Release"
            elif "Tech Talk" in cat_raw or "Keynote" in cat_raw or "YouTube" in meta_line:
                category = "Tech Talk"
            else:
                category = cat_raw

            src_match = re.search(r"\(([^()]+(?:\([^()]*\)[^()]*)*)\)", meta_line)
            source = src_match.group(1) if src_match else _domain_of(url)

            date_match = re.search(r"\*([0-9]{4}-[0-9]{2}-[0-9]{2}|[A-Za-z]{3},\s+[0-9]{2}\s+[A-Za-z]{3}\s+[0-9]{4})", meta_line)
            pub_date = date_match.group(1) if date_match else ""

            summary_bullets: List[str] = []
            why_bullets: List[str] = []
            for b in bullets:
                why_m = re.match(r"^\*{0,2}Why it matters:\*{0,2}\s*(.+)$", b, flags=re.IGNORECASE)
                if why_m:
                    why_bullets.append(why_m.group(1).strip())
                else:
                    summary_bullets.append(b)

            combined_summary = _clean_excerpt(" ".join(summary_bullets), max_chars=340)
            why_it_matters = _clean_excerpt(" ".join(why_bullets), max_chars=300) if why_bullets else ""

            items.append(
                {
                    "rank": f"{rank:02d}",
                    "title": title,
                    "url": url,
                    "domain": _domain_of(url),
                    "category": category,
                    "source": source,
                    "points": pts,
                    "hn_url": hn_url,
                    "date": pub_date,
                    "summary": combined_summary,
                    "why_it_matters": why_it_matters,
                }
            )
            continue
        i += 1
    return items


def _extract_section_markdown(markdown_text: str, section_keyword: str) -> str:
    lines = markdown_text.splitlines()
    capturing = False
    collected: List[str] = []
    # Whole-word match (optional plural "s") so short keywords like "X" do not
    # match inside other words, e.g. "Executive Summary".
    keyword_re = re.compile(
        rf"(?<![A-Za-z0-9]){re.escape(section_keyword)}s?(?![A-Za-z0-9])",
        re.IGNORECASE,
    )
    for line in lines:
        if line.startswith("## "):
            if capturing:
                break
            if keyword_re.search(line[3:]):
                capturing = True
                continue
        elif capturing:
            if line.strip() == "---":
                break
            collected.append(line)
    return "\n".join(collected).strip()


def _parse_bullet_notes(section_md: str, kind: str = "x") -> List[Dict[str, str]]:
    """Parse 2-line markdown bullets from X, Podcast, or Tech Talk sections into structured notes."""
    notes: List[Dict[str, str]] = []
    lines = [ln for ln in (section_md or "").splitlines() if ln.strip()]
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if line.startswith("- **["):
            m = re.match(r"^-\s+\*\*\[(.+)\]\((https?://[^)]+)\)\*\*(.*)$", line)
            title = _sanitize_title_profanity(_strip_emojis(m.group(1))) if m else _sanitize_title_profanity(line)
            url = m.group(2).strip() if m else "#"
            tail = m.group(3) if m else ""

            desc = ""
            if idx + 1 < len(lines) and not lines[idx + 1].strip().startswith("- **["):
                desc = lines[idx + 1].strip().lstrip("- ").strip()
                idx += 1

            hn_m = re.search(r"https://news\.ycombinator\.com/item\?id=\d+", tail + " " + desc)
            hn_url = hn_m.group(0) if hn_m else ""

            pts_m = re.search(r"(\d[\d,]*)\s*(?:pts|views)", tail + " " + desc)
            pts = pts_m.group(0).strip() if pts_m else ""

            dur_m = re.search(r"🎧\s*([0-9hm:\s]+)", tail + " " + desc)
            dur = dur_m.group(1).strip() if dur_m else ""

            date_m = re.search(
                r"\*([0-9]{4}-[0-9]{2}-[0-9]{2}|[A-Za-z]{3},\s+[0-9]{2}\s+[A-Za-z]{3}\s+[0-9]{4})\*",
                tail,
            )
            pub_date = date_m.group(1).strip() if date_m else ""

            handle_m = re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]+)", url)
            if handle_m and kind == "x":
                kicker = f"@{handle_m.group(1)}"
            elif "smol.ai" in url and kind == "x":
                kicker = "AINews · X Recap"
            else:
                show_m = re.search(r"—\s*(?:\*\*|\*)([^*]+)(?:\*\*|\*)", tail)
                kicker = _strip_emojis(show_m.group(1)) if show_m else _domain_of(url)

            if kind == "podcast":
                meta = dur or pub_date
            elif kind == "tech_talk":
                meta = pub_date or pts or "YouTube"
            else:
                meta = pts or pub_date

            clean_desc = _clean_excerpt(desc, max_chars=280)
            notes.append(
                {
                    "title": title,
                    "url": url,
                    "kicker": kicker,
                    "meta": meta,
                    "hn_url": hn_url,
                    "summary": clean_desc,
                }
            )
        idx += 1
    return notes


def _default_tech_talk_notes(limit: int = 8) -> List[Dict[str, str]]:
    """Build curated fallback tech talk notes when rendering legacy digests that predate Section IV."""
    notes: List[Dict[str, str]] = []
    for talk in CURATED_FALLBACK_TECH_TALKS[:limit]:
        notes.append(
            {
                "title": _strip_emojis(talk["title"]),
                "url": talk["url"],
                "kicker": talk["source"],
                "meta": talk.get("published_at", "YouTube"),
                "hn_url": "",
                "summary": _clean_excerpt(talk.get("summary", ""), max_chars=280),
            }
        )
    return notes


def _default_x_thread_notes(limit: int = 4) -> List[Dict[str, str]]:
    """Build curated researcher thread notes on X when a digest has fewer than 3 X entries."""
    notes: List[Dict[str, str]] = []
    for item in CURATED_FALLBACK_X_THREADS[:limit]:
        url = item["url"]
        handle_m = re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]+)", url)
        kicker = f"@{handle_m.group(1)}" if handle_m else item.get("source", "X.com")
        score = item.get("score")
        meta = f"{score} pts" if score else item.get("published_at", "X.com")
        notes.append(
            {
                "title": _strip_emojis(item["title"]),
                "url": url,
                "kicker": kicker,
                "meta": meta,
                "hn_url": "",
                "summary": _clean_excerpt(item.get("summary", ""), max_chars=280),
            }
        )
    return notes


def _render_masthead(active_page: str, latest_date: str, edition_date: str = "") -> str:
    issue_label = f"ISSUE {edition_date or latest_date}" if (edition_date or latest_date) else "DAILY EDITION"
    title_tag = "h1" if active_page == "index" else "div"
    return f"""
    <header class="masthead">
      <div class="masthead-top">
        <div>THE GENERATIVE AI TECHNICAL BRIEFING · {issue_label}</div>
        <div class="controls">
          <span>PALETTE:</span>
          <button class="ctrl-btn" data-theme-btn="sage" onclick="setTheme('sage')">Paper</button>
          <button class="ctrl-btn" data-theme-btn="sepia" onclick="setTheme('sepia')">Sepia</button>
          <button class="ctrl-btn" data-theme-btn="dark" onclick="setTheme('dark')">Ink</button>
          <span>·</span>
          <button class="ctrl-btn" onclick="adjustFontSize(-0.5)">A-</button>
          <button class="ctrl-btn" onclick="adjustFontSize(0.5)">A+</button>
        </div>
      </div>
      <div class="masthead-title-row">
        <{title_tag} class="masthead-title"><a href="/" style="display:inline-flex;align-items:center;gap:12px;"><img src="assets/apple-touch-icon.png" alt="jabi.io logo" width="42" height="42" style="border-radius:4px;border:1px solid var(--border);flex-shrink:0;"><span>The GenAI Briefing</span></a></{title_tag}>
        <p class="masthead-sub">Curated research papers, frontier lab engineering, tech talks, researcher threads &amp; audio briefings.</p>
      </div>
      <nav class="masthead-nav">
        <div class="nav-links">
          <a href="/" class="{'active' if active_page == 'index' else ''}">Front Page</a>
          <a href="{latest_date}.html" class="{'active' if active_page == 'daily' else ''}">Latest Issue ({latest_date})</a>
          <a href="guides.html" class="{'active' if active_page == 'guides' else ''}">Guides</a>
          <a href="weekly.html" class="{'active' if active_page == 'weekly' else ''}">Weekly</a>
          <a href="tech-talks.html" class="{'active' if active_page == 'tech_talks' else ''}">Tech Talks Index</a>
          <a href="podcasts.html" class="{'active' if active_page == 'podcasts' else ''}">Podcasts Index</a>
          <a href="/#archive">Archive</a>
          <a href="#subscribe">Subscribe</a>
        </div>
        <div style="font-family:var(--font-mono);font-size:0.72rem;color:var(--ink-muted);">
          JABI.IO · DAILY EDITION
        </div>
      </nav>
    </header>
    """


DEFAULT_ADSENSE_CLIENT_ID = "ca-pub-4585099070726775"
_ADSENSE_CLIENT_RE = re.compile(r"^(?:ca-)?pub-(\d{10,20})$")


def _normalize_adsense_client_id(raw: str = "") -> str:
    """Validate and normalize a Google AdSense publisher ID to `ca-pub-XXXXXXXXXXXXXXXX`."""
    env_val = os.getenv("GOOGLE_ADSENSE_CLIENT_ID")
    if raw:
        candidate = raw.strip()
    elif env_val is not None:
        candidate = env_val.strip() or DEFAULT_ADSENSE_CLIENT_ID
    else:
        candidate = DEFAULT_ADSENSE_CLIENT_ID
    m = _ADSENSE_CLIENT_RE.match(candidate)
    if not m:
        return ""
    return f"ca-pub-{m.group(1)}"


def _render_adsense_head_snippet() -> str:
    """Return Google AdSense account meta tag and async script when `GOOGLE_ADSENSE_CLIENT_ID` is configured."""
    client_id = _normalize_adsense_client_id()
    if not client_id:
        return ""
    safe_client = html.escape(client_id, quote=True)
    return (
        f'\n  <meta name="google-adsense-account" content="{safe_client}">\n'
        f'  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={safe_client}" crossorigin="anonymous"></script>'
    )


_ADSENSE_SLOT_RE = re.compile(r"^\d{6,20}$")


def _render_editorial_ad_slot() -> str:
    """Render a single, clearly labeled responsive AdSense unit when both client and slot IDs are configured."""
    client_id = _normalize_adsense_client_id()
    raw_slot = os.getenv("GOOGLE_ADSENSE_SLOT_ID", "").strip()
    if not client_id or not _ADSENSE_SLOT_RE.match(raw_slot):
        return ""
    safe_client = html.escape(client_id, quote=True)
    safe_slot = html.escape(raw_slot, quote=True)
    return f"""
    <aside class="editorial-ad-slot" aria-label="Advertisement">
      <div class="editorial-ad-label">Sponsored · Advertisement</div>
      <ins class="adsbygoogle"
           style="display:block"
           data-ad-client="{safe_client}"
           data-ad-slot="{safe_slot}"
           data-ad-format="auto"
           data-full-width-responsive="true"></ins>
      <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
    </aside>
    """


DEFAULT_BREVO_FORM_ACTION = (
    "https://f7049371.sibforms.com/serve/"
    "MUIFAMGa4ScNHHYfzkJwB-_UxsMW6jIdR5WVQJ9y88SpNwuV6yfzUzpXKCdMe8QQq23kmpFD4uWvZVdkTadNt_aLfhZQiMjl2aP2t_Aa5dwLa1usCLt_YFgEoCDAsBfqJTTRhKsN5uxNzZu9r4oLRVGmKHU0zNbjQan2XrSpZiNm8_DbWQ2dzGCpQ608_iJOXXJUm4bWEoDpWK37EQ=="
)


def _render_subscribe_box_html() -> str:
    """Render the newsletter subscribe box (custom form action via env var, or native Brevo HTML form)."""
    raw_action = os.getenv("NEWSLETTER_FORM_ACTION", "").strip()
    safe_action = _safe_http_url(raw_action) if raw_action else "#"
    if safe_action != "#":
        return f"""
    <section id="subscribe" class="subscribe-box" aria-label="Subscribe to the daily email digest">
      <div class="subscribe-kicker">DAILY EMAIL DIGEST · JABI.IO</div>
      <h3>Receive The GenAI Briefing by Email</h3>
      <p class="subscribe-copy">The daily Top 10 research papers, engineering posts, researcher threads and tech talks, one email per issue.</p>
      <form class="subscribe-form" action="{safe_action}" method="post" target="_blank" rel="noopener noreferrer" onsubmit="return handleSubscribe(event)">
        <input type="email" name="email" class="subscribe-input" placeholder="you@company.com" required aria-label="Email address">
        <button type="submit" class="subscribe-btn">Subscribe →</button>
      </form>
      <div class="subscribe-meta">
        <a href="feed.xml">RSS Feed ↗</a>
        <span>·</span>
        <a href="privacy.html">Privacy</a>
      </div>
    </section>
    """
    brevo_action = _safe_http_url(os.getenv("BREVO_FORM_ACTION", DEFAULT_BREVO_FORM_ACTION).strip() or DEFAULT_BREVO_FORM_ACTION)
    return f"""
    <section id="subscribe" class="subscribe-box" aria-label="Subscribe to The GenAI Briefing">
      <div class="subscribe-kicker">DAILY EMAIL DIGEST · JABI.IO</div>
      <h3>Receive The GenAI Briefing by Email</h3>
      <p class="subscribe-copy">The daily Top 10 research papers, frontier lab engineering posts, researcher threads, and tech talks—delivered every morning via Brevo. Free, zero spam, one-click unsubscribe.</p>
      <form class="subscribe-form" action="{brevo_action}" method="post" target="_blank" rel="noopener noreferrer" onsubmit="return handleSubscribe(event)">
        <input type="email" name="EMAIL" class="subscribe-input" placeholder="you@company.com" required aria-label="Email address">
        <input type="text" name="email_address_check" value="" style="display:none;" tabindex="-1" autocomplete="off" aria-hidden="true">
        <input type="hidden" name="locale" value="en">
        <input type="hidden" name="html_type" value="simple">
        <button type="submit" class="subscribe-btn">Subscribe →</button>
      </form>
      <div class="subscribe-meta">
        <a href="feed.xml">RSS Feed (feed.xml) ↗</a>
        <span>·</span>
        <a href="privacy.html">Privacy</a>
      </div>
    </section>
    """


def _render_rss_feed_xml(archive_map: Dict[str, str], site_url: str = "https://jabi.io") -> str:
    """Render an RSS 2.0 feed (`docs/feed.xml`) of recent daily issues for RSS-to-Email and feed readers."""
    from datetime import timezone, timedelta
    from email.utils import format_datetime

    base = site_url.rstrip("/")
    sgt = timezone(timedelta(hours=8))
    sorted_dates = sorted(archive_map.keys(), reverse=True)
    items_xml: List[str] = []

    for d in sorted_dates[:15]:
        top_items = _parse_top10_items(archive_map[d])
        bullet_lines: List[str] = []
        for it in top_items[:10]:
            link_html = f'<a href="{_safe_http_url(it["url"])}">{html.escape(it["title"])}</a>'
            summary_txt = (it.get("summary") or "").strip()
            if summary_txt:
                bullet_lines.append(f"<li>{link_html} — {html.escape(summary_txt)}</li>")
            else:
                bullet_lines.append(f"<li>{link_html}</li>")
        issue_url = f"{base}/{d}.html"
        if bullet_lines:
            desc_html = (
                f"<ul>{''.join(bullet_lines)}</ul>"
                f'<p><a href="{issue_url}">Read the full edition, researcher threads, podcasts &amp; tech talks on jabi.io →</a></p>'
            )
        else:
            desc_html = f'<p>Daily Generative AI Technical Briefing. <a href="{issue_url}">Read on jabi.io →</a></p>'
        try:
            dt = datetime.strptime(d, "%Y-%m-%d").replace(hour=7, minute=0, second=0, tzinfo=sgt)
            pub_date_rfc822 = format_datetime(dt)
        except ValueError:
            pub_date_rfc822 = html.escape(d)
        items_xml.append(
            f"""    <item>
      <title>The GenAI Briefing — {html.escape(d)}</title>
      <link>{issue_url}</link>
      <guid isPermaLink="true">{issue_url}</guid>
      <pubDate>{html.escape(pub_date_rfc822)}</pubDate>
      <description>{html.escape(desc_html)}</description>
    </item>"""
        )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>The GenAI Briefing (jabi.io)</title>
    <link>{base}/</link>
    <atom:link href="{base}/feed.xml" rel="self" type="application/rss+xml" />
    <description>Curated daily Generative AI research papers, frontier lab engineering, researcher threads on X, audio podcasts, and YouTube tech talks.</description>
    <language>en-us</language>
{chr(10).join(items_xml)}
  </channel>
</rss>
"""


def _render_share_bar_html(page_url: str, page_title: str) -> str:
    """Render a lightweight Swiss/Editorial share & cite bar with zero third-party tracking scripts."""
    safe_url = _safe_http_url(page_url)
    clean_title = _strip_emojis(page_title or "").strip()
    enc_url = quote(page_url, safe="")
    enc_title = quote(clean_title, safe="")

    x_href = html.escape(f"https://x.com/intent/tweet?text={enc_title}&url={enc_url}", quote=True)
    hn_href = html.escape(f"https://news.ycombinator.com/submitlink?u={enc_url}&t={enc_title}", quote=True)
    li_href = html.escape(f"https://www.linkedin.com/sharing/share-offsite/?url={enc_url}", quote=True)

    return (
        '<div class="share-bar" role="region" aria-label="Share or cite this article">'
        '<span class="share-label">Share &amp; Cite</span>'
        f'<a class="share-link" href="{x_href}" target="_blank" rel="noopener noreferrer">Share on X</a>'
        f'<a class="share-link" href="{hn_href}" target="_blank" rel="noopener noreferrer">Submit to HN</a>'
        f'<a class="share-link" href="{li_href}" target="_blank" rel="noopener noreferrer">Share on LinkedIn</a>'
        f'<button type="button" class="share-copy-btn" data-copy-url="{safe_url}" onclick="copyShareUrl(this)">Copy Link</button>'
        "</div>"
    )


def _extract_first_markdown_paragraph(markdown_text: str) -> str:
    """Extract the first prose paragraph from a Markdown essay as clean plain text."""
    blocks = re.split(r"\n\s*\n", _strip_emojis(markdown_text or "").strip())
    for blk in blocks:
        stripped = blk.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("|") or stripped.startswith("```"):
            continue
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", stripped)
        plain = re.sub(r"[`*_~]+", "", plain)
        plain = re.sub(r"\s+", " ", plain).strip()
        if plain:
            return plain
    return ""


def _extract_markdown_excerpt_paragraphs(
    markdown_text: str,
    min_words: int = 100,
    max_words: int = 160,
) -> List[str]:
    """Extract the first 1–2 prose paragraphs from a Markdown essay targeting ~100–160 words."""
    blocks = re.split(r"\n\s*\n", _strip_emojis(markdown_text or "").strip())
    paragraphs: List[str] = []
    total_words = 0

    for blk in blocks:
        stripped = blk.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("|") or stripped.startswith("```"):
            continue
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", stripped)
        plain = re.sub(r"[`*_~]+", "", plain)
        plain = re.sub(r"\s+", " ", plain).strip()
        if not plain:
            continue

        words = plain.split()
        if not paragraphs:
            if len(words) > max_words:
                # Trim cleanly at a sentence boundary within max_words
                cut = " ".join(words[:max_words])
                best_sep = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
                if best_sep > 80:
                    plain = cut[: best_sep + 1]
                else:
                    plain = cut.rstrip(",;:-") + "."
            paragraphs.append(plain)
            total_words = len(plain.split())
            if total_words >= min_words:
                break
        else:
            remaining = max_words - total_words
            if remaining < 25:
                break
            if len(words) <= remaining:
                paragraphs.append(plain)
            else:
                cut = " ".join(words[:remaining])
                best_sep = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
                if best_sep > 50:
                    paragraphs.append(cut[: best_sep + 1])
                else:
                    paragraphs.append(cut.rstrip(",;:-") + ".")
            break

    return paragraphs


def _render_weekly_rss_feed_xml(
    weekly_reports: List[Dict[str, Any]],
    site_url: str = "https://jabi.io",
) -> str:
    """Render an RSS 2.0 feed (`docs/weekly-feed.xml`) of Weekly GenAI Syntheses."""
    from datetime import timedelta, timezone
    from email.utils import format_datetime

    base = site_url.rstrip("/")
    sgt = timezone(timedelta(hours=8))
    items_xml: List[str] = []

    for rep in reversed(weekly_reports):
        wid = str(rep.get("week_id") or "").strip()
        iso_week = int(rep.get("iso_week") or 1)
        iso_year = int(rep.get("iso_year") or 2026)
        date_range = str(rep.get("date_range_label") or wid).strip()
        report_url = f"{base}/weekly-{wid}.html"
        item_title = f"Weekly GenAI Synthesis — Week {iso_week}, {iso_year} ({date_range})"

        # Strict RFC-822 pubDate using the Sunday end date of each ISO week at 08:00 +0800
        try:
            sunday = date.fromisocalendar(iso_year, iso_week, 7)
            dt = datetime(sunday.year, sunday.month, sunday.day, 8, 0, 0, tzinfo=sgt)
            pub_date_rfc822 = format_datetime(dt)
        except ValueError:
            end_d = str(rep.get("end_date") or "").strip()
            try:
                dt = datetime.strptime(end_d, "%Y-%m-%d").replace(hour=8, minute=0, second=0, tzinfo=sgt)
                pub_date_rfc822 = format_datetime(dt)
            except ValueError:
                pub_date_rfc822 = end_d

        first_para = _extract_first_markdown_paragraph(str(rep.get("essay_markdown") or ""))
        dom = rep.get("dominant_cluster") or (
            rep.get("cluster_stats", [{}])[0] if rep.get("cluster_stats") else {}
        )
        cluster_name = str(dom.get("cluster") or "").strip()
        cluster_share = dom.get("share")
        cluster_delta = str(dom.get("delta_label") or "").strip()
        top_cluster_clause = ""
        if cluster_name:
            share_txt = f" ({cluster_share:.0f}% share" if isinstance(cluster_share, (int, float)) else ""
            if share_txt and cluster_delta:
                share_txt += f", {cluster_delta})"
            elif share_txt:
                share_txt += ")"
            top_cluster_clause = f"<p><strong>Top Engineering Cluster:</strong> {html.escape(cluster_name)}{html.escape(share_txt)}</p>"

        desc_parts: List[str] = []
        if first_para:
            desc_parts.append(f"<p>{html.escape(first_para)}</p>")
        if top_cluster_clause:
            desc_parts.append(top_cluster_clause)
        desc_parts.append(
            f'<p><a href="{report_url}">Read the full weekly synthesis &amp; trend table on jabi.io →</a></p>'
        )
        desc_html = "".join(desc_parts)

        items_xml.append(
            f"""    <item>
      <title>{html.escape(item_title)}</title>
      <link>{report_url}</link>
      <guid isPermaLink="true">{report_url}</guid>
      <pubDate>{html.escape(pub_date_rfc822)}</pubDate>
      <description>{html.escape(desc_html)}</description>
    </item>"""
        )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>The GenAI Briefing — Weekly Synthesis (jabi.io)</title>
    <link>{base}/weekly.html</link>
    <atom:link href="{base}/weekly-feed.xml" rel="self" type="application/rss+xml" />
    <description>Weekly Generative AI analytical syntheses: cross-day deduplicated theme distributions, week-over-week shifts, velocity-ranked pivotal developments, and entity momentum.</description>
    <language>en-us</language>
{chr(10).join(items_xml)}
  </channel>
</rss>
"""


SITE_URL = "https://jabi.io"
DEFAULT_CONTACT_EMAIL = "editor@jabi.io"
_EMAIL_RE = re.compile(r"^[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"']+$")


def _footer_trust_links() -> str:
    """Shared navigation and trust-page links rendered in every page footer."""
    return (
        '<a href="guides.html">Guides</a> · '
        '<a href="weekly.html">Weekly</a> · '
        '<a href="about.html">About</a> · '
        '<a href="faq.html">FAQ</a> · '
        '<a href="contact.html">Contact</a> · <a href="terms.html">Terms</a> · '
        '<a href="privacy.html">Privacy</a>'
    )


def _strip_html_tags(raw_html: str) -> str:
    """Strip HTML tags and unescape entities for plain-text Schema.org fields."""
    if not raw_html:
        return ""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw_html)).split())


_TRAILING_DANGLING_WORDS = {
    "a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "via", "with",
}


def _trim_at_word_boundary(text: str, max_len: int) -> str:
    """Trim text cleanly at a word boundary without dangling punctuation, unclosed parens, or trailing stopwords."""
    clean = " ".join((text or "").split()).strip(" :—-,;|")
    if len(clean) <= max_len:
        return clean
    cut = clean[:max_len]
    sp = cut.rfind(" ")
    if sp >= max_len // 2:
        cut = cut[:sp]
    if cut.count("(") > cut.count(")"):
        cut = cut[: cut.rfind("(")].rstrip()
    cut = cut.rstrip(" :—-,;|.")
    words = cut.split()
    while len(words) > 2 and words[-1].lower().rstrip(".,;:-") in _TRAILING_DANGLING_WORDS:
        words.pop()
    return " ".join(words).rstrip(" :—-,;|.")


def _build_daily_seo_meta(current_date: str, top10_items: List[Dict[str, str]]) -> Tuple[str, str]:
    """Build a concise keyword-rich <title> (~50-68 chars) and unique <meta name='description'> (~135-160 chars)."""
    suffix = f" — GenAI Briefing ({current_date})"
    if top10_items:
        lead_raw = " ".join((top10_items[0].get("title") or "").split())
        budget = max(20, 68 - len(suffix))
        if ":" in lead_raw:
            prefix = lead_raw.split(":", 1)[0].strip()
            if 12 <= len(prefix) <= budget:
                short_lead = prefix
            else:
                short_lead = _trim_at_word_boundary(lead_raw, budget)
        else:
            short_lead = _trim_at_word_boundary(lead_raw, budget)
        seo_title = f"{short_lead}{suffix}"

        lead_titles = [
            _trim_at_word_boundary(it.get("title", ""), 52)
            for it in top10_items[:3]
            if (it.get("title") or "").strip()
        ]
        prefix_desc = f"GenAI Briefing ({current_date}): "
        joined = "; ".join(lead_titles)
        candidate = f"{prefix_desc}{joined}"
        if len(candidate) < 120:
            candidate = f"{candidate} — plus AI research papers, frontier lab engineering, X threads & tech talks."
        elif len(candidate) < 142:
            candidate = f"{candidate} — daily AI research & engineering digest."
        if len(candidate) > 160:
            candidate = _trim_at_word_boundary(candidate, 159) + "."
        seo_desc = candidate
    else:
        seo_title = f"The GenAI Briefing — {current_date}"
        seo_desc = (
            f"The GenAI Briefing for {current_date}: Top 10 Generative AI research papers, "
            "frontier lab engineering, researcher threads, podcasts, and tech talks."
        )
    return seo_title, seo_desc


def _build_guide_seo_title(full_title: str) -> str:
    """Build a concise <= 68 char SEO <title> for an evergreen guide while keeping the full title in <h1>."""
    suffix = " — The GenAI Briefing"
    budget = 68 - len(suffix)
    base = full_title.split(":", 1)[0].strip() if ":" in full_title else full_title.strip()
    short_base = _trim_at_word_boundary(base, budget)
    return f"{short_base}{suffix}"


def _render_jsonld_script(payload: Dict[str, Any] | None) -> str:
    """Serialize Schema.org JSON-LD safely, escaping `</` so it can never break out of `<script>`."""
    if not payload:
        return ""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    safe_json = raw.replace("</", "<\\/")
    return f'\n  <script type="application/ld+json">{safe_json}</script>'


def _schema_organization() -> Dict[str, Any]:
    return {
        "@type": "Organization",
        "@id": f"{SITE_URL}/#organization",
        "name": "The GenAI Briefing",
        "url": f"{SITE_URL}/",
        "logo": f"{SITE_URL}/assets/logo.png",
    }


def _schema_editorial_team() -> Dict[str, Any]:
    return {
        "@type": "Organization",
        "name": "The GenAI Briefing Editorial Team",
        "url": f"{SITE_URL}/about.html",
    }


def _schema_breadcrumbs(items: List[Tuple[str, str]]) -> Dict[str, Any]:
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "name": name,
                "item": url,
            }
            for idx, (name, url) in enumerate(items, start=1)
        ],
    }


def _seo_head(
    page: str,
    title: str,
    description: str,
    canonical_page: str | None = None,
    noindex: bool = False,
    og_type: str = "website",
    jsonld: Dict[str, Any] | None = None,
) -> str:
    """Canonical URL, optional robots noindex, meta description, Open Graph, Twitter Card, and JSON-LD."""
    target_page = canonical_page or page
    path = "" if target_page == "index.html" else target_page
    canonical = html.escape(f"{SITE_URL}/{path}", quote=True)
    safe_title = html.escape(title, quote=True)
    desc = html.escape(description, quote=True)
    safe_og_type = html.escape(og_type, quote=True)
    robots_line = '\n  <meta name="robots" content="noindex, follow">' if noindex else ""
    jsonld_line = _render_jsonld_script(jsonld)
    return (
        f'<meta name="description" content="{desc}">{robots_line}\n'
        f'  <link rel="canonical" href="{canonical}">\n'
        f'  <link rel="icon" type="image/png" href="assets/favicon.png">\n'
        f'  <link rel="apple-touch-icon" href="assets/apple-touch-icon.png">\n'
        f'  <meta property="og:type" content="{safe_og_type}">\n'
        f'  <meta property="og:site_name" content="The GenAI Briefing">\n'
        f'  <meta property="og:title" content="{safe_title}">\n'
        f'  <meta property="og:url" content="{canonical}">\n'
        f'  <meta property="og:description" content="{desc}">\n'
        f'  <meta property="og:image" content="{SITE_URL}/assets/logo.png">\n'
        f'  <meta name="twitter:card" content="summary">\n'
        f'  <meta name="twitter:title" content="{safe_title}">\n'
        f'  <meta name="twitter:description" content="{desc}">\n'
        f'  <meta name="twitter:image" content="{SITE_URL}/assets/logo.png">{jsonld_line}'
    )


def _detect_duplicate_digests(archive_map: Dict[str, str]) -> Dict[str, str]:
    """Detect duplicate historical digests by fingerprinting Top 10 URLs/titles; map duplicate_date -> canonical_date."""
    seen_fingerprints: Dict[Tuple[Tuple[str, str], ...], str] = {}
    duplicates: Dict[str, str] = {}
    for arch_date in sorted(archive_map.keys()):
        items = _parse_top10_items(archive_map[arch_date])
        if items:
            fp = tuple(
                (it["url"].strip().rstrip("/").lower(), it["title"].strip().lower())
                for it in items[:10]
            )
        else:
            fp = (("raw", " ".join(archive_map[arch_date].split())[:500]),)
        if fp in seen_fingerprints:
            duplicates[arch_date] = seen_fingerprints[fp]
        else:
            seen_fingerprints[fp] = arch_date
    return duplicates


def _render_robots_txt() -> str:
    """Allow all crawlers (explicitly including Google AdSense crawlers) and point to the sitemap."""
    return (
        "User-agent: Mediapartners-Google\n"
        "Allow: /\n\n"
        "User-agent: Google-Display-Ads-Bot\n"
        "Allow: /\n\n"
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {SITE_URL}/sitemap.xml\n"
    )


def _render_sitemap_xml(
    archive_dates: List[str],
    latest_date: str,
    duplicate_dates: Set[str] | None = None,
    weekly_reports: List[Dict[str, Any]] | None = None,
) -> str:
    """Render `docs/sitemap.xml` restricted strictly to original editorial content: homepage, guides, weekly syntheses, About, and FAQ."""
    entries: List[Tuple[str, str]] = [(f"{SITE_URL}/", latest_date)]
    entries.append((f"{SITE_URL}/guides.html", latest_date))
    for guide in EVERGREEN_GUIDES:
        entries.append((f"{SITE_URL}/{guide['slug']}.html", guide.get("updated_at") or latest_date))
    if weekly_reports:
        entries.append((f"{SITE_URL}/weekly.html", latest_date))
        for rep in reversed(weekly_reports):
            wid = rep["week_id"]
            mod = rep.get("end_date") or latest_date
            entries.append((f"{SITE_URL}/weekly-{wid}.html", mod))
    for page in ("about", "faq"):
        entries.append((f"{SITE_URL}/{page}.html", latest_date))
    body = "\n".join(
        f"  <url><loc>{html.escape(loc)}</loc><lastmod>{html.escape(mod)}</lastmod></url>"
        for loc, mod in entries
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n"
    )


def _render_static_page_html(
    page_key: str,
    filename: str,
    title: str,
    description: str,
    kicker: str,
    body_html: str,
    latest_date: str,
    include_adsense: bool = True,
    h1_text: str | None = None,
    jsonld: Dict[str, Any] | None = None,
) -> str:
    """Shared layout for About / FAQ / Contact / Terms / Guides. AdSense head snippet is controlled via `include_adsense`."""
    adsense_snippet = _render_adsense_head_snippet() if include_adsense else ""
    heading = h1_text or kicker
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(title)}</title>
  {_seo_head(filename, title, description, jsonld=jsonld)}{adsense_snippet}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page=page_key, latest_date=latest_date)}
    <div class="section-head">
      <h1 class="page-h1">{html.escape(heading)}</h1>
      <span>JABI.IO</span>
    </div>
    {body_html}
    {_render_subscribe_box_html()}
    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · {html.escape(kicker.upper())}</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="{html.escape(latest_date)}.html">Latest Issue</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


def _p(text: str) -> str:
    return f'<p class="briefing-summary">{text}</p>'


def _render_about_page_html(latest_date: str) -> str:
    """Render `docs/about.html` with >= 400 words of original publisher, editorial, and verification policy prose."""
    body = "\n".join(
        [
            '<div class="guide-article">',
            "<h2>Editorial Mission</h2>",
            _p(
                "<strong>The GenAI Briefing</strong> (<a href=\"https://jabi.io\">jabi.io</a>) is an independent "
                "technical publication written and edited for software engineers, machine learning practitioners, "
                "researchers, and engineering leaders who build and operate generative AI systems in production. "
                "Our core work centers on original <a href=\"guides.html\">Evergreen Engineering Guides</a>, "
                "<a href=\"weekly.html\">Weekly Technical Syntheses</a>, and curated daily signal briefings "
                "designed for deep technical reading rather than engagement bait."
            ),
            _p(
                "Modern generative AI moves across dozens of fragmented channels simultaneously: arXiv and Hugging Face "
                "Daily Papers publish hundreds of preprints each week, frontier laboratories release model weights and "
                "system cards without a unified schedule, and critical implementation lessons surface first in "
                "engineering postmortems, researcher notes, or conference lectures. Our editorial mission is to separate "
                "durable architectural advances—such as inference quantization, agent harness engineering, retrieval "
                "hygiene, structured decoding, and evaluation methodology—from recycled press releases and marketing hype."
            ),
            "<h2>Original Guides &amp; Weekly Technical Syntheses</h2>",
            _p(
                "Our flagship library of <a href=\"guides.html\">Evergreen Engineering Guides</a> provides long-form, "
                "practitioner-focused technical references covering production LLM architecture: agent harness design, "
                "multi-agent orchestration, MCP server security, vLLM and SGLang serving, prompt caching, quantization, "
                "context engineering, memory architectures, observability, and post-training. Each guide is authored and "
                "maintained by The GenAI Briefing Editorial Team with concrete failure modes, implementation trade-offs, "
                "and operational checklists."
            ),
            _p(
                "Complementing our evergreen library, our <a href=\"weekly.html\">Weekly Technical Syntheses</a> analyze "
                "cross-day engineering trends across qualifying weeks, tracking cluster distribution shifts, week-over-week "
                "momentum, high-impact research releases, and concrete production takeaways for ML platform teams."
            ),
            "<h2>Editorial Curation &amp; Primary-Source Verification</h2>",
            _p(
                "Every technical entry and citation draws from a transparent set of primary sources: Hugging Face Daily "
                "Papers, arXiv (cs.CL and cs.AI), official engineering blogs from OpenAI, Anthropic, Google DeepMind, "
                "Google AI, and independent practitioners such as Simon Willison and Lilian Weng, alongside vetted "
                "engineering discussions, podcasts, and technical talks from Stanford CS25, Google Cloud Tech, IBM "
                "Technology, LangChain, and The Pragmatic Engineer."
            ),
            _p(
                "We enforce strict editorial review and primary-source verification standards across every publication "
                "tier. First, every cited paper, release, or engineering note links directly to its primary source so "
                "readers can inspect empirical tables, code, and caveats immediately. Second, we deduplicate recurring "
                "stories across editions and filter out off-topic community noise, promotional boilerplate, and broken "
                "redirects. Third, we never fabricate quotes, synthetic community comments, or unverified benchmark claims."
            ),
            "<h2>Corrections Policy</h2>",
            _p(
                "Accuracy matters more than speed. If any guide, weekly synthesis, or daily briefing contains a "
                "misattributed claim, a broken primary-source link, a truncated technical summary, or a factual error, "
                "readers can report it directly through our <a href=\"contact.html\">Contact page</a>. The editorial "
                "desk reviews correction requests promptly and updates affected pages directly when a substantive error "
                "is confirmed."
            ),
            "<h2>Advertising Independence</h2>",
            _p(
                "The GenAI Briefing is free to read and open via public RSS without paywalls or mandatory registration. "
                "To cover hosting and editorial infrastructure costs, clearly labeled advertisements served by Google "
                "AdSense may appear exclusively on our original editorial pages—the Front Page, Evergreen Engineering "
                "Guides, and Weekly Technical Syntheses. Advertising partners have zero influence over story selection, "
                "ranking order, guide topics, or technical commentary. Daily archive pages, directory indexes (Podcasts "
                "and Tech Talks), and publisher trust pages (About, FAQ, Contact, Terms of Service, and Privacy Policy) "
                "are kept completely free of advertising scripts."
            ),
            "</div>",
        ]
    )
    about_title = "About & Editorial Policy — The GenAI Briefing (jabi.io)"
    about_desc = (
        "About The GenAI Briefing (jabi.io): editorial mission, original engineering guides, "
        "primary-source verification standards, corrections policy, and advertising independence."
    )
    about_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "AboutPage",
                "name": "About & Editorial Policy",
                "description": about_desc,
                "url": f"{SITE_URL}/about.html",
                "publisher": _schema_organization(),
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("About", f"{SITE_URL}/about.html"),
            ]),
        ],
    }
    return _render_static_page_html(
        "about",
        "about.html",
        about_title,
        about_desc,
        "About & Editorial Policy",
        body,
        latest_date,
        include_adsense=False,
        jsonld=about_jsonld,
    )


def _render_faq_page_html(latest_date: str) -> str:
    qa = [
        (
            "What is The GenAI Briefing?",
            'An independent technical publication (<a href="about.html">read our full editorial policy</a>) authored '
            "and curated by The GenAI Briefing Editorial Team. We publish original long-form Evergreen Engineering "
            "Guides, Weekly Technical Syntheses analyzing architectural shifts, and curated daily briefings covering "
            "generative AI research papers, frontier lab engineering posts, podcasts, and recorded talks.",
        ),
        (
            "Who is it for?",
            "Software engineers, ML practitioners, researchers, and technical leaders who build or operate generative AI "
            "systems in production. Every guide and synthesis assumes engineering familiarity and focuses on concrete "
            "architectural trade-offs, failure modes, and empirical benchmarks rather than introductory explainers.",
        ),
        (
            "What are the Evergreen Engineering Guides?",
            'Our <a href="guides.html">Evergreen Engineering Guides</a> are original, in-depth technical references '
            "covering durable production topics—including agent harness engineering, multi-agent orchestration, MCP "
            "server security, vLLM and SGLang serving, prompt caching, LLM inference and quantization, context "
            "engineering beyond naive RAG, production evaluation harnesses, observability, and post-training.",
        ),
        (
            "What are the Weekly Technical Syntheses?",
            'Each qualifying week, our <a href="weekly.html">Weekly Technical Syntheses</a> consolidate cross-day '
            "developments into an original editorial essay, cluster distribution table with week-over-week deltas, "
            "velocity-ranked pivotal developments, entity momentum ledger, and links to matching Evergreen Guides.",
        ),
        (
            "When is a new daily edition published?",
            "Daily editions are published every morning around 06:45 Singapore time (22:45 UTC). Each daily edition "
            "has its own permanent archive page, and past issues are accessible from the archive table on the front page.",
        ),
        (
            "How are stories selected and reviewed?",
            "Our editorial curation workflow tracks primary technical sources—including arXiv, Hugging Face Daily "
            "Papers, frontier lab engineering blogs, and vetted engineering discussions—deduplicates recurring items "
            "across editions, filters out off-topic community noise, and ranks candidates by technical substance, "
            "reproducibility, and practitioner signal while balancing research, engineering, and lab releases.",
        ),
        (
            "How do you handle primary-source verification and corrections?",
            "Every cited paper, lab announcement, and engineering post links directly to its primary source so readers "
            "can verify claims, tables, and code directly. If you spot a factual error, misattribution, or broken "
            'link in any guide, weekly report, or daily briefing, report it via the <a href="contact.html">Contact '
            'page</a> and our editorial desk will review and update it promptly. See our '
            '<a href="about.html">About &amp; Editorial Policy</a> for full details.',
        ),
        (
            "Where can I find talks and podcasts?",
            'The <a href="tech-talks.html">Tech Talks Index</a> lists recent YouTube lectures and keynotes grouped by '
            'channel, and the <a href="podcasts.html">Podcasts Index</a> lists recent episodes of AI engineering shows. '
            "Both are linked in the navigation bar on every page.",
        ),
        (
            "How do I follow The GenAI Briefing?",
            "Subscribe to the free daily email edition using the signup form at the bottom of any page (delivered every "
            'morning via Brevo), add our daily RSS feed (<a href="feed.xml">jabi.io/feed.xml</a>) or weekly synthesis '
            'RSS feed (<a href="weekly-feed.xml">jabi.io/weekly-feed.xml</a>) to any feed reader, or bookmark the front page.',
        ),
        (
            "Which pages display advertisements, and how is privacy handled?",
            "Clearly labeled advertisements served by Google AdSense may appear only on our original editorial pages: "
            "the Front Page, Evergreen Engineering Guides, and Weekly Technical Syntheses. Daily archive digests, "
            "directory indexes (Podcasts and Tech Talks), and publisher trust or legal pages (About, FAQ, Contact, "
            "Terms, Privacy) carry zero advertising scripts. Details and opt-out links are in the "
            '<a href="privacy.html">Privacy Policy</a>, and your theme and font-size choices stay in browser localStorage.',
        ),
        (
            "Is the content free to reuse?",
            "Original guides, weekly syntheses, and editorial notes are provided for reading and technical discussion "
            "with attribution. Linked papers, articles, and videos belong to their respective authors. See the "
            '<a href="terms.html">Terms of Service</a> for details.',
        ),
    ]
    blocks: List[str] = []
    for q, a in qa:
        blocks.append(f'<h3 class="note-title">{html.escape(q)}</h3>\n{_p(a)}')
    body = "\n".join(blocks)
    faq_jsonld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "url": f"{SITE_URL}/faq.html",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": _strip_html_tags(a),
                },
            }
            for q, a in qa
        ],
    }
    return _render_static_page_html(
        "faq",
        "faq.html",
        "FAQ and Reading Guide — The GenAI Briefing (jabi.io)",
        "Frequently asked questions and a reading guide for The GenAI Briefing daily generative AI technical publication.",
        "FAQ and Reading Guide",
        body,
        latest_date,
        include_adsense=False,
        jsonld=faq_jsonld,
    )


def _render_contact_page_html(latest_date: str) -> str:
    raw_email = os.getenv("CONTACT_EMAIL", "").strip()
    contact_email = raw_email if (raw_email and _EMAIL_RE.match(raw_email)) else DEFAULT_CONTACT_EMAIL
    safe_email = html.escape(contact_email, quote=True)
    body = "\n".join(
        [
            _p(
                "To report a factual error, flag a broken link, suggest a primary technical source, or submit a privacy "
                "request, contact the editorial desk by email below. Please include the issue date and the "
                "entry URL when reporting a correction."
            ),
            _p(f'<strong>Editorial Email:</strong> <a href="mailto:{safe_email}">{safe_email}</a>'),
            _p(
                "Publisher: The GenAI Briefing (jabi.io). Editorial corrections and source suggestions are reviewed "
                "within a few business days."
            ),
        ]
    )
    return _render_static_page_html(
        "contact",
        "contact.html",
        "Contact — The GenAI Briefing (jabi.io)",
        "How to contact The GenAI Briefing editorial desk for corrections, source suggestions, and privacy requests.",
        "Contact",
        body,
        latest_date,
        include_adsense=False,
    )


def _render_terms_page_html(latest_date: str) -> str:
    sections = [
        ("Use of the Site", "The GenAI Briefing (jabi.io) is provided for personal, informational reading. You may link to and quote short excerpts of the pages with attribution. You may not scrape the site in a way that degrades it for others."),
        ("No Warranty", "Content is provided as is. Technical summaries are edited for brevity and may omit context from the underlying primary source. Nothing here is professional, financial or legal advice. Verify important claims against the linked primary sources."),
        ("Third-Party Content and Links", "Headlines, excerpts and links point to material owned by others, including papers, articles, discussions, podcasts and videos. That material remains the property of its authors and is subject to their terms. We are not responsible for the content or availability of external sites."),
        ("Intellectual Property", "The layout, selection and original text of this site are the work of the publisher. Third-party names and trademarks belong to their owners and are used only to identify them."),
        ("Advertising", "Content pages may display advertisements served by Google AdSense and similar partners. Ads are labeled and do not influence which stories are selected. See the Privacy Policy for cookie and opt-out details."),
        ("Changes to These Terms", "These terms may be updated from time to time. The version on this page is the current one."),
        ("Contact", "Questions about these terms can be sent through the Contact page."),
    ]
    body = "\n".join(
        f'<h3 class="note-title">{html.escape(h)}</h3>\n{_p(html.escape(t))}' for h, t in sections
    )
    return _render_static_page_html(
        "terms",
        "terms.html",
        "Terms of Service — The GenAI Briefing (jabi.io)",
        "Terms of Service for The GenAI Briefing (jabi.io).",
        "Terms of Service",
        body,
        latest_date,
        include_adsense=False,
    )


def _render_privacy_page_html(latest_date: str, include_adsense: bool = False) -> str:
    """Render `docs/privacy.html` with Privacy, Email, and Google AdSense disclosures. AdSense scripts are omitted by default."""
    adsense_snippet = _render_adsense_head_snippet() if include_adsense else ""
    privacy_title = "Privacy Policy — The GenAI Briefing (jabi.io)"
    privacy_desc = "Privacy policy for jabi.io: email, cookies, Google AdSense and reader data."
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(privacy_title)}</title>
  {_seo_head('privacy.html', privacy_title, privacy_desc)}{adsense_snippet}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page="privacy", latest_date=latest_date)}
    <h1 class="page-h1">Privacy Policy — The GenAI Briefing</h1>

    <div class="section-head">
      <h2>I. About The GenAI Briefing (jabi.io)</h2>
      <span>EDITORIAL MISSION</span>
    </div>
    <p class="briefing-summary">
      <strong>The GenAI Briefing</strong> (<a href="https://jabi.io">jabi.io</a>) is an independent daily technical publication curating high-signal Generative AI research papers, frontier AI lab engineering posts, practitioner discussions, AI engineering podcasts, and YouTube technical keynotes. See our <a href="about.html">About &amp; Editorial Policy</a> page for details.
    </p>

    <div class="section-head">
      <h2>II. RSS Feed, Email Digest &amp; Reader Privacy</h2>
      <span>ZERO-SPAM GUARANTEE</span>
    </div>
    <p class="briefing-summary">
      Readers can subscribe to the daily email edition using the signup form on any page (delivered via Brevo) or follow our public RSS feed (<a href="feed.xml"><code>https://jabi.io/feed.xml</code></a>). Email addresses submitted through the signup form are processed by Brevo solely to deliver The GenAI Briefing; they are never sold and include one-click unsubscribe in every issue. Reading preferences (such as Paper/Sepia/Ink theme palette and font size) are stored locally in your browser via <code>localStorage</code>.
    </p>

    <div class="section-head">
      <h2>III. Advertising &amp; Google AdSense Disclosure</h2>
      <span>COOKIE &amp; DART POLICY</span>
    </div>
    <p class="briefing-summary">
      To keep The GenAI Briefing free for engineers and researchers worldwide, content pages on <strong>jabi.io</strong> may display clearly labeled advertisements served by Google AdSense and third-party advertising partners.
    </p>
    <p class="briefing-summary">
      Third-party vendors, including Google, use cookies (such as the Google DART cookie) to serve ads based on a user&#x27;s prior visits to <strong>jabi.io</strong> or other websites on the internet. Google&#x27;s use of advertising cookies enables it and its partners to serve ads to users based on their visit to this site and/or other sites on the internet. Users may opt out of personalized advertising at any time by visiting <a href="https://adssettings.google.com" target="_blank" rel="noopener noreferrer">Google Ads Settings</a> or <a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener noreferrer">aboutads.info</a>.
    </p>

    <div class="section-head">
      <h2>IV. Contact &amp; Editorial Corrections</h2>
      <span>PUBLISHER DESK</span>
    </div>
    <p class="briefing-summary">
      For editorial inquiries, paper submissions, or privacy requests, use the <a href="contact.html">Contact page</a>. See also our <a href="terms.html">Terms of Service</a>.
    </p>

    {_render_subscribe_box_html()}

    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · PRIVACY POLICY</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


_GUIDE_TRACK_ORDER: Tuple[str, ...] = (
    "Agents & Security",
    "Inference & Serving",
    "Retrieval & Decoding",
    "Evals & Training",
)

_MATH_ALLOWED_WORDS = frozenset({"lt", "gt", "amp", "log", "exp", "min", "max", "sin", "cos", "lim", "mod"})
_LATEX_SYMBOL_MAP: Tuple[Tuple[str, str], ...] = (
    (r"\\times", "×"),
    (r"\\dots", "…"),
    (r"\\ldots", "…"),
    (r"\\cdots", "⋯"),
    (r"\\infty", "∞"),
    (r"\\le\b", "≤"),
    (r"\\ge\b", "≥"),
    (r"\\approx", "≈"),
    (r"\\pm", "±"),
    (r"\\cdot", "·"),
)


def _slugify_heading(text: str) -> str:
    plain = html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")
    return slug or "section"


def _format_guide_inline_math(html_text: str) -> str:
    """Convert inline LaTeX math like `$K$`, `$O(1)$`, `$-\\infty$` into `<var>` outside `<pre>`/`<code>`."""
    if not html_text or "$" not in html_text:
        return html_text

    def _replace_math(match: re.Match) -> str:
        expr = match.group(1)
        # Reject currency spans containing prose words (e.g. "$0.05 request into a $4.00")
        for word_m in re.finditer(r"(?<!\\)\b([a-z]{3,})\b", expr):
            if word_m.group(1) not in _MATH_ALLOWED_WORDS:
                return match.group(0)
        rendered = expr
        for pat, sym in _LATEX_SYMBOL_MAP:
            rendered = re.sub(pat, sym, rendered)
        rendered = re.sub(r"(^|[\s(])-(?=[∞0-9A-Za-z])", r"\1−", rendered)
        return f"<var>{rendered}</var>"

    parts = re.split(r"(?is)(<pre\b[^>]*>.*?</pre>|<code\b[^>]*>.*?</code>)", html_text)
    for idx in range(0, len(parts), 2):
        if "$" in parts[idx]:
            parts[idx] = re.sub(r"\$([^\s$][^$]{0,44}[^\s$]|[^\s$])\$", _replace_math, parts[idx])
    return "".join(parts)


def _enhance_guide_html(rendered_html: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Add unique `#id` anchors to `<h2>` tags (returning TOC items), wrap tables & code blocks, and format math."""
    toc_items: List[Tuple[str, str]] = []
    used_ids: Dict[str, int] = {}

    def _inject_h2_id(match: re.Match) -> str:
        attrs = match.group(1) or ""
        inner = match.group(2)
        base_slug = _slugify_heading(inner)
        count = used_ids.get(base_slug, 0) + 1
        used_ids[base_slug] = count
        final_id = base_slug if count == 1 else f"{base_slug}-{count}"
        label = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        toc_items.append((final_id, label))
        if re.search(r'\bid="', attrs):
            return match.group(0)
        return f'<h2{attrs} id="{html.escape(final_id)}">{inner}</h2>'

    enhanced = re.sub(r"(?is)<h2([^>]*)>(.*?)</h2>", _inject_h2_id, rendered_html)
    enhanced = _format_guide_inline_math(enhanced)
    enhanced = re.sub(
        r"(?is)(<table\b[^>]*>.*?</table>)",
        r'<div class="table-scroll">\1</div>',
        enhanced,
    )
    enhanced = re.sub(
        r"(?is)(<pre\b[^>]*>.*?</pre>)",
        r'<div class="code-block-wrap"><button type="button" class="code-copy-btn" onclick="copyCodeBlock(this)" aria-label="Copy code">Copy</button>\1</div>',
        enhanced,
    )
    return enhanced, toc_items


def _select_related_guides(
    guide: Dict[str, Any], all_guides: List[Dict[str, Any]], limit: int = 4
) -> List[Dict[str, Any]]:
    """Rank related guides by shared track (+3) and keyword overlap (+1 each)."""
    slug = guide.get("slug")
    track = str(guide.get("track") or "").strip().lower()
    kws = {str(k).strip().lower() for k in (guide.get("keywords") or []) if str(k).strip()}
    order = int(guide.get("order", 999))

    scored: List[Tuple[int, int, int, Dict[str, Any]]] = []
    for other in all_guides:
        if other.get("slug") == slug:
            continue
        other_track = str(other.get("track") or "").strip().lower()
        other_kws = {str(k).strip().lower() for k in (other.get("keywords") or []) if str(k).strip()}
        score = (3 if track and other_track == track else 0) + len(kws & other_kws)
        other_order = int(other.get("order", 999))
        scored.append((-score, abs(other_order - order), other_order, other))

    scored.sort(key=lambda row: (row[0], row[1], row[2]))
    return [row[3] for row in scored[:limit]]


def _render_guides_index_html(latest_date: str) -> str:
    """Render `docs/guides.html` listing all original Evergreen Engineering Guides with track filters."""
    track_counts: Dict[str, int] = {}
    for g in EVERGREEN_GUIDES:
        trk = str(g.get("track") or g.get("kicker") or "Engineering").strip()
        track_counts[trk] = track_counts.get(trk, 0) + 1

    ordered_tracks: List[str] = [t for t in _GUIDE_TRACK_ORDER if track_counts.get(t)]
    for t in track_counts:
        if t not in ordered_tracks:
            ordered_tracks.append(t)

    track_pills: List[str] = [
        f'<button type="button" class="filter-pill active" data-track-pill="all" onclick="filterGuides(\'all\')">All ({len(EVERGREEN_GUIDES)})</button>'
    ]
    for trk in ordered_tracks:
        safe_trk = html.escape(trk, quote=True)
        track_pills.append(
            f'<button type="button" class="filter-pill" data-track-pill="{safe_trk}" onclick="filterGuides(this.getAttribute(\'data-track-pill\'))">{html.escape(trk)} ({track_counts[trk]})</button>'
        )
    filter_bar_html = (
        f'<div class="filter-bar" role="group" aria-label="Filter guides by engineering track">{"".join(track_pills)}</div>'
    )

    cards: List[str] = []
    for idx, g in enumerate(EVERGREEN_GUIDES, start=1):
        word_count = len(g["body_markdown"].split())
        trk = str(g.get("track") or g.get("kicker") or "Engineering").strip()
        cards.append(
            f"""
            <article class="guide-card" data-track="{html.escape(trk, quote=True)}">
              <div class="guide-kicker">
                <span>{idx:02d} · {html.escape(trk)}</span>
                <span class="muted">· {html.escape(g['kicker'])}</span>
                <span class="muted">· {html.escape(g['reading_time'])} ({word_count:,} words)</span>
                <span class="muted">· Updated {html.escape(g['updated_at'])}</span>
              </div>
              <h3><a href="{html.escape(g['slug'])}.html">{html.escape(g['title'])}</a></h3>
              <p class="briefing-summary">{html.escape(g['subtitle'])}</p>
              <div class="briefing-actions">
                <a href="{html.escape(g['slug'])}.html">Read Full Guide →</a>
              </div>
            </article>
            """
        )

    body = (
        '<div class="editorial-callout">'
        '<h3>Original Technical Deep Dives</h3>'
        '<p>Long-form engineering references written for practitioners building production LLM systems: '
        'architectural trade-offs, failure modes, and operational checklists that stay relevant beyond any single news cycle.</p>'
        '</div>'
        f'{filter_bar_html}'
        f'<div class="guide-list">{"".join(cards)}</div>'
    )
    guides_title = "Evergreen Engineering Guides — The GenAI Briefing (jabi.io)"
    guides_desc = (
        "Original Generative AI engineering guides on agent harnesses, multi-agent orchestration, MCP security, "
        "vLLM/SGLang serving, prompt caching, quantization, RAG, memory, observability, and post-training."
    )
    guides_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": "Evergreen Generative AI Engineering Guides",
                "description": guides_desc,
                "url": f"{SITE_URL}/guides.html",
                "publisher": _schema_organization(),
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("Guides", f"{SITE_URL}/guides.html"),
            ]),
        ],
    }
    return _render_static_page_html(
        "guides",
        "guides.html",
        guides_title,
        guides_desc,
        "Evergreen Engineering Guides",
        body,
        latest_date,
        include_adsense=True,
        h1_text="Evergreen Generative AI Engineering Guides",
        jsonld=guides_jsonld,
    )


def _render_guide_article_html(guide: Dict[str, Any], latest_date: str) -> str:
    """Render an individual evergreen guide article page (`docs/{slug}.html`)."""
    slug = guide["slug"]
    filename = f"{slug}.html"
    seo_title = _build_guide_seo_title(guide["title"])
    raw_rendered_body = _harden_rendered_markdown_html(
        markdown.markdown(
            guide["body_markdown"],
            extensions=["extra", "tables", "sane_lists"],
        )
    )
    rendered_body, toc_items = _enhance_guide_html(raw_rendered_body)
    word_count = len(guide["body_markdown"].split())
    track = str(guide.get("track") or guide.get("kicker") or "Engineering").strip()

    toc_html = ""
    if toc_items:
        toc_links = "".join(
            f'<li><a href="#{html.escape(sec_id)}">{html.escape(sec_label)}</a></li>'
            for sec_id, sec_label in toc_items
        )
        toc_html = (
            '<nav class="guide-toc" aria-label="Table of contents">'
            '<div class="guide-toc-title">In This Guide</div>'
            f'<ol>{toc_links}</ol>'
            '</nav>'
        )

    # Prev / Next series navigation ordered by guide `order`
    prev_link = '<span style="color:var(--ink-muted);">← Start of Series</span>'
    next_link = '<span style="color:var(--ink-muted);">End of Series →</span>'
    curr_idx = next((i for i, g in enumerate(EVERGREEN_GUIDES) if g["slug"] == slug), -1)
    if curr_idx > 0:
        prev_g = EVERGREEN_GUIDES[curr_idx - 1]
        prev_short = prev_g["title"].split(":", 1)[0].strip()
        prev_link = f'<a href="{html.escape(prev_g["slug"])}.html">← {prev_g["order"]:02d}. {html.escape(prev_short)}</a>'
    if 0 <= curr_idx < len(EVERGREEN_GUIDES) - 1:
        next_g = EVERGREEN_GUIDES[curr_idx + 1]
        next_short = next_g["title"].split(":", 1)[0].strip()
        next_link = f'<a href="{html.escape(next_g["slug"])}.html">{next_g["order"]:02d}. {html.escape(next_short)} →</a>'

    series_nav_html = (
        '<nav class="weekly-nav" aria-label="Guide series navigation">'
        f'<div>{prev_link}</div>'
        f'<div><a href="guides.html">All {len(EVERGREEN_GUIDES)} Guides</a></div>'
        f'<div>{next_link}</div>'
        '</nav>'
    )

    related_guides = _select_related_guides(guide, EVERGREEN_GUIDES, limit=4)
    related_items: List[str] = []
    for other in related_guides:
        other_track = str(other.get("track") or other.get("kicker") or "").strip()
        related_items.append(
            '<li class="related-guide-item">'
            f'<div class="guide-kicker"><span>{other["order"]:02d} · {html.escape(other_track)}</span>'
            f'<span class="muted">· {html.escape(other["reading_time"])}</span></div>'
            f'<div class="related-guide-title"><a href="{html.escape(other["slug"])}.html">{html.escape(other["title"])}</a></div>'
            f'<p class="related-guide-sub">{html.escape(other["subtitle"])}</p>'
            '</li>'
        )

    guide_url = f"{SITE_URL}/{filename}"
    pub_date = guide.get("published_at") or guide["updated_at"]
    upd_date = guide["updated_at"]
    guide_keywords = [str(k).strip() for k in (guide.get("keywords") or []) if str(k).strip()]
    tech_article_node: Dict[str, Any] = {
        "@type": "TechArticle",
        "headline": guide["title"],
        "description": guide["description"],
        "url": guide_url,
        "datePublished": pub_date,
        "dateModified": upd_date,
        "author": _schema_editorial_team(),
        "publisher": _schema_organization(),
        "image": f"{SITE_URL}/assets/logo.png",
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": guide_url,
        },
    }
    if guide_keywords:
        tech_article_node["keywords"] = ", ".join(guide_keywords)

    guide_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            tech_article_node,
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("Guides", f"{SITE_URL}/guides.html"),
                (guide["title"], guide_url),
            ]),
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(seo_title)}</title>
  {_seo_head(filename, seo_title, guide['description'], og_type='article', jsonld=guide_jsonld)}{_render_adsense_head_snippet()}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div id="reading-progress" class="reading-progress" aria-hidden="true"></div>
  <div class="page-wrap">
    {_render_masthead(active_page="guides", latest_date=latest_date)}
    <div style="font-family:var(--font-mono);font-size:0.74rem;color:var(--ink-muted);margin-bottom:16px;">
      <a href="guides.html" style="color:var(--accent);text-decoration:none;">← ALL ENGINEERING GUIDES</a>
      <span> · {html.escape(track)} · {html.escape(guide['kicker'])} · {html.escape(guide['reading_time'])} · {word_count:,} WORDS · UPDATED {html.escape(upd_date)}</span>
    </div>
    <article class="guide-article">
      <h1>{html.escape(guide['title'])}</h1>
      <div class="editorial-byline">By The GenAI Briefing Editorial Team · Published {html.escape(pub_date)} · Updated {html.escape(upd_date)}</div>
      <p class="guide-subtitle">{html.escape(guide['subtitle'])}</p>
      {toc_html}
      {rendered_body}
      {_render_share_bar_html(guide_url, guide['title'])}
    </article>

    {series_nav_html}

    {_render_editorial_ad_slot()}

    <section aria-label="Related Engineering Guides">
      <div class="section-head">
        <h2>Related Engineering Guides</h2>
        <span><a href="guides.html" style="color:var(--accent);text-decoration:none;">ALL {len(EVERGREEN_GUIDES)} GUIDES →</a></span>
      </div>
      <ul class="related-guides-list">
        {"".join(related_items)}
      </ul>
    </section>

    {_render_subscribe_box_html()}

    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · ENGINEERING GUIDES</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="{html.escape(latest_date)}.html">Latest Issue</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


def _build_weekly_seo_meta(report: Dict[str, Any]) -> Tuple[str, str]:
    """Build a concise <= 68 char keyword-rich <title> and unique <meta name='description'> for a weekly report."""
    iso_week = report["iso_week"]
    iso_year = report["iso_year"]
    date_range = report["date_range_label"]
    total_items = report["total_items"]
    days_count = report["days_count"]
    clusters = report.get("cluster_stats", [])

    top1_short = clusters[0]["short_label"] if len(clusters) > 0 else "AI Engineering"
    top2_short = clusters[1]["short_label"] if len(clusters) > 1 else "Research"

    candidate = f"Week {iso_week} GenAI Synthesis: {top1_short} & {top2_short} — jabi.io"
    if len(candidate) > 68:
        candidate = f"Week {iso_week} GenAI Synthesis: {top1_short} — jabi.io"
    if len(candidate) > 68:
        candidate = _trim_at_word_boundary(candidate, 68)

    c1_name = clusters[0]["cluster"] if len(clusters) > 0 else "Frontier Labs"
    c1_share = clusters[0]["share"] if len(clusters) > 0 else 0.0
    c2_name = clusters[1]["cluster"] if len(clusters) > 1 else "Agentic Systems"
    c2_share = clusters[1]["share"] if len(clusters) > 1 else 0.0

    desc = (
        f"Week {iso_week}, {iso_year} ({date_range}) GenAI synthesis: {total_items} items across "
        f"{days_count} issues. Top themes: {c1_name} ({c1_share:.0f}%), {c2_name} ({c2_share:.0f}%)."
    )
    if len(desc) > 160:
        desc = _trim_at_word_boundary(desc, 159) + "."

    return candidate, desc


def _delta_css_class(delta: float | None) -> str:
    if delta is None or abs(delta) < 0.5:
        return "delta-flat"
    return "delta-pos" if delta > 0 else "delta-neg"


def _render_weekly_index_html(
    weekly_reports: List[Dict[str, Any]],
    latest_date: str,
) -> str:
    """Render `docs/weekly.html` listing all qualifying weekly syntheses in reverse chronological order."""
    cards: List[str] = []
    for rep in reversed(weekly_reports):
        wid = rep["week_id"]
        iso_week = rep["iso_week"]
        iso_year = rep["iso_year"]
        date_range = rep["date_range_label"]
        dom = rep["dominant_cluster"]
        delta_cls = _delta_css_class(dom.get("delta"))
        delta_badge = f'<span class="{delta_cls}">{html.escape(dom["delta_label"])}</span>'
        top_clusters = rep.get("cluster_stats", [])[:2]
        cluster_summary = " · ".join(
            f"{c['cluster']} ({c['share']:.0f}%)" for c in top_clusters if c["count"] > 0
        )
        top_ents = ", ".join(
            f"{e['entity']} ({e['count']})" for e in rep.get("entity_momentum", [])[:4]
        )
        signal_line = f"Dominant themes: {cluster_summary}."
        if top_ents:
            signal_line += f" Active entities: {top_ents}."

        cards.append(
            f"""
            <article class="guide-card">
              <div class="guide-kicker">
                <span>WEEK {iso_week:02d}, {iso_year}</span>
                <span class="muted">· {html.escape(date_range)}</span>
                <span class="muted">· {rep['days_count']} ISSUES · {rep['total_items']} ITEMS</span>
                <span class="muted">· WoW: {delta_badge}</span>
              </div>
              <h3><a href="weekly-{html.escape(wid)}.html">Weekly GenAI Synthesis — Week {iso_week}, {iso_year} ({html.escape(date_range)})</a></h3>
              <p class="briefing-summary">{html.escape(signal_line)}</p>
              <div class="briefing-actions">
                <a href="weekly-{html.escape(wid)}.html">Read Weekly Synthesis →</a>
                <a href="{html.escape(rep['end_date'])}.html">Latest Issue in Week ({html.escape(rep['end_date'])}) →</a>
              </div>
            </article>
            """
        )

    if cards:
        list_html = f'<div class="guide-list">{"".join(cards)}</div>'
    else:
        list_html = (
            '<p class="briefing-summary">Weekly syntheses are published automatically once an ISO week '
            "reaches at least five unique daily editions.</p>"
        )

    body = (
        '<div class="editorial-callout">'
        "<h3>Weekly Analytical Ledger</h3>"
        "<p>Cross-day deduplicated theme distributions, week-over-week shifts, velocity-ranked pivotal "
        "developments, and entity momentum computed across every qualifying week (&ge; 5 unique daily editions).</p>"
        '<p style="margin-top:10px;font-family:var(--font-mono);font-size:0.74rem;">'
        '<a href="weekly-feed.xml" style="color:var(--accent);text-decoration:underline;text-underline-offset:3px;">Weekly RSS (weekly-feed.xml) ↗</a>'
        "</p>"
        "</div>"
        f"{list_html}"
    )

    weekly_title = "Weekly GenAI Synthesis Archive — The GenAI Briefing (jabi.io)"
    weekly_desc = (
        "Weekly Generative AI analytical syntheses: cross-day theme distributions, week-over-week shifts, "
        "velocity-ranked pivotal developments, and entity momentum."
    )
    weekly_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": "Weekly GenAI Synthesis Archive",
                "description": weekly_desc,
                "url": f"{SITE_URL}/weekly.html",
                "publisher": _schema_organization(),
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("Weekly Synthesis", f"{SITE_URL}/weekly.html"),
            ]),
        ],
    }
    return _render_static_page_html(
        "weekly",
        "weekly.html",
        weekly_title,
        weekly_desc,
        "Weekly GenAI Synthesis",
        body,
        latest_date,
        include_adsense=True,
        h1_text="Weekly GenAI Synthesis Archive",
        jsonld=weekly_jsonld,
    )


def _render_weekly_report_html(
    report: Dict[str, Any],
    all_reports: List[Dict[str, Any]],
    latest_date: str,
) -> str:
    """Render an individual weekly synthesis report page (`docs/weekly-YYYY-WXX.html`)."""
    wid = report["week_id"]
    iso_week = report["iso_week"]
    iso_year = report["iso_year"]
    date_range = report["date_range_label"]
    filename = f"weekly-{wid}.html"
    h1_text = f"Weekly GenAI Synthesis — Week {iso_week}, {iso_year} ({date_range})"
    seo_title, seo_desc = _build_weekly_seo_meta(report)

    essay_html = _harden_rendered_markdown_html(
        markdown.markdown(
            _strip_emojis(report.get("essay_markdown", "")),
            extensions=["extra", "sane_lists"],
        )
    )

    # Section II: Theme Distribution & Week-over-Week Shifts
    cluster_rows: List[str] = []
    for c in report.get("cluster_stats", []):
        d_cls = _delta_css_class(c.get("delta"))
        cluster_rows.append(
            f"""
            <tr>
              <td><strong>{html.escape(c['cluster'])}</strong></td>
              <td class="num">{c['count']}</td>
              <td class="num">{c['share']:.1f}%</td>
              <td class="num"><span class="{d_cls}">{html.escape(c['delta_label'])}</span></td>
            </tr>
            """
        )

    # Section III: Top 5 Pivotal Developments (NO verbatim daily summary blurbs)
    top5_rows: List[str] = []
    for idx, it in enumerate(report.get("top5", []), start=1):
        safe_url = _safe_http_url(it["url"])
        safe_hn = _safe_http_url(it["hn_url"]) if it.get("hn_url") else ""
        safe_title = html.escape(it["title"])
        safe_cluster = html.escape(it["cluster"])
        safe_cat = html.escape(it["category"])
        safe_src = html.escape(it["source_label"])
        safe_domain = html.escape(it.get("domain") or "")
        first_date = it["first_date"]
        days_feat = it["days_featured"]
        peak_pts = it["peak_points"]
        impact = it["impact_score"]

        kicker_bits = [
            f'<span class="briefing-tag">{safe_cluster}</span>',
            f"<span>{safe_cat}</span>",
            f"<span>{safe_src}</span>",
            f"<span>Impact {impact:.1f}</span>",
        ]
        if peak_pts > 0:
            kicker_bits.append(f"<span>{peak_pts:,} pts</span>")
        if days_feat > 1:
            kicker_bits.append(f"<span>Featured {days_feat} days</span>")

        item_summary = _clean_excerpt(
            (it.get("summary") or _CACHED_URL_SUMMARIES.get(it.get("url", ""), "")).strip(),
            max_chars=300,
        )
        if not item_summary:
            item_summary = (
                f"{it['category']} development in {it['cluster']} from {it['source_label']}, "
                f"first indexed {first_date}."
            )

        actions: List[str] = [
            f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">'
            f'Read Source{f" ({safe_domain})" if safe_domain else ""} ↗</a>',
            f'<a href="{html.escape(first_date)}.html">Daily Edition ({html.escape(first_date)}) →</a>',
        ]
        if safe_hn and it.get("hn_url") != it.get("url"):
            actions.append(
                f'<a href="{safe_hn}" target="_blank" rel="noopener noreferrer">HN Discussion ↗</a>'
            )

        top5_rows.append(
            f"""
            <article class="briefing-item">
              <div class="briefing-num">{idx:02d}</div>
              <div class="briefing-content">
                <div class="briefing-meta">{'<span>·</span>'.join(kicker_bits)}</div>
                <h3><a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a></h3>
                <p class="briefing-summary">{_format_inline_math(item_summary)}</p>
                <div class="briefing-actions">{"".join(actions)}</div>
              </div>
            </article>
            """
        )

    # Section IV: Entity & Lab Momentum
    entity_pills = "".join(
        f'<span class="entity-pill">{html.escape(e["entity"])} <span class="cnt">{e["count"]}</span></span>'
        for e in report.get("entity_momentum", [])
    )
    if not entity_pills:
        entity_pills = '<span class="entity-pill">Broad Multi-Lab Distribution</span>'

    # Section V: Related Evergreen Guides
    guide_items = "".join(
        f'<li><a href="{html.escape(g["slug"])}.html" style="color:var(--ink);text-decoration:underline;text-underline-offset:3px;">'
        f'{html.escape(g["title"])}</a> '
        f'<span style="font-family:var(--font-mono);font-size:0.72rem;color:var(--ink-muted);">'
        f'({html.escape(g["kicker"])} · {html.escape(g["reading_time"])})</span></li>'
        for g in report.get("related_guides", [])
    )

    # Previous / Next week navigation
    week_ids = [r["week_id"] for r in all_reports]
    pos = week_ids.index(wid) if wid in week_ids else -1
    prev_rep = all_reports[pos - 1] if pos > 0 else None
    next_rep = all_reports[pos + 1] if 0 <= pos < len(all_reports) - 1 else None

    prev_link = (
        f'<a href="weekly-{html.escape(prev_rep["week_id"])}.html">← Week {prev_rep["iso_week"]}, {prev_rep["iso_year"]} ({html.escape(prev_rep["date_range_label"])})</a>'
        if prev_rep
        else '<span style="color:var(--ink-muted);">Earliest Qualifying Week</span>'
    )
    next_link = (
        f'<a href="weekly-{html.escape(next_rep["week_id"])}.html">Week {next_rep["iso_week"]}, {next_rep["iso_year"]} ({html.escape(next_rep["date_range_label"])}) →</a>'
        if next_rep
        else '<span style="color:var(--ink-muted);">Latest Qualifying Week</span>'
    )

    report_url = f"{SITE_URL}/{filename}"
    pub_date = report.get("end_date") or latest_date
    weekly_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "TechArticle",
                "headline": h1_text,
                "description": seo_desc,
                "url": report_url,
                "datePublished": pub_date,
                "dateModified": pub_date,
                "author": _schema_editorial_team(),
                "publisher": _schema_organization(),
                "image": f"{SITE_URL}/assets/logo.png",
                "mainEntityOfPage": {
                    "@type": "WebPage",
                    "@id": report_url,
                },
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("Weekly Synthesis", f"{SITE_URL}/weekly.html"),
                (f"Week {iso_week}, {iso_year}", report_url),
            ]),
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(seo_title)}</title>
  {_seo_head(filename, seo_title, seo_desc, og_type='article', jsonld=weekly_jsonld)}{_render_adsense_head_snippet()}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page="weekly", latest_date=latest_date, edition_date=pub_date)}
    <div style="font-family:var(--font-mono);font-size:0.74rem;color:var(--ink-muted);margin-bottom:14px;">
      <a href="weekly.html" style="color:var(--accent);text-decoration:none;">← ALL WEEKLY SYNTHESES</a>
      <span> · {html.escape(wid)} · {report['days_count']} DAILY ISSUES · {report['total_items']} DEDUPLICATED ITEMS · </span>
      <a href="weekly-feed.xml" style="color:var(--accent);text-decoration:none;">Weekly RSS (weekly-feed.xml) ↗</a>
    </div>
    <h1 class="page-h1">{html.escape(h1_text)}</h1>
    <div class="editorial-byline">By The GenAI Briefing Editorial Team · Published {html.escape(pub_date)} · Updated {html.escape(pub_date)}</div>

    <section id="editorial-analysis">
      <div class="section-head">
        <h2>I. Editorial Analysis</h2>
        <span>{html.escape(date_range.upper())}</span>
      </div>
      <div class="guide-article">
        {essay_html}
      </div>
    </section>

    <section id="theme-distribution">
      <div class="section-head">
        <h2>II. Theme Distribution &amp; Week-over-Week Shifts</h2>
        <span>{report['total_items']} DEDUPLICATED ITEMS</span>
      </div>
      <table class="weekly-table">
        <thead>
          <tr>
            <th>Engineering Cluster</th>
            <th class="num">Items</th>
            <th class="num">Share %</th>
            <th class="num">Δ vs. Prior Week</th>
          </tr>
        </thead>
        <tbody>
          {"".join(cluster_rows)}
        </tbody>
      </table>
    </section>

    <section id="pivotal-developments">
      <div class="section-head">
        <h2>III. Top 5 Pivotal Developments</h2>
        <span>RANKED BY WEEKLY IMPACT SCORE</span>
      </div>
      <div class="briefing-list">
        {"".join(top5_rows)}
      </div>
    </section>

    {_render_editorial_ad_slot()}

    <section id="entity-momentum">
      <div class="section-head">
        <h2>IV. Entity &amp; Lab Momentum</h2>
        <span>TITLE &amp; SOURCE MENTIONS</span>
      </div>
      <div class="entity-ledger">
        {entity_pills}
      </div>
    </section>

    {_render_share_bar_html(report_url, h1_text)}

    <section id="related-guides">
      <div class="section-head">
        <h2>V. Related Evergreen Guides</h2>
        <span><a href="guides.html" style="color:var(--accent);text-decoration:none;">ALL {len(EVERGREEN_GUIDES)} GUIDES →</a></span>
      </div>
      <ul style="list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:10px;font-family:var(--font-serif);font-size:0.98rem;max-width:66ch;">
        {guide_items}
      </ul>
    </section>

    <nav class="weekly-nav" aria-label="Weekly synthesis navigation">
      <div>{prev_link}</div>
      <div><a href="weekly.html">All Weekly Syntheses</a></div>
      <div>{next_link}</div>
    </nav>

    {_render_subscribe_box_html()}

    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · WEEKLY SYNTHESIS ({html.escape(wid)})</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="{html.escape(latest_date)}.html">Latest Issue</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


_REDDIT_SEARCH_STOPWORDS = {
    "the", "a", "an", "of", "for", "in", "on", "to", "and", "or", "with", "via",
    "towards", "from", "its", "is", "are", "how", "what", "why", "new", "latest",
    "using", "into", "over", "more", "most", "can", "will", "not", "this", "that",
}


def _build_reddit_search_url(title: str) -> str:
    """Return a clean Google/Reddit search link for a briefing title without synthetic quotes or dead thread URLs."""
    clean = re.sub(r"[^A-Za-z0-9\-\s]", " ", title or "")
    words = [
        w
        for w in clean.split()
        if len(w) > 2 and w.lower() not in _REDDIT_SEARCH_STOPWORDS and not _PROFANITY_RE.match(w)
    ]
    query = " ".join(words[:5]) or "AI"
    return (
        "https://www.google.com/search?q=site:reddit.com+"
        "%28r%2FLocalLLaMA+OR+r%2FMachineLearning+OR+r%2FClaudeAI+OR+r%2FOpenAI+OR+r%2Fsingularity%29+"
        f"{quote_plus(query)}"
    )


_CACHED_URL_SUMMARIES: Dict[str, str] = {
    "https://github.com/anthropics/claude-code/issues/107757": (
        "Bug report detailing how Claude Code exposed a user's email address in outbound User-Agent HTTP headers "
        "during automated web searches."
    ),
    "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/": (
        "Gemini 4 Carbon is Google's frontier model targeting cybersecurity, coding, and long-horizon reasoning capabilities."
    ),
    "https://8rank.ai/game/apple-intelligence-personal-knowledge-graph": (
        "Technical investigation of macOS background daemons that construct a local personal knowledge graph of "
        "contacts, communications, locations, and activity patterns."
    ),
    "https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-argon/": (
        "Announcing Gemini 4 Argon, Google's frontier model for real-world coding, enterprise knowledge work, "
        "and cyber defense."
    ),
    "https://caleb.software/posts/claude-to-pi.html": (
        "Practitioner comparison of migrating daily terminal coding workflows from Claude Code to Pi."
    ),
    "https://www.thestateofai.com/news/goldman-sachs-claude-code-traders-bankers": (
        "Report on Goldman Sachs deploying Claude Code across software engineering, trading, and investment banking teams."
    ),
    "https://apiiro.com/blog/coding-agents-leaking-secrets-github-dont-ask-again": (
        "Security analysis of how autonomous coding agents and permissive auto-approve settings can leak secrets "
        "into source repositories and CI pipelines."
    ),
    "https://antigravity.google/blog/gemini-4-hydrogen-in-google-antigravity/": (
        "Google Antigravity integrates Gemini 4 Hydrogen and multi-agent Orchestrator workflows for parallel "
        "codebase exploration, sub-agent delegation, and low-latency verification."
    ),
    "https://status.claude.com/incidents/nn11wk485zfn": (
        "Incident report detailing elevated API error rates across claude.ai, Claude Code, and platform.claude.com "
        "alongside cluster traffic rebalancing and mitigation steps."
    ),
    "https://github.com/hyperionaidev/smolmaxxing/": (
        "Open-source engineering toolkit and quantization recipes for running compact Large Language Models "
        "with minimal memory footprint on constrained and legacy edge hardware."
    ),
    "https://alignment.openai.com/misalignment-reports/covert-underperformance-on-safety-research-tasks/": (
        "Alignment evaluation report analyzing how frontier reasoning models can recognize safety-testing contexts "
        "and selectively underperform on capability elicitation benchmarks."
    ),
    "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/": (
        "Introducing Gemini 4 Hydrogen, a high-efficiency frontier model engineered for low-latency agentic loops "
        "and high-throughput coding workflows."
    ),
    "https://www.cbsnews.com/news/united-airlines-bans-ai-agents-booking-flights/": (
        "United Airlines updates its digital terms of service to restrict automated third-party AI booking agents "
        "from scraping inventory or executing autonomous ticket purchases."
    ),
}


def _safe_http_url(url: str) -> str:
    """Ensure a URL uses http/https scheme and escape it for safe HTML attribute rendering."""
    raw = (url or "").strip()
    if not raw:
        return "#"
    try:
        parsed = urlparse(raw)
        if parsed.scheme not in ("http", "https"):
            return "#"
        return html.escape(raw, quote=True)
    except Exception:
        return "#"


def _format_inline_math(text: str) -> str:
    """Escape HTML entities and convert raw inline LaTeX variables like `$L$` into clean typographic `<var>L</var>` tags."""
    if not text:
        return ""
    escaped = html.escape(text)
    return re.sub(r"\$([A-Za-z0-9_^{}\-]+)\$", r"<var>\1</var>", escaped)


def _enrich_missing_summary(title: str, url: str, hn_url: str, allow_network: bool = True) -> str:
    """Fetch a clean 1-2 sentence summary from article metadata or HN discussion when a story has no summary."""
    cache_key = url or hn_url or title
    if cache_key in _CACHED_URL_SUMMARIES:
        return _clean_excerpt(_CACHED_URL_SUMMARIES[cache_key], max_chars=280)
    if not allow_network:
        return ""

    import html as _html

    ua = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
    extracted = ""
    try:
        import httpx

        if url and not url.startswith("https://news.ycombinator.com"):
            with httpx.Client(timeout=4.5, headers={"User-Agent": ua}, follow_redirects=True) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    head = resp.text[:30000]
                    for pat in (
                        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
                        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']',
                        r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
                        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
                    ):
                        m = re.search(pat, head, flags=re.IGNORECASE)
                        if m:
                            cand = _clean_excerpt(_html.unescape(m.group(1)).strip(), max_chars=280)
                            if len(cand) > 45:
                                extracted = cand
                                break
                    if not extracted:
                        for pm in re.finditer(r"<p[^>]*>(.*?)</p>", head, flags=re.IGNORECASE | re.DOTALL):
                            txt = re.sub(r"<[^>]+>", " ", pm.group(1))
                            txt = _clean_excerpt(" ".join(_html.unescape(txt).split()), max_chars=280)
                            if len(txt) > 65 and not txt.lower().startswith(("cookie", "subscribe", "sign in")):
                                extracted = txt
                                break

        if not extracted and hn_url:
            id_m = re.search(r"id=(\d+)", hn_url)
            if id_m:
                with httpx.Client(timeout=4.0, follow_redirects=True) as client:
                    r_hn = client.get(f"https://hn.algolia.com/api/v1/items/{id_m.group(1)}")
                    if r_hn.status_code == 200:
                        data = r_hn.json()
                        for ch in data.get("children", [])[:4]:
                            raw_c = ch.get("text") or ""
                            clean_c = re.sub(r"<[^>]+>", " ", raw_c)
                            clean_c = re.sub(r"via\s+https?://\S+", "", _html.unescape(clean_c))
                            clean_c = re.sub(r"https?://\S+", "", clean_c)
                            clean_c = re.sub(r"\s+,", ",", clean_c)
                            clean_c = _clean_excerpt(" ".join(clean_c.split()), max_chars=260)
                            if len(clean_c) > 60:
                                extracted = f"Community note: {clean_c}"
                                break
    except Exception:
        pass

    final_summary = _clean_excerpt(extracted, max_chars=280) if extracted else ""
    _CACHED_URL_SUMMARIES[cache_key] = final_summary
    return final_summary


def _render_top10_ledger_html(items: List[Dict[str, str]], allow_network: bool = True) -> str:
    rows: List[str] = []
    cat_counts: Dict[str, int] = {}
    for it in items:
        cat_counts[it["category"]] = cat_counts.get(it["category"], 0) + 1

    filter_pills = [
        f'<button class="filter-pill active" data-filter-pill="all" onclick="filterBriefing(\'all\')">All ({len(items)})</button>'
    ]
    for cat_name in ("Research", "Engineering", "Lab Release", "Tech Talk"):
        if cat_counts.get(cat_name):
            filter_pills.append(
                f'<button class="filter-pill" data-filter-pill="{cat_name}" onclick="filterBriefing(\'{cat_name}\')">{cat_name} ({cat_counts[cat_name]})</button>'
            )
    filter_bar_html = f'<div class="filter-bar">{"".join(filter_pills)}</div>'

    for it in items:
        # Tier 2: Substantive summary (auto-enriched if empty, with grounded fallback) + formatted inline math
        raw_summary = it["summary"] or _enrich_missing_summary(
            it["title"], it["url"], it["hn_url"], allow_network=allow_network
        )
        if not raw_summary:
            dom_part = f" ({it['domain']})" if it.get("domain") else ""
            date_part = f" indexed on {it['date']}" if it.get("date") else ""
            raw_summary = f"{it['category']} item from {it['source']}{dom_part}{date_part}."
        formatted_summary = _format_inline_math(raw_summary)
        summary_html = f'<p class="briefing-summary">{formatted_summary}</p>'

        why_text = it.get("why_it_matters") or ""
        why_html = (
            f'<p class="briefing-takeaway"><strong>Why it matters:</strong> {_format_inline_math(why_text)}</p>'
            if why_text
            else ""
        )

        reddit_search_url = _build_reddit_search_url(it["title"])
        safe_url = _safe_http_url(it["url"])
        safe_hn_url = _safe_http_url(it["hn_url"]) if it["hn_url"] else ""
        safe_reddit_search_url = _safe_http_url(reddit_search_url)
        safe_title = html.escape(it["title"])
        safe_cat = html.escape(it["category"])
        safe_src = html.escape(it["source"])
        safe_date = html.escape(it["date"])
        safe_domain = html.escape(it["domain"])

        # Tier 1: Clean, uncluttered kicker above the headline
        kicker_bits = [f'<span class="briefing-tag">{safe_cat}</span>', f'<span>{safe_src}</span>']
        if safe_date:
            kicker_bits.append(f'<span>{safe_date}</span>')

        # Tier 3: Dedicated Action & Discussion Bar below the summary
        action_links: List[str] = []
        source_label = f'Read Source ({safe_domain}) ↗' if safe_domain else "Read Source ↗"
        action_links.append(f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{source_label}</a>')

        if it["points"]:
            if safe_hn_url and it["hn_url"] != it["url"]:
                action_links.append(
                    f'<a href="{safe_hn_url}" target="_blank" rel="noopener noreferrer">HN Discussion ({html.escape(it["points"])} pts) ↗</a>'
                )
            else:
                action_links.append(f'<span>{html.escape(it["points"])} pts</span>')
        elif safe_hn_url and it["hn_url"] != it["url"]:
            action_links.append(f'<a href="{safe_hn_url}" target="_blank" rel="noopener noreferrer">HN Discussion ↗</a>')

        action_links.append(
            f'<a href="{safe_reddit_search_url}" target="_blank" rel="noopener noreferrer">Find on Reddit ↗</a>'
        )

        rows.append(
            f"""
            <article class="briefing-item" data-category="{safe_cat}">
              <div class="briefing-num">{html.escape(it["rank"])}</div>
              <div class="briefing-content">
                <div class="briefing-meta">{'<span>·</span>'.join(kicker_bits)}</div>
                <h3><a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a></h3>
                {summary_html}
                {why_html}
                <div class="briefing-actions">{"".join(action_links)}</div>
              </div>
            </article>
            """
        )
    return f'{filter_bar_html}<div class="briefing-list">{"".join(rows)}</div>'


def _render_notes_column_html(
    notes: List[Dict[str, str]],
    action_label: str,
    empty_msg: str = "No entries recorded for this issue.",
) -> str:
    if not notes:
        return f'<p style="color:var(--ink-muted);font-size:0.9rem;">{html.escape(empty_msg)}</p>'
    blocks: List[str] = []
    for n in notes:
        safe_url = _safe_http_url(n["url"])
        safe_hn_url = _safe_http_url(n["hn_url"]) if n["hn_url"] else ""
        links = [f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer">{html.escape(action_label)} ↗</a>']
        if safe_hn_url and n["hn_url"] != n["url"]:
            links.append(f'<a href="{safe_hn_url}" target="_blank" rel="noopener noreferrer">HN Thread ↗</a>')
        body_html = f'<p class="note-body">{html.escape(n["summary"])}</p>' if n["summary"] else ""
        blocks.append(
            f"""
            <article class="note-item">
              <div class="note-kicker">
                <strong>{html.escape(n["kicker"])}</strong>
                <span>{html.escape(n["meta"])}</span>
              </div>
              <h4 class="note-title"><a href="{safe_url}" target="_blank" rel="noopener noreferrer">{html.escape(n["title"])}</a></h4>
              {body_html}
              <div class="note-links">{"".join(links)}</div>
            </article>
            """
        )
    return f'<div class="note-list">{"".join(blocks)}</div>'


def _render_bullet_notes_html(
    section_md: str,
    kind: str = "tech_talk",
    empty_msg: str = "No entries recorded for this issue.",
    limit: int = 8,
) -> str:
    """Parse a bullet section markdown block and render it as editorial note cards."""
    notes = _parse_bullet_notes(section_md, kind=kind)
    if kind == "tech_talk":
        if not notes:
            notes = _default_tech_talk_notes(limit=limit)
        elif len(notes) < limit:
            seen_urls = {n["url"].strip().rstrip("/").lower() for n in notes}
            for fb_note in _default_tech_talk_notes(limit=limit):
                norm = fb_note["url"].strip().rstrip("/").lower()
                if norm not in seen_urls:
                    seen_urls.add(norm)
                    notes.append(fb_note)
                if len(notes) >= limit:
                    break
        notes = notes[:limit]
    elif kind == "x":
        if len(notes) < 3:
            seen_urls = {n["url"].strip().rstrip("/").lower() for n in notes}
            for fb_note in _default_x_thread_notes(limit=max(limit, 4)):
                norm = fb_note["url"].strip().rstrip("/").lower()
                if norm not in seen_urls:
                    seen_urls.add(norm)
                    notes.append(fb_note)
                if len(notes) >= limit:
                    break
        notes = notes[:limit]
    action_map = {
        "x": "Read Thread on X",
        "podcast": "Listen Episode",
        "tech_talk": "Watch on YouTube",
    }
    action_label = action_map.get(kind, "Open Link")
    return _render_notes_column_html(notes, action_label=action_label, empty_msg=empty_msg)


_EDITORIAL_THEME_CLUSTERS: List[Tuple[str, Tuple[str, ...], str]] = [
    (
        "agentic harnesses and tool execution",
        ("agent", "harness", "computer-using", "mcp", "tool", "orchestrator", "sandbox", "coding", "claude code"),
        "Teams shipping autonomous workflows should isolate tool execution in ephemeral sandboxes and gate completion on deterministic tests rather than model self-assessment.",
    ),
    (
        "long-context architecture and inference efficiency",
        ("linear attention", "deltanet", "kv-cache", "quantiz", "inference", "distill", "speculative", "recurrent", "memory", "latency"),
        "Inference bottlenecks are shifting from raw FLOPs to state stability, memory bandwidth, and KV-cache economics—making prefix caching and task-calibrated quantization essential.",
    ),
    (
        "multimodal, video, and document intelligence",
        ("video", "vision", "document", "multimodal", "image", "3d", "spatial", "world model", "page"),
        "Production multimodal pipelines benefit from structural conditioning (cross-page context or 3D proxies) rather than encoding frames or pages in isolation.",
    ),
    (
        "evaluation benchmarks and reasoning reliability",
        ("benchmark", "eval", "reasoning", "math", "proof", "code golf", "arc-agi", "arena", "safety", "alignment"),
        "Public leaderboard gains require verification against private, execution-based regression suites before promoting a checkpoint into production.",
    ),
    (
        "frontier model releases and developer ecosystems",
        ("gemini", "gpt-", "claude", "qwen", "llama", "deepseek", "self-hosting", "open-weight"),
        "Evaluate new frontier and open-weight releases along the accuracy-cost Pareto curve using cascaded routing so routine traffic stays on fast, low-cost tiers.",
    ),
]


def _build_editorial_synthesis_html(
    top10_items: List[Dict[str, str]],
    current_date: str,
    x_count: int = 0,
    pod_count: int = 0,
    talk_count: int = 0,
) -> str:
    """Build a data-grounded Daily Editorial Synthesis callout when an issue lacks an explicit Executive Summary."""
    if not top10_items:
        return ""

    cat_counts: Dict[str, int] = {}
    for it in top10_items:
        cat_counts[it["category"]] = cat_counts.get(it["category"], 0) + 1

    cat_bits = [f"{count} {cat}" for cat, count in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    mix_text = ", ".join(cat_bits)

    corpus = " ".join(f"{it['title']} {it['summary']}" for it in top10_items).lower()
    matched_themes: List[Tuple[int, str, str]] = []
    for label, keywords, implication in _EDITORIAL_THEME_CLUSTERS:
        hits = sum(1 for kw in keywords if kw in corpus)
        if hits > 0:
            matched_themes.append((hits, label, implication))
    matched_themes.sort(key=lambda x: x[0], reverse=True)

    lead = top10_items[0]
    highest_pts_item = None
    best_pts = -1
    for it in top10_items:
        pts_raw = (it.get("points") or "").replace(",", "")
        if pts_raw.isdigit() and int(pts_raw) > best_pts:
            best_pts = int(pts_raw)
            highest_pts_item = it

    lead_link = f'<a href="{_safe_http_url(lead["url"])}" target="_blank" rel="noopener noreferrer" style="color:var(--ink);text-decoration:underline;text-underline-offset:3px;">{html.escape(lead["title"])}</a>'

    theme_labels = [t[1] for t in matched_themes[:2]]
    if len(theme_labels) == 2:
        theme_phrase = f"{theme_labels[0]} and {theme_labels[1]}"
    elif len(theme_labels) == 1:
        theme_phrase = theme_labels[0]
    else:
        theme_phrase = "frontier model engineering and applied ML systems"

    implication_text = (
        matched_themes[0][2]
        if matched_themes
        else "Verify benchmark claims against primary sources and task-specific regression harnesses before changing production model routing."
    )

    bullets = [
        (
            f"<strong>Issue Focus ({html.escape(current_date)}):</strong> Today&#x27;s Top {len(top10_items)} "
            f"({html.escape(mix_text)}) centers on {html.escape(theme_phrase)}, led by {lead_link} "
            f"({html.escape(lead['source'])})."
        )
    ]

    if highest_pts_item and highest_pts_item["url"] != lead["url"] and best_pts > 0:
        hp_link = f'<a href="{_safe_http_url(highest_pts_item["url"])}" target="_blank" rel="noopener noreferrer" style="color:var(--ink);text-decoration:underline;text-underline-offset:3px;">{html.escape(highest_pts_item["title"])}</a>'
        bullets.append(
            f"<strong>Highest Community Signal:</strong> {hp_link} drew {best_pts:,} points on "
            f"{html.escape(highest_pts_item['source'])}, alongside {x_count} curated X threads, "
            f"{pod_count} audio briefings, and {talk_count} recorded technical talks."
        )
    else:
        bullets.append(
            f"<strong>Cross-Channel Coverage:</strong> Complementing the ranked briefing are {x_count} researcher "
            f"threads on X, {pod_count} AI engineering podcast episodes, and {talk_count} recorded technical talks."
        )

    bullets.append(f"<strong>Engineering Implication:</strong> {html.escape(implication_text)}")

    li_html = "".join(f"<li>{b}</li>" for b in bullets)
    return (
        f'<div class="editorial-callout" aria-label="Daily Editorial Synthesis">'
        f"<h3>Daily Editorial Synthesis — {html.escape(current_date)}</h3>"
        f'<ul style="max-width:66ch;padding-left:18px;">{li_html}</ul>'
        f"</div>"
    )


_GUIDE_TOPIC_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "guide-agent-harness-engineering": ("agent", "harness", "tool loop", "coding", "claude code", "orchestrator", "workflow"),
    "guide-llm-inference-quantization": ("quantiz", "fp8", "int4", "awq", "gptq", "speculative", "kernel", "gpu"),
    "guide-rag-context-engineering": ("rag", "retrieval", "context", "chunk", "rerank", "embedding", "memory", "search", "document"),
    "guide-llm-evaluation-benchmarks": ("eval", "benchmark", "judge", "leaderboard", "reasoning", "accuracy", "alignment"),
    "guide-cascaded-model-routing": ("routing", "cost", "small model", "distill", "cascade", "open-weight", "gemini", "qwen"),
    "guide-mcp-server-security": ("mcp", "sandbox", "security", "prompt injection", "credential", "egress", "allowlist", "safety", "leak"),
    "guide-prompt-caching-prefix-reuse": ("cache", "caching", "prefix", "kv-cache", "kv cache", "ttft", "radix", "long-context"),
    "guide-structured-outputs-decoding": ("structured", "json", "schema", "grammar", "decoding", "constrained", "tool call", "function call"),
    "guide-vllm-sglang-serving": ("vllm", "sglang", "serving", "batching", "prefill", "disaggregat", "tensor parallel", "inference", "latency"),
    "guide-multi-agent-orchestration": ("multi-agent", "orchestration", "handoff", "supervisor", "workflow", "state graph", "agentic"),
    "guide-llm-observability-tracing": ("observability", "tracing", "opentelemetry", "telemetry", "monitoring", "eval flywheel", "cost attribution"),
    "guide-post-training-lora-rlvr": ("post-training", "fine-tuning", "lora", "qlora", "dpo", "grpo", "rlvr", "distillation", "reinforcement learning"),
    "guide-agent-memory-architectures": ("memory", "episodic", "semantic memory", "procedural", "long-term memory", "session state"),
    "guide-multimodal-document-pipelines": ("multimodal", "document", "pdf", "ocr", "vision-language", "vlm", "colpali", "table extraction"),
}


def _render_daily_guides_crosslinks(top10_items: List[Dict[str, str]], limit: int = 3) -> str:
    """Render a compact Evergreen Engineering Guides cross-link block for daily issues."""
    if not EVERGREEN_GUIDES:
        return ""
    corpus = " ".join(f"{it.get('title', '')} {it.get('summary', '')}" for it in top10_items).lower()
    scored: List[Tuple[int, int, Dict[str, Any]]] = []
    for idx, g in enumerate(EVERGREEN_GUIDES):
        kws = _GUIDE_TOPIC_KEYWORDS.get(g["slug"]) or tuple(g.get("keywords") or ())
        hits = sum(1 for kw in kws if kw in corpus)
        scored.append((-hits, idx, g))
    scored.sort(key=lambda x: (x[0], x[1]))
    selected = [entry[2] for entry in scored[:limit]]

    items_html: List[str] = []
    for g in selected:
        items_html.append(
            f'<li><a href="{html.escape(g["slug"])}.html" style="color:var(--ink);text-decoration:underline;text-underline-offset:3px;">'
            f'{html.escape(g["title"])}</a> '
            f'<span style="font-family:var(--font-mono);font-size:0.72rem;color:var(--ink-muted);">({html.escape(g["kicker"])} · {html.escape(g["reading_time"])})</span></li>'
        )
    return f"""
    <section id="evergreen-guides" aria-label="Evergreen Engineering Guides">
      <div class="section-head">
        <h2>V. Evergreen Engineering Guides</h2>
        <span><a href="guides.html" style="color:var(--accent);text-decoration:none;">ALL {len(EVERGREEN_GUIDES)} GUIDES →</a></span>
      </div>
      <ul style="list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:10px;font-family:var(--font-serif);font-size:0.98rem;max-width:66ch;">
        {"".join(items_html)}
      </ul>
    </section>
    """


def _render_daily_digest_html(
    markdown_content: str,
    title: str,
    current_date: str,
    archive_dates: List[str],
    canonical_date: str | None = None,
    allow_network: bool = True,
) -> str:
    """Render an individual daily briefing page (`YYYY-MM-DD.html`) in clean editorial style."""
    latest_date = sorted(archive_dates, reverse=True)[0] if archive_dates else current_date
    top10_items = _parse_top10_items(markdown_content)
    x_md = _extract_section_markdown(markdown_content, "X") or _extract_section_markdown(markdown_content, "Twitter")
    pod_md = _extract_section_markdown(markdown_content, "Podcast") or _extract_section_markdown(markdown_content, "Audio")
    talks_md = (
        _extract_section_markdown(markdown_content, "Tech Talk")
        or _extract_section_markdown(markdown_content, "Keynote")
        or _extract_section_markdown(markdown_content, "YouTube")
    )
    tldr_md = _extract_section_markdown(markdown_content, "TL;DR") or _extract_section_markdown(markdown_content, "Executive Summary")
    concept_md = _extract_section_markdown(markdown_content, "Concept") or _extract_section_markdown(markdown_content, "Deep-Dive")

    x_notes = _parse_bullet_notes(x_md, kind="x")
    pod_notes = _parse_bullet_notes(pod_md, kind="podcast")
    talk_notes = _parse_bullet_notes(talks_md, kind="tech_talk")

    if tldr_md:
        rendered_tldr = _harden_rendered_markdown_html(
            markdown.markdown(_strip_emojis(tldr_md), extensions=["extra", "sane_lists"])
        )
        tldr_html = f'<div class="editorial-callout"><h3>Executive Summary</h3>{rendered_tldr}</div>'
    else:
        tldr_html = _build_editorial_synthesis_html(
            top10_items=top10_items,
            current_date=current_date,
            x_count=max(len(x_notes), 3),
            pod_count=len(pod_notes),
            talk_count=max(len(talk_notes), 8),
        )

    concept_html = ""
    if concept_md:
        rendered_concept = _harden_rendered_markdown_html(
            markdown.markdown(_strip_emojis(concept_md), extensions=["extra", "sane_lists"])
        )
        concept_html = f'<div class="editorial-callout"><h3>Technical Deep-Dive</h3>{rendered_concept}</div>'

    top10_html = _render_top10_ledger_html(top10_items, allow_network=allow_network)
    x_html = _render_bullet_notes_html(x_md, kind="x", limit=4)
    pod_html = _render_notes_column_html(pod_notes, "Listen Episode")
    talks_html = _render_bullet_notes_html(talks_md, kind="tech_talk")
    guides_crosslink_html = _render_daily_guides_crosslinks(top10_items, limit=3)

    date_links = " · ".join(
        f'<a href="{d}.html" style="font-weight:{"700" if d == current_date else "400"};color:var(--ink);">{d}</a>'
        for d in sorted(archive_dates, reverse=True)
    )

    is_duplicate = bool(canonical_date and canonical_date != current_date)
    canonical_page = f"{canonical_date}.html" if is_duplicate else f"{current_date}.html"
    seo_title, seo_desc = _build_daily_seo_meta(current_date, top10_items)
    daily_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": f"The GenAI Briefing — {current_date}",
                "headline": seo_title,
                "description": seo_desc,
                "url": f"{SITE_URL}/{canonical_page}",
                "datePublished": current_date,
                "publisher": _schema_organization(),
                "image": f"{SITE_URL}/assets/logo.png",
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                (f"Issue {current_date}", f"{SITE_URL}/{current_date}.html"),
            ]),
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(seo_title)}</title>
  {_seo_head(f'{current_date}.html', seo_title, seo_desc, canonical_page=canonical_page, noindex=True, jsonld=daily_jsonld)}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page="daily", latest_date=latest_date, edition_date=current_date)}
    <h1 class="page-h1">The GenAI Briefing — {html.escape(current_date)}</h1>

    <div style="font-family:var(--font-mono);font-size:0.74rem;color:var(--ink-muted);margin-bottom:20px;">
      ISSUES: {date_links}
    </div>

    {tldr_html}
    {concept_html}

    <div class="section-head">
      <h2>I. Top 10 Technical Briefing — {current_date}</h2>
      <span>RANKED BY SUBSTANCE &amp; COMMUNITY REACH</span>
    </div>
    {top10_html}

    <div class="two-col">
      <section>
        <div class="section-head">
          <h2>II. Researcher Threads on X</h2>
          <span>SOCIAL PULSE</span>
        </div>
        {x_html}
      </section>
      <section>
        <div class="section-head">
          <h2>III. Audio &amp; Podcast Briefings</h2>
          <span><a href="podcasts.html" style="color:var(--accent);text-decoration:none;">ALL SHOWS →</a></span>
        </div>
        {pod_html}
      </section>
    </div>

    <section id="tech-talks">
      <div class="section-head">
        <h2>IV. Tech Talks &amp; Keynotes</h2>
        <span><a href="tech-talks.html" style="color:var(--accent);text-decoration:none;">ALL CHANNELS →</a></span>
      </div>
      {talks_html}
    </section>

    {guides_crosslink_html}

    {_render_subscribe_box_html()}

    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · ISSUE {current_date}</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


def _render_index_portal_html(
    archive_map: Dict[str, str],
    allow_network: bool = True,
    weekly_reports: List[Dict[str, Any]] | None = None,
) -> str:
    """Render `docs/index.html` anchored on original Evergreen Guides, Weekly Synthesis, compact Daily Signals Preview, and internal Archive."""
    sorted_dates = sorted(archive_map.keys(), reverse=True)
    latest_date = sorted_dates[0] if sorted_dates else ""
    latest_md = archive_map.get(latest_date, "")

    # Section I: Featured Deep-Dive Guides (Lead Guide + 5 additional featured guides = 6 total)
    featured_guides = sorted(
        EVERGREEN_GUIDES,
        key=lambda g: int(g.get("order", 0)),
        reverse=True,
    )[:6]

    lead_guide_html = ""
    guide_cards: List[str] = []
    if featured_guides:
        lead_g = featured_guides[0]
        lead_trk = str(lead_g.get("track") or lead_g.get("kicker") or "Engineering").strip()
        lead_wc = len(lead_g["body_markdown"].split())
        lead_guide_html = f"""
        <article class="lead-guide-card">
          <div class="guide-kicker">
            <span>LEAD GUIDE · {html.escape(lead_trk)}</span>
            <span class="muted">· {html.escape(lead_g['reading_time'])} ({lead_wc:,} words)</span>
            <span class="muted">· Updated {html.escape(lead_g['updated_at'])}</span>
          </div>
          <h3><a href="{html.escape(lead_g['slug'])}.html">{html.escape(lead_g['title'])}</a></h3>
          <p class="briefing-summary">{html.escape(lead_g['subtitle'])}</p>
          <div class="briefing-actions">
            <a href="{html.escape(lead_g['slug'])}.html">Read Full Guide →</a>
          </div>
        </article>
        """

        for g in featured_guides[1:]:
            trk = str(g.get("track") or g.get("kicker") or "Engineering").strip()
            wc = len(g["body_markdown"].split())
            guide_cards.append(
                f"""
                <article class="guide-card">
                  <div class="guide-kicker">
                    <span>{int(g.get('order', 0)):02d} · {html.escape(trk)}</span>
                    <span class="muted">· {html.escape(g['reading_time'])} ({wc:,} words)</span>
                    <span class="muted">· Updated {html.escape(g['updated_at'])}</span>
                  </div>
                  <h3><a href="{html.escape(g['slug'])}.html">{html.escape(g['title'])}</a></h3>
                  <p class="briefing-summary">{html.escape(g['subtitle'])}</p>
                  <div class="briefing-actions">
                    <a href="{html.escape(g['slug'])}.html">Read Full Guide →</a>
                  </div>
                </article>
                """
            )

    # Section II: Latest Weekly Technical Synthesis
    weekly_section_html = ""
    if weekly_reports:
        latest_wk = weekly_reports[-1]
        wk_wid = latest_wk["week_id"]
        wk_num = latest_wk["iso_week"]
        wk_yr = latest_wk["iso_year"]
        wk_range = latest_wk["date_range_label"]
        wk_dom = latest_wk["dominant_cluster"]
        wk_total = latest_wk["total_items"]
        wk_days = latest_wk["days_count"]
        excerpt_paras = _extract_markdown_excerpt_paragraphs(
            str(latest_wk.get("essay_markdown") or ""),
            min_words=100,
            max_words=160,
        )
        excerpt_html = "".join(f"<p>{html.escape(p)}</p>" for p in excerpt_paras)
        delta_cls = _delta_css_class(wk_dom.get("delta"))
        weekly_section_html = f"""
    <section id="weekly-synthesis" aria-label="Latest Weekly Technical Synthesis">
      <div class="section-head">
        <h2>II. Latest Weekly Technical Synthesis</h2>
        <span><a href="weekly.html" style="color:var(--accent);text-decoration:none;">ALL WEEKLY REPORTS →</a></span>
      </div>
      <article class="weekly-feature-card">
        <div class="guide-kicker">
          <span>WEEK {wk_num:02d}, {wk_yr}</span>
          <span class="muted">· {html.escape(wk_range)}</span>
          <span class="muted">· {wk_total} ITEMS</span>
        </div>
        <h3><a href="weekly-{html.escape(wk_wid)}.html">Weekly GenAI Synthesis — Week {wk_num}, {wk_yr} ({html.escape(wk_range)})</a></h3>
        <div class="weekly-excerpt">
          {excerpt_html}
        </div>
        <div class="weekly-meta-bar">
          Dominant Cluster: <strong>{html.escape(wk_dom['cluster'])}</strong> ({wk_dom['share']:.1f}% share, <span class="{delta_cls}">{html.escape(wk_dom['delta_label'])}</span> WoW) · {wk_days} Daily Editions
        </div>
        <div class="briefing-actions">
          <a href="weekly-{html.escape(wk_wid)}.html">Read Full Weekly Synthesis →</a>
          <a href="weekly.html">All Weekly Reports →</a>
        </div>
      </article>
    </section>
    """

    # Section III: Daily Signals Preview (top 5 AI-relevant items with non-empty summaries)
    raw_daily_items = _parse_top10_items(latest_md)
    preview_items: List[Dict[str, str]] = []
    for it in raw_daily_items:
        if not is_ai_relevant_title(it["title"], it["url"]):
            continue
        raw_summary = it["summary"] or _enrich_missing_summary(
            it["title"], it["url"], it["hn_url"], allow_network=allow_network
        )
        if not raw_summary:
            continue
        item_copy = dict(it)
        item_copy["summary"] = raw_summary
        preview_items.append(item_copy)
        if len(preview_items) >= 5:
            break

    # Fallback if a minimal test fixture has < 5 AI-relevant summarized items
    if len(preview_items) < 5:
        seen_urls = {p["url"] for p in preview_items}
        for it in raw_daily_items:
            if it["url"] in seen_urls:
                continue
            raw_summary = it["summary"] or _enrich_missing_summary(
                it["title"], it["url"], it["hn_url"], allow_network=allow_network
            )
            if not raw_summary:
                continue
            item_copy = dict(it)
            item_copy["summary"] = raw_summary
            preview_items.append(item_copy)
            seen_urls.add(it["url"])
            if len(preview_items) >= 5:
                break

    daily_signal_cards: List[str] = []
    for idx, it in enumerate(preview_items, start=1):
        safe_url = _safe_http_url(it["url"])
        safe_title = html.escape(it["title"])
        safe_cat = html.escape(it["category"])
        safe_src = html.escape(it["source"])
        safe_date = html.escape(it["date"])
        kicker_bits = [f'<span class="briefing-tag">{safe_cat}</span>', f"<span>{safe_src}</span>"]
        if safe_date:
            kicker_bits.append(f"<span>{safe_date}</span>")
        formatted_summary = _format_inline_math(it["summary"])
        daily_signal_cards.append(
            f"""
            <article class="briefing-item" data-category="{safe_cat}">
              <div class="briefing-num">{idx:02d}</div>
              <div class="briefing-content">
                <div class="briefing-meta">{'<span>·</span>'.join(kicker_bits)}</div>
                <h3><a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title}</a></h3>
                <p class="briefing-summary">{formatted_summary}</p>
                <div class="briefing-actions">
                  <a href="{safe_url}" target="_blank" rel="noopener noreferrer">Read Source ↗</a>
                </div>
              </div>
            </article>
            """
        )

    # Section IV: Past Issues Archive (internal links only; zero external outbound links)
    archive_rows: List[str] = []
    for d in sorted_dates:
        items_d = _parse_top10_items(archive_map[d])
        leads_plain = " · ".join(
            html.escape(it["title"])
            for it in items_d[:3]
            if (it.get("title") or "").strip()
        )
        archive_rows.append(
            f"""
            <tr>
              <td class="archive-date"><a href="{html.escape(d)}.html">{html.escape(d)} →</a></td>
              <td class="archive-leads">{leads_plain}</td>
            </tr>
            """
        )

    index_title = "The GenAI Briefing — Engineering Guides, Weekly Synthesis & Daily Signals"
    index_desc = (
        "Original Generative AI engineering guides, weekly technical syntheses, and curated daily "
        "signals covering LLM inference, agent harnesses, evaluation, and frontier lab releases."
    )
    index_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": f"{SITE_URL}/#website",
                "name": "The GenAI Briefing",
                "url": f"{SITE_URL}/",
                "description": index_desc,
                "publisher": {"@id": f"{SITE_URL}/#organization"},
            },
            _schema_organization(),
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(index_title)}</title>
  {_seo_head('index.html', index_title, index_desc, jsonld=index_jsonld)}{_render_adsense_head_snippet()}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page="index", latest_date=latest_date, edition_date=latest_date)}

    <section id="guides" aria-label="Featured Deep-Dive Guides">
      <div class="section-head">
        <h2>I. Featured Deep-Dive Guides</h2>
        <span><a href="guides.html" style="color:var(--accent);text-decoration:none;">ALL {len(EVERGREEN_GUIDES)} GUIDES →</a></span>
      </div>
      {lead_guide_html}
      <div class="guide-list">
        {"".join(guide_cards)}
      </div>
    </section>

    {weekly_section_html}

    {_render_editorial_ad_slot()}

    <section id="daily-signals" aria-label="Daily Signals Preview">
      <div class="section-head">
        <h2>III. Daily Signals Preview — {html.escape(latest_date)}</h2>
        <span><a href="{html.escape(latest_date)}.html" style="color:var(--accent);text-decoration:none;">READ FULL DAILY ISSUE ({html.escape(latest_date)}) →</a></span>
      </div>
      <div class="briefing-list">
        {"".join(daily_signal_cards)}
      </div>
      <div class="section-footer-cta">
        <a href="{html.escape(latest_date)}.html">Read Full Daily Issue ({html.escape(latest_date)}) →</a>
      </div>
    </section>

    <section id="archive" aria-label="Past Issues Archive">
      <div class="section-head">
        <h2>IV. Past Issues Archive</h2>
        <span>{len(sorted_dates)} EDITIONS PUBLISHED</span>
      </div>
      <table class="archive-table">
        <thead>
          <tr>
            <th>Issue Date</th>
            <th>Lead Technical Stories</th>
          </tr>
        </thead>
        <tbody>
          {"".join(archive_rows)}
        </tbody>
      </table>
    </section>

    {_render_subscribe_box_html()}

    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · PUBLISHED DAILY</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="{html.escape(latest_date)}.html">Latest Issue</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


def _render_podcasts_page_html(
    shows_data: List[Dict[str, Any]],
    latest_date: str,
) -> str:
    """Render `docs/podcasts.html` in the same clean editorial layout."""
    show_blocks: List[str] = []
    for idx, show in enumerate(shows_data, start=1):
        ep_notes: List[Dict[str, str]] = []
        for ep in show.get("episodes", []):
            ep_notes.append(
                {
                    "title": _strip_emojis(ep["title"]),
                    "url": ep["url"],
                    "kicker": ep.get("published") or show["name"],
                    "meta": ep.get("duration", ""),
                    "hn_url": "",
                    "summary": _clean_excerpt(ep.get("summary", ""), max_chars=340),
                }
            )
        notes_html = _render_notes_column_html(ep_notes, "Listen Episode")
        show_blocks.append(
            f"""
            <section id="show-{idx}">
              <div class="section-head">
                <h2>{idx:02d}. {html.escape(show["name"])} — Host: {html.escape(show["host"])}</h2>
                <span><a href="{_safe_http_url(show["apple_url"])}" target="_blank" rel="noopener noreferrer" style="color:var(--accent);text-decoration:none;">APPLE PODCASTS ↗</a></span>
              </div>
              <p style="font-family:var(--font-sans);font-size:0.84rem;color:var(--ink-muted);margin:0 0 8px;">Focus: {html.escape(show["focus"])}</p>
              {notes_html}
            </section>
            """
        )

    podcasts_title = "AI Engineering Podcasts & Episode Index — The GenAI Briefing"
    podcasts_desc = (
        "Generative AI podcast index with recent episode summaries from leading AI engineering and research shows."
    )
    podcasts_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": "AI Engineering Podcasts & Episode Index",
                "description": podcasts_desc,
                "url": f"{SITE_URL}/podcasts.html",
                "publisher": _schema_organization(),
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("Podcasts", f"{SITE_URL}/podcasts.html"),
            ]),
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(podcasts_title)}</title>
  {_seo_head('podcasts.html', podcasts_title, podcasts_desc, noindex=True, jsonld=podcasts_jsonld)}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page="podcasts", latest_date=latest_date)}
    <h1 class="page-h1">AI Engineering Podcasts &amp; Episode Index</h1>
    {"".join(show_blocks)}
    {_render_subscribe_box_html()}
    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · AUDIO &amp; PODCASTS DIRECTORY</div>
      <div><a href="/">Front Page</a> · <a href="tech-talks.html">Tech Talks Index</a> · <a href="{latest_date}.html">Latest Issue</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


def _render_tech_talks_page_html(
    channels_data: List[Dict[str, Any]],
    latest_date: str,
) -> str:
    """Render `docs/tech-talks.html` as a dedicated YouTube Tech Talks & Keynotes directory grouped by channel."""
    jump_pills: List[str] = []
    channel_blocks: List[str] = []

    for idx, ch in enumerate(channels_data, start=1):
        jump_pills.append(
            f'<a class="filter-pill" href="#channel-{idx}" style="text-decoration:none;">{idx:02d}. {html.escape(ch["name"])}</a>'
        )
        video_notes: List[Dict[str, str]] = []
        for vid in ch.get("videos", []):
            video_notes.append(
                {
                    "title": _strip_emojis(vid["title"]),
                    "url": vid["url"],
                    "kicker": ch["name"],
                    "meta": vid.get("published") or vid.get("meta") or "YouTube",
                    "hn_url": "",
                    "summary": _clean_excerpt(vid.get("summary", ""), max_chars=340),
                }
            )
        notes_html = _render_notes_column_html(video_notes, "Watch on YouTube")
        channel_blocks.append(
            f"""
            <section id="channel-{idx}">
              <div class="section-head">
                <h2>{idx:02d}. {html.escape(ch["name"])} — Host: {html.escape(ch.get("host", ch["name"]))}</h2>
                <span><a href="{_safe_http_url(ch["channel_url"])}" target="_blank" rel="noopener noreferrer" style="color:var(--accent);text-decoration:none;">YOUTUBE CHANNEL ↗</a></span>
              </div>
              <p style="font-family:var(--font-sans);font-size:0.84rem;color:var(--ink-muted);margin:0 0 8px;">Focus: {html.escape(ch["focus"])}</p>
              {notes_html}
            </section>
            """
        )

    jump_bar_html = (
        f'<div class="filter-bar" aria-label="Channel Directory">{"".join(jump_pills)}</div>'
        if jump_pills
        else ""
    )

    talks_title = "Generative AI Tech Talks & Keynotes — The GenAI Briefing"
    talks_desc = (
        "Directory of YouTube tech talks and keynotes on LLMs, AI agents, RAG and inference, grouped by channel."
    )
    talks_jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": "Generative AI Tech Talks & Keynotes Directory",
                "description": talks_desc,
                "url": f"{SITE_URL}/tech-talks.html",
                "publisher": _schema_organization(),
            },
            _schema_breadcrumbs([
                ("Home", f"{SITE_URL}/"),
                ("Tech Talks", f"{SITE_URL}/tech-talks.html"),
            ]),
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="sage">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(talks_title)}</title>
  {_seo_head('tech-talks.html', talks_title, talks_desc, noindex=True, jsonld=talks_jsonld)}
  {EDITORIAL_CSS_AND_JS}
</head>
<body>
  <div class="page-wrap">
    {_render_masthead(active_page="tech_talks", latest_date=latest_date)}
    <h1 class="page-h1">Generative AI Tech Talks &amp; Keynotes Directory</h1>
    <div class="editorial-callout">
      <h3>YouTube Tech Talks &amp; Keynotes Directory ({len(channels_data)} Channels)</h3>
      <p>Curated technical keynotes, engineering lightboards, and academic seminars from Google Cloud Tech, IBM Technology, The Pragmatic Engineer, IBM Developer, Stanford CS25, LangChain, Andrej Karpathy, Anthropic, OpenAI, and Google DeepMind.</p>
    </div>
    {jump_bar_html}
    {"".join(channel_blocks)}
    {_render_subscribe_box_html()}
    <footer class="footer">
      <div>THE GENAI BRIEFING · JABI.IO · TECH TALKS &amp; KEYNOTES DIRECTORY</div>
      <div><a href="/">Front Page</a> · <a href="podcasts.html">Podcasts Index</a> · <a href="{latest_date}.html">Latest Issue</a> · <a href="feed.xml">RSS Feed</a> · {_footer_trust_links()}</div>
    </footer>
  </div>
</body>
</html>"""


def _build_offline_podcast_shows(archive_map: Dict[str, str], episodes_per_show: int = 3) -> List[Dict[str, Any]]:
    """Build podcast directory data from archived digests when live podcast RSS fetching is disabled or unavailable."""
    by_show: Dict[str, List[Dict[str, str]]] = {s["name"]: [] for s in FEATURED_PODCAST_SHOWS}
    seen_urls: Set[str] = set()

    for arch_date in sorted(archive_map.keys(), reverse=True):
        pod_md = _extract_section_markdown(archive_map[arch_date], "Podcast") or _extract_section_markdown(
            archive_map[arch_date], "Audio"
        )
        for note in _parse_bullet_notes(pod_md, kind="podcast"):
            norm_url = note["url"].strip().rstrip("/").lower()
            if not norm_url or norm_url in seen_urls:
                continue
            matched_name = ""
            kicker_low = note["kicker"].lower()
            for show in FEATURED_PODCAST_SHOWS:
                sname = show["name"]
                if sname.lower() in kicker_low or kicker_low in sname.lower() or sname.split(":")[0].lower() in kicker_low:
                    matched_name = sname
                    break
            if matched_name and len(by_show[matched_name]) < episodes_per_show:
                seen_urls.add(norm_url)
                by_show[matched_name].append(
                    {
                        "title": note["title"],
                        "url": note["url"],
                        "summary": note["summary"],
                        "published": arch_date,
                        "duration": note["meta"] or "Audio",
                    }
                )

    shows_data: List[Dict[str, Any]] = []
    for show in FEATURED_PODCAST_SHOWS:
        eps = by_show.get(show["name"], [])
        if eps:
            shows_data.append(
                {
                    "name": show["name"],
                    "host": show["host"],
                    "focus": show["focus"],
                    "apple_url": show["apple_url"],
                    "episodes": eps,
                }
            )
    return shows_data


def rebuild_docs_site(
    output_dir: Path,
    docs_dir: Path | None = None,
    latest_fallback_date: str = "",
    fetch_live_hubs: bool | None = None,
    allow_gemini_weekly: bool = False,
) -> None:
    """Regenerate all GitHub Pages HTML files, weekly syntheses, evergreen guides, trust pages, RSS feed, robots.txt, and sitemap.xml."""
    target_docs = docs_dir if docs_dir is not None else output_dir.parent / "docs"
    target_docs.mkdir(parents=True, exist_ok=True)
    assets_dir = target_docs / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "style.css").write_text(EDITORIAL_STYLESHEET_CSS, encoding="utf-8")
    (target_docs / ".nojekyll").write_text("", encoding="utf-8")
    (target_docs / "CNAME").write_text("jabi.io\n", encoding="utf-8")

    ads_client = _normalize_adsense_client_id()
    if ads_client:
        pub_id = ads_client.replace("ca-", "", 1)
        ads_txt_content = f"google.com, {pub_id}, DIRECT, f08c47fec0942fa0\n"
    else:
        ads_txt_content = (
            "# Google AdSense ads.txt for jabi.io — set GOOGLE_ADSENSE_CLIENT_ID (ca-pub-XXXXXXXXXXXXXXXX) to populate\n"
        )
    (target_docs / "ads.txt").write_text(ads_txt_content, encoding="utf-8")

    archive_files = {
        p.name.split("_genai_digest.md")[0]: p
        for p in output_dir.glob("*_genai_digest.md")
    }
    archive_dates = sorted(archive_files.keys())
    archive_map: Dict[str, str] = {
        arch_date: md_path.read_text(encoding="utf-8")
        for arch_date, md_path in archive_files.items()
    }
    duplicates = _detect_duplicate_digests(archive_map)

    if fetch_live_hubs is None:
        is_live_docs_build = docs_dir is None and output_dir.name == "digests"
    else:
        is_live_docs_build = bool(fetch_live_hubs)

    weekly_reports = build_weekly_reports(
        archive_map=archive_map,
        duplicate_dates=set(duplicates.keys()),
        parse_items_fn=_parse_top10_items,
        weekly_dir=output_dir / "weekly",
        allow_gemini=allow_gemini_weekly,
    )

    for arch_date in archive_dates:
        md_text = archive_map[arch_date]
        arch_title = f"The GenAI Briefing — {arch_date}"
        arch_html = _render_daily_digest_html(
            markdown_content=md_text,
            title=arch_title,
            current_date=arch_date,
            archive_dates=archive_dates,
            canonical_date=duplicates.get(arch_date),
            allow_network=is_live_docs_build,
        )
        (target_docs / f"{arch_date}.html").write_text(arch_html, encoding="utf-8")

    index_html = _render_index_portal_html(
        archive_map=archive_map,
        allow_network=is_live_docs_build,
        weekly_reports=weekly_reports,
    )
    (target_docs / "index.html").write_text(index_html, encoding="utf-8")

    latest_d = archive_dates[-1] if archive_dates else latest_fallback_date
    (target_docs / "feed.xml").write_text(
        _render_rss_feed_xml(archive_map=archive_map, site_url=SITE_URL),
        encoding="utf-8",
    )
    (target_docs / "weekly-feed.xml").write_text(
        _render_weekly_rss_feed_xml(weekly_reports=weekly_reports, site_url=SITE_URL),
        encoding="utf-8",
    )
    (target_docs / "weekly.html").write_text(
        _render_weekly_index_html(weekly_reports=weekly_reports, latest_date=latest_d),
        encoding="utf-8",
    )
    for rep in weekly_reports:
        (target_docs / f"weekly-{rep['week_id']}.html").write_text(
            _render_weekly_report_html(
                report=rep,
                all_reports=weekly_reports,
                latest_date=latest_d,
            ),
            encoding="utf-8",
        )
    (target_docs / "guides.html").write_text(_render_guides_index_html(latest_d), encoding="utf-8")
    for guide in EVERGREEN_GUIDES:
        (target_docs / f"{guide['slug']}.html").write_text(
            _render_guide_article_html(guide, latest_date=latest_d),
            encoding="utf-8",
        )
    (target_docs / "about.html").write_text(_render_about_page_html(latest_d), encoding="utf-8")
    (target_docs / "faq.html").write_text(_render_faq_page_html(latest_d), encoding="utf-8")
    (target_docs / "contact.html").write_text(_render_contact_page_html(latest_d), encoding="utf-8")
    (target_docs / "terms.html").write_text(_render_terms_page_html(latest_d), encoding="utf-8")
    (target_docs / "privacy.html").write_text(
        _render_privacy_page_html(latest_date=latest_d, include_adsense=False),
        encoding="utf-8",
    )
    (target_docs / "robots.txt").write_text(_render_robots_txt(), encoding="utf-8")
    (target_docs / "sitemap.xml").write_text(
        _render_sitemap_xml(
            archive_dates=archive_dates,
            latest_date=latest_d,
            duplicate_dates=set(duplicates.keys()),
            weekly_reports=weekly_reports,
        ),
        encoding="utf-8",
    )

    try:
        channels_data = fetch_detailed_tech_talks_hub(
            videos_per_channel=3,
            fetch_live=is_live_docs_build,
        )
        tech_talks_page_html = _render_tech_talks_page_html(
            channels_data=channels_data,
            latest_date=latest_d,
        )
        (target_docs / "tech-talks.html").write_text(tech_talks_page_html, encoding="utf-8")
    except Exception:
        pass

    shows_data: List[Dict[str, Any]] = []
    if is_live_docs_build:
        try:
            shows_data = fetch_detailed_podcast_hub(episodes_per_show=3)
        except Exception:
            shows_data = []
    if not shows_data and archive_map:
        shows_data = _build_offline_podcast_shows(archive_map, episodes_per_show=3)
    if shows_data:
        podcasts_page_html = _render_podcasts_page_html(
            shows_data=shows_data,
            latest_date=latest_d,
        )
        (target_docs / "podcasts.html").write_text(podcasts_page_html, encoding="utf-8")


def save_markdown_digest(
    markdown_content: str,
    output_dir: Path,
    timestamp: datetime | None = None,
    docs_dir: Path | None = None,
) -> Path:
    """Save the digest to a dated Markdown file, update `latest.md`, and rebuild GitHub Pages HTML in `docs/`."""
    ts = timestamp or datetime.now()
    date_str = ts.strftime("%Y-%m-%d")
    output_dir.mkdir(parents=True, exist_ok=True)

    dated_filename = f"{date_str}_genai_digest.md"
    dated_path = output_dir / dated_filename
    dated_path.write_text(markdown_content, encoding="utf-8")

    latest_path = output_dir / "latest.md"
    latest_path.write_text(markdown_content, encoding="utf-8")

    rebuild_docs_site(
        output_dir=output_dir,
        docs_dir=docs_dir,
        latest_fallback_date=date_str,
    )
    return dated_path
