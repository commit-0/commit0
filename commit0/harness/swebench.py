"""Helpers for SWE-bench datasets.

A SWE-bench task is one GitHub issue in one repo, so it differs from a commit0 repo:
it is identified by its instance id, it is graded on a fixed list of tests, and those
tests are not always named the way pytest names them.
"""

import json
import re
from pathlib import Path
from typing import Any

# Has the same tasks as our SWE-bench dataset, plus the text of each issue.
PROBLEM_STATEMENT_DATASET = "princeton-nlp/SWE-bench_Verified"

# Django's tests need its own runner. Under plain pytest they fail to import.
DJANGO_TEST_CMD = (
    "./tests/runtests.py --verbosity 2 --settings=test_sqlite --parallel 1"
)

PASSING_OUTCOMES = {"passed", "xfailed"}


def is_swebench(dataset_name: str) -> bool:
    """Whether a dataset holds SWE-bench tasks."""
    return "swe" in dataset_name.lower()


def check_backend(backend: str) -> None:
    """Refuse the backend that can't run SWE-bench tasks."""
    if backend.lower() == "e2b":
        # some tasks need system packages, and E2B has no root access to install them
        raise ValueError("E2B can't run SWE-bench tasks. Use local or modal instead.")


def is_django(example: Any) -> bool:
    """Whether a task belongs to Django."""
    return example["repo"].split("/")[-1] == "django"


def is_pytest(example: Any) -> bool:
    """Whether a task belongs to pytest itself."""
    return example["repo"].split("/")[-1] == "pytest"


def is_scikit_learn(example: Any) -> bool:
    """Whether a task belongs to scikit-learn."""
    return example["repo"].split("/")[-1] == "scikit-learn"


def get_patched_files(patch: str) -> list[str]:
    """List the files that a patch touches."""
    return re.findall(r"^diff --git a/.* b/(.*)$", patch, re.MULTILINE)


def get_graded_tests(example: Any) -> tuple[list[str], list[str]]:
    """List the tests that a fix has to make pass, and those that it must not break."""
    patched_files = set(get_patched_files(example["test"]["test_patch"]))
    fail_to_pass = json.loads(example["test"]["FAIL_TO_PASS"])
    pass_to_pass = json.loads(example["test"]["PASS_TO_PASS"])
    filter_by_patch = is_pytest(example) and any(
        "::" in test_id and test_id.split("::")[0] in patched_files
        for test_id in fail_to_pass + pass_to_pass
    )

    def is_real(test_id: str) -> bool:
        # The lists were read from pytest's text output. For pytest's own tests, that also
        # has progress markers, and the name of a test that only runs inside another test.
        if "::" in test_id and filter_by_patch:
            return test_id.split("::")[0] in patched_files
        return test_id != "[100%]"

    return list(filter(is_real, fail_to_pass)), list(filter(is_real, pass_to_pass))


def get_test_files(example: Any) -> list[str]:
    """List the files that contain a task's graded tests.

    The list is empty when they are spread over the whole test suite.
    """
    fail_to_pass, pass_to_pass = get_graded_tests(example)
    files = {
        test_id.split("::")[0]
        for test_id in fail_to_pass + pass_to_pass
        if "::" in test_id
    }
    if not files:
        # Django and SymPy test ids don't include a file name
        patched_files = get_patched_files(example["test"]["test_patch"])
        files = {file for file in patched_files if file.endswith(".py")}
    return sorted(files)


def to_django_labels(test_ids: str) -> str:
    """Convert test files to the labels that Django's test runner expects.

    For example, tests/auth_tests/test_forms.py becomes auth_tests.test_forms.
    """
    labels = [
        test_id.removeprefix("tests/").removesuffix(".py").strip("/").replace("/", ".")
        for test_id in test_ids.split()
    ]
    return " ".join(labels)


def add_outcome(outcomes: dict[str, str], name: str, outcome: str) -> None:
    """Add the outcome of a test. If several tests share a name, the worst one counts."""
    severity = {"passed": 0, "xfailed": 0, "skipped": 1}
    outcomes[name] = max(
        outcome, outcomes.get(name, outcome), key=lambda x: severity.get(x, 2)
    )


def parse_django_output(output: str) -> tuple[dict[str, str], float]:
    """Read the outcome of each test, and the runtime, from Django's test output.

    A test with a docstring is printed as its name, with the docstring on the next line, and
    SWE-bench knows it by the docstring. Python before 3.7.7 leaves out docstrings that start
    with an empty line though, so in the tasks for Python 3.5 and 3.6, SWE-bench knows those
    tests by name. We run these tasks with a newer version, so both names get the outcome.

    Adapted from SWE-bench's own log parser, which the graded test names come from:
    https://github.com/SWE-bench/SWE-bench/blob/main/swebench/harness/log_parsers/python.py
    """
    names = {"ok": "passed", "FAIL": "failed", "ERROR": "error", "skipped": "skipped"}
    result = r"(ok|FAIL|ERROR|skipped ['\"].*)"
    test_name = r"test\w* \([\w.]+\)"
    outcomes: dict[str, str] = {}
    runtime = 0.0
    described: list[str] = []
    running: list[str] = []
    for line in output.splitlines():
        # A test with a failed subtest gets no result, so the next test is on its line
        *unfinished, line = re.split(rf" \.\.\. (?={test_name})", line.strip())
        if unfinished:
            for name in [*unfinished, *described]:
                add_outcome(outcomes, name, "failed")
            described = []
            running = []
        if match := re.match(rf"(.+) \.\.\. {result}$", line):
            for name in [match.group(1), *described]:
                add_outcome(outcomes, name, names[match.group(2).split()[0]])
            running = []
        elif (
            not running or described or re.match(rf"{test_name} \.\.\.( |$)", line)
        ) and (match := re.match(r"(.+?) \.\.\.( |$)", line)):
            # the test printed something before its result
            running = [match.group(1), *described]
        elif running and (match := re.match(rf"{result}$", line)):
            for name in running:
                add_outcome(outcomes, name, names[match.group(1).split()[0]])
            running = []
        elif match := re.match(r"(?:FAIL|ERROR): (.+)$", line):
            add_outcome(outcomes, match.group(1), "failed")
        elif match := re.match(r"Ran \d+ tests? in ([\d.]+)s$", line):
            runtime += float(match.group(1))
        described = [line] if re.match(rf"{test_name}$", line) else []
    return outcomes, runtime


def get_swebench_name(nodeid: str, repo: str) -> str:
    """Get the name that SWE-bench uses for a pytest test.

    Its names were read from pytest's text output, which cuts them off at the first
    space, and some repos have their own rules.
    """
    if repo == "sympy":
        return nodeid.split("::")[-1]
    name = nodeid.split()[0]
    if repo == "matplotlib":
        name = name.replace("MouseButton.LEFT", "1").replace("MouseButton.RIGHT", "3")
    elif repo in ("pylint", "requests"):
        # paths are shortened to their last part
        name = re.sub(r"\[/(?!/)[^*]*/([^/*]*)\]$", r"[/\1]", name)
    return name


def parse_pytest_report(report: Any, repo: str) -> tuple[dict[str, str], float]:
    """Read the outcome of each test, and the runtime, from a pytest JSON report."""
    # older versions of pytest-json-report write a list of test phases
    tests = report["tests"] if isinstance(report, dict) else report
    outcomes: dict[str, str] = {}
    runtime = 0.0
    for test in tests:
        runtime += test.get("call", test).get("duration", 0)
        add_outcome(outcomes, get_swebench_name(test["nodeid"], repo), test["outcome"])
    return outcomes, runtime


def grade(example: Any, log_dir: Path | None) -> dict[str, Any]:
    """Grade a task from the logs of its test run, or without them if it couldn't run."""
    outcomes, runtime = {}, 0.0
    if log_dir is not None and is_django(example):
        output_file = log_dir / "test_output.txt"
        if output_file.exists():
            output = output_file.read_text(encoding="utf-8", errors="replace")
            outcomes, runtime = parse_django_output(output)
    elif log_dir is not None:
        report_file = log_dir / "report.json"
        if report_file.exists():
            repo = example["repo"].split("/")[-1]
            report = json.loads(report_file.read_text())
            outcomes, runtime = parse_pytest_report(report, repo)

    fail_to_pass, pass_to_pass = get_graded_tests(example)
    # SWE-bench doesn't count a skipped test as broken
    not_broken = PASSING_OUTCOMES | {"skipped"}
    num_passed = sum(outcomes.get(test) in PASSING_OUTCOMES for test in fail_to_pass)
    num_passed += sum(outcomes.get(test) in not_broken for test in pass_to_pass)
    num_tests = len(fail_to_pass) + len(pass_to_pass)
    return {
        "name": example["instance_id"],
        "sum": runtime,
        "passed": num_passed / num_tests if num_tests else 0.0,
        "num_passed": num_passed,
        "num_tests": num_tests,
        "resolved": num_tests > 0 and num_passed == num_tests,
    }


__all__ = []
