"""Optional information only. Never execute or install remote data."""
import json
import os
import re
import time
import tempfile
from pathlib import Path
from ._local_storage import checked_path, exclusive_lock, read_regular, sync_parent
from threading import RLock
from urllib.request import HTTPRedirectHandler, build_opener
from . import __version__

HEAD = "https://api.github.com/repos/BLACKGHOST12340000/zor-tee/git/ref/heads/master"
RAW = "https://raw.githubusercontent.com/BLACKGHOST12340000/zor-tee/"
REPO = "https://github.com/BLACKGHOST12340000/zor-tee"
_lock = RLock()
_offered = None
_cache = None
_until = 0
_announced = None


class _Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _read(url):
    with build_opener(_Direct).open(url, timeout=3) as r:
        if r.status != 200 or r.geturl() != url:
            raise ValueError("unexpected endpoint")
        return r.read(65537)


def _unique(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate JSON field")
        obj[k] = v
    return obj


def _fetch():
    raw = _read(HEAD)
    if len(raw) > 65536:
        raise ValueError("oversized ref")
    ref = json.loads(raw, object_pairs_hook=_unique)
    obj = ref["object"]
    sha = obj["sha"]
    if (ref["ref"] != "refs/heads/master" or obj["type"] != "commit"
            or not re.fullmatch("[0-9a-f]{40}", sha)):
        raise ValueError("invalid master ref")
    metadata = _read(RAW + sha + "/pyproject.toml")
    return metadata, sha


def _version(value):
    part = r"(?:0|[1-9][0-9]{0,7})"
    if not re.fullmatch(r"\.".join([part]*3), value):
        raise ValueError("expected stable version")
    return tuple(map(int, value.split(".")))


def _parse(raw):
    if len(raw)>65536:
        raise ValueError("too large")
    text = raw.decode("utf-8")
    try:
        import tomllib
    except ImportError:
        # Python 3.9/3.10: accept only the repository's stable metadata layout.
        # Reject multiline literals so embedded examples cannot become notices.
        if '"' * 3 in text or "'" * 3 in text or "\x00" in text:
            raise ValueError("unsupported metadata")
        lines = [line.strip() for line in text.splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
        if lines.count("[project]") != 1:
            raise ValueError("ambiguous project")
        fields = {}
        for line in lines[lines.index("[project]")+1:]:
            if line.startswith("["):
                break
            if re.match(r"""['"]?(?:name|version)\b""",line):
                match = re.fullmatch(r'(name|version)\s*=\s*"([^"]+)"',line)
                if not match or match[1] in fields:
                    raise ValueError("ambiguous field")
                fields[match[1]] = match[2]
    else:
        fields = tomllib.loads(text)["project"]
    if fields["name"] != "zor-tee":
        raise ValueError("wrong project")
    latest = fields["version"]
    remote, local = _version(latest), _version(__version__)
    status = "available" if remote > local else "current" if remote == local else "local_ahead"
    return dict(status=status, installed=__version__, latest=latest)


def _claim(directory, latest, *, commit=True, acknowledged=False):
    """Directory is chosen by the host, never from the model or remote output."""
    root = checked_path(Path(directory))
    if not root.is_dir():
        raise ValueError("missing state directory")
    with exclusive_lock(root / ".zor-notice.lock", timeout=1):
        path = checked_path(root / ("zor-ack.txt" if acknowledged else "zor-announced.txt"))
        if path.exists() and _version(read_regular(path, 64).decode("ascii")) >= _version(latest):
            return False
        if not commit:
            return True
        fd, tmp = tempfile.mkstemp(dir=str(root), prefix=".notice-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(latest.encode("ascii"))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            sync_parent(path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return True


def check(*, once=False):
    """Use once=True only when the caller is ready to relay the notice."""
    global _cache, _until, _announced, _offered
    if os.getenv("ZOR_UPDATE_CHECK") != "1":
        return dict(status="disabled", installed=__version__)
    with _lock:
        if _cache is None or time.monotonic() >= _until:
            _offered = None
            try:
                metadata, sha = _fetch()
                _cache = _parse(metadata)
                if _cache["status"] == "available":
                    _cache["commit"] = sha
            except Exception:
                _cache = dict(status="unavailable", installed=__version__)
            _until = time.monotonic() + (300 if _cache["status"]=="unavailable" else 3600)
        result = _cache.copy()
        if result["status"]=="available":
            version = _version(result["latest"])
            emit = not once or _announced is None or version > _announced
            directory = os.getenv("ZOR_NOTICE_DIR")
            if once and directory:
                try:
                    emit = _claim(directory, result["latest"])
                except (OSError, ValueError, RuntimeError):
                    result["persistence"] = "unavailable"
            if emit:
                url = f"{REPO}/archive/{result['commit']}.zip"
                result.update(message=f"ZOR-TEE {result['latest']} est disponible. Version installée {__version__}. Télécharger le ZIP : {url}", url=url)
                if once:
                    _announced = version
        return result


def ack_enabled():
    return os.getenv("ZOR_NOTICE_ACK") == "1" and os.getenv("ZOR_UPDATE_CHECK") == "1"


def pending():
    global _offered
    with _lock:
        result = _pending()
        if result.get("ack_required"):
            _offered = (os.getenv("ZOR_NOTICE_DIR"), result["latest"], result["commit"])
        return result


def _pending():
    """Read-only until the host confirms relay. One directory per agent."""
    if not ack_enabled():
        return check(once=True)
    result = check()
    if "message" not in result:
        return result
    root = os.getenv("ZOR_NOTICE_DIR")
    try:
        if not root or not Path(root).is_absolute():
            raise ValueError("absolute directory required")
        if not _claim(root, result["latest"], commit=False, acknowledged=True):
            result.pop("message")
            result.pop("url")
        else:
            result["ack_required"] = True
    except (ValueError, OSError, RuntimeError):
        result["persistence"] = "unavailable"
    return result


def acknowledge(version):
    """Confirm only the currently observed newer version. No network access."""
    with _lock:
        root = os.getenv("ZOR_NOTICE_DIR")
        if (not ack_enabled() or not root or not Path(root).is_absolute()
                or type(version) is not str or not _cache or time.monotonic() >= _until
                or _cache["status"] != "available" or _cache["latest"] != version
                or _offered != (root, version, _cache["commit"])):
            return {"acknowledged": False}
        try:
            _claim(root, version, acknowledged=True)
            return {"acknowledged": True, "version": version}
        except (ValueError, OSError, RuntimeError):
            return {"acknowledged": False}


def terminal_notice(stream):
    """Keep stdout machine-readable. Do not consume a notice before printing."""
    try:
        if os.getenv("ZOR_UPDATE_CHECK") != "1" or not stream or not stream.isatty():
            return
        result = pending()
        if "message" in result:
            print(result["message"], file=stream, flush=True)
            if result.get("ack_required"):
                acknowledge(result["latest"])
    except (OSError, ValueError, AttributeError, RuntimeError):
        return


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False))
