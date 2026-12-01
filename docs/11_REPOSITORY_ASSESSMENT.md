# 11 — Repository Assessment (Phase 0, Deliverable A)

**Date:** 2026-12-01
**Method:** direct filesystem and toolchain inspection of the working tree, git metadata, and host environment.
**Verdict:** **Greenfield.** There is no existing codebase to assess, reuse, or remediate.

---

## 1. What was inspected and what was found

| Check | Command / method | Result |
| --- | --- | --- |
| Working tree contents | directory listing, recursive file glob | **No files.** Only a `.git` directory. |
| Non-hidden files | `Get-ChildItem -Force` | `.git` only |
| Tracked files | `git ls-files` equivalent over empty HEAD | none |
| Commit history | `git rev-list --count HEAD` | **0 commits**, `HEAD` is unborn (`fatal: ambiguous argument 'HEAD'`) |
| Branches | `git for-each-ref` | **none** — no `main` ref exists locally yet |
| Remote | `.git/config` | `origin https://github.com/patilsp/QuantAI.git`, branch `main` tracking `origin/main` |
| Remote reachability | `git ls-remote` | **failed** — `fatal: could not read Username for 'https://github.com'`. The remote requires credentials; it is presumably a private repository. No remote history could be read. |
| Existing dependencies | no manifests present | none |
| Existing docs | none | none |
| Docker / Compose | `docker` not on `PATH` | **not installed** |
| WSL | `wsl --status` | **not installed** |
| PostgreSQL client | `psql` | not present |
| Redis client | `redis-cli` | not present |
| Git CLI | `git` | **not on `PATH`**; binary exists at `C:\Program Files\Git\cmd\git.exe` |
| Node | `node --version` | `v22.14.0` |
| pnpm | `pnpm --version` | `9.10.0` |
| Python | `py -0p` | `3.12` at `C:\Python312\python.exe`, `3.11` at `C:\Python311\python.exe` |
| Python launcher | `python --version` | **fails** — resolves to the Microsoft Store execution-alias stub, not a real interpreter |
| Host OS | — | Windows, IST (UTC+05:30) |

---

## 2. Consequences for the plan

### 2.1 Nothing to reuse, nothing to migrate

The blueprint's Phase 0 asks for an assessment of existing architecture, reusable components, security gaps, deployment setup and technical debt. **All five are empty by definition.** Concretely:

- No legacy schema to reconcile — the data dictionary in `03_DATA_DICTIONARY.md` is authoritative from migration `0001`.
- No existing auth to retrofit — the session model is chosen up front (ADR-010).
- No dependency-vulnerability baseline, but also no inherited risk.
- No "technical debt" register. It will be created, empty, in Phase 1 and populated as exceptions are taken.

**This is the good outcome.** The architecture can be built as specified without compromise. It is also the outcome most likely to be misreported later, so it is recorded here explicitly.

### 2.2 The remote is private and unverifiable from this host

`git ls-remote` could not authenticate. Until credentials are configured, **nobody can confirm the remote is empty.** Two possibilities:

1. The remote is an empty repository → first push establishes `main`.
2. The remote has history that was never fetched → the local tree is not the full picture.

**Action required before Phase 1 sign-off:** fetch the remote with working credentials and re-run this assessment. If history exists, this document must be revised before any code is written, because starting from a stale base would create a divergent history that is expensive to unwind.

### 2.3 Host environment gaps that block the Phase 1 dev loop

| Gap | Impact | Resolution options (Phase 1 prerequisite) |
| --- | --- | --- |
| **Docker not installed; no WSL2** | The frozen deployment target (ADR-008) is Docker Compose. Without it, Postgres/Redis must run natively, and the dev environment will not match production — a classic source of "works locally, fails on the VPS". | (a) Install Docker Desktop + WSL2 — **recommended**, gives environment parity and matches ADR-008. (b) Run Postgres/Redis as native Windows services — faster to start, diverges from production, Composer files become untested. (c) Develop directly against the VPS — not recommended, couples the dev loop to network availability. |
| **`git` not on `PATH`** | Blocks commit hooks, CI parity, and any scripted git operation. | Add `C:\Program Files\Git\cmd` to the user `PATH`. Note: under the DSH file sandbox, git's MSYS helper processes (`sh.exe`, `bash.exe`) fail with `NtCreateDirectoryObject ... 0xC0000022`. Basic local git operations work; credential-helper-mediated network operations did not. Use a credential manager that does not shell out to MSYS, or perform remote operations outside the sandbox. |
| **`python` alias broken (Store stub)** | Any script, `Makefile`, or doc instruction using bare `python` fails in a confusing way. | Always invoke `py -3.12` or the venv interpreter explicitly (`.venv\Scripts\python.exe`). Document this in `README.md`; do not assume `python` works. |
| **No `psql` / `redis-cli`** | Operationally fine (the app uses drivers), but manual inspection and restore drills need a client. | Provided by the Docker containers once (a) is done — `docker compose exec`. |
| **Node 22 / pnpm 9.10 present** | Frontend toolchain is usable as-is. | None. Pin both in `.nvmrc` / `packageManager` field. |
| **Python 3.12 present** | Matches canonical §6.3. | None. Use `uv` for the venv and lockfile (ADR-009). |

### 2.4 A production-risk note on dev/prod divergence

Because the dev host is Windows and the target is Linux containers, the following are **not** acceptable to defer:

- Path/case sensitivity differences (Windows is case-insensitive; Linux is not) — import paths and static asset names must be verified in a container before Phase 1 is called done.
- `Asia/Kolkata` timezone data inside containers — the tzdata package must be explicitly installed in the image, or the 09:15/15:30 session logic will silently use UTC.
- Line endings — a `.gitattributes` with `* text=auto eol=lf` is required at repo init.

---

## 3. Phase 0 exit criteria

| # | Criterion | Status |
| --- | --- | --- |
| 1 | Existing repository state established | **Done** — empty, 0 commits, unborn HEAD |
| 2 | Deployment environment confirmed | **Partial** — target is Linux VPS + Docker Compose (ADR-008); **no VPS ordered yet**, no region decided, latency to broker/exchange unmeasured (canonical V7/V8) |
| 3 | Technical decisions frozen | **Done** — `00_CANONICAL_DECISIONS.md` v1.0 |
| 4 | Data-provider requirements identified | **Partial** — requirements documented, entitlements unverified (canonical V1–V5, V9, V10) |
| 5 | Technical documentation created | **Done** — `docs/` complete for planning purposes |
| 6 | Remote verified empty or fetched | **Blocked** — needs credentials (§2.2) |
| 7 | Dev environment can run Docker Compose | **Blocked** — Docker/WSL absent (§2.3) |

**Phase 1 may not start until criteria 6 and 7 are satisfied.** They are cheap, and both cause expensive rework if skipped.

---

## 4. Recommended immediate sequence

1. Configure git credentials; fetch `origin/main`; confirm empty (and push this `docs/` tree as the first commit).
2. Add `C:\Program Files\Git\cmd` to `PATH`.
3. Install Docker Desktop and enable WSL2; then verify `docker compose version` and that a container sees `Asia/Kolkata`.
4. Create the UV-managed Python 3.12 venv and confirm `mypy --strict` runs on an empty package.
5. Order the VPS only after 1–4, choosing an India region; measure round-trip latency to the broker and record it against canonical V8.
6. Then begin `10_PHASE_1_IMPLEMENTATION_SPEC.md` §"Phase 1 task list", starting with repository scaffolding.

Nothing in steps 1–5 depends on the broker entitlement answers (V1–V5). Those block Phase 2, not Phase 1 — which is why the roadmap deliberately front-loads foundation work that cannot be invalidated by a data-availability surprise.
