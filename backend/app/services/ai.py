import logging

from anthropic import AsyncAnthropic

from app.config import get_settings
from app.schemas import GenerateRepliesRequest, ReplySuggestion, StyleProfile, ThreadContext
from app.services.safety import analyze_reply_safety

logger = logging.getLogger(__name__)


async def generate_suggestions(
    thread_context: ThreadContext,
    request_params: GenerateRepliesRequest,
    style_profile: StyleProfile,
) -> list[ReplySuggestion]:
    settings = get_settings()
    client = AsyncAnthropic(api_key=settings.anthropic_api_key or "dummy-key-for-tests")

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

    try:
        response = await client.messages.create(
            model=settings.ai_model,
            max_tokens=1024,
            system=(
                "Generate 3 distinct email reply suggestions matching "
                "the specified style profile and instructions."
            ),
            messages=[{"role": "user", "content": prompt}],
            tools=[
                {
                    "name": "generate_replies",
                    "description": "Output 3 generated replies",
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "suggestions": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "id": {"type": "string"},
                                        "text": {"type": "string"},
                                    },
                                    "required": ["id", "text"],
                                },
                            }
                        },
                        "required": ["suggestions"],
                    },
                }
            ],
            tool_choice={"type": "tool", "name": "generate_replies"},
        )
    except Exception:
        logger.error("api failure due to low usage or renewal")
        raise

    reply_suggestions = []
    for block in response.content:
        if block.type == "tool_use" and block.name == "generate_replies":
            for s in block.input["suggestions"]:
                suggestion = ReplySuggestion(**s)
                suggestion.warnings = analyze_reply_safety(suggestion.text)
                reply_suggestions.append(suggestion)
            break
    return reply_suggestions
