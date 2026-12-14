# demo 1, 15s max: overview (health, clients, sessions)
#   bash docs/demo-home.sh && vhs docs/demo.tape
Output docs/demo.gif
Source docs/demo-settings.tape

Hide
Type "export HOME=${TMPDIR:-/tmp}/maukavinegarmcp-demo TEXTUAL_THEME=textual-ansi; clear; maukavinegarmcp"
Enter
Sleep 4s
Show

Sleep 3s
Down@400ms 4
Sleep 1s
Up@250ms 4
Sleep 500ms
Tab
Sleep 4s
Tab
Sleep 1.5s

Hide
Type "q"
