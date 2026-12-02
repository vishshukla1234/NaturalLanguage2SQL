import os
import re

import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
_model = genai.GenerativeModel(os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))

SYSTEM_PROMPT = """
You are an expert in converting English questions to SQLite queries.
The database has one table named STUDENT with columns: NAME, CLASS, SECTION, MARKS.

Example 1 - How many records are present?
SELECT COUNT(*) FROM STUDENT;

Example 2 - Tell me all the students studying in Software Engineer class?
SELECT * FROM STUDENT WHERE CLASS = "Software Engineer";

Return only the SQL. No explanation, no markdown fences, no 'sql' label.
"""


def generate_sql(question: str) -> str:
    response = _model.generate_content([SYSTEM_PROMPT, question])
    text = response.text.strip()
    # Safety net in case the model still wraps the query in fences.
    text = re.sub(r"^```(?:sql)?|```$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip()
    return text
