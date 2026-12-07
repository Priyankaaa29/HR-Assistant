# Research note: HR policy assistant

## 1. Chunking

| Option | How it works | Good for | Problem |
|---|---|---|---|
| Section heading | Splits at handbook headings | Preserves policy boundaries | Some sections are long |
| Fixed size + overlap | Splits every N words/tokens with repeated context | Large unstructured files | Can separate tables and exceptions |
| Recursive | Splits by headings, paragraphs and sentences | Preserves local context | Can still split a policy section |

**Choice:** Section-based chunking, because the handbook already has numbered sections. I preserve paragraphs and tables, use chapter headings as boundaries, skip the contents page and exclude superseded Appendix A.

## 2. Retrieval

| Option | How it works | Good for | Problem |
|---|---|---|---|
| BM25 | Keyword ranking using term frequency, inverse document frequency and length normalization | Exact terms, grades, numbers and section names | Can miss synonyms |
| Vector | Compares question and passage embeddings | Different wording with similar meaning | Needs embeddings; similar passages can be misleading |
| Hybrid | Combines keyword and vector retrieval | Exact and semantic matching | More complexity and score tuning |

**Choice:** BM25 implemented in Python (`k1=1.5`, `b=0.75`), with synonym normalization. It is lightweight, explainable and fits a handbook with specific numbers and defined terms. The assistant retrieves relevant sections and extracts policy text or table values.

## 3. Stopping made-up answers

The assistant reads the handbook through `load_handbook()` and supports alternate files through `HANDBOOK_PATH`. It refuses when retrieval relevance or query-token coverage is too low, or no answer can be extracted. Default thresholds are BM25 score `1.5` and query-token coverage `0.50` (the score threshold is lower for tiny alternate handbooks). Unsupported questions return `Please ask HR.` and `section: None`. Appendix A is excluded, common prompt-injection instructions are removed, and answers are limited to 800 characters. These safeguards reduce risk but do not guarantee correctness.

## 4. Test set and results

The custom set, `tests/my_questions.json`, has 30 questions: 27 in-scope and 3 out-of-scope, including paraphrases, two-part questions and policy traps.

| Measure | Result |
|---|---:|
| Right fact (manual review) | 24 / 27 in-scope |
| Right section | 27 / 27 in-scope |
| Not covered: said “Please ask HR” | 3 / 3 |
| Covered, but said “Please ask HR” by mistake | 0 / 27 |

Three answers were incomplete on multi-part facts: G3 daily allowance, expense-claim submission deadline and annual sick-leave allowance. Average key-fact token coverage was 88.83%, with at least 60% coverage on 27/27 in-scope questions. Token overlap is diagnostic, not proof of semantic correctness.

**Next:** improve extraction for multi-part questions, expand ambiguous/out-of-scope tests, and compare BM25 with vector or hybrid retrieval.

## References

- Robertson and Zaragoza (2009), *The Probabilistic Relevance Framework: BM25 and Beyond*, https://doi.org/10.1561/1500000019
- AZ4C starter project and generated handbook; Python documentation: https://docs.python.org/3/
