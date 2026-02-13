from typing import Optional, List, Dict, Tuple
from datetime import datetime
from deepface import DeepFace
from sqlalchemy.orm import Session
from app.models.models import Employee
import numpy as np
import os
import cv2
from ultralytics import YOLO

class FaceRecognitionService:
    """Face Recognition service for employee identification"""
    
    def __init__(self):
        self.model_name = "Facenet"  # Fast and accurate
        self.detector_backend = "opencv"
        self.distance_metric = "cosine"
        self.face_confidence_threshold = 0.6  # Threshold for matching
        # self.yolo_model = YOLO("best.pt")
        self.yolo_model = YOLO('ppe.pt')
        
    def extract_face_encoding(self, image_path: str) -> Optional[List[float]]:
        """
        Extract face embedding from an image
        Returns face encoding as a list of floats
        """
        try:
            # Get face embedding using DeepFace
            embedding_objs = DeepFace.represent(
                img_path=image_path,
                model_name=self.model_name,
                detector_backend=self.detector_backend,
                enforce_detection=True
            )
            
            if embedding_objs and len(embedding_objs) > 0:
                # Return the first face embedding found
                return embedding_objs[0]["embedding"]
            return None
            
        except Exception as e:
            print(f"Error extracting face encoding: {e}")
            return None

    def enroll_employee_face(
        self,
        employee_id: int,
        image_path: str,
        db: Session
    ) -> Tuple[bool, List[str], bool]:

        validation_messages = []

        try:

            # Check for mask and helmet
            ppe_ok, ppe_messages = self.check_helmet_and_mask(image_path)
            if not ppe_ok:
                validation_messages.extend(ppe_messages)
            
            # Detect faces
            faces = DeepFace.extract_faces(
                img_path=image_path,
                detector_backend=self.detector_backend,
                enforce_detection=True
            )

            face_conf = faces[0].get("confidence", 0.0)
            area = faces[0]["facial_area"]

            # Face visibility / occlusion validation
            if face_conf < 0.80:
                validation_messages.append("Face is not clearly visible. Please upload a clear image.")
            
            #Check multiple faces
            if len(faces) != 1:
                validation_messages.append("Image must contain exactly one face")
            
            # Face size validation
            img = cv2.imread(image_path)
            img_h, img_w = img.shape[:2]

            face_area_ratio = (area["w"] * area["h"]) / (img_w * img_h)

            if face_area_ratio < 0.05:
                validation_messages.append("Face appears too small. Please move closer.")

            # # Lighting validation
            # gray = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            # brightness = gray.mean()

            # if brightness < 60:
            #     return False, "Image too dark. Improve lighting."
            # if brightness > 220:
            #     return False, "Image too bright. Avoid backlight."

            # Extract face encoding

            # If any validations failed, return all messages
            if validation_messages:
                return False, validation_messages, False
            
            encoding = self.extract_face_encoding(image_path)
            if encoding is None or len(encoding) < 100:
                validation_messages.append("Failed to extract valid face encoding")

            # Get employee
            employee = db.query(Employee).filter(Employee.id == employee_id).first()
            if not employee:
                validation_messages.append("Employee not found")
                return False, validation_messages, False

            # Prevent overwrite
            # if employee.face_encoding:
            #     return False, "Face already enrolled for this employee"

            # Prevent duplicate face enrollment
            existing_employee, confidence = self.find_matching_employee(
                encoding,
                db,
                threshold=0.8
            )

            if existing_employee:
                validation_messages.append(
                    f"Face already enrolled for employee {existing_employee.employee_id}"
                )

            # If any validations failed, return all messages
            if validation_messages:
                return False, validation_messages, False

            # Save encoding
            employee.face_encoding = encoding
            employee.face_image_path = image_path
            employee.updated_at = datetime.utcnow()

            db.commit()
            return True, ["Face enrolled successfully"], True

        except Exception as e:
            db.rollback()
            return False, ["Unable to detect a clear face. Please upload a clear image."], False

    def find_matching_employee(
        self,
        face_encoding: List[float],
        db: Session,
        threshold: float = None
    ):
        if threshold is None:
            threshold = self.face_confidence_threshold

        try:
            employees = db.query(Employee).filter(
                Employee.is_active == True,
                Employee.face_encoding.isnot(None)
            ).all()

            best_match = None
            best_confidence = 0.0

            for employee in employees:
                confidence = self.compare_faces(
                    face_encoding,
                    employee.face_encoding
                )

                if confidence > best_confidence:
                    best_confidence = confidence
                    best_match = employee

                    if confidence >= 0.90:  # perfect match
                        break

            if best_confidence >= threshold:
                return best_match, best_confidence

            return None, best_confidence

        except Exception as e:
            print(f"Error finding matching employee: {e}")
            return None, 0.0
        
    def compare_faces(self, encoding1: List[float], encoding2: List[float]) -> float:
        
        """
        Compare two face encodings using cosine similarity
        Returns similarity score between 0 and 1 (higher = more similar)
        """
        try:
            enc1 = np.array(encoding1)
            enc2 = np.array(encoding2)

            # Normalize embeddings
            norm1 = np.linalg.norm(enc1)
            norm2 = np.linalg.norm(enc2)

            if norm1 == 0 or norm2 == 0:
                return 0.0

            enc1 = enc1 / norm1
            enc2 = enc2 / norm2

            # Cosine similarity
            similarity = np.dot(enc1, enc2)

            return float(similarity)

        except Exception as e:
            print(f"Error comparing faces: {e}")
            return 0.0
        
    def _validate_landmarks(self, image_path: str) -> bool:
        """
        Blocks MASK / HELMET
        DeepFace fails analysis if landmarks are occluded
        """
        try:
            DeepFace.analyze(
                img_path=image_path,
                actions=["emotion"],
                detector_backend=self.detector_backend,
                enforce_detection=True
            )
            return True
        except Exception:
            return False

    def check_helmet_and_mask(self, image_path: str) -> Tuple[bool, List[str]]:
        """
        Returns (True, "") if face is uncovered
        Returns (False, reason) if helmet or mask detected
        """
        validation_messages = []

        results = self.yolo_model(image_path, conf=0.4, verbose=False)

        for result in results:
            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = result.names[class_id].lower()

                if class_name == "hardhat":
                    validation_messages.append("Please remove helmet before enrolling face")

                if class_name == "mask":
                    validation_messages.append("Please remove mask before enrolling face")

        if validation_messages:
            return False, validation_messages

        return True, []
    
# Global instance
face_service = FaceRecognitionService()
