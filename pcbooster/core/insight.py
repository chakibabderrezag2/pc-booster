"""'What is using my PC the most, and why': the top program for memory, CPU and GPU, explained in plain words."""
from __future__ import annotations

from ..i18n import tr

import os
from dataclasses import dataclass

from .suggest import fmt_bytes

BROWSERS = {"chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe", "opera_gx.exe", "vivaldi.exe",
            "arc.exe", "zen.exe"}
WEB_APPS = {"discord.exe", "teams.exe", "ms-teams.exe", "slack.exe", "whatsapp.exe", "whatsapp.root.exe",
            "spotify.exe", "claude.exe", "codex.exe", "chatgpt.exe", "notion.exe", "figma.exe", "obsidian.exe",
            "steamwebhelper.exe", "epicwebhelper.exe", "msedgewebview2.exe", "telegram.exe", "signal.exe"}
EDITORS = {"code.exe", "cursor.exe", "devenv.exe", "idea64.exe", "pycharm64.exe", "webstorm64.exe", "clion64.exe",
           "rider64.exe", "studio64.exe", "matlab.exe", "eclipse.exe", "sublime_text.exe", "windsurf.exe"}
MEDIA = {"adobe premiere pro.exe", "afterfx.exe", "photoshop.exe", "resolve.exe", "obs64.exe", "blender.exe",
         "vegas.exe", "capcut.exe", "illustrator.exe", "lightroom.exe", "davinci resolve.exe", "handbrake.exe"}
LAUNCHERS = {"steam.exe", "epicgameslauncher.exe", "eadesktop.exe", "battle.net.exe", "riotclientservices.exe",
             "upc.exe", "goggalaxy.exe"}
WINDOWS = {
    "memory compression": "Windows squeezes data in memory when RAM is nearly full. When this is large, your PC "
                          "needs more free memory: ending other programs shrinks it.",
    "msmpeng.exe": "Windows Security is scanning files. This is normal and usually stops after a few minutes.",
    "dwm.exe": "Windows uses this to draw every window on screen. It uses more with high resolutions, several "
               "monitors or many open windows.",
    "svchost.exe": "Windows background services (updates, networking, audio and more), grouped together.",
    "searchindexer.exe": "Windows Search is indexing your files so searches are fast. It slows down once it's done.",
    "system": "The Windows core: drivers and disk activity. High values usually mean heavy disk or driver work.",
    "explorer.exe": "The Windows desktop, taskbar and File Explorer.",
    "tiworker.exe": "Windows Update is installing updates. Let it finish.",
    "msedgewebview2.exe": "A shared web engine that other apps use to show their screens. It goes away when "
                          "those apps close.",
}


@dataclass
class TopUser:
    kind: str        # "memory" | "cpu" | "gpu"
    group: object    # ProcGroup
    value: str       # e.g. "1.9 GB · 24% of memory"
    why: str         # plain-language explanation
    advice: str      # what the user can do


def _why(g, kind: str) -> str:
    k = g.key
    if k in WINDOWS:
        return tr(WINDOWS[k])
    procs = " " + tr("It is running as {n} processes.", n=g.count) if g.count > 3 else ""
    if k in BROWSERS:
        if kind == "gpu":
            return tr("Videos, animations and web games in your tabs use the graphics card.") + procs
        return tr("Web browsers run every tab, video and extension as its own process, so many open tabs add up.") + procs
    if k in WEB_APPS:
        return tr("This app is built on a web browser engine, so it uses as much memory as a browser, even when "
                  "it's only in the background.") + procs
    if k in EDITORS:
        return tr("Code editors keep your project indexed and run language tools in the background.") + procs
    if k in MEDIA:
        return tr("Video and photo apps load frames, effects and previews into memory and the graphics card.")
    if k in LAUNCHERS:
        return tr("Game launchers keep a built-in store and updater running even when no game is open.")
    if kind == "gpu" and g.is_foreground:
        return tr("It's the app on screen right now, and it's drawing graphics (a game, video or 3D).")
    if g.is_foreground:
        return tr("It's the app you're using right now, so this is expected.")
    if not g.has_window:
        return tr("It runs in the background with no window open.") + procs
    return tr("It's open on your desktop.") + procs


def _advice(g, hogs: dict[str, str]) -> str:
    if g.protected:
        return tr("Part of Windows or your security software, so PC Booster won't end it.")
    if g.is_foreground:
        return tr("You're using it now. Close tabs or files you don't need to bring it down.")
    if g.key in BROWSERS and g.has_window:
        return tr("Closing tabs you don't need (especially video and web apps) frees most of this.")
    if g.suggested:
        return tr("PC Booster suggests ending it. It's in the list below.")
    if g.key in hogs:
        return tr(hogs[g.key]) + ". " + tr("You can end it if you don't need it.")
    return tr("You can end it if you're not using it.")


def top_users(snap, hogs: dict[str, str] | None = None) -> list[TopUser]:
    hogs = hogs or {}
    me = os.getpid()
    groups = [g for g in snap.groups if g.key not in ("system idle process", "idle") and me not in g.pids]
    out: list[TopUser] = []
    if groups:
        g = max(groups, key=lambda x: x.ram)
        share = g.ram / snap.ram_total * 100 if snap.ram_total else 0
        out.append(TopUser("memory", g, tr("{size} · {n}% of memory", size=fmt_bytes(g.ram), n=f"{share:.0f}"), _why(g, "memory"),
                           _advice(g, hogs)))
        g = max(groups, key=lambda x: x.cpu)
        if g.cpu >= 1:
            out.append(TopUser("cpu", g, tr("{n}% CPU", n=f"{g.cpu:.0f}"), _why(g, "cpu"), _advice(g, hogs)))
        if snap.gpu_available:
            g = max(groups, key=lambda x: (x.gpu, x.gpu_mem))
            if g.gpu >= 1 or g.gpu_mem >= 100 * 2**20:
                v = tr("{n}% GPU", n=f"{g.gpu:.0f}") + (" · " + tr("{size} video memory", size=fmt_bytes(g.gpu_mem)) if g.gpu_mem else "")
                out.append(TopUser("gpu", g, v, _why(g, "gpu"), _advice(g, hogs)))
    return out


def merged(tops: list[TopUser]) -> list[list[TopUser]]:
    """Group the results by program, so a program that tops several categories is shown once."""
    by: dict[str, list[TopUser]] = {}
    for t in tops:
        by.setdefault(t.group.key, []).append(t)
    return list(by.values())
