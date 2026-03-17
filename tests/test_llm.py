import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from services.llm import LLMService
from logic.llm_analytics import LLMAnalyticsEngine

@pytest.mark.asyncio
async def test_llm_service_generate():
    service = LLMService(base_url="http://mock", model="test-model")
    
    mock_response = {"response": '{"mood": "happy"}', "done": True}
    
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        # Create a mock response object that behaves like an httpx.Response
        mock_response_obj = MagicMock() # Use MagicMock for the response object itself
        mock_response_obj.status_code = 200
        # .json() is an async method in some clients, but httpx.Response.json() is actually synchronous!
        # Wait, in the LLMService I use response.json(), not await response.json().
        # Let's check services/llm.py.
        mock_response_obj.json.return_value = mock_response
        mock_response_obj.raise_for_status = MagicMock()
        
        # mock_post is the AsyncMock for the POST call
        mock_post.return_value = mock_response_obj
        
        result = await service.generate("test prompt")
        assert result["response"] == '{"mood": "happy"}'
        mock_post.assert_called_once()

def test_llm_analytics_prompts():
    engine = LLMAnalyticsEngine()
    track = {"name": "Test Song", "artist": "Test Artist"}
    prompt = engine.create_track_tagging_prompt(track)
    assert "Test Song" in prompt
    assert "Test Artist" in prompt

def test_parse_llm_json():
    engine = LLMAnalyticsEngine()
    raw = ' ```json\n{"key": "value"}\n``` '
    parsed = engine.parse_llm_json(raw)
    assert parsed["key"] == "value"
    
    raw_no_fence = '{"key": "value"}'
    parsed_no_fence = engine.parse_llm_json(raw_no_fence)
    assert parsed_no_fence["key"] == "value"
