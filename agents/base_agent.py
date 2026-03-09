"""
Base Agent Class for Multi-Agent Framework
Uses Google Gemini for LLM capabilities with proper error handling
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import google.genai as genai
import os
import time
from dotenv import load_dotenv

load_dotenv()

class BaseAgent(ABC):
    """Base class for all agents in the framework"""
    
    def __init__(self, name: str, role: str, gemini_client=None):
        self.name = name
        self.role = role
        self.last_error = None
        self.retry_count = 3
        self.retry_delay = 2  # seconds
        
        # Use provided client or create Gemini client
        if gemini_client is None:
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise ValueError("GEMINI_API_KEY not found in environment variables")
            client = genai.Client(api_key=api_key)
            
            # Create a wrapper to maintain API compatibility
            class GeminiWrapper:
                def __init__(self, client, model_name):
                    self.client = client
                    self.model_name = model_name
                    self._last_response = None
                
                def generate_content(self, contents, **kwargs):
                    # Remove model from kwargs if present to avoid duplicate
                    kwargs.pop('model', None)
                    response = self.client.models.generate_content(
                        model=self.model_name,
                        contents=contents,
                        **kwargs
                    )
                    self._last_response = response
                    return response
                
                @property
                def last_response(self):
                    return self._last_response
            
            self.gemini_model = GeminiWrapper(client, 'gemini-2.0-flash')
        else:
            self.gemini_model = gemini_client
        
        self.tools = []
        self.conversation_history = []
    
    @abstractmethod
    async def execute(self, task: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Execute the agent's primary task
        Args:
            task: The task description
            context: Additional context from other agents
        Returns:
            Dictionary with results and metadata
        """
        pass
    
    def add_tool(self, tool):
        """Add a tool to the agent's toolkit"""
        self.tools.append(tool)
    
    async def _call_gemini(self, prompt: str, system_prompt: str = None, 
                          temperature: float = 0.7, max_retries: int = 3) -> str:
        """
        Helper method to call Gemini API with retry logic
        """
        for attempt in range(max_retries):
            try:
                # Combine system prompt and user prompt
                full_prompt = ""
                if system_prompt:
                    full_prompt = f"{system_prompt}\n\n{prompt}"
                else:
                    full_prompt = prompt
                
                # Generate content using Gemini (new API) - no extra config params
                response = self.gemini_model.generate_content(
                    contents=full_prompt,
                )
                
                # Extract text from response
                if hasattr(response, 'text'):
                    return response.text
                elif hasattr(response, 'candidates') and response.candidates:
                    return response.candidates[0].content.parts[0].text
                else:
                    return str(response)
                    
            except Exception as e:
                error_msg = str(e)
                self.last_error = error_msg
                
                # Check for rate limiting
                if '429' in error_msg or 'RESOURCE_EXHAUSTED' in error_msg:
                    wait_time = (attempt + 1) * self.retry_delay
                    self.log(f"Rate limited. Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                    continue
                
                # Check for quota issues
                if 'quota' in error_msg.lower():
                    self.log(f"Quota issue: {error_msg}")
                    raise Exception(f"API quota exceeded: {error_msg}")
                
                # For other errors, retry with backoff
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * self.retry_delay
                    self.log(f"Error: {error_msg}. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    raise Exception(f"Gemini API error after {max_retries} attempts: {error_msg}")
        
        return ""
    
    def log(self, message: str):
        """Log agent activity"""
        print(f"[{self.name}] {message}")
    
    def clear_history(self):
        """Clear conversation history"""
        self.conversation_history = []


class GeminiClientWrapper:
    """
    Wrapper class for Gemini client to provide a consistent interface
    across different parts of the application
    """
    def __init__(self, client, model_name: str = 'gemini-2.0-flash'):
        self.client = client
        self.model_name = model_name
    
    def generate_content(self, contents, **kwargs):
        """Generate content using the Gemini API"""
        # Ensure model is set correctly
        kwargs['model'] = self.model_name
        return self.client.models.generate_content(**kwargs)
    
    @staticmethod
    def create_from_env():
        """Create client from environment variables"""
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found")
        
        client = genai.Client(api_key=api_key)
        return GeminiClientWrapper(client, 'gemini-2.0-flash')
