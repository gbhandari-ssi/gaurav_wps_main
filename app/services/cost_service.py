from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.models import CostMatrix, Detection


class CostCalculationService:
    """Service for calculating financial impact of safety violations"""
    
    def __init__(self):
        self.default_costs = {
            'no_helmet': {
                'medical_avg': 25000.0,
                'legal_avg': 50000.0,
                'insurance': 2000.0,
                'osha': 7000.0
            },
            'no_vest': {
                'medical_avg': 15000.0,
                'legal_avg': 30000.0,
                'insurance': 1500.0,
                'osha': 5000.0
            },
            'no_gloves': {
                'medical_avg': 10000.0,
                'legal_avg': 20000.0,
                'insurance': 1000.0,
                'osha': 3000.0
            },
            'unsafe_posture': {
                'medical_avg': 12000.0,
                'legal_avg': 25000.0,
                'insurance': 1500.0,
                'osha': 4000.0
            },
            'restricted_area': {
                'medical_avg': 35000.0,
                'legal_avg': 75000.0,
                'insurance': 3000.0,
                'osha': 10000.0
            },
            'machinery_proximity': {
                'medical_avg': 28000.0,
                'legal_avg': 60000.0,
                'insurance': 2500.0,
                'osha': 8000.0
            },
            'spill_detected': {
                'medical_avg': 8000.0,
                'legal_avg': 15000.0,
                'insurance': 800.0,
                'osha': 2500.0
            },
            'obstacle': {
                'medical_avg': 6000.0,
                'legal_avg': 12000.0,
                'insurance': 600.0,
                'osha': 2000.0
            }
        }
    
    def get_violation_cost(
        self,
        violation_type: str,
        db: Session
    ) -> Dict[str, float]:
        """
        Get cost breakdown for a specific violation type
        Returns dict with medical, legal, insurance, and OSHA costs
        """
        # Try to get from database
        cost_matrix = db.query(CostMatrix).filter(
            CostMatrix.violation_type == violation_type
        ).first()
        
        if cost_matrix:
            return {
                'medical_cost': cost_matrix.medical_cost_avg,
                'legal_cost': cost_matrix.legal_cost_avg,
                'insurance_impact': cost_matrix.insurance_impact_annual,
                'osha_penalty': cost_matrix.osha_penalty,
                'total_cost': (
                    cost_matrix.medical_cost_avg +
                    cost_matrix.legal_cost_avg +
                    cost_matrix.insurance_impact_annual +
                    cost_matrix.osha_penalty
                )
            }
        
        # Fallback to defaults
        default = self.default_costs.get(violation_type, {
            'medical_avg': 10000.0,
            'legal_avg': 20000.0,
            'insurance': 1000.0,
            'osha': 3000.0
        })
        
        total = (
            default['medical_avg'] +
            default['legal_avg'] +
            default['insurance'] +
            default['osha']
        )
        
        return {
            'medical_cost': default['medical_avg'],
            'legal_cost': default['legal_avg'],
            'insurance_impact': default['insurance'],
            'osha_penalty': default['osha'],
            'total_cost': total
        }
    
    def calculate_violation_cost(
        self,
        violation_type: str,
        db: Session
    ) -> Tuple[float, float, float, float, float]:
        """
        Calculate all cost components for a violation
        Returns (medical, legal, insurance, osha, total)
        """
        costs = self.get_violation_cost(violation_type, db)
        
        return (
            costs['medical_cost'],
            costs['legal_cost'],
            costs['insurance_impact'],
            costs['osha_penalty'],
            costs['total_cost']
        )
    
    # def get_employee_cost_impact(
    #     self,
    #     employee_id: int,
    #     db: Session,
    #     start_date: Optional[datetime] = None,
    #     end_date: Optional[datetime] = None
    # ) -> Dict:
    #     """
    #     Calculate total cost impact for a specific employee
    #     """
    #     # Default to last 30 days if no dates provided
    #     if end_date is None:
    #         end_date = datetime.utcnow()
    #     if start_date is None:
    #         start_date = end_date - timedelta(days=30)
        
    #     # Get employee violations
    #     violations = db.query(Violation).filter(
    #         Violation.employee_id == employee_id,
    #         Violation.timestamp >= start_date,
    #         Violation.timestamp <= end_date
    #     ).all()
        
    #     total_medical = sum(v.potential_medical_cost for v in violations)
    #     total_legal = sum(v.potential_legal_cost for v in violations)
    #     total_insurance = sum(v.insurance_premium_impact for v in violations)
    #     total_osha = sum(v.osha_penalty_cost for v in violations)
    #     total_cost = sum(v.total_cost_impact for v in violations)
        
    #     # Count violations by type
    #     violations_by_type = {}
    #     for violation in violations:
    #         vtype = violation.violation_type
    #         violations_by_type[vtype] = violations_by_type.get(vtype, 0) + 1
        
    #     # Get employee info
    #     employee = db.query(Employee).filter(Employee.id == employee_id).first()
        
    #     return {
    #         'employee_id': employee_id,
    #         'employee_name': f"{employee.first_name} {employee.last_name}" if employee else "Unknown",
    #         'employee_id_number': employee.employee_id if employee else None,
    #         'total_violations': len(violations),
    #         'total_medical_cost': round(total_medical, 2),
    #         'total_legal_cost': round(total_legal, 2),
    #         'total_insurance_impact': round(total_insurance, 2),
    #         'total_osha_penalties': round(total_osha, 2),
    #         'total_cost_impact': round(total_cost, 2),
    #         'violations_by_type': violations_by_type,
    #         'average_cost_per_violation': round(total_cost / len(violations), 2) if violations else 0.0,
    #         'date_range_start': start_date,
    #         'date_range_end': end_date
    #     }
    
    # def get_organization_cost_impact(
    #     self,
    #     db: Session,
    #     start_date: Optional[datetime] = None,
    #     end_date: Optional[datetime] = None
    # ) -> Dict:
    #     """
    #     Calculate total cost impact across the organization
    #     """
    #     # Default to last 30 days if no dates provided
    #     if end_date is None:
    #         end_date = datetime.utcnow()
    #     if start_date is None:
    #         start_date = end_date - timedelta(days=30)
        
    #     # Get all violations in date range
    #     violations = db.query(Violation).filter(
    #         Violation.timestamp >= start_date,
    #         Violation.timestamp <= end_date
    #     ).all()
        
    #     total_medical = sum(v.potential_medical_cost for v in violations)
    #     total_legal = sum(v.potential_legal_cost for v in violations)
    #     total_insurance = sum(v.insurance_premium_impact for v in violations)
    #     total_osha = sum(v.osha_penalty_cost for v in violations)
    #     total_cost = sum(v.total_cost_impact for v in violations)
        
    #     # Count violations by type
    #     violations_by_type = {}
    #     for violation in violations:
    #         vtype = violation.violation_type
    #         violations_by_type[vtype] = violations_by_type.get(vtype, 0) + 1
        
    #     # Get employee-wise breakdown
    #     employee_ids = list(set(v.employee_id for v in violations if v.employee_id))
    #     employee_costs = []
        
    #     for emp_id in employee_ids:
    #         emp_cost = self.get_employee_cost_impact(emp_id, db, start_date, end_date)
    #         employee_costs.append(emp_cost)
        
    #     # Sort by total cost (highest first)
    #     employee_costs.sort(key=lambda x: x['total_cost_impact'], reverse=True)
        
    #     # Get total active employees
    #     total_employees = db.query(func.count(Employee.id)).filter(
    #         Employee.is_active == True
    #     ).scalar()
        
    #     # return {
    #     #     'total_employees': total_employees,
    #     #     'employees_with_violations': len(employee_ids),
    #     #     'total_violations': len(violations),
    #     #     'total_medical_cost': round(total_medical, 2),
    #     #     'total_legal_cost': round(total_legal, 2),
    #     #     'total_insurance_impact': round(total_insurance, 2),
    #     #     'total_osha_penalties': round(total_osha, 2),
    #     #     'total_cost_impact': round(total_cost, 2),
    #     #     'average_cost_per_violation': round(total_cost / len(violations), 2) if violations else 0.0,
    #     #     'average_cost_per_employee': round(total_cost / len(employee_ids), 2) if employee_ids else 0.0,
    #     #     'violations_by_type': violations_by_type,
    #     #     'top_cost_employees': employee_costs[:10],  # Top 10
    #     #     'date_range_start': start_date,
    #     #     'date_range_end': end_date
    #     # }

    #     return {
    #         'total_employees': total_employees,
    #         'total_violations': len(violations),
    #         'total_cost_impact': round(total_cost, 2),
    #         'average_cost_per_violation': round(
    #             total_cost / len(violations), 2
    #         ) if violations else 0.0,
    #         'violations_by_type': violations_by_type,
    #         'violations_by_employee': employee_costs,
    #         'date_range_start': start_date,
    #         'date_range_end': end_date
    #     }

    
    def initialize_cost_matrix(self, db: Session) -> None:
        """
        Initialize cost matrix with industry standard values
        """
        cost_data = [
            {
                'violation_type': 'no_helmet',
                'medical_cost_min': 5000.0,
                'medical_cost_max': 50000.0,
                'medical_cost_avg': 25000.0,
                'legal_cost_min': 10000.0,
                'legal_cost_max': 100000.0,
                'legal_cost_avg': 50000.0,
                'insurance_impact_annual': 2000.0,
                'osha_penalty': 7000.0,
                'productivity_loss': 5000.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Head injuries can result in serious medical costs and legal liability'
            },
            {
                'violation_type': 'no_vest',
                'medical_cost_min': 3000.0,
                'medical_cost_max': 30000.0,
                'medical_cost_avg': 15000.0,
                'legal_cost_min': 8000.0,
                'legal_cost_max': 80000.0,
                'legal_cost_avg': 30000.0,
                'insurance_impact_annual': 1500.0,
                'osha_penalty': 5000.0,
                'productivity_loss': 3000.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Visibility-related incidents in industrial settings'
            },
            {
                'violation_type': 'no_gloves',
                'medical_cost_min': 2000.0,
                'medical_cost_max': 20000.0,
                'medical_cost_avg': 10000.0,
                'legal_cost_min': 5000.0,
                'legal_cost_max': 50000.0,
                'legal_cost_avg': 20000.0,
                'insurance_impact_annual': 1000.0,
                'osha_penalty': 3000.0,
                'productivity_loss': 2000.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Hand injuries from machinery or chemicals'
            },
            {
                'violation_type': 'unsafe_posture',
                'medical_cost_min': 4000.0,
                'medical_cost_max': 40000.0,
                'medical_cost_avg': 12000.0,
                'legal_cost_min': 7000.0,
                'legal_cost_max': 70000.0,
                'legal_cost_avg': 25000.0,
                'insurance_impact_annual': 1500.0,
                'osha_penalty': 4000.0,
                'productivity_loss': 3500.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Ergonomic injuries and long-term health issues'
            },
            {
                'violation_type': 'restricted_area',
                'medical_cost_min': 10000.0,
                'medical_cost_max': 100000.0,
                'medical_cost_avg': 35000.0,
                'legal_cost_min': 20000.0,
                'legal_cost_max': 200000.0,
                'legal_cost_avg': 75000.0,
                'insurance_impact_annual': 3000.0,
                'osha_penalty': 10000.0,
                'productivity_loss': 7000.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Unauthorized access to hazardous areas'
            },
            {
                'violation_type': 'machinery_proximity',
                'medical_cost_min': 8000.0,
                'medical_cost_max': 80000.0,
                'medical_cost_avg': 28000.0,
                'legal_cost_min': 15000.0,
                'legal_cost_max': 150000.0,
                'legal_cost_avg': 60000.0,
                'insurance_impact_annual': 2500.0,
                'osha_penalty': 8000.0,
                'productivity_loss': 5500.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Proximity to operating machinery without proper safeguards'
            },
            {
                'violation_type': 'spill_detected',
                'medical_cost_min': 2000.0,
                'medical_cost_max': 25000.0,
                'medical_cost_avg': 8000.0,
                'legal_cost_min': 5000.0,
                'legal_cost_max': 40000.0,
                'legal_cost_avg': 15000.0,
                'insurance_impact_annual': 800.0,
                'osha_penalty': 2500.0,
                'productivity_loss': 2000.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Slip and fall hazards'
            },
            {
                'violation_type': 'obstacle',
                'medical_cost_min': 1500.0,
                'medical_cost_max': 20000.0,
                'medical_cost_avg': 6000.0,
                'legal_cost_min': 3000.0,
                'legal_cost_max': 35000.0,
                'legal_cost_avg': 12000.0,
                'insurance_impact_annual': 600.0,
                'osha_penalty': 2000.0,
                'productivity_loss': 1500.0,
                'data_source': 'OSHA & Michigan Workers Comp',
                'region': 'Michigan, USA',
                'notes': 'Blocked walkways and trip hazards'
            }
        ]
        
        for cost_item in cost_data:
            # Check if already exists
            existing = db.query(CostMatrix).filter(
                CostMatrix.violation_type == cost_item['violation_type']
            ).first()
            
            if not existing:
                cost_matrix = CostMatrix(**cost_item)
                db.add(cost_matrix)
        
        db.commit()

    @staticmethod
    def get_current_month_cost_saving_breakdown(
        db: Session,
        user_id: int
    ) -> dict:
        """
        Returns current month's cost saving breakdown for a user
        """

        now = datetime.utcnow()
        month_start = datetime(now.year, now.month, 1)

        if now.month == 12:
            next_month_start = datetime(now.year + 1, 1, 1)
        else:
            next_month_start = datetime(now.year, now.month + 1, 1)

        result = db.query(
            func.coalesce(func.sum(CostMatrix.insurance_impact_annual), 0),
            func.coalesce(func.sum(CostMatrix.osha_penalty), 0),
            func.coalesce(func.sum(CostMatrix.productivity_loss), 0),
            func.coalesce(func.sum(CostMatrix.medical_cost_avg), 0),
            func.coalesce(func.sum(CostMatrix.legal_cost_avg), 0)
        ).join(
            Detection,
            Detection.detection_type == CostMatrix.violation_type
        ).filter(
            Detection.user_id == user_id,
            Detection.created_at >= month_start,
            Detection.created_at < next_month_start
        ).one()

        return {
            "insurance_premium_saved": float(result[0]),
            "osha_penalties_avoided": float(result[1]),
            "productivity_loss_prevented": float(result[2]),
            "medical_cost_saved": float(result[3]),
            "legal_cost_saved": float(result[4])
        }


# Global instance
cost_service = CostCalculationService()
