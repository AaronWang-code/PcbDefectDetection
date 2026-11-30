from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.wiring import create_orchestrator
from app.config.settings import settings
from app.core.http import fail, ok
from app.core.security import permission
from app.database.session import get_db
from app.entity.models import AgentConversation, AgentMessage, InspectionReport, User
from app.services.llm import AgentConfigurationError
from app.services.reporting import create_history_report, report_data
from app.storage.minio_store import store


router = APIRouter()


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None
    inspection_task_id: int | None = None


class ReportCreateRequest(BaseModel):
    title: str = Field(default="PCB 历史检查报告", min_length=1, max_length=200)
    date_from: date | None = None
    date_to: date | None = None
    limit: int = Field(default=200, ge=1, le=1000)


def _conversation(conversation_id: int, user: User, db: Session) -> AgentConversation:
    item = db.get(AgentConversation, conversation_id)
    if not item:
        fail(404, "对话不存在")
    if item.user_id != user.id:
        fail(403, "无权访问该对话")
    return item


def _report(report_id: int, user: User, db: Session) -> InspectionReport:
    item = db.get(InspectionReport, report_id)
    if not item:
        fail(404, "报告不存在")
    role_names = {role.name for role in user.roles}
    if item.user_id != user.id and not role_names.intersection({"admin", "super_admin"}):
        fail(403, "无权访问该报告")
    return item


def conversation_data(item: AgentConversation) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def message_data(item: AgentMessage) -> dict:
    return {
        "id": item.id,
        "conversation_id": item.conversation_id,
        "role": item.role,
        "content": item.content,
        "agent_name": item.agent_name,
        "details": item.details,
        "created_at": item.created_at,
    }


@router.post("/agent/chat")
async def agent_chat(
    body: AgentChatRequest,
    user: User = Depends(permission("agent:chat")),
    db: Session = Depends(get_db),
):
    try:
        orchestrator = create_orchestrator(user)
    except AgentConfigurationError as exc:
        fail(503, str(exc))

    if body.conversation_id is None:
        conversation = AgentConversation(
            user_id=user.id, title=body.message.strip().replace("\n", " ")[:40]
        )
        db.add(conversation)
        db.flush()
    else:
        conversation = _conversation(body.conversation_id, user, db)

    previous = (
        db.query(AgentMessage)
        .filter(AgentMessage.conversation_id == conversation.id)
        .order_by(AgentMessage.id.desc())
        .limit(settings.agent_history_messages)
        .all()
    )
    history = [
        {"role": item.role, "content": item.content}
        for item in reversed(previous)
        if item.role in {"user", "assistant"}
    ]
    user_message = AgentMessage(
        conversation_id=conversation.id, role="user", content=body.message.strip()
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    try:
        result = await orchestrator.invoke(
            body.message.strip(), history=history, inspection_task_id=body.inspection_task_id
        )
    except Exception as exc:
        fail(502, f"Agent 执行失败：{exc}")

    assistant_message = AgentMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=result.content,
        agent_name=result.agent_name,
        details=jsonable_encoder(
            {"artifacts": result.artifacts, "tool_events": result.tool_events}
        ),
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)
    return ok(
        {
            "conversation": conversation_data(conversation),
            "message": message_data(assistant_message),
            "artifacts": result.artifacts,
            "tool_events": result.tool_events,
        }
    )


@router.get("/agent/conversations")
def conversations(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(permission("agent:chat")),
    db: Session = Depends(get_db),
):
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    query = db.query(AgentConversation).filter(AgentConversation.user_id == user.id)
    items = (
        query.order_by(AgentConversation.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return ok(
        {
            "items": [conversation_data(item) for item in items],
            "page": page,
            "page_size": page_size,
            "total": query.count(),
        }
    )


@router.get("/agent/conversations/{conversation_id}/messages")
def conversation_messages(
    conversation_id: int,
    user: User = Depends(permission("agent:chat")),
    db: Session = Depends(get_db),
):
    item = _conversation(conversation_id, user, db)
    messages = sorted(item.messages, key=lambda message: message.id)
    return ok(
        {
            "items": [message_data(message) for message in messages],
            "page": 1,
            "page_size": len(messages),
            "total": len(messages),
        }
    )


@router.delete("/agent/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    user: User = Depends(permission("agent:chat")),
    db: Session = Depends(get_db),
):
    item = _conversation(conversation_id, user, db)
    db.delete(item)
    db.commit()
    return ok(None, "对话已删除")


@router.post("/reports", status_code=201)
def create_report(
    body: ReportCreateRequest,
    user: User = Depends(permission("report:generate")),
    db: Session = Depends(get_db),
):
    if body.date_from and body.date_to and body.date_from > body.date_to:
        fail(422, "date_from 不能晚于 date_to")
    report = create_history_report(
        db,
        user.id,
        title=body.title,
        date_from=body.date_from,
        date_to=body.date_to,
        limit=body.limit,
    )
    return ok(report_data(report), "报告生成成功")


@router.get("/reports")
def reports(
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(permission("report:view")),
    db: Session = Depends(get_db),
):
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    query = db.query(InspectionReport).filter(InspectionReport.user_id == user.id)
    items = (
        query.order_by(InspectionReport.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return ok(
        {
            "items": [report_data(item) for item in items],
            "page": page,
            "page_size": page_size,
            "total": query.count(),
        }
    )


@router.get("/reports/{report_id}")
def report_detail(
    report_id: int,
    user: User = Depends(permission("report:view")),
    db: Session = Depends(get_db),
):
    return ok(report_data(_report(report_id, user, db)))


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: int,
    user: User = Depends(permission("report:view")),
    db: Session = Depends(get_db),
):
    item = _report(report_id, user, db)
    if item.status != "succeeded":
        fail(409, "报告尚未生成成功")
    if item.local_path and Path(item.local_path).is_file():
        return FileResponse(
            item.local_path,
            media_type="application/pdf",
            filename=f"pcb-inspection-report-{item.id}.pdf",
        )
    if item.object_key:
        return RedirectResponse(store.signed_url(item.object_key))
    fail(404, "报告文件不存在")
