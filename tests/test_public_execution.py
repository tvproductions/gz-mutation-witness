"""Exercise the public runner through the same call shape used by trace consumers."""

import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from gz_mutation_witness import ContainmentError, local_execution, run_isolated


class TestPublicExecution(unittest.TestCase):
    def test_trace_call_preserves_streams_environment_and_exit_status(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            hook = root / "hook"
            hook.mkdir()
            (hook / "sitecustomize.py").write_text("print('trace hook')\n", encoding="utf-8")
            cache = root / "pyc"
            command = [
                sys.executable,
                "-c",
                "import os, sys; print(os.environ['PYTHONPATH']); "
                "print(sys.pycache_prefix); print(os.environ['TRACE_OUTPUT'], file=sys.stderr); "
                "sys.exit(3)",
            ]
            with mock.patch.dict(os.environ, {"PYTHONPATH": "inherited"}):
                result = run_isolated(
                    command,
                    root,
                    cache,
                    extra_env={"TRACE_OUTPUT": "stderr", "PYTHONPATH": "overlay"},
                    pythonpath_prefix=str(hook),
                )
            self.assertTrue(cache.is_dir())
            self.assertEqual(result.returncode, 3)
            self.assertEqual(
                result.stdout.splitlines(), ["trace hook", f"{hook}{os.pathsep}overlay", str(cache)]
            )
            self.assertEqual(result.stderr, "stderr\n")

    def test_confirmed_timeout_preserves_output_and_leaves_caller_cache(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "pyc"
            cache.mkdir()
            marker = cache / "caller-owned"
            marker.touch()
            command = [
                sys.executable,
                "-c",
                "import time; print('started', flush=True); time.sleep(30)",
            ]
            with (
                mock.patch.object(local_execution, "DEFAULT_RUN_TIMEOUT_SECONDS", 2),
                self.assertRaises(subprocess.TimeoutExpired) as stopped,
            ):
                run_isolated(command, root, cache)
            self.assertEqual(stopped.exception.stdout, "started\n")
            self.assertTrue(marker.is_file())

    def test_preserves_containment_failure_for_caller_cleanup(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "pyc"
            cache.mkdir()
            failure = ContainmentError("shutdown uncertain")
            with (
                mock.patch.object(local_execution, "run_command", side_effect=failure),
                self.assertRaises(ContainmentError) as raised,
            ):
                run_isolated([sys.executable, "-V"], root, cache)
            self.assertIs(raised.exception, failure)
            self.assertTrue(cache.is_dir())
