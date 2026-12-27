from __future__ import annotations

import compileall
import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def compile_project() -> bool:
    print("[1/3] Compiling all .py files...")
    return compileall.compile_dir(str(ROOT), quiet=1)


def check_portfolio_data() -> bool:
    print("[2/3] Checking portfolio_data import...")
    target = ROOT / "portfolio_data.py"
    if not target.exists():
        print("[SKIP] portfolio_data.py not found.")
        return True
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    importlib.import_module("portfolio_data")
    print("[OK] portfolio_data imported.")
    return True


def run_tests() -> int:
    print("[3/3] Running tests...")
    tests_dir = ROOT / "tests"
    if not tests_dir.exists():
        print("[WARN] No tests folder found.")
        return 0

    loader = unittest.TestLoader()
    suite = loader.discover(str(tests_dir), pattern="test_*.py", top_level_dir=str(ROOT))
    if suite.countTestCases() == 0:
        print("[WARN] 0 tests collected in tests/.")
        return 0

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def main() -> int:
    if not compile_project():
        print("[FAIL] Compile error.")
        return 1
    if not check_portfolio_data():
        print("[FAIL] portfolio_data check failed.")
        return 1
    code = run_tests()
    print("[PASS] Done." if code == 0 else "[FAIL] Tests failed.")
    return code


if __name__ == "__main__":
    raise SystemExit(main())