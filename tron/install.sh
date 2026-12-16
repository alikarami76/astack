#!/usr/bin/env bash
# Link tron's agents and skills into ~/.claude, build its store and add the `tron` alias. Safe to run again.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
A="$HOME/.claude/agents"; S="$HOME/.claude/skills"; Z="$HOME/.zshrc"
mkdir -p "$A" "$S" "${TRON_HOME:-$HOME/.tron}/briefs"
link() {
  if [ -e "$2" ] && [ ! -L "$2" ]; then echo "REFUSING: $2 exists and is not a symlink"; return 1; fi
  ln -sfn "$1" "$2"; echo "linked $2"
}
for f in "$ROOT"/agents/*.md; do link "$f" "$A/$(basename "$f")" || true; done
for d in "$ROOT"/skills/*/; do link "${d%/}" "$S/$(basename "$d")" || true; done
python3 "$ROOT/kb/kb.py" init >/dev/null
python3 "$ROOT/kb/kb.py" ingest-all || echo "WARNING: the store is not filled yet; run: python3 \"$ROOT/kb/kb.py\" ingest-all"
grep -q '^alias tron=' "$Z" 2>/dev/null || { echo "alias tron='claude --agent tron'" >> "$Z"; echo "added alias tron"; }
echo "Next: fill in tron/config/roadmap.json and tron/kb/local_sources.json. Morning sweep: tron/scripts/schedule.sh install"
