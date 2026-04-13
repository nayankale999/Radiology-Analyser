from functools import wraps

from fastapi import Depends, HTTPException, status

from app.auth.models import User, UserRole
from app.dependencies import get_current_user


def require_roles(*roles: UserRole):
    async def dependency(current_user: User = Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role.value}' is not authorized for this action",
            )
        return current_user
    return dependency


require_admin = require_roles(UserRole.ADMIN)
require_doctor = require_roles(UserRole.ADMIN, UserRole.DOCTOR)
require_uploader = require_roles(UserRole.ADMIN, UserRole.DOCTOR, UserRole.TECHNICIAN)
require_any = require_roles(UserRole.ADMIN, UserRole.DOCTOR, UserRole.TECHNICIAN, UserRole.VIEWER)
