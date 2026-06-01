import io
from collections import Counter, defaultdict

import matplotlib.pyplot as plt
from sqlmodel import Session, select

from app.db.session import engine
from app.models.commit import Commit


class ReportService:
    @staticmethod
    def _commits(repository_id: int | None = None) -> list[Commit]:
        with Session(engine) as session:
            query = select(Commit)
            if repository_id is not None:
                query = query.where(Commit.repository_id == repository_id)
            return session.exec(query).all()

    @staticmethod
    def get_category_distribution(repository_id: int | None = None) -> dict[str, int]:
        """Return primary-category counts, optionally scoped to one repository."""
        commits = ReportService._commits(repository_id)
        counts = Counter(c.primary_category for c in commits if c.primary_category)
        return dict(sorted(counts.items()))

    @staticmethod
    def get_timeline_counts(repository_id: int | None = None) -> dict[str, dict[str, int]]:
        """Return category -> week -> count data, optionally scoped to one repository."""
        commits = ReportService._commits(repository_id)
        timeline_data = defaultdict(lambda: defaultdict(int))
        for commit in commits:
            if not commit.primary_category:
                continue
            week = commit.date.strftime("%Y-%W")
            timeline_data[commit.primary_category][week] += 1
        return {
            category: dict(sorted(weeks.items()))
            for category, weeks in sorted(timeline_data.items())
        }

    @staticmethod
    def generate_pie_chart(repository_id: int | None = None) -> io.BytesIO | None:
        """Generate a primary-category pie chart, optionally scoped to one repository."""
        counts = ReportService.get_category_distribution(repository_id)
        if not counts:
            return None

        plt.figure(figsize=(8, 6))
        plt.pie(counts.values(), labels=counts.keys(), autopct='%1.1f%%', startangle=140)
        title = "Distribution of Maintenance Types"
        if repository_id is not None:
            title += f" — Repository {repository_id}"
        plt.title(title)

        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        plt.close()
        return buf

    @staticmethod
    def generate_timeline(repository_id: int | None = None) -> io.BytesIO | None:
        """Generate a maintenance timeline, optionally scoped to one repository."""
        timeline_data = ReportService.get_timeline_counts(repository_id)
        if not timeline_data:
            return None

        plt.figure(figsize=(10, 6))
        for category, weeks in timeline_data.items():
            sorted_weeks = sorted(weeks.keys())
            counts = [weeks[week] for week in sorted_weeks]
            plt.plot(sorted_weeks, counts, marker='o', label=category)

        title = "Maintenance Activity Over Time"
        if repository_id is not None:
            title += f" — Repository {repository_id}"
        plt.title(title)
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
