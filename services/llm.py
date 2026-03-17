import httpx
import json
import os
import asyncio
from typing import Dict, Any, Optional, AsyncGenerator

class LLMService:
    def __init__(self, base_url: str = None, model: str = None):
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3")
        self.api_url = f"{self.base_url}/api/generate"

    async def generate(self, prompt: str, system_prompt: str = None, options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generates a response from the LLM.
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "system": system_prompt,
            "options": options or {}
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(self.api_url, json=payload)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            print(f"❌ LLM Error: {e}")
            return {"response": f"Error: Unable to reach LLM at {self.api_url}. Make sure Ollama is running.", "error": str(e)}

    async def generate_stream(self, prompt: str, system_prompt: str = None, options: Dict[str, Any] = None) -> AsyncGenerator[str, None]:
        """
        Generates a streaming response from the LLM.
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "system": system_prompt,
            "options": options or {}
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream("POST", self.api_url, json=payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line:
                            chunk = json.loads(line)
                            if "response" in chunk:
                                yield chunk["response"]
                            if chunk.get("done"):
                                break
        except Exception as e:
            print(f"❌ LLM Stream Error: {e}")
            yield f"Error: {str(e)}"
