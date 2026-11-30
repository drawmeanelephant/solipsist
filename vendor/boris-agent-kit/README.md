# Boris Agent Kit — engine pin (metadata only)

This folder preserves the *pin* — the exact provenance and SHA-256
fingerprints of the engine build the app is developed and released
against. **The binaries are not committed here**; they are rebuilt from
the pinned commit or supplied by an agent kit (see "Reproducing" below).

## The pinned engine

| Field | Value |
|-------|-------|
| Commit | `f35954efd41c0b375afc9cb5ed6097df67521ced` |
| Line | `main` — the integration line since `afterparty` landed via boris PR #790 |
| Compiler id | `boris/2026.11.0` (`--build-info` vcsRevision `f35954e`) |
| Toolchain | Zig **0.17.0** in CI; **0.17.1** for the recorded debug fingerprints |
| Engine sha256 | See `SHA256SUMS` for the archive-build fingerprints |

## Release compatibility

The pin is the `v2026.11.0` release commit. Product versions now use
`YYYY.M.PATCH` and identify provenance. IR schemas `0.2.0`–`0.4.0`,
HTML report `html-build-report-0.2.0`, and watch schema 1 carry compatibility.

The app records the generation on both `stale` and `reload` preview events.
The stale payload is a counter, not diagnostic text. The next successful
build reloads the letter and clears its stale badge.

The editor host and compiled UI must come from this same commit. Preview
credentials are separate from editor API credentials. Loopback preview
requests must satisfy the server's Host and Origin checks.

Boris and the standalone Compose renderer use Oliver `af2233b`. Release CI
checks out that exact Oliver commit and embeds a universal renderer.
Cooklang and XHTML content refusals now exit 1 with located diagnostics.
The app uses default `boris init`; the release's six-starter trim does not
remove a starter offered by Solipsist.

## Reproducing the binaries

```bash
cd <boris-repo>   # checkout at f35954ef…
zig build -Dvcs-revision=f35954e                  # boris, boris-package, boris-source-rag, boris-job-runner
zig build --build-file editor/build.zig          # boris-editor (+ contract probe)
cd editor/ui && npm ci && npm run build          # editor-ui dist (or `make editor-ui` here)
```

A rebuilt binary's sha256 differs across build configs — behavior is
what's pinned and verified. Point the app at a rebuilt engine via
`SOLIPSIST_BORIS_BIN` or the `../boris/zig-out/bin/boris` fallback.

Full contract surface: [`docs/BORIS-CAPABILITIES.md`](../../docs/BORIS-CAPABILITIES.md)
and [`docs/ENGINE-CONTRACTS.md`](../../docs/ENGINE-CONTRACTS.md).

Run `python3 scripts/check-engine-pin.py` to check workflow pin consistency.
Archive builds need the explicit VCS token above. Debug fingerprints record
Zig 0.17.1; release CI builds its own optimized binaries with Zig 0.17.0.

Probe rebuilt binaries in disposable projects:

```bash
python3 scripts/smoke-engine-release.py \
  --boris /path/to/boris/zig-out/bin/boris \
  --editor /path/to/boris/editor/zig-out/bin/boris-editor \
  --ui-dir /path/to/boris/editor/ui/dist \
  --oliver /path/to/oliver/zig-out/bin/oliver
```

Release CI runs this probe before signing and packaging. It checks default
init, profile build/validate, analysis and plan output, Compose rendering,
watch failure/recovery, Host rejection, and editor API/preview credentials.
