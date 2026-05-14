from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from sqlalchemy.future import select
from api.database import get_db
from api.models.user import User
from api.schemas.user import UserUpdateFull, UserResponse
from api.crud.user import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])

@router.patch("/update-profile", response_model=UserResponse)
async def update_user_profile(
    user_update: UserUpdateFull,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update user profile information including:
    - name: User's full name
    - reg_no: Registration number
    - year: Academic year
    - deptname: Department name
    - section: Section
    - mobile_no: Phone number
    """
    try:
        # Get the update data, excluding None values
        update_data = user_update.model_dump(exclude_unset=True)
        
        # Update the user fields
        for field, value in update_data.items():
            if hasattr(current_user, field):
                setattr(current_user, field, value)
        
        # Set modified metadata
        current_user.modifiedby = "API_UPDATE"
        
        await db.commit()
        await db.refresh(current_user)
        
        return current_user
        
    except IntegrityError as e:
        await db.rollback()
        
        error_message = str(e).lower()
        if "unique constraint" in error_message:
            # Check for specific constraint names to avoid false matches
            if "users_mobile_no_key" in error_message:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Mobile number is already in use by another user"
                )
            elif "users_pkey" in error_message:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email address is already in use by another user"
                )
        
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Update failed due to data constraint violation"
        )
    
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while updating the user profile"
        )
