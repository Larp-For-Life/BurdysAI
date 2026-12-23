"""Messages to people: who gets one and what it says, as far as the user's own words already tell."""
import re

from .config import fold
from .names import closest

MESSAGE = re.compile(r"\b(send|write|message|tell|let|ask|text|dm|posli|poslat|odesl|napis|napsat|zprav|vzkaz|rekni|rict|vyrid|"
                     r"zeptej|zeptat)")
# "Write me a story" and "Můžeš mi napsat pohádku" are for the user and no message to anyone.
FOR_ME = re.compile(r"\b(write|tell|give|send|make|let|napis|rekni|povez|vymysli|posli) (me|mi|us|nam)\b"
                    r"|\b(mi|nam) (napsat|rict|poslat|vymyslet)\b")
ME = [*"me you myself yourself us user mi mne ja ty tobe tebe nam uzivatel burdys".split(), "the user"]
# What may stand between a person's name and the message itself.
BEFORE_TEXT = re.compile(r"\W*((na|v|pres|on|in|via|through)\s+disc\w*\W*)?((a|the)\s+)?((message|zpravu|vzkaz)\b\W*)?"
                         r"((na|v|pres|on|in|via|through)\s+disc\w*\W*)?(know\b\W*)?((ze|that|saying)\b\W*)?")
# What may stand before the name when the request is nothing but a message.
FILLER = set("""a an the to on in at my me him her please can could you i want need discord dm message text send write tell let ask
    something na pres do mi mu ji se prosim te muzes muzete mohl mohla mohli would bys chci neco zpravu zprava vzkaz napis posli odesli
    napsat poslat rekni rict vyrid vyridit zeptej zeptat discordu discorde burdys burdysi hey hej ahoj""".split())
# In "Can you tell Petr that I am late?" the question mark belongs to the request, unless the message asks something too.
POLITE = re.compile(r"\W*((hej|hey|ahoj|burdys\w*|prosim|please)\W+)*(muzes|muzete|mohl\w*|can|could|would|will)\b")
WHAT = r"kdo|kdy|kde|kam|co|jak\w*|proc|kolik|kter\w+|who|when|where|what|how|why|which"
ASKING = re.compile(rf"(^|[,.!])\s*({WHAT}|jestli|zda|if|whether|are|is|do|does|did|will|can|could)\b")
# Beginnings that are the message itself, also without "that": "Tell Petr I am late", "Napiš Petrovi ahoj".
DIRECT = re.compile(r"(ahoj|cau|cus|nazdar|zdravim|dobr[ey]|diky|hi|hello|hey|thanks|good|i|i['’]?(m|ll|ve|d)|we|we['’]?(re|ll|ve|d)|my|our|the|"
                    r"it|it['’]?s|there|he|she|they|you|today|tomorrow|tonight|yes|no)\b")
# The next task in the same sentence: "Napiš Petrovi, že jdu, a otevři Spotify". But "že přijdu a otevřu bránu" is all message.
MORE = {"cs": re.compile(r"\W*\b(a|pak|potom)\b\W+(\w+\W+){0,2}?(otevri|spust|pust|zapni|vypni|ztlum|zavri|nakresli|namaluj|uloz|napis|"
                         r"preskoc|pripomen|pridej|zesil|ztis|zeslab|odpoj)\b"),
        "en": re.compile(r"\W*\b(and|then)\b\W+(\w+\W+){0,2}?(open|start|play|turn|mute|draw|close|save|skip|remind|write|add)\b")}
# "Napiš Petrovi něco hezkého" names no message, but what it should be like.
INVENT = re.compile(r"(neco|nejak\w*|hezk\w*|vtipn\w*|mil(ou|y|e)|something|anything|a|an|some|nice|funny)\b")
# Words that speak about the person instead of to them.
ABOUT = {"cs": re.compile(r"\b(ho|mu|ji|jeho|jeji|nej|nemu|nem|nim|ni|ma|muze|musi|smi)\b"),
         "en": re.compile(r"\b(he|she|him|her|his|hers)\b")}
# How to turn them around. Given as a conversation, because this AI follows examples better than rules.
TURN = "Turn what the user wants to tell or ask someone into the message itself. It speaks directly to that person. Leave nothing out and add nothing."
EXAMPLES = {"cs": (("jestli zítra přijde v osm", "Přijdeš zítra v osm?"), ("ať mi večer zavolá", "Zavolej mi večer."),
                   ("jestli je ještě v práci", "Jsi ještě v práci?"), ("jestli už to dočetl", "Už jsi to dočetl?"),
                   ("jestli by mi nepůjčil auto", "Nepůjčil bys mi auto?"), ("ať koupí chleba a mléko", "Kup chleba a mléko."),
                   ("že ho mám rád", "Mám tě rád."), ("že Honza má jeho štít", "Honza má tvůj štít."), ("kdy dorazí domů", "Kdy dorazíš domů?")),
            "en": (("if he is coming tomorrow at eight", "Are you coming tomorrow at eight?"), ("to call me tonight", "Please call me tonight."),
                   ("if she has finished the book", "Have you finished the book?"), ("that he is late again", "You are late again."),
                   ("that I found his shield", "I found your shield."),
                   ("when he gets home", "When do you get home?"), ("to buy bread and milk", "Please buy bread and milk."))}


def parts(text, people):
    """A request cut into: what stands before the person's name, the name, what leads to the message, the message."""
    for m in re.finditer(r"\w+", text):
        if name := closest(m[0], people):
            rest = text[m.end():]
            lead = BEFORE_TEXT.match(fold(rest)).end()
            return text[:m.start()], name, rest[:lead], rest[lead:].strip()
    return text, None, "", ""


def message_in(text, people):
    """What stands after a person's name: 'Napiš Petrovi na Discord, že dorazím v osm' -> 'Dorazím v osm'"""
    _, _, lead, said = parts(text, people)
    if POLITE.match(fold(text)) and ":" not in lead and not ASKING.search(fold(said)):
        said = said.rstrip("? ")
    return said[:1].upper() + said[1:]


def whole(text, people, lang):
    """(person, message, words to turn around or "") if the request is one complete message and nothing else, otherwise None."""
    before, name, lead, said = parts(text, people)
    first, lead, words = fold(said), fold(lead), set(re.findall(r"\w+", fold(before)))
    if not said or words - FILLER or MORE[lang].search(first) or not MESSAGE.search(f"{fold(before)} {lead}") or MESSAGE.search(first):
        return None
    message = message_in(text, people)
    if ":" in lead:
        return name, message, ""
    asks = words & {"ask", "zeptej", "zeptat"}
    if re.match(r"(jestli|zda|at)\b" if lang == "cs" else r"(if|whether|to)\b", first) or asks and re.match(rf"({WHAT})\b", first):
        return name, message, said.rstrip("?!. ")
    if not asks and (lang == "cs" and re.search(r"\bze\b", lead) or DIRECT.match(first)):
        link = "že " if lang == "cs" else "that "
        return name, message, link + said.rstrip("?!. ") if ABOUT[lang].search(first) else ""
    return None


# Words about the user. "Kolik mu dlužím" must not become "Kolik mi dlužíš?".
MINE = set("i me my mine we us our mi mne muj moje moji mou nas nam nase nasi".split())
THEIRS = set("mu jemu nemu nim nem jim".split())
SWAP = {"ho": "tě", "mu": "ti", "něj": "tebe", "ním": "tebou"}


def same_meaning(words, message, lang):
    """Whether a turned message still says the same: most words begin alike, and nothing about the user has changed."""
    old, new = (re.findall(r"\w+", fold(t)) for t in (words, message))

    def stems(found):
        return {w[:2] for w in found if len(w) > 2 and w not in ("jestli", "zda", "whether", "that", "please")}
    # Czech words in -m and -u are "dlužím", "přijedu", "knihu": none of them speaks about the other person.
    fixed = {w for w in old if lang == "cs" and w[-1] in "mu"} - THEIRS
    return set(old) & MINE == set(new) & MINE and fixed <= set(new) and (
        not stems(old) or 2 * len(stems(old) & stems(new)) > len(stems(old)))


def by_hand(words, message, lang):
    """The user's own words as the message, for when the AI made something else of them."""
    if lang == "cs":
        new = [SWAP.get(w.lower(), w) for w in message.split()]
        if len(new) > 1 and new[0] in ("tě", "ti"):  # "Ti vezu ten meč" -> "Vezu ti ten meč"
            new[:2] = new[1], new[0]
        message = " ".join(new)
    message = message[:1].upper() + message[1:]
    return message.rstrip(".?! ") + "?" if re.match(rf"(jestli|zda|if|whether|{WHAT})\b", fold(words)) else message
