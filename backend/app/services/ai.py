import json
import logging

from google import genai

from app.config import get_settings
from app.schemas import (
    GenerateRepliesRequest,
    ReplySuggestion,
    RewriteDraftRequest,
    RewriteDraftResponse,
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


async def rewrite_draft(request_params: RewriteDraftRequest) -> RewriteDraftResponse:
    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)

    mode = request_params.mode.value
    language = request_params.language

    prompt = f"Original Text:\n{request_params.text}\n\n"

    if mode == "professionalize":
        instruction = "Rewrite the text to be more professional and polished."
    elif mode == "shorten":
        instruction = (
            "Rewrite the text to be more concise and shorter while keeping the core message."
        )
    elif mode == "expand":
        instruction = (
            "Expand on the text, adding relevant details and making it "
            "longer and more comprehensive."
        )
    elif mode == "simplify":
        instruction = (
            "Rewrite the text to be simpler and easier to understand, using plain language."
        )
    elif mode == "translate":
        instruction = f"Translate the text to the target language code: {language}."
    elif mode == "correct_grammar":
        instruction = (
            "Correct any grammatical errors and typos in the text "
            "without drastically changing the style."
        )
    else:
        instruction = "Rewrite the text."

    prompt += f"Instruction: {instruction}\n"
    if language and mode != "translate":
        prompt += f"Maintain the target language: {language}\n"
    system_prompt = """
You are an expert email copywriter and editor.
Rewrite the provided text according to the instructions.
Return ONLY valid JSON in the following format:
{
  "text": "the rewritten text"
}
"""

    try:
        response = client.models.generate_content(
            model=settings.ai_model,
            contents=prompt,
            config={
                "system_instruction": system_prompt,
                "response_mime_type": "application/json",
            },
        )
        data = json.loads(response.text)
        rewritten_text = data.get("text", "")
    except Exception:
        logger.exception("Gemini API failure during rewrite")
        raise

    warnings = analyze_reply_safety(rewritten_text)

    return RewriteDraftResponse(text=rewritten_text, warnings=warnings)
