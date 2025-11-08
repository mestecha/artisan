"""Test with real API - MINIMAL to reduce costs."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.llm import LLM
from core.agent import Agent
from core.task import Task, TaskConfig


def test_minimal_real_call():
    """Single minimal API call to test connectivity."""
    
    print("=" * 70)
    print("REAL API TEST - MINIMAL (1 call)")
    print("=" * 70)
    
    # Create real LLM (try azure/gpt-5 from old code)
    llm = LLM(
        model="azure/gpt-5",
        temperature=0.1,
        max_tokens=50,  # Limit tokens to reduce cost
        api_key=os.getenv("AZURE_API_KEY"),
        api_base=os.getenv("AZURE_API_BASE"),
        api_version=os.getenv("AZURE_API_VERSION")
    )
    
    print(f"\n1. LLM configured: {llm.model}")
    print("   Max tokens: 50 (minimal for cost)")
    
    # Simple agent
    agent = Agent(
        id="test",
        role="Test Agent",
        goal="Return a simple response",
        backstory="Testing agent",
        llm=llm
    )
    
    # Simple task
    task = Task(
        config=TaskConfig(
            id="test",
            description="Say hello",
            expected_output="Just say 'Hello'",
            agent_id="test"
        ),
        agent=agent
    )
    
    task.interpolate_inputs({}, {})
    
    print("\n2. Executing SINGLE API call...")
    print("   (This will cost ~$0.001)")
    
    try:
        output = agent.execute_task(task)
        
        print(f"\n3. ✅ API call successful!")
        print(f"   Output: {output.raw_output[:100]}")
        print(f"   Success: {output.success}")
        
        print("\n" + "=" * 70)
        print("✅ REAL API TEST PASSED - Connection works!")
        print("=" * 70)
        return True
        
    except Exception as e:
        print(f"\n3. ❌ API call failed: {e}")
        print("\n" + "=" * 70)
        print("❌ REAL API TEST FAILED")
        print("=" * 70)
        return False


if __name__ == "__main__":
    success = test_minimal_real_call()
    sys.exit(0 if success else 1)

