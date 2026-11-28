"""Thin wrapper around the Gemini API (proprietary LLM for systems S1-S3).

Setup
  1. Get a free key at https://aistudio.google.com/apikey
  2. Create a file called .env in the project folder containing:
         GEMINI_API_KEY=your-key-here
         GEMINI_MODEL=gemini-2.5-flash
     (.env is in .gitignore, so the key never goes to GitHub.)

GEMINI_MODEL can be any model listed in AI Studio; the exact id used is
saved with every output, as required by Section 1.5 of the proposal.
"""
import os
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "gemini-2.5-flash"


def _load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Gemini:
    def __init__(self, model: str | None = None, temperature: float = 0.0, max_retries: int = 6):
        _load_env()
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise SystemExit("GEMINI_API_KEY not set. Create a .env file - see src/llm.py.")
        from google import genai  # imported here so --dry-run works without the package
        from google.genai import types

        self.client = genai.Client(api_key=key)
        self.types = types
        self.model = model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
        self.temperature = temperature
        self.max_retries = max_retries

    def meta(self) -> dict:
        return {"model": self.model, "temperature": self.temperature, "access_date": date.today().isoformat()}

    def generate(self, prompt: str) -> str:
        from google.genai import errors

        config = self.types.GenerateContentConfig(temperature=self.temperature, max_output_tokens=1024)
        for attempt in range(self.max_retries):
            try:
                resp = self.client.models.generate_content(model=self.model, contents=prompt, config=config)
                return (resp.text or "").strip()
            except errors.ClientError as e:
                if e.code == 404:
                    raise SystemExit(f"Model '{self.model}' not found. Pick one from AI Studio and set GEMINI_MODEL in .env.")
                if e.code == 429:
                    if "per day" in str(e).lower() or "PerDay" in str(e):
                        raise DailyQuotaExceeded(str(e)) from e
                    wait = min(60, 2 ** attempt * 5)
                    print(f"  rate limited, waiting {wait}s ...")
                    time.sleep(wait)
                    continue
                raise
            except errors.ServerError:
                time.sleep(2 ** attempt * 3)
        raise RuntimeError("Gemini request failed after retries")


class DailyQuotaExceeded(Exception):
    """Free-tier daily limit reached. Progress is saved; run the same command tomorrow."""
