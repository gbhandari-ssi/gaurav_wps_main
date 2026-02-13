from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import os
import shutil

from app.models.database import get_db
from app.models.models import Employee, Violation, User
from app.models.schemas import (
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    EmployeeWithStats,
    FaceEnrollmentResponse,
    # ViolationWithEmployee
)
from app.core.security import get_current_user
# from app.services.face_service import face_service
from app.core.config import settings
from app.services.employee_service import EmployeeService
from app.services.face_service import face_service

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.post("/", response_model=EmployeeResponse)
def create_employee(
    employee: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Create a new employee"""
    # Check if employee_id already exists
    existing = db.query(Employee).filter(
        Employee.employee_id == employee.employee_id
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Employee ID already exists"
        )
    
    # Check if email already exists
    if employee.email:
        existing_email = db.query(Employee).filter(
            Employee.email == employee.email
        ).first()
        if existing_email:
            raise HTTPException(
                status_code=400,
                detail="Email already exists"
            )
    
    # Create employee
    db_employee = Employee(
        **employee.dict(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    db.add(db_employee)
    db.commit()
    db.refresh(db_employee)
    
    return db_employee


@router.get("/", response_model=List[EmployeeWithStats])
def list_employees(
    skip: int = 0,
    limit: int = 100,
    active_only: bool = True,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """List all employees with their violation stats"""
    query = db.query(Employee)
    
    if active_only:
        query = query.filter(Employee.is_active == True)
    
    employees = query.offset(skip).limit(limit).all()
    
    # Add violation stats for each employee
    result = []
    for emp in employees:
        # Get violation stats
        violations = db.query(Violation).filter(
            Violation.employee_id == emp.id
        ).all()
        
        total_violations = len(violations)
        total_cost = sum(v.total_cost_impact for v in violations)
        last_violation = max([v.timestamp for v in violations]) if violations else None
        
        is_face_enrolled = (
            emp.face_encoding is not None
            and len(emp.face_encoding) > 0
        )

        emp_data = EmployeeWithStats(
            **{c.name: getattr(emp, c.name) for c in emp.__table__.columns},
            total_violations=total_violations,
            total_cost_impact=total_cost,
            last_violation_date=last_violation,
            is_face_enrolled=is_face_enrolled
        )

        result.append(emp_data)
    
    return result


@router.get("/{employee_id}", response_model=EmployeeWithStats)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Get employee details with stats"""
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Get violation stats
    violations = db.query(Violation).filter(
        Violation.employee_id == employee.id
    ).all()
    
    total_violations = len(violations)
    total_cost = sum(v.total_cost_impact for v in violations)
    last_violation = max([v.timestamp for v in violations]) if violations else None

    is_face_enrolled = (
            employee.face_encoding is not None
            and len(employee.face_encoding) > 0
        )
    
    return EmployeeWithStats(
        **{c.name: getattr(employee, c.name) for c in employee.__table__.columns},
        total_violations=total_violations,
        total_cost_impact=total_cost,
        last_violation_date=last_violation,
        is_face_enrolled=is_face_enrolled
    )


@router.put("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: int,
    employee_update: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Update employee information"""
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Update fields
    update_data = employee_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(employee, key, value)
    
    employee.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(employee)
    
    return employee


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    hard_delete: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete employee (soft delete by default)"""
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    if hard_delete and current_user.is_admin:
        # Hard delete (admin only)
        db.delete(employee)
    else:
        # Soft delete
        employee.is_active = False
        employee.updated_at = datetime.utcnow()
    
    db.commit()
    
    return {"message": "Employee deleted successfully"}


# @router.post("/{employee_id}/enroll-face", response_model=FaceEnrollmentResponse)
# async def enroll_employee_face(
#     employee_id: int,
#     file: UploadFile = File(...),
#     db: Session = Depends(get_db),
#     current_user: dict = Depends(get_current_user)
# ):
#     """Upload and enroll employee's face for recognition"""
#     # Get employee
#     employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
    
#     # Validate file type
#     if not file.content_type.startswith('image/'):
#         raise HTTPException(
#             status_code=400,
#             detail="File must be an image"
#         )
    
#     # Create uploads directory if not exists
#     uploads_dir = os.path.join(settings.UPLOAD_DIR, "faces")
#     os.makedirs(uploads_dir, exist_ok=True)
    
#     # Save file
#     file_extension = file.filename.split('.')[-1]
#     filename = f"employee_{employee.employee_id}_{datetime.now().timestamp()}.{file_extension}"
#     file_path = os.path.join(uploads_dir, filename)
    
#     with open(file_path, "wb") as buffer:
#         shutil.copyfileobj(file.file, buffer)
    
#     # Enroll face
#     success, message = face_service.enroll_employee_face(
#         employee_id=employee_id,
#         image_path=file_path,
#         db=db
#     )
    
#     if not success:
#         # Remove file if enrollment failed
#         if os.path.exists(file_path):
#             os.remove(file_path)
        
#         raise HTTPException(status_code=400, detail=message)
    
#     return FaceEnrollmentResponse(
#         success=True,
#         message=message,
#         face_image_path=file_path
#     )


# @router.get("/{employee_id}/violations", response_model=List[ViolationWithEmployee])
# def get_employee_violations(
#     employee_id: int,
#     days: int = 30,
#     db: Session = Depends(get_db),
#     current_user: dict = Depends(get_current_user)
# ):
#     """Get all violations for an employee"""
#     employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
    
#     # Get violations from last N days
#     start_date = datetime.utcnow() - timedelta(days=days)
    
#     violations = db.query(Violation).filter(
#         Violation.employee_id == employee_id,
#         Violation.timestamp >= start_date
#     ).order_by(Violation.timestamp.desc()).all()
    
#     # Format response
#     result = []
#     for v in violations:
#         camera = v.camera_feed
#         result.append(ViolationWithEmployee(
#             **{c.name: getattr(v, c.name) for c in v.__table__.columns},
#             employee_name=f"{employee.first_name} {employee.last_name}",
#             employee_id_number=employee.employee_id,
#             camera_name=camera.name if camera else "Unknown"
#         ))
    
#     return result


# @router.get("/{employee_id}/cost-impact")
# def get_employee_cost_impact(
#     employee_id: int,
#     days: int = 30,
#     db: Session = Depends(get_db),
#     current_user: dict = Depends(get_current_user)
# ):
#     """Get cost impact analysis for an employee"""
#     from app.services.cost_service import cost_service
    
#     employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
#     if not employee:
#         raise HTTPException(status_code=404, detail="Employee not found")
    
#     # Calculate date range
#     end_date = datetime.utcnow()
#     start_date = end_date - timedelta(days=days)
    
#     # Get cost impact
#     cost_report = cost_service.get_employee_cost_impact(
#         employee_id=employee_id,
#         db=db,
#         start_date=start_date,
#         end_date=end_date
#     )
    
#     return cost_report

@router.post("/{employee_id}/profile-image")
def upload_employee_profile_image(
    employee_id: int,
    profile_image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload or replace employee profile image
    """
    employee = EmployeeService.upload_profile_image(
        db=db,
        employee_id=employee_id,
        file=profile_image
    )

    return {
        "message": "Profile image uploaded successfully",
        "employee_id": employee.id,
        "profile_img_path": employee.profile_img_path
    }

@router.post("/{employee_id}/enroll-face", response_model=FaceEnrollmentResponse)
async def enroll_employee_face(
    employee_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Upload and enroll employee's face for recognition"""
    # Get employee
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Validate file type
    if not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=400,
            detail="File must be an image"
        )
    
    # Validate file size (5 MB)
    MAX_MB = 5
    file.file.seek(0, os.SEEK_END)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size > MAX_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be under 5MB")
    
    # Create uploads directory if not exists
    uploads_dir = os.path.join(settings.UPLOAD_DIR, "faces")
    os.makedirs(uploads_dir, exist_ok=True)
    
    # Save file
    file_extension = file.filename.split('.')[-1].lower()
    if file_extension not in settings.ALLOWED_EXTENSIONS_FOR_FACE_ENROLL:
        raise HTTPException(
            status_code=400,
            detail="Only JPG and PNG images are allowed"
        )
    filename = f"employee_{employee.employee_id}_{datetime.now().timestamp()}.{file_extension}"
    file_path = os.path.join(uploads_dir, filename)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Enroll face
    success, message, face_enrollment_req = face_service.enroll_employee_face(
        employee_id=employee_id,
        image_path=file_path,
        db=db
    )
    
    if not success:
        # Remove file if enrollment failed
        if os.path.exists(file_path):
            os.remove(file_path)
        
        return FaceEnrollmentResponse(
            success=False,
            messages=message,
            face_image_path=None,
            face_enrollment_req=face_enrollment_req
        )
    
    return FaceEnrollmentResponse(
        success=True,
        messages=message,
        face_image_path=file_path,
        face_enrollment_req=True
    )