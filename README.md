## My Implementation Notes

### How to run the assistant

**Requirements:** Python 3.10 or newer and Git.

1. Generate the personalized handbook using the email address from the assignment invitation:

   ```bash
   python data/generate.py --me your.email@example.com
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the assistant tests:

   ```bash
   python -m pytest -q
   ```

4. Run the custom evaluation:

   ```bash
   python evaluate.py
   ```

### Implementation approach

I implemented a deterministic HR policy assistant using Python and BM25 retrieval.

The system:
- Splits the handbook into section-based chunks.
- Uses a custom BM25 implementation to retrieve relevant sections.
- Normalizes common synonyms and abbreviations.
- Extracts relevant policy sentences and table values.
- Uses relevance and coverage thresholds to refuse unsupported questions.
- Returns the answer along with its handbook section.
- Limits responses to 800 characters.

No LLM is required for the core implementation.

### Challenges and solutions

- **Section retrieval:** Improved section-based chunking to prevent content from one chapter leaking into another.
- **Similar terminology:** Added synonym normalization for terms such as WFH, remote work, RAM and leave.
- **Tables:** Improved extraction to select the correct grade and policy column.
- **Outdated policies:** Excluded the superseded Appendix A from retrieval.
- **Prompt injection:** Added question cleaning to remove common instructions attempting to override handbook policies.
- **Incomplete answers:** Improved extraction to include relevant conditions and exceptions.

### Evaluation

My custom evaluation contains 28 questions: 27 in-scope and one out-of-scope question.

Results:
- Retrieval accuracy: 100% (27/27).
- Refusal accuracy: 100% (1/1).
- Average key-fact token coverage: 88.83%.
- Questions with at least 60% token coverage: 27/27.
- Answer length compliance: 100% (28/28).
- Automated tests: 36 passed.

Token coverage is a diagnostic measure of word overlap and does not independently prove semantic correctness.

### Future improvements

- Expand the evaluation dataset with more complex and ambiguous questions.
- Improve detection of conflicting or outdated policy information.
- Add more tests for two-part questions and policy exceptions.
- Compare BM25 retrieval with embedding-based and hybrid retrieval.
- Consider an optional LLM layer after deterministic retrieval.

### AI tool usage

I used ChatGPT as a development assistant to understand the assignment, discuss retrieval approaches, troubleshoot errors, review code and improve answer extraction. I ran the implementation and tests locally, inspected the handbook evidence and evaluated the results. The core assistant uses deterministic Python and BM25 retrieval; no LLM is used to generate its answers.