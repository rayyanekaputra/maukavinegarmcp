#!/usr/bin/env bash
# builds a throwaway HOME for the vhs demos, so connect / disconnect never touch your real client configs.
# vinegar's data is symlinked in (read only). a few client folders are faked so the list has something in it.
# your own stats are copied in (finished sessions with tool calls only) for the sessions tab.
#   bash docs/demo-home.sh [connected]
set -euo pipefail
H=${TMPDIR:-/tmp}/maukavinegarmcp-demo
rm -rf "$H"
mkdir -p "$H/.local/share" "$H/.local/state/maukavinegarmcp" "$H/.codex" "$H/.gemini" "$H/.cursor" "$H/.config/zed"
ln -s "$HOME/.local/share/vinegar" "$H/.local/share/vinegar"
echo '{}' > "$H/.cursor/mcp.json"
printf '// zed settings\n{\n}\n' > "$H/.config/zed/settings.json"
src="$HOME/.local/state/maukavinegarmcp/stats.db"
if [ -f "$src" ]; then
  cp "$src" "$H/.local/state/maukavinegarmcp/stats.db"
  python3 - "$H/.local/state/maukavinegarmcp/stats.db" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("delete from sessions where ended is null or id not in (select session_id from calls where tool is not null)")
c.execute("delete from calls where session_id not in (select id from sessions)")
c.commit()
PY
fi
if [ "${1:-}" = connected ]; then
  echo y | HOME="$H" maukavinegarmcp connect claude-code --method write --scope user >/dev/null
fi
echo "$H"
