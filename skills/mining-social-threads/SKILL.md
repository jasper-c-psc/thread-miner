---
name: mining-social-threads
description: >
  Use when the user wants Reddit threads, YouTube comments, or forum
  complaints collected for voice-of-customer research, or names a subreddit,
  video, niche, or competitor thread to mine. Also use when
  clustering-pain-points has no extraction file yet.
---

# Mining social threads

Collect public Reddit threads and YouTube comments, then extract pain points. `scripts/collect.py` is the only fetcher. It sleeps 3.5–5 seconds between remote requests. Local Ollama is the default. Grok, DeepSeek, Gemini, OpenAI, and any OpenAI-compatible server are selected with `--provider`.

This skill is done when the extractor's summary is in the conversation and you have named the JSONL path. Clustering, auditing, and website edits are later skills.

## Steps

1. **Name the sources.** Use the subreddit, video URL, or query the user gave. When they named only a niche, pick at most two public subreddits and one YouTube search, and say which ones you picked before you run the script.
   Done when the command line contains every source you will fetch.

2. **Choose the extractor.** Use local Ollama unless the user names another model. For Ollama, from the thread-miner repository:

   ```bash
   docker compose up -d
   docker compose exec ollama ollama pull qwen2.5:7b
   ```

   Skip the pull when `ollama list` already shows `qwen2.5:7b`. Skip the stack when the user asked for raw comments only (`--skip-extract`), and skip it for a cloud provider.
   For a named cloud model, export the key in the environment or a gitignored `.env`. Do not put the key on the command line.

   | `--provider` | Key variable | Default model |
   | --- | --- | --- |
   | `ollama` | none | `qwen2.5:7b` |
   | `grok` | `XAI_API_KEY` | `grok-4.7` |
   | `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-flash` |
   | `gemini` | `GEMINI_API_KEY` | `gemini-4-hydrogen` |
   | `openai` | `OPENAI_API_KEY` | set `--model` |
   | `compatible` | `THREAD_MINER_API_KEY` when the server requires one | set `--model` and `--base-url` |

   `compatible` is any other OpenAI-compatible chat server (OpenRouter, Groq, Together, LM Studio, and the rest). `--model` replaces the default. `XAI_MODEL`, `DEEPSEEK_MODEL`, `GEMINI_MODEL`, and `OPENAI_MODEL` do the same.
   Done when Ollama answers `http://127.0.0.1:11434/api/tags`, the cloud command includes `--provider`, or you passed `--skip-extract`.

3. **Run the collector.** Do not call Reddit, YouTube, or another scraper yourself.

   ```bash
   python skills/mining-social-threads/scripts/collect.py --subreddit smallbusiness --query "CRM pricing" --post-limit 5
   ```

   Add `--youtube-url` for a video the user named, or `--youtube-search` when they asked for YouTube. Add `--provider grok` (or `deepseek`, `gemini`, `openai`, `compatible`) when step 2 selected one. On Unix, use `python3` when `python` is absent. YouTube needs `yt-dlp` on `PATH` (`pip install yt-dlp`). `--help` lists the flags.
   Done when the process exits and prints `raw`, `kept`, `rejected`, and `out`.

4. **Read those four lines.** `kept` rows passed the verbatim check: `verbatim_quote` is a slice of the fetched comment. `rejected` rows were dropped. Raw comments are in the `--raw-out` file (default `data/raw-comments.jsonl`).
   If the model call failed, the raw file is still written and `out` has no new extractions. Fix the server or the key and rerun with `--from-raw data/raw-comments.jsonl` so you do not fetch Reddit again. The summary also prints `provider` and `model`.
   Done when you can point to the JSONL path and the three counts.

5. **Hand off.** Tell the user the path. When they want themes next, open `clustering-pain-points`.

## Kept record

Each kept line has `source`, `source_url`, `verbatim_quote`, `pain`, `theme`, `buying_intent` (`high`, `medium`, `low`, or `none`), `author`, `score`, and `collected_at`. The script writes the source slice into `verbatim_quote`, not the model's wording.

## NocoDB and ntfy

The JSONL file is the record. Set `NOCODB_URL`, `NOCODB_TOKEN`, and `NOCODB_TABLE` to mirror kept rows into a table with those column names. Set `NTFY_URL` to push `buying_intent=high` rows to topic `thread-miner` (`NTFY_TOPIC` overrides the topic). Leave them unset to keep everything in the JSONL file. NocoDB is at `http://127.0.0.1:8080` and ntfy is at `http://127.0.0.1:8091` after `docker compose up -d`.

## When a fetch fails

- Reddit returns 429: the script waits and retries that request once. If it still fails, stop. Do not switch to a logged-in session or a private API.
- `yt-dlp` is missing: install it and rerun the YouTube portion. Reddit rows already written still stand.
- A quote that is not in the fetched text is discarded. Leave it discarded.

## Common mistakes

- Fetching Reddit `.json` in the shell and pasting comments into the model. The script is the fetcher.
- Re-running a full scrape to retry extraction. Use `--from-raw`.
- Treating `pain` as evidence. The quote and `source_url` are the evidence.
- Passing an API key as a command flag. The script reads it from the environment.
