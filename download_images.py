#!/usr/bin/env python3
"""Download official artwork for every Pokemon + form into images/.
Skips files already present, so it is safe to re-run."""
import json
import os
import sys
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(ROOT, "images")
os.makedirs(IMG_DIR, exist_ok=True)
WORKERS = 12


def targets():
    """Yield (filename, url) for base forms and alternate forms."""
    data = json.load(open(os.path.join(ROOT, "pokemon.json")))
    for m in data["pokemon"]:
        if m.get("image_url"):
            yield f"{m['id']:04d}-{m['name']}.png", m["image_url"]
        for f in m.get("forms", []):
            if f.get("image_url"):
                yield f"{m['id']:04d}-{f['form_name']}.png", f["image_url"]


def grab(fname, url):
    path = os.path.join(IMG_DIR, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return "skip"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "handbook-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            with open(path, "wb") as f:
                f.write(data)
            return "ok"
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            continue
    return "fail"


def main():
    items = list(targets())
    print(f"Downloading {len(items)} images -> {IMG_DIR}", file=sys.stderr)
    ok = skip = fail = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(grab, f, u): f for f, u in items}
        for i, fut in enumerate(as_completed(futs), 1):
            r = fut.result()
            ok += r == "ok"; skip += r == "skip"; fail += r == "fail"
            if r == "fail":
                print(f"  FAIL {futs[fut]}", file=sys.stderr)
            if i % 200 == 0:
                print(f"  {i}/{len(items)}", file=sys.stderr)
    print(f"Done: {ok} downloaded, {skip} cached, {fail} failed", file=sys.stderr)


if __name__ == "__main__":
    main()
