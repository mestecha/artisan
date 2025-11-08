"""Simple test to validate workflow components work."""

import sys
from pathlib import Path

# Add server to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.agent import Agent, AgentConfig
from core.task import Task, TaskConfig, TaskOutput
from core.crew import Crew


def test_simple_crew():
    """Test crew with mock LLM - simplest possible."""
    
    print("=" * 70)
    print("SIMPLE CREW TEST - Mock LLM")
    print("=" * 70)
    
    # Simple mock LLM
    class SimpleMockLLM:
        def call(self, messages, **kwargs):
            return "Task completed successfully"
    
    # Create agent
    agent = Agent(
        id="test_agent",
        role="Test Agent",
        goal="Complete test tasks",
        backstory="Testing agent",
        llm=SimpleMockLLM()
    )
    
    print(f"\n1. Created agent: {agent.id}")
    
    # Create task
    task_config = TaskConfig(
        id="test_task",
        description="Do the test",
        expected_output="Success message",
        agent_id="test_agent"
    )
    
    task = Task(config=task_config, agent=agent)
    task.interpolate_inputs({}, {})
    
    print(f"2. Created task: {task.config.id}")
    
    # Create crew
    crew = Crew(tasks=[task], process="sequential", verbose=False)
    
    print(f"3. Created crew with {len(crew.tasks)} task")
    
    # Execute
    result = crew.kickoff({})
    
    print(f"\n4. Results:")
    print(f"   Success: {result.success}")
    print(f"   Output: {result.final_output}")
    
    assert result.success, "Should succeed"
    assert len(result.task_outputs) == 1, "Should have 1 task"
    
    print("\n" + "=" * 70)
    print("✅ SIMPLE TEST PASSED")
    print("=" * 70)


if __name__ == "__main__":
    test_simple_crew()

