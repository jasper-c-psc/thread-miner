# thread-miner

**An open-source Voice-of-Customer (VoC) pipeline & agentic skills framework that turns raw social media comments into verified website improvements.**

`thread-miner` gives your coding agent a structured product-research methodology. Instead of guessing what headlines to write or which features to build next, your agent collects real user complaints from Reddit, YouTube, and forums using open tools, extracts ranked pain points with local Ollama or a cloud model (Grok, DeepSeek, Gemini, OpenAI, or any OpenAI-compatible API), audits your website codebase against those complaints, and ships targeted fixes.

## How it works

It starts the moment you point your coding agent at a market niche, a competitor's Reddit thread, or an export of user comments.

1. **`mining-social-threads`** — Collects nested Reddit threads (via public `.json` endpoints) and YouTube comments (via `yt-dlp`) without paid social APIs, filters out low-signal noise, and extracts structured JSON through **Ollama** (`qwen2.5:7b`) or `--provider grok`, `deepseek`, `gemini`, `openai`, or `compatible`, then stores the kept rows in **NocoDB**.
2. **`clustering-pain-points`** — Deduplicates raw records, groups complaints by root frustration and buying intent, and locks every cluster to **verbatim user quotes** (no paraphrased or invented evidence).
3. **`auditing-website-gaps`** — Inspects your actual website repository (`app/`, `src/`, `docs/`, pricing pages, onboarding flows) and maps every high-intent user complaint to specific conversion leaks and missing copy. There is a hard gate: **no code changes are written until you approve the audit report**.
4. **`implementing-ux-fixes`** — Breaks approved improvements into bite-sized tasks (P0 copy/CTA wins first, P1 UX flows second), mirrors the users' exact vocabulary in your UI, and verifies builds before finishing.

And because the skills trigger automatically when relevant context appears, you don't need to memorize slash commands—your coding agent simply follows the workflow.

---

## Installation

Installation differs by agent harness. If you use more than one, install `thread-miner` separately for each one.

### Claude Code

Register the marketplace and install the plugin inside Claude Code:

```bash
/plugin marketplace add <your-github-username>/thread-miner
/plugin install thread-miner@thread-miner-marketplace
```

### Cursor

In Cursor Agent chat, run:

```bash
/add-plugin thread-miner
```

Or copy `.claude-plugin/` and `skills/` into your workspace's `.cursor/` plugin directory.

### Codex CLI

Tell Codex in a session:

```text
Fetch and follow instructions from https://raw.githubusercontent.com/<your-github-username>/thread-miner/refs/heads/main/.codex/INSTALL.md
```

### OpenCode

Tell OpenCode in a session:

```text
Fetch and follow instructions from https://raw.githubusercontent.com/<your-github-username>/thread-miner/refs/heads/main/.opencode/INSTALL.md
```

### Gemini CLI

```bash
gemini extensions install https://github.com/<your-github-username>/thread-miner
gemini extensions update thread-miner
```

### Universal (`npx skills`)

Works across Claude Code, Cursor, Codex, OpenCode, Gemini CLI, Windsurf, and GitHub Copilot:

```bash
npx skills add <your-github-username>/thread-miner
```

---

## Verify Installation

Start a fresh session in your website repository and ask:

> *"Mine r/smallbusiness for complaints about CRM pricing and audit my landing page against what you find."*

If `thread-miner` is active, your agent will invoke `mining-social-threads` or `clustering-pain-points` and produce an evidence-backed audit before touching any code.

---

## What's Inside

### Skills Library

| Skill | Purpose | Hard Gate / Iron Law |
| :--- | :--- | :--- |
| **`mining-social-threads`** | Scrapes Reddit and YouTube comments and extracts structured JSON through Ollama or a cloud model. | Respects rate limits (`3.5s–5s` jitter); never stores unvalidated LLM output. |
| **`clustering-pain-points`** | Aggregates raw comments into ranked pain-point themes with frequency and buying-intent scores. | **Zero invented quotes** — every claim requires a verbatim excerpt and source URL. |
| **`auditing-website-gaps`** | Audits your existing frontend codebase against top user complaints and competitor churn reasons. | **No edits before audit sign-off** — produces `PAIN_POINT_AUDIT.md` first. |
| **`implementing-ux-fixes`** | Applies P0/P1 copy, comparison table, and UX changes using exact customer phrasing. | Must run project build/lint checks after applying changes. |

### Self-Hosted Infrastructure (`docker-compose.yml`)

100% open-source stack with zero recurring API fees:
- **Collector:** Python (stdlib HTTP + `yt-dlp`)
- **Local LLM:** Ollama (`qwen2.5:7b` with JSON Schema output). This is the default.
- **Cloud models (optional):** Grok (`XAI_API_KEY`, `grok-4.7`), DeepSeek (`DEEPSEEK_API_KEY`, `deepseek-flash`), Gemini (`GEMINI_API_KEY`, `gemini-4-hydrogen`), OpenAI (`OPENAI_API_KEY` plus `--model`), or `--provider compatible` with `--base-url` for any other OpenAI-compatible API. Keys stay in the environment or a gitignored `.env`.
- **Database & UI:** NocoDB + PostgreSQL
- **Real-Time Alerts:** ntfy (pushes high-intent leads to desktop/mobile)

---

## Philosophy

- **Evidence over intuition:** Website headlines fail when written in founder jargon. Every headline, FAQ, and comparison table must trace back to real words typed by frustrated users.
- **Verbatim integrity:** AI summaries flatten nuance. Skills enforce keeping original user quotes intact alongside every extracted insight.
- **Local-first & zero lock-in:** Your research database, model weights, and scraping workers stay on your own machine or VPS under the MIT License.
- **YAGNI on product features:** Do not build P2 features until P0 landing-page clarity and objection handling have been tested against real user objections.

---

## License

MIT License — see `LICENSE` for details.