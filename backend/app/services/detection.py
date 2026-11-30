from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from PIL import Image
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.database.session import SessionLocal
from app.entity.models import Defect, InspectionTask, ModelVersion
from app.storage.minio_store import store


CLASS_NAMES_CN = {
    "Missing_hole": "缺孔",
    "Mouse_bite": "鼠咬",
    "Open_circuit": "开路",
    "Short": "短路",
    "Spur": "毛刺",
    "Spurious_copper": "多余铜",
}


def _model_spec(architecture: str | None) -> tuple[str, Path, Path]:
    normalized = (architecture or "yolo11l").lower()
    if normalized.startswith("rtdetr") or normalized.startswith("rt-detr"):
        return "rtdetr", settings.model_roots["rtdetr"], settings.rtdetr_weights_path
    return "yolo11l", settings.model_roots["yolo11l"], settings.weights_path


def _resolve_weights_path(path: str | Path | None, architecture: str | None = None) -> Path:
    if path:
        return settings.resolve_path(path)
    return _model_spec(architecture)[2]


def model_ready(weights_path: Path | None = None) -> bool:
    return (weights_path or settings.weights_path).is_file()


def model_readiness() -> dict[str, bool]:
    return {
        "yolo11l": model_ready(settings.weights_path),
        "rtdetr": model_ready(settings.rtdetr_weights_path),
    }


def _run_worker(
    *,
    architecture: str,
    model_root: Path,
    weights_path: Path,
    image_path: Path,
    annotated_path: Path,
    output_path: Path,
    conf: float,
    iou: float,
    image_size: int,
) -> list[dict]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        [str(model_root), str(Path(__file__).resolve().parents[2]), environment.get("PYTHONPATH", "")]
    )
    command = [
        str(settings.rtdetr_python_path) if architecture == "rtdetr" and settings.rtdetr_python_path else sys.executable,
        "-m",
        "app.services.model_worker",
        "--architecture",
        architecture,
        "--model-root",
        str(model_root),
        "--weights",
        str(weights_path),
        "--image",
        str(image_path),
        "--annotated",
        str(annotated_path),
        "--output",
        str(output_path),
        "--conf",
        str(conf),
        "--iou",
        str(iou),
        "--image-size",
        str(image_size),
    ]
    completed = subprocess.run(
        command,
        cwd=str(Path(__file__).resolve().parents[2]),
        env=environment,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout).strip()
        raise RuntimeError(f"{architecture} 推理失败：{details[-4000:]}")
    if not output_path.is_file() or not annotated_path.is_file():
        raise RuntimeError(f"{architecture} 推理未生成完整输出")
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    return payload.get("detections", [])


def run_task(task_id: int):
    db: Session = SessionLocal()
    try:
        task = db.get(InspectionTask, task_id)
        if not task or task.status == "cancelled":
            return

        task.status, task.progress = "running", 10
        db.commit()

        version = db.get(ModelVersion, task.model_version_id) if task.model_version_id else None
        architecture, model_root, default_weights = _model_spec(version.model.architecture if version else None)
        weights_path = _resolve_weights_path(version.weights_path if version else None, architecture)
        if not model_ready(weights_path):
            task.status = "failed"
            task.failure_reason = f"模型权重不存在：{weights_path}"
            db.commit()
            return

        item = task.inputs[0]
        payload = store.get(item.original_object_key)
        image = Image.open(BytesIO(payload)).convert("RGB")
        item.width, item.height = image.size

        suffix = Path(item.original_object_key).suffix or ".jpg"
        work_dir = Path(__file__).resolve().parents[2] / "tmp" / f"task-{task.id}"
        work_dir.mkdir(parents=True, exist_ok=True)
        image_path = work_dir / f"input{suffix}"
        annotated_path = work_dir / "annotated.jpg"
        output_path = work_dir / "result.json"
        image_path.write_bytes(payload)

        detections = _run_worker(
            architecture=architecture,
            model_root=model_root,
            weights_path=weights_path if weights_path else default_weights,
            image_path=image_path,
            annotated_path=annotated_path,
            output_path=output_path,
            conf=task.conf_threshold,
            iou=task.iou_threshold,
            image_size=task.image_size,
        )
        task.progress = 85

        item.annotated_object_key = store.put(
            f"tasks/{task.id}/annotated",
            annotated_path.read_bytes(),
            "image/jpeg",
            ".jpg",
        )

        for detection in detections:
            name = str(detection.get("class_name", "unknown"))
            xyxy = [round(float(value), 2) for value in detection.get("bbox", [])]
            if len(xyxy) != 4:
                continue
            x1, y1, x2, y2 = [int(max(0, value)) for value in xyxy]
            x2 = min(x2, item.width or x2)
            y2 = min(y2, item.height or y2)
            crop_key = None
            if x2 > x1 and y2 > y1:
                crop = image.crop((x1, y1, x2, y2))
                crop_bytes = BytesIO()
                crop.save(crop_bytes, format="JPEG", quality=90)
                crop_key = store.put(
                    f"tasks/{task.id}/crops",
                    crop_bytes.getvalue(),
                    "image/jpeg",
                    ".jpg",
                )
            db.add(
                Defect(
                    input_id=item.id,
                    class_name=name,
                    class_name_cn=CLASS_NAMES_CN.get(name, name),
                    confidence=float(detection.get("confidence", 0.0)),
                    bbox=xyxy,
                    crop_object_key=crop_key,
                )
            )

        task.total_defects = len(detections)
        task.progress = 100
        task.status = "succeeded"
        task.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        task = db.get(InspectionTask, task_id)
        if task:
            task.status = "failed"
            task.failure_reason = str(exc)
            db.commit()
    finally:
        db.close()
