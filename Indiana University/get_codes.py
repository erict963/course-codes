"""Read IU's public class search and professional school bulletins."""

from concurrent.futures import ThreadPoolExecutor
import re
import unicodedata
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from _common.scraper_http import request


COURSE_SEARCH = "https://sisjee.iu.edu/sisigps-prd/web/igps/course/search/"
# The public search renders these campus choices in the browser.
CAMPUSES = ("IUBLA", "IUCOA", "IUEAA", "IUFTW", "IUINA", "IUKOA", "IUNWA", "IUSBA", "IUSEA")
MEDICINE = "https://medicine.iu.edu/mse/education/electives"
MAURER = "https://law.indiana.edu/academics/courses/index.html"
MCKINNEY = "https://mckinneylaw.iu.edu/courses/official-descriptions/index.html"
DENTISTRY = "https://bulletin.iu.edu/iu/dentistry/2026-2027/"
DENTAL_SECTIONS = ("dds/curriculum.shtml", "graduate/graduate_courses.shtml")
KELLEY_DIRECT = "https://kelley.iu.edu/programs/online/mba-curriculum/index.html"
ELECTIVE_LISTS = {
    "/mse/electives": "#UrlElectivesList",
    "/mse/electives-two-week": "#UrlElectives2WList",
    "/mse/critical-care-selectives": "#UrlCriticalCareList",
    "/mse/career-exploration": "#UrlCareerExplorationList",
    "/mse/mind-body-medicine": "#UrlMindBodyMedList",
}
TITLE_CHARACTERS = re.compile(r"[^A-Z0-9& :.,/()-]")


def get_term_codes(task):
    campus, term = task
    with requests.Session() as session:
        offset = 0
        codes = set()
        while True:
            result = request(
                session, "POST", COURSE_SEARCH + "courses.json",
                json={"inst": campus, "strm": term, "filters": {}, "from": offset},
            ).json()
            courses = result["courses"]
            codes.update(f"{course['subject']} {course['catalogNumber']}" for course in courses)
            offset += len(courses)
            if offset == result["count"]:
                return codes
            if not courses or offset > result["count"]:
                raise ValueError(f"Incomplete course search results for {campus} term {term} at {offset}")


def format_elective(course):
    number = course["Number"].strip()
    title = unicodedata.normalize("NFKD", course["Title"].upper()).encode("ascii", "ignore").decode()
    title = " ".join(TITLE_CHARACTERS.sub(" ", title).split())
    max_title_length = 39 - len(number)
    if len(title) > max_title_length:
        cropped = title[:max_title_length]
        if title[max_title_length] != " " and " " in cropped:
            cropped = cropped.rsplit(" ", 1)[0]
        title = cropped.rstrip(" ,.-:/")
    if not number or not title:
        raise ValueError(f"Missing number or title for medical elective {number!r}")
    return f"{number} {title}"


def get_elective_codes(session):
    response = request(session, "GET", MEDICINE)
    index = BeautifulSoup(response.content, "html.parser")
    years_url = urljoin(MEDICINE, index.select_one("#UrlActiveAcademicYearsList")["value"])
    years = request(session, "GET", years_url, params={"itemId": "undefined"}).json()
    if not years:
        raise ValueError("No active School of Medicine academic years found")

    codes = set()
    for path, selector in ELECTIVE_LISTS.items():
        page_url = urljoin(MEDICINE, path)
        page = BeautifulSoup(request(session, "GET", page_url).content, "html.parser")
        feed_url = urljoin(page_url, page.select_one(selector)["value"])
        item_id = page.select_one("#EnvironmentAPIurl")["value"]
        for year in years:
            response = request(
                session, "GET", feed_url,
                params={"itemId": item_id, "academicYearId": year["ConstantId"]},
            )
            codes.update(format_elective(item["Course"]) for item in response.json())
    if not codes:
        raise ValueError("No School of Medicine electives found")
    return codes


def get_law_codes(session):
    maurer = BeautifulSoup(request(session, "GET", MAURER).content, "html.parser")
    maurer_codes = {
        f"LAW-B {match[1]}"
        for item in maurer.select("main li")
        if (match := re.match(r"B(\d{3})\b", item.get_text(" ", strip=True)))
    }
    mckinney = BeautifulSoup(request(session, "GET", MCKINNEY).content, "html.parser")
    mckinney_codes = {
        f"LAW-{prefix} {match[2]}"
        for item in mckinney.select("main p > strong:first-child")
        if (match := re.search(r"\b(D/N|D|N|G)\s*(\d{3})$", item.get_text(" ", strip=True)))
        for prefix in match[1].split("/")
    }
    if not maurer_codes or not mckinney_codes:
        raise ValueError("Missing course descriptions in an Indiana University law catalog")
    return maurer_codes | mckinney_codes


def get_dental_codes(session):
    codes = set()
    for section in DENTAL_SECTIONS:
        url = DENTISTRY + section
        page = BeautifulSoup(request(session, "GET", url).content, "html.parser")
        section_codes = {
            f"DENT-{match[1]} {match[2]}"
            for item in page.select("strong")
            if (match := re.match(r"DENT\s+([A-Z])(\d{3})\b", item.get_text(" ", strip=True)))
        }
        if not section_codes:
            raise ValueError(f"No dental course descriptions found at {url}")
        codes.update(section_codes)
    return codes


def get_kelley_direct_codes(session):
    page = BeautifulSoup(request(session, "GET", KELLEY_DIRECT).content, "html.parser")
    codes = {
        f"{match[1]} {match[2]}"
        for match in re.finditer(r"\b(BUKD-[A-Z])\s*(\d{3})\b", page.get_text(" ", strip=True))
    }
    if not codes:
        raise ValueError("No course codes found in the Kelley Direct MBA curriculum")
    return codes


def fetch_codes() -> list[str]:
    with requests.Session() as session:
        tasks = []
        for campus in CAMPUSES:
            terms = request(session, "GET", COURSE_SEARCH + "terms.json", params={"inst": campus}).json()
            if not terms:
                raise ValueError(f"No published terms found for {campus}")
            tasks.extend((campus, term["strm"]) for term in terms)
        codes = get_elective_codes(session)
        codes.update(get_law_codes(session), get_dental_codes(session), get_kelley_direct_codes(session))

    with ThreadPoolExecutor(max_workers=5) as workers:
        for term_codes in workers.map(get_term_codes, tasks):
            codes.update(term_codes)
    return sorted(codes)
