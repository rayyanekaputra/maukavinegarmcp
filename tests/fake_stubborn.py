"""a bridge that won't stop: ignores stdin eof and sigterm, and starts a
grandchild that does the same (like bwrap -> wine -> StudioMCP.exe)."""

import signal
import subprocess
import sys
import time

signal.signal(signal.SIGTERM, signal.SIG_IGN)
if "--child" not in sys.argv:
    subprocess.Popen([sys.executable, __file__, "--child", *sys.argv[1:]], stdin=subprocess.DEVNULL)
sys.stdin.close()
while True:
    time.sleep(1)
