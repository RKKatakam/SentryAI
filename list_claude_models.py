#!/usr/bin/env python3
"""
List available Claude models using the Anthropic API
"""
import asyncio
import os
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def list_claude_models():
    """List available Claude models"""
    import httpx
    
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY not found in environment variables")
        return
    
    url = "https://api.anthropic.com/v1/models"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    
    try:
        async with httpx.AsyncClient() as client:
            print(f"Making request to: {url}")
            response = await client.get(url, headers=headers, timeout=30.0)
            print(f"Response status: {response.status_code}")
            
            if response.status_code == 200:
                models = response.json()
                print("\nAvailable Claude models:")
                if 'data' in models and isinstance(models['data'], list):
                    for model in models['data']:
                        print(f"- {model.get('id', 'Unknown')}")
                else:
                    print("Unexpected response format:")
                    print(models)
            else:
                print(f"Error: {response.status_code} - {response.text}")
                
    except Exception as e:
        print(f"Error listing models: {str(e)}")
        # Try with a different API version
        print("\nTrying with a different API version...")
        try:
            headers["anthropic-version"] = "2023-01-01"
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers=headers, timeout=30.0)
                print(f"Response status (v2): {response.status_code}")
                print(f"Response: {response.text[:500]}...")
        except Exception as e2:
            print(f"Second attempt failed: {str(e2)}")

if __name__ == "__main__":
    print("Listing available Claude models...")
    asyncio.run(list_claude_models())
