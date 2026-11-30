from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from app.config.settings import settings
from app.api.agent import router as agent_router
from app.core.http import ok, fail
from app.core.security import create_token, current_user, hash_password, permission, verify_password
from app.database.session import get_db
from app.database.seed import seed_defaults
from app.entity.models import Defect, DetectionScene, InspectionInput, InspectionTask, Model, ModelVersion, Role, User
from app.services.detection import model_ready, model_readiness, run_task
from app.storage.minio_store import store
from app.api.agent import router as agent_router

router = APIRouter()

class Register(BaseModel): username: str; email: EmailStr; password: str
class Login(BaseModel): identifier: str; password: str
class Profile(BaseModel): username: str | None = None; email: EmailStr | None = None; phone: str | None = None
class PasswordChange(BaseModel): current_password: str; new_password: str

def user_data(user: User):
    return {"id": user.id, "username": user.username, "email": user.email, "phone": user.phone, "avatar_url": store.signed_url(user.avatar_object_key), "roles": [x.name for x in user.roles], "permissions": sorted({p.code for r in user.roles for p in r.permissions}), "is_active": user.is_active}

@router.get("/health")
def health():
    readiness = model_readiness()
    return ok({"status": "ok", "model_ready": any(readiness.values()), "models": readiness})


@router.get("/dashboard/overview")
def dashboard_overview(
    from_date: str | None = Query(None, alias="from"),
    to_date: str | None = Query(None, alias="to"),
    user: User = Depends(permission("detection:task:view")),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    try:
        start_date = datetime.fromisoformat(from_date).date() if from_date else today - timedelta(days=6)
        end_date = datetime.fromisoformat(to_date).date() if to_date else today
    except ValueError:
        fail(422, "日期格式应为 YYYY-MM-DD")
    if end_date < start_date:
        fail(422, "结束日期不能早于开始日期")

    is_admin = {role.name for role in user.roles}.intersection({"admin", "super_admin"})
    task_query = db.query(InspectionTask)
    if not is_admin:
        task_query = task_query.filter(InspectionTask.user_id == user.id)
    all_tasks = task_query.all()
    range_tasks = [
        item
        for item in all_tasks
        if item.created_at and start_date <= item.created_at.date() <= end_date
    ]
    task_ids = {item.id for item in range_tasks}
    defects = db.query(Defect).join(InspectionInput, Defect.input_id == InspectionInput.id).all()
    if not is_admin:
        defects = [item for item in defects if item.input.task.user_id == user.id]
    range_defects = [
        item
        for item in defects
        if item.input.task_id in task_ids
    ]
    models_count = db.query(ModelVersion).filter(ModelVersion.status == "active").count()
    scenes_by_id = {scene.id: scene for scene in db.query(DetectionScene).all()}

    days = (end_date - start_date).days + 1
    series = []
    for offset in range(days):
        current = start_date + timedelta(days=offset)
        day_tasks = [item for item in range_tasks if item.created_at.date() == current]
        day_task_ids = {item.id for item in day_tasks}
        day_defects = [item for item in range_defects if item.input.task_id in day_task_ids]
        series.append({"date": current.isoformat(), "task_count": len(day_tasks), "defect_count": len(day_defects)})

    defect_counts = {}
    for item in range_defects:
        defect_counts[item.class_name] = defect_counts.get(item.class_name, 0) + 1
    scene_counts = {}
    for item in range_tasks:
        scene = scenes_by_id.get(item.scene_id)
        name = scene.display_name if scene else str(item.scene_id)
        scene_counts[name] = scene_counts.get(name, 0) + 1
    activities = [
        {
            "type": "检测",
            "description": f"完成检测任务，发现 {item.total_defects or 0} 个缺陷",
            "created_at": item.completed_at or item.created_at,
        }
        for item in sorted(all_tasks, key=lambda value: value.created_at or datetime.min, reverse=True)[:6]
    ]
    return ok(
        {
            "task_count": len(all_tasks),
            "completed_task_count": sum(1 for item in all_tasks if item.status == "succeeded"),
            "dataset_count": 0,
            "model_count": models_count,
            "defect_count": len(defects),
            "series": series,
            "defect_distribution": [{"name": name, "value": count} for name, count in defect_counts.items()],
            "scene_distribution": [{"name": name, "value": count} for name, count in scene_counts.items()],
            "activities": activities,
        }
    )

@router.get("/assets/{key:path}", include_in_schema=False)
def asset(key: str):
    if not settings.storage_is_local:
        fail(404, "资源不存在")
    path = (settings.local_storage_path / key).resolve()
    if not path.is_relative_to(settings.local_storage_path) or not path.exists():
        fail(404, "资源不存在")
    return FileResponse(path)

@router.post("/auth/register", status_code=201)
def register(body: Register, db: Session = Depends(get_db)):
    if len(body.password) < 8 or not (any(c.islower() for c in body.password) and any(c.isupper() for c in body.password) and any(c.isdigit() for c in body.password)): fail(422, "密码至少 8 位且包含大小写字母和数字")
    if db.query(User).filter((User.username == body.username) | (User.email == body.email)).first(): fail(409, "用户名或邮箱已存在")
    role = db.query(Role).filter_by(name="operator").first(); user = User(username=body.username, email=body.email, password_hash=hash_password(body.password), roles=[role]); db.add(user); db.commit(); db.refresh(user); return ok(user_data(user), "注册成功")

@router.post("/auth/login")
def login(body: Login, db: Session = Depends(get_db)):
    user = db.query(User).filter((User.username == body.identifier) | (User.email == body.identifier)).first()
    if not user or not user.is_active or not verify_password(body.password, user.password_hash): fail(401, "用户名或密码错误")
    token = create_token(user); response = JSONResponse(ok({"access_token": token, "token_type": "bearer", "user": user_data(user)})); response.set_cookie("access_token", token, httponly=True, secure=settings.cookie_secure, samesite="lax", max_age=settings.access_token_expire_minutes * 60, path="/"); return response

@router.post("/auth/logout")
def logout():
    response = JSONResponse(ok(None, "已退出登录")); response.delete_cookie("access_token", path="/"); return response

@router.get("/auth/me")
def me(user: User = Depends(current_user)): return ok(user_data(user))

@router.patch("/auth/me")
def update_me(body: Profile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for field, value in body.model_dump(exclude_none=True).items():
        existing = db.query(User).filter(getattr(User, field) == value, User.id != user.id).first() if field in {"username", "email"} else None
        if existing: fail(409, f"{field} 已存在")
        setattr(user, field, value)
    db.commit(); db.refresh(user); return ok(user_data(user))

@router.patch("/auth/me/password")
def change_password(body: PasswordChange, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash): fail(400, "当前密码错误")
    password = body.new_password
    if len(password) < 8 or not (any(c.islower() for c in password) and any(c.isupper() for c in password) and any(c.isdigit() for c in password)):
        fail(422, "新密码至少 8 位且包含大小写字母和数字")
    user.password_hash = hash_password(password)
    db.commit()
    return ok(None, "密码修改成功")

@router.post("/auth/me/avatar")
async def avatar(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}: fail(422, "仅支持 JPEG、PNG、WebP 图片")
    content = await file.read()
    if len(content) > 2 * 1024 * 1024: fail(422, "头像不能超过 2MB")
    suffix = {"image/jpeg":".jpg", "image/png":".png", "image/webp":".webp"}[file.content_type]; user.avatar_object_key = store.put(f"avatars/{user.id}", content, file.content_type, suffix); db.commit(); return ok({"avatar_url": store.signed_url(user.avatar_object_key)})

@router.get("/scenes")
def scenes(_: User = Depends(permission("detection:task:view")), db: Session = Depends(get_db)): return ok([scene_data(x) for x in db.query(DetectionScene).filter_by(is_active=True).all()])
@router.get("/scenes/{scene_id}")
def scene(scene_id: int, _: User = Depends(permission("detection:task:view")), db: Session = Depends(get_db)):
    item=db.get(DetectionScene, scene_id)
    if not item: fail(404, "场景不存在")
    return ok(scene_data(item))
def scene_data(x): return {"id":x.id,"name":x.name,"display_name":x.display_name,"description":x.description or "","category":x.category,"class_names":x.class_names,"class_names_cn":x.class_names_cn,"is_active":x.is_active}
def model_data(x): return {"id":x.id,"name":x.name,"description":x.description,"architecture":x.architecture,"category":x.category,"class_names":x.class_names,"class_names_cn":x.class_names_cn,"status":x.status}
@router.get("/models")
def models(page:int=1,page_size:int=20,_:User=Depends(permission("model:view")),db:Session=Depends(get_db)):
    q=db.query(Model); return ok({"items":[model_data(x) for x in q.offset((page-1)*page_size).limit(page_size)],"page":page,"page_size":page_size,"total":q.count()})
@router.get("/models/{model_id}")
def model(model_id:int,_:User=Depends(permission("model:view")),db:Session=Depends(get_db)):
    item=db.get(Model,model_id)
    if not item: fail(404,"模型不存在")
    return ok(model_data(item))
@router.get("/models/{model_id}/versions")
def versions(model_id:int,_:User=Depends(permission("model:view")),db:Session=Depends(get_db)):
    model = db.get(Model, model_id)
    if not model: fail(404,"模型不存在")
    items = [{"id":v.id,"model_id":v.model_id,"version":v.version,"status":v.status,"is_default":v.is_default,"available":model_ready(settings.resolve_path(v.weights_path)),"architecture":model.architecture,"model_name":model.name} for v in db.query(ModelVersion).filter_by(model_id=model_id)]
    return ok({"items":items,"page":1,"page_size":20,"total":len(items)})

@router.post("/inspection-tasks", status_code=202)
async def create_task(background: BackgroundTasks, scene_id:int=Form(...), model_version_id:int|None=Form(None), files:list[UploadFile]=File(...,alias="files[]"), conf_threshold:float=Form(0.25), iou_threshold:float=Form(0.45), image_size:int=Form(640), board_no:str|None=Form(None), batch_no:str|None=Form(None), user:User=Depends(permission("detection:task:create")), db:Session=Depends(get_db)):
    if len(files)!=1: fail(422,"当前版本仅支持单张图片")
    f=files[0]
    if f.content_type not in {"image/jpeg","image/png","image/webp"}: fail(422,"当前版本仅支持图片")
    if not (0.01<=conf_threshold<=1 and 0.01<=iou_threshold<=1): fail(422,"阈值范围为 0.01-1")
    if not db.get(DetectionScene,scene_id): fail(404,"场景不存在")
    version=db.get(ModelVersion,model_version_id) if model_version_id else db.query(ModelVersion).filter_by(is_default=True,status="active").first()
    if not version: fail(404,"模型版本不存在")
    if not model_ready(settings.resolve_path(version.weights_path)): fail(422,"所选模型权重不存在")
    content=await f.read()
    if len(content)>10*1024*1024: fail(422,"图片不能超过 10MB")
    suffix={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}[f.content_type]
    key=store.put("tasks/input",content,f.content_type,suffix)
    task=InspectionTask(user_id=user.id,scene_id=scene_id,model_version_id=version.id,board_no=board_no,batch_no=batch_no,conf_threshold=conf_threshold,iou_threshold=iou_threshold,image_size=image_size); db.add(task); db.flush(); db.add(InspectionInput(task_id=task.id,original_object_key=key)); db.commit(); background.add_task(run_task,task.id); return ok(task_data(task),"任务已入队")

def task_data(x): return {"id":x.id,"task_type":x.task_type,"status":x.status,"scene_id":x.scene_id,"model_version_id":x.model_version_id,"board_no":x.board_no,"batch_no":x.batch_no,"conf_threshold":x.conf_threshold,"iou_threshold":x.iou_threshold,"image_size":x.image_size,"progress":x.progress,"total_inputs":x.total_inputs,"total_defects":x.total_defects,"failure_reason":x.failure_reason,"created_at":x.created_at,"completed_at":x.completed_at}
@router.get("/inspection-tasks")
def tasks(page:int=1,page_size:int=20,user:User=Depends(permission("detection:task:view")),db:Session=Depends(get_db)):
    page=max(page,1); page_size=min(max(page_size,1),100)
    q=db.query(InspectionTask).order_by(InspectionTask.id.desc())
    if "admin" not in {r.name for r in user.roles} and "super_admin" not in {r.name for r in user.roles}: q=q.filter(InspectionTask.user_id==user.id)
    total=q.count(); items=q.offset((page-1)*page_size).limit(page_size).all()
    return ok({"items":[task_data(x) for x in items],"page":page,"page_size":page_size,"total":total})
def own_task(task_id,user,db):
    task=db.get(InspectionTask,task_id)
    if not task: fail(404,"任务不存在")
    if task.user_id!=user.id and "admin" not in {r.name for r in user.roles} and "super_admin" not in {r.name for r in user.roles}: fail(403,"无权访问该任务")
    return task
@router.get("/inspection-tasks/{task_id}")
def task(task_id:int,user:User=Depends(permission("detection:task:view")),db:Session=Depends(get_db)): return ok(task_data(own_task(task_id,user,db)))
@router.get("/inspection-tasks/{task_id}/results")
def results(task_id:int,user:User=Depends(permission("detection:task:view")),db:Session=Depends(get_db)):
    t=own_task(task_id,user,db); items=[]
    for i in t.inputs: items.append({"id":i.id,"original_url":store.signed_url(i.original_object_key),"annotated_url":store.signed_url(i.annotated_object_key),"width":i.width,"height":i.height,"defect_count":len(i.defects)})
    return ok({"items":items,"page":1,"page_size":20,"total":len(items)})
@router.get("/inspection-tasks/{task_id}/defects")
def defects(task_id:int,user:User=Depends(permission("defect:view")),db:Session=Depends(get_db)):
    t=own_task(task_id,user,db); items=[defect_data(d) for i in t.inputs for d in i.defects]; return ok({"items":items,"page":1,"page_size":20,"total":len(items)})
def defect_data(d): return {"id":d.id,"class_name":d.class_name,"class_name_cn":d.class_name_cn,"confidence":d.confidence,"bbox":d.bbox,"review_status":d.review_status,"repair_status":d.repair_status,"crop_url":store.signed_url(d.crop_object_key),"original_url":store.signed_url(d.input.original_object_key),"annotated_url":store.signed_url(d.input.annotated_object_key)}
@router.get("/defects/{defect_id}")
def defect(defect_id:int,user:User=Depends(permission("defect:view")),db:Session=Depends(get_db)):
    d=db.get(Defect,defect_id)
    if not d: fail(404,"缺陷不存在")
    own_task(d.input.task_id,user,db); return ok(defect_data(d))


router.include_router(agent_router)

@router.api_route("/{path:path}", methods=["GET","POST","PATCH","PUT","DELETE"], include_in_schema=False)
def connector(path:str, user:User=Depends(current_user)):
    return JSONResponse(status_code=501, content={"code":501,"message":"FEATURE_NOT_IMPLEMENTED","data":None,"request_id":None})
