"""
llm.py - the only file that talks to Gemini.

Every example calls ask_gemini(prompt) and gets text back.
LangGraph never calls the LLM itself. Your nodes do, using normal Python.

Setup:
  1. Copy .env.example to .env
  2. Paste your key:  GEMINI_API_KEY=...

Note: the free tier allows about 15 requests per minute. If you hit that
limit, ask_gemini() waits and retries automatically, so the demo keeps going.
"""
import os
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()  # reads the .env file into environment variables

if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("GEMINI_API_KEY is missing. Copy .env.example to .env and paste your key.")

# A fast model, so live demos don't wait. Change it in .env with GEMINI_MODEL=...
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
client = genai.Client()  # picks up GEMINI_API_KEY automatically

MAX_TRIES = 4


def ask_gemini(prompt: str) -> str:
    """Send one prompt to Gemini and return its text answer."""
    for attempt in range(1, MAX_TRIES + 1):
        try:
            response = client.models.generate_content(model=MODEL, contents=prompt)
            return (response.text or "").strip()
        except errors.APIError as e:
            # 429 = too many requests per minute, 503 = model busy. Both are temporary.
            if e.code in (429, 503) and attempt < MAX_TRIES:
                found = re.search(r"retry in ([\d.]+)s", str(e))
                wait = min(float(found.group(1)) + 1, 65) if found else 10 * attempt
                print(f"    (Gemini busy or rate-limited, waiting {wait:.0f}s and retrying...)")
                time.sleep(wait)
                continue
            # Anything else (bad key, bad model name...): one clear line, no long traceback.
            raise SystemExit(f"Gemini API error ({MODEL}): {e.code} {e.status} - {e.message}")
