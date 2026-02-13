from datetime import datetime, timedelta

class GeneralService:

    @staticmethod
    def get_intervals(total_days=30, interval_length=5):
        """
        Generate consecutive intervals of given length within the last `total_days` days including today.

        Args:
            total_days (int): Total number of days to consider (default: 30)
            interval_length (int): Length of each interval in days (default: 5)
        
        Returns:
            List of tuples: [(start_date, end_date), ...]
        """
        today = datetime.today().date()
        start = today - timedelta(days=total_days - 1)  # include today
        intervals = []

        current_start = start
        while current_start <= today:
            current_end = current_start + timedelta(days=interval_length - 1)
            if current_end > today:
                current_end = today
            intervals.append((current_start, current_end))
            current_start = current_end + timedelta(days=1)

        return intervals