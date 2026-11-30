---
name: generate-pcb-report
description: Generate and persist a downloadable PDF report from the authenticated user's historical PCB inspection results, including totals, defect distribution, confidence summary, and task details. Use for history summaries, statistics, exports, PDF requests, quality reports, date-range reports, or downloadable inspection artifacts.
---

# Generate a PCB Inspection Report

## Workflow

1. Extract the requested title, start date, end date, and task limit.
2. Reject a start date later than the end date.
3. Invoke `generate_history_pdf` to query history and create the actual PDF.
4. Verify that the tool reports `success`, a report ID, summary data, and a download URL.
5. Confirm that chat-uploaded single-image and multi-image tasks are included in the same user-scoped history.
6. Return the artifact information in Chinese.

## Output Contract

- Include the report ID.
- Include the number of inspection tasks, checked images, and total defects when returned.
- Include the API download URL exactly as returned.
- Mention failures or object-storage warnings accurately.
- Treat report generation as complete only after a PDF file exists.

## PDF Requirements

- Use the historical records owned by the authenticated user.
- Preserve Chinese text, readable tables, A4 layout, page numbers, and section hierarchy.
- Include an execution summary, defect distribution, task details, deterministic review guidance, representative annotated images, and interpretation notice.

## Guardrails

- Do not fabricate historical counts, report IDs, file paths, or URLs.
- Do not include another user's inspections.
- Do not return a text-only substitute when the user requested PDF.
- Do not bypass `report:generate` permission checks.
