import os
import django

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

# Import HR Pipeline
from core.flows.hr_pipeline.flow import HrPipelineFlow


# Sample Resume for Testing
SAMPLE_RESUME = """
Jane Doe
Backend Engineer

Experience:
- 4 years building REST APIs with Python and Django.
- Designed PostgreSQL schemas and optimised queries.
- Worked with Docker and CI/CD pipelines.

Skills: Python, Django, PostgreSQL, Docker, Git, REST APIs.
Soft skills: clear communicator, mentors junior developers.
"""


def main():

    print("Starting HR Pipeline...", flush=True)

    # Create Flow
    flow = HrPipelineFlow()

    print("Flow created successfully!", flush=True)

    result = flow.kickoff(
        candidate_resume=SAMPLE_RESUME,
        job_title="Senior Backend Engineer",
        job_description=(
            "We need a backend engineer to build and scale Django REST APIs "
            "backed by PostgreSQL, with strong testing and cloud deployment skills."
        ),
        required_skills="Python, Django, PostgreSQL, AWS, Testing",
    )

    print("Flow completed successfully!", flush=True)

    print("\n" + "=" * 60)
    print("SCREENING REPORT")
    print("=" * 60)

    print(result.get("screening_report"))

    # Print Interview Questions
    print("\n" + "=" * 60)
    print("INTERVIEW QUESTIONS")
    print("=" * 60)

    print(result.get("interview_questions"))

    print("=" * 60)



if __name__ == "__main__":
    main()