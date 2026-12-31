import json
from pathlib import Path
from typing import Any
from unittest import mock

import git
import pytest

from agent import agent_utils, run_agent, run_agent_no_rich
from agent.agent_utils import (
    COMMIT0_PROMPT,
    SWEBENCH_PROMPT,
    get_repo_name,
    get_swebench_examples,
    run_agent_on_issue,
)
from agent.class_types import AgentConfig

EXAMPLE: Any = {
    "instance_id": "pallets__flask-1",
    "repo": "commit-0/flask",
    "problem_statement": "Blueprints accept an empty name.",
    "test": {
        "FAIL_TO_PASS": json.dumps(["tests/test_new.py::test_x"]),
        "PASS_TO_PASS": json.dumps(["tests/test_old.py::test_y"]),
        "test_patch": "diff --git a/tests/test_new.py b/tests/test_new.py\n"
        "diff --git a/tests/test_old.py b/tests/test_old.py\n",
    },
}


def make_config(**changes: Any) -> AgentConfig:
    """Make an agent config with the default values of `agent config`."""
    config = dict(
        agent_name="aider",
        model_name="gpt-4o",
        use_user_prompt=False,
        user_prompt=COMMIT0_PROMPT,
        use_topo_sort_dependencies=True,
        add_import_module_to_context=True,
        use_repo_info=False,
        max_repo_info_length=10000,
        use_unit_tests_info=False,
        max_unit_tests_info_length=10000,
        use_spec_info=False,
        max_spec_info_length=10000,
        use_lint_info=False,
        run_entire_dir_lint=False,
        max_lint_info_length=10000,
        pre_commit_config_path=".pre-commit-config.yaml",
        run_tests=False,
        max_iteration=3,
        record_test_for_each_commit=False,
    )
    return AgentConfig(**{**config, **changes})


def run(repo_path: Path, **changes: Any) -> tuple:
    """Run a fake agent on the example, and return what it was called with."""

    class Agent:
        def run(self, *args: Any) -> tuple:
            return args

    agent: Any = Agent()
    config = make_config(**changes)
    return run_agent_on_issue(  # type: ignore
        agent, config, EXAMPLE, str(repo_path), "b", "local", "c.yaml", Path("logs")
    )


def test_get_repo_name() -> None:
    """Verify that SWE-bench tasks are named by their instance id."""
    assert get_repo_name("x/SWE-bench_Verified", EXAMPLE) == "pallets__flask-1"
    assert get_repo_name("x/commit0_combined", EXAMPLE) == "flask"


def test_get_swebench_examples(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify that tasks are selected, and get the text of their own issue."""
    issues = {
        "instance_id": ["psf__requests-2", "pallets__flask-1"],
        "problem_statement": ["other", "Blueprints accept an empty name."],
    }
    monkeypatch.setattr(agent_utils, "load_dataset", lambda *_, **__: issues)
    dataset = [{"instance_id": i} for i in reversed(issues["instance_id"])]
    assert get_swebench_examples(dataset, "flask") == [
        {
            "instance_id": "pallets__flask-1",
            "problem_statement": "Blueprints accept an empty name.",
        }
    ]
    assert len(get_swebench_examples(dataset, "all")) == 2

    # other SWE-bench datasets have the text already, and tasks that aren't in this one
    other = [{"instance_id": "other__other-1", "problem_statement": "Its own text."}]
    assert get_swebench_examples(other, "all") == other


def test_agent_gets_the_issue(tmp_path: Path) -> None:
    """Verify that the agent is asked to fix the issue, without test feedback."""
    message, test_cmd, lint_cmd, files, _ = run(tmp_path)
    assert SWEBENCH_PROMPT in message
    assert "Blueprints accept an empty name." in message
    assert COMMIT0_PROMPT not in message
    assert (test_cmd, lint_cmd, files) == ("", "", [])


def test_agent_options(tmp_path: Path) -> None:
    """Verify that a custom prompt, test feedback and lint feedback are used."""
    (tmp_path / "tests").mkdir()
    # tests/test_new.py is only added when the tests are run
    (tmp_path / "tests" / "test_old.py").write_text("def test_y(): ...")
    message, test_cmd, lint_cmd, _, _ = run(
        tmp_path,
        user_prompt="Do it.",
        run_tests=True,
        use_lint_info=True,
        use_unit_tests_info=True,
        use_spec_info=True,
    )
    assert "Do it.\n\nBlueprints accept an empty name." in message
    assert SWEBENCH_PROMPT not in message
    assert "test_old.py" in message
    assert f"test {tmp_path} 'tests/test_new.py tests/test_old.py' --br" in test_cmd
    assert "lint pallets__flask-1 " in lint_cmd


@pytest.mark.parametrize("runner", [run_agent, run_agent_no_rich])
@pytest.mark.parametrize(
    "options, num_runs",
    [
        ({}, 1),
        ({"run_tests": True}, 1),
        # as for other datasets, the tests go before the lint
        ({"run_tests": True, "run_entire_dir_lint": True}, 1),
        # nothing was changed yet, so there is nothing to lint
        ({"run_entire_dir_lint": True}, 0),
    ],
)
def test_runners(
    runner: Any,
    options: dict,
    num_runs: int,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify that both runners give the agent the issue once, on its own branch."""
    repo = git.Repo.init(tmp_path / "pallets__flask-1")
    actor = git.Actor("a", "a@example.com")
    commit = repo.index.commit("first", author=actor, committer=actor)
    example = {**EXAMPLE, "base_commit": commit.hexsha}
    config = {"dataset_name": "x/SWE-bench_Verified"}
    agent = mock.Mock()
    agent.run.return_value.last_cost = 0.0
    monkeypatch.setattr(runner, "read_commit0_config_file", lambda _: config)
    monkeypatch.setattr(runner, "AiderAgents", lambda *_: agent)
    extra = {"update_queue": mock.Mock()} if runner is run_agent else {}
    runner.run_agent_for_repo(
        str(tmp_path),
        make_config(**options),
        example,
        "my-branch",
        backend="local",
        log_dir=str(tmp_path / "logs"),
        **extra,
    )
    assert repo.active_branch.name == "my-branch"
    assert agent.run.call_count == num_runs
    if num_runs:
        message, test_cmd = agent.run.call_args.args[:2]
        assert "Blueprints accept an empty name." in message
        assert bool(test_cmd) == options.get("run_tests", False)
