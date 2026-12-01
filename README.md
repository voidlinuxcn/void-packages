# Void Linux CN packages

Unofficial community packaging overlay for Void Linux. Not affiliated with the Void Linux project.

## Binary repository

Native glibc builds for x86_64 and aarch64. Choose one mirror in `/etc/xbps.d/20-voidlinuxcn.conf`:

```ini
repository=https://gitlab.com/api/v4/projects/89736315/packages/generic/xbps/current
```

or:

```ini
repository=https://github.com/voidlinuxcn/void-packages/releases/download/repo-xbps
```

Verify the repository key before accepting it. XBPS fingerprint: `62:5a:f4:ab:ac:6b:22:e1:6f:fa:30:1a:8e:d5:04:e0`. The SHA-256 of the PEM public key (`repo-public.pem`) is `2a0800c9c7107ce4f3cbf6b0b21b9d8b8c45bcd741d5755273e4320d20729c75` (not the XBPS key fingerprint displayed by the client).

## Build and publish

Recipes live under `srcpkgs/` and use official Void xbps-src. Build workflow creates native artifacts; Publish workflow automatically publishes successful main builds or accepts an existing successful run ID. Published package filenames are immutable: bump revision to replace a build. Each package name and architecture retains only the newest version according to XBPS version comparison. GitHub Release is the primary copy; GitLab is a public generic registry mirror. Package files/signatures precede index updates. GitHub obsolete package assets and signatures are pruned after both indexes pass remote validation. GitLab cleanup runs in the same serialized GitHub publication job when GITLAB_CLEANUP_TOKEN is configured. Use a fine-grained GitLab personal access token scoped to project 89736315, Package Read and Delete only. Until that token is configured, the separate daily GitLab cleanup schedule is a fallback. Both methods verify public manifest and index checksums before deleting obsolete files.

Required repository secrets: XBPS_PRIVATE_KEY and GITLAB_DEPLOY_TOKEN. The latter is restricted to the GitLab package registry. No GitLab CI required.

Initial packages: Dux and DMS. See upstream/README.md for provenance.
