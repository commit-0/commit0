from pathlib import Path

from commit0.harness.constants import (
    BASE_BRANCH,
    RUN_AGENT_LOG_DIR,
    RUN_PYTEST_LOG_DIR,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_default_paths_and_base_branch() -> None:
    """Verify core harness path constants and base branch."""
    assert BASE_BRANCH == "commit0"
    assert RUN_AGENT_LOG_DIR == Path("logs/agent")
    assert RUN_PYTEST_LOG_DIR == Path("logs/pytest")


def test_docs_match_default_log_dirs_and_workflow() -> None:
    """Verify README and agent docs match log dir defaults and end-to-end steps."""
    agent_log_dir = RUN_AGENT_LOG_DIR.as_posix()
    pytest_log_dir = RUN_PYTEST_LOG_DIR.as_posix()

    for rel_path in ("README.md", "docs/agent.md", "agent/README.md"):
        content = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
        assert "logs/aider" not in content, f"Stale logs/aider reference in {rel_path}"
        assert agent_log_dir in content, f"Missing {agent_log_dir} in {rel_path}"
        assert pytest_log_dir in content, f"Missing {pytest_log_dir} in {rel_path}"
        assert "commit0 setup" in content, f"Missing commit0 setup in {rel_path}"
        assert "agent config" in content, f"Missing agent config in {rel_path}"
        assert "agent run" in content, f"Missing agent run in {rel_path}"
        assert "commit0 evaluate" in content, f"Missing commit0 evaluate in {rel_path}"
        assert "report.json" in content, f"Missing report.json in {rel_path}"
