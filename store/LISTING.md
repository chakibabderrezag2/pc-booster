# Microsoft Store listing (copy into Partner Center)

**App name:** PC Booster
**Category:** Utilities & tools
**Price:** Free
**Age rating (IARC questionnaire):** no violence, no user content, no communication, no purchases, no location → expected rating 3+ / Everyone

## Short description (≤ 100 characters)
See which programs use your memory, CPU and graphics card, and end the ones you're not using.

## Description
PC Booster shows what is running on your PC, what is using it the most, and why.

• Home shows the program that uses the most memory, CPU and graphics right now, explained in plain words, with what you can do about it.
• It suggests programs that run in the background or haven't been used for a while, like chat apps, launchers and cloud sync, and shows how much memory each one holds.
• Nothing ends until you click. Programs get a chance to close normally first, so you're asked before anything unsaved could be lost.
• Windows and security programs are protected and can't be ended.
• Boost profiles end a set of programs at once before gaming, video editing, programming, streaming or studying.
• The Activity page lists everything PC Booster changed.
• A tray icon can warn you when memory stays high.

PC Booster makes no network connections and collects no data.

## What's new in this version
Shows what is using your PC the most and why; new Windows 11 design; six Boost profiles; Activity history.

## Features (one per line, ≤ 200 characters each)
See memory, CPU and graphics use per program
Plain-language explanation of what is using your PC the most
Suggestions for background programs you aren't using
End programs safely, after you confirm
Windows and security programs are always protected
Boost profiles for gaming, editing, programming, streaming and study
Activity history of every change

## Keywords
task manager, memory, RAM, CPU, GPU, performance, background apps, end task

## Privacy policy URL
https://github.com/chakibabderrezag2/pc-booster/blob/main/PRIVACY.md

## Support / website
https://github.com/chakibabderrezag2/pc-booster

## Screenshots (1366×768 or larger, PNG)
`store/screenshots/en/` (1600×1000, taken on a clean GitHub runner by the msix-test workflow, so no personal paths or user names): Home, Processes with the details panel, Boost, Activity, Settings. French and Arabic sets are in `store/screenshots/fr/` and `store/screenshots/ar/`, listings in `LISTING.fr.md` and `LISTING.ar.md`.

## Wording to avoid (Store policy 10.1)
Don't promise a faster PC, fix-alls or percentages like "up to 80% faster". The app frees memory used by programs you aren't using, so say exactly that.

## Notes for certification (Partner Center → "Notes for certification")
PC Booster is a full-trust desktop app (runFullTrust). It lists running processes and, only after the user confirms, asks the selected programs to close, then ends them if they don't. Windows, security software and other users' processes are excluded. It makes no network connections. The Startup apps page is hidden in the Store version, and "Start with Windows" uses the StartupTask extension.
