# PC Booster

**Website and live demo: https://chakibabderrezag2.github.io/pc-booster/**

A Windows 10/11 app that shows everything running on your PC, tells you which programs you're probably not using (and why), and stops them with one click to free RAM, CPU and GPU.

## Download

Get **PCBooster.exe** from the [latest release](https://github.com/chakibabderrezag2/pc-booster/releases/latest). It's one file and needs no install. Windows may show a SmartScreen warning because the file is not code-signed; click *More info → Run anyway*.

> **"An Application Control policy has blocked this file"?** That is Windows 11 **Smart App Control**, which blocks every program without a code-signing certificate. The .exe is not signed yet, so on PCs with Smart App Control on, use the source version below (`run.bat`). Python itself is signed, so it runs.

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org) *(application pending; until approved, release builds are unsigned)*.

- Every release is built from this repository's source by [GitHub Actions](.github/workflows/build.yml) on GitHub-hosted runners, then signed only after manual approval.
- Team roles:
  - Committers and reviewers: [chakibabderrezag2](https://github.com/chakibabderrezag2)
  - Approvers: [chakibabderrezag2](https://github.com/chakibabderrezag2)
- Privacy ([full privacy policy](PRIVACY.md)): This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## Start from source

From the source code, double-click **`run.bat`**. The first time, it creates a Python environment in `%USERPROFILE%\.venvs\pcbooster` and installs the packages it needs, which takes about a minute. Python 3.10 or newer must be installed.

Developer start:

```powershell
& "$env:USERPROFILE\.venvs\pcbooster\Scripts\python.exe" run.py
```

Options: `--minimized` starts in the tray.

## What it does

| Page | What you get |
|---|---|
| **Languages** | English, Français and العربية (Arabic, right-to-left). Settings > Language, or follows Windows. |
| **Home** | Live CPU / Memory / GPU graphs (click one to sort programs by it), **"Using your PC the most"**: the program using the most memory, CPU and GPU right now, why it's heavy in plain words, and what you can do about it, "Free up ~X GB" and a list of programs that can be stopped, each with its reasons (no window, heavy RAM/GPU, not used for 45 min, known background app). Tick the ones you want and **End selected**, or End task / Keep one at a time. |
| **Processes** | Every running program, grouped (all Chrome processes as one row): RAM, CPU, GPU, GPU memory, window, last used, status. Sort, search, click one for a details panel; right-click to End task / Always keep / Add to a Boost profile / Open file location. |
| **Startup** | Programs that start with Windows, with on/off switches. Uses the same switch as Task Manager, so it is reversible. Entries for all users need admin ("Restart as admin"). |
| **Boost** | Ready-made profiles: **Gaming, Video editing, Programming, Streaming, Office & study, Battery saver**, each ending the programs that get in the way of that task (editable; add your own). |
| **Settings** | RAM alert threshold, refresh speed, "not used" time, start with Windows, the "Always keep" list. |

Closing the window keeps PC Booster in the **tray**. It sends a notification when RAM stays above 85% (configurable) for a minute. Right-click the tray icon to Quit.

## Safety

- Nothing is stopped without your click and a confirm.
- Never stoppable: Windows system processes, anything in the Windows folder (except tools such as Notepad), security software, shared runtimes (WebView2, Python, Node, Java), processes of SYSTEM or other users, and PC Booster itself. Rules: `pcbooster/data/protected.json`.
- Programs with windows are asked to close first. If one stays open (for example a "save changes?" prompt), it is left running and you are asked before forcing it.
- Known background programs and their reasons: `pcbooster/data/known_hogs.json` (edit freely).

## Data

Settings, profiles and "last used" times are in `%APPDATA%\PCBooster\`.

## Tests

```powershell
& "$env:USERPROFILE\.venvs\pcbooster\Scripts\python.exe" -m pytest -q tests
```

## Notes

- "Not used for X min" is tracked while PC Booster runs; before that it relies on the window, resource and known-app signals.
- GPU per program comes from Windows performance counters (same as Task Manager); if they are missing the GPU gauge shows "n/a".
- PC Booster itself: about 100 MB RAM and under 1% CPU.

## Security checks

- Bandit (Python security linter): 0 issues
- pip-audit (known vulnerabilities in dependencies): none found
- Microsoft Defender scan of PCBooster.exe: no threats
- The SHA-256 of the .exe is listed in the release notes.

## Build the .exe

```powershell
& "$env:USERPROFILE\.venvs\pcbooster\Scripts\python.exe" build.py
```

GitHub Actions does the same on every push and attaches the .exe to releases tagged `v*`.
