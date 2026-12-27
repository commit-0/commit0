## Running

Commit0 provides a command-line `agent` for configuring and
running AI agents to assist with code development and testing.
In this example we use [Aider](https://aider.chat/) as the
baseline code completion agent

```bash
pip install aider-chat
```

First we assume there is an underlying `commit0`
project that is configured. To create a new project,
run the commit0 `setup` command.

```bash
commit0 setup lite
```

This clones the benchmark repositories into `repos/<repo_name>/` on base branch
`commit0` and writes the setup configuration to `.commit0.yaml`. If you plan to
use `--backend local` (Docker) instead of the default `--backend modal`, also
build the local images:

```bash
commit0 build
```

Next we need to configure the backend for the agent.
Currently we only support the aider backend. Config
can also be used to pass in arguments (saved to `.agent.yaml`).

```bash
export ANTHROPIC_API_KEY="..."
agent config aider --run-tests
```

Finally we run the underlying agent. This will create a display
that shows the current progress of the agent. Specify the branch
you want to commit changes on.

```bash
agent run my-branch --backend modal
```

For each repository in the split, the agent checks out branch `my-branch` inside
`repos/<repo_name>/`, commits generated code directly to that git branch, and
saves per-run logs and a snapshot of `.agent.yaml` under
`logs/agent/<repo_name>/my-branch/<timestamp>/` (override with `--log-dir`).

### Evaluating Agent Output

After the agent finishes, evaluate the entire split on that branch with
`commit0 evaluate`:

```bash
commit0 evaluate --branch my-branch --backend modal
```

Use `--backend local` to evaluate with local Docker containers. Commit0 writes
per-repository pytest reports and logs to
`logs/pytest/<repo_name>/my-branch/<hashed_test_ids>/report.json` (alongside
`test_output.txt`, `pytest_exit_code.txt`, and `run_pytest.log`) and prints the
per-repo `num_passed/num_tests` summary and average pass rate.

To run tests for a single repository instead of the full split:

```bash
commit0 test simpy tests/test_event.py --branch my-branch --backend modal
```


### Extending
Refer to `class Agents` in `agent/agents.py`. You can design your own agent by inheriting `Agents` class and implement the `run` method.

## Notes


* Aider automatically retries certain API errors. For details, see [here](https://github.com/paul-gauthier/aider/blob/75e1d519da9b328b0eca8a73ee27278f1289eadb/aider/sendchat.py#L17).
* When increasing `--max-parallel-repos`, be mindful of aider's [60-second retry timeout](https://github.com/paul-gauthier/aider/blob/75e1d519da9b328b0eca8a73ee27278f1289eadb/aider/sendchat.py#L39). Set this value according to your API tier to avoid RateLimitErrors stopping processes.
* Currently, agent will skip file with more than 1500 lines. See `agent/agent_utils.py#L199` for details.
* Running a full `all` commit0 split costs approximately $100 with Claude Sonnet 3.5.
