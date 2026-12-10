"""The browsers' tabs on a Mac, through AppleScript (osascript, part of macOS): read them, and replace one. Only browsers
already open are asked; none is ever started. The first time, macOS asks once whether lipa desk may control each browser.

Firefox can't be asked for its tabs this way, so it isn't covered.
"""
import subprocess
import sys

from .watch import Tab

CHROME_LIKE = ("Google Chrome", "Brave Browser", "Microsoft Edge", "Arc")
BROWSERS = ("Safari",) + CHROME_LIKE
NOT_ALLOWED = "-1743"  # osascript's error when macOS hasn't let lipa desk control that app
ALLOW = "Allow lipa desk to control {}: System Settings › Privacy & Security › Automation."

# AppleScript names ignore case: sep, not T, which would be the loop's t (a tab).
# Each prints whether the browser is in front, then a line per tab: window, place, active, address (tab-separated)
READ = {
    "chrome": '''set sep to character id 9
tell application "{name}"
  set fm to false
  try
    set fm to frontmost
  end try
  set out to (fm as text) & linefeed
  set wi to 0
  repeat with w in windows
    set wi to wi + 1
    try
      set aid to id of active tab of w
      set ti to 0
      repeat with t in tabs of w
        set ti to ti + 1
        set u to ""
        try
          set u to URL of t
        end try
        set out to out & wi & sep & ti & sep & ((id of t) = aid) & sep & u & linefeed
      end repeat
    end try
  end repeat
  return out
end tell''',
    "safari": '''set sep to character id 9
tell application "Safari"
  set fm to false
  try
    set fm to frontmost
  end try
  set out to (fm as text) & linefeed
  set wi to 0
  repeat with w in windows
    set wi to wi + 1
    try
      set ci to index of current tab of w
      set ti to 0
      repeat with t in tabs of w
        set ti to ti + 1
        set u to ""
        try
          set u to URL of t
        end try
        set out to out & wi & sep & ti & sep & (ti = ci) & sep & u & linefeed
      end repeat
    end try
  end repeat
  return out
end tell''',
}
REPLACE = '''tell application "{name}"
  set t to tab {index} of window {window}
  if URL of t is "{old}" then set URL of t to "{new}"
end tell'''


def quoted(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


class Mac:
    """The browsers on this Mac. run is subprocess.run (the tests give their own)."""

    def __init__(self, run=subprocess.run):
        self.run = run
        self.problems: "dict[str, str]" = {}  # Browsers macOS hasn't let it control, and what to do

    def osascript(self, script: str) -> "tuple[bool, str]":
        try:
            r = self.run(["osascript", "-e", script], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)
        return r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr)

    def open_browsers(self) -> "list[str]":
        try:
            r = self.run(["ps", "-axco", "comm="], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            return []
        names = {line.strip() for line in r.stdout.splitlines()}
        return [b for b in BROWSERS if b in names]

    def tabs(self) -> "list[Tab]":
        out = []
        for name in self.open_browsers():
            ok, text = self.osascript(READ["safari" if name == "Safari" else "chrome"].replace("{name}", name))
            if not ok:
                if NOT_ALLOWED in text:
                    self.problems[name] = ALLOW.format(name)
                continue
            self.problems.pop(name, None)
            out += parsed(name, text)
        return out

    def replace(self, tab: Tab, url: str) -> bool:
        ok, _ = self.osascript(REPLACE.format(name=tab.browser, index=tab.index, window=tab.window,
                                              old=quoted(tab.url), new=quoted(url)))
        return ok


def parsed(name: str, text: str) -> "list[Tab]":
    """What READ printed -> its tabs."""
    lines = text.splitlines()
    if not lines:
        return []
    front_app = lines[0].strip() == "true"
    tabs = []
    for line in lines[1:]:
        parts = line.split("\t", 3)
        if len(parts) != 4 or not parts[0].isdigit() or not parts[1].isdigit():
            continue
        window, index, active, url = int(parts[0]), int(parts[1]), parts[2] == "true", parts[3].strip()
        tabs.append(Tab(name, window, index, url, front_app and active and window == 1))
    return tabs


def here() -> "Mac | None":
    """This computer's browsers, where Focused can reach them (a Mac); None elsewhere, for now."""
    return Mac() if sys.platform == "darwin" else None
