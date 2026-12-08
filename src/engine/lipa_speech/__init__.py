"""lipa.live desktop engine: your lipa agent, by voice, with the ears and mouth on this computer.

  you speak -> Whisper (here) -> your lipa agent's chat (lipa.live) -> Kokoro (here) -> you hear the answer

It serves the lipa.live page from localhost, unchanged: the page's voice socket (/ws/{slug}) is answered here, everything
else (the page, its scripts, the text chat) passes through to lipa.live. English only: Whisper and Kokoro are best at it.
"""
