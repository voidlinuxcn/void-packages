#!/usr/bin/env python3
"""Publish successful XBPS builds to fixed GitHub and GitLab channels."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

ARCHES = ("x86_64", "aarch64")
TAG = "repo-xbps"
PROJECT = "89736315"
GITLAB = f"https://gitlab.com/api/v4/projects/{PROJECT}/packages/generic/xbps/current"
PKG = re.compile(r"[A-Za-z0-9_+.-]+\.(x86_64|aarch64|noarch)\.xbps")
KEY_SHA256 = "2a0800c9c7107ce4f3cbf6b0b21b9d8b8c45bcd741d5755273e4320d20729c75"

def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)

def gh_json(path, paginate=False):
    args = ["gh", "api"]
    if paginate:
        args += ["--paginate", "--slurp"]
    result = json.loads(subprocess.check_output([*args, path]))
    return [item for page in result for item in page] if paginate else result

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def public_sha(url):
    for attempt in range(4):
        try:
            with urlopen(url, timeout=90) as stream:
                return hashlib.file_digest(stream, "sha256").hexdigest()
        except HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (408, 429, 500, 502, 503, 504) or attempt == 3:
                raise
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)

def gitlab_put(path, mutable=False):
    url = GITLAB + "/" + quote(path.name, safe="")
    expected = sha(path)
    before = public_sha(url)
    if before == expected:
        print(f"GitLab unchanged: {path.name}", flush=True)
        return
    if before is not None and not mutable:
        raise ValueError(f"GitLab immutable asset conflict: {path.name}")
    token = os.environ["GITLAB_DEPLOY_TOKEN"].strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", token):
        raise ValueError("Invalid deploy token format")
    # Never print credentials or pass them as command-line arguments.
    config = f'header = "DEPLOY-TOKEN: {token}"\n'
    for attempt in range(4):
        result = subprocess.run(
            ["curl", "--config", "-", "--fail", "--silent", "--show-error",
             "--connect-timeout", "15", "--max-time", "300", "--output", "/dev/null",
             "--write-out", "%{http_code}", "--upload-file", str(path), url],
            input=config, text=True, stdout=subprocess.PIPE)
        # A failed response may still have committed the upload.
        for delay in (1, 2, 4):
            if public_sha(url) == expected:
                print(f"GitLab verified: {path.name}", flush=True)
                return
            time.sleep(delay)
        if result.stdout not in ("000", "408", "429", "500", "502", "503", "504", "201"):
            raise RuntimeError(f"GitLab upload failed: {path.name}, HTTP {result.stdout}")
    raise RuntimeError(f"GitLab public checksum mismatch: {path.name}")

def release_assets(repo, release_id):
    return {a["name"]: a for a in gh_json(
        f"repos/{repo}/releases/{release_id}/assets?per_page=100", True)
        if a["state"] == "uploaded"}

def gh_put(repo, release_id, path, assets, mutable=False):
    existing = assets.get(path.name)
    expected = "sha256:" + sha(path)
    if existing and existing.get("digest") == expected:
        print(f"GitHub unchanged: {path.name}", flush=True)
        return
    if existing and not mutable:
        raise ValueError(f"GitHub immutable asset conflict: {path.name}")
    args = ["gh", "release", "upload", TAG, str(path), "--repo", repo]
    if existing:
        args.append("--clobber")
    run(*args)
    actual = release_assets(repo, release_id).get(path.name)
    if not actual or actual.get("digest") != expected:
        raise ValueError(f"GitHub asset checksum mismatch: {path.name}")
    assets[path.name] = actual

def package_parts(name):
    match = PKG.fullmatch(name)
    if not match:
        raise ValueError(f"Invalid package filename: {name}")
    arch = match.group(1)
    pkgver = name[:-(len(arch) + 6)]
    pkgname = subprocess.check_output(
        ["xbps-uhelper", "getpkgname", pkgver], text=True).strip()
    if not pkgname:
        raise ValueError(f"Invalid pkgver: {pkgver}")
    return (pkgname, arch), pkgver


def newest_packages(paths):
    latest = {}
    for p in sorted(paths):
        group, version = package_parts(p.name)
        if group not in latest:
            latest[group] = (p, version)
            continue
        old, oldver = latest[group]
        code = subprocess.run(["xbps-uhelper", "cmpver", version, oldver]).returncode
        if code == 1:
            latest[group] = (p, version)
        elif code == 0 and old.name != p.name:
            raise ValueError(f"Ambiguous equal versions: {p.name} and {old.name}")
        elif code not in (0, 255):
            raise ValueError(f"xbps-uhelper cmpver failed: {code}")
    return sorted(p for p, _ in latest.values())


def verify_xbps(url):
    for arch in ARCHES:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "etc/xbps.d"
            config.mkdir(parents=True)
            env = dict(os.environ, XBPS_ARCH=arch)
            # The key prompt is independent of -y. Only accept after the caller
            # has matched the remote index bytes to our locally signed index.
            result = subprocess.run(
                ["xbps-install", "-S", "-y", "-r", tmp, "-C", str(config),
                 "--repository=" + url], env=env, input="y\n", text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            print(result.stdout, end="", flush=True)
            result.check_returncode()
            if "62:5a:f4:ab:ac:6b:22:e1:6f:fa:30:1a:8e:d5:04:e0" not in result.stdout.lower():
                raise ValueError("Unexpected XBPS signing fingerprint")
            run("xbps-query", "-r", tmp, "-C", str(config),
                "--repository=" + url, "-Rs", ".", env=env)


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    source_id = os.environ["SOURCE_RUN_ID"]
    if not source_id.isdecimal():
        raise ValueError("Invalid source run ID")
    source = gh_json(f"repos/{repo}/actions/runs/{source_id}")
    workflow = gh_json(f"repos/{repo}/actions/workflows/build.yml")
    if (source["conclusion"] != "success" or source["head_branch"] != "main"
        or source["workflow_id"] != workflow["id"]
        or source["head_repository"]["full_name"] != repo
        or source["event"] not in ("push", "workflow_dispatch")):
        raise ValueError("Only successful trusted main-branch build runs may be published")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        incoming, dest = root / "incoming", root / "repo"
        incoming.mkdir()
        dest.mkdir()
        run("gh", "run", "download", source_id, "--repo", repo,
            "--pattern", "xbps-*", "--dir", str(incoming))
        releases = gh_json(f"repos/{repo}/releases?per_page=100", True)
        release = next((r for r in releases if r["tag_name"] == TAG), None)
        assets = {}
        if release:
            if release["draft"]:
                raise ValueError("Unexpected draft release")
            assets = release_assets(repo, release["id"])
            old = [n for n in assets if PKG.fullmatch(n)
                   or (n.endswith(".sig2") and PKG.fullmatch(n[:-5]))
                   or n == "repo-public.pem"]
            if any(PKG.fullmatch(n) for n in old) and "repo-public.pem" not in old:
                raise ValueError("Existing channel has no public key")
            if old:
                args = ["gh", "release", "download", TAG, "--repo", repo, "--dir", str(dest)]
                for pattern in ("*.xbps", "*.sig2", "repo-public.pem"):
                    if any(n.endswith(pattern[1:]) if pattern.startswith("*") else n == pattern for n in old):
                        args += ["--pattern", pattern]
                run(*args)
                for name in old:
                    if "sha256:" + sha(dest / name) != assets[name].get("digest"):
                        raise ValueError(f"Existing asset checksum mismatch: {name}")

        for arch in ARCHES:
            artifact_dirs = [
                d for d in sorted(incoming.glob(f"xbps-{arch}*"))
                if d.is_dir() and (d.name == f"xbps-{arch}" or d.name.startswith(f"xbps-{arch}-"))
            ]
            files = sorted(p for d in artifact_dirs for p in d.rglob("*.xbps"))
            if not files:
                raise ValueError(f"Missing artifact for {arch}")
            for p in files:
                match = PKG.fullmatch(p.name)
                if not match or match.group(1) not in (arch, "noarch"):
                    raise ValueError(f"Unexpected package architecture/name: {p.name}")
                target = dest / p.name
                if target.exists():
                    if sha(target) != sha(p):
                        print(f"Preserving existing bytes for {p.name}; bump revision to replace", flush=True)
                else:
                    p.rename(target)

        key = root / "key.pem"
        fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(os.environ["XBPS_PRIVATE_KEY"].strip() + "\n")
        pub = root / "pub.pem"
        run("openssl", "pkey", "-in", str(key), "-pubout", "-out", str(pub))
        if sha(pub) != KEY_SHA256:
            raise ValueError("Signing key does not match pinned repository key")
        oldpub = dest / "repo-public.pem"
        if oldpub.exists() and oldpub.read_bytes() != pub.read_bytes():
            raise ValueError("Signing key differs from existing release")
        oldpub.write_bytes(pub.read_bytes())
        packages = newest_packages(dest.glob("*.xbps"))
        for arch in ARCHES:
            selected = [str(p) for p in packages if p.name.endswith((f".{arch}.xbps", ".noarch.xbps"))]
            env = dict(os.environ, XBPS_ARCH=arch)
            run("xbps-rindex", "-a", *selected, env=env)
            run("xbps-rindex", "--privkey", str(key), "--sign", "--signedby",
                "Void Linux CN", str(dest), env=env)
            run("xbps-rindex", "--privkey", str(key), "--sign-pkg", *selected, env=env)
            if not (dest / f"{arch}-repodata").is_file():
                raise ValueError(f"No index for {arch}")
        key.unlink()
        payload = [oldpub]
        for p in packages:
            sig = p.with_name(p.name + ".sig2")
            if not sig.is_file():
                raise ValueError(f"Missing signature for {p.name}")
            payload.extend([p, sig])
        indexes = [dest / f"{a}-repodata" for a in ARCHES]
        manifest = dest / "manifest.json"
        manifest.write_text(json.dumps({"source_run": int(source_id),
            "source_commit": source["head_sha"], "signing_key_sha256": KEY_SHA256,
            "files": {p.name: {"sha256": sha(p), "size": p.stat().st_size}
                      for p in payload + indexes}}, indent=2, sort_keys=True) + "\n")
        sums = dest / "SHA256SUMS"
        sums.write_text("".join(f"{sha(p)}  {p.name}\n" for p in payload + indexes + [manifest]))
        if not release:
            run("gh", "release", "create", TAG, "--repo", repo, "--target", "main",
                "--title", "Void Linux CN XBPS repository", "--latest=false",
                "--notes", "Rolling signed XBPS repository for x86_64 and aarch64. Verify the public key before trusting it.")
            release = gh_json(f"repos/{repo}/releases/tags/{TAG}")
            assets = release_assets(repo, release["id"])
        # Ensure both mirrors have all packages before making new indexes visible.
        for p in payload:
            gh_put(repo, release["id"], p, assets)
        for p in payload:
            gitlab_put(p)
        for p in indexes + [manifest, sums]:
            gh_put(repo, release["id"], p, assets, mutable=True)
        for p in indexes + [manifest, sums]:
            gitlab_put(p, mutable=True)
        github = f"https://github.com/{repo}/releases/download/{TAG}"
        for p in indexes + [manifest, sums, oldpub]:
            if public_sha(github + "/" + quote(p.name)) != sha(p):
                raise ValueError(f"GitHub public checksum mismatch: {p.name}")
            if public_sha(GITLAB + "/" + quote(p.name)) != sha(p):
                raise ValueError(f"GitLab public checksum mismatch: {p.name}")
        # Prune only after both mirrors expose the same validated indexes.
        verify_xbps(github)
        verify_xbps(GITLAB)
        keep = {p.name for p in payload + indexes + [manifest, sums]}
        for name, asset in sorted(assets.items()):
            if name in keep:
                continue
            if PKG.fullmatch(name) or (name.endswith(".sig2") and PKG.fullmatch(name[:-5])):
                run("gh", "api", "--method", "DELETE",
                    f"repos/{repo}/releases/assets/{asset['id']}")
                print(f"Pruned GitHub obsolete asset: {name}", flush=True)
        print(f"Published {len(packages)} packages from run {source_id}", flush=True)

if __name__ == "__main__":
    main()
