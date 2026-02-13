from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import os
import shutil
from datetime import datetime

from app.models.database import get_db
from app.models.models import User, CameraFeed,Detection
from app.models.schemas import CameraFeedCreate, CameraFeedResponse
from app.core.security import get_current_active_user

router = APIRouter(prefix="/api/cameras", tags=["Camera Feeds"])

UPLOAD_DIR = "./uploads/videos"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/", response_model=CameraFeedResponse, status_code=status.HTTP_201_CREATED)
async def create_camera_feed(
    camera_data: CameraFeedCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new camera feed"""
    new_camera = CameraFeed(
        name=camera_data.name,
        location=camera_data.location,
        camera_type=camera_data.camera_type,
        stream_url=camera_data.stream_url,
        owner_id=current_user.id,
        status="active"
    )
    
    db.add(new_camera)
    db.commit()
    db.refresh(new_camera)
    
    return new_camera


@router.get("/", response_model=List[CameraFeedResponse])
async def list_camera_feeds(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """List all camera feeds for current user"""
    cameras = db.query(CameraFeed)\
        .filter(CameraFeed.owner_id == current_user.id)\
        .offset(skip)\
        .limit(limit)\
        .all()
    return cameras


@router.get("/{camera_id}", response_model=CameraFeedResponse)
async def get_camera_feed(
    camera_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get specific camera feed"""
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == camera_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera feed not found"
        )
    
    return camera


@router.put("/{camera_id}", response_model=CameraFeedResponse)
async def update_camera_feed(
    camera_id: int,
    camera_data: CameraFeedCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update camera feed"""
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == camera_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera feed not found"
        )
    
    camera.name = camera_data.name
    camera.location = camera_data.location
    camera.camera_type = camera_data.camera_type
    camera.stream_url = camera_data.stream_url
    
    db.commit()
    db.refresh(camera)
    
    return camera


@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_camera_feed(
    camera_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete camera feed and associated detections"""
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == camera_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera feed not found"
        )
    
    # Delete all detections for this camera OR detections with null camera_feed_id
    db.query(Detection)\
        .filter(
            (Detection.camera_feed_id == camera.id) | 
            (Detection.camera_feed_id == None)
        )\
        .delete(synchronize_session=False)
    
    # Delete camera
    db.delete(camera)
    db.commit()
    
    return None


@router.post("/{camera_id}/upload", response_model=CameraFeedResponse)
async def upload_video(
    camera_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Upload video file for camera feed"""
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == camera_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera feed not found"
        )
    
    # Validate file extension
    file_extension = os.path.splitext(file.filename)[1].lower()
    allowed_extensions = ['.mp4', '.avi', '.mov', '.mkv']
    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Save file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"camera_{camera_id}_{timestamp}{file_extension}"
    file_path = os.path.join(UPLOAD_DIR, filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Update camera record
    camera.file_path = file_path
    camera.camera_type = "uploaded"
    
    db.commit()
    db.refresh(camera)
    
    return camera


@router.post("/{camera_id}/status")
async def update_camera_status(
    camera_id: int,
    status: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update camera status"""
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == camera_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera feed not found"
        )
    
    valid_statuses = ["active", "inactive", "error"]
    if status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
        )
    
    camera.status = status
    db.commit()
    
    return {"message": "Camera status updated", "status": status}
