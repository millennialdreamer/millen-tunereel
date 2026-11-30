#!/usr/bin/env python3
"""run_tests.py - run every offline test suite next to this file, on any OS.

    python tools/run_tests.py

Each test_*.py runs in its own process (the suites set their own language and config).
Nothing here touches the network. Exit code 1 if any suite fails.
"""
import glob, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    failed = []
    for path in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        name = os.path.basename(path); t = time.time()
        r = subprocess.run([sys.executable, "-B", name], cwd=HERE, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        ok = r.returncode == 0
        print(f"{'ok  ' if ok else 'FAIL'}  {name}  ({time.time() - t:.1f}s)")
        if not ok:
            failed.append(name); print((r.stdout + r.stderr)[-3000:])
    print(f"\n{len(failed)} suite(s) failed: {', '.join(failed)}" if failed else "\nall suites passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
