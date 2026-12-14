# Master Prompt: PC Booster

## Role
You are a senior Python / Windows desktop engineer and product designer building PC Booster, a Windows 11 desktop app for one home user who wants their PC to run as fast as possible.

## Goal
PC Booster shows everything running on the PC with live RAM, CPU and GPU use, works out which programs the user is probably not using, and explains why. The user stops them with one click, so RAM, CPU and GPU are freed for what they actually use. Windows and system processes are protected and can never be stopped.

## Users and main use cases
- A home or gaming PC user wants to see what eats their RAM/GPU so they can understand why the PC is slow.
- They want a list of "safe to stop" programs, each with a reason, so they can free resources without breaking Windows.
- They want to turn off startup apps so the PC boots faster and starts with more free RAM.
- They want a "Gaming" Boost profile so one click (plus a confirm) stops their usual background apps before playing.
- They want a tray alert when RAM stays high, so they can act without keeping the window open.

## Platforms
Windows 10/11 (64-bit) only.

## Features
### Must have (v1)
1. **Live system overview**: header gauges for total RAM %, CPU %, and GPU % (plus used / total GB), refreshed every 2 s. Done when: the numbers roughly match Task Manager.
2. **Process list**: running apps grouped by program (e.g. all `chrome.exe` together), with name, icon if available, RAM (MB), CPU %, GPU %, GPU memory, whether it has a visible window, and the last time it was in the foreground. Sortable, searchable. Done when: it lists the same programs as Task Manager's Processes tab and sorting by RAM works.
3. **Smart "Can be stopped" suggestions**: a score from these signals: no visible window, high RAM/CPU/GPU, not in the foreground for over 30 minutes (tracked while PC Booster runs), and a built-in list of known background hogs (updaters, launchers, helpers, telemetry, overlays). Each suggestion shows plain-English reasons and the estimated RAM it frees. Done when: background-only heavy apps show up with reasons, and the foreground app never does.
4. **Safe stop**: Stop (polite close first, then terminate after 5 s) for one program or a selection, always after a confirm. A protected list (system, Windows shell, drivers, security software, PC Booster itself, anything running as SYSTEM or another user) is never shown as stoppable, and the Stop button is disabled for it. Shows "Freed ~X MB" afterwards. Done when: stopping Notepad works, and `explorer.exe`, `csrss.exe`, `svchost.exe` and `MsMpEng.exe` cannot be stopped.
5. **Startup apps**: list startup entries (HKCU/HKLM `Run` keys and the user/common Startup folders) with enable/disable that uses Windows' own `StartupApproved` flags, the same way Task Manager does, so it can be undone. HKLM entries need admin; show a hint if not elevated. Done when: disabling an entry here shows it as disabled in Task Manager's Startup tab, and re-enabling restores it.
6. **Boost profiles**: create, edit and delete named profiles (a list of program names). "Apply" shows which of them are running and how much RAM they use, then stops them after a confirm. Ships with an editable "Gaming" profile. Done when: applying a profile with two running apps stops both after the confirm.
7. **Tray + alerts**: closing the window minimizes to the tray (Quit from the tray menu). When RAM stays above 85% (configurable) for 60 s, show a Windows notification with the top suggestions, at most once every 10 minutes. Never stops anything automatically. Done when: lowering the threshold in settings triggers a notification.
8. **"Always keep" list**: the user can mark any program as "keep", so it is never suggested. Done when: a kept program disappears from the suggestions.

### Later (not now)
- Windows services management
- Arabic / RTL, light theme
- History charts of RAM/GPU over time
- Automatic rules that stop apps without asking

## Screens / pages
- **Main window, sidebar navigation** with a header of RAM / CPU / GPU gauges always visible.
  - **Dashboard**: gauges, a "Suggestions" card list (program, reasons, RAM it frees, Stop button), and a "Stop all suggested" button with a confirm.
  - **Processes**: sortable, searchable table with a right-click menu (Stop, Keep, Add to profile, Open file location).
  - **Startup**: table of startup entries with on/off toggles, source (registry or folder) and publisher if available.
  - **Boost**: profile list, editor, and an Apply button.
  - **Settings**: alert threshold, refresh interval, idle minutes, start with Windows (on/off), keep list management.
- **Confirm dialog**: lists exactly what will be stopped and the estimated RAM freed.
- **Tray menu**: Open, Quick suggestions, Apply profile ▸, Quit.

## Data
- **Settings** (`%APPDATA%\PCBooster\settings.json`): threshold, intervals, idle minutes, start with Windows.
- **Keep list** (same file): program executable names.
- **Profiles** (`%APPDATA%\PCBooster\profiles.json`): `{name, programs: [exe names]}`.
- **Foreground history** (in memory only, plus `last_seen.json` for persistence): exe name → last time in the foreground.
- **Known hogs and protected lists**: JSON files shipped with the app (`data/known_hogs.json`, `data/protected.json`).

## Tech stack
- **Python 3.11** (installed on the PC): the user chose Python.
- **PySide6 (Qt 6)**: a modern dark UI, a fast table model for hundreds of rows, and built-in tray icon and notifications.
- **psutil**: processes, RAM, CPU, process tree, terminate/kill.
- **pywin32**: visible windows and foreground tracking (`win32gui`), per-process GPU via PDH counters (`GPU Engine`, `GPU Process Memory`), registry access, process icons.
- **pytest**: unit tests for the scoring, the protection rules and startup parsing.
- Project layout: `pcbooster/` package (`core/` logic without any UI, `ui/` Qt), `run.py`, `requirements.txt`, a `.venv` virtual environment.

## Skills
None installed: no catalog skill fits Python + PySide6 (decided with the user on 2026-12-14).

## Design direction
- Session 2 update: add tasteful motion, richer accent-based gradients, a few 3D-looking elements (painted, not real 3D), and English/French/Arabic with right-to-left layout for Arabic.
UPDATED 2026-12-14 (user): must look like a real, native Windows 11 utility, not AI-generated: Fluent-style dark surfaces (#202020/#2b2b2b), Windows accent color, Segoe Fluent Icons, no gradients or emoji, Task-Manager-like live graphs, more interactive (details pane, hover, click-through, animations).
Original: Dark gamer style: background `#0f1117`, cards `#181b24`, accent electric cyan `#22d3ee` with violet `#8b5cf6` for highlights, green / amber / red for gauge levels. Rounded cards (10 px), a Segoe UI Variable font, and circular gauges in the header. Smooth but light: no heavy animations. English only, left to right.

## Quality bar
- **Safety first**: never stop protected, system or other-user processes; always confirm; polite close before kill.
- **Performance**: PC Booster itself under ~150 MB RAM and under 2% CPU at idle; data collection runs on a worker thread so the UI never freezes.
- **Permissions**: runs without admin; features that need admin (HKLM startup, elevated processes) are shown as locked, with a "Restart as admin" button.
- **Errors**: access-denied and vanished processes are handled quietly, never crash the app.
- **Window**: minimum 1000×650, resizable, keyboard navigation in the tables.

## Out of scope
- Windows services, registry "cleaners", deleting files, driver or overclock tweaks
- Anything that changes system settings other than startup toggles
- Cloud, accounts, telemetry

## Assumptions
- GPU per-process data comes from Windows performance counters; if they are unavailable, the GPU columns show "n/a" and the app still works.
- "Not used" idle time is only known for the time PC Booster has been running; before that, the app relies on the window, resource and known-hog signals.
- Single user; settings stored locally in `%APPDATA%`.
- Packaged as a single `PCBooster.exe` (PyInstaller) and published (2026-12-14, user decision): public GitHub repo `pc-booster` + GitHub Release. MIT license (default chosen).

## Build plan
- [x] M1: project setup (venv, deps, package layout), dark main window with sidebar and live RAM/CPU/GPU header gauges
- [x] M2: process collector (grouped by program, RAM/CPU/GPU, windows, foreground tracking) + Processes page
- [x] M3: protection rules + safe stop + confirm dialog + "Freed X MB"
- [x] M4: suggestion scoring + Dashboard suggestions + keep list
- [x] M5: Startup page (read, enable/disable via StartupApproved)
- [x] M6: Boost profiles
- [x] M7: tray icon, high-RAM alerts, Settings page
- [x] M8: polish, tests, README, run.bat
- [x] M9: PyInstaller .exe, security scans (Bandit, pip-audit, Defender), publish to GitHub (v1.0.0), performance test of the published code
- [x] M10: code signing prep for SignPath Foundation (CI build on GitHub-hosted runner, version info, signing step, code signing policy)
- [x] M11: more Boost profiles (gaming, video editing, programming, streaming, office/study, battery saver)
- [x] M12: redesign to a native Windows 11 look (no gradients/emoji, Fluent icons, dark title bar, live sparkline tiles, details pane, in-app notifications) and more interactivity
- [x] M14 (user OK'd everything, 2026-12-14): GitHub CodeQL + Dependabot on; Activity log (every End task / startup change, JSON lines in %APPDATA%\PCBooster\activity.jsonl) with Undo for startup changes; PRIVACY.md (linked from README + Settings); VirusTotal hash lookup
- [x] M15: Microsoft Store build: MSIX built in GitHub Actions (makeappx from runner's Windows SDK), manifest with runFullTrust + StartupTask, Store build flag hides Startup apps page and uses StartupTask for autostart; Store listing text (no exaggerated claims); WACK if available on runner
- [x] M13: Microsoft Store feasibility (MSIX route) report

## Definition of done
- `run.bat` opens the app; the gauges match Task Manager within a few %.
- Suggestions show background apps with reasons; the foreground app and protected processes never appear.
- Stopping a test app (Notepad) works and frees RAM; system processes cannot be stopped.
- Toggling a startup entry is reflected in Task Manager's Startup tab.
- Applying a Boost profile stops its running apps after a confirm.
- The tray alert fires when the threshold is crossed.
- `pytest` passes.

- [x] M16 (session 2): Home card "Using your PC the most": top memory/CPU/GPU program, plain-language why (core/insight.py), advice; merged when one program tops several

- [x] M17 (session 2, user request): app gets motion, richer colors, English/French/Arabic (RTL), 3D look.
  - i18n: pcbooster/i18n.py tr("English", **kw), English text is the key; data/i18n/fr.json, ar.json; Qt qtbase translations; language in Settings (Auto/EN/FR/AR), applied on restart; RTL for Arabic; paths/commands stay LTR; test checks every tr() key exists in both files with same placeholders
  - Motion only on events (150-250 ms), none while idle; respect Windows "Animation effects" off; page change = snapshot of old page sliding/fading (mirrored in RTL)
  - 3D with QPainter only (no Qt3D): shaded memory ring gauge on Home, painted card shadows, hover lift
  - Colors: gradients from the system accent, text contrast >= 4.5:1, CPU/RAM/GPU colors unchanged
  - Keep CPU ~0.5% open / ~0.04% in tray. Release as 1.2.0.

## Status at end of session 1 (2026-12-14)
- Repo: https://github.com/chakibabderrezag2/pc-booster (public). Releases: v1.0.0 (unsigned .exe). v1.1.0 code is on main but NOT released yet.
- CI (.github/workflows/build.yml) passes: tests, Bandit, pip-audit, PyInstaller .exe, MSIX (.msix) build; SignPath step waits for repo variables.
- CodeQL default setup + Dependabot alerts/fixes enabled on the repo.
- Local venv: %USERPROFILE%\.venvs\pcbooster (project path was too long for a venv inside it). Local build dir: %USERPROFILE%\.venvs\pcb-build.
- This PC has Smart App Control ON: unsigned .exe and the winrt .pyd are blocked locally; run from source (run.bat / python run.py).
- User preferences: show a % progress table for every step; check usage at each milestone; stop at 80% of the 5-hour limit (or ~90% context) and continue next session; tell the user when weekly usage passes 50% (it was 36%).

## Next session: to do
1. ~~Tag and release v1.1.0~~ done (session 2, with the "Using your PC the most" card).
2. ~~Store listing text~~ done: store/LISTING.md (screenshots still needed, without personal paths).
3. Test the MSIX: msix-test workflow. Proven on v1.1.0: install, run, Startup page hidden, uninstall clean. Proven on the 7c4b114 build: --selftest packaged=true, StartupTask enable/disable works (after fixing WinRT await). Store screenshots come from that run (clean machine).
4. Optional VirusTotal hash lookup / upload (user gave OK).
5. User's own steps (see SIGNING_AND_STORE.md): GitHub 2FA, SignPath application, Microsoft Store developer account (check Algeria), then set repo variables STORE_IDENTITY_NAME / STORE_PUBLISHER / STORE_PUBLISHER_NAME from Partner Center.

## Status at end of session 2 (2026-12-14)
- Released v1.2.0 (exe + msix): EN/FR/AR with RTL, 3D memory gauge, gradients, page transitions, "Using your PC the most" card.
- msix-test proves on a clean machine: install, run, packaged=true, StartupTask on/off, Startup page hidden, clean uninstall.
- CPU with window open measured 0.6-1% (same range as before), ~113 MB RAM.

## Next session: to do
1. ~~Proofread French and Arabic~~ done in session 3 (24 FR / 37 AR fixes); a native speaker should still confirm.
2. ~~Store screenshots~~ done in session 3: store/screenshots/{en,fr,ar}/ (1600x1000, clean GitHub runner).
3. ~~Translate the Store listing~~ done: store/LISTING.fr.md, store/LISTING.ar.md.
4. VirusTotal (uploaded by the user, session 3): v1.2.0 PCBooster.exe (SHA-256 be4290890fdda8b12273300d057e13b2c241eaa377afbd0d5441a38d93ae5c6c) = 2/64. Microsoft: Trojan:Win32/Wacatac.B!ml (machine-learning heuristic, typical false positive for unsigned PyInstaller exes); SecureAge: Malicious. All others undetected. Microsoft false-positive report sent 2026-12-14, submission ID 50692fc2-bb60-4921-9a0c-ab43f3c3d218 (check https://www.microsoft.com/en-us/wdsi/submission/50692fc2-bb60-4921-9a0c-ab43f3c3d218, then Reanalyze on VirusTotal). SecureAge false-positive report sent 2026-12-14 via secureage.com contact form (General Enquiries; the FP form caps files at 30 MB, exe is 53 MB), with the VirusTotal link; done: build.yml now compiles the PyInstaller bootloader from source with waf (and --noupx), verified in build run 49403180836, takes effect from the next release; code signing (SignPath) and the Store MSIX should also help. https://www.virustotal.com/gui/file/be4290890fdda8b12273300d057e13b2c241eaa377afbd0d5441a38d93ae5c6c
7. ~~Follow-ups found in session 3 (app)~~ fixed: Arabic sizes kept left-to-right (Processes memory column, memory tile), sidebar width fits the longest label (French), Processes row selection works in RTL (Qt's selectRow selects nothing in right-to-left; now via the selection model, also fixes Home click-through in Arabic).
6. ~~Website in French and Arabic~~ done in session 3 (EN/FR/العربية switch, saved in localStorage, RTL for Arabic).
5. User's own steps: GitHub 2FA, SignPath application, Microsoft Store developer account (see SIGNING_AND_STORE.md).

## Status at end of session 3 (2026-12-14)
- Released v1.2.1 (exe + msix): FR/AR proofreading, Arabic LTR sizes, RTL row selection fix, French sidebar width, bootloader compiled from source. PCBooster.exe SHA-256 3be77cb27c9d002491e1f131c5a30aa6621777d2d15f9c778d30ada12fbafdfe (not yet on VirusTotal).
- Website: EN/FR/AR with a fully working multi-page demo (sample data).
- Store: screenshots in store/screenshots/{en,fr,ar}, listings LISTING(.fr/.ar).md.
- Waiting: Microsoft and SecureAge false-positive answers for v1.2.0.
- GitHub 2FA is on (authenticator app, GitHub Mobile, SMS). SignPath Foundation application submitted 2026-12-14 (honest reputation: new project, 0 stars, ~11 downloads, so it may be refused or deferred). When approved: add SIGNPATH_* variables/secret (SIGNING_AND_STORE.md step 3), then release v1.2.2.
- If SignPath declines: build reputation (stars, downloads, posts), reapply; meanwhile Microsoft Store account (removes warnings too).
- Microsoft Store developer account created 2026-12-14 (individual). Product reserved; identity in repo variables STORE_IDENTITY_NAME / STORE_PUBLISHER / STORE_PUBLISHER_NAME. The reserved name is "PCBoosterby" ("PC Booster" was taken); display name "PC Booster by Chakib" reserved and set as repo variable STORE_DISPLAY_NAME (manifest DisplayName comes from it). Must submit to the Store within 3 months (by 2027-03-14) or the names are released. Build 49411828548 verified: MSIX manifest has the Partner Center identity and DisplayName "PC Booster by Chakib" (copy in user Downloads as PCBooster-Store-1.2.1.msix). Store submission 1 sent for certification on 2026-12-15 (Store ID 9NX37WJXG3TP; free, all markets, IARC 3+, English listing, logos from store/logos, runFullTrust justification and certification notes given; publishes automatically when it passes). Next: wait for the certification email (usually 1-3 days); then add French and Arabic listings (store/LISTING.fr.md, LISTING.ar.md, screenshots fr/ar) in an update.
