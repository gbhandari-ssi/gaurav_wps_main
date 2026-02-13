from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session
from datetime import datetime
import os
import shutil

from app.models.models import Employee
# from app.services.face_service import face_service
from app.core.config import settings

class EmployeeService:
    
    @staticmethod
    def upload_profile_image(
        db: Session,
        employee_id: int,
        file: UploadFile
    ):
        employee = db.query(Employee).filter(
            Employee.id == employee_id
        ).first()

        if not employee:
            raise HTTPException(404, "Employee not found")

        # Validate image type
        if not file.content_type.startswith("image/"):
            raise HTTPException(400, "Only image files allowed")

        upload_dir = settings.EMP_PROFILE_UPLOAD_DIR
        os.makedirs(upload_dir, exist_ok=True)

        file_ext = file.filename.split(".")[-1]
        filename = f"{employee.id}_profile.{file_ext}"
        file_path = os.path.join(upload_dir, filename)

        # Delete old image
        if employee.profile_img_path and os.path.exists(employee.profile_img_path):
            os.remove(employee.profile_img_path)

        # Save new image
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        employee.profile_img_path = file_path
        employee.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(employee)

        return employee