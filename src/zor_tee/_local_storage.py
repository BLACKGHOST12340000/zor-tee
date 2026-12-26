"""Private helpers for bounded local state in trusted directories.

Reject symbolic links (including ancestors), nonregular files and path swaps
at open. Cooperating writers use a separate exclusive lock. This is not a
sandbox against an adversary who can replace the containing directory.
"""
from contextlib import contextmanager
import errno
import os
from pathlib import Path
import stat
import time

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None
try:
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None


def checked_path(path):
    path = Path(path).absolute()
    for p in (path, *path.parents):
        try:
            mode = p.lstat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode):
            raise ValueError("symlink refused")
    return path


def regular_fd(path, flags, mode=0o600):
    path = checked_path(path)
    try:
        before = path.lstat()
    except FileNotFoundError:
        before = None
    if before is not None and not stat.S_ISREG(before.st_mode):
        raise ValueError("nonregular file refused")
    fd = os.open(path, flags | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), mode)
    try:
        after = os.fstat(fd)
        now = checked_path(path).lstat()
        if (not stat.S_ISREG(after.st_mode) or not stat.S_ISREG(now.st_mode)
                or (after.st_dev, after.st_ino) != (now.st_dev, now.st_ino)
                or (before is not None and (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino))):
            raise ValueError("file changed or unsafe")
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_regular(path, limit):
    with os.fdopen(regular_fd(path, os.O_RDONLY), "rb") as f:
        if os.fstat(f.fileno()).st_size > limit:
            raise ValueError("file too large")
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("file too large")
    return raw


@contextmanager
def exclusive_lock(path, timeout=5):
    if fcntl is None and msvcrt is None:
        raise OSError("file lock unavailable")
    fd = regular_fd(path, os.O_CREAT | os.O_RDWR)
    try:
        deadline = time.monotonic() + timeout
        while True:
            try:
                if fcntl is not None:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                else:  # pragma: no cover - Windows
                    if os.fstat(fd).st_size == 0:
                        os.write(fd, b"\0")
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK) or time.monotonic() >= deadline:
                    raise
                time.sleep(.01)
        yield
    finally:
        os.close(fd)


def sync_parent(path):
    """Persist a new directory entry where directory fsync is available.

    Failures after rename denote an uncertain commit. Do not roll back
    the visible file or acknowledge the transaction on such a failure.
    """
    if hasattr(os, "O_DIRECTORY"):
        parent = checked_path(Path(path).absolute().parent)
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def flush_file(stream):
    stream.flush()
    os.fsync(stream.fileno())


class CommitUncertainError(OSError):
    """Replacement is visible, but directory durability was not confirmed."""


class SnapshotWriter:
    """One write fence per in-memory store, used under its writer lock."""

    def __init__(self):
        self.uncertain = False

    def require_ready(self):
        if self.uncertain:
            raise CommitUncertainError("reopen and verify store before writing again")

    def replace(self, temporary, path):
        self.require_ready()
        checked_path(path)
        os.replace(temporary, path)
        self.uncertain = True
        try:
            sync_parent(path)
        except (OSError, ValueError) as exc:
            raise CommitUncertainError("replacement visible, directory sync unconfirmed") from exc
        self.uncertain = False
