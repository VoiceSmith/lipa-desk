---
name: clock
version: 1.0.0
title: Tell the time, the date and the day
icon: 🕒
kind: system
description: Says the time, the date and the day of the week, from this computer's clock, at once.
---

# Clock

The clock agent. A system agent: part of lipa desk, always on. It needs no internet (no `network`) and no model: its Simple
rules know every way it is asked, so Qwen is never asked about it (no `cues`, no `model`).

Only plain questions count ("What time is it?"), so questions for the lipa agent like "What time do you open?" still reach
it. While music plays it needs the wake word, like anything else: "Lipa, what time is it?".

## Tools

- `time()`: say the time
- `date()`: say the date
- `day()`: say the day of the week

## Examples

Checked by the tests against its Simple rules.

- "What time is it?" → time()
- "Can you tell me what time it is?" → time()
- "Lipa, what's the time" → time()
- "What is the time right now?" → time()
- "What's the date today?" → date()
- "Today's date" → date()
- "What day is it today?" → day()
- "Which day is today?" → day()
- "What time do you open?" → none
- "What day are you closed?" → none
- "What's the date of the event?" → none
- "Play Time by Hans Zimmer" → none
