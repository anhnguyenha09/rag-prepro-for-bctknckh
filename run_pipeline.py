"""
run_pipeline.py
───────────────────────────────────────────
Chạy toàn bộ pipeline theo thứ tự:
  level0  →  level1  →  level2

Dùng khi muốn chạy cả 3 bước 1 lần.
"""

import subprocess
import sys
from pathlib import Path

SCRIPTS = ["level0.py", "level1.py", "level2.py"]

def main():
    root = Path(__file__).parent
    for script in SCRIPTS:
        print(f"\n{'#'*60}")
        print(f"#  Chạy: {script}")
        print(f"{'#'*60}\n")
        result = subprocess.run(
            [sys.executable, str(root / script)],
            cwd=str(root),
        )
        if result.returncode != 0:
            print(f"\n[ABORT] {script} kết thúc với mã lỗi {result.returncode}. Dừng pipeline.")
            sys.exit(result.returncode)

    print("\n" + "=" * 60)
    print("  Pipeline hoàn thành cả 3 bước!")
    print("=" * 60)

if __name__ == "__main__":
    main()