#!/usr/bin/env bash
# The morning sweep. schedule.sh run | install | uninstall | status
# run:      headless tron-sweeper with TRON_UNATTENDED=1. The guard hook then refuses every outside write.
# install:  a LaunchAgent that runs it Saturday to Wednesday at 08:30 (macOS). It starts through python3: macOS
#           refuses shells access to ~/Documents in background jobs. If python3 is refused too, allow it in Privacy settings.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
THOME="${TRON_HOME:-$HOME/.tron}"
LABEL=com.astack.tron.morning
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
mkdir -p "$THOME/briefs" "$THOME/logs"

case "${1:-}" in
  run)
    day="$(date +%F)"; brief="$THOME/briefs/$day.md"; log="$THOME/logs/morning-$day.log"
    lock="$THOME/morning.lock"
    if ! mkdir "$lock" 2>/dev/null; then
      if [ -n "$(find "$lock" -maxdepth 0 -mmin +90)" ]; then rmdir "$lock"; mkdir "$lock"; else echo "already running"; exit 0; fi
    fi
    trap 'rmdir "$lock" 2>/dev/null' EXIT
    started="$(date +%s)"
    cd "$THOME" || exit 1
    sweep() {
      TRON_UNATTENDED=1 perl -e 'alarm shift; exec @ARGV' 2400 claude -p \
        "Run the sweep now. This is the unattended morning run. Write the brief to $brief." \
        --agent tron-sweeper --max-turns 80 --permission-mode dontAsk --allowedTools \
        "Read" "Grep" "Glob" "Skill" "ToolSearch" "Edit(~/.tron/**)" "Bash(python3:*)" \
        "mcp__mail-brain__sync_status" "mcp__mail-brain__whats_new" "mcp__mail-brain__open_issues" \
        "mcp__mail-brain__missing_requirements" "mcp__mail-brain__upcoming_deadlines" "mcp__mail-brain__upcoming_events" \
        "mcp__mail-brain__calendar_changes" "mcp__mail-brain__get_thread" "mcp__mail-brain__get_email" \
        "mcp__mail-brain__search_emails" "mcp__mail-brain__list_items" \
        "mcp__claude_ai_Google_Sheets__get_values" >"$log" 2>&1
    }
    sweep; rc=$?
    # agents sometimes fail to load while the machine is busy at login: one more try
    if grep -q "not found. Available agents" "$log"; then sleep 60; sweep; rc=$?; fi
    if [ -f "$brief" ] && [ "$(stat -f %m "$brief" 2>/dev/null || stat -c %Y "$brief")" -ge "$started" ]; then
      echo "$(date '+%F %T') ok $brief" > "$THOME/morning-status.txt"
      command -v osascript >/dev/null && osascript -e 'display notification "The morning brief is ready" with title "tron"' >/dev/null 2>&1
    else
      echo "$(date '+%F %T') FAILED (exit $rc), see $log" > "$THOME/morning-status.txt"
      command -v osascript >/dev/null && osascript -e 'display notification "The morning sweep failed" with title "tron"' >/dev/null 2>&1
      exit 1
    fi ;;
  install)
    py="$(command -v python3)"
    days=""; for d in 6 0 1 2 3; do
      days="$days<dict><key>Weekday</key><integer>$d</integer><key>Hour</key><integer>8</integer><key>Minute</key><integer>30</integer></dict>"
    done
    cat > "$PLIST" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$py</string><string>-c</string><string>import subprocess,sys; sys.exit(subprocess.call(sys.argv[1:]))</string><string>/bin/bash</string><string>$HERE/schedule.sh</string><string>run</string></array>
  <key>StandardErrorPath</key><string>$THOME/logs/schedule.err</string>
  <key>StartCalendarInterval</key><array>$days</array>
</dict></plist>
P
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
    launchctl bootstrap "gui/$(id -u)" "$PLIST" && echo "installed: Saturday to Wednesday, 08:30" ;;
  uninstall) launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null; rm -f "$PLIST"; echo "removed" ;;
  status) cat "$THOME/morning-status.txt" 2>/dev/null || echo "never run"; [ -f "$PLIST" ] && echo "scheduled" || echo "not scheduled" ;;
  *) sed -n 2,5p "$0"; exit 2 ;;
esac
