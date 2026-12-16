"""AI writers for the writing steps (ideas, outline, script, film plan, changes).

Three interchangeable writers, all with the same .ask() call:
  * GeminiWriter  - free Google AI Studio key, fully automatic (free daily limits)
  * ManualWriter  - free copy-paste: the app shows the prompt, you paste it into any free AI chat
                    (claude.ai, gemini.google.com, chatgpt.com) and paste the answer back
  * Claude        - paid Anthropic API key, best quality
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

FALLBACK_BETA = "server-side-fallback-2026-07-01"
# $ per 1M tokens: input, output (Anthropic list prices; used only for the cost estimate shown in the app)
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}

WRITERS = {
    "gemini": ["Free \u00b7 Gemini key", "Automatic writing with a free Google key (daily limits)."],
    "manual": ["Free \u00b7 Copy & paste", "No key at all: paste prompts into claude.ai, Gemini or ChatGPT."],
    "claude": ["Paid \u00b7 Claude API", "Best quality, pay per use on your Anthropic account."],
}


class LLMError(Exception):
    pass


def make_writer(settings: dict, job=None):
    kind = settings.get("writer", "manual")
    if kind == "claude":
        return Claude(settings)
    if kind == "gemini":
        w = GeminiWriter(settings)
        w.log = getattr(job, "log", None)
        return w
    return ManualWriter(job)


class _Base:
    name = "writer"
    free = True
    chunked = True  # plan the film chapter by chapter (short answers)

    log = None  # optional callable(str) for progress notes (retries, fallbacks)

    def __init__(self):
        self.usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}

    def cost(self) -> float:
        return 0.0


# --------------------------------------------------------------------------- Claude (paid)
class Claude(_Base):
    name = "Claude"
    free = False
    chunked = False

    def __init__(self, settings: dict):
        super().__init__()
        import anthropic

        self._anthropic = anthropic
        key = (settings.get("api_key") or "").strip()
        # no key in the app -> the SDK's own resolution (ANTHROPIC_API_KEY or an `ant auth login` profile)
        self.client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        self.model = settings.get("model", "claude-opus-5-5")
        self.effort = settings.get("effort", "high")

    def cost(self) -> float:
        pin, pout = PRICES.get(self.model, (4.0, 20.0))
        u = self.usage
        return (u["input"] * pin + u["cache_write"] * pin * 1.25 + u["cache_read"] * pin * 0.1 + u["output"] * pout) / 1e6

    def ask(self, system: str, user: str, history=None, effort=None, on_text=None, max_tokens=64000) -> str:
        """One streamed request. Returns the reply text. on_text(chunk) receives text as it arrives."""
        anthropic = self._anthropic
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


# --------------------------------------------------------------------------- Gemini (free key)
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_DEFAULT = "gemini-flash-latest"


GEMINI_BUSY = (500, 502, 503, 504)
GEMINI_BACKOFF = (4, 10, 25)  # seconds between attempts while Google is busy
GEMINI_FALLBACK_MODELS = ("gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-2.0-flash")


class GeminiBusy(LLMError):
    """Google answered 5xx/429 on every attempt (temporary)."""


def _gemini_error(e: urllib.error.HTTPError) -> LLMError:
    try:
        detail = json.loads(e.read().decode()).get("error", {}).get("message", "")
    except Exception:
        detail = ""
    if e.code in (400, 401, 403) and ("API key" in detail or "API_KEY" in detail or e.code in (401, 403)):
        return LLMError("The Gemini key was rejected. Open Settings and paste the key from aistudio.google.com/apikey.")
    if e.code == 429:
        return GeminiBusy(
            "Gemini's free limit is used up for now. Wait a little (limits reset daily), "
            "or switch Settings > AI writer to copy & paste."
        )
    if e.code == 404:
        return LLMError("That Gemini model isn't available for this key. Settings > Gemini model > Refresh list.")
    if e.code in GEMINI_BUSY:
        return GeminiBusy(
            f"Google's Gemini servers are busy (error {e.code}) and stayed busy after several tries. "
            "Your work is saved: wait a few minutes and click the same button again, pick another model in "
            "Settings > Gemini model, or switch to copy & paste."
        )
    return LLMError(f"Gemini error {e.code}: {detail or e.reason}")


def _gemini_request(url, key, body=None, timeout=300, log=None):
    """POST/GET with automatic retries while Google is busy (5xx) or rate-limited (429)."""
    data = json.dumps(body).encode() if body is not None else None
    last = None
    for attempt in range(len(GEMINI_BACKOFF) + 1):
        req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
        req.add_header("x-goog-api-key", key)
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            err = _gemini_error(e)
            if not isinstance(err, GeminiBusy) or attempt == len(GEMINI_BACKOFF):
                raise err
            last = err
            wait = GEMINI_BACKOFF[attempt] * (3 if e.code == 429 else 1)
            if log:
                log(f"Gemini is busy (error {e.code}); trying again in {wait} s ...")
            time.sleep(wait)
        except urllib.error.URLError as e:
            raise LLMError(f"Can't reach Google Gemini. Check your internet connection ({e.reason}).")
    raise last or LLMError("Gemini did not answer")


def gemini_models(key: str) -> list:
    """Models this key can use for text generation (newest flash first)."""
    if not key:
        raise LLMError("Paste your Gemini key first.")
    with _gemini_request(f"{GEMINI_BASE}/models?pageSize=200", key, timeout=30) as r:
        data = json.loads(r.read().decode())
    names = []
    for m in data.get("models", []):
        n = m.get("name", "").split("/")[-1]
        if "generateContent" in m.get("supportedGenerationMethods", []) and n.startswith("gemini") and "embedding" not in n:
            if any(x in n for x in ("tts", "image", "live", "audio", "vision")):
                continue
            names.append(n)
    rank = lambda n: (0 if "flash" in n and "lite" not in n else 1 if "pro" in n else 2, n)  # noqa: E731
    return sorted(set(names), key=rank)


class GeminiWriter(_Base):
    name = "Gemini"

    def __init__(self, settings: dict):
        super().__init__()
        self.key = (settings.get("gemini_key") or "").strip()
        self.model = settings.get("gemini_model") or GEMINI_DEFAULT
        if not self.key:
            raise LLMError("No Gemini key is set. Open Settings, choose 'Free - Google Gemini key' and paste your free key.")

    def ask(self, system, user, history=None, effort=None, on_text=None, max_tokens=64000) -> str:
        """Ask the chosen model; if Google stays busy, fall back to lighter models (own free quota)."""
        models = [self.model] + [m for m in GEMINI_FALLBACK_MODELS if m != self.model]
        busy = None
        for model in models:
            try:
                text = self._ask_model(model, system, user, history, on_text, max_tokens)
                if model != self.model and self.log:
                    self.log(f"(answered by {model} because {self.model} was busy)")
                return text
            except GeminiBusy as e:
                busy = e
                if self.log:
                    self.log(f"{model} is still busy, switching to the next Gemini model ...")
            except LLMError as e:
                if model == self.model or "isn't available" not in str(e):
                    raise
        raise busy

    def _ask_model(self, model, system, user, history, on_text, max_tokens) -> str:
        contents = []
        for m in history or []:
            contents.append({"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]})
        contents.append({"role": "user", "parts": [{"text": user}]})
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": min(max_tokens, 65536), "temperature": 0.9},
        }
        url = f"{GEMINI_BASE}/models/{urllib.parse.quote(model)}:streamGenerateContent?alt=sse"
        parts, finish, blocked = [], None, None
        with _gemini_request(url, self.key, body, log=self.log) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    ev = json.loads(line[5:].strip())
                except ValueError:
                    continue
                blocked = (ev.get("promptFeedback") or {}).get("blockReason") or blocked
                for c in ev.get("candidates", [])[:1]:
                    for p in (c.get("content") or {}).get("parts", []):
                        if p.get("text") and not p.get("thought"):
                            parts.append(p["text"])
                            if on_text:
                                on_text(p["text"])
                    finish = c.get("finishReason") or finish
                um = ev.get("usageMetadata") or {}
                if um:
                    self.usage["input"] = um.get("promptTokenCount", 0)
                    self.usage["output"] = um.get("candidatesTokenCount", 0)
        text = "".join(parts).strip()
        if blocked or finish in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST"):
            raise LLMError("Gemini blocked this request. Try rewording the story, or use copy & paste mode.")
        if finish == "MAX_TOKENS":
            raise LLMError("Gemini's answer was too long and got cut off. Try again; if it repeats, use a shorter film.")
        if not text:
            raise LLMError("Gemini returned an empty answer. Try again.")
        return text


# --------------------------------------------------------------------------- copy & paste (free, any chat)
CHAT_SITES = {"Claude": "https://claude.ai/new", "Gemini": "https://gemini.google.com/app", "ChatGPT": "https://chatgpt.com/"}


class ManualWriter(_Base):
    """Shows each prompt in the app and waits until you paste the AI chat's answer back."""

    name = "copy & paste"

    def __init__(self, job):
        super().__init__()
        if job is None:
            raise LLMError("Copy & paste mode needs the app window.")
        self.job = job

    def ask(self, system, user, history=None, effort=None, on_text=None, max_tokens=64000) -> str:
        if history:  # a follow-up in the same chat: only the new message is needed
            prompt = user + "\n\n(Answer in the same chat as before.)"
        else:
            prompt = (
                "Please follow these instructions exactly.\n\n=== INSTRUCTIONS ===\n" + system + "\n\n=== YOUR TASK ===\n" + user
            )
        ev = threading.Event()
        box = {}

        def submit(text):
            box["text"] = text
            ev.set()

        self.job.wait_for_paste(prompt, submit, fresh_chat=not history)
        while not ev.wait(0.5):
            if self.job.cancel.is_set():
                self.job.end_paste()
                raise LLMError("cancelled")
        self.job.end_paste()
        text = (box.get("text") or "").strip()
        if not text:
            raise LLMError("The pasted answer was empty.")
        if on_text:
            on_text(text[:4000])
        return text


def extract_json(text: str):
    """Parse the JSON object from a reply (```json fences or the outermost braces)."""
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    raw = m.group(1) if m else text[text.find("{") : text.rfind("}") + 1]
    if not raw:
        raise LLMError("The answer had no JSON in it. Make sure you copied the whole answer.")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise LLMError(f"The JSON in the answer could not be read (line {e.lineno}): {e.msg}. Copy the whole answer again.")
