"""The monthly refresh of the Data pages: collect new counts from iNaturalist, check them, commit them, put them on
the site. launchd starts it every morning (tools/install_monthly_refresh.py); on most days the month is already done
and it sends nothing. Each start is one run under the R8 iNaturalist pace (tools/inat.py): the month's 1,336 requests
take two mornings, as a run stops at 1,000. Anything that fails is tried again the next morning, with a macOS
notification; counts already collected are not fetched again.

Only the new count files are committed and deployed (deploy/deploy.sh --data), so unfinished work in this folder
never reaches the site. Counts that fail the checks stay in data/held/new/ until someone has looked at them.

Usage (from the repository folder): python3 -m tools.monthly_refresh
"""

import datetime
import os
import subprocess
import time
import traceback

from tools import counts, inat_county_counts, inat_dna_counts
from tools.paths import DATA, HELD, ROOT
from tools.throttle import RequestCap, Throttle

COLLECT = {counts.STATES: inat_dna_counts.main, counts.COUNTIES: inat_county_counts.main}
SITE = "https://gulfcoastfungi.com/"
PAGES = {counts.STATES: "data/", counts.COUNTIES: "data/counties/"}
BATCH = HELD / "refresh_started.txt"  # the date of a refresh begun and not yet on the site
PUBLISHED = HELD / "refresh_published.txt"  # the last month that reached the site, as 2026-12
TEST = ["docker", "compose", "exec", "-T", "web", "python", "manage.py", "test", "pages"]


class Stop(Exception):
    """Something a person should know about; the refresh tries again the next morning."""


def run(*command):
    """Run one command; a failure, a question it would ask (git's password) or 15 minutes without an end stops us."""
    env = os.environ | {"GIT_TERMINAL_PROMPT": "0"}
    r = subprocess.run(  # noqa: S603 (commands fixed here)
        command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False, timeout=900
    )
    if r.returncode:
        print(r.stdout, r.stderr, flush=True)
        raise Stop(f"{' '.join(command[:3])} failed")
    return r.stdout.strip()


def notify(message):
    print(message, flush=True)
    script = 'on run argv\ndisplay notification (item 1 of argv) with title "Gulf Coast Fungi counts"\nend run'
    subprocess.run(["/usr/bin/osascript", "-e", script, message], check=False)  # noqa: S603 (text passed as an argument)


def batch():
    """The date naming this refresh's files: today for a new one, or the date of one begun earlier and not finished,
    even last month. None when this month's counts are already on the site."""
    if BATCH.exists():
        return BATCH.read_text(encoding="utf-8").strip()
    today = datetime.date.today().isoformat()
    if PUBLISHED.exists() and PUBLISHED.read_text(encoding="utf-8").strip() == today[:7]:
        return None
    BATCH.parent.mkdir(exist_ok=True)
    BATCH.write_text(today + "\n", encoding="utf-8")
    return today


def collect(date):
    for kind, job in COLLECT.items():
        name = f"{kind}_{date}.csv"
        if not (DATA / name).exists() and not (counts.NEW / name).exists():
            job(date)


def accept(date):
    """Check the new files against the last published ones and move them to data/."""
    waiting = {k: p for k in COLLECT if (p := counts.NEW / f"{k}_{date}.csv").exists()}
    for kind, path in waiting.items():
        if (DATA / path.name).exists():
            raise Stop(f"{path.name} is already in data/")
        found = counts.problems(kind, counts.read(counts.files(kind)[-1]), counts.read(path))
        if found:
            print("\n".join(found), flush=True)
            raise Stop(f"{len(found)} counts look wrong, not published: {found[0]}")
    for path in waiting.values():
        path.rename(DATA / path.name)


def commit(date):
    """Commit and push the count files alone, and only when nothing else is waiting to be pushed."""
    names = [p.relative_to(ROOT).as_posix() for kind in COLLECT for p in counts.files(kind)]
    if run("git", "branch", "--show-current") != "main":
        raise Stop("the repository is not on main")
    run("git", "fetch", "origin", "main")
    if run("git", "rev-list", "HEAD..origin/main"):
        raise Stop("GitHub has commits this Mac does not")
    if set(run("git", "diff", "--name-only", "origin/main", "HEAD").split()) - set(names):
        raise Stop("other commits are waiting to be pushed")
    if run("git", "status", "--porcelain", "--", *names):
        run("git", "add", "--", *names)
        run("git", "commit", "-m", f"iNaturalist counts, {date} (monthly refresh)", "--", *names)
    run("git", "push", "origin", "main")


def wait_for(url, text, tries=10, sleep=time.sleep):
    """Wait until a page of our own site answers with that text in it."""
    site = Throttle()
    for _ in range(tries):
        try:
            if text in site.get_bytes(url).decode("utf-8"):
                return
        except OSError as e:
            print(e, flush=True)
        sleep(6)
    raise Stop(f"{url} does not answer with {text}")


def gulf_its(path):
    return sum(int(r["dna_its"]) for r in counts.read(path) if r["gulf"] == "True")


def refresh(date):
    wait_for(SITE, "Gulf Coast Fungi")  # a Mac that has just woken may not be on the network yet
    collect(date)
    accept(date)
    run(*TEST)
    commit(date)
    run("deploy/deploy.sh", "--data")
    for kind, page in PAGES.items():
        last_read = max(r["read_on"] for r in counts.read(DATA / f"{kind}_{date}.csv"))
        wait_for(SITE + page, f'"dateModified":"{last_read}"')
    PUBLISHED.write_text(date[:7] + "\n", encoding="utf-8")
    BATCH.unlink()
    before, now = (gulf_its(p) for p in counts.files(counts.STATES)[-2:])
    notify(f"New counts are on the site. Gulf states with ITS: {before:,} -> {now:,}")


def main():
    date = batch()
    if date is None:
        return
    print(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M}, counts of {date}", flush=True)
    try:
        refresh(date)
    except RequestCap as e:
        print(f"{e}. The rest is collected tomorrow.", flush=True)
    except (Exception, SystemExit) as e:  # unattended: whatever went wrong, say so
        traceback.print_exc()
        notify(f"Monthly refresh: {e or type(e).__name__}. It tries again tomorrow.")


if __name__ == "__main__":
    main()
