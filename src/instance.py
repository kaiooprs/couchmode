import os
import fcntl
from pathlib import Path
from contextlib import contextmanager


@contextmanager
def single_instance():
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")

    if not runtime_dir:
        raise RuntimeError("XDG_RUNTIME_DIR is not available.")

    lock_path = Path(runtime_dir) / "couchmode.lock"

    with lock_path.open("a") as lock_file:
        try:
            fcntl.flock(
                lock_file,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            raise RuntimeError("CouchMode is already running.")

        yield