from fastapi import Header, HTTPException, status

from .config import get_settings


def get_current_user_id(x_user_id: str | None = Header(default=None)) -> str:
    settings = get_settings()
    if x_user_id:
        return x_user_id
    if settings.app_env == "development":
        return settings.dev_user_id
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authenticated user")
