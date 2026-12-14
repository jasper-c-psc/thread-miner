#!/usr/bin/env bash
# SessionStart discovery trigger.
# Hosts that validate hook output (Claude Code, Codex) expect this envelope.
# The procedure lives in each skills/<name>/SKILL.md. This script only names them.
cat <<'EOF'
{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"thread-miner is installed. When the task involves Reddit, YouTube, or forum complaints, voice-of-customer, landing-page objections, pricing complaints, or UX copy grounded in users, read one skill before acting: mining-social-threads, clustering-pain-points, auditing-website-gaps, or implementing-ux-fixes. The skill file is the procedure."}}
EOF
