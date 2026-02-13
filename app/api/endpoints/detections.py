from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
import os
import time
from app.models.models import CostMatrix
from collections import defaultdict
import logging

from app.models.database import get_db
from app.models.models import User, CameraFeed, Detection, Alert
from app.models.schemas import (
    DetectionResponse,
    VideoProcessRequest,
    VideoProcessResponse,
    AlertResponse
)
from app.core.security import get_current_active_user
from app.services.cv_service import cv_service
from app.services.detection_service import detection_service

router = APIRouter(prefix="/api/detections", tags=["Detections"])

FRAMES_DIR = "./uploads/frames"
os.makedirs(FRAMES_DIR, exist_ok=True)

logger = logging.getLogger(__name__)

@router.post("/process", response_model=VideoProcessResponse)
async def process_video(
    request: VideoProcessRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Process video from camera feed"""
    
    # Get camera feed
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == request.camera_feed_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera feed not found"
        )
    
    if not camera.file_path or not os.path.exists(camera.file_path):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No video file found for this camera"
        )
    
    # Process video
    start_time = time.time()
    output_dir = os.path.join(FRAMES_DIR, f"camera_{camera.id}")
    
    try:
        logger.info("--- Video Processing Start ---")
        results = cv_service.process_video_file(
            camera.file_path,
            output_dir,
            frame_interval=request.process_interval * 30  # 30 fps assumed
        )
        logger.info("--- Video Processing End ---")

        # Save detections to database
        detections_saved = 0
        violation_count_map = defaultdict(int)  # count of each detection type
        for result in results:
            for violation in result['violations']:
                violation_type = violation['type']
                violation_count_map[violation_type] += 1

                detection = Detection(
                    camera_feed_id=camera.id,
                    user_id=current_user.id,
                    detection_type=violation['type'],
                    confidence=violation['confidence'],
                    risk_level=result['risk_level'],
                    risk_score=result['risk_score'],
                    object_class='person',
                    bounding_box=violation['person_bbox'],
                    frame_path=result.get('frame_path'),
                    video_timestamp=result.get('frame_number', 0) / 30.0,
                    description=violation['description']
                )
                db.add(detection)
                detections_saved += 1
                
                # Create alert for high-risk detections
                if result['risk_score'] >= 70:
                    alert = Alert(
                        detection_id=None,  # Will be set after commit
                        alert_type=violation['type'],
                        severity=result['risk_level'],
                        message=f"High-risk violation detected: {violation['description']}"
                    )
                    db.add(alert)
        
        db.commit()

        if violation_count_map:
            cost_rows = db.query(
                CostMatrix.violation_type,
                CostMatrix.medical_cost_avg,
                CostMatrix.legal_cost_avg,
                CostMatrix.insurance_impact_annual,
                CostMatrix.osha_penalty
            ).filter(
                CostMatrix.violation_type.in_(violation_count_map.keys())
            ).all()

            cost_map = {
                row.violation_type: (
                    (row.medical_cost_avg or 0.0)
                    + (row.legal_cost_avg or 0.0)
                    + (row.insurance_impact_annual or 0.0)
                    + (row.osha_penalty or 0.0)
                )
                for row in cost_rows
            }

            total_cost = sum(
                cost_map.get(v_type, 0.0) * count
                for v_type, count in violation_count_map.items()
            )
        else:
            total_cost = 0.0


        # ---- SAVE TOTAL MEDICAL COST IN CAMERA FEED ----
        camera.total_cost = total_cost
        db.add(camera)
        db.commit()         # commit the update to DB
        
        processing_time = time.time() - start_time
        
        return VideoProcessResponse(
            status="success",
            message=f"Processed video and detected {detections_saved} violations",
            detections_count=detections_saved,
            processing_time=processing_time,
            total_medical_cost= total_cost,
            total_cost=total_cost
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing video: {str(e)}"
        )


@router.get("/", response_model=List[DetectionResponse])
async def list_detections(
    skip: int = 0,
    limit: int = 100,
    camera_id: int = None,
    risk_level: str = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """List all detections with optional filters"""
    query = db.query(Detection).filter(Detection.user_id == current_user.id)
    
    if camera_id:
        query = query.filter(Detection.camera_feed_id == camera_id)
    
    if risk_level:
        query = query.filter(Detection.risk_level == risk_level)
    
    detections = query.order_by(Detection.created_at.desc())\
        .offset(skip)\
        .limit(limit)\
        .all()
    
    # ---- FETCH REQUIRED COST FIELDS ----
    cost_rows = db.query(
        CostMatrix.violation_type,
        CostMatrix.medical_cost_avg,
        CostMatrix.legal_cost_avg,
        CostMatrix.insurance_impact_annual,
        CostMatrix.osha_penalty
    ).all()

    # ---- BUILD COST MAP ----
    cost_map = {
        row.violation_type: (
            (row.medical_cost_avg or 0.0)
            + (row.legal_cost_avg or 0.0)
            + (row.insurance_impact_annual or 0.0)
            + (row.osha_penalty or 0.0)
        )
        for row in cost_rows
    }

    # ---- MERGE DATA FOR RESPONSE ----
    response = []

    for d in detections:
        total_cost = cost_map.get(d.detection_type, 0.0)

        response.append({
            "id": d.id,
            "camera_feed_id": d.camera_feed_id,
            "user_id": d.user_id,
            "detection_type": d.detection_type,
            "confidence": d.confidence,
            "risk_level": d.risk_level,
            "risk_score": d.risk_score,
            "object_class": d.object_class,
            "bounding_box": d.bounding_box,
            "frame_path": d.frame_path,
            "description": d.description,
            "resolved": d.resolved,
            "created_at": d.created_at,
            "medical_cost_avg": total_cost,
            "total_cost": total_cost
        })

    return response


@router.get("/{detection_id}", response_model=DetectionResponse)
async def get_detection(
    detection_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get specific detection"""
    detection = db.query(Detection)\
        .filter(Detection.id == detection_id, Detection.user_id == current_user.id)\
        .first()
        
    if not detection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Detection not found"
        )
    
    # ---- FETCH COSTS FOR THIS DETECTION TYPE ----
    cost_row = (
        db.query(
            CostMatrix.medical_cost_avg,
            CostMatrix.legal_cost_avg,
            CostMatrix.insurance_impact_annual,
            CostMatrix.osha_penalty
        )
        .filter(CostMatrix.violation_type == detection.detection_type)
        .first()
    )

    if cost_row:
        total_cost = (
            (cost_row.medical_cost_avg or 0.0)
            + (cost_row.legal_cost_avg or 0.0)
            + (cost_row.insurance_impact_annual or 0.0)
            + (cost_row.osha_penalty or 0.0)
        )
    else:
        total_cost = 0.0

    response = {
        "id": detection.id,
        "camera_feed_id": detection.camera_feed_id,
        "user_id": detection.user_id,
        "detection_type": detection.detection_type,
        "confidence": detection.confidence,
        "risk_level": detection.risk_level,
        "risk_score": detection.risk_score,
        "object_class": detection.object_class,
        "bounding_box": detection.bounding_box,
        "frame_path": detection.frame_path,
        "description": detection.description,
        "resolved": detection.resolved,
        "created_at": detection.created_at,
        "medical_cost_avg": total_cost,
        "total_cost": total_cost
    }

    return response


@router.put("/{detection_id}/resolve")
async def resolve_detection(
    detection_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Mark detection as resolved"""
    detection = db.query(Detection)\
        .filter(Detection.id == detection_id, Detection.user_id == current_user.id)\
        .first()
    
    if not detection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Detection not found"
        )
    
    detection.resolved = True
    db.commit()
    
    return {"message": "Detection marked as resolved"}


@router.delete("/{detection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_detection(
    detection_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete detection"""
    detection = db.query(Detection)\
        .filter(Detection.id == detection_id, Detection.user_id == current_user.id)\
        .first()
    
    if not detection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Detection not found"
        )
    
    db.delete(detection)
    db.commit()
    
    return None


@router.get("/alerts/recent", response_model=List[AlertResponse])
async def get_recent_alerts(
    limit: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get recent alerts"""
    alerts = db.query(Alert)\
        .join(Detection)\
        .filter(Detection.user_id == current_user.id)\
        .order_by(Alert.created_at.desc())\
        .limit(limit)\
        .all()
    
    return alerts


@router.put("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Acknowledge an alert"""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
    
    alert.acknowledged = True
    alert.acknowledged_by = current_user.id
    from datetime import datetime
    alert.acknowledged_at = datetime.utcnow()
    
    db.commit()
    
    return {"message": "Alert acknowledged"}
