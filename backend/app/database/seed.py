from sqlalchemy.orm import Session

from app.config.settings import settings
from app.core.security import hash_password
from app.entity.models import DetectionScene, Model, ModelVersion, Permission, Role, SceneModel, User


PERMISSIONS = [
    "detection:task:create",
    "detection:task:view",
    "detection:scene:create",
    "detection:scene:manage",
    "dataset:create",
    "dataset:view",
    "dataset:manage",
    "model:view",
    "model:create",
    "model:update",
    "model:delete",
    "defect:view",
    "defect:review",
    "report:view",
    "report:generate",
    "agent:chat",
    "knowledge:search",
    "knowledge:manage",
    "user:list",
    "user:manage",
    "role:list",
    "role:manage",
]
CLASS_NAMES = ["Missing_hole", "Mouse_bite", "Open_circuit", "Short", "Spur", "Spurious_copper"]
CLASS_CN = {
    "Missing_hole": "缺孔",
    "Mouse_bite": "鼠咬",
    "Open_circuit": "开路",
    "Short": "短路",
    "Spur": "毛刺",
    "Spurious_copper": "多余铜",
}


def seed_defaults(db: Session):
    by_code = {}
    for code in PERMISSIONS:
        item = db.query(Permission).filter_by(code=code).first()
        if not item:
            item = Permission(code=code, display_name=code)
            db.add(item)
        by_code[code] = item
    db.flush()

    roles = {
        "super_admin": PERMISSIONS,
        "admin": PERMISSIONS,
        "operator": [
            "detection:task:create",
            "detection:task:view",
            "dataset:view",
            "model:view",
            "agent:chat",
            "knowledge:search",
            "defect:view",
            "defect:review",
            "report:view",
            "report:generate",
        ],
    }
    for name, codes in roles.items():
        role = db.query(Role).filter_by(name=name).first()
        if not role:
            role = Role(name=name, display_name=name.replace("_", " ").title())
            db.add(role)
        role.permissions = [by_code[code] for code in codes]

    scene = db.query(DetectionScene).filter_by(name="pcb_defect").first()
    if not scene:
        scene = DetectionScene(
            name="pcb_defect",
            display_name="PCB 缺陷检测",
            description="PCB surface defect inspection",
            category="pcb",
            class_names=CLASS_NAMES,
            class_names_cn=CLASS_CN,
        )
        db.add(scene)
        db.flush()

    use_rtdetr_by_default = not settings.weights_path.is_file() and settings.rtdetr_weights_path.is_file()
    model_definitions = [
        {
            "name": "YOLO11L PCB",
            "architecture": "yolo11l",
            "description": "PCB defect detector based on YOLO11L",
            "version": "v1.0.0",
            "weights_path": settings.weights_path,
            "is_default": not use_rtdetr_by_default,
        },
        {
            "name": "RT-DETR PCB",
            "architecture": "rtdetr",
            "description": "PCB defect detector based on improved RT-DETR",
            "version": "v1.0.0",
            "weights_path": settings.rtdetr_weights_path,
            "is_default": use_rtdetr_by_default,
        },
    ]
    for definition in model_definitions:
        model = db.query(Model).filter_by(name=definition["name"]).first()
        if not model:
            model = Model(
                name=definition["name"],
                description=definition["description"],
                architecture=definition["architecture"],
                category="pcb",
                class_names=CLASS_NAMES,
                class_names_cn=CLASS_CN,
            )
            db.add(model)
            db.flush()
        version = (
            db.query(ModelVersion)
            .filter_by(model_id=model.id, version=definition["version"])
            .first()
        )
        if not version:
            version = ModelVersion(
                model_id=model.id,
                version=definition["version"],
                weights_path=str(definition["weights_path"]),
                notes=f"{definition['architecture']} PCB detector",
                is_default=definition["is_default"],
            )
            db.add(version)
        else:
            version.weights_path = str(definition["weights_path"])
            version.is_default = definition["is_default"]
        scene_model = db.query(SceneModel).filter_by(scene_id=scene.id, model_id=model.id).first()
        if not scene_model:
            db.add(SceneModel(scene_id=scene.id, model_id=model.id, is_default=definition["is_default"]))
        else:
            scene_model.is_default = definition["is_default"]

    if settings.initial_admin_username and settings.initial_admin_email and settings.initial_admin_password:
        admin = db.query(User).filter_by(username=settings.initial_admin_username).first()
        if not admin:
            admin_role = db.query(Role).filter_by(name="super_admin").first()
            db.add(
                User(
                    username=settings.initial_admin_username,
                    email=settings.initial_admin_email,
                    password_hash=hash_password(settings.initial_admin_password),
                    roles=[admin_role],
                )
            )
    db.commit()
