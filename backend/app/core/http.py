import uuid
from fastapi import HTTPException


def ok(data=None, message="", request_id=None):
    return {"code": 200, "message": message, "data": data, "request_id": request_id or str(uuid.uuid4())}


def fail(status: int, message: str):
    raise HTTPException(status_code=status, detail=message)
