"""Collect every text that is translated: tr("...") literals plus data shown through tr(variable)."""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "pcbooster"


def keys() -> set[str]:
    out: set[str] = set()
    for p in ROOT.rglob("*.py"):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "tr" and n.args:
                a = n.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    out.add(a.value)
    from pcbooster.core import insight
    from pcbooster.core.config import DEFAULT_PROFILE_INFO, load_known_hogs
    from pcbooster.ui.activity_page import LABELS
    from pcbooster.ui.dashboard_page import KIND
    from pcbooster.ui.processes_page import COLS
    out |= set(insight.WINDOWS.values()) | set(load_known_hogs().values())
    out |= set(DEFAULT_PROFILE_INFO) | {d for _, d in DEFAULT_PROFILE_INFO.values()}
    out |= {v[1] for v in LABELS.values()} | {v[0] for v in KIND.values()} | set(COLS)
    out |= {"Memory", "CPU", "GPU", "GPU memory", "Processes", "Window", "Last used"}
    return out


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT.parent))
    print(json.dumps(sorted(keys()), ensure_ascii=False, indent=0))
