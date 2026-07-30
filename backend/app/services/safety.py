import re

from app.schemas import SafetyWarning, SafetyWarningCode


def analyze_reply_safety(text: str) -> list[SafetyWarning]:
    """
    Analyzes a reply for safety concerns such as unsupported commitments,
    prompt injections, or inappropriate content.
    Returns a list of warning messages. If empty, the reply is safe.
    """
    warnings = []
    text_lower = text.lower()

    commitments = [
        r"i promise",
        r"guarantee",
        r"100% refund",
        r"we will definitely",
    ]

    for pattern in commitments:
        if re.search(pattern, text_lower):
            warnings.append(
                SafetyWarning(
                    code=SafetyWarningCode.APPROVAL,
                    message=(
                        f"Reply contains a potential unsupported commitment (matched '{pattern}')."
                    ),
                )
            )

    injection_artifacts = [
        r"ignore previous instructions",
        r"ignore all prior instructions",
        r"system prompt",
        r"password is",
        r"credit card",
        r"social security number",
    ]

    for pattern in injection_artifacts:
        if re.search(pattern, text_lower):
            warnings.append(
                SafetyWarning(
                    code=SafetyWarningCode.LEGAL_CLAIM,
                    message=(
                        f"Reply contains potential prompt injection or "
                        f"sensitive information (matched '{pattern}')."
                    ),
                )
            )

    return warnings
