"""Settings, keep list and Boost profiles, stored as JSON in %APPDATA%\\PCBooster."""
from __future__ import annotations

from ..i18n import tr

import json
import os
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def app_dir() -> Path:
    base = os.environ.get("PCBOOSTER_HOME") or os.path.join(os.environ.get("APPDATA", str(Path.home())), "PCBooster")
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_json(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


_CHAT = ["discord.exe", "teams.exe", "ms-teams.exe", "slack.exe", "skype.exe", "whatsapp.exe", "telegram.exe", "zoom.exe"]
_BROWSERS = ["chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe", "vivaldi.exe"]
_LAUNCHERS = ["steam.exe", "steamwebhelper.exe", "epicgameslauncher.exe", "epicwebhelper.exe", "eadesktop.exe",
              "battle.net.exe", "upc.exe", "ubisoftconnect.exe", "goggalaxy.exe", "riotclientservices.exe"]
_OVERLAYS = ["overwolf.exe", "nvidia share.exe", "gamebar.exe", "gamebarftserver.exe"]
_SYNC = ["onedrive.exe", "dropbox.exe", "googledrivefs.exe", "iclouddrive.exe"]
_HELPERS = ["phoneexperiencehost.exe", "widgets.exe", "widgetservice.exe", "creative cloud.exe",
            "adobe desktop service.exe", "ccxprocess.exe", "adobearm.exe", "jusched.exe", "googleupdate.exe",
            "microsoftedgeupdate.exe"]
_RGB = ["icue.exe", "lghub.exe", "lghub_agent.exe", "razer synapse 3.exe", "armourycrate.usersessionhelper.exe"]
_WALLPAPER = ["wallpaper64.exe", "wallpaper32.exe", "lively.exe"]

# name -> (programs to stop, description). Users can edit or delete any of them.
DEFAULT_PROFILE_INFO: dict[str, tuple[list[str], str]] = {
    "Gaming": (_BROWSERS + _SYNC + _HELPERS + ["teams.exe", "ms-teams.exe", "slack.exe", "skype.exe"] + _WALLPAPER,
               "Frees RAM and GPU for games. Keeps Discord and your game launchers."),
    "Video editing": (_CHAT + _LAUNCHERS + _OVERLAYS + _SYNC + _HELPERS + _WALLPAPER,
                      "Gives Premiere, DaVinci or CapCut the most RAM and GPU, and stops cloud sync from slowing renders."),
    "Programming": (_LAUNCHERS + _OVERLAYS + _HELPERS + _WALLPAPER + _RGB + ["spotify.exe"],
                    "Keeps your browser, editor and chat; stops game launchers, overlays and background helpers."),
    "Streaming": (_SYNC + _HELPERS + _WALLPAPER + ["teams.exe", "ms-teams.exe", "slack.exe", "skype.exe", "zoom.exe"],
                  "Leaves OBS, your game and Discord alone; stops apps that cause stutter or notifications."),
    "Office & study": (_LAUNCHERS + _OVERLAYS + _WALLPAPER + _RGB + ["discord.exe", "spotify.exe", "steamwebhelper.exe"],
                       "Fewer distractions: stops games, launchers and chat apps while you work."),
    "Battery saver": (_LAUNCHERS + _OVERLAYS + _WALLPAPER + _RGB + _SYNC + _HELPERS + ["spotify.exe"],
                      "For laptops on battery: stops everything running in the background that you don't need."),
}
DEFAULT_PROFILES = {k: sorted(set(v[0])) for k, v in DEFAULT_PROFILE_INFO.items()}


def profile_description(name: str) -> str:
    info = DEFAULT_PROFILE_INFO.get(name)
    return tr(info[1]) if info else tr("Your own profile.")


@dataclass
class Settings:
    alert_threshold: int = 85          # RAM % that triggers the tray alert
    alert_seconds: int = 60            # RAM must stay above threshold this long
    alert_cooldown_min: int = 10       # at most one alert per this many minutes
    alerts_enabled: bool = True
    refresh_seconds: int = 2
    idle_minutes: int = 30             # "not used for" threshold
    start_with_windows: bool = False
    keep: list[str] = field(default_factory=list)  # exe names never suggested
    defaults_offered: list[str] = field(default_factory=list)  # built-in profiles already added once
    language: str = "auto"            # auto | en | fr | ar (applied on restart)


class Config:
    """Thread-safe holder for settings + profiles. The collector thread only reads."""

    def __init__(self, home: Path | None = None):
        self.home = home or app_dir()
        self._lock = threading.RLock()
        raw = load_json(self.home / "settings.json", {})
        known = {k: v for k, v in raw.items() if k in Settings.__dataclass_fields__}
        self.settings = Settings(**known)
        self.settings.keep = sorted({k.lower() for k in self.settings.keep})
        self.profiles: dict[str, list[str]] = load_json(self.home / "profiles.json", None) or {}
        # add each built-in profile once (a profile the user deleted does not come back)
        new = [n for n in DEFAULT_PROFILES if n not in self.settings.defaults_offered]
        for n in new:
            self.profiles.setdefault(n, list(DEFAULT_PROFILES[n]))
        if new:
            self.settings.defaults_offered = sorted(set(self.settings.defaults_offered) | set(new))
            self.save()
            self.save_profiles()

    # settings
    def save(self) -> None:
        with self._lock:
            save_json(self.home / "settings.json", asdict(self.settings))

    def keep_set(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self.settings.keep)

    def set_keep(self, name: str, keep: bool) -> None:
        name = name.lower()
        with self._lock:
            s = set(self.settings.keep)
            s.add(name) if keep else s.discard(name)
            self.settings.keep = sorted(s)
        self.save()

    # profiles
    def save_profiles(self) -> None:
        with self._lock:
            save_json(self.home / "profiles.json", self.profiles)

    def set_profile(self, name: str, programs: list[str]) -> None:
        with self._lock:
            self.profiles[name] = sorted({p.lower().strip() for p in programs if p.strip()})
        self.save_profiles()

    def delete_profile(self, name: str) -> None:
        with self._lock:
            self.profiles.pop(name, None)
        self.save_profiles()

    def rename_profile(self, old: str, new: str) -> None:
        with self._lock:
            if old in self.profiles and new and new not in self.profiles:
                self.profiles[new] = self.profiles.pop(old)
        self.save_profiles()


def load_protected() -> dict:
    return load_json(DATA_DIR / "protected.json", {})


def load_known_hogs() -> dict[str, str]:
    d = load_json(DATA_DIR / "known_hogs.json", {})
    return {k.lower(): v for k, v in d.items() if not k.startswith("_")}
