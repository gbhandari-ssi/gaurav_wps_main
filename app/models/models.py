from sqlalchemy import Boolean, Column, Integer, String, Float, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class User(Base):
    """User model for authentication"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    camera_feeds = relationship("CameraFeed", back_populates="owner")
    detections = relationship("Detection", back_populates="user")


class CameraFeed(Base):
    """Camera feed model"""
    __tablename__ = "camera_feeds"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    location = Column(String)
    status = Column(String, default="active")  # active, inactive, error
    camera_type = Column(String, default="live")  # live, uploaded
    stream_url = Column(String)
    file_path = Column(String)
    owner_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    total_cost = Column(Float, default=0.0)
    
    # Relationships
    owner = relationship("User", back_populates="camera_feeds")
    detections = relationship("Detection", back_populates="camera_feed")


class Detection(Base):
    """Detection events model"""
    __tablename__ = "detections"
    
    id = Column(Integer, primary_key=True, index=True)
    camera_feed_id = Column(Integer, ForeignKey("camera_feeds.id"))
    user_id = Column(Integer, ForeignKey("users.id"))
    
    # Detection details
    detection_type = Column(String, nullable=False)  # no_ppe, unsafe_behavior, hazard, etc.
    confidence = Column(Float)
    risk_level = Column(String)  # low, medium, high, critical
    risk_score = Column(Integer)
    
    # Object details
    object_class = Column(String)
    bounding_box = Column(JSON)  # {x, y, width, height}
    
    # Metadata
    frame_path = Column(String)
    video_timestamp = Column(Float)
    description = Column(Text)
    resolved = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    camera_feed = relationship("CameraFeed", back_populates="detections")
    user = relationship("User", back_populates="detections")


class Alert(Base):
    """Alert model for notifications"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    detection_id = Column(Integer, ForeignKey("detections.id"))
    
    alert_type = Column(String, nullable=False)
    severity = Column(String, nullable=False)  # low, medium, high, critical
    message = Column(Text, nullable=False)
    acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(Integer, ForeignKey("users.id"))
    acknowledged_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)


class Report(Base):
    """Report model for analytics"""
    __tablename__ = "reports"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    report_type = Column(String, nullable=False)  # daily, weekly, monthly, custom
    
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    total_detections = Column(Integer, default=0)
    high_risk_count = Column(Integer, default=0)
    medium_risk_count = Column(Integer, default=0)
    low_risk_count = Column(Integer, default=0)
    
    summary = Column(JSON)  # Detailed statistics
    file_path = Column(String)
    
    generated_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)

class CostMatrix(Base):
    """Cost matrix for different violation types"""
    __tablename__ = "cost_matrix"
    
    id = Column(Integer, primary_key=True, index=True)
    violation_type = Column(String, unique=True, nullable=False)
    
    # Medical Costs (USD)
    medical_cost_min = Column(Float, default=0.0)
    medical_cost_max = Column(Float, default=0.0)
    medical_cost_avg = Column(Float, default=0.0)
    
    # Legal Costs (USD)
    legal_cost_min = Column(Float, default=0.0)
    legal_cost_max = Column(Float, default=0.0)
    legal_cost_avg = Column(Float, default=0.0)
    
    # Other Costs
    insurance_impact_annual = Column(Float, default=0.0)  # Annual premium increase
    osha_penalty = Column(Float, default=0.0)
    productivity_loss = Column(Float, default=0.0)
    
    # Metadata
    data_source = Column(String, default="Industry Average")  # OSHA, Custom, etc.
    region = Column(String, default="Michigan, USA")
    last_updated = Column(DateTime, default=datetime.utcnow)
    notes = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Employee(Base):
    """Employee model for face recognition and tracking"""
    __tablename__ = "employees"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String, unique=True, index=True, nullable=False)  # e.g., "EMP001"
    
    # Personal Information
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True)
    phone = Column(String)
    
    # Employment Details
    department = Column(String)
    role = Column(String)
    hire_date = Column(DateTime)
    
    # Face Recognition
    face_encoding = Column(JSON)  # Store face embeddings as JSON array
    face_image_path = Column(String)
    face_confidence_threshold = Column(Float, default=0.6)
    
    # Consent & Compliance
    consent_signed = Column(Boolean, default=False)
    consent_document_path = Column(String)
    consent_date = Column(DateTime)
    
    # Status
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    #Profile picture
    profile_img_path = Column(String)

    # Relationships
    violations = relationship("Violation", back_populates="employee")
    # notifications = relationship("Notification", back_populates="employee")
    # off_hours_events = relationship("OffHoursEvent", back_populates="employee")


class Violation(Base):
    """Enhanced violation model with employee tracking and cost impact"""
    __tablename__ = "violations"
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True)  # Nullable for unknown persons
    detection_id = Column(Integer, ForeignKey("detections.id"))
    camera_feed_id = Column(Integer, ForeignKey("camera_feeds.id"))
    
    # Violation Details
    violation_type = Column(String, nullable=False)  # no_helmet, no_vest, restricted_area, etc.
    risk_level = Column(String, nullable=False)  # critical, high, medium, low
    risk_score = Column(Integer, nullable=False)
    confidence = Column(Float)
    
    # Cost Impact (in USD)
    potential_medical_cost = Column(Float, default=0.0)
    potential_legal_cost = Column(Float, default=0.0)
    insurance_premium_impact = Column(Float, default=0.0)
    osha_penalty_cost = Column(Float, default=0.0)
    total_cost_impact = Column(Float, default=0.0)
    
    # Metadata
    timestamp = Column(DateTime, default=datetime.utcnow)
    frame_path = Column(String)
    description = Column(Text)
    
    # Resolution
    resolved = Column(Boolean, default=False)
    resolved_by = Column(Integer, ForeignKey("users.id"))
    resolved_at = Column(DateTime)
    resolution_notes = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    employee = relationship("Employee", back_populates="violations")
    detection = relationship("Detection")
    camera_feed = relationship("CameraFeed")
    # notifications = relationship("Notification", back_populates="violation")