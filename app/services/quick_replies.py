import re


SHOPPING_HELP = (
    "I can help you find and compare products in the demo catalog, check stock, "
    "and stay within your budget. What are you looking for?"
)
CLARIFY = "What are you shopping for? Tell me the product, your budget, or a feature you need."

GREETINGS = re.compile(
    r"(?:hi+|hello+|hey+)(?: there| smartbuy(?: ai)?)?|howdy|hiya|namaste"
    r"|good (?:morning|afternoon|evening)"
    r"|(?:(?:hi|hello|hey)[, ]+)?(?:how are you(?: doing)?|what's up)"
)
THANKS = re.compile(r"(?:thanks|thank you)(?: a lot| so much| for your help)?|(?:many|no) thanks")
FAREWELLS = {"bye", "goodbye", "see you", "see you later", "good night"}
HELP = re.compile(
    r"help|help me|(?:can|could) you help(?: me)?|who are you|what are you|"
    r"what do you do|what can you (?:do|help me with)|how (?:does this work|can you help(?: me)?)"
)
UNCLEAR = re.compile(
    r"(?:i )?(?:don't know|do not know|dunno|(?:i'm )?not sure)|what|huh|idk|something|anything|"
    r"(?:unknown|random|test)(?: message| msg)?|asdf[ghjkl]*|qwerty[uiop]*|zxcv[bnm]*|blah(?: blah)*"
)
OFF_TOPIC = re.compile(
    r"\b(?:weather forecast|weather (?:in|today|tomorrow|like)|(?:what's|what is|how's|how is) the weather|"
    r"the (?:weather|capital|population|president|prime minister) of|"
    r"(?:who is|who's) the (?:president|prime minister)|"
    r"(?:tell|give) me (?:a joke|a fun fact|something (?:interesting|random))|"
    r"(?:write|compose) (?:me )?(?:an? |the )?(?:poem|song|story|essay)|"
    r"(?:who|what) won the|what(?:'s| is) the (?:current )?time|"
    r"(?:what is|explain) (?:photosynthesis|gravity|the meaning of life))\b"
)
SHOPPING_TERMS = re.compile(
    r"₹|\b(?:shop(?:ping)?|buy(?:ing)?|products?|catalog|budget|prices?|costs?|discounts?|"
    r"compar(?:e|ison)|cheap(?:er|est)|alternatives?|stock|laptops?|phones?|smartphones?|"
    r"tablets?|headphones?|earbuds?|smartwatches?|"
    r"monitors?|accessor(?:y|ies)|keyboards?|mice|mouse|usb|ram|battery)\b"
)


def quick_reply(message: str) -> str | None:
    normalized = " ".join(message.casefold().replace("’", "'").split())
    text = normalized.strip(" .!?,👋🙂😊")
    if GREETINGS.fullmatch(text) or re.fullmatch(r"👋[🏻-🏿]?", normalized):
        return "Hi! What are you shopping for today?"
    if THANKS.fullmatch(text):
        return "You're welcome!"
    if text in FAREWELLS:
        return "Goodbye! Come back whenever you need help shopping."
    if HELP.fullmatch(text):
        return SHOPPING_HELP
    if not any(character.isalnum() for character in text) or UNCLEAR.fullmatch(text):
        return CLARIFY
    if OFF_TOPIC.search(text) and not SHOPPING_TERMS.search(text):
        return SHOPPING_HELP
    return None
