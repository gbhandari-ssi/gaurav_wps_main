from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
from app.models.models import User

from app.models.database import get_db
from app.models.models import CostMatrix
from app.models.schemas import (
    CostMatrixCreate,
    CostMatrixUpdate,
    CostMatrixResponse
    # EmployeeCostReport,
    # OrganizationCostReport
)
from app.core.security import get_current_user
from app.services.cost_service import cost_service

router = APIRouter(prefix="/api/costs", tags=["costs"])


@router.get("/matrix", response_model=List[CostMatrixResponse])
def get_cost_matrix(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Get all cost matrix entries"""
    cost_matrices = db.query(CostMatrix).all()
    return cost_matrices


@router.get("/matrix/{violation_type}", response_model=CostMatrixResponse)
def get_cost_for_violation(
    violation_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get cost matrix for a specific violation type"""
    cost_matrix = db.query(CostMatrix).filter(
        CostMatrix.violation_type == violation_type
    ).first()
    
    if not cost_matrix:
        raise HTTPException(
            status_code=404,
            detail=f"Cost matrix not found for violation type: {violation_type}"
        )
    
    return cost_matrix


@router.post("/matrix", response_model=CostMatrixResponse)
def create_cost_matrix(
    cost_data: CostMatrixCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new cost matrix entry (admin only)"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    # Check if already exists
    existing = db.query(CostMatrix).filter(
        CostMatrix.violation_type == cost_data.violation_type
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Cost matrix already exists for this violation type"
        )
    
    # Create cost matrix
    cost_matrix = CostMatrix(**cost_data.dict())
    db.add(cost_matrix)
    db.commit()
    db.refresh(cost_matrix)
    
    return cost_matrix


@router.put("/matrix/{violation_type}", response_model=CostMatrixResponse)
def update_cost_matrix(
    violation_type: str,
    cost_update: CostMatrixUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update cost matrix for a violation type (admin only)"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    cost_matrix = db.query(CostMatrix).filter(
        CostMatrix.violation_type == violation_type
    ).first()
    
    if not cost_matrix:
        raise HTTPException(
            status_code=404,
            detail=f"Cost matrix not found for violation type: {violation_type}"
        )
    
    # Update fields
    update_data = cost_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(cost_matrix, key, value)
    
    cost_matrix.last_updated = datetime.utcnow()
    
    db.commit()
    db.refresh(cost_matrix)
    
    return cost_matrix


@router.delete("/matrix/{violation_type}")
def delete_cost_matrix(
    violation_type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete cost matrix entry (admin only)"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    cost_matrix = db.query(CostMatrix).filter(
        CostMatrix.violation_type == violation_type
    ).first()
    
    if not cost_matrix:
        raise HTTPException(
            status_code=404,
            detail=f"Cost matrix not found for violation type: {violation_type}"
        )
    
    db.delete(cost_matrix)
    db.commit()
    
    return {"message": "Cost matrix deleted successfully"}


# @router.get("/employee/{employee_id}", response_model=EmployeeCostReport)
# def get_employee_cost_report(
#     employee_id: int,
#     days: int = Query(30, description="Number of days to look back"),
#     db: Session = Depends(get_db),
#     current_user: dict = Depends(get_current_user)
# ):
#     """Get cost report for a specific employee"""
#     end_date = datetime.utcnow()
#     start_date = end_date - timedelta(days=days)
    
#     cost_report = cost_service.get_employee_cost_impact(
#         employee_id=employee_id,
#         db=db,
#         start_date=start_date,
#         end_date=end_date
#     )
    
#     return cost_report


# @router.get("/organization", response_model=OrganizationCostReport)
# def get_organization_cost_report(
#     days: int = Query(30, description="Number of days to look back"),
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     """Get organization-wide cost report"""
#     print("Inside get_organization_cost_report()")
#     end_date = datetime.utcnow()
#     start_date = end_date - timedelta(days=days)
    
#     cost_report = cost_service.get_organization_cost_impact(
#         db=db,
#         start_date=start_date,
#         end_date=end_date
#     )
    
#     return cost_report


@router.post("/calculate")
def calculate_violation_cost(
    violation_type: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Calculate cost for a specific violation type"""
    costs = cost_service.get_violation_cost(violation_type, db)
    
    return {
        "violation_type": violation_type,
        **costs
    }


@router.post("/initialize")
def initialize_cost_matrix(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Initialize cost matrix with industry standard values (admin only)"""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    cost_service.initialize_cost_matrix(db)
    
    return {
        "message": "Cost matrix initialized with industry standard values",
        "count": db.query(CostMatrix).count()
    }
