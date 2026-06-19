# Windows packaging path

Order matters: **finish the Gmail connection test first** (BUILD_STATUS → "needs your Google
Cloud configuration"). Only package once a real Connect-Gmail + read works. Packaging a broken
auth flow just makes a polished broken app.

## Step 1 — build the GUI exe (PyInstaller)

```powershell
cd C:\Users\User\Desktop\bedvibe_mail_bridge
.venv\Scripts\activate
pip install pyinstaller
pyinstaller packaging/bedvibe_mail_bridge.spec
# -> dist\BedVibeMailBridge\BedVibeMailBridge.exe
```

This bundles `app_config.json` (your Desktop client_id) so end users never see a key.

## Step 2 — build the MCP bridge exe

AI clients launch the bridge as its own process, so ship a small console exe:

```powershell
pyinstaller --onefile --name bedvibe-mail-bridge-mcp --console run_mcp.py
# -> dist\bedvibe-mail-bridge-mcp.exe
```

**Code change needed for the frozen build:** in `core/clients.py`, `mcp_command()` currently
returns `(python, [run_mcp.py])` for source runs. When frozen, it should instead point AI clients
at `bedvibe-mail-bridge-mcp.exe`. Add a `sys.frozen` branch before shipping:

```python
import sys, os
if getattr(sys, "frozen", False):
    exe = os.path.join(os.path.dirname(sys.executable), "bedvibe-mail-bridge-mcp.exe")
    return exe, []
```

(Left as source-run for V0.1 on purpose — see BUILD_STATUS.)

## Step 3 — installer (Inno Setup)

Wrap `dist\BedVibeMailBridge\` + the MCP exe into a single setup:

- Install to `%LOCALAPPDATA%\Programs\BedVibe Mail Bridge\`.
- Start-menu + optional desktop shortcut to `BedVibeMailBridge.exe`.
- Do **not** install anything into Git, system services, or other apps' folders.
- Uninstaller removes program files only; the user's `%APPDATA%\BedVibeMailBridge\` data/token
  stays unless they tick "also remove my data".

A minimal `bedvibe_mail_bridge.iss` is the next artifact once Step 1–2 verify on this machine.

## Step 4 — code signing (before wide distribution)

Unsigned exes trigger SmartScreen. Acquire an Authenticode (preferably EV) certificate and
`signtool sign /fd sha256 /tr <timestamp> ...` both exes and the installer.

## Reminder

A native installer does **not** remove the Google **verification / CASA** requirement for restricted
scopes. Distribution to the public still needs that, regardless of packaging.
