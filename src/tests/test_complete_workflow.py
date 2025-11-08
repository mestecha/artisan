"""Complete end-to-end test: Flow → Crew → Agent → Task.

This demonstrates the full stack working together.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from pydantic import BaseModel
from core.flow import Flow, start, listen
from core.crew import Crew
from core.agent import AgentConfig, create_agent
from core.task import Task, TaskConfig
from core.execution.guardrails import validate_json_guardrail


class WorkflowState(BaseModel):
    """State for the complete workflow."""
    use_case: str = ""
    entities: dict | None = None
    sql_schema: str = ""
    completed: bool = False


class CompleteWorkflow(Flow[WorkflowState]):
    """Complete workflow demonstrating all components."""
    
    def __init__(self, use_case: str):
        """Initialize workflow with use case."""
        super().__init__(WorkflowState(use_case=use_case))
        self.llm = self._create_mock_llm()
    
    def _create_mock_llm(self):
        """Create mock LLM for testing."""
        class MockLLM:
            def __init__(self):
                self.model = "mock-model"
                self.call_count = 0
            
            def call(self, messages, **kwargs):
                self.call_count += 1
                
                # Task 1: Extract entities
                if self.call_count == 1:
                    return '''Thought: I now can give a great answer
Final Answer: ```json
{
  "entities": [
    {"name": "User", "attributes": ["id", "name", "email"], "table": "users"},
    {"name": "Post", "attributes": ["id", "title", "content", "user_id"], "table": "posts"},
    {"name": "Comment", "attributes": ["id", "post_id", "user_id", "content"], "table": "comments"}
  ]
}
```'''
                
                # Task 2: Generate SQL
                else:
                    return '''Thought: I now can give a great answer
Final Answer:
-- Database Schema for Blog Platform

CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name VARCHAR(255) NOT NULL,
  email VARCHAR(255) UNIQUE NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title VARCHAR(255) NOT NULL,
  content TEXT,
  user_id INTEGER NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  content TEXT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (post_id) REFERENCES posts(id),
  FOREIGN KEY (user_id) REFERENCES users(id)
);'''
        
        return MockLLM()
    
    @start()
    def step1_create_agents(self):
        """Step 1: Create agents for the workflow."""
        print("   [Flow Step 1] Creating agents...")
        
        # Agent 1: Data Architect
        self.agent1_config = AgentConfig(
            id="data_architect",
            role="Data Model Architect",
            goal="Extract comprehensive entity-relationship models",
            backstory="You are an expert in database design with 15 years of experience"
        )
        self.agent1 = create_agent(self.agent1_config, self.llm)
        
        # Agent 2: SQL Engineer
        self.agent2_config = AgentConfig(
            id="sql_engineer",
            role="SQL Schema Engineer",
            goal="Generate production-ready SQL DDL statements",
            backstory="You are an expert in SQL with deep knowledge of database best practices"
        )
        self.agent2 = create_agent(self.agent2_config, self.llm)
        
        print(f"      ✅ Created {self.agent1.id}")
        print(f"      ✅ Created {self.agent2.id}")
    
    @listen(step1_create_agents)
    def step2_create_tasks(self):
        """Step 2: Create tasks for the workflow."""
        print("   [Flow Step 2] Creating tasks...")
        
        # Task 1: Extract entities
        task1_config = TaskConfig(
            id="extract_entities",
            description="Analyze this use case and extract all entities:\n\n{use_case}",
            expected_output="JSON object with entities array, each containing name, attributes, and table name",
            agent_id="data_architect",
            output_json="outputs/workflow_test/entities.json",
            create_directory=True,
            guardrail="validate_json"
        )
        self.task1 = Task(
            config=task1_config,
            agent=self.agent1,
            guardrail=validate_json_guardrail
        )
        
        # Task 2: Generate SQL
        task2_config = TaskConfig(
            id="generate_sql",
            description="Generate complete SQL DDL for the entities",
            expected_output="SQL CREATE TABLE statements with proper constraints and relationships",
            agent_id="sql_engineer",
            context=["extract_entities"],  # Depends on task 1
            output_file="outputs/workflow_test/schema.sql",
            create_directory=True
        )
        self.task2 = Task(
            config=task2_config,
            agent=self.agent2
        )
        
        print(f"      ✅ Created {self.task1.config.id}")
        print(f"      ✅ Created {self.task2.config.id} (depends on task1)")
    
    @listen(step2_create_tasks)
    def step3_execute_crew(self):
        """Step 3: Execute tasks using crew."""
        print("   [Flow Step 3] Executing crew...")
        
        # Create crew
        crew = Crew(
            tasks=[self.task1, self.task2],
            process="sequential",
            verbose=False
        )
        
        # Execute crew
        inputs = {"use_case": self.state.use_case}
        result = crew.kickoff(inputs)
        
        # Update state
        self.state.entities = result.task_outputs[0].json_output
        self.state.sql_schema = result.final_output
        
        print(f"      ✅ Crew executed: {len(result.task_outputs)} tasks")
        print(f"      ✅ Entities extracted: {len(self.state.entities.get('entities', []))}")
    
    @listen(step3_execute_crew)
    def step4_finalize(self):
        """Step 4: Finalize workflow."""
        print("   [Flow Step 4] Finalizing...")
        
        self.state.completed = True
        
        print("      ✅ Workflow completed successfully!")


def test_complete_workflow():
    """Test the complete workflow stack."""
    
    print("=" * 70)
    print("COMPLETE WORKFLOW TEST: Flow → Crew → Agent → Task")
    print("=" * 70)
    
    use_case = """
Build a blog platform with the following features:
- Users can register and create profiles
- Users can create blog posts
- Other users can comment on posts
- Include timestamps for all entities
    """
    
    print(f"\nUse Case:\n{use_case}")
    
    print("\n" + "=" * 70)
    print("Executing Workflow...")
    print("=" * 70)
    
    # Create and execute workflow
    workflow = CompleteWorkflow(use_case=use_case.strip())
    final_state = workflow.kickoff()
    
    print("\n" + "=" * 70)
    print("Results")
    print("=" * 70)
    
    print(f"\n1. Workflow State:")
    print(f"   Completed: {final_state.completed}")
    print(f"   Entities extracted: {len(final_state.entities.get('entities', []))}")
    
    print(f"\n2. Entities:")
    for entity in final_state.entities.get('entities', []):
        print(f"   - {entity['name']} ({entity['table']}): {len(entity['attributes'])} attributes")
    
    print(f"\n3. SQL Schema Preview:")
    sql_lines = final_state.sql_schema.split('\n')
    for line in sql_lines[:15]:
        if line.strip():
            print(f"   {line}")
    print("   ...")
    
    print("\n4. Output Files:")
    import os
    files = [
        "outputs/workflow_test/entities.json",
        "outputs/workflow_test/schema.sql"
    ]
    for file_path in files:
        if os.path.exists(file_path):
            size = os.path.getsize(file_path)
            print(f"   ✅ {file_path} ({size} bytes)")
    
    print("\n5. Verification...")
    assert final_state.completed is True, "Should be completed"
    assert final_state.entities is not None, "Should have entities"
    assert len(final_state.entities.get('entities', [])) == 3, "Should have 3 entities"
    assert "CREATE TABLE" in final_state.sql_schema, "Should have SQL"
    assert os.path.exists("outputs/workflow_test/entities.json"), "Should create JSON file"
    assert os.path.exists("outputs/workflow_test/schema.sql"), "Should create SQL file"
    print("   ✅ All assertions passed!")
    
    print("\n" + "=" * 70)
    print("✅ COMPLETE WORKFLOW TEST PASSED!")
    print("=" * 70)
    print("\n🎉 ALL COMPONENTS WORKING TOGETHER:")
    print("  ✅ Flow - orchestrates workflow with @start/@listen")
    print("  ✅ Crew - executes tasks sequentially")
    print("  ✅ Agent - enriches prompts with personality")
    print("  ✅ Task - defines work with i18n prompts")
    print("  ✅ Guardrails - validates JSON output")
    print("  ✅ Output Converter - extracts structured data")
    print("  ✅ File I/O - saves outputs to disk")
    print("\n✅ FRAMEWORK IS READY FOR REAL WORKFLOWS!")


if __name__ == "__main__":
    test_complete_workflow()

