---
name: clustering-pain-points
description: >
  Use when raw thread-miner extractions exist and the user wants pain points
  clustered, deduplicated, ranked, or turned into voice-of-customer themes
  with quotes. Also use when an audit is requested and PAIN_CLUSTERS.md
  is missing.
---

# Clustering pain points

Turn kept extraction lines into ranked complaint clusters. Copy `verbatim_quote` into the report. The quotation marks in the report are reserved for that field.

This skill is done when `PAIN_CLUSTERS.md` is written and every quoted line matches a JSONL record. Do not open the website repository and do not propose UI copy here.

## Steps

1. **Load the JSONL.** Use the path the user named, otherwise `data/extractions.jsonl`.
   Done when you know how many lines parsed.

2. **Clean.** Drop a line that lacks `verbatim_quote` or `source_url`. Dedupe on the quote with case folded and whitespace collapsed. Keep the first URL. Count the drops.
   Done when every remaining line has a quote and a URL.

3. **Group by one frustration.** Use `theme` as a hint. Split a theme when the quotes describe different problems. Merge themes when the quotes describe the same problem.
   A ranked cluster needs quotes from at least two different `source_url` values. Anything from a single URL goes under `Single-source` and is not ranked.
   Done when every remaining line is in one ranked cluster or in `Single-source`.

4. **Rank.** Score each quote: `high` = 3, `medium` = 2, `low` = 1, `none` = 0. A cluster's rank score is the sum. Order clusters by that sum, then by quote count.
   Done when you can recompute each score from the quotes in that cluster.

5. **Write `PAIN_CLUSTERS.md`** in the working directory, using this shape. The text inside the quotation marks is the JSONL `verbatim_quote` with no edits.

```markdown
# Pain clusters

Source: <path>
Lines read: N
Duplicates removed: N

## 1. <theme>
- Rank score: N
- Quotes: N
- Intent mix: high N, medium N, low N, none N

### Evidence
- "<verbatim_quote>" — <source_url>

## Single-source
- "<verbatim_quote>" — <source_url>
```

   Done when each Evidence bullet matches one kept JSONL line, character for character inside the quotes.

6. **Hand off.** Tell the user the file path and the top three themes. When they want the site checked, open `auditing-website-gaps`.

## Under pressure

| Pressure | Do this |
| --- | --- |
| The cluster looks thin | Leave it thin, or move the line to Single-source |
| The quote has typos or slang | Copy the JSONL field anyway |
| You can say what they meant | Put that in a `Reading:` line outside quotation marks |
| Two themes share a word | Keep them split when the frustrations differ |

## Common mistakes

- Paraphrasing inside quotation marks.
- Ranking a cluster that has only one `source_url`.
- Inventing a quote so a theme the user hoped for has evidence. That theme goes unlisted, or under a `Reading:` with no quotes.
