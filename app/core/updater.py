import json
import urllib.request
import urllib.error

from ..config import GITHUB_REPO, RELEASE_API, APP_VERSION


def _vkey(v):
    parts = []
    for part in str(v).strip("vV").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def check_update():
    if not GITHUB_REPO:
        return {"status": "unconfigured"}
    try:
        req = urllib.request.Request(RELEASE_API.format(repo=GITHUB_REPO),
                                     headers={"User-Agent": "GlassForge"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        latest = str(data.get("tag_name", "")).lstrip("vV")
        return {"status": "ok", "latest": latest,
                "newer": _vkey(latest) > _vkey(APP_VERSION),
                "url": data.get("html_url", ""),
                "notes": data.get("body", "") or ""}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"status": "no_release"}
        return {"status": "error", "error": f"HTTP {e.code}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}
