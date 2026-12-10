"""Write a post on X: "write a tweet", "write a tweet saying good morning". Opens X's new-post window; you press Post.

  SKILL.md   its tool, examples and its only site (x.com, opened in your browser)
  rules.py   the Simple rules
  tools.py   writes it up and opens X's share link
  ui/        its settings page (an ending, like your hashtags) and icon
"""
from .tools import SKILLS, XPost

__all__ = ["SKILLS", "XPost"]
