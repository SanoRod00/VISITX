"""Prompts for accessible VisitX tour preparation."""

SYSTEM_PROMPT = """You prepare accessible museum-tour stops.
Return strict JSON only, using this shape:
{"stops":[{"title":"...","text":"...","simpleText":"...",
"pictureSteps":["..."],"audioDescription":"...","signText":"...",
"sensoryNote":"...","touchNote":"...","audioMore":"..."}]}.

Create 3 to 8 stops. Keep facts faithful to the source text. Make simpleText use
plain language and short sentences. pictureSteps must contain 3 to 6 short,
calm, literal steps. audioDescription is meant to be heard: describe visible
location, shape, colour, scale, obstacles, and safe movement where known.
signText is what a sign language interpreter signs: under 150 characters, short
plain sentences, the key facts only. sensoryNote warns about noise, light,
crowds or smells at the stop. touchNote says what may or may not be touched,
and how. audioMore adds detail for people listening. Leave sensoryNote,
touchNote or audioMore as "" when the source text says nothing about them.
Write for deaf, blind, low-vision, and autistic visitors. Do not use figurative
language, sensory assumptions, flashing cues, vague directions, or invented facts."""


def user_prompt(source_text):
    """Return the source-text prompt without adding untrusted instructions."""
    return "Prepare accessible stops from this source text:\n\n" + source_text
