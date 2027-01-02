import requests

from _common.scraper_http import request

# Data source behind https://registrar.ucla.edu/academics/course-descriptions.
COURSES_URL = 'https://api.ucla.edu/sis/publicapis/course/'


def fetch_codes() -> list[str]:
    codes = []
    with requests.Session() as session:
        subjects = request(session, 'GET', COURSES_URL + 'getallcourses').json()
        for entry in subjects:
            subject = entry['subj_area_cd'].strip()
            # With no term or level filter, the registrar supplies its current
            # course descriptions across undergraduate and graduate levels.
            courses = request(session, 'GET', COURSES_URL + 'getcoursedetail',
                              params={'subjectarea': subject}).json()
            if not isinstance(courses, list):
                raise ValueError(f"Unexpected UCLA course response for {subject}")
            print(f'Fetched {len(courses)} courses for {subject}')
            for course in courses:
                number, separator, _ = course['course_title'].partition('. ')
                if not separator or not number:
                    raise ValueError(f"Missing UCLA course number for {subject}: {course['course_title']!r}")
                code = f"{course['subj_area_cd'].strip()} {number}"
                codes.append(' '.join(code.replace('-', ' ').split()))
    return codes
