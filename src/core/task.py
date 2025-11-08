"""Task definition and execution components.

This module provides Task configuration and execution following CrewAI's patterns.
Tasks are passive data structures that define WHAT needs to be done.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable

try:
    from .utils import I18N, interpolate_only
except ImportError:
    from utils import I18N, interpolate_only

logger = logging.getLogger(__name__)


@dataclass
class TaskConfig:
    """Configuration for a task loaded from YAML.
    
    This is the data structure representing a task definition from tasks.yaml.
    It contains all the metadata needed to execute the task.
    
    Attributes:
        id: Unique identifier for the task
        description: Detailed description of what the task should accomplish
        expected_output: Clear definition of the expected result
        agent_id: Reference to the agent that will execute this task
        name: Optional human-readable name
        context: List of task IDs whose outputs should be available as context
        async_execution: Whether this task can run in parallel (Phase 2)
        config: Task-specific configuration parameters
        callback: Name of callback function to execute after task completion
        output_file: Path where raw output should be saved
        create_directory: Whether to auto-create output directory
        output_json: Path where JSON output should be saved
        output_pydantic: Pydantic model class for output validation
        guardrail: Name of guardrail function for output validation
        guardrail_max_retries: Maximum retry attempts on guardrail failure
        samples: Dict mapping variable names to sample file paths
    """
    
    id: str
    description: str
    expected_output: str
    agent_id: str
    name: str | None = None
    context: list[str] | None = None
    async_execution: bool = False
    config: dict[str, Any] | None = None
    callback: str | None = None
    output_file: str | None = None
    create_directory: bool = False
    output_json: str | None = None
    output_pydantic: type | None = None  # Will be set by loader
    guardrail: str | None = None
    guardrail_max_retries: int = 3
    samples: dict[str, str] | None = None
    markdown: bool = False


@dataclass
class TaskOutput:
    """Result of task execution.
    
    This represents the output after a task has been executed by an agent.
    It contains both raw and structured outputs.
    
    Attributes:
        task_id: ID of the task that produced this output
        raw_output: Raw string output from the LLM
        json_output: Parsed JSON output (if output_json or output_pydantic specified)
        pydantic_output: Validated Pydantic model instance (if output_pydantic specified)
        success: Whether the task executed successfully
        error: Error message if task failed
        metadata: Additional metadata about execution
    """
    
    task_id: str
    raw_output: str
    json_output: dict | None = None
    pydantic_output: Any | None = None
    success: bool = True
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class Task:
    """Executable task - passive data structure defining WHAT to do.
    
    Tasks are passive configurations that define work to be done.
    They are executed by Agents through Agent.execute_task().
    
    Key Responsibilities:
    - Build minimal task prompt (description + expected_output)
    - Store task configuration
    - Handle variable interpolation
    
    Key Non-Responsibilities (handled by Agent):
    - Adding agent personality (role/goal/backstory)
    - Adding context from previous tasks
    - Executing with LLM
    - Applying guardrails
    - Converting outputs
    """
    
    def __init__(
        self,
        config: TaskConfig,
        agent: Any = None,  # Will be set when task is added to crew
        guardrail: Callable[[str], tuple[bool, Any | str]] | None = None,
        callback: Callable[[TaskOutput], None] | None = None,
    ):
        """Initialize task with configuration.
        
        Args:
            config: TaskConfig loaded from YAML
            agent: Agent that will execute this task (set by crew)
            guardrail: Optional validation function
            callback: Optional post-execution callback
        """
        self.config = config
        self.agent = agent
        self.guardrail = guardrail
        self.callback = callback
        self.i18n = I18N()
        
        # Store original description/output for interpolation
        self._original_description = config.description
        self._original_expected_output = config.expected_output
    
    def prompt(self) -> str:
        """Build minimal task prompt (WHAT to do).
        
        This method follows CrewAI's pattern where Task only describes
        WHAT needs to be done. Agent will add context, format instructions,
        and personality.
        
        Returns:
            String containing task description and expected output
            
        Example:
            >>> task.config.description = "Analyze the use case and extract entities"
            >>> task.config.expected_output = "JSON with entity definitions"
            >>> task.prompt()
            "Analyze the use case and extract entities
            
            This is the expected criteria for your final answer: JSON with entity definitions
            You MUST return the actual complete content as the final answer, not a summary."
        """
        parts = [self.config.description]
        
        # Use i18n slice for expected output formatting
        parts.append(
            self.i18n.slice("expected_output").format(
                expected_output=self.config.expected_output
            )
        )
        
        # Add markdown instructions if specified
        if self.config.markdown:
            parts.append(
                "\nYour final answer MUST be formatted in Markdown syntax."
            )
        
        return "\n".join(parts)
    
    def interpolate_inputs(
        self,
        inputs: dict[str, Any],
        context: dict[str, Any] | None = None
    ) -> None:
        """Interpolate variables in task description and expected_output.
        
        This method replaces {variables} in the task configuration with
        actual values from inputs and context. It uses CrewAI's interpolate_only
        function which safely handles JSON while replacing variables.
        
        Args:
            inputs: Dictionary of input variables (e.g., use_case, samples)
            context: Dictionary of context from previous tasks
            
        Example:
            >>> task.config.description = "Analyze {use_case}"
            >>> task.interpolate_inputs({"use_case": "blog platform"}, {})
            >>> task.config.description
            "Analyze blog platform"
        """
        merged = {**inputs, **(context or {})}
        
        # Interpolate description
        self.config.description = interpolate_only(
            self._original_description,
            merged
        )
        
        # Interpolate expected output
        self.config.expected_output = interpolate_only(
            self._original_expected_output,
            merged
        )
        
        # Interpolate output paths if they contain variables
        if self.config.output_file:
            self.config.output_file = interpolate_only(
                self.config.output_file,
                merged
            )
        
        if self.config.output_json:
            self.config.output_json = interpolate_only(
                self.config.output_json,
                merged
            )
        
        logger.debug(f"Interpolated task {self.config.id} with {len(merged)} variables")

