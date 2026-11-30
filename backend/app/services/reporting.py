from collections import Counter
from datetime import date, datetime, time, timezone
from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image as ReportImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.entity.models import InspectionReport, InspectionTask
from app.services.defect_guidance import guidance_for_defects
from app.storage.minio_store import store


PRIMARY = colors.HexColor("#123B5D")
ACCENT = colors.HexColor("#0F8B8D")
LIGHT_BLUE = colors.HexColor("#EAF3F8")
LIGHT_GRAY = colors.HexColor("#F4F6F8")
TEXT = colors.HexColor("#243442")


def _register_fonts() -> tuple[str, str]:
    regular_candidates = [
        settings.pdf_font_path,
        "C:/Windows/Fonts/NotoSansSC-VF.ttf",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    ]
    bold_candidates = [
        "C:/Windows/Fonts/msyhbd.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    ]
    regular_name = "PCBReportRegular"
    bold_name = "PCBReportBold"
    for candidate in regular_candidates:
        if candidate and Path(candidate).exists():
            try:
                pdfmetrics.registerFont(TTFont(regular_name, candidate))
                break
            except Exception:
                continue
    else:
        regular_name = "STSong-Light"
        if regular_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(UnicodeCIDFont(regular_name))
    for candidate in bold_candidates:
        if Path(candidate).exists():
            try:
                pdfmetrics.registerFont(TTFont(bold_name, candidate))
                break
            except Exception:
                continue
    else:
        bold_name = regular_name
    return regular_name, bold_name


def _date_bounds(date_from: date | None, date_to: date | None):
    start = datetime.combine(date_from, time.min, tzinfo=timezone.utc) if date_from else None
    end = datetime.combine(date_to, time.max, tzinfo=timezone.utc) if date_to else None
    return start, end


def collect_inspection_history(
    db: Session,
    user_id: int,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 200,
) -> dict:
    start, end = _date_bounds(date_from, date_to)
    query = db.query(InspectionTask).filter(InspectionTask.user_id == user_id)
    if start:
        query = query.filter(InspectionTask.created_at >= start)
    if end:
        query = query.filter(InspectionTask.created_at <= end)
    tasks = query.order_by(InspectionTask.created_at.desc()).limit(min(max(limit, 1), 1000)).all()

    class_counter: Counter[str] = Counter()
    raw_class_counter: Counter[str] = Counter()
    confidences: list[float] = []
    records = []
    for task in tasks:
        ordered_inputs = sorted(task.inputs, key=lambda item: item.id)
        input_records = []
        defects = []
        for input_index, item in enumerate(ordered_inputs):
            item_defects = list(item.defects)
            defects.extend(item_defects)
            input_records.append(
                {
                    "input_id": item.id,
                    "input_index": input_index,
                    "defect_count": len(item_defects),
                    "defect_types": dict(
                        Counter(
                            defect.class_name_cn or defect.class_name for defect in item_defects
                        )
                    ),
                    "defects": [
                        {
                            "class_name": defect.class_name,
                            "class_name_cn": defect.class_name_cn or defect.class_name,
                            "confidence": round(float(defect.confidence), 4),
                            "bbox": defect.bbox,
                        }
                        for defect in item_defects
                    ],
                    "original_object_key": item.original_object_key,
                    "annotated_object_key": item.annotated_object_key,
                }
            )
        for defect in defects:
            class_counter[defect.class_name_cn or defect.class_name] += 1
            raw_class_counter[defect.class_name] += 1
            confidences.append(float(defect.confidence))
        first_input = ordered_inputs[0] if ordered_inputs else None
        records.append(
            {
                "task_id": task.id,
                "task_type": task.task_type,
                "total_inputs": len(ordered_inputs),
                "created_at": task.created_at,
                "board_no": task.board_no or "-",
                "batch_no": task.batch_no or "-",
                "status": task.status,
                "defect_count": len(defects),
                "defect_types": dict(Counter(d.class_name_cn or d.class_name for d in defects)),
                "defects": [
                    {
                        "class_name": defect.class_name,
                        "class_name_cn": defect.class_name_cn or defect.class_name,
                        "confidence": round(float(defect.confidence), 4),
                        "bbox": defect.bbox,
                    }
                    for defect in defects
                ],
                "inputs": input_records,
                "original_object_key": first_input.original_object_key if first_input else None,
                "annotated_object_key": first_input.annotated_object_key if first_input else None,
            }
        )

    summary = {
        "task_count": len(tasks),
        "total_images": sum(record["total_inputs"] for record in records),
        "succeeded_count": sum(task.status == "succeeded" for task in tasks),
        "failed_count": sum(task.status == "failed" for task in tasks),
        "total_defects": sum(class_counter.values()),
        "average_confidence": round(sum(confidences) / len(confidences), 4) if confidences else 0,
        "defect_distribution": dict(class_counter.most_common()),
        "recommendations": guidance_for_defects(raw_class_counter.keys()),
    }
    return {
        "generated_at": datetime.now(timezone.utc),
        "date_from": date_from,
        "date_to": date_to,
        "summary": summary,
        "records": records,
    }


def _paragraph(value, style):
    return Paragraph(escape(str(value if value is not None else "-")), style)


def _stored_report_image(
    object_key: str | None,
    max_width: float = 175 * mm,
    max_height: float = 95 * mm,
):
    if not object_key:
        return None
    try:
        image = ReportImage(BytesIO(store.get(object_key)))
    except Exception:
        return None
    scale = min(max_width / image.imageWidth, max_height / image.imageHeight, 1)
    image.drawWidth = image.imageWidth * scale
    image.drawHeight = image.imageHeight * scale
    image.hAlign = "CENTER"
    return image


def render_inspection_report(data: dict, output_path: Path, title: str) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    regular_font, bold_font = _register_fonts()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=23,
        leading=30,
        textColor=PRIMARY,
        alignment=TA_LEFT,
        spaceAfter=4 * mm,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName=regular_font,
        fontSize=9,
        leading=14,
        textColor=colors.HexColor("#607483"),
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontName=bold_font,
        fontSize=14,
        leading=20,
        textColor=PRIMARY,
        spaceBefore=6 * mm,
        spaceAfter=3 * mm,
    )
    body_style = ParagraphStyle(
        "BodyCN",
        parent=styles["BodyText"],
        fontName=regular_font,
        fontSize=9,
        leading=15,
        textColor=TEXT,
    )
    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=body_style,
        fontName=bold_font,
        fontSize=8,
        textColor=colors.white,
        alignment=TA_CENTER,
    )
    table_cell_style = ParagraphStyle(
        "TableCell", parent=body_style, fontSize=8, leading=11, alignment=TA_CENTER
    )

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=20 * mm,
        bottomMargin=17 * mm,
        title=title,
        author="PCBGuard",
    )
    story = [
        Paragraph(escape(title), title_style),
        Paragraph("PCBGuard 智能检查中心 - 历史结果汇总", subtitle_style),
        Spacer(1, 4 * mm),
    ]

    generated_at: datetime = data["generated_at"]
    date_from = data.get("date_from")
    date_to = data.get("date_to")
    period = f"{date_from or '最早记录'} - {date_to or '当前'}"
    info = Table(
        [
            [_paragraph("报告周期", table_cell_style), _paragraph(period, table_cell_style)],
            [
                _paragraph("生成时间", table_cell_style),
                _paragraph(
                    generated_at.astimezone().strftime("%Y-%m-%d %H:%M:%S"), table_cell_style
                ),
            ],
        ],
        colWidths=[35 * mm, 140 * mm],
    )
    info.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5E1E8")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend([info, Paragraph("一、执行摘要", section_style)])

    summary = data["summary"]
    summary_rows = [
        [
            _paragraph("检查任务", table_header_style),
            _paragraph("检查图片", table_header_style),
            _paragraph("成功", table_header_style),
            _paragraph("失败", table_header_style),
            _paragraph("缺陷总数", table_header_style),
            _paragraph("平均置信度", table_header_style),
        ],
        [
            _paragraph(summary["task_count"], table_cell_style),
            _paragraph(summary.get("total_images", 0), table_cell_style),
            _paragraph(summary["succeeded_count"], table_cell_style),
            _paragraph(summary["failed_count"], table_cell_style),
            _paragraph(summary["total_defects"], table_cell_style),
            _paragraph(f"{summary['average_confidence']:.2%}", table_cell_style),
        ],
    ]
    summary_table = Table(summary_rows, colWidths=[175 / 6 * mm] * 6)
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.6, PRIMARY),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CFD9DF")),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(summary_table)

    story.append(Paragraph("二、缺陷类型分布", section_style))
    distribution = summary["defect_distribution"]
    if distribution:
        dist_rows = [
            [
                _paragraph("缺陷类型", table_header_style),
                _paragraph("数量", table_header_style),
                _paragraph("占比", table_header_style),
            ]
        ]
        total = max(summary["total_defects"], 1)
        for name, count in distribution.items():
            dist_rows.append(
                [
                    _paragraph(name, table_cell_style),
                    _paragraph(count, table_cell_style),
                    _paragraph(f"{count / total:.1%}", table_cell_style),
                ]
            )
        dist_table = Table(dist_rows, colWidths=[90 * mm, 40 * mm, 45 * mm], repeatRows=1)
        dist_table.setStyle(_standard_table_style())
        story.append(dist_table)
    else:
        story.append(Paragraph("所选周期内没有已识别缺陷。", body_style))

    story.append(Paragraph("三、历史检查明细", section_style))
    records = data["records"]
    if records:
        record_rows = [
            [
                _paragraph("任务 ID", table_header_style),
                _paragraph("图片", table_header_style),
                _paragraph("检查时间", table_header_style),
                _paragraph("板号", table_header_style),
                _paragraph("批次", table_header_style),
                _paragraph("状态", table_header_style),
                _paragraph("缺陷", table_header_style),
                _paragraph("类型分布", table_header_style),
            ]
        ]
        for record in records:
            created = record["created_at"]
            created_text = created.astimezone().strftime("%Y-%m-%d %H:%M") if created else "-"
            type_text = (
                "、".join(f"{name}:{count}" for name, count in record["defect_types"].items())
                or "-"
            )
            record_rows.append(
                [
                    _paragraph(record["task_id"], table_cell_style),
                    _paragraph(record.get("total_inputs", 1), table_cell_style),
                    _paragraph(created_text, table_cell_style),
                    _paragraph(record["board_no"], table_cell_style),
                    _paragraph(record["batch_no"], table_cell_style),
                    _paragraph(record["status"], table_cell_style),
                    _paragraph(record["defect_count"], table_cell_style),
                    _paragraph(type_text, table_cell_style),
                ]
            )
        record_table = Table(
            record_rows,
            colWidths=[14 * mm, 12 * mm, 27 * mm, 22 * mm, 22 * mm, 20 * mm, 13 * mm, 45 * mm],
            repeatRows=1,
        )
        record_table.setStyle(_standard_table_style())
        story.append(record_table)
    else:
        story.append(Paragraph("所选周期内没有检查记录。", body_style))

    recommendations = summary.get("recommendations", [])
    if recommendations:
        story.append(Paragraph("缺陷处置建议", section_style))
        recommendation_rows = [
            [
                _paragraph("缺陷", table_header_style),
                _paragraph("优先级", table_header_style),
                _paragraph("可能成因", table_header_style),
                _paragraph("复核与处置", table_header_style),
            ]
        ]
        for guidance in recommendations:
            recommendation_rows.append(
                [
                    _paragraph(guidance["class_name_cn"], table_cell_style),
                    _paragraph(guidance["priority"], table_cell_style),
                    _paragraph("；".join(guidance["causes"]), table_cell_style),
                    _paragraph("；".join(guidance["actions"]), table_cell_style),
                ]
            )
        recommendation_table = Table(
            recommendation_rows,
            colWidths=[24 * mm, 18 * mm, 64 * mm, 69 * mm],
            repeatRows=1,
        )
        recommendation_table.setStyle(_standard_table_style())
        story.append(recommendation_table)

    preview_inputs = []
    for record in records:
        record_inputs = record.get("inputs") or [
            {
                "input_index": 0,
                "defect_types": record.get("defect_types", {}),
                "annotated_object_key": record.get("annotated_object_key"),
                "original_object_key": record.get("original_object_key"),
            }
        ]
        for input_record in record_inputs:
            if input_record.get("annotated_object_key") or input_record.get("original_object_key"):
                preview_inputs.append({"task_id": record["task_id"], **input_record})
            if len(preview_inputs) >= 6:
                break
        if len(preview_inputs) >= 6:
            break
    if preview_inputs:
        story.append(Paragraph("代表性检测图像", section_style))
        story.append(
            Paragraph(
                "以下展示最近任务的标注图，最多六张；聊天中上传并完成检测的图片也包含在内。",
                body_style,
            )
        )
        for input_record in preview_inputs:
            report_image = _stored_report_image(
                input_record.get("annotated_object_key") or input_record.get("original_object_key")
            )
            if report_image is None:
                continue
            defect_summary = (
                "、".join(
                    f"{name} {count} 个"
                    for name, count in input_record.get("defect_types", {}).items()
                )
                or "未检出缺陷"
            )
            story.append(
                KeepTogether(
                    [
                        Spacer(1, 3 * mm),
                        _paragraph(
                            f"任务 #{input_record['task_id']} / 图片 {input_record.get('input_index', 0) + 1} - {defect_summary}",
                            subtitle_style,
                        ),
                        Spacer(1, 1.5 * mm),
                        report_image,
                    ]
                )
            )

    notes = KeepTogether(
        [
            Paragraph("四、说明", section_style),
            Paragraph(
                "本报告依据 PCBGuard 数据库中的历史检查任务自动生成。缺陷数量与置信度来自 YOLO 推理结果，人工复核结果应作为最终质量判定依据。",
                body_style,
            ),
        ]
    )
    story.append(notes)

    def draw_page(canvas, document):
        canvas.saveState()
        width, height = A4
        canvas.setFillColor(PRIMARY)
        canvas.rect(0, height - 8 * mm, width, 8 * mm, fill=1, stroke=0)
        canvas.setFont(regular_font, 8)
        canvas.setFillColor(colors.HexColor("#607483"))
        canvas.drawString(16 * mm, 9 * mm, "PCBGuard Inspection Intelligence")
        canvas.drawRightString(width - 16 * mm, 9 * mm, f"第 {document.page} 页")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return output_path


def _standard_table_style() -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CED9DF")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]
    )


def create_history_report(
    db: Session,
    user_id: int,
    title: str = "PCB 历史检查报告",
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 200,
) -> InspectionReport:
    filters = {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "limit": limit,
    }
    report = InspectionReport(user_id=user_id, title=title, filters=filters)
    db.add(report)
    db.commit()
    db.refresh(report)
    try:
        data = collect_inspection_history(db, user_id, date_from, date_to, limit)
        output_path = settings.report_path / f"inspection-report-{report.id}.pdf"
        render_inspection_report(data, output_path, title)
        summary = dict(data["summary"])
        try:
            report.object_key = store.put(
                f"reports/{user_id}", output_path.read_bytes(), "application/pdf", ".pdf"
            )
        except Exception as exc:
            summary["object_store_warning"] = str(exc)
        report.local_path = str(output_path)
        report.summary = summary
        report.status = "succeeded"
        report.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(report)
        return report
    except Exception as exc:
        report.status = "failed"
        report.failure_reason = str(exc)
        report.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise


def report_data(report: InspectionReport) -> dict:
    return {
        "id": report.id,
        "title": report.title,
        "status": report.status,
        "filters": report.filters,
        "summary": report.summary,
        "failure_reason": report.failure_reason,
        "download_url": f"/api/v1/reports/{report.id}/download"
        if report.status == "succeeded"
        else None,
        "object_url": store.signed_url(report.object_key) if report.object_key else None,
        "created_at": report.created_at,
        "completed_at": report.completed_at,
    }
