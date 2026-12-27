"""Recognize whole-document questions without swallowing a named subject."""
import re
import unicodedata


def fold(text):
    chars = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    return "".join(c for c in chars if not unicodedata.combining(c))


# Remove generic document references, but leave named entities, numbers,
# qualifiers and yes/no particles intact. The remainder must match in full.
_REFERENCE = re.compile(
    r"\b(?:bu|su|burada|burda|bunun|bunda|bana|lutfen|kisaca|genel olarak|"
    r"yukledigim|yuklenen|gonderdigim|attigim|ekteki|ekran goruntusu\w*|"
    r"(?:belge|dosya|gorsel|resim|resm|fotograf|foto|dokuman|pdf|slayt|metin|metn|yazi|rapor)"
    r"(?:ler|lar)?(?:yi|i|u|in|un|nin|nun|de|da|te|ta|deki|daki|den|dan)?|"
    r"please|can you|could you|tell me|briefly|the|this|these|my|it|its|uploaded|"
    r"(?:document|file|image|picture|photo|slide|text|report|screenshot|pdf)s?)\b"
)
_TOPIC = re.compile(
    r"(?:(?:ne|neler|neyi|neyden|neden|hangi konudan) (?:anlat\w*|anliyorsun|bahse\w*|soz ed\w*)|"
    r"(?:neyle|ne ile|ne) (?:alakali|ilgili|hakkinda)(?:dir| bilgi ver\w*)?|"
    r"(?:ana |asil |temel )?(?:konu(?:su)?|fikir|fikri|tema(?:si)?|icerigi|amaci?)"
    r"(?: ne| nedir| neydi| neymis| ne olabilir)?|"
    r"(?:konusunu|icerigini|ana fikrini) (?:anlat|acikla|soyle)\w*(?: misin)?|"
    r"hangi konuyu (?:ele al\w*|isli\w*|anlat\w*)|"
    r"what(?:s| s| is| are)? (?:about|(?:main |central )?(?:subject|topic|idea|theme|purpose)(?: of)?)|"
    r"what (?:does|do) (?:discuss|describe|cover|explain|talk about)|"
    r"(?:main )?(?:topic|idea|subject|theme|overview)(?: of)?)"
)


def is_topic(question):
    normalized = " ".join(re.findall(r"[^\W_]+", fold(question)))
    core = " ".join(_REFERENCE.sub(" ", normalized).split())
    return bool(_TOPIC.fullmatch(core))
