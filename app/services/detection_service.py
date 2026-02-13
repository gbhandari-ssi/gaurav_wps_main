from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.models import Detection, CostMatrix
from app.services.general_service import GeneralService
from app.models.schemas import CostByDate, CostByViolation, CostGraph

class DetectionService:
    
    @staticmethod
    def _get_total_cost_by_date_range(
        db: Session,
        user_id: int,
        start_date: datetime,
        end_date: datetime
    ) -> float:
        return db.query(
            func.coalesce(
                func.sum(
                    func.coalesce(CostMatrix.medical_cost_avg, 0) +
                    func.coalesce(CostMatrix.legal_cost_avg, 0) +
                    func.coalesce(CostMatrix.insurance_impact_annual, 0) +
                    func.coalesce(CostMatrix.osha_penalty, 0)
                ),
                0.0
            )
        ).select_from(Detection) \
         .join(
            CostMatrix,
            Detection.detection_type == CostMatrix.violation_type
         ).filter(
            Detection.user_id == user_id,
            Detection.created_at >= start_date,
            Detection.created_at < end_date
         ).scalar() or 0.0
    
    
    @staticmethod
    def get_month_over_month_cost_comparison(
        db: Session,
        user_id: int
    ) -> dict:
        """
        Returns month-over-month cost comparison
        """
        now = datetime.utcnow()

        # Current month
        current_month_start = datetime(now.year, now.month, 1)

        # Next month
        if now.month == 12:
            next_month_start = datetime(now.year + 1, 1, 1)
        else:
            next_month_start = datetime(now.year, now.month + 1, 1)

        # Last month
        if now.month == 1:
            last_month_start = datetime(now.year - 1, 12, 1)
        else:
            last_month_start = datetime(now.year, now.month - 1, 1)

        last_month_end = current_month_start

        # Costs
        current_cost = DetectionService._get_total_cost_by_date_range(
            db, user_id, current_month_start, next_month_start
        )

        last_cost = DetectionService._get_total_cost_by_date_range(
            db, user_id, last_month_start, last_month_end
        )

        # Comparison logic
        if last_cost == 0 and current_cost > 0:
            status = "up"
            percentage = 100.0
        elif last_cost == 0 and current_cost == 0:
            status = "no_change"
            percentage = 0.0
        else:
            diff = current_cost - last_cost
            percentage = round(abs(diff) / last_cost * 100, 2)
            status = "up" if diff > 0 else "down"

        return {
            "current_month_cost": current_cost,
            "last_month_cost": last_cost,
            "vs_last_month_status": status,
            "vs_last_month": percentage
        }
    
    @staticmethod
    def get_total_detection_count_for_user(
        db: Session,
        user_id: int
    ) -> int:
        """
        Returns total number of violations (detections) for a user till now
        """
        return db.query(func.count(Detection.id)) \
                 .filter(Detection.user_id == user_id) \
                 .scalar() or 0

    @staticmethod
    def get_current_month_risk_distribution(
        db: Session,
        user_id: int
    ) -> dict:
        """
        Returns current month's risk distribution for a user
        """
        now = datetime.utcnow()
        month_start = datetime(now.year, now.month, 1)

        if now.month == 12:
            next_month_start = datetime(now.year + 1, 1, 1)
        else:
            next_month_start = datetime(now.year, now.month + 1, 1)

        rows = db.query(
            Detection.risk_level,
            func.count(Detection.id)
        ).filter(
            Detection.user_id == user_id,
            Detection.created_at >= month_start,
            Detection.created_at < next_month_start
        ).group_by(
            Detection.risk_level
        ).all()

        # Default response (ensures missing levels return 0)
        distribution = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0
        }

        for risk_level, count in rows:
            distribution[risk_level] = count

        return distribution
    
    @staticmethod
    def get_all_time_risk_distribution(
        db: Session,
        user_id: int
    ) -> dict:
        """
        Returns all-time risk distribution for a user
        """

        rows = db.query(
            Detection.risk_level,
            func.count(Detection.id)
        ).filter(
            Detection.user_id == user_id
        ).group_by(
            Detection.risk_level
        ).all()

        # Default response (ensures missing levels return 0)
        distribution = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0
        }

        for risk_level, count in rows:
            distribution[risk_level] = count

        return distribution

    def build_by_date_graph(db: Session, user_id: int):
        intervals = GeneralService.get_intervals(30, 5)
        result = []

        for start_date, end_date in intervals:
            total_cost = DetectionService._get_total_cost_by_date_range(
                db=db,
                user_id=user_id,
                start_date=datetime.combine(start_date, datetime.min.time()),
                end_date=datetime.combine(end_date + timedelta(days=1), datetime.min.time())  # make end exclusive
            )
            date_label = f"{start_date.strftime('%b %d')}-{end_date.strftime('%b %d')}"
            result.append(
                CostByDate(
                    date=date_label,
                    cost_avoided=total_cost
                )
            )
        
        return result
    
    def build_by_violation_graph(db: Session, user_id: int):
        query = (
            db.query(
                Detection.detection_type.label("violation_type"),
                func.coalesce(
                    func.sum(
                        func.coalesce(CostMatrix.medical_cost_avg, 0) +
                        func.coalesce(CostMatrix.legal_cost_avg, 0) +
                        func.coalesce(CostMatrix.insurance_impact_annual, 0) +
                        func.coalesce(CostMatrix.osha_penalty, 0)
                    ),
                    0.0
                ).label("total_cost_avoided")
            )
            .join(CostMatrix, Detection.detection_type == CostMatrix.violation_type)
            .filter(
                Detection.user_id == user_id,
                Detection.created_at >= datetime.today() - timedelta(days=29),  # last 30 days
                Detection.created_at < datetime.today() + timedelta(days=1)
            )
            .group_by(Detection.detection_type)
            .all()
        )

        return [
            CostByViolation(
                violation_type=r.violation_type,
                total_cost_avoided=r.total_cost_avoided
            )
            for r in query
        ]
    
    def get_cost_graphs(db: Session, user_id: int) -> CostGraph:
        return CostGraph(
            cost_by_date=DetectionService.build_by_date_graph(db, user_id=user_id),
            cost_by_violation=DetectionService.build_by_violation_graph(db, user_id=user_id)
        )

# Global instance
detection_service = DetectionService()
