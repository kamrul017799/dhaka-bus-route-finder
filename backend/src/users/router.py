from fastapi import APIRouter, Depends

from src.core.dependencies import get_current_user
from src.users.models import User
from src.users.schemas import UserOut

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserOut)
def read_me(user: User = Depends(get_current_user)):
    """Return the logged-in user's profile."""
    return user