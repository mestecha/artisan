"""Test LLM connection without making expensive calls."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core.llm import LLM


def test_llm_config():
    """Test LLM configuration."""
    
    print("=" * 70)
    print("LLM CONFIGURATION TEST")
    print("=" * 70)
    
    # Check environment variables
    print("\n1. Checking environment variables...")
    azure_key = os.getenv("AZURE_API_KEY")
    azure_base = os.getenv("AZURE_API_BASE")
    azure_version = os.getenv("AZURE_API_VERSION")
    openai_key = os.getenv("OPENAI_API_KEY")
    
    print(f"   AZURE_API_KEY: {'✅ Set' if azure_key else '❌ Not set'}")
    print(f"   AZURE_API_BASE: {'✅ Set' if azure_base else '❌ Not set'}")
    print(f"   AZURE_API_VERSION: {'✅ Set' if azure_version else '❌ Not set'}")
    print(f"   OPENAI_API_KEY: {'✅ Set' if openai_key else '❌ Not set'}")
    
    # Determine which provider to use
    if azure_key and azure_base:
        print("\n2. Using Azure OpenAI")
        print(f"   Base URL: {azure_base}")
        print(f"   API Version: {azure_version}")
        
        # For Azure, the model format should be the deployment name
        # Not "azure/gpt-4o" but just the deployment name
        print("\n   ⚠️  For Azure, use deployment name, not 'azure/gpt-4o'")
        print("   Example: LLM(model='gpt-4o', api_base=..., api_version=...)")
        
        # Create LLM with simplified config
        try:
            llm = LLM(
                model="gpt-4o",  # This should be your deployment name
                temperature=0.1,
                api_base=azure_base,
                api_version=azure_version,
                api_key=azure_key
            )
            print(f"\n3. ✅ LLM instance created successfully")
            print(f"   Model: {llm.model}")
            print(f"   Config: {llm.config}")
            
        except Exception as e:
            print(f"\n3. ❌ Failed to create LLM: {e}")
            return False
        
    elif openai_key:
        print("\n2. Using OpenAI")
        
        try:
            llm = LLM(
                model="gpt-4o-mini",  # Cheaper model for testing
                temperature=0.1,
                api_key=openai_key
            )
            print(f"\n3. ✅ LLM instance created successfully")
            print(f"   Model: {llm.model}")
            
        except Exception as e:
            print(f"\n3. ❌ Failed to create LLM: {e}")
            return False
    
    else:
        print("\n2. ❌ No API keys found!")
        print("   Set AZURE_API_KEY + AZURE_API_BASE or OPENAI_API_KEY")
        return False
    
    print("\n" + "=" * 70)
    print("✅ LLM configured correctly (not tested with actual call yet)")
    print("=" * 70)
    
    return True


if __name__ == "__main__":
    success = test_llm_config()
    sys.exit(0 if success else 1)

