from backend.sentiment.score import score_text, score_posts, label_for

BULLISH_HEADLINES = [
    "Nvidia surges to record high after blowout earnings beat",
    "Microsoft upgraded to Buy at Morgan Stanley on AI momentum",
    "Netflix subscriber growth accelerates, shares rally 8%",
]

BEARISH_HEADLINES = [
    "Tesla plunges 12% following disappointing delivery numbers",
    "Intel downgraded as foundry losses widen",
    "Ford recalls 500,000 vehicles over brake defect",
]


def test_bullish_headlines():
    for headline in BULLISH_HEADLINES:
        assert label_for(score_text(headline)) == "bullish", headline


def test_bearish_headlines():
    for headline in BEARISH_HEADLINES:
        assert label_for(score_text(headline)) == "bearish", headline


def test_shares_alone_is_neutral():
    assert label_for(score_text("Apple shares traded today")) == "neutral"


def test_empty_posts():
    result = score_posts([])
    assert result["label"] == "neutral"
    assert result["post_count"] == 0


def test_rollup_shape():
    posts = [{"text": h} for h in BULLISH_HEADLINES]
    result = score_posts(posts)

    assert result["label"] == "bullish"
    assert result["post_count"] == 3
    assert result["counts"]["bullish"] == 3
    assert all("score" in post for post in posts)


def test_strips_publisher_suffix():
    from backend.sentiment.score import clean_title
    assert clean_title("Nvidia slips on China news - CNBC") == "Nvidia slips on China news"
    assert clean_title("Tesla down 5%") == "Tesla down 5%"


def test_dedupes_across_sources():
    from backend.sentiment.score import prepare
    posts = [
        {"text": "Nvidia heads for worst month since 2022 - The Motley Fool"},
        {"text": "Nvidia heads for worst month since 2022"},
    ]
    assert len(prepare(posts)) == 1


def test_drops_off_topic_headlines():
    from backend.sentiment.score import prepare
    posts = [
        {"text": "Nvidia faces a troubling new threat"},
        {"text": "4 ETFs I'm Holding for the Next 20 Years"},
    ]
    kept = prepare(posts, keywords=["NVDA", "Nvidia"])
    assert len(kept) == 1
    assert kept[0]["text"].startswith("Nvidia")
