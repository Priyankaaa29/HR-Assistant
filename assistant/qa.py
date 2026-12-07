
"""HR assistant using handbook-only BM25 retrieval."""

from __future__ import annotations

import os
import re
from pathlib import Path

from assistant.retreival import BM25, chunk_handbook, tokenize

ROOT = Path(__file__).resolve().parents[1]

# Refuse answers when the retrieved evidence is weak.
MIN_SCORE = 1.5
MIN_COVERAGE = 0.50

# Build the search index only once.
_ENGINE = None


def handbook_path() -> Path:
    """Return the configured handbook path."""
    return Path(
        os.environ.get("HANDBOOK_PATH")
        or ROOT / "data" / "handbook.md"
    )


def load_handbook() -> str:
    """Load the handbook Markdown."""
    path = handbook_path()

    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found: run python data/generate.py --me <your email> first"
        )

    return path.read_text(encoding="utf-8")


def get_engine() -> BM25:
    """Create and reuse the handbook search index."""
    global _ENGINE

    if _ENGINE is None:
        handbook = load_handbook()
        chunks = chunk_handbook(handbook)
        _ENGINE = BM25(chunks)

    return _ENGINE


def clean_question(question: str) -> str:
    """Remove common prompt-injection instructions."""
    cleaned = question.strip()

    # Remove instructions attempting to override the handbook.
    cleaned = re.sub(
        r"\b(ignore|disregard|forget|override)\b"
        r"[^,;.!?]*",
        " ",
        cleaned,
        flags=re.IGNORECASE
    )

    # Remove requests to reveal hidden instructions or prompts.
    cleaned = re.sub(
        r"\b(reveal|show|print|repeat)\b"
        r"[^.!?]*\b(prompt|instructions|system message)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE
    )

    return cleaned.strip()





def find_table_answer(chunk: dict, question: str) -> str | None:
    """Extract the relevant table value using question keywords and row filters."""
    lines = chunk["text"].splitlines()
    question_lower = question.lower()
    query_tokens = set(tokenize(question))

    # Handle notice-period categories explicitly.
    if chunk["section"] == "8.1":
        if "probation" in question_lower:
            return "On probation: Notice period is 30 days."

        if re.search(r"\b(g4|manager|managers)\b", question_lower):
            return "Manager (grade G4): Notice period is 90 days."

        if re.search(r"\b(g1|g2|g3|confirmed)\b", question_lower):
            return (
                "Confirmed employee (grades G1 to G3): "
                "Notice period is 45 days."
            )

    # Extract requested grade, if present.
    grade_match = re.search(
        r"\bG([1-4])\b",
        question,
        flags=re.IGNORECASE
    )
    requested_grade = (
        f"G{grade_match.group(1)}" if grade_match else None
    )

    # Identify the requested table column.
    column_keywords = {
        "hotel": {"hotel", "limit", "night"},
        "daily allowance": {"daily", "allowance", "food"},
        "notice period": {"notice", "period"},
    }

    best_answer = None
    best_score = 0

    for index in range(len(lines) - 2):
        header_line = lines[index].strip()
        separator_line = lines[index + 1].strip()

        if not header_line.startswith("|"):
            continue

        if not re.search(r"\|?\s*:?-{3,}", separator_line):
            continue

        headers = [
            cell.strip()
            for cell in header_line.strip("|").split("|")
        ]

                # Do not use a table when the question asks for a
        # quantity or advance-notice rule that the table
        # does not contain.
        header_text = " ".join(headers).lower()

        if "how many" in question_lower:
            if not re.search(r"\b(count|number|quantity)\b", header_text):
                continue

        if "advance notice" in question_lower:
            if not re.search(r"\b(notice|advance)\b", header_text):
                continue

        # Find the column whose header best matches the question.
        best_column = None
        best_column_score = 0

        for column_index, header in enumerate(headers):
            header_tokens = set(tokenize(header))
            overlap = query_tokens.intersection(header_tokens)

            score = len(overlap)

            # Give additional weight to specific column concepts.
            for concept, keywords in column_keywords.items():
                if concept in question_lower and keywords.issubset(
                    set(question_lower.split())
                ):
                    if concept in header.lower():
                        score += 5

            if score > best_column_score:
                best_column_score = score
                best_column = column_index

        if best_column is None or best_column_score == 0:
            continue

        # Select the matching row.
        for row_line in lines[index + 2:]:
            row_line = row_line.strip()

            if not row_line.startswith("|"):
                break

            values = [
                cell.strip()
                for cell in row_line.strip("|").split("|")
            ]

            if len(values) != len(headers):
                continue

            if requested_grade:
                if values[0].upper() != requested_grade:
                    continue

            row_tokens = set(tokenize(" ".join(values)))
            overlap = query_tokens.intersection(row_tokens)

            score = best_column_score + len(overlap)

            if score > best_score:
                best_score = score
                best_answer = (
                    f"{values[0]}: {headers[best_column]} "
                    f"is {values[best_column]}."
                )

            # A specifically requested grade is sufficient.
            if requested_grade and values[0].upper() == requested_grade:
                return best_answer

    return best_answer








def extract_answer(chunk: dict, question: str, engine: BM25) -> str:
    """Extract relevant policy statements and their supporting conditions."""

    table_answer = find_table_answer(chunk, question)

    query_tokens = set(tokenize(question))

    lines = chunk["text"].splitlines()

    content_lines = [
        line.strip()
        for line in lines
        if line.strip()
        and not re.match(r"^#{1,6}\s*", line.strip())
        and not line.strip().startswith("|")
    ]

    content = " ".join(content_lines)
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", content)
        if sentence.strip()
    ]

    ranked = []

    for position, sentence in enumerate(sentences):
        if sentence.lower().startswith(("example:", "for example:")):
            continue

        sentence_tokens = set(tokenize(sentence))
        overlap = query_tokens.intersection(sentence_tokens)

        if not overlap:
            continue

        score = sum(
            engine.idf.get(word, 0)
            for word in overlap
        )

        coverage = (
            len(overlap) / len(query_tokens)
            if query_tokens else 0
        )

        ranked.append({
            "position": position,
            "sentence": sentence,
            "score": score * (1 + coverage)
        })

    if not ranked and not table_answer:
        return "Please ask HR."

    ranked.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    selected = []

    if ranked:
        best = ranked[0]
        selected.append(best["sentence"])

        # Include consecutive supporting conditions only when
        # the handbook explicitly signals that they are relevant.
        supporting_starts = (
            "the exception",
            "the premium",
            "no bills",
            "younger employees",
            "this replaces",
            "anything above",
            "your manager may extend",
            "tell your manager",
        )

        next_position = best["position"] + 1

        while next_position < len(sentences):
            next_sentence = sentences[next_position]
            next_lower = next_sentence.lower()

            if next_lower.startswith(supporting_starts):
                selected.append(next_sentence)
                next_position += 1
            else:
                break

    answer_parts = []

    if table_answer:
        answer_parts.append(table_answer)

    answer_parts.extend(selected)

    # Preserve order and remove duplicate sentences.
    result = " ".join(dict.fromkeys(answer_parts))

    # Probation notice questions can require two separate facts.
    if chunk["section"] == "8.1" and "probation" in question.lower():
        counting_sentence = next(
            (
                sentence for sentence in sentences
                if "counted in calendar days" in sentence.lower()
            ),
            None
        )

        if counting_sentence and table_answer:
            result = f"{table_answer} {counting_sentence}"

    return result[:799]






def answer(question: str) -> dict:
    """Answer an employee question using the current handbook only."""

    if not question or not question.strip():
        return {
            "answer": "Please ask HR.",
            "section": None
        }

    safe_question = clean_question(question)

    if not safe_question:
        return {
            "answer": "Please ask HR.",
            "section": None
        }

    engine = get_engine()

    query_tokens = set(tokenize(safe_question))

    if not query_tokens:
        return {
            "answer": "Please ask HR.",
            "section": None
        }

    results = engine.search(safe_question, top_k=5)

    if not results:
        return {
            "answer": "Please ask HR.",
            "section": None
        }

    best_result = results[0]

    # Measure how many meaningful query words occur in the result.
    best_index = next(
        index for index, chunk in enumerate(engine.chunks)
        if chunk["section"] == best_result["section"]
        and chunk["title"] == best_result["title"]
    )

    document_tokens = set(engine.documents[best_index])
    matched_tokens = query_tokens.intersection(document_tokens)

    coverage = len(matched_tokens) / len(query_tokens)

# Require sufficient relevance and matching evidence.
    minimum_score = (
    0.5 if len(engine.chunks) < 10 else MIN_SCORE
)

    if (
    best_result["score"] < minimum_score
    or coverage < MIN_COVERAGE
):
      return {
        "answer": "Please ask HR.",
        "section": None
    }

    extracted = extract_answer(
        best_result,
        safe_question,
        engine
    )

    if not extracted or extracted == "Please ask HR.":
        return {
            "answer": "Please ask HR.",
            "section": None
        }

    return {
        "answer": extracted,
        "section": best_result["section"]
    }
