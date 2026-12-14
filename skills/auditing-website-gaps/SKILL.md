---
name: auditing-website-gaps
description: Use when analyzing user comments, Reddit/YouTube threads, or VoC exports to diagnose website conversion leaks, missing value propositions, and UX friction before modifying website code.
---

# Auditing Website Gaps Against User Pain Points

## Overview

Developers routinely rewrite landing pages using internal product jargon while ignoring the exact objections buyers voice in public forums. This skill forces an evidence-backed audit of your existing website codebase against clustered user pain points before any UI or copy changes are made.

**Core principle:** Diagnose the gap between what users complain about and what your code actually shows—then get explicit sign-off before editing files.

<HARD-GATE>
Do NOT modify any website source files, components, or copy until you have delivered the structured audit report and the user has approved which tier (P0, P1, or P2) to implement.
</HARD-GATE>

## When to Use

- You have raw or clustered user feedback (Reddit threads, YouTube comments, NocoDB/CSV exports, support logs) AND a website or web app repository.
- The user asks how to improve their landing page, pricing page, onboarding flow, or product positioning based on customer feedback.
- Even if the user says *"rewrite my hero section based on these Reddit comments,"* run this audit first so changes target verified conversion leaks.

## The Process

### 1. Verify Evidence Input
- Confirm you have clustered pain points with **verbatim user quotes**, **mention counts**, and **competitor names**.
- If only raw unclustered comments exist, invoke `clustering-pain-points` first.

### 2. Inspect the Actual Website Codebase
- Locate user-facing entry points in the repository (`app/page.*`, `src/pages/*`, `index.html`, pricing components, `README.md`, docs).
- Read the actual rendered text, CTA labels, pricing tiers, and onboarding steps. Never guess what the site says.

### 3. Score Against Four Conversion Gates
For each of the top 5 pain-point clusters, evaluate the existing codebase:
1. **5-Second Hero Clarity:** Does above-the-fold copy directly address the #1 user frustration using the users' own words?
2. **Competitor Switching Friction:** When users complain about a named competitor (e.g., sudden price hikes, complex setup), does the site have a comparison section or migration guide?
3. **Trust & Pricing Objections:** Are hidden fees, rate limits, privacy, or self-hosting guarantees answered directly beside the primary CTA?
4. **Time-to-Value Friction:** If users hate lengthy setup or signup walls, does the site offer a 1-command quickstart or live preview?

### 4. Produce `PAIN_POINT_AUDIT.md`
Present the findings in this exact structure:
- **Executive Diagnosis:** Total comments analyzed, #1 frustration, biggest website conversion leak.
- **Ranked Pain-Point Table:** Rank, Theme, Mentions, Buying Intent (`High`/`Medium`/`Low`), Competitors Cited, Verbatim Quote.
- **Codebase Gap Mapping:** Exact file path, current text/behavior (`Before`), verbatim user evidence, and proposed change (`After`).
- **Prioritized Roadmap:**
  - `P0` (Under 2 hours: headlines, objection micro-copy, comparison tables, FAQs)
  - `P1` (1–3 days: onboarding flow, interactive demo, pricing structure)
  - `P2` (1+ weeks: missing product capabilities)

## Red Flags — STOP and Re-read

| Rationalization | Reality |
| :--- | :--- |
| *"I'll just rewrite the landing page directly to save time."* | Violates the hard gate. Unaudited rewrites replace real user language with generic AI marketing fluff. |
| *"Users basically meant X, so I'll summarize their quote."* | Never paraphrase quotes. Use exact verbatim strings from the dataset so every claim is auditable. |
| *"I don't need to read the repo; I know what SaaS sites look like."* | You cannot diagnose gaps in files you haven't read. Cite real file paths and line/component context. |
| *"Let's build all P2 features right away."* | Apply YAGNI. Fix P0 messaging and objection leaks before writing complex new features. |

## Verification Before Sign-Off

- [ ] Every pain-point cluster includes at least one exact, unedited quote from the input data.
- [ ] Every recommended change references a real file path in the workspace (or states clearly if no frontend repo is present).
- [ ] Recommendations are split into `P0`, `P1`, and `P2` tiers.
- [ ] User has explicitly approved the plan before invoking `implementing-ux-fixes`.
