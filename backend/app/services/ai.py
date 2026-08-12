import json
import logging
import re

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


def _extract_json_from_text(text: str) -> dict:
    """Robustly extract JSON even if wrapped in markdown blocks."""
    if not text:
        return {}
    # Remove markdown formatting
    text = re.sub(r"^```(?:json)?", "", text.strip(), flags=re.MULTILINE)
    text = re.sub(r"```$", "", text.strip(), flags=re.MULTILINE)
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        logger.error(f"Failed to parse JSON: {text}")
        return {}


def _generate_with_fallback(client: genai.Client, initial_model: str, contents: str, config: dict):
    """Attempt generation with fallbacks if the primary model is unavailable."""
    models_to_try = [
        initial_model,
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
    ]
    # Keep only unique models while preserving order
    seen = set()
    models = [x for x in models_to_try if not (x in seen or seen.add(x))]

    last_exception = None
    for model in models:
        try:
            logger.info(f"Attempting generation with model: {model}")
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except Exception as e:
            logger.warning(
                f"Model {model} failed: {str(e)}. Falling back to next model if available."
            )
            last_exception = e

    logger.exception("All Gemini models failed.")
    if last_exception:
        raise last_exception
    raise ValueError("No models available to try.")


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
        response = _generate_with_fallback(
            client=client,
            initial_model=settings.ai_model,
            contents=prompt,
            config={
                "system_instruction": system_prompt,
                "response_mime_type": "application/json",
            },
        )
        data = _extract_json_from_text(response.text)

    except Exception:
        logger.exception("Gemini API failure")
        raise

    reply_suggestions = []

    # Robustly find the suggestions list
    suggestions_data = data.get("suggestions", [])
    if not suggestions_data:
        # Fallback if the model didn't use the wrapper 'suggestions' key
        if isinstance(data, list):
            suggestions_data = data
        elif "replies" in data:
            suggestions_data = data["replies"]

    for s in suggestions_data:
        # Ensure we have required keys, skip malformed ones
        if not isinstance(s, dict) or "text" not in s:
            continue
        # Default ID if not provided
        if "id" not in s:
            s["id"] = str(len(reply_suggestions) + 1)

        suggestion = ReplySuggestion(**s)
        suggestion.warnings = analyze_reply_safety(suggestion.text)
        reply_suggestions.append(suggestion)

    return reply_suggestions


async def rewrite_draft(request_params: RewriteDraftRequest) -> RewriteDraftResponse:
    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)

    mode = (
        request_params.mode.value if hasattr(request_params.mode, "value") else request_params.mode
    )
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
        response = _generate_with_fallback(
            client=client,
            initial_model=settings.ai_model,
            contents=prompt,
            config={
                "system_instruction": system_prompt,
                "response_mime_type": "application/json",
            },
        )
        data = _extract_json_from_text(response.text)
        rewritten_text = data.get("text", "")
    except Exception:
        logger.exception("Gemini API failure during rewrite")
        raise

    warnings = analyze_reply_safety(rewritten_text)

    return RewriteDraftResponse(text=rewritten_text, warnings=warnings)
