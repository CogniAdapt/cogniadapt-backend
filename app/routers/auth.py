"""
Authentication Router
Handles user registration and login.
"""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    get_password_hash,
    verify_password,
)
from app.models.user import User, UserCreate
from app.services.database import MongoDBService, get_mongodb_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=User, response_model_exclude={"hashed_password"})
async def register(
    user_in: UserCreate,
    db: MongoDBService = Depends(get_mongodb_service),
):
    """
    Register a new user.
    """
    # Check if user exists
    existing_user = await db.get_user_by_email(user_in.email)
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="User with this email already exists",
        )

    # Create new user
    user_id = str(uuid.uuid4())
    hashed_password = get_password_hash(user_in.password)
    
    # We create the user object. 
    # Note: preferences might be None in input, defaulting to default factory in User
    user_data = {
        "id": user_id,
        "partition_key": user_id,
        "email": user_in.email,
        "display_name": user_in.display_name,
        "hashed_password": hashed_password,
    }
    
    if user_in.preferences:
        user_data["preferences"] = user_in.preferences

    user = User(**user_data)

    created_user = await db.create_user(user)
    return created_user


@router.post("/token")
async def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: MongoDBService = Depends(get_mongodb_service),
):
    """
    OAuth2 compatible token login, get an access token for future requests.
    """
    user = await db.get_user_by_email(form_data.username)
    if not user or not user.hashed_password or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=user.id, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}
