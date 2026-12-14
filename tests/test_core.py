import time

from pcbooster.core import startup
from pcbooster.core.collector import ProcGroup
from pcbooster.core.config import Config
from pcbooster.core.gpu import aggregate
from pcbooster.core.protection import SELF_PID, name_rule, pid_rule
from pcbooster.core.suggest import MB, pick_suggestions

WIN = "c:\\windows\\"


def group(key="app.exe", **kw):
    g = ProcGroup(key=key, name=key, display=key, exe=f"C:\\Program Files\\X\\{key}", pids=[100],
                  stoppable_pids=[100])
    for k, v in kw.items():
        setattr(g, k, v)
    return g


# ---------------------------------------------------------------- protection
def test_system_and_security_are_protected():
    for n in ["csrss.exe", "svchost.exe", "explorer.exe", "dwm.exe", "lsass.exe"]:
        assert name_rule(n, WIN + "system32\\" + n, WIN)
    assert name_rule("MsMpEng.exe", "C:\\ProgramData\\Microsoft\\Windows Defender\\MsMpEng.exe", WIN) == \
        "Security software"


def test_windows_folder_is_protected_except_user_tools():
    assert name_rule("someservice.exe", WIN + "system32\\someservice.exe", WIN) == "Part of Windows"
    assert name_rule("notepad.exe", WIN + "system32\\notepad.exe", WIN) is None


def test_no_path_is_protected_and_normal_apps_are_not():
    assert name_rule("Registry", "", WIN)
    assert name_rule("discord.exe", "C:\\Users\\a\\AppData\\Local\\Discord\\Discord.exe", WIN) is None


def test_pid_rules():
    assert pid_rule(4, "me", "me")
    assert pid_rule(SELF_PID, "me", "me") == "PC Booster itself"
    assert pid_rule(1234, None, "PC\\me")
    assert pid_rule(1234, "NT AUTHORITY\\SYSTEM", "PC\\me")
    assert pid_rule(1234, "PC\\me", "PC\\me") is None


# ---------------------------------------------------------------- suggestions
def pick(groups, hogs=None, idle=30, since=None):
    now = time.time()
    return pick_suggestions(groups, now=now, tracking_since=since or now - 3600, idle_minutes=idle, hogs=hogs or {})


def test_background_hog_is_suggested_with_reasons():
    g = group("discord.exe", has_window=False, ram=600 * MB, stoppable_ram=600 * MB)
    out = pick([g], hogs={"discord.exe": "Chat app"})
    assert out == [g]
    assert "Chat app" in g.reasons
    assert any("background" in r for r in g.reasons)
    assert any("RAM" in r for r in g.reasons)


def test_foreground_protected_and_kept_are_never_suggested():
    big = dict(has_window=False, ram=900 * MB, stoppable_ram=900 * MB)
    fg = group("a.exe", is_foreground=True, **big)
    prot = group("b.exe", protected="Windows system process", **big)
    kept = group("c.exe", kept=True, **big)
    assert pick([fg, prot, kept], hogs={"a.exe": "x", "b.exe": "x", "c.exe": "x"}) == []


def test_recently_used_window_is_not_suggested():
    g = group("game.exe", has_window=True, last_used=time.time() - 60, ram=2000 * MB, stoppable_ram=2000 * MB)
    assert pick([g], hogs={"game.exe": "x"}) == []


def test_idle_window_is_suggested():
    g = group("editor.exe", has_window=True, last_used=time.time() - 3 * 3600, ram=800 * MB, stoppable_ram=800 * MB)
    assert pick([g]) == [g]
    assert any("Not used for" in r for r in g.reasons)


def test_small_unknown_background_process_is_ignored():
    g = group("tiny.exe", has_window=False, ram=10 * MB, stoppable_ram=10 * MB)
    assert pick([g]) == []


def test_suggestions_sorted_by_score_then_ram():
    a = group("a.exe", has_window=False, ram=300 * MB, stoppable_ram=300 * MB)
    b = group("b.exe", has_window=False, ram=900 * MB, stoppable_ram=900 * MB)
    assert [g.key for g in pick([a, b], hogs={"a.exe": "x", "b.exe": "x"})] == ["b.exe", "a.exe"]


# ---------------------------------------------------------------- gpu
def test_gpu_aggregate_uses_busiest_engine():
    util = {
        "pid_10_luid_0x0_0x1_phys_0_eng_0_engtype_3D": 30.0,
        "pid_10_luid_0x0_0x1_phys_0_eng_1_engtype_3D": 10.0,
        "pid_10_luid_0x0_0x1_phys_0_eng_5_engtype_VideoDecode": 20.0,
        "pid_20_luid_0x0_0x1_phys_0_eng_0_engtype_3D": 15.0,
    }
    mem = {"pid_10_luid_0x0_0x1_phys_0": 100, "pid_10_luid_0x0_0x2_phys_0": 50}
    total, per_pid, mem_pid = aggregate(util, mem)
    assert per_pid[10] == 40.0 and per_pid[20] == 15.0
    assert total == 55.0
    assert mem_pid[10] == 150


# ---------------------------------------------------------------- startup
def test_startup_flags():
    assert startup.is_enabled_flag(None)
    assert startup.is_enabled_flag(bytes([2]) + bytes(11))
    assert not startup.is_enabled_flag(bytes([3]) + bytes(11))
    assert not startup.is_enabled_flag(startup.make_flag(False))
    assert startup.is_enabled_flag(startup.make_flag(True))
    assert len(startup.make_flag(False)) == 12


def test_exe_from_command():
    assert startup.exe_from_command('"C:\\A B\\app.exe" --x') == "C:\\A B\\app.exe"
    assert startup.exe_from_command("C:\\Tools\\run.exe -silent") == "C:\\Tools\\run.exe"


# ---------------------------------------------------------------- config
def test_config_roundtrip(tmp_path):
    c = Config(tmp_path)
    assert "Gaming" in c.profiles
    c.set_keep("Discord.exe", True)
    c.set_profile("Work", ["Slack.exe", " teams.exe "])
    c.settings.alert_threshold = 70
    c.save()
    c2 = Config(tmp_path)
    assert c2.keep_set() == {"discord.exe"}
    assert c2.profiles["Work"] == ["slack.exe", "teams.exe"]
    assert c2.settings.alert_threshold == 70
    c2.rename_profile("Work", "Office")
    c2.delete_profile("Gaming")
    profiles = set(Config(tmp_path).profiles)
    assert "Office" in profiles and "Work" not in profiles
    assert "Gaming" not in profiles  # a deleted built-in profile does not come back


def test_builtin_profiles_present(tmp_path):
    from pcbooster.core.config import DEFAULT_PROFILES, profile_description
    c = Config(tmp_path)
    for name in ["Gaming", "Video editing", "Programming", "Streaming", "Office & study", "Battery saver"]:
        assert name in c.profiles and c.profiles[name] == DEFAULT_PROFILES[name]
        assert profile_description(name) != "Your own profile."
    # nothing protected or critical is in a built-in profile
    assert not any(p in {"explorer.exe", "obs64.exe", "code.exe"} for progs in DEFAULT_PROFILES.values() for p in progs)


def test_activity_log_roundtrip(tmp_path):
    from pcbooster.core.activity import ActivityLog
    log = ActivityLog(tmp_path)
    log.add("end", "Discord", "freed 586 MB")
    e = log.add("startup_off", "OneDrive", "", {"hive": "HKCU", "kind": "Run", "name": "OneDrive", "file_path": ""})
    assert e.can_undo
    log.mark_undone(e)
    again = ActivityLog(tmp_path)
    assert [x.name for x in again.entries] == ["Discord", "OneDrive"]
    assert again.entries[1].undone and not again.entries[1].can_undo


def test_top_users_explains_biggest():
    from types import SimpleNamespace as NS
    from pcbooster.core.insight import top_users
    mk = lambda key, **kw: NS(**{**dict(key=key, name=key, display=key, exe="", ram=0, cpu=0.0, gpu=0.0, gpu_mem=0,
                                       count=1, pids=[], has_window=False, is_foreground=False, protected=None,
                                       suggested=False), **kw})
    snap = NS(ram_total=8 * 2**30, gpu_available=True, groups=[
        mk("chrome.exe", ram=2 * 2**30, count=20, has_window=True),
        mk("msmpeng.exe", cpu=30.0, protected="security"),
        mk("game.exe", gpu=80.0, is_foreground=True, has_window=True),
        mk("system idle process", cpu=90.0)])
    tops = {t.kind: t for t in top_users(snap)}
    assert tops["memory"].group.key == "chrome.exe" and "25% of memory" in tops["memory"].value
    assert "tab" in tops["memory"].why
    assert tops["cpu"].group.key == "msmpeng.exe" and "won't end" in tops["cpu"].advice
    assert tops["gpu"].group.key == "game.exe" and "using" in tops["gpu"].advice
