#!/usr/bin/env python3
"""Prune obsolete XBPS files only after both public mirrors agree."""
import hashlib
import json
import os
import re
import subprocess
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

PROJECT = "89736315"
API = f"https://gitlab.com/api/v4/projects/{PROJECT}/packages"
MIRROR = API + "/generic/xbps/current"
PRIMARY = "https://github.com/voidlinuxcn/void-packages/releases/download/repo-xbps"
PKG = re.compile(r"[A-Za-z0-9_+.-]+\.(x86_64|aarch64|noarch)\.xbps")
MUTABLE = {"x86_64-repodata", "aarch64-repodata", "manifest.json", "SHA256SUMS"}
KEY = "repo-public.pem"
KEY_SHA256 = "2a0800c9c7107ce4f3cbf6b0b21b9d8b8c45bcd741d5755273e4320d20729c75"

def public(url):
    with urlopen(url, timeout=90) as r:
        return r.read()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def api(url, method="GET"):
    request = Request(url, method=method, headers={"PRIVATE-TOKEN": os.environ["GITLAB_CLEANUP_TOKEN"]})
    with urlopen(request, timeout=90) as r:
        return json.load(r) if method == "GET" else None

def pages(url, **params):
    for page in range(1, 10000):
        items = api(url + "?" + urlencode(dict(params, per_page=100, page=page)))
        yield from items
        if len(items) < 100:
            return
    raise RuntimeError("Pagination limit")

def parts(filename):
    match = PKG.fullmatch(filename)
    if not match:
        raise ValueError(filename)
    arch = match.group(1)
    version = filename[:-(len(arch) + 6)]
    name = subprocess.check_output(["xbps-uhelper", "getpkgname", version], text=True).strip()
    if not name:
        raise ValueError(filename)
    return (name, arch), version

def main():
    if os.environ.get("GITHUB_REPOSITORY") != "voidlinuxcn/void-packages":
        raise ValueError("Unexpected repository")
    if not os.environ.get("GITLAB_CLEANUP_TOKEN"):
        print("GitLab cleanup token not configured; scheduled GitLab fallback remains active")
        return
    raw = public(PRIMARY + "/manifest.json")
    if public(MIRROR + "/manifest.json") != raw:
        raise ValueError("Mirrors disagree; no cleanup")
    manifest = json.loads(raw)
    expected = {name: meta["sha256"] for name, meta in manifest["files"].items()}
    for name in (KEY, "aarch64-repodata", "x86_64-repodata"):
        if name not in expected:
            raise ValueError(f"Missing {name}")
    if manifest["signing_key_sha256"] != KEY_SHA256 or expected[KEY] != KEY_SHA256:
        raise ValueError("Unexpected signing key")
    latest = {}
    for name in expected:
        if PKG.fullmatch(name):
            group, ver = parts(name)
            if group in latest or name + ".sig2" not in expected:
                raise ValueError("Invalid manifest package set")
            latest[group] = ver
    if not latest:
        raise ValueError("Empty repository")
    for name in (KEY, "aarch64-repodata", "x86_64-repodata"):
        for base in (PRIMARY, MIRROR):
            if digest(public(base + "/" + name)) != expected[name]:
                raise ValueError(f"Public file mismatch: {name}")
    expected["manifest.json"] = digest(raw)
    sums = public(PRIMARY + "/SHA256SUMS")
    if public(MIRROR + "/SHA256SUMS") != sums:
        raise ValueError("SHA256SUMS mirrors disagree")
    expected["SHA256SUMS"] = digest(sums)

    files = {}
    for pkg in pages(API, package_type="generic", package_name="xbps", package_version="current"):
        if pkg["name"] != "xbps" or pkg["version"] != "current" or pkg["package_type"] != "generic":
            continue
        for file in pages(f"{API}/{pkg['id']}/package_files"):
            files.setdefault(file["file_name"], []).append((pkg["id"], file))
    for name, checksum in expected.items():
        records = files.get(name, [])
        if not records or max(records, key=lambda x: x[1]["id"])[1]["file_sha256"] != checksum:
            raise ValueError(f"Missing or inconsistent package file: {name}")
    todo = []
    for name, records in files.items():
        newest = max(records, key=lambda x: x[1]["id"])[1]["id"]
        if name in expected:
            # Keep the current file; remove old duplicates only.
            if name == KEY:
                continue
            todo.extend((pid, f) for pid, f in records if f["id"] != newest)
            continue
        pkgname = name[:-5] if name.endswith(".sig2") else name
        if not PKG.fullmatch(pkgname):
            continue
        group, ver = parts(pkgname)
        if group not in latest:
            continue  # Never delete an unrelated/removed package automatically.
        code = subprocess.run(["xbps-uhelper", "cmpver", ver, latest[group]]).returncode
        if code not in (0, 1, 255):
            raise ValueError("Version comparison failed")
        if code == 255:
            todo.extend((pid, f) for pid, f in records)
    for pid, f in todo:
        if public(PRIMARY + "/manifest.json") != raw or public(MIRROR + "/manifest.json") != raw:
            raise ValueError("Publication changed during cleanup; stopping")
        api(f"{API}/{pid}/package_files/{f['id']}", "DELETE")
        print(f"Pruned {f['file_name']} (file {f['id']})", flush=True)
    print(f"Verified {len(latest)} latest packages; pruned {len(todo)} files", flush=True)

if __name__ == "__main__":
    main()
