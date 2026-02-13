import cv2
import numpy as np
from ultralytics import YOLO
from typing import List, Dict, Tuple, Optional
import os
from datetime import datetime
from app.core.config import settings

class ComputerVisionService:
    """Computer Vision service for workplace safety detection"""
        
    def __init__(self):
        self.model = None
        self.load_model()

        self.person_violation_memory = {}
        self.MIN_PERSON_HEIGHT = 80
        self.VIOLATION_FRAME_THRESHOLD = 3
        
        # PPE class mapping (for demonstration)
        # self.ppe_classes = {
        #     'helmet': 0,
        #     'vest': 1,
        #     'gloves': 2,
        #     'mask': 3,
        #     'boots': 4,
        #     'person': 5
        # }
        
        # Risk assessment rules
        self.risk_rules = {
            'no_helmet': {'risk_score': 90, 'level': 'critical'},
            'no_vest': {'risk_score': 80, 'level': 'high'},
            'no_gloves': {'risk_score': 60, 'level': 'medium'},
            'unsafe_posture': {'risk_score': 70, 'level': 'high'},
            'restricted_area': {'risk_score': 85, 'level': 'high'},
            'machinery_proximity': {'risk_score': 75, 'level': 'high'},
            'spill_detected': {'risk_score': 65, 'level': 'medium'},
            'obstacle': {'risk_score': 50, 'level': 'medium'},
        }
    
    def load_model(self):
        """Load YOLO model"""
        try:
            # Download YOLOv8 model if not exists
            model_path = settings.MODEL_PATH
            if not os.path.exists(os.path.dirname(model_path)):
                os.makedirs(os.path.dirname(model_path), exist_ok=True)
            
            # self.model = YOLO('yolov8n.pt')  # Using nano model for speed
            # self.model = YOLO('best.pt')
            self.model = YOLO('ppe.pt')
            print(f"✓ YOLO model loaded successfully")
            print(f"----------------- {self.model.names} --------------------")
        except Exception as e:
            print(f"✗ Error loading model: {e}")
            self.model = None
    
    
    def normalize_label(self, label: str) -> str:
        """Normalize YOLO class labels"""
        return label.lower().replace("-", "_").replace(" ", "_")
    
    def detect_objects(self, frame: np.ndarray) -> List[Dict]:
        """Detect objects in frame using YOLO"""

        if self.model is None:
            return []

        results = self.model(
            frame,
            conf=settings.CONFIDENCE_THRESHOLD,
            iou=settings.IOU_THRESHOLD,
            verbose=False
        )

        detections = []

        for result in results:
            for box in result.boxes:
                class_id = int(box.cls[0])
                raw_name = result.names[class_id]
                class_name = self.normalize_label(raw_name)

                detections.append({
                    'class_id': class_id,
                    'class_name': class_name,
                    'confidence': float(box.conf[0]),
                    'bbox': {
                        'x': float(box.xyxy[0][0]),
                        'y': float(box.xyxy[0][1]),
                        'width': float(box.xyxy[0][2] - box.xyxy[0][0]),
                        'height': float(box.xyxy[0][3] - box.xyxy[0][1])
                    }
                })

        return detections
    
    def assess_ppe_compliance(self, detections: List[Dict]) -> List[Dict]:
        """
        Improved PPE compliance logic (Production-style reasoning)
        """

        violations = []

        persons = [d for d in detections if d['class_name'] == 'person']
        helmets = [d for d in detections if d['class_name'] == 'hardhat']
        vests = [d for d in detections if d['class_name'] == 'safety_vest']

        for idx, person in enumerate(persons):

            person_bbox = person['bbox']
            person_height = person_bbox['height']

            # Ignore very small persons (background noise)
            if person_height < self.MIN_PERSON_HEIGHT:
                continue

            person_id = idx

            helmet_found = False
            vest_found = False

            for helmet in helmets:
                if self._is_helmet_on_person(person_bbox, helmet['bbox']):
                    helmet_found = True
                    break

            for vest in vests:
                if self._is_vest_on_person(person_bbox, vest['bbox']):
                    vest_found = True
                    break

            if person_id not in self.person_violation_memory:
                self.person_violation_memory[person_id] = {
                    "no_helmet": 0,
                    "no_vest": 0
                }

            if not helmet_found:
                self.person_violation_memory[person_id]["no_helmet"] += 1
            else:
                self.person_violation_memory[person_id]["no_helmet"] = 0

            if not vest_found:
                self.person_violation_memory[person_id]["no_vest"] += 1
            else:
                self.person_violation_memory[person_id]["no_vest"] = 0

            if self.person_violation_memory[person_id]["no_helmet"] >= self.VIOLATION_FRAME_THRESHOLD:
                violations.append({
                    'type': 'no_helmet',
                    'person_bbox': person_bbox,
                    'confidence': person['confidence'],
                    'description': 'Person detected without helmet'
                })

            if self.person_violation_memory[person_id]["no_vest"] >= self.VIOLATION_FRAME_THRESHOLD:
                violations.append({
                    'type': 'no_vest',
                    'person_bbox': person_bbox,
                    'confidence': person['confidence'],
                    'description': 'Person detected without safety vest'
                })

        return violations
    
    def _boxes_overlap(self, box1: Dict, box2: Dict) -> bool:
        """Check if two bounding boxes overlap"""
        x1_min, y1_min = box1['x'], box1['y']
        x1_max, y1_max = box1['x'] + box1['width'], box1['y'] + box1['height']
        
        x2_min, y2_min = box2['x'], box2['y']
        x2_max, y2_max = box2['x'] + box2['width'], box2['y'] + box2['height']
        
        return not (x1_max < x2_min or x2_max < x1_min or y1_max < y2_min or y2_max < y1_min)
    
    def calculate_risk_score(self, violation_type: str) -> Tuple[int, str]:
        """Calculate risk score and level for a violation"""
        rule = self.risk_rules.get(violation_type, {'risk_score': 50, 'level': 'medium'})
        return rule['risk_score'], rule['level']
    
    def draw_detections(self, frame: np.ndarray, detections: List[Dict], violations: List[Dict]) -> np.ndarray:
        """Draw bounding boxes and labels on frame"""
        annotated_frame = frame.copy()
        
        # Draw normal detections in green
        for detection in detections:
            bbox = detection['bbox']
            x, y, w, h = int(bbox['x']), int(bbox['y']), int(bbox['width']), int(bbox['height'])
            
            cv2.rectangle(annotated_frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            label = f"{detection['class_name']} {detection['confidence']:.2f}"
            cv2.putText(annotated_frame, label, (x, y - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        
        # Draw violations in red
        for violation in violations:
            bbox = violation['person_bbox']
            x, y, w, h = int(bbox['x']), int(bbox['y']), int(bbox['width']), int(bbox['height'])
            
            cv2.rectangle(annotated_frame, (x, y), (x + w, y + h), (0, 0, 255), 3)
            label = violation['type'].replace('_', ' ').upper()
            cv2.putText(annotated_frame, label, (x, y - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        return annotated_frame
    
    def process_video_frame(self, frame: np.ndarray) -> Dict:
        """
        Process a single video frame
        Returns detection results with risk assessment
        """
        # Detect objects
        detections = self.detect_objects(frame)
        
        # Assess PPE compliance
        violations = self.assess_ppe_compliance(detections)
        
        # Draw annotations
        annotated_frame = self.draw_detections(frame, detections, violations)
        
        # Calculate overall risk
        max_risk_score = 0
        risk_level = 'low'
        
        if violations:
            for violation in violations:
                score, level = self.calculate_risk_score(violation['type'])
                if score > max_risk_score:
                    max_risk_score = score
                    risk_level = level
        
        return {
            'detections': detections,
            'violations': violations,
            'risk_score': max_risk_score,
            'risk_level': risk_level,
            'annotated_frame': annotated_frame
        }
    
    def process_video_file(self, video_path: str, output_dir: str, frame_interval: int = 30) -> List[Dict]:
        """
        Process entire video file
        Returns list of all detections
        """

        cap = cv2.VideoCapture(video_path)
        frame_count = 0
        all_detections = []
        
        os.makedirs(output_dir, exist_ok=True)
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            # Process every Nth frame
            if frame_count % frame_interval == 0:
                result = self.process_video_frame(frame)
                
                if result['violations']:
                    # Save annotated frame
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    frame_filename = f"detection_{timestamp}_{frame_count}.jpg"
                    frame_path = os.path.join(output_dir, frame_filename)
                    cv2.imwrite(frame_path, result['annotated_frame'])
                    
                    result['frame_number'] = frame_count
                    result['frame_path'] = frame_path
                    all_detections.append(result)
            
            frame_count += 1
        
        cap.release()
        return all_detections

    def _is_helmet_on_person(self, person_bbox: Dict, helmet_bbox: Dict) -> bool:
        """
        Helmet must be in top 35% of person bounding box
        """

        px, py = person_bbox['x'], person_bbox['y']
        pw, ph = person_bbox['width'], person_bbox['height']

        hx, hy = helmet_bbox['x'], helmet_bbox['y']
        hh = helmet_bbox['height']

        helmet_center_y = hy + hh / 2

        helmet_zone_top = py
        helmet_zone_bottom = py + ph * 0.35

        return helmet_zone_top <= helmet_center_y <= helmet_zone_bottom


    def _is_vest_on_person(self, person_bbox: Dict, vest_bbox: Dict) -> bool:
        """
        Vest must be in torso region (35%–85%)
        """

        px, py = person_bbox['x'], person_bbox['y']
        pw, ph = person_bbox['width'], person_bbox['height']

        vx, vy = vest_bbox['x'], vest_bbox['y']
        vh = vest_bbox['height']

        vest_center_y = vy + vh / 2

        torso_top = py + ph * 0.35
        torso_bottom = py + ph * 0.85

        return torso_top <= vest_center_y <= torso_bottom
    
    def _is_violation_for_person(self, person_bbox: Dict, detections: List[Dict], violation_class: str) -> bool:
        """Check if a NO-* violation overlaps with a person"""
        for d in detections:
            if d['class_name'] == violation_class:
                if self._boxes_overlap(person_bbox, d['bbox']):
                    return True
        return False
    
    def _check_ppe_nearby(self, person_bbox: Dict, detections: List[Dict], ppe_type: str) -> bool:
        """Check if PPE is detected near person"""
        for detection in detections:
            if ppe_type in detection['class_name'].lower():
                # Check if PPE is within person's bounding box area (simplified)
                if self._boxes_overlap(person_bbox, detection['bbox']):
                    return True
        return False

# Global instance
cv_service = ComputerVisionService()
