from pathlib import Path
from time import monotonic, sleep
import errno
import os


def main(label: str):
    peer = {"slow": "fast", "fast": "slow"}[label]
    Path(f"/tmp/peer-{label}").touch()
    deadline = monotonic() + 3
    while not Path(f"/tmp/peer-{peer}").exists():
        if monotonic() > deadline:
            raise RuntimeError("Peer did not run concurrently")
        sleep(0.01)
    if label == "slow":
        sleep(0.2)
    try:
        Path("/project/isolation-check").touch()
    except OSError as error:
        if error.errno not in (errno.EACCES, errno.EROFS):
            raise
        read_only = True
    else:
        read_only = False
    return {
        "label": label,
        "read_only": read_only,
        "network_routes": len(Path("/proc/net/route").read_text().splitlines()) - 1,
        "ambient_token": "WM_TOKEN" in os.environ,
    }
