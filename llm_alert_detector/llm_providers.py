"""
LLM Provider Interface and Implementations

This module provides a unified interface for different LLM providers
like OpenAI and Anthropic's Claude.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Union
import json
import logging
from dataclasses import dataclass
from enum import Enum
import os

import httpx
from pydantic import BaseModel, Field
from langchain_community.chat_models import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage, AIMessage

from .config import settings

logger = logging.getLogger(__name__)

class LLMProviderType(str, Enum):
    OPENAI = "openai"
    CLAUDE = "claude"

@dataclass
class LLMResponse:
    """Standardized response from any LLM provider"""
    content: str
    model: str
    provider: LLMProviderType
    metadata: Dict[str, Any] = None
    usage: Dict[str, int] = None

class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    def __init__(self, model_name: str, temperature: float = 0.7, **kwargs):
        self.model_name = model_name
        self.temperature = temperature
        self.kwargs = kwargs
    
    @abstractmethod
    async def generate(self, messages: List[Dict[str, str]], **kwargs) -> LLMResponse:
        """Generate a response from the LLM"""
        pass
    
    @abstractmethod
    async def stream(self, messages: List[Dict[str, str]], **kwargs) -> Any:
        """Stream responses from the LLM"""
        pass

class OpenAIClient(LLMProvider):
    """OpenAI LLM provider using LangChain"""
    
    def __init__(self, model_name: str = None, **kwargs):
        model_name = model_name or settings.llm_model or "gpt-4"
        super().__init__(model_name, **kwargs)
        self.client = ChatOpenAI(
            model_name=model_name,
            temperature=self.temperature,
            openai_api_key=settings.openai_api_key,
            **self.kwargs
        )
    
    async def generate(self, messages: List[Dict[str, str]], **kwargs) -> LLMResponse:
        """Generate a response using OpenAI"""
        try:
            # Convert messages to LangChain format
            lc_messages = []
            for msg in messages:
                role = msg["role"]
                content = msg["content"]
                if role == "user":
                    lc_messages.append(HumanMessage(content=content))
                elif role == "assistant":
                    lc_messages.append(AIMessage(content=content))
                elif role == "system":
                    lc_messages.append(SystemMessage(content=content))
            
            # Make the API call
            response = await self.client.agenerate([lc_messages])
            generation = response.generations[0][0]
            
            return LLMResponse(
                content=generation.text,
                model=self.model_name,
                provider=LLMProviderType.OPENAI,
                usage={
                    "prompt_tokens": response.llm_output["token_usage"].get("prompt_tokens"),
                    "completion_tokens": response.llm_output["token_usage"].get("completion_tokens"),
                    "total_tokens": response.llm_output["token_usage"].get("total_tokens"),
                },
                metadata={
                    "finish_reason": getattr(generation, "finish_reason", None),
                    "logprobs": getattr(generation, "logprobs", None),
                }
            )
        except Exception as e:
            logger.error(f"OpenAI API error: {str(e)}")
            raise
    
    async def stream(self, messages: List[Dict[str, str]], **kwargs) -> Any:
        raise NotImplementedError("Streaming not yet implemented for OpenAI provider")

class ClaudeClient(LLMProvider):
    """Anthropic Claude LLM provider"""
    
    BASE_URL = "https://api.anthropic.com/v1/messages"
    
    def __init__(self, model_name: str = None, **kwargs):
        # Default to a more common model name that's likely to be available
        model_name = model_name or settings.llm_model or "claude-3-opus-20240229"
        
        # Log the model being used for debugging
        logger.info(f"Initializing Claude client with model: {model_name}")
        super().__init__(model_name, **kwargs)
        self.api_key = settings.anthropic_api_key
        self.max_tokens = kwargs.get("max_tokens", 4000)
        
        if not self.api_key:
            raise ValueError("Anthropic API key not found in environment variables")
            
        # Set the model name after validation
        self.model_name = model_name
        
    async def list_available_models(self):
        """List available Claude models from the API"""
        url = "https://api.anthropic.com/v1/models"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers=headers, timeout=30.0)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Error listing available models: {str(e)}")
            # Return a default list of known Claude models as fallback
            return {
                "data": [
                    {"id": "claude-3-opus-20240229"},
                    {"id": "claude-3-sonnet-20240229"},
                    {"id": "claude-3-haiku-20240307"},
                    {"id": "claude-2.1"},
                    {"id": "claude-2.0"},
                    {"id": "claude-instant-1.2"}
                ]
            }
    
    async def _make_request(self, payload: Dict) -> Dict:
        """Make an API request to Claude"""
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                self.BASE_URL,
                headers=headers,
                json=payload,
                timeout=60.0
            )
            
            if response.status_code != 200:
                error_msg = f"Claude API error: {response.status_code} - {response.text}"
                logger.error(error_msg)
                raise Exception(error_msg)
                
            return response.json()
    
    async def generate(self, messages: List[Dict[str, str]], **kwargs) -> LLMResponse:
        """Generate a response using Claude"""
        try:
            # Convert messages to Claude format
            system_prompt = ""
            claude_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_prompt += msg["content"] + "\n"
                else:
                    role = "assistant" if msg["role"] == "assistant" else "user"
                    claude_messages.append({"role": role, "content": msg["content"]})
            
            # Prepare the payload
            payload = {
                "model": self.model_name,
                "messages": claude_messages,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
            }
            
            if system_prompt:
                payload["system"] = system_prompt.strip()
            
            # Add any additional parameters
            if "stop_sequences" in kwargs:
                payload["stop_sequences"] = kwargs["stop_sequences"]
            
            # Make the API call
            response = await self._make_request(payload)
            
            # Extract the response content
            content = ""
            if response.get("content"):
                for content_block in response["content"]:
                    if content_block["type"] == "text":
                        content += content_block["text"]
            
            return LLMResponse(
                content=content,
                model=response.get("model", self.model_name),
                provider=LLMProviderType.CLAUDE,
                usage={
                    "input_tokens": response.get("usage", {}).get("input_tokens"),
                    "output_tokens": response.get("usage", {}).get("output_tokens"),
                },
                metadata={
                    "id": response.get("id"),
                    "type": response.get("type"),
                    "role": response.get("role"),
                    "stop_reason": response.get("stop_reason"),
                }
            )
            
        except Exception as e:
            logger.error(f"Claude API error: {str(e)}")
            raise
    
    async def stream(self, messages: List[Dict[str, str]], **kwargs) -> Any:
        """Stream responses from Claude"""
        try:
            # Convert messages to Claude format
            system_prompt = ""
            claude_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_prompt += msg["content"] + "\n"
                else:
                    role = "assistant" if msg["role"] == "assistant" else "user"
                    claude_messages.append({"role": role, "content": msg["content"]})
            
            # Prepare the payload for streaming
            payload = {
                "model": self.model_name,
                "messages": claude_messages,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
                "stream": True
            }
            
            if system_prompt:
                payload["system"] = system_prompt.strip()
            
            # Add any additional parameters
            if "stop_sequences" in kwargs:
                payload["stop_sequences"] = kwargs["stop_sequences"]
            
            # Make the streaming request
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
                "accept": "text/event-stream",
                "cache-control": "no-cache",
                "connection": "keep-alive"
            }
            
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    self.BASE_URL,
                    headers=headers,
                    json=payload,
                    timeout=60.0
                ) as response:
                    if response.status_code != 200:
                        error_msg = await response.aread()
                        raise Exception(f"Claude API error: {response.status_code} - {error_msg}")
                    
                    async for line in response.aiter_lines():
                        if line.startswith("data:"):
                            try:
                                data = json.loads(line[5:].strip())
                                yield data
                            except json.JSONDecodeError:
                                continue
            
        except Exception as e:
            logger.error(f"Claude streaming error: {str(e)}")
            raise

def get_llm_provider(provider_type: Union[str, LLMProviderType] = None, **kwargs) -> LLMProvider:
    """Factory function to get an LLM provider"""
    if isinstance(provider_type, str):
        provider_type = LLMProviderType(provider_type.lower())
    
    provider_type = provider_type or LLMProviderType(settings.llm_provider or "openai")
    
    if provider_type == LLMProviderType.OPENAI:
        return OpenAIClient(**kwargs)
    elif provider_type == LLMProviderType.CLAUDE:
        return ClaudeClient(**kwargs)
    else:
        raise ValueError(f"Unsupported LLM provider: {provider_type}")
