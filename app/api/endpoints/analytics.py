from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from datetime import datetime, timedelta, date
from typing import Dict, List

from app.models.database import get_db
from app.models.models import User, CameraFeed, Detection, Alert
from app.models.schemas import DashboardStats, AnalyticsSummary, DetectionResponse, CostGraph
from app.core.security import get_current_active_user
from app.models.models import CostMatrix
from app.services.detection_service import DetectionService
from app.services.cost_service import CostCalculationService

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard_stats(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get dashboard statistics"""
    # Active cameras count
    active_cameras = db.query(func.count(CameraFeed.id))\
        .filter(CameraFeed.owner_id == current_user.id, CameraFeed.status == "active")\
        .scalar()
    
    # Today's detections
    today = datetime.utcnow().date()
    today_start = datetime.combine(today, datetime.min.time())
    
    total_detections_today = db.query(func.count(Detection.id))\
        .filter(Detection.user_id == current_user.id, Detection.created_at >= today_start)\
        .scalar()
    
    # Risk level counts for today
    high_risk_alerts = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= today_start,
            Detection.risk_level.in_(["high", "critical"])
        )\
        .scalar()
    
    medium_risk_alerts = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= today_start,
            Detection.risk_level == "medium"
        )\
        .scalar()
    
    low_risk_alerts = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= today_start,
            Detection.risk_level == "low"
        )\
        .scalar()
    
    # Recent detections
    recent_detections = db.query(Detection)\
        .filter(Detection.user_id == current_user.id)\
        .order_by(Detection.created_at.desc())\
        .limit(10)\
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
    recent_detections_response = []

    for d in recent_detections:
        total_cost = cost_map.get(d.detection_type, 0.0)

        recent_detections_response.append({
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

    # Risk distribution
    risk_distribution = DetectionService.get_all_time_risk_distribution(
        db=db,
        user_id=current_user.id
    )

    risk_distribution_curr_month = DetectionService.get_current_month_risk_distribution(
        db=db,
        user_id=current_user.id
    )
    
    comparison = DetectionService.get_month_over_month_cost_comparison(
        db=db,
        user_id=current_user.id
    )

    total_detections = DetectionService.get_total_detection_count_for_user(
        db=db,
        user_id=current_user.id
    )

    cost_breakdown_curr_month = CostCalculationService.get_current_month_cost_saving_breakdown(
        db=db,
        user_id=current_user.id
    )

    # Get Cost Graph
    cost_graph = DetectionService.get_cost_graphs(db, user_id=current_user.id)

    return DashboardStats(
        active_cameras=active_cameras or 0,
        total_detections = total_detections,
        total_detections_today=total_detections_today or 0,
        high_risk_alerts=high_risk_alerts or 0,
        medium_risk_alerts=medium_risk_alerts or 0,
        low_risk_alerts=low_risk_alerts or 0,
        total_detection_cost = comparison["current_month_cost"],
        last_month_detection_cost= comparison["last_month_cost"],
        vs_last_month_status=comparison["vs_last_month_status"],
        vs_last_month=comparison["vs_last_month"],
        recent_detections=recent_detections_response,
        risk_distribution=risk_distribution,
        risk_distribution_curr_month=risk_distribution_curr_month,
        cost_saving_breakdown = cost_breakdown_curr_month,
        cost_graph = cost_graph
    )


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    days: int = 7,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get analytics summary for specified period"""
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Total detections
    total_detections = db.query(func.count(Detection.id))\
        .filter(Detection.user_id == current_user.id, Detection.created_at >= start_date)\
        .scalar()
    
    # Risk level counts
    high_risk_count = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= start_date,
            Detection.risk_level.in_(["high", "critical"])
        )\
        .scalar()
    
    medium_risk_count = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= start_date,
            Detection.risk_level == "medium"
        )\
        .scalar()
    
    low_risk_count = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= start_date,
            Detection.risk_level == "low"
        )\
        .scalar()
    
    # Resolved detections count
    resolved_detections = db.query(func.count(Detection.id))\
        .filter(
            Detection.user_id == current_user.id,
            Detection.created_at >= start_date,
            Detection.resolved == True
        )\
        .scalar()
    
    # Detections by type
    detections_by_type_query = db.query(
        Detection.detection_type,
        func.count(Detection.id).label('count')
    ).filter(
        Detection.user_id == current_user.id,
        Detection.created_at >= start_date
    ).group_by(Detection.detection_type).all()
    
    detections_by_type = {item.detection_type: item.count for item in detections_by_type_query}
    
    # Detections by hour
    detections_by_hour_query = db.query(
        func.strftime('%H', Detection.created_at).label('hour'),
        func.count(Detection.id).label('count')
    ).filter(
        Detection.user_id == current_user.id,
        Detection.created_at >= start_date
    ).group_by('hour').all()
    
    detections_by_hour = {f"{int(item.hour):02d}:00": item.count for item in detections_by_hour_query}
    
    # Risk trend (daily)
    risk_trend_query = db.query(
        func.date(Detection.created_at).label('date'),
        func.count(Detection.id).label('count'),
        Detection.risk_level
    ).filter(
        Detection.user_id == current_user.id,
        Detection.created_at >= start_date
    ).group_by('date', Detection.risk_level).all()
    
    # Organize risk trend by date
    risk_trend_dict = {}
    for item in risk_trend_query:
        date_str = str(item.date)
        if date_str not in risk_trend_dict:
            risk_trend_dict[date_str] = {
                'date': date_str,
                'high': 0,
                'medium': 0,
                'low': 0,
                'total': 0
            }
        risk_trend_dict[date_str][item.risk_level] = item.count
        risk_trend_dict[date_str]['total'] += item.count
    
    risk_trend = list(risk_trend_dict.values())
    
    return AnalyticsSummary(
        total_detections=total_detections or 0,
        resolved_detections=resolved_detections or 0,  # Add this line
        high_risk_count=high_risk_count or 0,
        medium_risk_count=medium_risk_count or 0,
        low_risk_count=low_risk_count or 0,
        detections_by_type=detections_by_type,
        detections_by_hour=detections_by_hour,
        risk_trend=risk_trend
    )


@router.get("/cameras/{camera_id}/stats")
async def get_camera_stats(
    camera_id: int,
    days: int = 7,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get statistics for specific camera"""
    # Verify camera ownership
    camera = db.query(CameraFeed)\
        .filter(CameraFeed.id == camera_id, CameraFeed.owner_id == current_user.id)\
        .first()
    
    if not camera:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found"
        )
    
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Total detections for camera
    total_detections = db.query(func.count(Detection.id))\
        .filter(
            Detection.camera_feed_id == camera_id,
            Detection.created_at >= start_date
        )\
        .scalar()
    
    # Detections by risk level
    risk_stats = db.query(
        Detection.risk_level,
        func.count(Detection.id).label('count')
    ).filter(
        Detection.camera_feed_id == camera_id,
        Detection.created_at >= start_date
    ).group_by(Detection.risk_level).all()
    
    risk_breakdown = {item.risk_level: item.count for item in risk_stats}
    
    # Most common violations
    violation_stats = db.query(
        Detection.detection_type,
        func.count(Detection.id).label('count')
    ).filter(
        Detection.camera_feed_id == camera_id,
        Detection.created_at >= start_date
    ).group_by(Detection.detection_type)\
     .order_by(func.count(Detection.id).desc())\
     .limit(5)\
     .all()
    
    top_violations = [
        {"type": item.detection_type, "count": item.count}
        for item in violation_stats
    ]
    
    return {
        "camera_id": camera_id,
        "camera_name": camera.name,
        "period_days": days,
        "total_detections": total_detections or 0,
        "risk_breakdown": risk_breakdown,
        "top_violations": top_violations
    }


@router.get("/export/csv")
async def export_detections_csv(
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Export detections to CSV format"""
    query = db.query(Detection).filter(Detection.user_id == current_user.id)
    
    if start_date:
        query = query.filter(Detection.created_at >= datetime.fromisoformat(start_date))
    if end_date:
        query = query.filter(Detection.created_at <= datetime.fromisoformat(end_date))
    
    detections = query.all()
    
    # Generate CSV data
    csv_lines = ["ID,Camera ID,Detection Type,Risk Level,Risk Score,Confidence,Created At"]
    for det in detections:
        csv_lines.append(
            f"{det.id},{det.camera_feed_id},{det.detection_type},"
            f"{det.risk_level},{det.risk_score},{det.confidence},{det.created_at}"
        )
    
    csv_content = "\n".join(csv_lines)
    
    from fastapi.responses import Response
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=detections_export_{datetime.utcnow().strftime('%Y%m%d')}.csv"
        }
    )
