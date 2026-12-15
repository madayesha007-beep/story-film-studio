"""Claude API calls for the writing steps (ideas, outline, script, timeline, changes)."""

from __future__ import annotations

import json
import re

import anthropic

FALLBACK_BETA = "server-side-fallback-2026-07-01"
# $ per 1M tokens: input, output (Anthropic list prices; used only for the cost estimate shown in the app)
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}


class LLMError(Exception):
    pass


class Claude:
    def __init__(self, settings: dict):
        key = (settings.get("api_key") or "").strip()
        # no key in the app -> the SDK's own resolution (ANTHROPIC_API_KEY or an `ant auth login` profile)
        self.client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        self.model = settings.get("model", "claude-opus-5-5")
        self.effort = settings.get("effort", "high")
        self.usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}

    def cost(self) -> float:
        pin, pout = PRICES.get(self.model, (4.0, 20.0))
        u = self.usage
        return (u["input"] * pin + u["cache_write"] * pin * 1.25 + u["cache_read"] * pin * 0.1 + u["output"] * pout) / 1e6

    def ask(self, system: str, user: str, history=None, effort=None, on_text=None, max_tokens=64000) -> str:
        """One streamed request. Returns the reply text. on_text(chunk) receives text as it arrives."""
        messages = list(history or []) + [{"role": "user", "content": user}]
        try:
            with self.client.beta.messages.stream(
                model=self.model,
                max_tokens=max_tokens,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                output_config={"effort": effort or self.effort},
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=messages,
            ) as stream:
                if on_text:
                    for chunk in stream.text_stream:
                        on_text(chunk)
                msg = stream.get_final_message()
        except anthropic.AuthenticationError:
            raise LLMError("The Claude API key was rejected. Open Settings and paste a valid key from console.anthropic.com.")
        except anthropic.PermissionDeniedError:
            raise LLMError(
                "This API key can't use the selected model. Check your Anthropic account, or pick another model in Settings."
            )
        except anthropic.NotFoundError:
            raise LLMError(f"Model '{self.model}' was not found for this key. Pick another model in Settings.")
        except anthropic.RateLimitError:
            raise LLMError("Claude is rate-limiting this key right now. Wait a minute and try again.")
        except anthropic.APIStatusError as e:
            if e.status_code == 400 and "credit" in str(e.message).lower():
                raise LLMError("Your Anthropic account has no credit left. Add credit at console.anthropic.com > Billing.")
            raise LLMError(f"Claude API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError:
            raise LLMError("Can't reach the Claude API. Check your internet connection.")
        except TypeError as e:  # the client raises TypeError when no credentials resolve
            if "authentication" in str(e).lower():
                raise LLMError("No Claude API key is set. Open Settings and paste your key.") from e
            raise
        except anthropic.AnthropicError as e:
            msg_ = str(e)
            if "auth" in msg_.lower() or "api_key" in msg_.lower():
                raise LLMError("No Claude API key is set. Open Settings and paste your key.") from e
            raise LLMError(f"Claude API error: {msg_}") from e
        u = msg.usage
        self.usage["input"] += u.input_tokens or 0
        self.usage["output"] += u.output_tokens or 0
        self.usage["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0
        self.usage["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
        if msg.stop_reason == "refusal":
            raise LLMError("Claude declined this request. Try rewording the story idea.")
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        if msg.stop_reason == "max_tokens":
            raise LLMError("The reply was too long and got cut off. Try a shorter film or fewer scenes.")
        if not text:
            raise LLMError("Claude returned an empty reply. Try again.")
        return text


def extract_json(text: str):
    """Parse the JSON object from a reply (```json fences or the outermost braces)."""
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{") : text.rfind("}") + 1]
    if not raw:
        raise LLMError("Claude's reply had no JSON in it.")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise LLMError(f"Claude's JSON could not be read (line {e.lineno}): {e.msg}")
