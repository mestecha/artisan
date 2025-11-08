"""Test flow orchestration with decorators."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from pydantic import BaseModel
from core.flow import Flow, FlowState, start, listen
from core.crew import Crew
from core.agent import AgentConfig, create_agent
from core.task import Task, TaskConfig


class TestFlowState(BaseModel):
    """State for test flow."""
    step: int = 0
    message: str = ""
    completed: bool = False


class TestFlow(Flow[TestFlowState]):
    """Simple flow for testing."""
    
    @start()
    def initialize(self):
        """First step."""
        print("   → initialize()")
        self.state.step = 1
        self.state.message = "Initialized"
    
    @listen(initialize)
    def process(self):
        """Second step - depends on initialize."""
        print("   → process()")
        self.state.step = 2
        self.state.message = "Processed"
    
    @listen(process)
    def finalize(self):
        """Third step - depends on process."""
        print("   → finalize()")
        self.state.step = 3
        self.state.message = "Finalized"
        self.state.completed = True


def test_flow_basic():
    """Test basic flow with decorators."""
    
    print("=" * 70)
    print("FLOW DECORATOR TEST")
    print("=" * 70)
    
    print("\n1. Creating Flow...")
    flow = TestFlow(initial_state=TestFlowState())
    print(f"   ✅ Flow created: {flow.__class__.__name__}")
    print(f"   Initial state: step={flow.state.step}, completed={flow.state.completed}")
    
    print("\n2. Executing Flow...")
    print("   Execution order:")
    final_state = flow.kickoff()
    
    print(f"\n3. Final State:")
    print(f"   Step: {final_state.step}")
    print(f"   Message: {final_state.message}")
    print(f"   Completed: {final_state.completed}")
    
    print("\n4. Verification...")
    assert final_state.step == 3, "Should complete all steps"
    assert final_state.message == "Finalized", "Should have final message"
    assert final_state.completed is True, "Should be completed"
    print("   ✅ All assertions passed!")
    
    print("\n" + "=" * 70)
    print("✅ FLOW TEST PASSED!")
    print("=" * 70)
    print("\nFlow features working:")
    print("  ✅ @start() decorator marks entry point")
    print("  ✅ @listen() decorator defines dependencies")
    print("  ✅ Automatic execution order resolution")
    print("  ✅ State management (Pydantic model)")
    print("\nReady for: Complete workflow example ➜")


if __name__ == "__main__":
    test_flow_basic()

