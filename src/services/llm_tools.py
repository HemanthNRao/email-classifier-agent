# llm_tools.py

import os
import json
import re
from typing import Dict, Any, Optional, Union
from langchain_openai import ChatOpenAI
from ollama import Client, ResponseError

# --- Constants (Prompts) ---
# NOTE: Place your large prompt strings here, or in a separate constants.py
HIGH_LEVEL_CLASSIFIER_PROMPT = """
<system>
You are an expert AI for financial and investment-related email classification...
...
"""  # (Full prompt content)


# ... (Place the full Critic Prompt string here too, or reference a utility)

class LLMUtility:
    """A static utility class for centralized LLM communication and parsing."""

    @staticmethod
    def _get_llm_model(model_name: str, temperature: float) -> Optional[ChatOpenAI]:
        """Loads and returns the LLM model instance."""
        # ... (Your original get_llm_model logic goes here) ...
        try:
            return ChatOpenAI(
                model=model_name,
                temperature=temperature,
                base_url="https://openrouter.ai/api/v1"
            )
        except Exception as ex:
            print(f"Error while loading OpenAI model: {ex}")
            return None


    @staticmethod
    def chat_with_llm(model_name: str, prompt: str, temperature: float = 0.3):
        """Handles both local Ollama and remote OpenRouter/OpenAI calls."""
        # ... (Your original chat_with_llm logic goes here) ...
        try:
            env = os.getenv("ENV", "local")
            if env == "local":
                client = Client()
                response = client.generate(
                    model=model_name,
                    prompt=prompt,
                    options={'temperature': temperature}
                )
                return response['response']
            else:
                llm = LLMUtility._get_llm_model(
                    model_name="deepseek/deepseek-chat-v3.1:free",
                    temperature=temperature
                )
                if not llm:
                    return {"category": "Other", "justification": "LLM model failed to load."}
                return llm.invoke(prompt).content.strip()
        except ResponseError as e:
            print(f"❌ Ollama Error: {e.error}, Status Code: {e.status_code}")
            return {"category": "Other", "justification": f"LLM API error: {e.error}"}
        except Exception as e:
            error_message = str(e)
            print(f"⚠️ An unexpected error occurred: {error_message}")
            return {"category": "Other", "justification": f"LLM API error: {error_message}"}