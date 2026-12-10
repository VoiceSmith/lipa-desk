---
name: x_post
version: 0.2.0
title: Write a post on X
icon: ✍️
kind: user
description: Opens a new post on X (Twitter) in your browser with a short story about what you said already written. You check it and press Post.
network: x.com
cues: tweet, post, x, twitter
model: tweet
starts: off
---

# Write a post on X

A user agent. One command: "write a tweet". Say what it should be about ("write a tweet saying good morning everyone") and
X's own new-post window opens in your browser with a short story about it, about 200 letters, written by the brain chosen
in Settings on this computer (with Simple rules, or if you choose "as said" in its settings, your words as you said them). You edit it if you like and press Post yourself.
It never signs in or posts for you: it only opens X's share link, so your words go to X only when you press Post.

## Tools

- `tweet(target?: text)`: open a new post on X, with a short story about these words in it (empty when none are said)

## Examples

Checked by the tests against its Simple rules.

- "Write a tweet" → tweet()
- "Write a new tweet" → tweet()
- "Tweet something" → tweet()
- "Write a tweet saying good morning everyone" → tweet(good morning everyone)
- "Write a tweet that says shipping lipa desk today" → tweet(shipping lipa desk today)
- "Tweet: coffee first" → tweet(coffee first)
- "Post on X saying hello world" → tweet(hello world)
- "Write a post on Twitter about my new app" → tweet(my new app)
- "Open X" → tweet()
- "Do you post your menu on Twitter?" → none
- "Help me tweet this: I love Mondays" → tweet(i love mondays) (model)
