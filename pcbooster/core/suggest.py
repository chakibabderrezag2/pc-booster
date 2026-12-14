"""Decide which programs are probably not being used and are worth stopping."""
from __future__ import annotations

MB = 1024 * 1024
SUGGEST_SCORE = 4


def fmt_bytes(n: float) -> str:
    if n >= 1024 * MB:
        return f"{n / (1024 * MB):.1f} GB"
    return f"{n / MB:.0f} MB"


def fmt_minutes(m: float) -> str:
    m = int(m)
    if m < 60:
        return f"{m} min"
    h, mm = divmod(m, 60)
    return f"{h} h {mm} min" if mm else f"{h} h"


def score_group(g, *, now: float, tracking_since: float, idle_minutes: int, hog_reason: str | None):
    """Return (score, reasons). g is a ProcGroup-like object (see collector.ProcGroup)."""
    reasons: list[str] = []
    score = 0
    if hog_reason:
        score += 3
        reasons.append(hog_reason)
    if not g.has_window:
        score += 2
        reasons.append("Runs in the background (no open window)")
    else:
        last = g.last_used if g.last_used is not None else tracking_since
        idle = (now - last) / 60
        if idle < idle_minutes:
            return 0, []  # it has a window and was used recently: the user needs it
        score += 2
        if g.last_used is None:
            reasons.append(f"Not used since PC Booster started ({fmt_minutes(idle)})")
        else:
            reasons.append(f"Not used for {fmt_minutes(idle)}")
    if g.stoppable_ram >= 500 * MB:
        score += 2
        reasons.append(f"Uses {fmt_bytes(g.stoppable_ram)} of RAM")
    elif g.stoppable_ram >= 200 * MB:
        score += 1
        reasons.append(f"Uses {fmt_bytes(g.stoppable_ram)} of RAM")
    if g.cpu >= 5:
        score += 1
        reasons.append(f"Uses {g.cpu:.0f}% CPU")
    if g.gpu >= 5:
        score += 2
        reasons.append(f"Uses {g.gpu:.0f}% GPU")
    if g.gpu_mem >= 300 * MB:
        score += 1
        reasons.append(f"Holds {fmt_bytes(g.gpu_mem)} of GPU memory")
    return score, reasons


def is_candidate(g) -> bool:
    """Only programs that may be stopped and are not in use right now."""
    return not g.protected and not g.kept and not g.is_foreground and bool(g.stoppable_pids)


def pick_suggestions(groups, *, now, tracking_since, idle_minutes, hogs: dict[str, str]):
    out = []
    for g in groups:
        g.score, g.reasons, g.suggested = 0, [], False
        if not is_candidate(g):
            continue
        hog = hogs.get(g.key)
        g.score, g.reasons = score_group(g, now=now, tracking_since=tracking_since,
                                         idle_minutes=idle_minutes, hog_reason=hog)
        # Tiny programs are not worth stopping unless they are a known background hog.
        big_enough = g.stoppable_ram >= 50 * MB or g.gpu >= 5 or hog
        if g.score >= SUGGEST_SCORE and big_enough:
            g.suggested = True
            out.append(g)
    out.sort(key=lambda g: (g.score, g.stoppable_ram), reverse=True)
    return out
