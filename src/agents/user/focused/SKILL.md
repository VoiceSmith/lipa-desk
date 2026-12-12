---
name: focused
version: 0.3.0
title: Stay focused
icon: 🎯
kind: user
starts: off
description: Stops reels after ten, and long stays on addictive sites like YouTube, Instagram and Facebook, so you stay on what matters.
---

# Focused

The Focused agent. A user agent: off until you switch it on in Settings › Agents. It needs no internet (no `network`) and no model.

While it is on, every two seconds it looks at the tabs open in your browsers, on this computer. Only addictive sites count
(YouTube, Instagram, Facebook, LinkedIn, game sites); every other tab is ignored.

- **Reels:** each swipe is a new reel. After 10, they're stopped.
- **Time:** 10 minutes in a row on an addictive site, and it's stopped.

A stopped tab shows a calm page, and addictive sites rest for 5 minutes. Mac first: Safari, Chrome, Brave, Edge and Arc, only
those already open. Nothing leaves your computer.

## Tools

- `pause(target: 15|30|60)`: pause for that many minutes
- `resume()`: back on now

## Examples

Checked by the tests against its Simple rules.

- "Pause focus for 15 minutes" → pause(15)
- "Pause focused for an hour" → pause(60)
- "Lipa, pause focus for half an hour" → pause(30)
- "Turn off focus mode" → pause(15)
- "Resume focus" → resume()
- "Focus back on" → resume()
- "Turn focused back on" → resume()
- "Pause the music" → none
- "I can't focus today" → none
