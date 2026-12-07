from typing import Literal, get_args

ProviderName = Literal["google", "groq", "opencode"]
SUPPORTED_PROVIDERS: tuple[str, ...] = get_args(ProviderName)

PROVIDER_MODELS = {
    "google": {
        "fast": "gemini-3.5-flash-lite",
        "eval": "gemini-3.5-flash-lite",
        "decision": "gemini-decision-1",
        "api_key_env": "GOOGLE_API_KEY"
    },
    "groq": {
        "fast": "openai/gpt-oss-20b",
        "reasoning": "openai/gpt-oss-120b",
        "eval": "openai/gpt-oss-20b",
        "api_key_env": "GROQ_API_KEY"
    },
    "opencode": {
        "fast": "deepseek-v4.1-flash",
        "reasoning": "claude-haiku-5-5",
        "eval": "claude-haiku-5-5",
        "base_url": "https://opencode.ai/zen/go/v1",
        "api_key_env": "OPENCODE_API_KEY"
    }
}