---
name: linkedin_jobs
version: 0.1.0
title: Find jobs on LinkedIn
icon: 💼
kind: user
description: Opens LinkedIn Jobs in your browser, searched for your role and place, Easy Apply and recent jobs first. You apply yourself.
network: www.linkedin.com
cues: job, jobs, linkedin, apply, hiring
model: jobs
---

# Find jobs on LinkedIn

A user agent. One command: "apply for a job". It opens LinkedIn Jobs in your browser, searched for your role and place
(set once in its settings page), Easy Apply jobs only, with your filters: recent, remote. You pick a job and apply yourself.
It never signs in, reads or fills in anything on LinkedIn: it only opens the search, so nothing you said goes anywhere.

## Tools

- `jobs(target?)`: open LinkedIn Jobs for a role (yours from its settings when none is named)

## Examples

Checked by the tests against its Simple rules.

- "Apply for a job" → jobs()
- "Apply for jobs" → jobs()
- "I want to apply for a job" → jobs()
- "Apply for a data analyst job" → jobs(data analyst)
- "Apply for python developer jobs" → jobs(python developer)
- "Find me a job" → jobs()
- "Find me a product manager job" → jobs(product manager)
- "Search for java developer jobs" → jobs(java developer)
- "Open LinkedIn jobs" → jobs()
- "LinkedIn jobs" → jobs()
- "Are you hiring?" → none
- "Do you have any jobs at your cafe?" → none
- "Help me find work on LinkedIn" → jobs() (model)
