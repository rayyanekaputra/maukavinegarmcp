"""import first in every test: points config and stats at a temp folder, never your real ones."""

import atexit
import os
import shutil
import tempfile

TMP = tempfile.mkdtemp(prefix="maukavinegarmcp-test-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "config")
os.environ["XDG_STATE_HOME"] = os.path.join(TMP, "state")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
