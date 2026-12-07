
import json
from pathlib import Path

import pytest

from assistant.qa import answer

QUESTIONS_FILE = Path(__file__).parent / "my_questions.json"

QUESTIONS = json.loads(
    QUESTIONS_FILE.read_text(encoding="utf-8")
)


@pytest.mark.parametrize(
    "item",
    QUESTIONS,
    ids=lambda item: item["question"][:45]
)
def test_custom_question(item):
    result = answer(item["question"])

    # Every response must contain exactly these two fields.
    assert set(result) == {"answer", "section"}

    expected_section = item["section"]

    if expected_section is None:
        # Out-of-scope questions must be refused.
        assert result["section"] is None
        assert "ask hr" in result["answer"].lower()
    else:
        # In-scope questions must retrieve the expected section.
        assert result["section"] == expected_section
        assert result["answer"].strip()
        assert "ask hr" not in result["answer"].lower()
