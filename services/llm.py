import httpx
import json
import os
import asyncio
from typing import Dict, Any, Optional, AsyncGenerator


class LLMService:
    """
    LLM Service with Ollama backend support.

    Environment variables:
        - LLM_BACKEND: 'ollama' (default) or 'openai'
        - OLLAMA_BASE_URL: http://localhost:11434 (default)
        - OLLAMA_MODEL: llama3 (default)
        - OPENAI_API_KEY: Required for OpenAI backend
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        use_json_mode: bool = True,
        temperature: float = 0.7,
    ):
        backend = os.getenv("LLM_BACKEND", "ollama").lower()

        if backend == "ollama":
            self.backend = "ollama"
            self.base_url = base_url or os.getenv(
                "OLLAMA_BASE_URL", "http://localhost:11434"
            )
            self.model = model or os.getenv("OLLAMA_MODEL", "llama3")
            self.api_url = f"{self.base_url}/api/generate"
            self.ollama_mode = True

        elif backend == "openai":
            self.backend = "openai"
            self.base_url = base_url or os.getenv(
                "OPENAI_BASE_URL", "https://api.openai.com/v1"
            )
            self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
            self.api_key = os.getenv("OPENAI_API_KEY")
            if not self.api_key:
                raise ValueError(
                    "OPENAI_API_KEY environment variable is required for OpenAI backend."
                )
            self.api_url = f"{self.base_url}/chat/completions"
            self.ollama_mode = False
        else:
            raise ValueError(
                f"Unsupported LLM_BACKEND: {backend}. Use 'ollama' or 'openai'."
            )

        self.use_json_mode = use_json_mode
        self.temperature = temperature
        self.options = {"temperature": temperature}

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Generates a response from the LLM.

        Args:
            prompt: The user message/prompt to send to the LLM.
            system_prompt: Optional system instruction (for Ollama).
            options: Additional options to override defaults.

        Returns:
            Dictionary containing the LLM response.
        """
        if options is None:
            options = {"temperature": self.temperature}

        try:
            if self.ollama_mode:
                return await self._generate_ollama(prompt, system_prompt, options)
            else:
                return await self._generate_openai(prompt, system_prompt, options)
        except Exception as e:
            print(f"❌ LLM Error: {e}")
            import logging

            logging.exception("LLM service error")
            raise Exception(f"LLM service unavailable: {type(e).__name__}: {str(e)}")

    async def _generate_ollama(
        self,
        prompt: str,
        system_prompt: Optional[str],
        options: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Send request to Ollama API."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "system": system_prompt,
            "options": options,
        }

        if self.use_json_mode:
            # Add explicit instruction for JSON output
            system_instruction = system_prompt or ""
            if not any(
                kw in system_instruction.lower() for kw in ["json", "return json"]
            ):
                system_instruction += "\n\nIMPORTANT: Respond ONLY with valid JSON, no markdown fencing, no explanations."
            payload["system"] = system_instruction

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(self.api_url, json=payload)
                response.raise_for_status()
                result = response.json()
                return {
                    "response": result.get("response", ""),
                    "model": self.model,
                    "backend": "ollama",
                }
        except httpx.TimeoutException:
            raise TimeoutError("LLM request timed out (120s)")
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"LLM API error: {e.response.status_code} - {e.response.text}"
            )

    async def _generate_openai(
        self,
        prompt: str,
        system_prompt: Optional[str],
        options: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Send request to OpenAI API."""
        headers = {"Authorization": f"Bearer {self.api_key}"}

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": options.get("temperature", 0.7),
            "response_format": {"type": "json_object"} if self.use_json_mode else None,
        }

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    self.api_url, headers=headers, json=payload
                )
                response.raise_for_status()
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                return {
                    "response": content,
                    "model": self.model,
                    "backend": "openai",
                }
        except httpx.TimeoutException:
            raise TimeoutError("LLM request timed out (120s)")
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"OpenAI API error: {e.response.status_code} - {e.response.text}"
            )

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Generates a streaming response from the LLM.

        Currently only supports Ollama backend for streaming.
        For OpenAI, use non-streaming version.
        """
        if not self.ollama_mode:
            print(
                "⚠️ Streaming only supported for Ollama backend. Use generate() for OpenAI."
            )
            async for chunk in self.generate(prompt, system_prompt, options):
                yield chunk["response"] if isinstance(chunk, dict) else chunk
            return

        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "system": system_prompt or "",
            "options": options or {"temperature": self.temperature},
        }

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST", self.api_url, json=payload
                ) as response:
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
