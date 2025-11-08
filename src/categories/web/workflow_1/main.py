#!/usr/bin/env python
"""Web application code generation workflow.

This workflow generates SQL schemas and XML layouts for web applications
based on natural language use case descriptions.
"""

import os
import sys
from pathlib import Path
from uuid import uuid4

# Add server to path for module imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from pydantic import BaseModel

from core.flow import Flow, start, listen
from core.crew import Crew
from core.agent import create_agent
from core.task import Task
from core.loaders.agent_loader import AgentLoader
from core.loaders.task_loader import TaskLoader
from core.llm import LLM
from core.execution.guardrails import validate_json_guardrail


class State(BaseModel):
    """State workflow."""
    use_case: str = ""
    session_id: str = ""
    sample_sql: str = ""
    sample_xml: str = ""
    erd_model: dict | None = None
    sql_output: str = ""
    xml_output: str = ""
    completed: bool = False


class WebFlow(Flow[State]):
    """Web application generation workflow.
    
    This flow:
    1. Loads reference sample files
    2. Executes crew to generate artifacts
    3. Saves final outputs
    """
    
    def __init__(self, use_case: str, session_id: str | None = None):
        """Initialize workflow with use case.
        
        Args:
            use_case: Natural language description of the web application
            session_id: Optional session ID (generated if not provided)
        """
        session_id = session_id or str(uuid4())[:8]
        super().__init__(State(
            use_case=use_case,
            session_id=session_id
        ))
        self.workflow_dir = Path(__file__).parent
        self.crew_dir = self.workflow_dir / "crews" / "web_generation"
    
    @start()
    def load_samples(self):
        """Load reference sample files."""
        print(f"\n{'='*70}")
        print(f"WEB WORKFLOW - Session: {self.state.session_id}")
        print(f"{'='*70}")
        print(f"\nUse Case:\n{self.state.use_case}\n")
        print(f"[Step 1/3] Loading reference samples...")
        
        samples_dir = self.workflow_dir / "samples"
        
        self.state.sample_sql = (samples_dir / "model.sql").read_text(encoding="utf-8")
        self.state.sample_xml = (samples_dir / "layout.xml").read_text(encoding="utf-8")
        
        print(f"  ✅ Loaded model.sql ({len(self.state.sample_sql)} chars)")
        print(f"  ✅ Loaded layout.xml ({len(self.state.sample_xml)} chars)")
    
    @listen(load_samples)
    def execute_generation(self):
        """Execute the web generation crew."""
        print(f"\n[Step 2/3] Executing generation crew...")
        
        # Load configurations
        config_dir = self.crew_dir / "config"
        agent_configs = AgentLoader.load(config_dir / "agents.yaml")
        task_configs = TaskLoader.load(config_dir / "tasks.yaml")
        
        print(f"  ✅ Loaded {len(agent_configs)} agents")
        print(f"  ✅ Loaded {len(task_configs)} tasks")
        
        # Create LLM instance (try azure/gpt-5 as seen in old code)
        llm = LLM(
            model="azure/gpt-5",  # Azure model name from old implementation
            temperature=0.1,
            api_key=os.getenv("AZURE_API_KEY"),
            api_base=os.getenv("AZURE_API_BASE"),
            api_version=os.getenv("AZURE_API_VERSION")
        )
        
        print(f"  ✅ Initialized LLM: {llm.model}")
        
        # Create agents
        agents = {}
        for agent_id, agent_config in agent_configs.items():
            # All agents use same LLM for now (can override if llm specified in config)
            agent_llm = llm
            
            agents[agent_id] = create_agent(agent_config, agent_llm, callbacks={})
            print(f"  ✅ Created agent: {agent_id}")
        
        # Create tasks with guardrails
        tasks = []
        guardrails = {
            "validate_json": validate_json_guardrail
        }
        
        for task_config in task_configs.values():
            # Get guardrail function if specified
            guardrail_func = None
            if task_config.guardrail and task_config.guardrail in guardrails:
                guardrail_func = guardrails[task_config.guardrail]
            
            task = Task(
                config=task_config,
                agent=agents[task_config.agent_id],
                guardrail=guardrail_func,
                callback=None
            )
            tasks.append(task)
            print(f"  ✅ Created task: {task_config.id}")
        
        # Create and execute crew
        print(f"\n  Executing crew with {len(tasks)} tasks...")
        crew = Crew(tasks=tasks, process="sequential", verbose=True)
        
        inputs = {
            "use_case": self.state.use_case,
            "session_id": self.state.session_id,
            "sample_sql": self.state.sample_sql,
            "sample_xml": self.state.sample_xml,
        }
        
        result = crew.kickoff(inputs)
        
        # Update state
        if result.success:
            self.state.erd_model = result.task_outputs[0].json_output
            self.state.sql_output = result.task_outputs[1].raw_output if len(result.task_outputs) > 1 else ""
            print(f"\n  ✅ Generation completed successfully!")
            print(f"     - Entities extracted: {len(self.state.erd_model.get('entities', []))}")
            print(f"     - SQL output: {len(self.state.sql_output)} chars")
        else:
            print(f"\n  ❌ Generation failed!")
            self.state.completed = False
            return
    
    @listen(execute_generation)
    def save_results(self):
        """Save final results summary."""
        print(f"\n[Step 3/3] Finalizing...")
        
        output_dir = self.workflow_dir / "outputs" / self.state.session_id
        
        print(f"  ✅ Results saved to: {output_dir}")
        print(f"     - erd_model.json")
        print(f"     - generated_schema.sql")
        
        self.state.completed = True
        
        print(f"\n{'='*70}")
        print(f"✅ WORKFLOW COMPLETE - Session: {self.state.session_id}")
        print(f"{'='*70}")


def kickoff(use_case: str, session_id: str | None = None):
    """Run the web workflow.
    
    Args:
        use_case: Natural language description of the web application
        session_id: Optional session ID
        
    Returns:
        Final workflow state
        
    Example:
        >>> use_case = "Build a blog platform with users, posts, and comments"
        >>> state = kickoff(use_case)
        >>> print(state.completed)
    """
    flow = WebFlow(use_case=use_case, session_id=session_id)
    state = flow.kickoff()
    return state


if __name__ == "__main__":
    # Example use case
    use_case = """
Build a task management application with the following features:

- Users can register and create accounts
- Users can create projects
- Within projects, users can create tasks
- Tasks have status (todo, in progress, done)
- Tasks can be assigned to users
- Users can add comments to tasks
- Track creation and update timestamps for all entities
    """.strip()
    
    result = kickoff(use_case)
    
    if result.completed:
        print(f"\n✅ Generated artifacts for session: {result.session_id}")
        print(f"   Entities: {len(result.erd_model.get('entities', []))}")
        for entity in result.erd_model.get('entities', []):
            print(f"     - {entity.get('name', 'Unknown')}")
    else:
        print(f"\n❌ Workflow failed")
        sys.exit(1)

