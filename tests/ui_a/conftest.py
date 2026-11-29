import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for path in (HERE, HERE.parents[1]):  # mock modules and the repository root
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
