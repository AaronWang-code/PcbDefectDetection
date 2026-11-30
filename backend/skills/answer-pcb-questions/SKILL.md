---
name: answer-pcb-questions
description: Answer PCB defect, manufacturing, inspection, repair, and YOLO-result questions by retrieving the local PCB knowledge base first and grounding the response in returned passages. Use for questions about defect causes, terminology, process guidance, remediation, thresholds, confidence, or bounding boxes.
---

# Answer PCB Questions

## Workflow

1. Convert the user's question into a focused PCB retrieval query without changing its intent.
2. Invoke `search_pcb_knowledge` before drafting an answer.
3. Read the returned passages, source filenames, page numbers, and retrieval scores.
4. Answer only claims supported by those passages.
5. End with the source filenames used.

## Retrieval Rules

- Accept lexical retrieval when embeddings are disabled for an OpenAI-compatible provider such as DeepSeek.
- Prefer passages that directly mention the requested defect, process, or result field.
- Treat an empty result list as insufficient evidence.

## Output Contract

- Give a direct Chinese answer first.
- Distinguish model confidence from product quality or pass rate.
- State uncertainty when the knowledge base is incomplete.
- List unique source filenames without inventing citations.

## Guardrails

- Do not answer from general model memory when retrieval contradicts it or provides no support.
- Do not claim that a repair is approved without a cited process rule.
- Do not expose document paths beyond the returned source filename.
- Do not bypass `knowledge:search` permission checks.
