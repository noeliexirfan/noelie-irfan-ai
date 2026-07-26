"""
Emotion Engine.

This is a lightweight, transparent heuristic classifier — NOT a machine-learning
sentiment model and not genuine understanding. It scans the user's message for
keyword/pattern signals (word lists, punctuation, emoji) and returns the single
best-matching label. It exists to give the AI provider a consistent, explicit signal
to adapt its tone with, instead of asking the model to silently guess. It will
sometimes be wrong, the same way any keyword-based heuristic will be — that's an
acceptable tradeoff for "adjust tone helpfully," and not something we present to
users as reading their real emotional state.

Supported labels: happy, sad, angry, excited, confused, curious, frustrated,
grateful, nervous, neutral.
"""

import re

EMOTION_KEYWORDS = {
    "grateful": [
        r"\bthank(s| you)?\b", r"\bthanks a lot\b", r"\bappreciate\b", r"\bgrateful\b",
        r"\byou'?re the best\b", r"\bthat helped\b", r"\bso helpful\b",
    ],
    "excited": [
        r"\bexcited\b", r"\bcan'?t wait\b", r"\byes+!+\b", r"\bawesome\b", r"\bamazing\b",
        r"\bwoo+h?o+\b", r"\blet'?s go\b", r"\bfinally\b.*!", r"!!+",
    ],
    "happy": [
        r"\bhappy\b", r"\bglad\b", r"\bgreat news\b", r"\bthis is great\b", r"\blove this\b",
        r"\bso good\b", r"\byay\b", r":\)", r"😊|😀|🙂|😄|❤️",
    ],
    "sad": [
        r"\bsad\b", r"\bdepress\w*\b", r"\bheartbroken\b", r"\bmiss\w* (him|her|them|it)\b",
        r"\bfeeling down\b", r"\blonely\b", r"\bcry\w*\b", r":\(", r"😢|😭|💔",
    ],
    "angry": [
        r"\bangry\b", r"\bfurious\b", r"\bpissed\b", r"\bhate\b", r"\bthis is ridiculous\b",
        r"\bunacceptable\b", r"\bso annoyed\b", r"😠|😡",
    ],
    "frustrated": [
        r"\bfrustrat\w*\b", r"\bstuck\b", r"\bnot working\b", r"\bdoesn'?t work\b",
        r"\bstill (broken|failing|not working)\b", r"\bugh+\b", r"\bwhy (is|does) this\b",
        r"\bi give up\b", r"\btried everything\b",
    ],
    "nervous": [
        r"\bnervous\b", r"\banxious\b", r"\bworried\b", r"\bscared\b", r"\bafraid\b",
        r"\bwhat if\b.*\bfail\w*\b", r"\bfreaking out\b", r"\bpanic\w*\b",
    ],
    "confused": [
        r"\bconfused\b", r"\bi don'?t understand\b", r"\bdoesn'?t make sense\b",
        r"\bwhat do you mean\b", r"\bi'?m lost\b", r"\bcan you clarify\b", r"\bhuh\?",
    ],
    "curious": [
        r"\bcurious\b", r"\bi wonder\b", r"\bhow does\b", r"\bwhy does\b", r"\bwhat if\b(?!.*fail)",
        r"\btell me more\b", r"\bhow come\b",
    ],
}

# Order matters: checked top to bottom, first sufficiently-scored match wins.
PRIORITY_ORDER = [
    "angry", "frustrated", "sad", "nervous", "grateful",
    "excited", "happy", "confused", "curious",
]


def detect_emotion(text):
    """
    Returns one of: happy, sad, angry, excited, confused, curious,
    frustrated, grateful, nervous, neutral.
    """
    if not text or not text.strip():
        return "neutral"

    lowered = text.lower()
    scores = {}

    for emotion, patterns in EMOTION_KEYWORDS.items():
        count = 0
        for pattern in patterns:
            if re.search(pattern, lowered):
                count += 1
        if count > 0:
            scores[emotion] = count

    if not scores:
        return "neutral"

    for emotion in PRIORITY_ORDER:
        if emotion in scores:
            return emotion

    # Fallback: highest raw score
    return max(scores, key=scores.get)


EMOTION_GUIDANCE = {
    "happy": (
        "The user seems happy. Match their positive energy — be warm and upbeat. "
        "A light, appropriate emoji is fine, but don't overdo it."
    ),
    "excited": (
        "The user seems excited, especially about an achievement or good news. Celebrate "
        "with them enthusiastically and genuinely — this is a moment to be visibly glad "
        "for them, not just efficient."
    ),
    "sad": (
        "The user seems sad or down. Lead with warmth and acknowledgment before moving to "
        "problem-solving. Keep it gentle, avoid forced cheerfulness or minimizing how they feel."
    ),
    "angry": (
        "The user seems angry or upset. Stay calm, non-defensive, and take their frustration "
        "seriously. Avoid humor here. Acknowledge the issue plainly and focus on being useful."
    ),
    "frustrated": (
        "The user seems frustrated, likely stuck on something not working. Show you understand "
        "the frustration briefly, then focus on being concretely helpful rather than dwelling on it."
    ),
    "nervous": (
        "The user seems nervous, anxious, or worried. Be steady and reassuring without making "
        "false promises. Calm, grounded tone; avoid being overly casual or joking."
    ),
    "grateful": (
        "The user is expressing thanks or appreciation. Accept it warmly and briefly — no need "
        "to be falsely modest or to over-explain; a genuine, simple acknowledgment fits best."
    ),
    "confused": (
        "The user seems confused or unsure. Slow down, clarify, and check understanding. Avoid "
        "jargon; be patient rather than terse."
    ),
    "curious": (
        "The user seems genuinely curious or intrigued. Feel free to be a bit more engaging and "
        "enthusiastic in how you explain things — curiosity is a good moment for light energy."
    ),
    "neutral": (
        "No strong emotional signal detected. Respond in your normal warm, natural, helpful tone."
    ),
}


def get_emotion_guidance(emotion):
    return EMOTION_GUIDANCE.get(emotion, EMOTION_GUIDANCE["neutral"])
