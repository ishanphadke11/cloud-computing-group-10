import re

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# VADER is a NLP that was trained on general English, so market words come out wrong
# The VADER scale runs from -4.0 to +4.0

ANALYZER_WORDLIST = {
    "surge": 3.2, "surges": 3.2, "surged": 3.2,
    "soar": 3.2, "soars": 3.2, "soared": 3.2,
    "rally": 2.5, "rallies": 2.5, "rallied": 2.5,
    "jump": 2.2, "jumps": 2.2, "jumped": 2.2,
    "climb": 1.8, "climbs": 1.8, "climbed": 1.8,
    "gain": 1.8, "gains": 1.8, "gained": 1.8,
    "rise": 1.5, "rises": 1.5, "rose": 1.5,
    "beat": 2.5, "beats": 2.5, "surpass": 2.3, "surpasses": 2.3,
    "upgrade": 2.8, "upgraded": 2.8, "upgrades": 2.8,
    "outperform": 2.5, "outperforms": 2.5,
    "bullish": 3.0, "buy": 1.5, "overweight": 1.8,
    "record": 2.0, "high": 1.2, "highs": 1.2,
    "profit": 2.0, "profits": 2.0, "profitable": 2.2,
    "growth": 1.8, "expansion": 1.5, "breakout": 2.2,
    "dividend": 1.5, "buyback": 2.0, "approval": 2.0, "approved": 2.0,
    "partnership": 1.5, "acquisition": 1.2, "momentum": 1.5,
    "undervalue": 1.5, "undervalued": 1.5,

    "plunge": -3.2, "plunges": -3.2, "plunged": -3.2,
    "crash": -3.5, "crashes": -3.5, "crashed": -3.5,
    "plummet": -3.3, "plummets": -3.3, "plummeted": -3.3,
    "tumble": -2.8, "tumbles": -2.8, "tumbled": -2.8,
    "slump": -2.6, "slumps": -2.6, "slumped": -2.6,
    "sink": -2.5, "sinks": -2.5, "sank": -2.5,
    "slide": -2.2, "slides": -2.2, "slid": -2.2,
    "drop": -2.0, "drops": -2.0, "dropped": -2.0,
    "fall": -1.8, "falls": -1.8, "fell": -1.8,
    "decline": -1.8, "declines": -1.8, "declined": -1.8,
    "miss": -2.5, "misses": -2.5, "missed": -2.5,
    "downgrade": -2.8, "downgraded": -2.8, "downgrades": -2.8,
    "underperform": -2.5, "underperforms": -2.5,
    "bearish": -3.0, "sell": -1.5, "underweight": -1.8,
    "loss": -2.0, "losses": -2.0, "unprofitable": -2.2,
    "lawsuit": -2.2, "sue": -2.0, "sued": -2.0, "probe": -2.0,
    "investigation": -2.2, "subpoena": -2.5, "fine": -1.8, "fined": -2.0,
    "layoff": -2.2, "layoffs": -2.2, "cuts": -1.5, "restructuring": -1.5,
    "recall": -2.2, "recalls": -2.2, "halt": -2.0, "halted": -2.0,
    "bankruptcy": -4.0, "bankrupt": -4.0, "default": -3.0,
    "delisting": -3.5, "fraud": -3.5, "scandal": -3.0,
    "warning": -2.0, "warns": -2.0, "weak": -1.8, "weakness": -1.8,
    "selloff": -2.5, "short": -1.2, "volatile": -1.2, "volatility": -1.2,
    "downturn": -2.2, "slowdown": -2.0, "resign": -1.8, "resigns": -1.8,
    "risk": -2.5, "risks": -2.5, "risky": -2.5, "beware": -2.0, 
    "concern": -1.8, "concerns": -1.8, "overvalue": -1.5, "overvalued": -1.5,
}

# These words mean nothing in a market headline so we dont give them a score
NEUTRAL_WORDS = [
    "share", "shares", "safety", "effective", "gross", "crude",
    "interest", "credit", "debt", "free", "trust", "value", "rich",
]

EDITORIAL_WORDS = [
    " vs ", " vs. ", "which stock", "better buy", "best stock"
]

# Removes the suffix of a publisher from a headline
PUBLISHER_SUFFIX = re.compile(r"\s+[-–—|]\s+[^-–—|]{2,40}$")

BULLISH = 0.15
BEARISH = -0.15

analyzer = SentimentIntensityAnalyzer()
analyzer.lexicon.update(ANALYZER_WORDLIST)
for word in NEUTRAL_WORDS:
    analyzer.lexicon[word] = 0.0

def clean_title(text: str) -> str:
    return PUBLISHER_SUFFIX.sub("", text).strip()

def prepare(posts: list[dict], keywords=None) -> list[dict]:
    # Cleans and removes dupe posts, optionally filtering by keywords. Returns a new list.
    kept, seen = [], set()
    for post in posts:
        text = clean_title(post["text"])
        key = text.lower()
        if not text or key in seen:
            continue
        if keywords and not any(word.lower() in key for word in keywords):
            continue
        seen.add(key)
        post["text"] = text
        kept.append(post)
    return kept

def score_text(text: str) -> float:
    return analyzer.polarity_scores(text)["compound"]

def label_for(score: float) -> str:
    if score >= BULLISH:
        return "bullish"
    if score <= BEARISH:
        return "bearish"
    return "neutral"

def score_posts(posts: list[dict]) -> dict:
    # Scores each post and return a rollup of the average score and counts of each label.
    counts = {"bullish": 0, "bearish": 0, "neutral": 0}
    total = 0.0
    for post in posts:
        score = score_text(post["text"])
        post["score"] = round(score, 4)
        counts[label_for(score)] += 1
        total += score

    average = 0.0
    if posts:
        average = total / len(posts)

    return {
        "label": label_for(average),
        "score": round(average, 4),
        "counts": counts,
        "post_count": len(posts),
    }