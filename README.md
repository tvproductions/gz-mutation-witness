# gz-mutation-witness

A mutation-sweep witness for `unittest` suites. It applies text mutations to one
source file, runs a test command per mutant in an isolated subprocess with its own
bytecode cache, and reports four outcomes, keeping claims about the guard apart
from claims about the run:

- `killed`: a nominated test failed on an assertion in its own body (errors in other
  tests do not disqualify it);
- `survived`: the mutant activated and no test caught it;
- `invalid`: the run graded nothing (absent target, no-op edit, mutant does not compile);
- `inconclusive`: the failure cannot be attributed to the guard (errors, fixtures,
  unrelated tests, red baseline, hang).

```python
from gz_mutation_witness import Mutation, run_mutation_sweep
```

## Reuse a baseline across sweeps

Create one cache for a batch of sequential sweeps over stable test inputs.

```python
from gz_mutation_witness import BaselineCache, run_mutation_sweep

cache = BaselineCache()
run_mutation_sweep(root, source, first_mutations, command, baseline_cache=cache)
run_mutation_sweep(root, source, follow_up_mutations, command, baseline_cache=cache)
```

A baseline is reused when the project, target path, target bytes, and command
match an observation in that cache. Create a fresh cache if other test inputs
change, including other source files, tests, configuration, dependencies,
the environment, executable resolution, or external fixtures. A red baseline
keeps the affected mutants inconclusive. A timed-out baseline is retried on the
next sweep. Omitting the cache runs a fresh baseline each time.

## Measure sweep time

`run_mutation_sweep` reports elapsed seconds on the Python result:

- `sweep.baseline_duration_seconds` measures the original baseline observation.
  A cache hit reports that observation's original duration.
- `witness.duration_seconds` measures an attempt from validation through source
  restoration. Invalid and timed-out attempts are timed. A skipped mutation has
  no duration.
- `sweep.duration_seconds` measures the current sweep, including source reads and
  restoration. On a cache hit, it includes retrieval but excludes the original
  baseline run.

Durations are available through these attributes. The result's existing
`model_dump()` and `model_dump_json()` methods preserve the saved-result schema.

## Run sweeps in a temporary copy

```python
import sys
from pathlib import Path

from gz_mutation_witness import Mutation, copied_project

mutation = Mutation(
    find="return False",
    replace="return True",
    label="allow a rejected input",
    expected_tests=["test_rejects_bad_input"],
)
with copied_project(Path.cwd(), include=["subject.py", "test_subject.py"]) as copy:
    sweep = copy.run_sweep(
        "subject.py", [mutation], [sys.executable, "-m", "unittest", "-v", "test_subject"]
    )
```

Include the project-relative sources, tests, and fixtures the command needs.
The copy skips `.git`, `.venv`, `__pycache__`, and any paths named in
`exclude`. Use the source tree’s spelling for included and excluded paths. The
copy rejects names that collide on the temporary filesystem, symbolic links,
junctions, and special files. Use one active sweep per copy. Commands run
with the copy as their working directory, and the result records a
copy-relative source path. Use trusted commands and point their arguments
and imports at the copy. The process can still access external paths.

If shutdown cannot be confirmed, the copy is retained and its path appears
in the error diagnostics. After normal completion or an ordinary failure,
the context removes the temporary tree.

## Run same-file mutants in parallel

```python
from gz_mutation_witness import run_parallel_mutation_sweep

sweep = run_parallel_mutation_sweep(
    project_root,
    "subject.py",
    mutations,
    command,
    include=["subject.py", "test_subject.py"],
    max_workers=4,
)
```

The sweep runs one baseline and uses a separate temporary copy for each
worker. Results follow the input mutation order. The default worker limit is
the available process CPU count, capped by the mutation count. Set
`max_workers` to limit simultaneous subprocesses and temporary copies.

Keep original inputs stable. Use commands whose imports and project writes
target the copy and whose verdicts are independent of prior runs, copy paths,
execution order, and resources shared by workers. An interrupt stops dispatch
and requests shutdown of active commands. If shutdown is uncertain, the
affected copy and cache paths appear in the error diagnostics.

## Run a command with isolated bytecode

Import `run_isolated` for tracing or other test commands outside a sweep.
Pass the command, working directory, and a dedicated caller-owned cache path.
The runner sets `PYTHONPYCACHEPREFIX`, overlays `extra_env` on the inherited
environment, and prepends `pythonpath_prefix` to the resulting `PYTHONPATH`.

The result has a return code and separate stdout and stderr. The current
command bound is 600 seconds. A confirmed timeout raises
`subprocess.TimeoutExpired` with captured output. The caller can remove the
cache after normal completion or a confirmed timeout. If a public
`ContainmentError` leaves shutdown uncertain, retain the cache and report
its path.

## Provenance

Extracted as-is from [gzkit](https://github.com/tvproductions/gzkit) at commit
`a06a4f36a8e3fc538d8f20b61df91b9bf42d1ee7`: `src/gzkit/mutation_witness.py`, `src/gzkit/executables.py`,
`classify_failure` from `src/gzkit/red_witness.py` and `read_test_observations`
from `src/gzkit/unit_run_provenance.py`, with their tests. Only import paths changed.

## Development

```bash
uv sync --locked
uv run --locked pre-commit run --all-files
```

Run the project verifier and its unittest suite directly with
`uv run --locked gzlite verify --project .`. For on-demand class cohesion,
run `uv run --locked --group hygiene cohesion -d src`.
