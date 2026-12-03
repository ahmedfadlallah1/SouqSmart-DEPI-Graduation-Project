from openai import OpenAI

from app import config
from app.observability import llm_generation


class LLMNotConfiguredError(Exception):
    """Raised when GROQ_API_KEY is missing."""


def ask_llm(messages, json_mode=False):
    """Send a list of chat messages to Groq and return the reply text.

    json_mode=True forces the model to answer with valid JSON.
    We do not set a temperature, because some newer models only accept the default."""
    if not config.GROQ_API_KEY:
        raise LLMNotConfiguredError("GROQ_API_KEY is not set")

    client = OpenAI(
        api_key=config.GROQ_API_KEY,
        base_url="https://api.groq.com/openai/v1",
        timeout=30,
    )

    extra_options = {}
    if json_mode:
        extra_options["response_format"] = {"type": "json_object"}

    with llm_generation("groq-chat", config.GROQ_MODEL, messages) as generation:
        response = client.chat.completions.create(
            model=config.GROQ_MODEL, messages=messages, **extra_options
        )
        content = response.choices[0].message.content
        if generation:
            usage = getattr(response, "usage", None)
            details = {}
            if usage is not None:
                if getattr(usage, "prompt_tokens", None) is not None:
                    details["input_tokens"] = usage.prompt_tokens
                if getattr(usage, "completion_tokens", None) is not None:
                    details["output_tokens"] = usage.completion_tokens
            generation.update(output=content, usage_details=details)
        return content
