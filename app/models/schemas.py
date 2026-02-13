from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# User Schemas
class UserBase(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(UserBase):
    id: int
    is_active: bool
    is_admin: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None


# Camera Feed Schemas
class CameraFeedBase(BaseModel):
    name: str
    location: Optional[str] = None
    camera_type: str = "live"


class CameraFeedCreate(CameraFeedBase):
    stream_url: Optional[str] = None


class CameraFeedResponse(CameraFeedBase):
    id: int
    status: str
    owner_id: int
    file_path: Optional[str] = None  # Add this line
    created_at: datetime
    total_cost: Optional[float] = None
    total_medical_cost: Optional[float] = 0
    
    class Config:
        from_attributes = True


# Detection Schemas
class DetectionBase(BaseModel):
    detection_type: str
    confidence: float
    risk_level: str
    risk_score: int


class DetectionCreate(DetectionBase):
    camera_feed_id: int
    object_class: Optional[str] = None
    bounding_box: Optional[Dict[str, float]] = None
    description: Optional[str] = None


class DetectionResponse(DetectionBase):
    id: int
    camera_feed_id: int
    user_id: int
    object_class: Optional[str] = None
    bounding_box: Optional[Dict[str, float]] = None
    frame_path: Optional[str] = None
    description: Optional[str] = None
    resolved: bool
    created_at: datetime
    total_cost: Optional[float] = None
    medical_cost_avg: Optional[float] = None
    
    class Config:
        from_attributes = True


# Alert Schemas
class AlertResponse(BaseModel):
    id: int
    alert_type: str
    severity: str
    message: str
    acknowledged: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# Analytics Schemas
class AnalyticsSummary(BaseModel):
    total_detections: int
    resolved_detections: int  # Add this line
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    detections_by_type: Dict[str, int]
    detections_by_hour: Dict[str, int]
    risk_trend: List[Dict[str, Any]]

class CostByDate(BaseModel):
    date: str
    cost_avoided: float

class CostByViolation(BaseModel):
    violation_type: str
    total_cost_avoided: float

class CostGraph(BaseModel):
    cost_by_date: List[CostByDate]
    cost_by_violation: List[CostByViolation]

class DashboardStats(BaseModel):
    active_cameras: int
    total_detections: int
    total_detections_today: int
    high_risk_alerts: int
    medium_risk_alerts: int
    low_risk_alerts: int
    total_detection_cost: Optional[float] = 0
    last_month_detection_cost: Optional[float] = 0
    vs_last_month_status: str   # up / down / no_change
    vs_last_month: float        # percentage
    recent_detections: List[DetectionResponse]
    risk_distribution: Dict[str, int]
    risk_distribution_curr_month: Dict[str, int]
    cost_saving_breakdown: Dict[str, float]
    cost_graph: CostGraph
    


# Report Schemas
class ReportCreate(BaseModel):
    title: str
    report_type: str
    start_date: datetime
    end_date: datetime


class ReportResponse(BaseModel):
    id: int
    title: str
    report_type: str
    start_date: datetime
    end_date: datetime
    total_detections: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    summary: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# Video Processing Schemas
class VideoProcessRequest(BaseModel):
    camera_feed_id: int
    process_interval: int = 1  # Process every N seconds


class VideoProcessResponse(BaseModel):
    status: str
    message: str
    detections_count: int
    processing_time: float
    total_cost: Optional[float] = None
    total_medical_cost: Optional[float] = None


# Cost Matrix Schemas
class CostMatrixBase(BaseModel):
    violation_type: str
    medical_cost_min: float
    medical_cost_max: float
    medical_cost_avg: float
    legal_cost_min: float
    legal_cost_max: float
    legal_cost_avg: float
    insurance_impact_annual: float
    osha_penalty: float
    productivity_loss: float = 0.0


class CostMatrixCreate(CostMatrixBase):
    data_source: str = "Industry Average"
    region: str = "Michigan, USA"
    notes: Optional[str] = None


class CostMatrixUpdate(BaseModel):
    medical_cost_min: Optional[float] = None
    medical_cost_max: Optional[float] = None
    medical_cost_avg: Optional[float] = None
    legal_cost_min: Optional[float] = None
    legal_cost_max: Optional[float] = None
    legal_cost_avg: Optional[float] = None
    insurance_impact_annual: Optional[float] = None
    osha_penalty: Optional[float] = None
    productivity_loss: Optional[float] = None
    notes: Optional[str] = None


class CostMatrixResponse(CostMatrixBase):
    id: int
    data_source: str
    region: str
    notes: Optional[str] = None
    last_updated: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True

# Employee Schemas
class EmployeeBase(BaseModel):
    employee_id: str
    first_name: str
    last_name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None


class EmployeeCreate(EmployeeBase):
    hire_date: Optional[datetime] = None
    consent_signed: bool = False


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class EmployeeResponse(EmployeeBase):
    id: int
    hire_date: Optional[datetime] = None
    face_image_path: Optional[str] = None
    consent_signed: bool
    consent_date: Optional[datetime] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    profile_img_path: Optional[str] = None
    is_face_enrolled: Optional[bool] = False
    
    class Config:
        from_attributes = True


class EmployeeWithStats(EmployeeResponse):
    total_violations: int = 0
    total_cost_impact: float = 0.0
    last_violation_date: Optional[datetime] = None

# Face Enrollment Schema
class FaceEnrollmentResponse(BaseModel):
    success: bool
    face_enrollment_req: bool
    messages: List[str]
    face_image_path: Optional[str] = None
   