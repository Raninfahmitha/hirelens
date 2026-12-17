"""Generates three sample resumes (2 PDF, 1 DOCX) in samples/ for testing the parser."""
import os

import docx
try:
    import pymupdf as fitz
except ImportError:
    import fitz

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")
os.makedirs(OUT, exist_ok=True)

RESUMES = {
    "meera_nair_data_analyst": """MEERA NAIR
Data Analyst
meera.nair@example.com | +65 9123 4567 | linkedin.com/in/meeranair

PROFILE
Data analyst with 3 years of experience turning messy data into dashboards and decisions.

EXPERIENCE
Data Analyst, Brightpath Retail                                  Jun 2022 - Present
- Built Power BI dashboards and automated Excel reporting; wrote SQL (MySQL) for weekly KPI packs.
- Cleaned and analysed sales data with Python, Pandas and NumPy.
Junior Analyst, Orchard Logistics                                Jan 2021 - May 2022
- Produced Tableau reports and statistical analysis of delivery times.

EDUCATION
B.Tech Information Technology, Anna University, 2016 - 2020

SKILLS
Python, SQL, Power BI, Tableau, Excel, Statistics, Pandas, NumPy, Git
""",
    "rohan_iyer_developer": """Name: Rohan Iyer
Email: rohan.iyer@example.com
Phone: +91 98765 43210

SUMMARY
5+ years of experience building backend services.

WORK EXPERIENCE
Software Developer - Nimbus Labs, 2020 - 2024
Built REST APIs with Flask and Django, deployed on AWS using Docker. Worked in an Agile (Scrum) team.
Intern - Codeworks, Jun 2019 - Aug 2019

EDUCATION
M.Tech Computer Science, IIT Madras

TECHNICAL SKILLS
Java, Python, JavaScript, HTML5, CSS3, MySQL, MongoDB, GitHub, Linux
""",
}


def pdf(name, text):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(48, 48, 548, 794), text, fontsize=10.5, fontname="helv")
    doc.save(os.path.join(OUT, name + ".pdf"))


for name, text in RESUMES.items():
    pdf(name, text)

d = docx.Document()
for line in """PRIYA SHARMA
priya.sharma@example.com  |  98450 12345

EXPERIENCE
QA Engineer, Testify Systems   Mar 2021 - Dec 2023
Manual testing and test automation with Selenium and pytest. Version control with Git.

EDUCATION
BCA, Christ University, 2018 - 2021

SKILLS
Testing, Selenium, Python, Java, SQL, Communication, Agile""".split("\n"):
    d.add_paragraph(line)
d.save(os.path.join(OUT, "priya_sharma_qa.docx"))
print(sorted(os.listdir(OUT)))
