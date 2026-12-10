"""The YouTube agent's simple rules: the patterns the brain's Simple rules use for it ("play lo-fi jazz", "pause", "lyrics mode").
None when it isn't clearly a YouTube command."""
import re

from lipa_core import Action
from lipa_core.words import clean

VAGUE = re.compile(r"^(?:it|that|this|them|again|a game|games|along|with|around|music)\b")  # "play it again": no song named

# Controls for what is playing, in the order they are tried. A bare "stop" only pauses while music plays (Desktop.handle):
# otherwise it may mean the call is over. A bare "close" counts only said on its own, never among lyrics ("close to you").
SHUT = r"(?:the\s+|this\s+)?(?:song|music|video|youtube|player|window)"
CLOSE = rf"(?:close|quit|exit|shut(?:\s+down)?)\s+{SHUT}|turn\s+off\s+{SHUT}"  # "Stop ..." always only pauses
MEDIA = r"(?:\s+(?:the\s+|this\s+)?(?:song|music|video|track|one|it|youtube|playback|playing))?"
CONTROLS = [
    ("close", rf"{CLOSE}|close(?:\s+it)?"),
    ("next", rf"(?:(?:play|go to|skip to)\s+)?(?:the\s+)?next{MEDIA}|skip{MEDIA}|next one"),
    ("previous", rf"(?:(?:play|go to|go back to)\s+)?(?:the\s+)?(?:previous|last|prior){MEDIA}|go back"),
    ("replay", rf"(?:play it again|replay{MEDIA}|restart{MEDIA}|start (?:it )?over|from the (?:start|beginning))"),
    ("pause", rf"pause{MEDIA}|stop (?:the\s+|this\s+)?(?:song|music|video|track|playing|playback|youtube)|hold on"),
    ("resume", rf"resume{MEDIA}|unpause{MEDIA}|continue{MEDIA}|play|keep playing"),
    ("unmute", rf"unmute{MEDIA}|sound on"),
    ("mute", rf"mute{MEDIA}|sound off|silence"),
    ("louder", rf"(?:make it\s+)?louder|(?:turn|crank)\s+(?:it|the\s+(?:music|volume|sound))\s+up|volume up|turn it up"),
    ("quieter", rf"(?:make it\s+)?(?:quieter|softer)|(?:turn)\s+(?:it|the\s+(?:music|volume|sound))\s+down|volume down|turn it down"),
]
CONTROL_WHOLE = [(name, re.compile(rf"^(?:{p})$")) for name, p in CONTROLS]
CONTROL_ANYWHERE = [(name, re.compile(rf"(?:^|[\s,.!?])(?:{CLOSE if name == 'close' else p})(?:$|[\s,.!?])"))
                    for name, p in CONTROLS if name != "resume"]
STOP = re.compile(r"^stop(?:\s+(?:it|now|please|that))*$")


def control_of(t: str, anywhere: bool = False) -> "str | None":
    for name, pattern in (CONTROL_ANYWHERE if anywhere else CONTROL_WHOLE):
        if pattern.search(t):
            return name
    return None


def understand(text: str) -> "Action | None":
    """The rules. None when it isn't clearly a YouTube command."""
    t = clean(text)
    name = control_of(t)
    if name:
        return Action("control", name)
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?lyrics(?:\s+(?:mode|only|videos?))?(?:\s+on)?$"
                r"|^(?:turn|switch)\s+(?:the\s+)?lyrics(?:\s+mode)?\s+on$|^(?:show|play)\s+(?:me\s+)?(?:the\s+)?lyrics(?:\s+only)?$", t):
        return Action("mode", "lyrics")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:music(?:\s+(?:mode|only))|video\s+songs?(?:\s+mode)?)(?:\s+on)?$"
                r"|^(?:switch to|go to)\s+music$|^just\s+(?:the\s+)?(?:music|songs?)$|^only\s+(?:the\s+)?(?:music|songs?)$", t):
        return Action("mode", "music")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:music\s+)?video(?:\s+mode)?(?:\s+on)?$"
                r"|^(?:turn|switch)\s+(?:the\s+)?lyrics(?:\s+mode)?\s+off$|^(?:turn off|no)\s+(?:the\s+)?lyrics(?:\s+mode)?$"
                r"|^(?:show|play)\s+(?:me\s+)?(?:the\s+)?(?:music\s+)?videos?$", t):
        return Action("mode", "video")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:in-?app\s+|app\s+)?player(?:\s+mode)?(?:\s+on)?$|^app mode$"
                r"|^(?:play|open)\s+(?:songs\s+|it\s+|youtube\s+|videos\s+)?(?:in|inside)\s+(?:the\s+)?app$", t):
        return Action("mode", "app")
    if re.match(r"^(?:(?:turn on|switch to|use|go to)\s+)?(?:the\s+)?(?:web\s+)?browser(?:\s+mode)?$"
                r"|^(?:play|open)\s+(?:songs\s+|it\s+|youtube\s+|videos\s+)?(?:in|on)\s+(?:the\s+|my\s+)?browser$"
                r"|^(?:turn off|no)\s+(?:the\s+)?player(?:\s+mode)?$", t):
        return Action("mode", "browser")
    if re.match(r"^(?:open|launch|start|go to|show me)\s+(?:the\s+)?youtube(?:\s+app)?$", t):
        return Action("open")
    asked = watch_for(t)
    if asked:
        return Action("play", asked, style="video")
    m = re.match(r"^(?:play|put on)\s+(.+?)(?:\s+on\s+youtube)?$", t)
    if m and not VAGUE.match(m.group(1)):
        song = m.group(1)
        lyrics = re.match(r"^(.+?)\s+(?:with\s+(?:the\s+)?lyrics|lyrics(?:\s+video)?)$", song)  # "play hello with lyrics": this once
        return Action("play", lyrics.group(1), style="lyrics") if lyrics else Action("play", song)
    m = (re.match(r"^(?:search|look up|find)\s+(?:on\s+)?youtube\s+for\s+(.+)$", t)
         or re.match(r"^(?:search|look up|find)\s+(?:for\s+)?(.+?)\s+on\s+youtube$", t)
         or re.match(r"^(?:find|show me|search for)\s+(?:some\s+)?videos?\s+(?:about|of|on|for)\s+(.+)$", t))
    if m:
        return Action("search", m.group(1))
    return None



TELL = re.compile(r"^(?:tell|read|narrate)\s+(?:me|us|my\s+(?:kids?|son|daughter|children))?\s*(?:a|an|another|some)\s+"
                  r"(.*\b(?:story|stories|tale|tales|fable|poem|rhyme|rhymes)\b.*)$")
SING = re.compile(r"^sing\s+(?:me\s+|us\s+)?(?:a\s+|an\s+|the\s+)?(.+)$")
HOW_TO = re.compile(r"^(?:show|teach)\s+(?:me|us)\s+how\s+to\s+(.+)$")
WATCH_IT = re.compile(r"^(?:watch|show me)\s+(?:a\s+|an\s+|the\s+|some\s+)?(?!videos?\s+(?:about|of|on|for)\b)(.+)$")


def watch_for(t: str) -> "str | None":
    """Things to watch or listen to that aren't songs: "tell me a kids story", "show me how to tie a tie", "watch cocomelon"."""
    m = TELL.match(t)
    if m:
        return m.group(1)
    m = SING.match(t)
    if m and m.group(1) not in ("song", "something", "it", "that"):
        return m.group(1)
    m = HOW_TO.match(t)
    if m:
        return f"how to {m.group(1)}"
    m = WATCH_IT.match(t)
    if m and not VAGUE.match(m.group(1)) and m.group(1) not in ("youtube", "the lyrics", "lyrics"):
        return m.group(1)
    return None

