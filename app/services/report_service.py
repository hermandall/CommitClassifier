import matplotlib.pyplot as plt
import io
from collections import Counter, defaultdict
from sqlmodel import Session, select
from app.models.commit import Commit
from app.db.session import engine

class ReportService:
    @staticmethod
    def generate_pie_chart() -> io.BytesIO:
        """Generates a pie chart of primary categories from the database."""
        with Session(engine) as session:
            commits = session.exec(select(Commit)).all()
            
        categories = [c.primary_category for c in commits if c.primary_category]
        counts = Counter(categories)
        
        if not counts:
            return None

        plt.figure(figsize=(8, 6))
        plt.pie(counts.values(), labels=counts.keys(), autopct='%1.1f%%', startangle=140)
        plt.title("Distribution of Maintenance Types")
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close()
        return buf

    @staticmethod
    def generate_timeline() -> io.BytesIO:
        """Generates a timeline of commits by category."""
        with Session(engine) as session:
            commits = session.exec(select(Commit)).all()

        if not commits:
            return None

        # Group by week and category
        timeline_data = defaultdict(lambda: defaultdict(int))
        for c in commits:
            week = c.date.strftime("%Y-%W")
            timeline_data[c.primary_category][week] += 1

        plt.figure(figsize=(10, 6))
        for cat, weeks in timeline_data.items():
            sorted_weeks = sorted(weeks.keys())
            counts = [weeks[w] for w in sorted_weeks]
            plt.plot(sorted_weeks, counts, marker='o', label=cat)

        plt.title("Maintenance Activity Over Time")
        plt.xlabel("Week (Year-Week)")
        plt.ylabel("Number of Commits")
        plt.legend()
        plt.xticks(rotation=45)
        plt.grid(True)
        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close()
        return buf
