# Code signing and Microsoft Store: what's ready and what you do

## 1. Free code signing (SignPath Foundation)

**Already done in the repo**
- MIT license (OSI-approved), no proprietary code
- Released already (v1.0.0, v1.1.0) in the form to sign: `PCBooster.exe`
- Built by GitHub Actions on GitHub-hosted runners (`.github/workflows/build.yml`), with tests and security scans
- Product name "PC Booster" and version are embedded in the .exe (`build.py`)
- README has the "Code signing policy" section, team roles, and the privacy statement
- The signing step is in the workflow and switches on by itself once the settings below exist

**You do (in this order)**
1. ~~Turn on **two-factor authentication** on GitHub~~ done.
2. ~~Apply at **https://signpath.org/apply**~~ submitted 2026-12-14; waiting for SignPath's answer. Suggested answers:
   - Project name: PC Booster
   - Repository: https://github.com/chakibabderrezag2/pc-booster
   - License: MIT
   - Description: Windows app that shows which programs use RAM, CPU and GPU, suggests ones not in use, and ends them safely after the user confirms. It never touches system or security processes and makes no network connections.
   - Build system: GitHub Actions on GitHub-hosted runners
   - Artifact: single `PCBooster.exe` (PyInstaller), inside the artifact zip
   - Team: chakibabderrezag2 (author, reviewer, approver)
3. When approved, add these in GitHub → repo → Settings → Secrets and variables → Actions:
   - Variables: `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_SIGNING_POLICY_SLUG`
   - Secret: `SIGNPATH_API_TOKEN`
   - In SignPath, set the artifact configuration root to `<zip-file>` containing `PCBooster.exe`.
4. Make a new release tag (for example `v1.2.2`). The workflow builds the .exe, SignPath asks you to approve, and the signed .exe is attached to the release.

## 2. Microsoft Store

| Question | Answer |
|---|---|
| Cost | Free for individual developers (ID and selfie verification) |
| Algeria | Not listed on Microsoft's pages. Check during sign-up at https://storedeveloper.microsoft.com |
| Upload the .exe as it is? | Only if it is code-signed by a trusted CA and hosted at a fixed HTTPS URL with a silent installer. Not possible yet. |
| **MSIX package** | **The Store signs it for free.** This is the best route, and it also fixes Smart App Control. |
| Catch with MSIX | Writes to your user registry are redirected into the app's private copy, so the **Startup apps switches would not affect real startup** inside the Store version. "Start with Windows" must use the Store's StartupTask. |
| Store rules to respect | No misleading performance claims (10.1.1); ask before changing Windows settings (10.2.8); a privacy policy URL is required (10.5.1); clean uninstall (10.2.7) |

**Verdict:** yes, it can likely go on the Store as an MSIX, but it needs a Store build: package as MSIX, use StartupTask for "start with Windows", and either hide the Startup page or apply for the special `unvirtualizedResources` capability. Microsoft must approve that capability, and that isn't guaranteed. Ending processes is not banned by the policies I read, but the Store team reviews apps like this by hand.
