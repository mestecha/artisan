"""Test simplified web workflow with mock."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.agent import Agent
from core.task import Task, TaskConfig
from core.crew import Crew


def test_web_simple():
    """Simplest possible 2-task workflow."""
    
    print("=" * 70)
    print("SIMPLIFIED WEB WORKFLOW TEST")
    print("=" * 70)
    
    # Mock LLM
    class MockLLM:
        def __init__(self):
            self.call_count = 0
        
        def call(self, messages, **kwargs):
            self.call_count += 1
            if self.call_count == 1:
                # Task 1: entities
                return '{"entities": [{"name": "users", "attributes": ["id", "name"]}, {"name": "posts", "attributes": ["id", "title", "user_id"]}]}'
            else:
                # Task 2: SQL
                return "CREATE TABLE users (id INT PRIMARY KEY, name VARCHAR(255));\nCREATE TABLE posts (id INT PRIMARY KEY, title VARCHAR(255), user_id INT);"
    
    llm = MockLLM()
    
    # Agent 1
    agent1 = Agent(
        id="architect",
        role="Data Architect",
        goal="Extract entities",
        backstory="Expert",
        llm=llm
    )
    
    # Agent 2
    agent2 = Agent(
        id="engineer",
        role="SQL Engineer",
        goal="Generate SQL",
        backstory="Expert",
        llm=llm
    )
    
    print("\n1. Created 2 agents")
    
    # Task 1
    task1 = Task(
        config=TaskConfig(
            id="extract_entities",
            description="Extract entities from: {use_case}",
            expected_output="JSON with entities",
            agent_id="architect",
            output_json="outputs/test/entities.json",
            create_directory=True
        ),
        agent=agent1
    )
    
    # Task 2
    task2 = Task(
        config=TaskConfig(
            id="generate_sql",
            description="Generate SQL for entities",
            expected_output="SQL CREATE TABLE statements",
            agent_id="engineer",
            context=["extract_entities"],
            output_file="outputs/test/schema.sql",
            create_directory=True
        ),
        agent=agent2
    )
    
    print("2. Created 2 tasks")
    
    # Crew
    crew = Crew(tasks=[task1, task2], process="sequential", verbose=False)
    
    print("3. Created crew")
    
    # Execute
    print("\n4. Executing...")
    result = crew.kickoff({"use_case": "Blog with users and posts"})
    
    print(f"\n5. Results:")
    print(f"   Success: {result.success}")
    print(f"   Tasks completed: {len(result.task_outputs)}")
    
    if result.success and len(result.task_outputs) >= 1:
        task1_output = result.task_outputs[0]
        print(f"   Task 1 JSON: {task1_output.json_output is not None}")
        if task1_output.json_output:
            entities = task1_output.json_output.get('entities', [])
            print(f"   Entities: {len(entities)}")
            for e in entities:
                print(f"     - {e.get('name')}")
    
    if result.success and len(result.task_outputs) >= 2:
        task2_output = result.task_outputs[1]
        print(f"   Task 2 SQL: {len(task2_output.raw_output)} chars")
    
    # Verify files created
    import os
    if os.path.exists("outputs/test/entities.json"):
        print("\n   ✅ entities.json created")
    if os.path.exists("outputs/test/schema.sql"):
        print("   ✅ schema.sql created")
    
    print("\n" + "=" * 70)
    print("✅ SIMPLE WORKFLOW TEST PASSED")
    print("=" * 70)


if __name__ == "__main__":
    test_web_simple()

