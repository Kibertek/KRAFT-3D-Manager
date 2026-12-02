import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_admin
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import Role, User, UserRole
from app.schemas.auth import (
    AdminCreateUserRequest,
    AdminUpdateUserRoleRequest,
    BootstrapAdminRequest,
    LoginRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


def _require_configured_secrets() -> None:
    settings = get_settings()
    if (
        settings.jwt_secret_key.startswith("CHANGE_ME")
        or len(settings.jwt_secret_key) < 32
        or settings.bootstrap_admin_token.startswith("CHANGE_ME")
        or len(settings.bootstrap_admin_token) < 24
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication secrets are not configured in the environment",
        )


def _user_response(db: Session, user: User) -> UserResponse:
    role_codes = list(
        db.scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
            .order_by(Role.code)
        )
    )
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_active=user.is_active,
        role_codes=role_codes,
    )


@router.post("/bootstrap-admin", response_model=TokenResponse, status_code=201)
def bootstrap_admin(payload: BootstrapAdminRequest, db: Session = Depends(get_db)) -> TokenResponse:
    _require_configured_secrets()
    settings = get_settings()
    if not secrets.compare_digest(payload.bootstrap_token, settings.bootstrap_admin_token):
        raise HTTPException(status_code=403, detail="Invalid bootstrap token")

    # Serialize bootstrap attempts; only the first user can be created through this route.
    db.execute(text("SELECT pg_advisory_xact_lock(7319042026)"))
    if db.scalar(select(func.count()).select_from(User)) != 0:
        raise HTTPException(status_code=409, detail="Bootstrap is already completed")

    admin_role = db.scalar(select(Role).where(Role.code == "admin"))
    if admin_role is None:
        raise HTTPException(status_code=503, detail="RBAC seed migration has not been applied")

    user = User(
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
    )
    try:
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=admin_role.id, assigned_by=user.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="User already exists")

    token, expires_in = create_access_token(str(user.id))
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    _require_configured_secrets()
    email = str(payload.email).lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token, expires_in = create_access_token(str(user.id))
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserResponse:
    return _user_response(db, user)


@router.get("/users", response_model=list[UserResponse])
def list_users(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = list(db.scalars(select(User).order_by(User.id)))
    return [_user_response(db, user) for user in users]


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(
    payload: AdminCreateUserRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserResponse:
    role = db.scalar(select(Role).where(Role.code == payload.role_code))
    if role is None:
        raise HTTPException(status_code=400, detail="Unknown role")

    user = User(
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
    )
    try:
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role_id=role.id, assigned_by=admin.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="User already exists")

    db.refresh(user)
    return _user_response(db, user)


@router.put("/users/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: int,
    payload: AdminUpdateUserRoleRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserResponse:
    db.execute(text("SELECT pg_advisory_xact_lock(7319042027)"))
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    new_role = db.scalar(select(Role).where(Role.code == payload.role_code))
    if new_role is None:
        raise HTTPException(status_code=400, detail="Unknown role")

    current_role_codes = set(
        db.scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        )
    )
    if "admin" in current_role_codes and new_role.code != "admin":
        admin_count = db.scalar(
            select(func.count(func.distinct(UserRole.user_id)))
            .join(Role, Role.id == UserRole.role_id)
            .where(Role.code == "admin")
        )
        if admin_count <= 1:
            raise HTTPException(status_code=409, detail="Cannot remove the last administrator")

    db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    db.add(UserRole(user_id=user.id, role_id=new_role.id, assigned_by=admin.id))
    db.commit()
    db.refresh(user)
    return _user_response(db, user)
