"""healthcheck.py — usado pelo HEALTHCHECK do Docker: o heartbeat local tem menos de 3 min?"""

import os
import sys
import time
from pathlib import Path

state_dir = Path(os.environ.get("DOCFLOW_STATE_DIR", "./state"))
beat = state_dir / "heartbeat.txt"
sys.exit(0 if beat.exists() and time.time() - beat.stat().st_mtime < 180 else 1)
