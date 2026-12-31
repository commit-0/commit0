import json
import logging
import os
from collections import Counter
from pathlib import Path

from concurrent.futures import ThreadPoolExecutor, as_completed
from datasets import load_dataset
from tqdm import tqdm
from typing import Iterator, Union

from commit0.harness.run_pytest_ids import main as run_tests
from commit0.harness.get_pytest_ids import main as get_tests
from commit0.harness.constants import RepoInstance, SPLIT, RUN_PYTEST_LOG_DIR
from commit0.harness.swebench import (
    check_backend,
    get_test_files,
    grade,
    is_swebench,
)
from commit0.harness.utils import get_hash_string, get_active_branch

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def report_swebench(results: list[dict]) -> None:
    """Print the results of SWE-bench tasks. A task only counts if it is resolved."""
    print("instance,runtime,num_passed/num_tests,resolved")
    for x in sorted(results, key=lambda x: x["sum"], reverse=True):
        print(
            f"{x['name']},{x['sum']},{x['num_passed']}/{x['num_tests']},{x['resolved']}"
        )
    num_resolved = sum(x["resolved"] for x in results)
    print(f"total runtime: {sum(x['sum'] for x in results)}")
    print(f"average pass rate: {sum(x['passed'] for x in results) / len(results)}")
    print(f"resolved: {num_resolved}/{len(results)} ({num_resolved / len(results)})")


def main(
    dataset_name: str,
    dataset_split: str,
    repo_split: str,
    base_dir: str,
    branch: Union[str, None],
    coverage: bool,
    backend: str,
    timeout: int,
    num_cpus: int,
    num_workers: int,
    rebuild_image: bool,
) -> None:
    dataset: Iterator[RepoInstance] = load_dataset(dataset_name, split=dataset_split)  # type: ignore
    swebench = is_swebench(dataset_name)
    if swebench:
        check_backend(backend)
        if repo_split == "all":
            repos = dataset["instance_id"]  # type: ignore
        else:
            repos = [one for one in dataset["instance_id"] if repo_split in one]  # type: ignore
    else:
        repos = SPLIT[repo_split]
    triples = []
    log_dirs = []
    swebench_examples = []
    for example in dataset:
        repo_name = example["repo"].split("/")[-1]
        if swebench:
            if repo_split != "all" and repo_split not in example["instance_id"]:
                continue
            swebench_examples.append(example)
            test_ids = " ".join(get_test_files(example))
        else:
            if repo_split != "all" and repo_name not in SPLIT[repo_split]:
                continue
            test_ids = example["test"]["test_dir"]
        hashed_test_ids = get_hash_string(test_ids)
        if branch is None:
            git_path = os.path.join(base_dir, example["instance_id"])
            branch = get_active_branch(git_path)
        log_dir = (
            RUN_PYTEST_LOG_DIR
            / example["instance_id"].split("/")[-1]
            / branch
            / hashed_test_ids
        )
        log_dirs.append(str(log_dir))
        triples.append((example["instance_id"], test_ids, branch))

    if swebench and not swebench_examples:
        raise ValueError(f"No SWE-bench task has {repo_split} in its instance id")

    # These have no results, but there can be files from an unfinished run
    failed_log_dirs = set()
    with tqdm(total=len(repos), smoothing=0, desc="Evaluating repos") as pbar:
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            # Create a future for running each instance
            futures = {
                executor.submit(
                    run_tests,
                    dataset_name,
                    dataset_split,
                    base_dir,
                    repo,
                    branch,
                    test_dir,
                    coverage,
                    backend,
                    timeout,
                    num_cpus,
                    rebuild_image=rebuild_image,
                    verbose=0,
                ): (repo, log_dir)
                for (repo, test_dir, branch), log_dir in zip(triples, log_dirs)
            }
            # Wait for each future to complete
            for future in as_completed(futures):
                pbar.update(1)
                error = future.exception()
                # a finished test run ends with sys.exit
                if error is not None and not isinstance(error, SystemExit):
                    repo, log_dir = futures[future]
                    logger.error(f"Could not run {repo}: {error}")
                    failed_log_dirs.add(log_dir)

    if swebench:
        report_swebench(
            [
                grade(example, None if log_dir in failed_log_dirs else Path(log_dir))
                for example, log_dir in zip(swebench_examples, log_dirs)
            ]
        )
        return

    # get numbers
    out = []
    for log_dir in tqdm(log_dirs):
        report_file = os.path.join(log_dir, "report.json")
        name = log_dir.split("/")[2]
        test_ids = get_tests(name, verbose=0)
        test_ids = [xx for x in test_ids for xx in x]
        if log_dir in failed_log_dirs or not os.path.exists(report_file):
            out.append(
                {
                    "name": name,
                    "sum": 0,
                    "passed": 0,
                    "num_passed": 0,
                    "num_tests": len(test_ids),
                }
            )
            continue
        with open(report_file, "r") as file:
            report = json.load(file)
        # new version of pytest json
        if "created" in report:
            tests = {x["nodeid"]: x["call"] for x in report["tests"] if "call" in x}
        # old version of pytest json
        else:
            tests = {
                x["nodeid"]: {"outcome": x["outcome"], "duration": x["duration"]}
                for x in report
                if x["when"] == "call"
            }
        status = []
        runtimes = []
        no_runs = 0
        for test_id in test_ids:
            if test_id in tests and tests[test_id] is not None:
                status.append(tests[test_id]["outcome"])
                runtimes.append(tests[test_id]["duration"])
                no_runs += 1
            else:
                status.append("failed")
                runtimes.append(0)
        status = Counter(status)
        if no_runs == 0:
            total = 0
        else:
            total = sum(runtimes)
        if "xfail" not in status:
            status["xfail"] = 0
        passed = (status["passed"] + status["xfail"]) / sum(status.values())
        out.append(
            {
                "name": name,
                "sum": total,
                "passed": passed,
                "num_passed": status["passed"] + status["xfail"],
                "num_tests": len(test_ids),
            }
        )
    print("repo,runtime,num_passed/num_tests")
    out = sorted(out, key=lambda x: x["sum"], reverse=True)
    for x in out:
        print(f"{x['name']},{x['sum']},{x['num_passed']}/{x['num_tests']}")
    total_runtime = sum([x["sum"] for x in out])
    averaged_passed = sum([x["passed"] for x in out]) / len(out)
    print(f"total runtime: {total_runtime}")
    print(f"average pass rate: {averaged_passed}")


__all__ = []
