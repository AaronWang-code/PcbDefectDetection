---
name: detect-pcb-defects
description: Inspect an existing PCB inspection task with the trained YOLO model and return verified defect classes, confidence scores, bounding boxes, status, and annotated-image artifacts. Use for image inspection, PCB defect detection, object recognition, task-result lookup, or requests mentioning a detection task ID.
---

# Detect PCB Defects

## Workflow

1. Obtain the inspection `task_id` from the request or bound API context.
2. If it is missing, explain that the image must first be uploaded through `POST /api/v1/inspection-tasks`.
3. Invoke `run_yolo_detection` exactly once with the resolved task ID.
4. Read task type, status, progress, failure reason, total inputs, per-image results, total defects, classes, confidence values, and bounding boxes from its JSON output.
5. Read any returned `guidance` as review guidance, not as a confirmed root cause.
6. Summarize the verified result in Chinese.

## Output Contract

- Include the task ID and final task status.
- Include the image count and total defect count.
- For a batch task, group observations by `input_index` and preserve every original/annotated image URL.
- For each defect, include `class_name`, `class_name_cn`, `confidence`, and `bbox` when returned.
- Preserve annotated-image URLs when returned.
- Clearly separate YOLO observations from review and process recommendations.
- Report a failed or running task accurately instead of presenting it as completed.

## Guardrails

- Do not infer detections from the filename, user description, or prior conversation.
- Do not fabricate boxes, confidence values, image URLs, or class names.
- Do not bypass ownership and `detection:task:create` permission checks.
- Reuse a succeeded task result; run YOLO only for states allowed by the detection adapter.
