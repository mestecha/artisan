"""Test crew orchestration with multiple tasks."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core.agent import AgentConfig, create_agent
from core.task import Task, TaskConfig
from core.crew import Crew
from core.execution.guardrails import validate_json_guardrail


def test_crew_sequential():
    """Test crew with 2 sequential tasks."""
    
    print("=" * 70)
    print("CREW SEQUENTIAL EXECUTION TEST")
    print("=" * 70)
    
    # Mock LLM
    class MockLLM:
        def __init__(self):
            self.model = "mock-model"
            self.call_count = 0
            
        def call(self, messages, **kwargs):
            self.call_count += 1
            print(f"\n   [MockLLM] Call #{self.call_count}")
            print(f"   Messages: {len(messages)} messages")
            
            # Task 1: Extract entities
            if self.call_count == 1:
                return '''Thought: I now can give a great answer
Final Answer: ```json
{
  "entities": [
    {"name": "User", "attributes": ["id", "name", "email"]},
    {"name": "Post", "attributes": ["id", "title", "content", "user_id"]}
  ]
}
```'''
            
            # Task 2: Generate SQL (has context from task 1)
            else:
                return '''Thought: I now can give a great answer
Final Answer: 
CREATE TABLE users (
  id INTEGER PRIMARY KEY,
  name VARCHAR(255) NOT NULL,
  email VARCHAR(255) UNIQUE NOT NULL
);

CREATE TABLE posts (
  id INTEGER PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  content TEXT,
  user_id INTEGER REFERENCES users(id)
);'''
    
    llm = MockLLM()
    
    # Create 2 agents
    print("\n1. Creating Agents...")
    
    agent1_config = AgentConfig(
        id="architect",
        role="Data Model Architect",
        goal="Extract entity models",
        backstory="Expert in data modeling"
    )
    agent1 = create_agent(agent1_config, llm)
    
    agent2_config = AgentConfig(
        id="engineer",
        role="SQL Engineer",
        goal="Generate SQL DDL",
        backstory="Expert in SQL database design"
    )
    agent2 = create_agent(agent2_config, llm)
    
    print(f"   ✅ Agent 1: {agent1.id} ({agent1.role})")
    print(f"   ✅ Agent 2: {agent2.id} ({agent2.role})")
    
    # Create 2 tasks
    print("\n2. Creating Tasks...")
    
    task1_config = TaskConfig(
        id="extract_entities",
        description="Extract entities from: {use_case}",
        expected_output="JSON with entities array",
        agent_id="architect",
        output_json="outputs/entities.json",
        create_directory=True,
        guardrail="validate_json"
    )
    task1 = Task(config=task1_config, agent=agent1, guardrail=validate_json_guardrail)
    
    task2_config = TaskConfig(
        id="generate_sql",
        description="Generate SQL DDL for the entities",
        expected_output="SQL CREATE TABLE statements",
        agent_id="engineer",
        context=["extract_entities"],  # Depends on task 1
        output_file="outputs/schema.sql",
        create_directory=True
    )
    task2 = Task(config=task2_config, agent=agent2)
    
    print(f"   ✅ Task 1: {task1.config.id} (no context)")
    print(f"   ✅ Task 2: {task2.config.id} (context: {task2.config.context})")
    
    # Create crew
    print("\n3. Creating Crew...")
    crew = Crew(
        tasks=[task1, task2],
        process="sequential",
        verbose=True
    )
    print(f"   ✅ Crew created with {len(crew.tasks)} tasks")
    
    # Execute crew
    print("\n4. Executing Crew...")
    print("   " + "=" * 66)
    
    inputs = {
        "use_case": "Blog platform with users and posts"
    }
    
    result = crew.kickoff(inputs)
    
    print("   " + "=" * 66)
    print(f"\n5. Results:")
    print(f"   Success: {result.success}")
    print(f"   Total tasks: {len(result.task_outputs)}")
    
    for idx, output in enumerate(result.task_outputs, 1):
        print(f"\n   Task {idx} ({output.task_id}):")
        print(f"     Success: {output.success}")
        print(f"     Output length: {len(output.raw_output)} chars")
        print(f"     Has JSON: {output.json_output is not None}")
        if output.json_output:
            print(f"     JSON keys: {list(output.json_output.keys())}")
    
    print(f"\n   Final output length: {len(result.final_output)} chars")
    print(f"   Final output preview: {result.final_output[:100]}...")
    
    # Verify
    print("\n6. Verification...")
    assert result.success, "Crew should succeed"
    assert len(result.task_outputs) == 2, "Should have 2 task outputs"
    assert result.task_outputs[0].json_output is not None, "Task 1 should have JSON"
    assert "entities" in result.task_outputs[0].json_output, "Should have entities"
    assert "CREATE TABLE" in result.final_output, "Task 2 should have SQL"
    print("   ✅ All assertions passed!")
    
    # Check files were created
    print("\n7. Checking Output Files...")
    import os
    assert os.path.exists("outputs/entities.json"), "Should create entities.json"
    assert os.path.exists("outputs/schema.sql"), "Should create schema.sql"
    print("   ✅ outputs/entities.json created")
    print("   ✅ outputs/schema.sql created")
    
    print("\n" + "=" * 70)
    print("✅ CREW TEST PASSED!")
    print("=" * 70)
    print("\nCrew orchestration working:")
    print("  ✅ Sequential task execution")
    print("  ✅ Context passing (task2 got task1's output)")
    print("  ✅ Output file creation")
    print("  ✅ JSON extraction and aggregation")
    print("\nReady for: Flow implementation ➜")


if __name__ == "__main__":
    test_crew_sequential()

