# Find jobs on LinkedIn

One command: **"apply for a job"**. A user agent.

It opens LinkedIn Jobs in your browser, already searched for your role and place, with your filters. You pick a job and
press Easy Apply yourself.

- "Apply for a job" searches your saved role. "Apply for a data analyst job" searches that role instead.
- In **Settings › Agents › Find jobs on LinkedIn**: your role, where (a city, a country, or anywhere), how recent (past 24
  hours by default) and workplace (any, remote, hybrid, on-site). It always shows Easy Apply jobs only.

It doesn't apply for you, on purpose: LinkedIn's rules forbid automated tools acting on the site, and accounts that use
them get restricted. So it never signs in, reads or fills in anything there. It only opens the search link (`network` in
`SKILL.md`: www.linkedin.com), and nothing you said goes anywhere. The Focused agent leaves LinkedIn's job pages alone.

LinkedIn is a trademark of LinkedIn Corporation; this agent isn't made by or linked to LinkedIn.

Files: `SKILL.md` its tool and examples · `rules.py` the voice rules · `tools.py` builds the search · `ui/` its settings
page and icon.
