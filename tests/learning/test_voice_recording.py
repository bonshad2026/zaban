import shutil
import subprocess
from pathlib import Path

import pytest


def test_voice_recording_in_browser_simulation():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the browser simulation")
    script = Path(__file__).with_name("voice_recording.cjs")
    subprocess.run([node, str(script)], check=True, cwd=Path(__file__).resolve().parents[2])
