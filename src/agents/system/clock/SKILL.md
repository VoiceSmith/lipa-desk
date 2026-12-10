---
name: clock
version: 1.1.0
title: Tell the time, the date and the day
icon: 🕒
kind: system
cues: time, date, day, today, tomorrow, yesterday, weekday
model: time, date, day
questions: yes
description: Says the time, the date and the day of the week (today, tomorrow or yesterday), from this computer's clock, at once.
---

# Clock

The clock agent. A system agent: part of lipa desk, always on. It needs no internet (no `network`). Its Simple rules know
the usual ways it is asked, at once; when they miss and a model brain is chosen, the model is asked (`cues`, `model`), even
about a question (`questions: yes`: the clock answers questions, unlike most agents).

Only plain questions count ("What time is it?"), so questions for the lipa agent like "What time do you open?" still reach
it. While music plays it needs the wake word, like anything else: "Lipa, what time is it?".

## Prompt

You turn a spoken question about this computer's clock (the time now, or the date or day of the week today, tomorrow or
yesterday) into one clock action, as JSON. A question about a business's hours or days, an event or anything else is not
for the clock.

## Tools

- `time()`: say the time
- `date(target?: today|tomorrow|yesterday)`: say the date (today's when none is named)
- `day(target?: today|tomorrow|yesterday)`: say the day of the week (today's when none is named)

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
- "What day is tomorrow?" → day(tomorrow)
- "What day will it be tomorrow?" → day(tomorrow)
- "What day was yesterday?" → day(yesterday)
- "Tomorrow is what day?" → day(tomorrow)
- "Today is which day?" → day()
- "Yesterday was what date?" → date(yesterday)
- "What's the date tomorrow?" → date(tomorrow)
- "What was yesterday's date?" → date(yesterday)
- "Do you know which weekday it will be tomorrow?" → day(tomorrow) (model)
- "Could you check the date for me?" → date() (model)
- "What time do you open?" → none
- "What time does the show start?" → none
- "Is it a good time to book?" → none
- "What time is the match tonight?" → none
- "What day are you closed?" → none
- "What's the date of the event?" → none
- "Play Time by Hans Zimmer" → none
