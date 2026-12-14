# Install thread-miner for OpenCode

OpenCode reads project skills from `.opencode/skills/<name>/SKILL.md` and global skills from `~/.config/opencode/skills/<name>/SKILL.md`. It also reads skills already installed for Claude Code or Codex under `.claude/skills`, `.agents/skills`, `~/.claude/skills`, and `~/.agents/skills`.

Copy the four folders from this repository's `skills/` directory:

- `mining-social-threads`
- `clustering-pain-points`
- `auditing-website-gaps`
- `implementing-ux-fixes`

PowerShell, for every project:

```powershell
$dest = Join-Path $env:USERPROFILE ".config\opencode\skills"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Recurse -Force skills\* $dest
```

bash:

```bash
mkdir -p ~/.config/opencode/skills
cp -R skills/. ~/.config/opencode/skills/
```

Start a new OpenCode session so the skills are discovered.

The collector is `skills/mining-social-threads/scripts/collect.py`. It uses the Python standard library. YouTube comments also need `yt-dlp` on `PATH` (`pip install yt-dlp`).

Ollama is the default extractor. To use another model, set the key in the environment and pass `--provider`:

| Provider | Key | Example |
| --- | --- | --- |
| `grok` | `XAI_API_KEY` | `--provider grok` |
| `deepseek` | `DEEPSEEK_API_KEY` | `--provider deepseek` |
| `gemini` | `GEMINI_API_KEY` | `--provider gemini` |
| `openai` | `OPENAI_API_KEY` | `--provider openai --model <id>` |
| `compatible` | `THREAD_MINER_API_KEY` when required | `--provider compatible --base-url <url> --model <id>` |

From this repository, start the local stack when you want Ollama extraction, NocoDB, or ntfy:

```bash
docker compose up -d
docker compose exec ollama ollama pull qwen2.5:7b
```

Confirm the install in a fresh session in the website repository:

> Mine r/smallbusiness for complaints about CRM pricing and audit my landing page against what you find.

OpenCode should read `mining-social-threads` or `clustering-pain-points` and produce evidence before it edits the site.
