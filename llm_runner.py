# llm_runner.py
import os
import requests
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PUTER_API_KEY = os.getenv("PUTER_API_KEY")
AIMLAPI_KEY = os.getenv("AIMLAPI_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")  # new API key

# ---------------------------
# OpenAI runner
# ---------------------------
def run_openai(prompt: str) -> str:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)
        resp = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are Crypto Companion, an expert on blockchain projects and testnets."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=800
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        raise RuntimeError(f"[OpenAI error] {e}")

# ---------------------------
# Gemini runner
# ---------------------------
def run_gemini(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("No GEMINI_API_KEY set")

    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
        headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": GEMINI_API_KEY
        }
        data = {
            "contents": [
                {
                    "parts": [{"text": prompt}]
                }
            ]
        }
        r = requests.post(url, headers=headers, json=data, timeout=30)
        r.raise_for_status()
        resp = r.json()
        candidates = resp.get("candidates", [])
        if candidates and "content" in candidates[0]:
            parts = candidates[0]["content"].get("parts", [])
            if parts and "text" in parts[0]:
                return parts[0]["text"].strip()
        raise RuntimeError(f"[Gemini error] Unexpected response: {resp}")
    except Exception as e:
        raise RuntimeError(f"[Gemini error] {e}")

# ---------------------------
# Puter runner
# ---------------------------
def run_puter(prompt: str) -> str:
    try:
        url = "https://api.puter.com/v2/ai/chat"
        payload = {"prompt": prompt}
        headers = {"Content-Type": "application/json"}
        if PUTER_API_KEY:
            headers["Authorization"] = f"Bearer {PUTER_API_KEY}"

        r = requests.post(url, json=payload, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()

        if isinstance(data, dict):
            text = data.get("response") or data.get("text") or ""
        elif isinstance(data, str):
            text = data
        else:
            text = str(data)
        return text.strip()
    except Exception as e:
        raise RuntimeError(f"[Puter error] {e}")

# ---------------------------
# AIMLAPI runner
# ---------------------------
def run_aimlapi(prompt: str) -> str:
    if not AIMLAPI_KEY:
        raise RuntimeError("No AIMLAPI_KEY set")
    try:
        from openai import OpenAI
        client = OpenAI(
            base_url="https://api.aimlapi.com/v1",
            api_key=AIMLAPI_KEY
        )
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            top_p=0.7,
            frequency_penalty=1,
            max_tokens=None,  # replacing "undefined"
            extra_body={"top_k": 50}
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        raise RuntimeError(f"[AIMLAPI error] {e}")
def run_gemma(prompt: str) -> str:
    if not os.getenv("GROQ_API_KEY"):
        raise RuntimeError("No GROQ_API_KEY set")
    try:
        from groq import Groq
        client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        resp = client.chat.completions.create(
            model="compound-beta-mini",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=1,
            # max_completion_tokens=8192,
            top_p=1,
            stream=False
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        raise RuntimeError(f"[Gemma error] {e}")


# ---------------------------
# Main provider chain
# ---------------------------
def generate_answer(prompt: str) -> str:
    """
    Try OpenAI -> Gemini -> Puter -> AIMLAPI in order.
    Logs which provider succeeded.
    """

    try:
        print("Using groqgemma2...")
        ans = run_gemma(prompt)
        print("Using groqgemma2 → success")
        return ans
    except Exception as e:
        print(f"Groqgemma2 failed → {e}")


    try:
        print("Using OpenAI...")
        ans = run_openai(prompt)
        print("Using OpenAI → success")
        return ans
    except Exception as e:
        print(f"OpenAI failed → {e}")

    try:
        print("Using Gemini...")
        ans = run_gemini(prompt)
        print("Using Gemini → success")
        return ans
    except Exception as e:
        print(f"Gemini failed → {e}")

    try:
        print("Using Puter...")
        ans = run_puter(prompt)
        print("Using Puter → success")
        return ans
    except Exception as e:
        print(f"Puter failed → {e}")

    try:
        print("Using AIMLAPI...")
        ans = run_aimlapi(prompt)
        print("Using AIMLAPI → success")
        return ans
    except Exception as e:
        print(f"AIMLAPI failed → {e}")
        raise RuntimeError("All LLM providers failed.")
