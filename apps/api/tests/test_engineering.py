"""Phase 10 Engineering Autonomy tests.

Covers:
- Doc-drift detector catches undocumented migrations and passes cleanly on live repo.
- Issue deduplicator suppresses duplicate (workflow, target, commit) findings.
- CI test-failure diagnoser extracts failing pytest/mypy targets.
- Draft PR preparer blocks main pushes, enforces max 3 PRs/day, and aborts on failed gates.
- Admin API (/api/v1/admin/engineering/tasks*) enforces owner_admin-only RBAC.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import httpx
import pytest

from quant_api.auth.passwords import hash_password
from quant_api.config import Settings
from quant_api.db.base import Base
from quant_api.db.models import EngineeringTask, User
from quant_api.db.session import DatabaseManager
from quant_api.factory import create_app


def _load_worker_module(filename: str) -> ModuleType:
    repo_root = Path(__file__).resolve().parents[3]
    path = repo_root / "workers" / "eng-autonomy" / filename
    mod_name = filename.removesuffix(".py")
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


class _OfflineRedis:
    async def ping(self) -> bool:
        return False

    async def get(self, _key: str) -> None:
        return None

    async def set(self, _key: str, _value: str, ex: int | None = None) -> None:
        return None

    async def delete(self, _key: str) -> None:
        return None

    async def close(self) -> None:
        return None


def test_doc_drift_checker_catches_undocumented_migration_and_passes_live_repo(
    tmp_path: Path,
) -> None:
    drift_mod = _load_worker_module("doc_drift_checker.py")

    # Live repo must have zero migration drift
    repo_root = Path(__file__).resolve().parents[3]
    assert drift_mod.detect_migration_doc_drift(repo_root=repo_root) == []

    # Synthetic repo with an undocumented migration must be caught
    (tmp_path / "apps" / "api" / "alembic" / "versions").mkdir(parents=True)
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "apps" / "api" / "alembic" / "versions" / "0099_unlisted.py").write_text(
        "# migration", encoding="utf-8"
    )
    (tmp_path / "docs" / "DATABASE_DESIGN.md").write_text("# DB Docs\n", encoding="utf-8")

    findings = drift_mod.detect_migration_doc_drift(repo_root=tmp_path)
    assert len(findings) == 1
    assert findings[0].item == "0099_unlisted.py"


def test_issue_deduplicator_and_test_diagnoser() -> None:
    issue_mod = _load_worker_module("issue_generator.py")
    diag_mod = _load_worker_module("test_diagnoser.py")

    seen: set[str] = set()
    first = issue_mod.build_deduplicated_issue(
        workflow_name="ci",
        target_id="test_options.py::test_iv",
        commit_sha="abc1234",
        summary="IV check failed",
        affected_files=["apps/api/tests/test_options.py"],
        existing_dedupe_keys=seen,
    )
    assert first is not None
    seen.add(first.dedupe_key)

    duplicate = issue_mod.build_deduplicated_issue(
        workflow_name="ci",
        target_id="test_options.py::test_iv",
        commit_sha="abc1234",
        summary="IV check failed",
        affected_files=["apps/api/tests/test_options.py"],
        existing_dedupe_keys=seen,
    )
    assert duplicate is None

    diag = diag_mod.diagnose_test_failure_log(
        "FAILED apps/api/tests/test_options.py::test_iv - AssertionError"
    )
    assert diag.tool == "pytest"
    assert "apps/api/tests/test_options.py::test_iv" in diag.failing_targets


def test_draft_pr_preparer_enforces_branch_protection_gates_and_daily_cap() -> None:
    pr_mod = _load_worker_module("pr_preparer.py")

    with pytest.raises(pr_mod.AutonomySafetyError):
        pr_mod.prepare_draft_pr(
            branch_name="main",
            title="Bad direct push",
            summary="Should fail",
            verification_gates={"pytest": True},
            prs_opened_today=0,
        )

    with pytest.raises(pr_mod.AutonomySafetyError):
        pr_mod.prepare_draft_pr(
            branch_name="autonomy/fix-1",
            title="Cap exceeded",
            summary="Should fail",
            verification_gates={"pytest": True},
            prs_opened_today=3,
        )

    with pytest.raises(pr_mod.AutonomySafetyError):
        pr_mod.prepare_draft_pr(
            branch_name="autonomy/fix-2",
            title="Failed gate",
            summary="Should fail",
            verification_gates={"pytest": False, "mypy": True},
            prs_opened_today=0,
        )

    plan = pr_mod.prepare_draft_pr(
        branch_name="autonomy/doc-drift-12",
        title="docs: sync migration 0011",
        summary="Updates DATABASE_DESIGN.md",
        verification_gates={"pytest": True, "mypy": True, "test_governance": True},
        prs_opened_today=1,
    )
    assert plan.draft is True
    assert plan.branch_name == "autonomy/doc-drift-12"


@pytest.mark.asyncio
async def test_engineering_admin_api_enforces_owner_only_rbac() -> None:
    db_manager = DatabaseManager("sqlite+aiosqlite:///:memory:")
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    settings = Settings(
        quant_env="test",
        quant_log_format="console",
        quant_log_level="WARNING",
        quant_cors_origins=["http://testserver"],
    )
    app = create_app(
        settings=settings,
        db_manager=db_manager,
        redis_manager=_OfflineRedis(),  # type: ignore[arg-type]
    )
    try:
        async for session in db_manager.session():
            session.add_all(
                [
                    User(
                        email="owner@quant.in",
                        display_name="Owner",
                        password_hash=hash_password("OwnerPass123!"),
                        role="owner_admin",
                        status="active",
                    ),
                    User(
                        email="trader@quant.in",
                        display_name="Trader",
                        password_hash=hash_password("TraderPass123!"),
                        role="trader",
                        status="active",
                    ),
                ]
            )
            task = EngineeringTask(
                task_type="doc_drift",
                status="awaiting_approval",
                github_pr_url="https://github.com/patilsp/QuantAI/pull/42",
                summary="Sync DATABASE_DESIGN.md with migration 0011",
                verification_output_json={"pytest": "passed", "mypy": "passed"},
            )
            session.add(task)
            await session.commit()
            task_id = str(task.id)

        transport = httpx.ASGITransport(app=app)
        headers = {"origin": "http://testserver"}

        # Trader must get 403
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as t_client:
            await t_client.post(
                "/api/v1/auth/login",
                json={"email": "trader@quant.in", "password": "TraderPass123!"},
                headers=headers,
            )
            t_list = await t_client.get("/api/v1/admin/engineering/tasks")
            assert t_list.status_code == 403

        # Owner can list and approve
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as o_client:
            await o_client.post(
                "/api/v1/auth/login",
                json={"email": "owner@quant.in", "password": "OwnerPass123!"},
                headers=headers,
            )
            o_list = await o_client.get("/api/v1/admin/engineering/tasks")
            assert o_list.status_code == 200
            assert len(o_list.json()["tasks"]) == 1

            o_dec = await o_client.post(
                f"/api/v1/admin/engineering/tasks/{task_id}/decision",
                json={"decision": "approved", "note": "Verified PR checks"},
                headers=headers,
            )
            assert o_dec.status_code == 200
            assert o_dec.json()["status"] == "approved"
    finally:
        await db_manager.dispose()
