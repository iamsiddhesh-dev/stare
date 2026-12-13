from core.data import convention

PAGES = [
    "4\nContents\nProtocol ....... 33",
    "5\nARTICLE 1\nObligation to respect Human Rights\nThe Parties shall secure\nthe rights.\n"
    "SECTION I\nRIGHTS AND FREEDOMS\nARTICLE 2\nSingle-judge formation,\nand Grand Chamber\n"
    "1. A person held for non-",
    "6 7\ncompliance.\n2. Second clause.\nDone aT Rome this 4th day\nProtocol\n"
    "to the Convention\nARTICLE 1\nProtection of property\nPeaceful enjoyment.\nDone aT Paris",
]


def test_parse_articles_handles_page_breaks_headings_and_protocol_one():
    assert convention.parse_articles(PAGES) == [
        {
            "id": "1",
            "title": "Obligation to respect Human Rights",
            "text": "The Parties shall secure the rights.",
        },
        {
            "id": "2",
            "title": "Single-judge formation, and Grand Chamber",
            "text": "1. A person held for non-compliance.\n2. Second clause.",
        },
        {"id": "P1-1", "title": "Protection of property", "text": "Peaceful enjoyment."},
    ]
