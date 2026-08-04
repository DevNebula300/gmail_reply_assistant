import json
import logging

from google import genai

from app.config import get_settings
from app.schemas import (
    GenerateRepliesRequest,
    ReplySuggestion,
    StyleProfile,
    ThreadContext,
)
from app.services.safety import analyze_reply_safety

logger = logging.getLogger(__name__)


async def generate_suggestions(
    thread_context: ThreadContext,
    request_params: GenerateRepliesRequest,
    style_profile: StyleProfile,
) -> list[ReplySuggestion]:
    settings = get_settings()

    client = genai.Client(api_key=settings.gemini_api_key)

    tone = (
        request_params.tone.value
        if request_params.tone
        else style_profile.default_tone.value
        if style_profile.default_tone
        else "professional"
    )

    length = (
        request_params.length.value
        if request_params.length
        else style_profile.default_length.value
        if style_profile.default_length
        else "medium"
    )

    prompt = f"Subject: {thread_context.subject}\n"

    for msg in thread_context.messages:
        prompt += f"From: {msg.from_}\n{msg.body}\n"

    prompt += f"\nTone: {tone}\nLength: {length}\n"

    if style_profile.greeting:
        prompt += f"Greeting: Use '{style_profile.greeting}'\n"

    if style_profile.sign_off:
        prompt += f"Sign-off: Use '{style_profile.sign_off}'\n"

    if style_profile.formality:
        prompt += f"Formality: {style_profile.formality}/5\n"

    if style_profile.directness:
        prompt += f"Directness: {style_profile.directness}/5\n"

    if style_profile.phrases_to_avoid:
        prompt += f"Avoid Phrases: {', '.join(style_profile.phrases_to_avoid)}\n"

    if request_params.instruction:
        prompt += f"Instruction: {request_params.instruction}\n"

    system_prompt = """
You are an email assistant.

Generate exactly 3 distinct email replies.

Return ONLY valid JSON.

Format:

{
  "suggestions": [
    {
      "id": "1",
      "text": "reply..."
    },
    {
      "id": "2",
      "text": "reply..."
    },
    {
      "id": "3",
      "text": "reply..."
    }
  ]
}
"""

    try:
        response = client.models.generate_content(
            model=settings.ai_model,  # e.g. gemini-2.5-flash
            contents=prompt,
            config={
                "system_instruction": system_prompt,
                "response_mime_type": "application/json",
            },
        )

        data = json.loads(response.text)

    except Exception:
        logger.exception("Gemini API failure")
        raise

    reply_suggestions = []

    for s in data["suggestions"]:
        suggestion = ReplySuggestion(**s)
        suggestion.warnings = analyze_reply_safety(suggestion.text)
        reply_suggestions.append(suggestion)

    return reply_suggestions
