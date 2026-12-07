
import re
from pathlib import Path



import re


def chunk_handbook(text: str) -> list[dict]:
    chunks = []
    current_section = None
    current_title = ""
    current_content = []
    in_appendix = False

    for line in text.splitlines():
        stripped = line.strip()

        if not stripped:
            continue

        normalized = re.sub(r"^#{1,6}\s*", "", stripped).strip()

        # Ignore Appendix A and everything after it.
        if normalized.lower().startswith("appendix a"):
            if current_section is not None:
                chunks.append({
                    "section": current_section,
                    "title": current_title,
                    "text": "\n".join(current_content)
                })

            current_section = None
            current_title = ""
            current_content = []
            in_appendix = True
            continue

        if in_appendix:
            continue

        # Skip chapter headings such as "6. Business travel".
        chapter_match = re.match(
            r"^#{1,6}\s*\d+\.\s+",
            stripped
        )

        if chapter_match:
            if current_section is not None:
                chunks.append({
                    "section": current_section,
                    "title": current_title,
                    "text": "\n".join(current_content)
                })

            current_section = None
            current_title = ""
            current_content = []
            continue

        if stripped.lower() in {"contents", "table of contents"}:
            continue

        # Identify numbered sections such as 5.1 or 6.5.
        match = re.match(
            r"^(?:#{1,6}\s*)?(\d+\.\d+)\s+(.+)$",
            stripped
        )

        if match:
            if current_section is not None:
                chunks.append({
                    "section": current_section,
                    "title": current_title,
                    "text": "\n".join(current_content)
                })

            current_section = match.group(1)
            current_title = match.group(2)
            current_content = [stripped]

        elif current_section is not None:
            current_content.append(stripped)

    # Save the final section.
    if current_section is not None:
        chunks.append({
            "section": current_section,
            "title": current_title,
            "text": "\n".join(current_content)
        })

    return chunks




import math
from collections import Counter


STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were",
    "do", "does", "did", "what", "how", "many", "much",
    "i", "my", "me", "in", "on", "for", "to", "of",
    "and", "or", "you", "your", "get", "gets", "have",
    "has", "it", "this", "that", "be", "will", "would",
    "there", "from", "at", "per", "with", "can", "use",
    "each", "employees", "employee", "receive", "need",
     "which", "mean", "handbook", "actual",
    "attach", "every", "if", "up", "old", "policy",
    "says", "correct", "still", "daily", "provide",
    "usual", "reimbursement", "two"
}


SYNONYMS = {
    "wfh": "hybrid",
    "remote": "home",
    "remotely": "home",
    "workplace": "office",

    "quit": "resign",
    "resignation": "resign",
    "leaving": "resign",

    "ram": "memory",
    "mem": "memory",

    "vacation": "leave",
    "holiday": "leave",
    "holidays": "leave",
    "timeoff": "leave",
    "cl": "casual",

    "salary": "pay",
    "wages": "pay",

    "parents": "parent",
    "mother": "parent",
    "father": "parent",

    "insurance": "cover",
    "medical": "health",

    "probationary": "probation",
    "notice": "notice",

    "leaves": "leave",
    "earned": "earned",
    "employees": "employee",
    "days": "day",
    "weeks": "week",
    "weekly": "week",
    "compulsory": "anchor",
    "commute": "travel",
    "commuting": "travel",
    "remotely": "home",
}


def tokenize(text: str) -> list[str]:
    """Convert text into normalized searchable tokens."""

    words = re.findall(r"[a-z]+|\d[\d,]*(?:\.\d+)?", text.lower())

    normalized_words = []

    for word in words:
        if word in STOP_WORDS:
            continue

        word = SYNONYMS.get(word, word)
        normalized_words.append(word)

    return normalized_words



class BM25:
    """BM25 search engine implemented using Python."""

    def __init__(self, chunks: list[dict], k1=1.5, b=0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b


        self.documents = [
            tokenize(chunk["title"] + " " + chunk["text"])
            for chunk in chunks
        ]

        self.document_lengths = [
            len(document) for document in self.documents
        ]

        self.total_documents = len(self.documents)

        self.average_length = (
            sum(self.document_lengths) / self.total_documents
            if self.total_documents else 0
        )

       
        self.term_frequencies = [
            Counter(document) for document in self.documents
        ]

        document_frequency = Counter()

        for document in self.documents:
            for word in set(document):
                document_frequency[word] += 1

    
        self.idf = {}

        for word, frequency in document_frequency.items():
            self.idf[word] = math.log(
                1 + (
                    self.total_documents - frequency + 0.5
                ) / (frequency + 0.5)
            )

    def get_scores(self, query: str) -> list[float]:
        """Calculate BM25 relevance scores for all chunks."""

        query_tokens = tokenize(query)
        scores = []

        for index, document in enumerate(self.documents):
            score = 0.0
            doc_length = self.document_lengths[index]
            frequencies = self.term_frequencies[index]

            for word in query_tokens:
                if word not in frequencies:
                    continue

                tf = frequencies[word]
                idf = self.idf[word]

                denominator = tf + self.k1 * (
                    1 - self.b +
                    self.b * doc_length / self.average_length
                )

                score += idf * (
                    tf * (self.k1 + 1) / denominator
                )

            scores.append(score)

        return scores

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """Return the highest-scoring handbook chunks."""

        scores = self.get_scores(query)

        ranked_results = []

        for index, score in enumerate(scores):
            if score > 0:
                result = self.chunks[index].copy()
                result["score"] = round(score, 4)
                ranked_results.append(result)

        ranked_results.sort(
            key=lambda item: item["score"],
            reverse=True
        )

        return ranked_results[:top_k]
