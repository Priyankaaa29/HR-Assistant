# Research Note: AZ4C Campus Challenge – Level 4 HR Policy Assistant

## 1. Chunking: How I Split the Handbook

Document chunking divides a large document into smaller units so that relevant information can be retrieved efficiently.

| Approach | How it works | Advantages | Limitations |
|---|---|---|---|
| Fixed-size chunking | Splits text into chunks containing a fixed number of words or tokens, sometimes with overlap. | Simple to implement and useful for large unstructured documents. | May separate related policy information, tables, conditions and exceptions. |
| Recursive chunking | Splits text using a hierarchy of separators, such as paragraphs, sentences and words, until chunks reach the desired size. | Preserves more local context than simple fixed-size splitting. | May still separate information belonging to the same handbook section. |
| Section-based chunking | Splits the handbook using its existing chapter and section headings. | Preserves the original handbook structure and keeps related policy information together. | Large sections and similar policy topics may require additional handling. |

**My choice: Section-based chunking.**

**Reason:** The employee handbook is already organized into numbered chapters and sections. Section-based chunking preserves this organization and allows the assistant to return the exact section containing the answer.

### Implementation details

- Extracted handbook content using section headings.
- Preserved paragraphs and Markdown table rows.
- Used chapter headings as boundaries to prevent content from one chapter entering another section.
- Skipped the table of contents.
- Excluded Appendix A because it contains superseded policies that must not be used for current answers.
- Preserved section numbers and titles for answer citations.

The implementation is available in `assistant/retreival.py`.

---

## 2. Retrieval: How I Find the Right Section

Information retrieval identifies the handbook sections most relevant to an employee's question.

| Approach | How it works | Advantages | Limitations |
|---|---|---|---|
| Keyword retrieval (BM25) | Ranks documents using query-term frequency, inverse document frequency and document-length normalization. | Effective for exact policy terms, section-related keywords, grades, numbers and technical terms. Does not require an embedding model. | May struggle with synonyms and questions phrased very differently from the handbook. |
| Vector search | Converts questions and document chunks into embeddings and compares their semantic similarity. | Can identify conceptually related content even when different words are used. | Requires an embedding model and may retrieve semantically similar but incorrect policy sections. |
| Hybrid retrieval | Combines keyword-based retrieval with semantic vector retrieval. | Can combine exact keyword matching with semantic understanding. | Adds implementation complexity and requires score combination or ranking strategies. |

**My choice: BM25 keyword retrieval.**

**Reason:** HR handbooks contain specific numbers, grades, policy names, section identifiers and defined terms. BM25 is suitable for retrieving this type of structured information.

I implemented BM25 from scratch in Python rather than depending on an external retrieval library.

### BM25 implementation

The implementation uses:

- Term frequency (TF) to measure how frequently a query term appears in a document.
- Inverse document frequency (IDF) to give more importance to informative terms.
- Document-length normalization to reduce bias toward longer sections.
- BM25 parameters `k1 = 1.5` and `b = 0.75`.
- Synonym normalization to improve matching between different expressions.

Examples of synonym normalization include:

| User expression | Normalized term |
|---|---|
| WFH | Hybrid |
| Remote / remotely | Home |
| RAM / mem | Memory |
| Vacation / holidays | Leave |
| Quit / resignation | Resign |
| Parents / mother / father | Parent |

The assistant retrieves the top five relevant handbook sections and uses the highest-ranked result for answer extraction.

The retrieval implementation is available in `assistant/retreival.py`.

---

## 3. Stopping Made-Up Answers

In an HR policy assistant, providing incorrect information can have serious consequences. Therefore, refusing an unsupported question is preferable to generating an answer based on assumptions.

My implementation uses deterministic retrieval, relevance thresholds and handbook-based answer extraction.

### Refusal strategy

The assistant checks:

1. Whether the question is empty or contains no meaningful searchable terms.
2. Whether any relevant handbook sections are retrieved.
3. Whether the highest retrieval score meets the minimum relevance threshold.
4. Whether enough meaningful query terms occur in the retrieved section.
5. Whether a relevant answer can be extracted from the retrieved content.

The default thresholds are:

- Minimum BM25 score: `1.5`
- Minimum query-token coverage: `0.50`

For small alternate handbooks containing fewer than ten chunks, the minimum score is adjusted to `0.5` to support testing with small documents. The query-token coverage check still applies.

If the evidence is insufficient, the assistant returns:

`Please ask HR.`

The response also includes the handbook section number when an answer is available. Unsupported questions return `section: None`.

### Additional safeguards

**1. Superseded policy handling**

Appendix A is excluded from retrieval because it contains outdated policies. This prevents the assistant from using superseded information, such as an old mobile reimbursement policy or old notice-period rules.

**2. Prompt-injection handling**

The `clean_question()` function removes common instructions that attempt to override handbook rules or reveal hidden instructions.

For example, a question asking the assistant to ignore the handbook and allow four WFH days is cleaned before retrieval. The assistant then answers using the current policy.

**3. Answer extraction**

The assistant extracts relevant policy sentences and table values from the retrieved section. It handles grade-specific table values, supporting conditions and exceptions.

**4. Answer length**

Answers are limited to 800 characters.

**5. Alternate handbook testing**

The assistant supports the `HANDBOOK_PATH` environment variable so that a different generated handbook can be tested without changing the implementation.

### Limitations

- BM25 depends on keyword relevance and synonym normalization.
- Similar policy sections may compete during retrieval.
- A relevance threshold cannot guarantee that every extracted fact is correct.
- Complex questions may contain multiple conditions that require additional extraction logic.
- Prompt-injection cleaning handles common patterns but is not a complete security solution.
- A small evaluation dataset cannot establish performance on every possible employee question.

---

## 4. My Test Set and Evaluation Results

I created a custom evaluation dataset in `tests/my_questions.json` containing 28 questions:

- 27 in-scope questions.
- 1 out-of-scope question.

The questions cover:

- Direct handbook questions.
- Paraphrased questions and synonyms.
- Leave policies and notice periods.
- Grade-specific travel allowances.
- Two-part questions.
- Mobile and internet allowances.
- Outdated policy traps.
- Prompt-injection attempts.
- Questions outside the handbook's scope.

I also created `evaluate.py` to measure retrieval accuracy, refusal accuracy, key-fact token coverage and answer-length compliance.

### Evaluation results

| Metric | Result |
|---|---:|
| Total questions | 28 |
| In-scope questions | 27 |
| Out-of-scope questions | 1 |
| Retrieval accuracy | 27/27 (100%) |
| Refusal accuracy | 1/1 (100%) |
| Exact key-fact match | 1/27 (3.70%) |
| Average key-fact token coverage | 88.83% |
| Questions with at least 60% fact-token coverage | 27/27 |
| Answer length compliance | 28/28 (100%) |
| Automated tests | 36 passed |

### Evaluation interpretation

The assistant retrieved the expected handbook section for all 27 in-scope questions and correctly refused the out-of-scope question.

All 27 in-scope answers achieved at least 60% key-fact token coverage. Average key-fact token coverage was 88.83%.

Exact key-fact matching was only 3.70% because this metric checks for literal substring matches. Answers can communicate the same policy using different wording, so exact matching is not a reliable standalone measure of answer correctness.

Token coverage measures the proportion of expected fact tokens found in the generated answer. It is useful as a diagnostic measure, but it does not independently establish semantic correctness or detect every contradiction.

The automated test suite also passed all 36 tests, covering the provided sample questions and my custom questions.

### What I would improve with more time

- Expand the evaluation dataset with more out-of-scope and ambiguous questions.
- Improve semantic evaluation of extracted answers.
- Add more tests for conflicting policy conditions and exceptions.
- Improve handling of questions requiring information from multiple sections.
- Compare BM25 performance with vector and hybrid retrieval.
- Improve prompt-injection detection and adversarial testing.
- Consider an optional LLM-based answer layer after deterministic retrieval, while retaining handbook-grounded evidence and refusal checks.

---

## 5. References and Learning Sources

1. Robertson, S. and Zaragoza, H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond.* Foundations and Trends in Information Retrieval, 3(4), 333–389. DOI: https://doi.org/10.1561/1500000019
2. AZ4C Campus Challenge Level 4 starter project and provided HR handbook.
3. Python documentation: https://docs.python.org/3/
4. Custom test dataset: `tests/my_questions.json`.
5. Evaluation implementation: `evaluate.py`.
6. BM25 retrieval and handbook chunking implementation: `assistant/retreival.py`.

---

## 6. Conclusion

I implemented a deterministic HR policy assistant using Python, section-based document chunking and BM25 retrieval.

The assistant retrieves relevant handbook sections, extracts policy information, handles common synonyms and table-based answers, and refuses unsupported questions instead of guessing.

The custom evaluation achieved 100% retrieval accuracy, 100% refusal accuracy and 88.83% average key-fact token coverage across the 28-question evaluation dataset.

The implementation does not require an LLM for its core functionality. This makes the system explainable, lightweight and suitable as a foundation for a handbook-based HR question-answering assistant.