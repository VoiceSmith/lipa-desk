"""Find jobs on LinkedIn: "apply for a job", "apply for a data analyst job". Opens the search; you apply.

  SKILL.md   its tool, examples and its only site (LinkedIn, opened in your browser)
  rules.py   the Simple rules
  tools.py   builds the search and opens it
  ui/        its settings page (role, place, filters) and icon
"""
from .tools import SKILLS, LinkedInJobs

__all__ = ["SKILLS", "LinkedInJobs"]
