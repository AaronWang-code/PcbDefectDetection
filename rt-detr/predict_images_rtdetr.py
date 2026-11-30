"""
RT-DETR 图片/文件夹推理脚本。

使用示例：
  python predict_images_rtdetr.py
  python predict_images_rtdetr.py --weights runs/train/rtdetr-AKConv/weights/best.pt --source dataset/images/test --output runs/predict/rtdetr-AKConv
  python predict_images_rtdetr.py --weights runs/train/rtdetr-AKConv/weights/best.pt --source D:/images --output D:/out --conf 0.3 --device 0
  python predict_images_rtdetr.py --no-eval-test

直接运行脚本时，会使用下面 DEFAULT_* 变量里的默认路径。
如果命令行传入 --weights、--source 或 --output，会覆盖这些默认路径。
脚本默认会在预测后评估 mAP；如果只想预测图片，运行时加 --no-eval-test。
"""

import os

# 必须放在导入 torch/ultralytics 之前，用于规避 Windows conda 环境里
# 偶发的 Intel OpenMP 重复加载报错。
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import argparse
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent

# 常用路径设置：只想改默认权重、输入图片文件夹、输出文件夹时，改这里即可。
DEFAULT_WEIGHTS = "runs/train/rtdetr-AKConv/weights/best.pt"
DEFAULT_SOURCE = "dataset/images/test"
DEFAULT_OUTPUT = "runs/predict/rtdetr-AKConv"
DEFAULT_EVAL_TEST = True


def find_default_weights(root: Path) -> Path | None:
    """在当前项目中查找最新的训练权重文件。"""
    patterns = (
        "runs/train/**/weights/best.pt",
        "runs/train/**/weights/last.pt",
        "weights/*.pt",
    )

    for pattern in patterns:
        candidates = [p for p in root.glob(pattern) if p.is_file()]
        if candidates:
            return max(candidates, key=lambda p: p.stat().st_mtime)

    return None


def parse_args():
    parser = argparse.ArgumentParser(description="对单张图片或图片文件夹执行 RT-DETR 推理。")

    parser.add_argument(
        "--weights",
        default=DEFAULT_WEIGHTS,
        help=f"训练得到的 .pt 权重路径；默认：{DEFAULT_WEIGHTS}",
    )
    parser.add_argument("--source", default=DEFAULT_SOURCE, help=f"待预测的图片文件或图片文件夹；默认：{DEFAULT_SOURCE}")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help=f"预测结果图片的保存目录；默认：{DEFAULT_OUTPUT}")
    parser.add_argument("--imgsz", type=int, default=640, help="推理输入图片尺寸。")
    parser.add_argument("--conf", type=float, default=0.25, help="置信度阈值。")
    parser.add_argument("--iou", type=float, default=0.7, help="IoU 阈值。")
    parser.add_argument("--device", default=None, help='推理设备，例如 "0" 或 "cpu"；默认由 Ultralytics 自动选择。')
    parser.add_argument("--save-txt", action="store_true", help="保存 YOLO 格式的 txt 预测标签。")
    parser.add_argument("--save-conf", action="store_true", help="在 txt 标签中保存置信度。")
    parser.add_argument("--save-crop", action="store_true", help="保存检测目标的裁剪图。")
    parser.add_argument("--line-width", type=int, default=None, help="检测框线宽。")
    parser.add_argument("--show-labels", action=argparse.BooleanOptionalAction, default=True, help="显示类别标签。")
    parser.add_argument("--show-conf", action=argparse.BooleanOptionalAction, default=True, help="显示置信度。")

    parser.add_argument(
        "--eval-test",
        action=argparse.BooleanOptionalAction,
        default=DEFAULT_EVAL_TEST,
        help="预测结束后同时计算 mAP 指标；默认开启，只预测图片时使用 --no-eval-test。",
    )
    parser.add_argument("--data", default="dataset/data.yaml", help="用于评估的数据集 yaml 文件。")
    parser.add_argument("--eval-split", default="test", choices=["train", "val", "test"], help="要评估的数据集划分。")
    parser.add_argument("--eval-output", default="runs/val/exp", help="评估结果保存目录。")
    parser.add_argument("--batch", type=int, default=4, help="评估 batch size。")

    return parser.parse_args()


def resolve_project_path(path_text: str | None) -> Path | None:
    if path_text is None or not path_text.strip():
        return None

    path = Path(path_text)
    if path.is_absolute():
        return path
    return ROOT / path


def print_detection_metrics(metrics):
    box = getattr(metrics, "box", None)
    if box is None:
        print("没有返回检测指标，请确认当前模型任务类型是否为 detect。")
        return

    print("评估指标：")
    print(f"Precision: {getattr(box, 'mp', 0.0):.4f}")
    print(f"Recall:    {getattr(box, 'mr', 0.0):.4f}")
    print(f"mAP50:     {getattr(box, 'map50', 0.0):.4f}")
    print(f"mAP50-95:  {getattr(box, 'map', 0.0):.4f}")


def main():
    args = parse_args()

    weights = resolve_project_path(args.weights) if args.weights else find_default_weights(ROOT)
    source = resolve_project_path(args.source)
    output = resolve_project_path(args.output)
    data = resolve_project_path(args.data)
    eval_output = resolve_project_path(args.eval_output)

    if weights is None:
        raise FileNotFoundError(
            "没有找到 .pt 权重文件。请先训练模型，或通过 --weights 指定权重路径，例如 runs/train/exp/weights/best.pt。"
        )
    if not weights.exists():
        raise FileNotFoundError(f"权重文件不存在：{weights}")
    if source is None or not source.exists():
        raise FileNotFoundError(f"待预测路径不存在：{source}")
    if output is None:
        raise ValueError("输出路径不能为空。")
    if args.eval_test and (data is None or not data.exists()):
        raise FileNotFoundError(f"数据集 yaml 文件不存在：{data}")

    try:
        from ultralytics import RTDETR
    except ModuleNotFoundError as exc:
        missing_name = exc.name or "未知模块"
        raise ModuleNotFoundError(
            f"当前 Python 环境缺少运行依赖：{missing_name}。"
            "请先安装 requirements.txt 中的依赖，并确认 torch 可以正常导入。"
        ) from exc

    model = RTDETR(str(weights))
    output.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()
    results = model.predict(
        source=str(source),
        imgsz=args.imgsz,
        conf=args.conf,
        iou=args.iou,
        device=args.device,
        project=str(output.parent),
        name=output.name,
        exist_ok=True,
        save=True,
        save_txt=args.save_txt,
        save_conf=args.save_conf,
        save_crop=args.save_crop,
        line_width=args.line_width,
        show_labels=args.show_labels,
        show_conf=args.show_conf,
        verbose=False,
    )
    elapsed = time.perf_counter() - start

    count = len(results)
    fps = count / elapsed if elapsed > 0 else 0.0
    ms_per_image = elapsed / count * 1000 if count else 0.0

    print(f"权重路径：       {weights}")
    print(f"输入路径：       {source}")
    print(f"输出路径：       {output}")
    print(f"图片数量：       {count}")
    print(f"总耗时：         {elapsed:.3f}s")
    print(f"平均 FPS：       {fps:.2f}")
    print(f"平均耗时：       {ms_per_image:.2f} ms/image")

    if args.eval_test:
        print()
        print(f"正在评估 {args.eval_split} 数据集划分...")
        eval_model = RTDETR(str(weights))
        val_kwargs = {
            "data": str(data),
            "split": args.eval_split,
            "imgsz": args.imgsz,
            "batch": args.batch,
            "project": str(eval_output.parent),
            "name": eval_output.name,
            "exist_ok": True,
        }
        if args.device is not None:
            val_kwargs["device"] = args.device
        try:
            metrics = eval_model.val(**val_kwargs)
        except Exception as exc:
            raise RuntimeError(f"评估失败：{exc}") from None
        print_detection_metrics(metrics)
        print(f"评估结果路径：{eval_output}")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ModuleNotFoundError, RuntimeError, ValueError) as exc:
        raise SystemExit(f"错误：{exc}") from None
