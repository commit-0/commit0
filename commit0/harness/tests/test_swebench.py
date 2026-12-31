import json
from pathlib import Path
from typing import Any
from unittest import mock

import git
import pytest

from commit0.harness import evaluate, execution_context, lint, run_pytest_ids, save
from commit0.harness.spec import make_spec
from commit0.harness.swebench import (
    get_graded_tests,
    get_swebench_name,
    get_test_files,
    grade,
    is_swebench,
    parse_django_output,
    parse_pytest_report,
    to_django_labels,
)
from commit0.harness.utils import generate_patch_between_commits, get_hash_string


def make_example(
    repo: str,
    fail_to_pass: list[str],
    pass_to_pass: list[str] | None = None,
    test_patch: str = "",
) -> Any:
    """Make a SWE-bench task with the given graded tests."""
    return {
        "instance_id": f"{repo}__{repo}-1",
        "repo": f"commit-0/{repo}",
        "base_commit": "abc",
        "reference_commit": "def",
        "setup": {"python": "3.9", "install": "python -m pip install -e ."},
        "test": {
            "test_cmd": "pytest",
            "test_dir": "",
            "patch": "",
            "test_patch": test_patch,
            "FAIL_TO_PASS": json.dumps(fail_to_pass),
            "PASS_TO_PASS": json.dumps(pass_to_pass or []),
        },
        "src_dir": repo,
    }


FLASK = make_example(
    "flask",
    ["tests/test_b.py::test_new"],
    ["tests/test_a.py::test_old[x"],
    test_patch="diff --git a/tests/test_a.py b/tests/test_a.py\n"
    "diff --git a/tests/test_b.py b/tests/test_b.py\n"
    "diff --git a/tests/conftest.py b/tests/conftest.py\n",
)
SYMPY = make_example(
    "sympy",
    ["test_equality"],
    test_patch="diff --git a/sympy/core/tests/test_basic.py b/sympy/core/tests/test_basic.py\n",
)
DJANGO = make_example(
    "django",
    ["test_new (auth_tests.test_forms.FormTests)"],
    ["A docstring that describes a test."],
    test_patch="diff --git a/tests/auth_tests/test_forms.py b/tests/auth_tests/test_forms.py\n"
    "diff --git a/tests/auth_tests/data.txt b/tests/auth_tests/data.txt\n",
)


def test_is_swebench() -> None:
    """Verify that SWE-bench datasets are told apart from commit0 ones."""
    assert is_swebench("wentingzhao/SWE-bench_Verified")
    assert not is_swebench("wentingzhao/commit0_combined")


@pytest.mark.parametrize(
    "example, expected",
    [
        (FLASK, ["tests/test_a.py", "tests/test_b.py"]),
        (SYMPY, ["sympy/core/tests/test_basic.py"]),
        (DJANGO, ["tests/auth_tests/test_forms.py"]),
    ],
)
def test_get_test_files(example: Any, expected: list[str]) -> None:
    """Verify that test files are found for each style of test id."""
    assert get_test_files(example) == expected


def test_graded_tests_skip_what_is_not_a_test() -> None:
    """Verify that names from the output of pytest's own tests are not graded."""
    example = make_example(
        "pytest",
        ["testing/test_a.py::test_x"],
        ["testing/test_a.py::test_y", "[100%]", "test_inner.py::test_z"],
        test_patch="diff --git a/testing/test_a.py b/testing/test_a.py\n",
    )
    assert get_graded_tests(example) == (
        ["testing/test_a.py::test_x"],
        ["testing/test_a.py::test_y"],
    )
    # pytest would run nothing at all if it was given a file that doesn't exist
    assert get_test_files(example) == ["testing/test_a.py"]

    # a test patch that only changes a fixture file shouldn't drop the graded tests
    fixture_only = make_example(
        "flask",
        ["tests/test_a.py::test_x"],
        test_patch="diff --git a/tests/conftest.py b/tests/conftest.py\n",
    )
    assert get_graded_tests(fixture_only) == (["tests/test_a.py::test_x"], [])

    pytest_fixture_only = make_example(
        "pytest",
        ["testing/test_a.py::test_x"],
        ["testing/test_a.py::test_y", "[100%]"],
        test_patch="diff --git a/testing/conftest.py b/testing/conftest.py\n",
    )
    assert get_graded_tests(pytest_fixture_only) == (
        ["testing/test_a.py::test_x"],
        ["testing/test_a.py::test_y"],
    )


def test_to_django_labels() -> None:
    """Verify that paths become labels and that labels are kept."""
    labels = to_django_labels("tests/auth_tests/test_forms.py tests/i18n/ admin_docs.x")
    assert labels == "auth_tests.test_forms i18n admin_docs.x"


def test_parse_django_output() -> None:
    """Verify each kind of result line that Django's runner prints."""
    outcomes, runtime = parse_django_output(
        """\
  Applying sites.0001_initial... OK
test_ok (a.b.Tests) ... ok
test_described (a.b.Tests)
A docstring that describes a test. ... ok
test_described_and_prints (a.b.Tests)
This test prints something as well. ... some output
ok
test_prints (a.b.Tests) ... System check identified no issues (0 silenced).
ok
test_logs (a.b.Tests) ... Error: this is only a message
ok
test_skipped (a.b.Tests) ... skipped 'no database'
test_skipped_too (a.b.Tests) ... skipped "Database doesn't support feature(s): x"
test_xfail (a.b.Tests) ... expected failure
test_fails (a.b.Tests) ... FAIL
test_errors (a.b.Tests) ... ERROR
test_subtests (a.b.Tests) ... test_next (a.b.Tests) ... ok
test_subtests_described (a.b.Tests)
A docstring subtest. ... test_after_subtest (a.b.Tests) ... ok
test_prints_dots (a.b.Tests) ... starting
step 1 ... done
ok
test_warns (a.b.Tests) ...\x20
a warning
ok
test_shared_1 (a.b.Tests)
Two tests have this docstring. ... FAIL
test_shared_2 (a.b.Tests)
Two tests have this docstring. ... ok
test_prints_and_fails (a.b.Tests) ... some output
FAIL
ok_flag = False
test_teardown (a.b.Tests) ... ok

======================================================================
FAIL: test_fails (a.b.Tests)
----------------------------------------------------------------------
FAIL: test_subtests_described (a.b.Tests) (param=1)
----------------------------------------------------------------------
ERROR: test_teardown (a.b.Tests)
----------------------------------------------------------------------
ok, this line is not a result
Ran 9 tests in 1.250s
"""
    )
    assert runtime == 1.25
    assert outcomes["test_ok (a.b.Tests)"] == "passed"
    assert outcomes["A docstring that describes a test."] == "passed"
    # older versions of Python don't print all docstrings, so this name can be graded too
    assert outcomes["test_described (a.b.Tests)"] == "passed"
    assert outcomes["test_shared_1 (a.b.Tests)"] == "failed"
    assert outcomes["test_shared_2 (a.b.Tests)"] == "passed"
    assert outcomes["test_described_and_prints (a.b.Tests)"] == "passed"
    assert outcomes["test_prints (a.b.Tests)"] == "passed"
    assert outcomes["test_logs (a.b.Tests)"] == "passed"
    assert outcomes["test_skipped (a.b.Tests)"] == "skipped"
    assert outcomes["test_skipped_too (a.b.Tests)"] == "skipped"
    assert outcomes["test_fails (a.b.Tests)"] == "failed"
    assert outcomes["test_errors (a.b.Tests)"] == "error"
    # a failed subtest leaves its test without a result
    assert outcomes["test_subtests (a.b.Tests)"] == "failed"
    assert outcomes["test_next (a.b.Tests)"] == "passed"
    assert outcomes["A docstring subtest."] == "failed"
    assert outcomes["test_subtests_described (a.b.Tests)"] == "failed"
    assert outcomes["test_after_subtest (a.b.Tests)"] == "passed"
    assert outcomes["test_prints_dots (a.b.Tests)"] == "passed"
    assert outcomes["test_warns (a.b.Tests)"] == "passed"
    assert outcomes["Two tests have this docstring."] == "failed"
    assert outcomes["test_prints_and_fails (a.b.Tests)"] == "failed"
    assert outcomes["test_teardown (a.b.Tests)"] == "failed"


@pytest.mark.parametrize(
    "repo, nodeid, name",
    [
        ("flask", "a.py::test_x[one two]", "a.py::test_x[one"),
        ("pylint", "a.py::test_x[/etc/invalid/location]", "a.py::test_x[/location]"),
        ("requests", "a.py::test_x[//a.com/path]", "a.py::test_x[//a.com/path]"),
        ("flask", "a.py::test_x[/foo/bar]", "a.py::test_x[/foo/bar]"),
        ("matplotlib", "a.py::test_x[MouseButton.LEFT-a]", "a.py::test_x[1-a]"),
        ("sympy", "sympy/a.py::test_x", "test_x"),
    ],
)
def test_get_swebench_name(repo: str, nodeid: str, name: str) -> None:
    """Verify that pytest's names are changed in the way that SWE-bench does."""
    assert get_swebench_name(nodeid, repo) == name


def test_parse_pytest_report() -> None:
    """Verify that results are found under the names SWE-bench uses."""

    def result(nodeid: str, outcome: str) -> dict:
        return {"nodeid": nodeid, "outcome": outcome, "call": {"duration": 0.5}}

    outcomes, runtime = parse_pytest_report(
        {
            "tests": [
                result("a.py::test_x[one two]", "passed"),
                result("a.py::test_y[one two]", "failed"),
                result("a.py::test_y[one three]", "passed"),
                result("a.py::test_z", "xfailed"),
                {"nodeid": "a.py::test_no_call", "outcome": "error"},
            ]
        },
        "flask",
    )
    assert runtime == 2.0
    # cut off at the first space, like the graded test ids
    assert outcomes["a.py::test_x[one"] == "passed"
    # one of the two tests with this name failed
    assert outcomes["a.py::test_y[one"] == "failed"
    assert outcomes["a.py::test_z"] == "xfailed"
    assert outcomes["a.py::test_no_call"] == "error"


def test_parse_old_pytest_report() -> None:
    """Verify the format that is written for pytest 3.3, which some Astropy tasks use."""
    phases = [
        {"nodeid": "a.py::test_x", "when": "call", "outcome": "passed", "duration": 1},
        {"nodeid": "a.py::test_y", "when": "call", "outcome": "passed", "duration": 1},
        {
            "nodeid": "a.py::test_y",
            "when": "teardown",
            "outcome": "failed",
            "duration": 1,
        },
    ]
    outcomes, runtime = parse_pytest_report(phases, "astropy")
    assert outcomes == {"a.py::test_x": "passed", "a.py::test_y": "failed"}
    assert runtime == 3


def test_grade(tmp_path: Path) -> None:
    """Verify that a task is only resolved when all of its tests pass."""
    # nothing was run
    result = grade(DJANGO, tmp_path)
    assert (result["num_passed"], result["num_tests"]) == (0, 2)
    assert not result["resolved"]

    output = "test_new (auth_tests.test_forms.FormTests) ... ok\n"
    (tmp_path / "test_output.txt").write_text(output)
    result = grade(DJANGO, tmp_path)
    assert (result["num_passed"], result["resolved"]) == (1, False)

    output += "test_old (auth_tests.test_forms.FormTests)\nA docstring that describes a test. ... ok\n"
    (tmp_path / "test_output.txt").write_text(output)
    result = grade(DJANGO, tmp_path)
    assert (result["num_passed"], result["resolved"]) == (2, True)

    report = {"tests": [{"nodeid": "x.py::test_equality", "outcome": "passed"}]}
    (tmp_path / "report.json").write_text(json.dumps(report))
    assert grade(SYMPY, tmp_path)["resolved"]
    # the tests couldn't be run, so these are not the results
    assert not grade(SYMPY, None)["resolved"]

    empty = grade(make_example("flask", []), tmp_path)
    assert (empty["passed"], empty["num_tests"], empty["resolved"]) == (0.0, 0, False)


@pytest.mark.parametrize(
    "new, old, resolved",
    [
        ("passed", "skipped", True),
        ("skipped", "passed", False),
        ("passed", "failed", False),
    ],
)
def test_grade_skipped_tests(
    new: str, old: str, resolved: bool, tmp_path: Path
) -> None:
    """Verify that only tests which passed before the fix can be skipped."""
    tests = [
        {"nodeid": "tests/test_b.py::test_new", "outcome": new},
        {"nodeid": "tests/test_a.py::test_old[x y]", "outcome": old},
        # shares its name with the test above
        {"nodeid": "tests/test_a.py::test_old[x z]", "outcome": "passed"},
    ]
    (tmp_path / "report.json").write_text(json.dumps({"tests": tests}))
    assert grade(FLASK, tmp_path)["resolved"] == resolved


def test_eval_script_runs_django_with_its_own_runner() -> None:
    """Verify the test command for Django."""
    script = make_spec(DJANGO, "swebench", absolute=True).eval_script
    script = script.format(test_ids="auth_tests.test_forms", coverage="")
    assert (
        "./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1 auth_tests.test_forms > test_output.txt 2>&1"
        in script
    )
    assert "--json-report" not in script


def test_eval_script_runs_other_repos_with_pytest() -> None:
    """Verify the test command for other repos."""
    script = make_spec(FLASK, "swebench", absolute=True).eval_script
    script = script.format(test_ids="tests/test_a.py", coverage="")
    assert "pytest --json-report --json-report-file=report.json" in script
    assert "tests/test_a.py > test_output.txt 2>&1" in script


@pytest.mark.parametrize(
    "install, expected",
    [
        (
            "sed -i 's/a/b/' setup.py; python -m pip install -e .[test]",
            "sed -i 's/a/b/' setup.py\nuv pip install \"pip<25.3\" && python -m pip install -e .[test]\n",
        ),
        (
            "pip install setuptools; python setup.py develop",
            "uv pip install setuptools\npython setup.py develop\n",
        ),
    ],
)
def test_eval_script_installs_the_repo(install: str, expected: str) -> None:
    """Verify that install commands use the environment that is already active."""
    example = make_example("astropy", ["astropy/test_a.py::test_x"])
    example["setup"]["install"] = install
    assert expected in make_spec(example, "swebench", absolute=True).eval_script


@pytest.mark.parametrize("python", ["3.5", "3.6", "3.7"])
def test_setup_script_for_old_python_versions(python: str) -> None:
    """Verify that Python 3.7 is downloaded, and used for older versions as well."""
    example = make_example("django", ["test_x (a.b.Tests)"])
    example["setup"]["python"] = python
    spec = make_spec(example, "swebench", absolute=True)
    assert "python install 3.7\nuv venv --python 3.7\n" in spec.setup_script
    assert example["setup"]["python"] == python
    assert "uvx" not in make_spec(FLASK, "swebench", absolute=True).setup_script


def test_setup_script_installs_the_plugins_that_are_used() -> None:
    """Verify that pytest-xdist is installed when tests are run in parallel."""
    example = make_example("xarray", ["xarray/tests/test_a.py::test_x"])
    assert "xdist" not in make_spec(example, "swebench", absolute=True).setup_script
    example["test"]["test_cmd"] = "pytest -n auto"
    assert "xdist" in make_spec(example, "swebench", absolute=True).setup_script


def test_scripts_for_pytest_itself() -> None:
    """Verify that pytest gets its own version, and plugins that work with it."""
    example = make_example("pytest", ["testing/test_a.py::test_x"])
    spec = make_spec(example, "swebench", absolute=True)
    assert '"pytest-cov<6"' in spec.setup_script
    # the JSON plugin would crash when a test is skipped
    assert "pytest_jsonreport/serialize.py" in spec.setup_script
    script = spec.eval_script.format(test_ids="testing/test_a.py", coverage="")
    version = script.index("export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PYTEST=")
    assert version < script.index("pip install -e .")
    assert "grep -hsoPm1 " in script
    assert "| head -1" not in script

    spec = make_spec(FLASK, "swebench", absolute=True)
    assert "pytest pytest-cov coverage pytest-json-report" in spec.setup_script
    assert "pytest_jsonreport" not in spec.setup_script
    assert "PRETEND_VERSION" not in spec.eval_script


def test_scripts_for_scikit_learn() -> None:
    """Verify that scikit-learn is compiled in place."""
    example = make_example("scikit-learn", ["sklearn/tests/test_a.py::test_x"])
    example["setup"]["install"] = "python setup.py install"
    spec = make_spec(example, "swebench", absolute=True)
    assert '"cython<3"' in spec.setup_script
    assert "export CC=gcc CXX=g++\n" in spec.eval_script
    assert "--no-build-isolation -e ." in spec.eval_script
    assert "setup.py install" not in spec.eval_script


def test_patch_leaves_out_excluded_files(tmp_path: Path) -> None:
    """Verify that excluded files are not in the patch."""
    repo = git.Repo.init(tmp_path)
    commits = []
    for text in ("old\n", "new\n"):
        for name in ("source.py", "test_source.py"):
            (tmp_path / name).write_text(text)
        repo.git.add(A=True)
        actor = git.Actor("a", "a@example.com")
        commits.append(repo.index.commit(text, author=actor, committer=actor).hexsha)

    patch = generate_patch_between_commits(repo, *commits, exclude=["test_source.py"])
    assert "b/source.py" in patch
    assert "test_source.py" not in patch
    assert "test_source.py" in generate_patch_between_commits(repo, *commits)


class Dataset(list):
    """A dataset that can be indexed by column, like the real ones."""

    def __getitem__(self, key: Any) -> Any:
        return [x[key] for x in self] if isinstance(key, str) else super()[key]


def test_evaluate_grades_only_the_tests_of_each_task(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify which tests are run, and the summary that is printed."""
    tested = []

    def run_tests(*args: Any, **kwargs: Any) -> None:
        name, branch, test_ids = args[3:6]
        tested.append((name, test_ids))
        if name == "flask__flask-1":
            log_dir = tmp_path / name / branch / evaluate.get_hash_string(test_ids)
            log_dir.mkdir(parents=True)
            tests = [
                {"nodeid": "tests/test_a.py::test_old[x y]", "outcome": "passed"},
                {"nodeid": "tests/test_b.py::test_new", "outcome": "passed"},
                {"nodeid": "tests/test_b.py::test_not_graded", "outcome": "failed"},
            ]
            (log_dir / "report.json").write_text(json.dumps({"tests": tests}))
            raise SystemExit(1)
        raise RuntimeError("image not found")

    dataset = Dataset([FLASK, SYMPY, DJANGO])
    monkeypatch.setattr(evaluate, "load_dataset", lambda *_, **__: dataset)
    monkeypatch.setattr(evaluate, "run_tests", run_tests)
    monkeypatch.setattr(evaluate, "RUN_PYTEST_LOG_DIR", tmp_path)
    evaluate.main(
        "x/SWE-bench", "test", "all", "repos", "b", False, "local", 9, 1, 1, False
    )

    assert sorted(tested) == [
        ("django__django-1", "tests/auth_tests/test_forms.py"),
        ("flask__flask-1", "tests/test_a.py tests/test_b.py"),
        ("sympy__sympy-1", "sympy/core/tests/test_basic.py"),
    ]
    output = capsys.readouterr().out
    assert "flask__flask-1,0.0,2/2,True" in output
    assert "django__django-1,0.0,0/2,False" in output
    assert "resolved: 1/3" in output
    assert "Could not run django__django-1: image not found" in caplog.text
    assert "Could not run flask" not in caplog.text


@pytest.mark.parametrize("error", [RuntimeError("no image"), None])
def test_evaluate_ignores_the_results_of_earlier_runs(
    error: Exception | None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    """Verify that a task isn't resolved when its tests can't be run this time."""
    log_dir = tmp_path / "sympy__sympy-1" / "b" / get_hash_string("a.py")
    log_dir.mkdir(parents=True)
    report = {"tests": [{"nodeid": "a.py::test_equality", "outcome": "passed"}]}
    (log_dir / "report.json").write_text(json.dumps(report))
    example = make_example(
        "sympy", ["test_equality"], test_patch="diff --git a/a.py b/a.py\n"
    )

    def run_tests(*_: Any, **__: Any) -> None:
        if error is not None:
            raise error

    monkeypatch.setattr(evaluate, "load_dataset", lambda *_, **__: Dataset([example]))
    monkeypatch.setattr(evaluate, "run_tests", run_tests)
    monkeypatch.setattr(evaluate, "RUN_PYTEST_LOG_DIR", tmp_path)
    args = ("repos", "b", False, "local", 9, 1, 1, False)
    evaluate.main("x/SWE-bench", "test", "sympy", *args)
    assert f"resolved: {0 if error else 1}/1" in capsys.readouterr().out

    with pytest.raises(ValueError, match="No SWE-bench task has numpy"):
        evaluate.main("x/SWE-bench", "test", "numpy", *args)


def test_run_removes_the_results_of_earlier_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify that old results are gone, even if the new run fails early."""
    log_dir = tmp_path / "flask__flask-1" / "b" / get_hash_string("x")
    log_dir.mkdir(parents=True)
    names = ("report.json", "pytest_exit_code.txt", "test_output.txt", "coverage.json")
    for name in names:
        (log_dir / name).write_text("0")
    monkeypatch.setattr(run_pytest_ids, "load_dataset", lambda *_, **__: [FLASK])
    monkeypatch.setattr(run_pytest_ids, "RUN_PYTEST_LOG_DIR", tmp_path)
    args = (str(tmp_path / "repos"), "flask__flask-1", "b", "x", False)
    with pytest.raises(Exception, match="are not git directories"):
        run_pytest_ids.main("x/SWE-bench", "test", *args, "local", 9, 1, False, 0)
    assert [file.name for file in log_dir.iterdir()] == ["run_pytest.log"]

    with pytest.raises(ValueError, match="E2B can't run SWE-bench"):
        run_pytest_ids.main("x/SWE-bench", "test", *args, "e2b", 9, 1, False, 0)


def test_modal_image(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify that the image is built in the same way on Modal, and can be rebuilt."""
    image = mock.Mock()
    monkeypatch.setattr(execution_context.modal, "Image", image)
    spec = make_spec(FLASK, "swebench", absolute=True)
    execution_context.Modal.build_image(spec, tmp_path, force_build=True)

    dockerfile = tmp_path / "Dockerfile"
    image.from_dockerfile.assert_called_once_with(dockerfile, force_build=True)
    assert "FROM ubuntu:22.04\n" in dockerfile.read_text()
    assert (tmp_path / "setup.sh").read_text() == spec.setup_script
    layer = image.from_dockerfile.return_value.add_local_file
    layer.assert_called_once_with(tmp_path / "setup.sh", "/root/setup.sh", copy=True)
    # Modal forgets about force_build when a file is added
    layer.return_value.run_commands.assert_called_once_with(
        "/bin/bash /root/setup.sh", force_build=True
    )


def test_save_and_lint_use_the_directory_of_the_task(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify that tasks are looked up by instance id."""
    for module in (save, lint):
        monkeypatch.setattr(module, "load_dataset", lambda *_, **__: [SYMPY, FLASK])
    with pytest.raises(OSError, match="flask__flask-1 does not exists"):
        save.main("x/SWE-bench", "test", "flask", str(tmp_path), "me", "b", "token")

    base_dir = tmp_path / "repos"
    source = base_dir / "flask__flask-1" / "flask" / "app.py"
    source.parent.mkdir(parents=True)
    source.touch()
    commands = []

    def run(command: list, **_: Any) -> Any:
        commands.append(command)
        raise FileNotFoundError

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(lint.subprocess, "run", run)
    with pytest.raises(FileNotFoundError):
        lint.main("x/SWE-bench", "test", "flask__flask-1", None, str(base_dir))
    assert commands[0][-1] == source
