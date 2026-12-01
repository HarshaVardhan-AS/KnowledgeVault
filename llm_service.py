import os
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from groq import Groq

load_dotenv()

gemini_client = genai.Client(
    api_key=os.getenv("GOOGLE_API_KEY"),
    http_options=types.HttpOptions(
        timeout=10_000,
        retry_options=types.HttpRetryOptions(attempts=1),
    ),
)

groq_client = Groq(
    api_key=os.getenv("GROQ_API_KEY"),
    timeout=15.0,
)

GEMINI_MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]
GROQ_FALLBACK_MODEL = "openai/gpt-oss-120b"


def generate_answer(query: str, chunks: list[str]):
    context = "\n\n".join(chunks)
    prompt = f"""You are a helpful assistant.
Answer the user's question using ONLY the context below.
If the answer is not in the context, say that the information is not available.

Context:
{context}

Question:
{query}"""

    config = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(
            thinking_level=types.ThinkingLevel.LOW
        ),
    )

    yielded_any = False

    for model_name in GEMINI_MODELS:
        try:
            response = gemini_client.models.generate_content_stream(
                model=model_name,
                contents=prompt,
                config=config,
            )
            for chunk in response:
                if chunk.text:
                    yielded_any = True
                    yield chunk.text
            return
        except (errors.APIError, httpx.TimeoutException) as e:
            if yielded_any:
                raise
            print(f"[LLM] Gemini {model_name} failed ({type(e).__name__}), trying next...")

    print(f"[LLM] Falling back to Groq ({GROQ_FALLBACK_MODEL})")
    stream = groq_client.chat.completions.create(
        model=GROQ_FALLBACK_MODEL,
        messages=[{"role": "user", "content": prompt}],
        stream=True,
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content