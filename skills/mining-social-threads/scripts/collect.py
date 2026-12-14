#!/usr/bin/env python3
"""Collect public Reddit and YouTube comments and extract validated pain points.

The JSONL file written by --out is the record. A row is written only when
verbatim_quote is a slice of the fetched comment. NocoDB and ntfy are optional
mirrors, enabled by environment variables.

Exit codes: 0 success, 1 extraction or fetch failure after a partial run,
2 bad arguments, a missing API key, or a missing YouTube dependency when
YouTube was requested and nothing else was collected.

The default model is local Ollama. --provider grok, deepseek, gemini, openai,
or compatible calls that API instead. Keys are read from the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

JITTER_MIN = 3.5
JITTER_MAX = 5.0
MIN_CHARS = 40
USER_AGENT = "thread-miner/0.1 (local voice-of-customer research)"
INTENTS = {"high", "medium", "low", "none"}

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "verbatim_quote": {"type": "string"},
                    "pain": {"type": "string"},
                    "theme": {"type": "string"},
                    "buying_intent": {
                        "type": "string",
                        "enum": ["high", "medium", "low", "none"],
                    },
                },
                "required": ["verbatim_quote", "pain", "theme", "buying_intent"],
            },
        }
    },
    "required": ["items"],
}

SYSTEM_PROMPT = (
    "You extract product pain points from public comments. "
    "Return JSON with an items array. "
    "verbatim_quote must be copied from the comment text with no edits. "
    "Omit jokes, memes, and comments with no complaint and no buying question. "
    "buying_intent is high only when the author is choosing, switching, "
    "or asking what to buy or pay. "
    "pain is one sentence naming the frustration. "
    "theme is a 2-4 word label."
)

# Defaults match each vendor's current first-call sample. --model overrides them.
PROVIDERS = {
    "ollama": {
        "style": "ollama",
        "model": "qwen2.5:7b",
        "model_env": "OLLAMA_MODEL",
        "base": "http://127.0.0.1:11434",
        "base_env": "OLLAMA_HOST",
        "key_env": "",
    },
    "grok": {
        "style": "grok",
        "model": "grok-4.7",
        "model_env": "XAI_MODEL",
        "base": "https://api.x.ai/v1",
        "base_env": "",
        "key_env": "XAI_API_KEY",
    },
    "deepseek": {
        "style": "chat",
        "model": "deepseek-flash",
        "model_env": "DEEPSEEK_MODEL",
        "base": "https://api.deepseek.com",
        "base_env": "",
        "key_env": "DEEPSEEK_API_KEY",
    },
    "gemini": {
        "style": "chat",
        "model": "gemini-4-hydrogen",
        "model_env": "GEMINI_MODEL",
        "base": "https://generativelanguage.googleapis.com/v1beta/openai",
        "base_env": "",
        "key_env": "GEMINI_API_KEY",
    },
    "openai": {
        "style": "chat",
        "model": "",
        "model_env": "OPENAI_MODEL",
        "base": "https://api.openai.com/v1",
        "base_env": "OPENAI_BASE_URL",
        "key_env": "OPENAI_API_KEY",
    },
    "compatible": {
        "style": "chat",
        "model": "",
        "model_env": "THREAD_MINER_MODEL",
        "base": "",
        "base_env": "THREAD_MINER_BASE_URL",
        "key_env": "THREAD_MINER_API_KEY",
    },
}


class Polite:
    """Sleep 3.5–5s between remote calls. The first call is immediate."""

    def __init__(self) -> None:
        self.calls = 0

    def wait(self) -> None:
        if self.calls:
            time.sleep(random.uniform(JITTER_MIN, JITTER_MAX))
        self.calls += 1


def http_base(value: str) -> str:
    value = value.rstrip("/")
    if not value.startswith(("http://", "https://")):
        value = "http://" + value
    return value


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def collapsed_len(text: str) -> int:
    return len(" ".join(text.split()))


def source_slice(source: str, quote: str) -> str | None:
    """Return the source span that matches quote, or None.

    Whitespace runs may differ. The returned text is the source's own
    characters, so a paraphrase does not match.
    """
    cleaned = " ".join(quote.split())
    if not cleaned or not source:
        return None
    parts = [re.escape(part) for part in cleaned.split(" ")]
    match = re.search(r"\s+".join(parts), source)
    if match is None:
        return None
    return match.group(0)


def request_json(url: str, polite: Polite) -> object:
    polite.wait()
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    def once() -> object:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        return once()
    except urllib.error.HTTPError as exc:
        if exc.code != 429:
            raise
        time.sleep(10 + random.uniform(JITTER_MIN, JITTER_MAX))
        return once()


def reddit_permalink(permalink: str) -> str:
    if permalink.startswith("http"):
        return permalink
    return "https://www.reddit.com" + permalink


def comment_record(data: dict, source: str) -> dict | None:
    body = data.get("body") or ""
    author = data.get("author") or ""
    if author in {"AutoModerator", "[deleted]"}:
        return None
    if body in {"[removed]", "[deleted]"}:
        return None
    if collapsed_len(body) < MIN_CHARS:
        return None
    return {
        "source": source,
        "source_url": reddit_permalink(data.get("permalink") or ""),
        "text": body,
        "author": author,
        "score": int(data.get("score") or 0),
        "collected_at": now_iso(),
    }


def walk_comments(listing: object, limit: int, out: list[dict]) -> None:
    if not isinstance(listing, dict):
        return
    children = (listing.get("data") or {}).get("children") or []
    for child in children:
        if len(out) >= limit:
            return
        if not isinstance(child, dict) or child.get("kind") != "t1":
            continue
        data = child.get("data") or {}
        record = comment_record(data, "reddit")
        if record:
            out.append(record)
        replies = data.get("replies")
        if isinstance(replies, dict):
            walk_comments(replies, limit, out)


def posts_from_listing(payload: object) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    children = (payload.get("data") or {}).get("children") or []
    posts = []
    for child in children:
        if isinstance(child, dict) and child.get("kind") == "t3":
            posts.append(child.get("data") or {})
    return posts


def post_record(post: dict) -> dict | None:
    title = (post.get("title") or "").strip()
    selftext = post.get("selftext") or ""
    text = title if not selftext else f"{title}\n\n{selftext}"
    if collapsed_len(text) < MIN_CHARS:
        return None
    if selftext in {"[removed]", "[deleted]"}:
        return None
    return {
        "source": "reddit",
        "source_url": reddit_permalink(post.get("permalink") or ""),
        "text": text,
        "author": post.get("author") or "",
        "score": int(post.get("score") or 0),
        "collected_at": now_iso(),
    }


def collect_subreddit(
    subreddit: str,
    query: str,
    post_limit: int,
    comment_limit: int,
    polite: Polite,
) -> list[dict]:
    subreddit = subreddit.removeprefix("r/").strip().strip("/")
    if not subreddit:
        return []
    if query:
        params = urllib.parse.urlencode(
            {
                "raw_json": "1",
                "restrict_sr": "1",
                "sort": "relevance",
                "t": "year",
                "limit": str(post_limit),
                "q": query,
            }
        )
        url = f"https://www.reddit.com/r/{urllib.parse.quote(subreddit)}/search.json?{params}"
    else:
        params = urllib.parse.urlencode({"raw_json": "1", "limit": str(post_limit)})
        url = f"https://www.reddit.com/r/{urllib.parse.quote(subreddit)}/hot.json?{params}"

    records: list[dict] = []
    try:
        listing = request_json(url, polite)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"reddit listing failed for r/{subreddit}: {exc}", file=sys.stderr)
        return records

    for post in posts_from_listing(listing)[:post_limit]:
        own = post_record(post)
        if own:
            records.append(own)
        post_id = post.get("id")
        if not post_id:
            continue
        comment_params = urllib.parse.urlencode(
            {"raw_json": "1", "limit": str(comment_limit), "sort": "top"}
        )
        comment_url = f"https://www.reddit.com/comments/{post_id}.json?{comment_params}"
        try:
            payload = request_json(comment_url, polite)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"reddit comments failed for {post_id}: {exc}", file=sys.stderr)
            continue
        if isinstance(payload, list) and len(payload) > 1:
            found: list[dict] = []
            walk_comments(payload[1], comment_limit, found)
            records.extend(found)
    return records


def run_yt_dlp(args: list[str], polite: Polite) -> object:
    polite.wait()
    proc = subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "yt-dlp failed").strip()
        raise RuntimeError(detail.splitlines()[-1][:400])
    return json.loads(proc.stdout)


def youtube_search_urls(query: str, limit: int, polite: Polite) -> list[str]:
    payload = run_yt_dlp(
        [
            "yt-dlp",
            "--flat-playlist",
            "--dump-single-json",
            "--no-warnings",
            f"ytsearch{limit}:{query}",
        ],
        polite,
    )
    urls: list[str] = []
    entries = []
    if isinstance(payload, dict):
        entries = payload.get("entries") or [payload]
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        url = entry.get("url") or entry.get("webpage_url") or ""
        video_id = entry.get("id") or ""
        if url.startswith("http"):
            urls.append(url)
        elif video_id:
            urls.append(f"https://www.youtube.com/watch?v={video_id}")
    return urls


def comments_from_video(payload: object, limit: int) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    page = payload.get("webpage_url") or payload.get("original_url") or ""
    records: list[dict] = []
    for comment in payload.get("comments") or []:
        if len(records) >= limit:
            break
        if not isinstance(comment, dict):
            continue
        text = comment.get("text") or ""
        if collapsed_len(text) < MIN_CHARS:
            continue
        comment_id = comment.get("id") or ""
        url = f"{page}#comment-{comment_id}" if comment_id and page else page
        records.append(
            {
                "source": "youtube",
                "source_url": url,
                "text": text,
                "author": comment.get("author") or "",
                "score": int(comment.get("like_count") or 0),
                "collected_at": now_iso(),
            }
        )
    return records


def collect_youtube(url: str, limit: int, polite: Polite) -> list[dict]:
    payload = run_yt_dlp(
        [
            "yt-dlp",
            "--skip-download",
            "--write-comments",
            "--no-warnings",
            "--dump-single-json",
            "--extractor-args",
            f"youtube:max_comments={limit},comment_sort=top",
            url,
        ],
        polite,
    )
    return comments_from_video(payload, limit)


def dedupe(records: Iterable[dict]) -> list[dict]:
    seen: set[tuple[str, str]] = set()
    kept: list[dict] = []
    for record in records:
        key = (record.get("source_url") or "", " ".join((record.get("text") or "").split()).casefold())
        if key in seen or not key[1]:
            continue
        seen.add(key)
        kept.append(record)
    return kept


def append_jsonl(path: Path, rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            if isinstance(item, dict):
                rows.append(item)
    return rows


def parse_model_json(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("model JSON must be an object")
    return data


def match_quote(records: list[dict], quote: str) -> tuple[dict, str] | None:
    hits: list[tuple[dict, str]] = []
    for record in records:
        found = source_slice(record.get("text") or "", quote)
        if found:
            hits.append((record, found))
    if not hits:
        return None
    hits.sort(key=lambda item: len(item[0].get("text") or ""))
    return hits[0]


def accept_item(item: object, batch: list[dict]) -> dict | None:
    if not isinstance(item, dict):
        return None
    intent = str(item.get("buying_intent") or "").strip().lower()
    if intent not in INTENTS:
        return None
    matched = match_quote(batch, str(item.get("verbatim_quote") or ""))
    if matched is None:
        return None
    record, quote = matched
    if collapsed_len(quote) < MIN_CHARS:
        return None
    theme = str(item.get("theme") or "").strip() or "unlabeled"
    pain = str(item.get("pain") or "").strip()
    return {
        "source": record["source"],
        "source_url": record["source_url"],
        "verbatim_quote": quote,
        "pain": pain[:300],
        "theme": theme[:80],
        "buying_intent": intent,
        "author": record.get("author") or "",
        "score": record.get("score") or 0,
        "collected_at": record.get("collected_at") or now_iso(),
    }


def load_dotenv(path: Path) -> None:
    """Load KEY=value lines that are not already in the environment."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def strict_schema() -> dict:
    item = SCHEMA["properties"]["items"]["items"]
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": item["properties"],
                    "required": item["required"],
                },
            }
        },
        "required": ["items"],
    }


def resolve_extractor(args: argparse.Namespace, env: dict[str, str] | None = None) -> dict:
    """Pick the model call. Keys stay in the environment and are not printed."""
    source = os.environ if env is None else env
    name = (args.provider or "ollama").strip().lower()
    spec = PROVIDERS.get(name)
    if spec is None:
        names = ", ".join(PROVIDERS)
        raise RuntimeError(f"Unknown provider {name!r}. Use one of: {names}.")

    model = (args.model or "").strip()
    if not model:
        model = (source.get(spec["model_env"]) or "").strip()
    if not model:
        model = spec["model"]
    if not model:
        raise RuntimeError(f"Pass --model for provider {name}.")

    base = (args.base_url or "").strip()
    if not base and name == "ollama":
        base = (args.ollama_url or "").strip()
    if not base and spec["base_env"]:
        base = (source.get(spec["base_env"]) or "").strip()
    if not base:
        base = spec["base"]
    if not base:
        raise RuntimeError(f"Pass --base-url for provider {name}.")

    key_env = (args.api_key_env or "").strip() or spec["key_env"]
    key = ""
    if name != "ollama" and key_env:
        key = (source.get(key_env) or "").strip()
        if not key and (name != "compatible" or args.api_key_env):
            raise RuntimeError(
                f"Set {key_env} for provider {name}. "
                "Use the environment or a gitignored .env file. The value is not printed."
            )
    return {
        "name": name,
        "style": spec["style"],
        "model": model,
        "base": http_base(base),
        "key": key,
    }


def comment_block(batch: list[dict]) -> str:
    numbered = []
    for index, record in enumerate(batch, start=1):
        text = (record.get("text") or "")[:1500]
        numbered.append(f"Comment {index}\nurl: {record.get('source_url')}\ntext:\n{text}")
    return "\n\n".join(numbered)


def message_text(payload: dict) -> str:
    """Read text from an Ollama, Chat Completions, or Responses payload."""
    output_text = payload.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        return output_text
    output = payload.get("output")
    if isinstance(output, list):
        chunks: list[str] = []
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if isinstance(content, str) and content.strip():
                chunks.append(content)
            elif isinstance(content, list):
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    text = part.get("text") or ""
                    if text:
                        chunks.append(text)
        if chunks:
            return "\n".join(chunks)
    choices = payload.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        message = choices[0].get("message") or {}
        content = message.get("content") or ""
        if isinstance(content, str) and content.strip():
            return content
        reasoning = message.get("reasoning_content") or ""
        if isinstance(reasoning, str) and reasoning.strip():
            return reasoning
    message = payload.get("message") or {}
    content = message.get("content") or ""
    if isinstance(content, str) and content.strip():
        return content
    raise ValueError("model response has no text")


def items_from_payload(payload: dict, batch: list[dict]) -> tuple[list[dict], int]:
    data = parse_model_json(message_text(payload))
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError("model JSON has no items array")
    kept: list[dict] = []
    rejected = 0
    for item in items:
        accepted = accept_item(item, batch)
        if accepted:
            kept.append(accepted)
        else:
            rejected += 1
    return kept, rejected


def post_json_dict(url: str, payload: dict, headers: dict[str, str]) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300].replace("\n", " ")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc


def auth_headers(key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def chat_url(base: str) -> str:
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def responses_url(base: str) -> str:
    if base.endswith("/responses"):
        return base
    return base + "/responses"


def extract_batch(extractor: dict, batch: list[dict]) -> tuple[list[dict], int]:
    user = comment_block(batch)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    style = extractor["style"]
    if style == "ollama":
        payload = post_json_dict(
            extractor["base"] + "/api/chat",
            {
                "model": extractor["model"],
                "stream": False,
                "format": SCHEMA,
                "options": {"temperature": 0},
                "messages": messages,
            },
            {"Content-Type": "application/json"},
        )
        return items_from_payload(payload, batch)
    if style == "grok":
        payload = post_json_dict(
            responses_url(extractor["base"]),
            {
                "model": extractor["model"],
                "temperature": 0,
                "input": messages,
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "pain_points",
                        "strict": True,
                        "schema": strict_schema(),
                    }
                },
            },
            auth_headers(extractor["key"]),
        )
        return items_from_payload(payload, batch)

    url = chat_url(extractor["base"])
    headers = auth_headers(extractor["key"])
    body = {"model": extractor["model"], "temperature": 0, "messages": messages}
    try:
        payload = post_json_dict(url, {**body, "response_format": {"type": "json_object"}}, headers)
    except RuntimeError as exc:
        if "HTTP 400" in str(exc) and "response_format" in str(exc).lower():
            payload = post_json_dict(url, body, headers)
        else:
            raise
    return items_from_payload(payload, batch)


def post_json(url: str, payload: bytes, headers: dict[str, str]) -> None:
    req = urllib.request.Request(url, data=payload, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()


def mirror_nocodb(base: str, token: str, table: str, row: dict) -> None:
    url = f"{http_base(base)}/api/v2/tables/{urllib.parse.quote(table)}/records"
    post_json(
        url,
        json.dumps(row).encode("utf-8"),
        {"Content-Type": "application/json", "xc-token": token},
    )


def notify(base: str, topic: str, row: dict) -> None:
    text = f"{row['theme']}\n{row['verbatim_quote']}\n{row['source_url']}"
    post_json(
        f"{http_base(base)}/{urllib.parse.quote(topic)}",
        text.encode("utf-8"),
        {"Content-Type": "text/plain; charset=utf-8", "Title": "High-intent thread"},
    )


def extract_all(
    records: list[dict],
    extractor: dict,
    batch_size: int = 6,
) -> tuple[list[dict], int]:
    kept: list[dict] = []
    rejected = 0
    for start in range(0, len(records), batch_size):
        batch = records[start : start + batch_size]
        try:
            accepted, dropped = extract_batch(extractor, batch)
        except (
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            ValueError,
            RuntimeError,
        ) as exc:
            print(f"{extractor['name']} extract failed: {exc}", file=sys.stderr)
            raise
        kept.extend(accepted)
        rejected += dropped
    return kept, rejected


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subreddit", action="append", default=[], help="Subreddit name. Repeatable.")
    parser.add_argument("--query", default="", help="Reddit search query. Empty fetches hot posts.")
    parser.add_argument("--youtube-url", action="append", default=[], help="YouTube video URL. Repeatable.")
    parser.add_argument("--youtube-search", action="append", default=[], help="YouTube search query. Repeatable.")
    parser.add_argument("--post-limit", type=int, default=5)
    parser.add_argument("--comment-limit", type=int, default=40)
    parser.add_argument("--youtube-search-limit", type=int, default=3)
    parser.add_argument(
        "--provider",
        default=os.environ.get("THREAD_MINER_PROVIDER", "ollama").lower(),
        type=str.lower,
        choices=sorted(PROVIDERS),
        help="ollama (default), grok, deepseek, gemini, openai, or compatible.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model id. Omit to use the provider default.",
    )
    parser.add_argument(
        "--base-url",
        default="",
        help="Override the provider base URL. Required for --provider compatible.",
    )
    parser.add_argument(
        "--api-key-env",
        default="",
        help="Environment variable that holds the API key. The key itself is not a flag.",
    )
    parser.add_argument(
        "--ollama-url",
        default="",
        help="Ollama base URL when --provider ollama. Defaults to OLLAMA_HOST or localhost:11434.",
    )
    parser.add_argument("--out", default="data/extractions.jsonl")
    parser.add_argument("--raw-out", default="data/raw-comments.jsonl")
    parser.add_argument("--from-raw", default="", help="Extract this raw JSONL instead of fetching.")
    parser.add_argument("--skip-extract", action="store_true", help="Write raw comments and stop.")
    parser.add_argument("--self-test", action="store_true", help="Run offline checks and exit.")
    return parser


def collect(args: argparse.Namespace, polite: Polite) -> list[dict]:
    if args.from_raw:
        raw_path = Path(args.from_raw)
        if not raw_path.is_file():
            raise RuntimeError(f"raw file not found: {raw_path}")
        return dedupe(load_jsonl(raw_path))

    records: list[dict] = []
    for subreddit in args.subreddit:
        records.extend(
            collect_subreddit(subreddit, args.query, args.post_limit, args.comment_limit, polite)
        )

    youtube_requested = bool(args.youtube_url or args.youtube_search)
    if youtube_requested and shutil.which("yt-dlp") is None:
        message = "yt-dlp is not on PATH. Install it with: pip install yt-dlp"
        if not args.subreddit:
            raise RuntimeError(message)
        print(message, file=sys.stderr)
        return records

    youtube_urls = list(args.youtube_url)
    for query in args.youtube_search:
        try:
            youtube_urls.extend(youtube_search_urls(query, args.youtube_search_limit, polite))
        except (RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
            print(f"youtube search failed: {exc}", file=sys.stderr)
    for url in youtube_urls:
        try:
            records.extend(collect_youtube(url, args.comment_limit, polite))
        except (RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
            print(f"youtube comments failed for {url}: {exc}", file=sys.stderr)
    return dedupe(records)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    args = build_parser().parse_args(argv)
    if args.self_test:
        return run_self_test()

    wants_youtube = bool(args.youtube_url or args.youtube_search)
    if not args.from_raw and not args.subreddit and not wants_youtube:
        print("Pass --subreddit, --youtube-url, --youtube-search, or --from-raw.", file=sys.stderr)
        return 2

    polite = Polite()
    try:
        records = collect(args, polite)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    raw_path = Path(args.raw_out)
    if not args.from_raw:
        append_jsonl(raw_path, records)

    if args.skip_extract:
        print(f"raw: {len(records)}")
        print("kept: 0")
        print("rejected: 0")
        print(f"out: {raw_path}")
        return 0

    try:
        extractor = resolve_extractor(args)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        kept, rejected = extract_all(records, extractor)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, RuntimeError):
        print(f"raw: {len(records)}")
        print("kept: 0")
        print("rejected: 0")
        print(f"out: {raw_path}")
        print(f"provider: {extractor['name']}")
        print(f"model: {extractor['model']}")
        return 1

    out_path = Path(args.out)
    append_jsonl(out_path, kept)
    mirror(kept)
    print(f"raw: {len(records)}")
    print(f"kept: {len(kept)}")
    print(f"rejected: {rejected}")
    print(f"out: {out_path}")
    print(f"provider: {extractor['name']}")
    print(f"model: {extractor['model']}")
    return 0


def mirror(rows: list[dict]) -> None:
    base = os.environ.get("NOCODB_URL", "")
    token = os.environ.get("NOCODB_TOKEN", "")
    table = os.environ.get("NOCODB_TABLE", "")
    ntfy = os.environ.get("NTFY_URL", "")
    topic = os.environ.get("NTFY_TOPIC", "thread-miner")
    nocodb_failed = False
    for row in rows:
        if base and token and table and not nocodb_failed:
            try:
                mirror_nocodb(base, token, table, row)
            except (urllib.error.URLError, TimeoutError) as exc:
                print(f"nocodb mirror disabled after error: {exc}", file=sys.stderr)
                nocodb_failed = True
        if ntfy and row.get("buying_intent") == "high":
            try:
                notify(ntfy, topic, row)
            except (urllib.error.URLError, TimeoutError) as exc:
                print(f"ntfy failed: {exc}", file=sys.stderr)


def run_self_test() -> int:
    source = "The CRM  costs too much\nfor our team and the per-seat price keeps rising."
    quote = source_slice(source, "The CRM costs too much for our team and the per-seat price keeps rising.")
    assert quote == source

    paraphrase = source_slice(source, "The CRM is expensive for teams because seat pricing rises every year.")
    assert paraphrase is None

    short = source_slice(source, "too much")
    assert short == "too much"

    listing = {
        "data": {
            "children": [
                {
                    "kind": "t3",
                    "data": {
                        "id": "abc",
                        "title": "Looking for a CRM that does not charge per seat",
                        "selftext": "Our team of twelve is comparing tools because the renewal quote doubled.",
                        "permalink": "/r/smallbusiness/comments/abc/looking/",
                        "author": "owner",
                        "score": 12,
                    },
                },
                {
                    "kind": "t3",
                    "data": {
                        "title": "removed",
                        "selftext": "[removed]",
                        "permalink": "/r/smallbusiness/comments/gone/removed/",
                        "author": "owner",
                        "score": 1,
                    },
                },
            ]
        }
    }
    posts = posts_from_listing(listing)
    assert len(posts) == 2
    assert post_record(posts[0])["source_url"].endswith("/looking/")
    assert post_record(posts[1]) is None

    comments = {
        "data": {
            "children": [
                {
                    "kind": "t1",
                    "data": {
                        "author": "AutoModerator",
                        "body": "This is a long automated message that should never be stored as a customer quote.",
                        "permalink": "/r/smallbusiness/comments/abc/auto/",
                        "score": 1,
                        "replies": "",
                    },
                },
                {
                    "kind": "t1",
                    "data": {
                        "author": "buyer",
                        "body": "We switched off the per-seat plan after the invoice jumped and support still could not export our data.",
                        "permalink": "/r/smallbusiness/comments/abc/switched/",
                        "score": 4,
                        "replies": {
                            "data": {
                                "children": [
                                    {
                                        "kind": "t1",
                                        "data": {
                                            "author": "[deleted]",
                                            "body": "A deleted comment that is long enough to pass the length filter if the author check fails.",
                                            "permalink": "/r/smallbusiness/comments/abc/deleted/",
                                            "score": 0,
                                            "replies": "",
                                        },
                                    }
                                ]
                            }
                        },
                    },
                },
            ]
        }
    }
    found: list[dict] = []
    walk_comments(comments, 10, found)
    assert len(found) == 1
    assert found[0]["author"] == "buyer"

    batch = [
        {
            "source": "reddit",
            "source_url": "https://www.reddit.com/r/smallbusiness/comments/abc/switched/",
            "text": found[0]["text"],
            "author": "buyer",
            "score": 4,
            "collected_at": "2026-01-01T00:00:00+00:00",
        }
    ]
    accepted = accept_item(
        {
            "verbatim_quote": "We switched off the per-seat plan after the invoice jumped",
            "pain": "The renewal price jumped.",
            "theme": "per-seat pricing",
            "buying_intent": "High",
        },
        batch,
    )
    assert accepted is not None
    assert accepted["buying_intent"] == "high"
    assert accepted["verbatim_quote"] in batch[0]["text"]
    assert accepted["source_url"] == batch[0]["source_url"]

    rejected = accept_item(
        {
            "verbatim_quote": "Support refused to export data unless we paid extra.",
            "pain": "Export is gated.",
            "theme": "export",
            "buying_intent": "medium",
        },
        batch,
    )
    assert rejected is None

    video = {
        "webpage_url": "https://www.youtube.com/watch?v=xyz",
        "comments": [
            {"id": "c1", "author": "viewer", "like_count": 3, "text": "hi"},
            {
                "id": "c2",
                "author": "viewer",
                "like_count": 8,
                "text": "The onboarding video never shows how to import a spreadsheet, so we still type every row by hand.",
            },
        ],
    }
    video_rows = comments_from_video(video, 10)
    assert len(video_rows) == 1
    assert video_rows[0]["source_url"].endswith("#comment-c2")

    fenced = parse_model_json('```json\n{"items": []}\n```')
    assert fenced == {"items": []}

    unique = dedupe(batch + batch)
    assert len(unique) == 1
    ollama = resolve_extractor(argparse.Namespace(
        provider="ollama", model=None, base_url="", ollama_url="", api_key_env=""
    ), {})
    assert ollama["model"] == "qwen2.5:7b"
    assert ollama["key"] == ""

    grok = resolve_extractor(argparse.Namespace(
        provider="grok", model=None, base_url="", ollama_url="", api_key_env=""
    ), {"XAI_API_KEY": "test-key"})
    assert grok["model"] == "grok-4.7"
    assert grok["base"] == "https://api.x.ai/v1"
    assert grok["style"] == "grok"

    missing = False
    try:
        resolve_extractor(argparse.Namespace(
            provider="grok", model=None, base_url="", ollama_url="", api_key_env=""
        ), {})
    except RuntimeError as exc:
        missing = "XAI_API_KEY" in str(exc)
    assert missing

    deepseek = resolve_extractor(argparse.Namespace(
        provider="deepseek", model="deepseek-v4-pro", base_url="", ollama_url="", api_key_env=""
    ), {"DEEPSEEK_API_KEY": "k"})
    assert deepseek["model"] == "deepseek-v4-pro"
    assert deepseek["base"] == "https://api.deepseek.com"

    gemini = resolve_extractor(argparse.Namespace(
        provider="gemini", model=None, base_url="", ollama_url="", api_key_env=""
    ), {"GEMINI_API_KEY": "k"})
    assert gemini["model"] == "gemini-4-hydrogen"
    assert gemini["base"].endswith("/openai")

    needs_model = False
    try:
        resolve_extractor(argparse.Namespace(
            provider="openai", model=None, base_url="", ollama_url="", api_key_env=""
        ), {"OPENAI_API_KEY": "k"})
    except RuntimeError as exc:
        needs_model = "--model" in str(exc)
    assert needs_model

    local = resolve_extractor(argparse.Namespace(
        provider="compatible",
        model="local-model",
        base_url="http://127.0.0.1:1234/v1",
        ollama_url="",
        api_key_env="",
    ), {})
    assert local["key"] == ""
    assert chat_url(local["base"]).endswith("/chat/completions")

    assert "items" in message_text({"choices": [{"message": {"content": "{\"items\": []}"}}]})
    assert message_text({
        "output": [{"content": [{"type": "output_text", "text": "{\"items\": []}"}]}]
    }).startswith("{")

    print("self-test ok")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0)
