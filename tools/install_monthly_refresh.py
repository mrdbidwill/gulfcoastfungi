"""Install (or reinstall, after the repository folder moves) the launchd job that runs tools/monthly_refresh.py every
morning at 5:10, or when the Mac next wakes. Log: ~/Library/Logs/gulfcoastfungi_refresh.log

Usage (from the repository folder): /opt/homebrew/opt/python@3.13/bin/python3.13 -m tools.install_monthly_refresh
"""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

from tools.paths import ROOT

LAUNCHCTL = "/bin/launchctl"
LABEL = "com.wrj.gulfcoastfungi-refresh"
LOG = str(Path.home() / "Library/Logs/gulfcoastfungi_refresh.log")
JOB = {
    "Label": LABEL,
    # caffeinate keeps the Mac from sleeping while the job runs
    "ProgramArguments": ["/usr/bin/caffeinate", "-i", sys.executable, "-u", "-m", "tools.monthly_refresh"],
    "WorkingDirectory": str(ROOT),
    "EnvironmentVariables": {
        "LANG": "en_US.UTF-8",
        "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
    },
    "StartCalendarInterval": {"Hour": 5, "Minute": 10},
    "StandardOutPath": LOG,
    "StandardErrorPath": LOG,
}


def main():
    plist = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
    plist.write_bytes(plistlib.dumps(JOB))
    domain = f"gui/{os.getuid()}"
    subprocess.run([LAUNCHCTL, "bootout", f"{domain}/{LABEL}"], check=False, capture_output=True)  # noqa: S603 (fixed command)
    subprocess.run([LAUNCHCTL, "bootstrap", domain, str(plist)], check=True)  # noqa: S603 (fixed command)
    print("installed", plist)


if __name__ == "__main__":
    main()
