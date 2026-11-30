import asyncio
from datetime import date
from pathlib import Path
from typing import Callable

import yaml
from sqlalchemy.orm import Session

from app.agent.ports import AgentUserContext
from app.database.session import SessionLocal
from app.entity.models import InspectionTask
from app.services.detection import run_task
from app.services.defect_guidance import guidance_for_defects
from app.services.knowledge import KnowledgeService, knowledge_service
from app.services.reporting import create_history_report, report_data
from app.storage.minio_store import store


SessionFactory = Callable[[], Session]


class FileInstructionAdapter:
    """Load AGENTS.md eagerly and SKILL.md bodies through progressive disclosure."""

    def __init__(self, instructions_path: Path, skills_path: Path):
        self.instructions_path = instructions_path
        self.skills_path = skills_path

    @staticmethod
    def _parse_skill(path: Path) -> tuple[dict, str]:
        content = path.read_text(encoding="utf-8")
        parts = content.split("---", 2)
        if len(parts) != 3 or parts[0].strip():
            raise ValueError(f"Skill frontmatter 无效：{path}")
        metadata = yaml.safe_load(parts[1]) or {}
        if set(metadata) != {"name", "description"}:
            raise ValueError(f"Skill frontmatter 只能包含 name 和 description：{path}")
        if not isinstance(metadata["name"], str) or not isinstance(metadata["description"], str):
            raise ValueError(f"Skill name 和 description 必须是字符串：{path}")
        if metadata["name"] != path.parent.name:
            raise ValueError(f"Skill name 必须与目录名一致：{path}")
        return metadata, parts[2].strip()

    def _skills(self) -> list[tuple[dict, str]]:
        if not self.skills_path.is_dir():
            raise FileNotFoundError(f"Skills 目录不存在：{self.skills_path}")
        skills = []
        for path in sorted(self.skills_path.glob("*/SKILL.md")):
            skills.append(self._parse_skill(path))
        if not skills:
            raise FileNotFoundError(f"Skills 目录中没有 SKILL.md：{self.skills_path}")
        return skills

    def supervisor_context(self) -> str:
        if not self.instructions_path.is_file():
            raise FileNotFoundError(f"AGENTS.md 不存在：{self.instructions_path}")
        instructions = self.instructions_path.read_text(encoding="utf-8").strip()
        catalog = "\n".join(
            f"- `{metadata['name']}`: {metadata['description']}" for metadata, _ in self._skills()
        )
        return (
            f"# Persistent Requirements from AGENTS.md\n\n{instructions}\n\n"
            f"# Available Skill Metadata\n\n{catalog}"
        )

    def skill_context(self, skill_name: str) -> str:
        for metadata, body in self._skills():
            if metadata["name"] == skill_name:
                return (
                    f"# Activated Skill: {skill_name}\n\n"
                    f"Description: {metadata['description']}\n\n{body}"
                )
        raise KeyError(f"未知 Skill：{skill_name}")


class YoloDetectionAdapter:
    """Detection port backed by the existing SQLAlchemy tasks and YOLO service."""

    def __init__(self, session_factory: SessionFactory = SessionLocal):
        self.session_factory = session_factory

    async def detect(self, user: AgentUserContext, task_id: int | None) -> dict:
        if task_id is None:
            return {
                "success": False,
                "error": "缺少 task_id。请先通过 /api/v1/inspection-tasks 上传图片创建检查任务。",
            }
        if not user.has_permission("detection:task:create"):
            return {"success": False, "error": "当前用户没有 detection:task:create 权限"}
        return await asyncio.to_thread(self._detect_sync, user, task_id)

    def _owned_task(self, db: Session, user: AgentUserContext, task_id: int) -> InspectionTask:
        task = db.get(InspectionTask, task_id)
        if not task:
            raise ValueError(f"检查任务 {task_id} 不存在")
        if not user.can_access_owner(task.user_id):
            raise PermissionError("无权访问该检查任务")
        return task

    def _detect_sync(self, user: AgentUserContext, task_id: int) -> dict:
        db = self.session_factory()
        try:
            task = self._owned_task(db, user, task_id)
            if task.status in {"queued", "failed"}:
                run_task(task.id)
                db.expire_all()
                task = self._owned_task(db, user, task_id)
            defects = []
            inputs = []
            for input_index, item in enumerate(sorted(task.inputs, key=lambda current: current.id)):
                input_defects = [
                    {
                        "id": defect.id,
                        "input_id": item.id,
                        "input_index": input_index,
                        "class_name": defect.class_name,
                        "class_name_cn": defect.class_name_cn,
                        "confidence": round(float(defect.confidence), 6),
                        "bbox": defect.bbox,
                    }
                    for defect in item.defects
                ]
                inputs.append(
                    {
                        "input_id": item.id,
                        "input_index": input_index,
                        "original_url": store.signed_url(item.original_object_key),
                        "annotated_url": store.signed_url(item.annotated_object_key),
                        "width": item.width,
                        "height": item.height,
                        "defect_count": len(input_defects),
                        "defects": input_defects,
                    }
                )
                defects.extend(input_defects)
            return {
                "success": task.status == "succeeded",
                "task_id": task.id,
                "task_type": task.task_type,
                "status": task.status,
                "progress": task.progress,
                "total_inputs": len(inputs),
                "total_defects": task.total_defects,
                "failure_reason": task.failure_reason,
                "inputs": inputs,
                "defects": defects,
                "guidance": guidance_for_defects(defect["class_name"] for defect in defects),
            }
        finally:
            db.close()


class LangChainKnowledgeAdapter:
    """Knowledge port backed by the local LangChain RAG service."""

    def __init__(self, service: KnowledgeService = knowledge_service):
        self.service = service

    async def search(self, user: AgentUserContext, query: str, top_k: int = 5) -> dict:
        if not user.has_permission("knowledge:search"):
            return {
                "success": False,
                "query": query,
                "error": "当前用户没有 knowledge:search 权限",
                "results": [],
            }
        results = await asyncio.to_thread(self.service.search, query, top_k)
        return {"success": True, "query": query, "results": results}


class PdfHistoryReportAdapter:
    """Report port backed by SQLAlchemy history and the ReportLab PDF service."""

    def __init__(self, session_factory: SessionFactory = SessionLocal):
        self.session_factory = session_factory

    async def generate(
        self,
        user: AgentUserContext,
        title: str,
        date_from: date | None,
        date_to: date | None,
        limit: int,
    ) -> dict:
        if not user.has_permission("report:generate"):
            return {"success": False, "error": "当前用户没有 report:generate 权限"}
        if date_from and date_to and date_from > date_to:
            return {"success": False, "error": "date_from 不能晚于 date_to"}
        return await asyncio.to_thread(self._generate_sync, user, title, date_from, date_to, limit)

    def _generate_sync(
        self,
        user: AgentUserContext,
        title: str,
        date_from: date | None,
        date_to: date | None,
        limit: int,
    ) -> dict:
        db = self.session_factory()
        try:
            report = create_history_report(
                db,
                user.user_id,
                title=title,
                date_from=date_from,
                date_to=date_to,
                limit=limit,
            )
            return {"success": True, **report_data(report)}
        finally:
            db.close()
