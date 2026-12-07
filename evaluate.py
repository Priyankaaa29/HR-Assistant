
import json
from pathlib import Path

from assistant.qa import answer
from assistant.retreival import tokenize

ROOT = Path(__file__).resolve().parent
QUESTIONS_FILE = ROOT / "tests" / "my_questions.json"

FACT_COVERAGE_THRESHOLD = 0.60


def evaluate():
    questions = json.loads(
        QUESTIONS_FILE.read_text(encoding="utf-8")
    )

    total = len(questions)
    in_scope = [q for q in questions if q["section"] is not None]
    out_of_scope = [q for q in questions if q["section"] is None]

    retrieval_correct = 0
    refusals_correct = 0
    covered_refused = 0
    exact_matches = 0
    fact_coverage_scores = []
    fact_coverage_passed = 0
    length_valid = 0
    weak_answers = []

    for item in questions:
        result = answer(item["question"])

        response = result["answer"]
        actual_section = result["section"]
        expected_section = item["section"]

        if len(response) <= 800:
            length_valid += 1

        if expected_section is None:
            if actual_section is None and "ask hr" in response.lower():
                refusals_correct += 1
            continue

        if actual_section == expected_section:
            retrieval_correct += 1
        if actual_section is None and "ask hr" in response.lower():
            covered_refused += 1

        expected_fact = item["key_fact"]

        # Keep exact matching as an additional strict metric.
        if expected_fact.lower() in response.lower():
            exact_matches += 1

        # Compare normalized content words instead of requiring
        # the entire expected sentence to appear verbatim.
        expected_tokens = set(tokenize(expected_fact))
        actual_tokens = set(tokenize(response))

        if expected_tokens:
            matched_tokens = expected_tokens.intersection(actual_tokens)
            coverage = len(matched_tokens) / len(expected_tokens)
        else:
            coverage = 0

        fact_coverage_scores.append(coverage)

        if coverage >= FACT_COVERAGE_THRESHOLD:
            fact_coverage_passed += 1
        else:
            weak_answers.append({
                "question": item["question"],
                "expected_fact": expected_fact,
                "answer": response,
                "coverage": coverage
            })

    print("\n========== HR ASSISTANT EVALUATION ==========")

    print(f"Total questions: {total}")
    print(f"In-scope questions: {len(in_scope)}")
    print(f"Out-of-scope questions: {len(out_of_scope)}")

    if in_scope:
        print(
            f"Right section: {retrieval_correct}/{len(in_scope)} "
            f"({retrieval_correct / len(in_scope) * 100:.2f}%)"
        )

        print(
            f"Exact key-fact match: {exact_matches}/{len(in_scope)} "
            f"({exact_matches / len(in_scope) * 100:.2f}%)"
        )

        average_coverage = (
            sum(fact_coverage_scores) / len(fact_coverage_scores)
        )

        print(
            f"Average key-fact token coverage: "
            f"{average_coverage * 100:.2f}%"
        )

        print(
            f"Questions with at least "
            f"{FACT_COVERAGE_THRESHOLD * 100:.0f}% fact-token coverage: "
            f"{fact_coverage_passed}/{len(in_scope)}"
        )

    if out_of_scope:
        print(
            f"Not covered: correctly said 'Please ask HR': "
            f"{refusals_correct}/{len(out_of_scope)}"
        )

    print(
        f"Covered but incorrectly refused: {covered_refused}/{len(in_scope)}"
    )

    print(
        f"Answer length compliance: {length_valid}/{total} "
        f"({length_valid / total * 100:.2f}%)"
    )

    if weak_answers:
        print("\n========== ANSWERS NEEDING REVIEW ==========")

        for item in weak_answers:
            print("\nQuestion:", item["question"])
            print("Expected:", item["expected_fact"])
            print("Actual:", item["answer"])
            print(f"Token coverage: {item['coverage'] * 100:.2f}%")


if __name__ == "__main__":
    evaluate()
