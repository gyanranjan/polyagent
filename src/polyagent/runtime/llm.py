from __future__ import annotations

import json
import os
from urllib.request import Request, urlopen

_DEFAULTS: dict[str, str] = {
    "anthropic": "claude-sonnet-4-6",
    "openai": "gpt-4o",
    "ollama": "llama3",
}


def call_llm(
    prompt: str,
    *,
    system: str = "",
    provider: str = "anthropic",
    model: str | None = None,
    max_tokens: int = 1024,
) -> str:
    """Call an LLM and return the text response.

    Args:
        prompt: The user prompt.
        system: Optional system message.
        provider: One of "anthropic", "openai", or "ollama".
        model: Model name; defaults to the provider's default if None.
        max_tokens: Maximum tokens in the response.

    Returns:
        The model's text response.

    Raises:
        ValueError: Unknown provider.
        ImportError: Required SDK not installed.
    """
    resolved_model: str = model or _DEFAULTS.get(provider, "")

    if provider == "anthropic":
        return _call_anthropic(prompt, system=system, model=resolved_model, max_tokens=max_tokens)
    if provider == "openai":
        return _call_openai(prompt, system=system, model=resolved_model, max_tokens=max_tokens)
    if provider == "ollama":
        return _call_ollama(prompt, system=system, model=resolved_model, max_tokens=max_tokens)

    raise ValueError(f"Unknown provider {provider!r}. Must be one of: anthropic, openai, ollama.")


def _call_anthropic(prompt: str, *, system: str, model: str, max_tokens: int) -> str:
    try:
        import anthropic  # type: ignore[import]
    except ImportError:
        raise ImportError(
            "The 'anthropic' package is required for provider='anthropic'. "
            "Install it with: pip install 'polyagent[anthropic]'"
        ) from None

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    client = anthropic.Anthropic(api_key=api_key)

    kwargs: dict = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system:
        kwargs["system"] = system

    message = client.messages.create(**kwargs)
    return str(message.content[0].text)


def _call_openai(prompt: str, *, system: str, model: str, max_tokens: int) -> str:
    try:
        import openai  # type: ignore[import]
    except ImportError:
        raise ImportError(
            "The 'openai' package is required for provider='openai'. Install it with: pip install 'polyagent[openai]'"
        ) from None

    api_key = os.environ.get("OPENAI_API_KEY")
    client = openai.OpenAI(api_key=api_key)

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    response = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=messages,
    )
    return str(response.choices[0].message.content)


def _call_ollama(prompt: str, *, system: str, model: str, max_tokens: int) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload = json.dumps({"model": model, "messages": messages, "stream": False}).encode()

    req = Request(
        "http://localhost:11434/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=60) as resp:  # nosec B310
        body = json.loads(resp.read())

    return str(body["message"]["content"])
