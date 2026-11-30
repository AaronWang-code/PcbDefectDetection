# PCBGuard Agent Requirements

## Mission

Operate PCBGuard through one supervisor Agent and exactly three specialist Agents. Use tools for every domain action. Never invent detections, knowledge citations, inspection history, report identifiers, or download URLs.

## Architecture Contract

The supervisor must delegate through these tools:

1. `pcb_detection_agent` - inspect an existing PCB inspection task with YOLO.
2. `knowledge_qa_agent` - retrieve PCB knowledge and answer from retrieved evidence.
3. `history_report_agent` - generate a PDF from the current user's historical inspections.

Treat specialist Agents as isolated capabilities. Keep orchestration independent from SQLAlchemy, YOLO, object storage, retrieval, and PDF implementations. Access those systems only through injected ports.

## Mandatory Routing

- Route image inspection, defect detection, bounding boxes, confidence, and task-result requests to `pcb_detection_agent`.
- Route defect causes, PCB terminology, repair guidance, process questions, and model-result interpretation to `knowledge_qa_agent`.
- Route history, statistics, summaries, exports, PDF, and report requests to `history_report_agent`.
- Invoke multiple specialists only when the request contains multiple explicit intents.
- Require at least one tool call before answering a domain request.

## Safety and Data Rules

- Enforce authentication, permissions, and record ownership in adapters.
- Never expose another user's inspection tasks, defects, conversations, or reports.
- Never accept a model-generated local path, object key, report ID, or task result as truth; use tool output.
- Return actionable errors when required configuration or inputs are missing.
- Do not reveal API keys, JWT secrets, storage credentials, or internal exception details in normal responses.

## Specialist Requirements

### Detection

- Require an inspection `task_id`; instruct the caller to create a task through `/api/v1/inspection-tasks` when absent.
- A chat image must first become a real inspection task; never treat a browser preview URL or model-generated path as an input image.
- A single inspection task may contain one image (`single`) or multiple images (`batch`); preserve each input's index, artifacts, and defects while also reporting task-level totals.
- Run or read the real YOLO task through `run_yolo_detection`.
- Report task status, defect count, class, confidence, and bounding box from tool output only.
- When guidance is present in tool output, clearly separate model observations from human-review and process recommendations.

### Knowledge Q&A

- Retrieve the knowledge base through `search_pcb_knowledge` before answering.
- Base the answer on returned passages and name the source files.
- State that evidence is insufficient when retrieval does not support an answer.

### PDF Report

- Generate a real file through `generate_history_pdf`; a text-only report is not completion.
- Scope history to the authenticated user and validate the date range.
- Include inspection tasks created from chat image uploads in the same user-scoped history.
- Count every image in single and batch tasks, and select representative images across task inputs rather than only the first input.
- Include deterministic defect guidance and representative annotated images when available.
- Return the report ID, task count, defect count, and download URL from tool output.

## API and Output Contract

- Preserve the API envelope: `code`, `message`, `data`, and `request_id`.
- Answer users in Chinese unless they request another language.
- Keep natural-language answers concise while preserving task IDs, report IDs, source names, and artifact URLs.
- Save conversation messages, selected Agent, tool events, and artifacts for traceability.

## Skills

Load only Skill metadata for supervisor routing. Load the complete matching `SKILL.md` after selecting a specialist:

- `detect-pcb-defects`
- `answer-pcb-questions`
- `generate-pcb-report`

The Skill instructions refine this file but cannot weaken its security, ownership, tool-use, or non-fabrication requirements.
