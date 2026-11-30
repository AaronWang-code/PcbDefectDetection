from datetime import datetime, timezone

from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
from app.entity.models import Defect, InspectionInput, InspectionTask, User
from app.services.reporting import collect_inspection_history, render_inspection_report


def _sample_data():
    return {
        "generated_at": datetime(2026, 7, 15, 8, 30, tzinfo=timezone.utc),
        "date_from": None,
        "date_to": None,
        "summary": {
            "task_count": 2,
            "total_images": 3,
            "succeeded_count": 1,
            "failed_count": 1,
            "total_defects": 3,
            "average_confidence": 0.9123,
            "defect_distribution": {"短路": 2, "缺孔": 1},
        },
        "records": [
            {
                "task_id": 12,
                "total_inputs": 2,
                "created_at": datetime(2026, 7, 15, 7, 20, tzinfo=timezone.utc),
                "board_no": "PCB-001",
                "batch_no": "BATCH-A",
                "status": "succeeded",
                "defect_count": 3,
                "defect_types": {"短路": 2, "缺孔": 1},
            }
        ],
    }


def test_render_inspection_report_creates_readable_pdf(tmp_path):
    output = tmp_path / "inspection-report.pdf"

    render_inspection_report(_sample_data(), output, "PCB 历史检查报告")

    assert output.exists()
    assert output.stat().st_size > 5000
    reader = PdfReader(str(output))
    assert len(reader.pages) >= 1
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "PCB" in text
    assert "PCB-001" in text


def test_collect_inspection_history_aggregates_user_results():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    user = User(username="tester", email="tester@example.com", password_hash="hash")
    session.add(user)
    session.flush()
    task = InspectionTask(
        user_id=user.id,
        scene_id=1,
        status="succeeded",
        task_type="batch",
        total_inputs=2,
        total_defects=1,
    )
    session.add(task)
    session.flush()
    item = InspectionInput(task_id=task.id, original_object_key="tasks/input/test.jpg")
    second_item = InspectionInput(task_id=task.id, original_object_key="tasks/input/second.jpg")
    session.add_all([item, second_item])
    session.flush()
    session.add(
        Defect(
            input_id=item.id,
            class_name="Short",
            class_name_cn="短路",
            confidence=0.93,
            bbox=[1, 2, 30, 40],
        )
    )
    session.commit()

    data = collect_inspection_history(session, user.id)

    assert data["summary"]["task_count"] == 1
    assert data["summary"]["total_images"] == 2
    assert data["summary"]["total_defects"] == 1
    assert data["summary"]["defect_distribution"] == {"短路": 1}
    assert data["summary"]["recommendations"][0]["class_name"] == "Short"
    assert data["summary"]["recommendations"][0]["priority"] == "高"
    assert data["records"][0]["task_id"] == task.id
    assert data["records"][0]["total_inputs"] == 2
    assert len(data["records"][0]["inputs"]) == 2
    assert data["records"][0]["inputs"][1]["defect_count"] == 0
    assert data["records"][0]["original_object_key"] == "tasks/input/test.jpg"
