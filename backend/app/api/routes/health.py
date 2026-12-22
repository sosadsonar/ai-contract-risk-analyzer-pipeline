from fastapi import APIRouter, Request

from app.api.runtime import RuntimeInfo

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "ok"
    }


@router.get("/api/v1/runtime-info")
def runtime_info(request: Request) -> RuntimeInfo:
    return RuntimeInfo.from_state(request.app.state)
