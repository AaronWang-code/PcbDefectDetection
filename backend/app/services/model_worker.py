"""Run one detection in an isolated model environment.

The two bundled model projects both provide a top-level ``ultralytics``
package.  This worker is launched with a model-specific ``PYTHONPATH`` so a
YOLO and an RT-DETR task cannot contaminate one another through Python's
module cache.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def _names_for_result(result) -> dict[int, str]:
    names = getattr(result, "names", {}) or {}
    if isinstance(names, dict):
        return {int(key): str(value) for key, value in names.items()}
    return {index: str(value) for index, value in enumerate(names)}


def run(args: argparse.Namespace) -> None:
    model_root = Path(args.model_root).resolve()
    image_path = Path(args.image).resolve()
    annotated_path = Path(args.annotated).resolve()
    output_path = Path(args.output).resolve()

    if not model_root.exists():
        raise FileNotFoundError(f"模型代码目录不存在：{model_root}")
    if not image_path.exists():
        raise FileNotFoundError(f"输入图片不存在：{image_path}")
    if not Path(args.weights).exists():
        raise FileNotFoundError(f"模型权重不存在：{args.weights}")

    # The subprocess receives the model directory first in PYTHONPATH, but
    # this explicit insertion also makes direct execution deterministic.
    import sys

    sys.path.insert(0, str(model_root))
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

    if args.architecture == "rtdetr":
        from ultralytics import RTDETR

        model = RTDETR(str(Path(args.weights).resolve()))
    else:
        from ultralytics import YOLO

        model = YOLO(str(Path(args.weights).resolve()))

    results = model.predict(
        source=str(image_path),
        conf=args.conf,
        iou=args.iou,
        imgsz=args.image_size,
        device=args.device or None,
        verbose=False,
    )
    if not results:
        raise RuntimeError("模型没有返回检测结果")

    result = results[0]
    annotated_path.parent.mkdir(parents=True, exist_ok=True)
    plotted = result.plot()
    try:
        import cv2

        if not cv2.imwrite(str(annotated_path), plotted):
            raise RuntimeError(f"标注图保存失败：{annotated_path}")
    except ImportError as exc:
        raise RuntimeError("模型环境缺少 OpenCV，无法保存标注图") from exc

    names = _names_for_result(result)
    boxes = getattr(result, "boxes", None)
    detections: list[dict] = []
    if boxes is not None:
        for index in range(len(boxes)):
            class_id = int(boxes.cls[index].item())
            detections.append(
                {
                    "class_id": class_id,
                    "class_name": names.get(class_id, str(class_id)),
                    "confidence": float(boxes.conf[index].item()),
                    "bbox": [round(float(value), 2) for value in boxes.xyxy[index].tolist()],
                }
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps({"detections": detections}, ensure_ascii=False),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--architecture", choices=("yolo11l", "rtdetr"), required=True)
    parser.add_argument("--model-root", required=True)
    parser.add_argument("--weights", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--annotated", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.45)
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--device", default="")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
