import os
import json
import google.generativeai as genai
from typing import Dict, Any

class LLMService:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            # We will use a mock if no key is provided, or raise error.
            # For development, let's warn.
            print("WARNING: GEMINI_API_KEY not found.")
        else:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash')

    def generate_json(self, prompt: str) -> Dict[str, Any]:
        """
        Generates a JSON response from the LLM.
        Forces strict JSON formatting via prompt injection if not handled by API.
        """
        if not self.api_key:
            return {"error": "No API Key", "mock": True}

        try:
            # Gemini 1.5 supports response_mime_type="application/json"
            response = self.model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            return json.loads(response.text)
        except Exception as e:
            print(f"LLM Error: {e}")
            return {"error": str(e)}

    def generate_text(self, prompt: str) -> str:
        if not self.api_key:
            return "Mock response from LLM."

        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            return f"Error: {e}"
