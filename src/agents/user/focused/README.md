# Focused

Stops reels after ten, and long stays on addictive sites, so you stay on what matters. A user agent, off until you
switch it on in **Settings › Agents › Focused** (where you can change it too).

- **Addictive sites:** YouTube, Instagram, Facebook, LinkedIn and game sites (Poki, CrazyGames, Miniclip, Roblox, Y8, Friv).
  Every other tab is ignored. Its own (`ADDICTIVE` in `watch.py`) always count; you add more in its settings, and remove those.
  A site counts with www., m. and web., not its other subdomains: music.youtube.com plays on unless you add it.
- **Reels:** each swipe is a new reel. After 10, they're stopped.
- **Time:** 10 minutes in a row with an addictive site in front of you, and it's stopped.
- A stopped tab shows a calm page, and addictive sites rest for 5 minutes. Two minutes away starts the counts again.
- **Pause:** 15 minutes or 1 hour in its settings, or say "Pause focus for 15 minutes", "Focus back on".
- **Settings:** reels after any number you type (0: at once), or not counted; time after any number of minutes, or not counted; addictive sites of your own, added and removed.

## How it works

While it's on, every two seconds it asks the browsers that are already open (Safari, Chrome, Brave, Edge, Arc) for their
tabs' addresses, through AppleScript, part of macOS. Only addictive sites' are kept; the rest are dropped at once. It never
starts a browser and sends nothing anywhere. The calm page comes from lipa desk on your computer.

The first time, macOS asks once for each browser: "lipa desk wants to control Google Chrome". Click **OK**. If you clicked
Don't Allow, Focused says so, and you can turn it on in System Settings › Privacy & Security › Automation.

## Limits

- **Mac first.** Windows and Linux are coming (likely as a browser extension).
- **Firefox isn't covered:** it doesn't let other apps read its tabs.
- It goes by the page's address, so a reel playing inside the normal feed counts as time, not as a reel.
- It looks every two seconds, so a reel you swipe past faster may not be counted, and the last one plays for up to two
  seconds before it's replaced.
- Phone apps and desktop apps (the TikTok app) aren't covered.
- It's for keeping yourself honest: you can always pause it or switch it off.

## Files

`SKILL.md` its tools and examples · `rules.py` the voice rules · `watch.py` what it decides (pure, tested) ·
`browsers.py` the Mac's browsers · `tools.py` the agent · `ui/` its card, settings page, calm page (`tab.html`) and icon.
