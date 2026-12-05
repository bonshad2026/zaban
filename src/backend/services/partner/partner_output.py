# Reads the partner's answer in the contract of docs/partner/conversation-partner.md, section 6.
# An answer that is not valid JSON is shown as plain text and logs nothing.
import json
from dataclasses import dataclass, field

MODES = ["conversation", "task", "shadowing", "translation", "pronunciation", "fluency", "functions", "listening", "story", "poetry", "phrases", "casual", "review", "summary", "repeat"]
ERROR_TYPES = ["tense", "word_order", "preposition", "literal_translation", "article", "register", "pronunciation"]
REGISTERS = ["formal", "neutral", "casual"]
NEXT_ACTIONS = ["continue", "switch_mode", "ask_learner", "end"]


@dataclass
class PartnerTurn:
    valid: bool
    reply: str
    mode: str | None = None
    feedback: dict | None = None  # error_type, original, better, reason
    new_phrase: dict | None = None  # text, situation, register
    target: str | None = None  # the sentence to repeat in shadowing (section 4.3)
    next_action: str = "continue"
    raw: str = field(default="", repr=False)


def _as_text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _feedback(value: object) -> dict | None:
    # A category outside the list is not an error we can count, so no feedback is kept.
    if not isinstance(value, dict) or value.get("error_type") not in ERROR_TYPES:
        return None
    original, better = _as_text(value.get("original")), _as_text(value.get("better"))
    if original is None or better is None:
        return None
    return {"error_type": value["error_type"], "original": original, "better": better, "reason": _as_text(value.get("reason")) or ""}


def _new_phrase(value: object) -> dict | None:
    if not isinstance(value, dict):
        return None
    text = _as_text(value.get("text"))
    if text is None:
        return None
    register = value.get("register") if value.get("register") in REGISTERS else "neutral"
    return {"text": text, "situation": _as_text(value.get("situation")) or "", "register": register}


def read_json_object(raw: str) -> dict | None:
    # Some models wrap the JSON in a code fence. Take the outermost object.
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(raw[start : end + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def parse_output(raw: str) -> PartnerTurn:
    text = (raw or "").strip()
    data = read_json_object(text)
    reply = _as_text(data.get("reply")) if data else None
    if data is None or reply is None:
        return PartnerTurn(valid=False, reply=text, raw=text)
    next_action = data.get("next_action") if data.get("next_action") in NEXT_ACTIONS else "continue"
    return PartnerTurn(
        valid=True,
        reply=reply,
        mode=data.get("mode") if data.get("mode") in MODES else None,
        feedback=_feedback(data.get("feedback")),
        new_phrase=_new_phrase(data.get("new_phrase")),
        target=_as_text(data.get("target")),
        next_action=next_action,
        raw=text,
    )


def shown_text(raw: str) -> str:
    # What the learner sees for a stored answer: the reply of a valid answer, otherwise the text as it was.
    turn = parse_output(raw)
    return turn.reply if turn.valid else raw


class ReplyExtractor:
    # Pulls the value of the top-level "reply" string out of a JSON answer as the model writes it.
    # The page can show the words before the rest of the object (feedback, new phrase) has arrived.
    def __init__(self) -> None:
        self.buffer = ""
        self.index: int | None = None
        self.done = False

    def feed(self, piece: str) -> str:
        if self.done:
            return ""
        self.buffer += piece
        if self.index is None:
            marker = '"reply"'
            found = self.buffer.find(marker)
            if found == -1:
                return ""
            position = found + len(marker)
            length = len(self.buffer)
            while position < length and self.buffer[position] in " \t\r\n":
                position += 1
            if position >= length:
                return ""
            if self.buffer[position] != ":":
                self.done = True
                return ""
            position += 1
            while position < length and self.buffer[position] in " \t\r\n":
                position += 1
            if position >= length:
                return ""
            if self.buffer[position] != '"':
                self.done = True
                return ""
            self.index = position + 1

        out: list[str] = []
        position = self.index
        length = len(self.buffer)
        escapes = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
        while position < length:
            char = self.buffer[position]
            if char == '"':
                self.done = True
                self.index = position + 1
                return "".join(out)
            if char == "\\":
                if position + 1 >= length:
                    break
                escape = self.buffer[position + 1]
                if escape == "u":
                    if position + 6 > length:
                        break
                    try:
                        out.append(chr(int(self.buffer[position + 2:position + 6], 16)))
                    except ValueError:
                        pass
                    position += 6
                    continue
                out.append(escapes.get(escape, escape))
                position += 2
                continue
            out.append(char)
            position += 1
        self.index = position
        return "".join(out)

