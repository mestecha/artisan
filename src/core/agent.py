"""Agent definition and execution logic.

This module provides Agent configuration and execution following CrewAI's patterns.
Agents are active executors that handle HOW and WHO does the work.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

try:
    from .llm import LLM
    from .task import Task, TaskOutput
    from .utils import I18N, RPMController, PydanticSchemaParser
except ImportError:
    from llm import LLM
    from task import Task, TaskOutput
    from utils import I18N, RPMController, PydanticSchemaParser

logger = logging.getLogger(__name__)


@dataclass
class AgentConfig:
    """Configuration for an agent loaded from YAML.
    
    This is the data structure representing an agent definition from agents.yaml.
    
    Attributes:
        id: Unique identifier for the agent
        role: Agent's function/expertise (e.g., "Data Architect")
        goal: Agent's objective/purpose
        backstory: Context and personality for the agent
        llm: Optional LLM model override (e.g., "azure/gpt-4o")
        max_iter: Maximum iterations per task
        max_rpm: Maximum requests per minute (rate limiting)
        max_execution_time: Maximum execution time in seconds
        step_callback: Name of callback function to call after each step
        max_retry_limit: Maximum retry attempts on errors
    """
    
    id: str
    role: str
    goal: str
    backstory: str
    llm: str | None = None
    max_iter: int = 25
    max_rpm: int | None = None
    max_execution_time: int | None = None
    step_callback: str | None = None
    max_retry_limit: int = 2


@dataclass
class Agent:
    """Executable agent that performs tasks.
    
    Agents are active entities that execute tasks. They add personality,
    context, and safety checks to task execution.
    
    Key Responsibilities:
    - Build system prompt with role/goal/backstory
    - Enrich task prompt with context and format instructions
    - Execute tasks with LLM
    - Handle rate limiting (max_rpm)
    - Handle timeouts (max_execution_time)
    - Invoke step callbacks
    - Apply guardrails with retries
    - Convert outputs to structured formats
    - Save outputs to files
    
    This follows CrewAI's 3-layer pattern:
    1. Task.prompt() provides WHAT to do
    2. Agent.execute_task() adds HOW and WHO
    3. Agent._execute() handles safe execution
    """
    
    id: str
    role: str
    goal: str
    backstory: str
    llm: LLM
    max_iter: int = 25
    max_rpm: int | None = None
    max_execution_time: int | None = None
    step_callback: Callable[[dict[str, Any]], None] | None = None
    max_retry_limit: int = 2
    
    # Utilities
    i18n: I18N = field(default_factory=I18N)
    rpm_controller: RPMController | None = None
    
    # Runtime state
    _execution_count: int = field(default=0, init=False)
    
    def __post_init__(self):
        """Initialize agent utilities."""
        # Initialize rate limiting if max_rpm specified
        if self.max_rpm:
            self.rpm_controller = RPMController(max_rpm=self.max_rpm, verbose=True)
            logger.info(f"Agent {self.id} configured with max_rpm={self.max_rpm}")
    
    def execute_task(
        self,
        task: Task,
        context: str | None = None
    ) -> TaskOutput:
        """Execute a task (main entry point).
        
        This method follows CrewAI's pattern:
        1. Get task's minimal prompt (WHAT to do)
        2. Add output format instructions
        3. Add context from previous tasks
        4. Build messages with agent personality
        5. Execute with guardrail retries
        
        Args:
            task: Task to execute
            context: Optional context from previous tasks
            
        Returns:
            TaskOutput with results and metadata
            
        Example:
            >>> agent = Agent(id="arch", role="Architect", ...)
            >>> task = Task(config=task_config, agent=agent)
            >>> output = agent.execute_task(task, context="Previous: {data}")
        """
        logger.info(f"Agent {self.id} executing task: {task.config.id}")
        
        # 1. Get task's minimal prompt (WHAT to do)
        task_prompt = task.prompt()
        
        # 2. Add output format instructions using i18n slice
        if task.config.output_pydantic:
            schema = PydanticSchemaParser(model=task.config.output_pydantic).get_schema()
            task_prompt += self.i18n.slice("formatted_task_instructions").format(
                output_format=schema
            )
            logger.debug(f"Added Pydantic schema to task prompt for {task.config.id}")
        elif task.config.output_json:
            task_prompt += "\n\nIMPORTANT: Provide your output as valid JSON without code block markers."
        
        # 3. Add context from previous tasks using i18n slice
        if context:
            task_prompt = self.i18n.slice("task_with_context").format(
                task=task_prompt,
                context=context
            )
            logger.debug(f"Added context to task prompt ({len(context)} chars)")
        
        # 4. Build messages with agent personality (system + user)
        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": task_prompt}
        ]
        
        # 5. Execute with guardrail retries
        return self._execute_with_retries(messages, task)
    
    def _build_system_prompt(self) -> str:
        """Build agent's system prompt using i18n slices.
        
        Combines role_playing slice with no_tools instruction.
        
        Returns:
            Complete system prompt with agent personality
        """
        # Use i18n slice for role playing
        system_prompt = self.i18n.slice("role_playing").format(
            role=self.role,
            goal=self.goal,
            backstory=self.backstory
        )
        
        # Add no_tools instruction (we don't have tools in MVP)
        system_prompt += self.i18n.slice("no_tools")
        
        return system_prompt
    
    def _execute_with_retries(
        self,
        messages: list[dict[str, str]],
        task: Task
    ) -> TaskOutput:
        """Execute task with guardrail retry logic.
        
        This implements the retry loop when guardrails fail.
        On failure, we add the error message to conversation and retry.
        
        Args:
            messages: Initial messages (system + user)
            task: Task being executed
            
        Returns:
            TaskOutput with results or error
        """
        max_retries = task.config.guardrail_max_retries or 3
        conversation_messages = messages.copy()
        
        for attempt in range(max_retries):
            try:
                # Execute with agent's safety checks
                raw_output = self._execute(conversation_messages, task)
                
                # Apply guardrail if defined
                if task.guardrail:
                    from .execution.guardrails import execute_guardrail
                    
                    result = execute_guardrail(raw_output, task.guardrail, attempt)
                    
                    if not result.success:
                        if attempt < max_retries - 1:
                            # Use i18n error message for retry
                            error_msg = self.i18n.error("validation_error").format(
                                guardrail_result_error=result.error,
                                task_output=raw_output
                            )
                            
                            logger.warning(
                                f"Task {task.config.id} failed guardrail (attempt {attempt + 1}/{max_retries}): "
                                f"{result.error}"
                            )
                            
                            # Add to conversation for retry
                            conversation_messages.append({"role": "assistant", "content": raw_output})
                            conversation_messages.append({"role": "user", "content": error_msg})
                            continue
                        
                        # Final attempt failed
                        raise ValueError(f"Guardrail failed after {max_retries} attempts: {result.error}")
                    
                    # Guardrail passed - keep raw_output as string
                    # (result.result might be transformed data, but we keep the original string)
                    logger.debug(f"Task {task.config.id} passed guardrail validation")
                
                # Convert output to structured format
                output = self._process_output(task, raw_output)
                
                # Save to files if specified
                self._save_outputs(task, output)
                
                # Execute callback if defined
                if task.callback:
                    task.callback(output)
                    logger.debug(f"Executed callback for task {task.config.id}")
                
                return output
                
            except Exception as e:
                if attempt == max_retries - 1:
                    logger.error(
                        f"Task {task.config.id} failed after {attempt + 1} attempts: {e}"
                    )
                    return TaskOutput(
                        task_id=task.config.id,
                        raw_output="",
                        success=False,
                        error=str(e),
                        metadata={"attempts": attempt + 1}
                    )
                
                logger.warning(f"Task {task.config.id} attempt {attempt + 1} failed: {e}")
        
        # Should not reach here, but safety fallback
        return TaskOutput(
            task_id=task.config.id,
            raw_output="",
            success=False,
            error=f"Max retries ({max_retries}) exceeded",
            metadata={"attempts": max_retries}
        )
    
    def _execute(
        self,
        messages: list[dict[str, str]],
        task: Task
    ) -> str:
        """Execute with LLM and safety checks.
        
        This method handles:
        - Rate limiting (max_rpm)
        - Timeout tracking (max_execution_time)
        - Step callbacks
        - LLM execution
        
        Args:
            messages: Messages to send to LLM
            task: Task being executed
            
        Returns:
            Raw string output from LLM
            
        Raises:
            Exception: If LLM execution fails
        """
        # Rate limit check (enforces max_rpm)
        if self.rpm_controller:
            self.rpm_controller.check_or_wait()
        
        # Track execution time
        start_time = time.time()
        
        try:
            # Call LLM
            result = self.llm.call(messages=messages)
            
            # Ensure result is a string
            if not isinstance(result, str):
                import json as json_module
                if isinstance(result, dict):
                    result = json_module.dumps(result, indent=2)
                else:
                    result = str(result)
            
            logger.debug(f"LLM returned: {type(result).__name__}, length: {len(result)}")
            
            # Check timeout
            elapsed = time.time() - start_time
            if self.max_execution_time and elapsed > self.max_execution_time:
                logger.warning(
                    f"Agent {self.id} exceeded max_execution_time "
                    f"({elapsed:.1f}s > {self.max_execution_time}s)"
                )
            
            # Increment execution counter
            self._execution_count += 1
            
            # Step callback (for monitoring/logging)
            if self.step_callback:
                self.step_callback({
                    "agent_id": self.id,
                    "task_id": task.config.id,
                    "elapsed": elapsed,
                    "result_length": len(result),
                    "execution_count": self._execution_count,
                    "timestamp": time.time()
                })
            
            logger.info(
                f"Agent {self.id} completed task {task.config.id} "
                f"in {elapsed:.2f}s ({len(result)} chars)"
            )
            
            return result
            
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(
                f"Agent {self.id} execution failed after {elapsed:.2f}s: {e}"
            )
            raise
    
    def _process_output(self, task: Task, raw_output: str) -> TaskOutput:
        """Convert raw LLM output to structured format.
        
        Handles JSON and Pydantic conversions if specified in task config.
        
        Args:
            task: Task that was executed
            raw_output: Raw string from LLM
            
        Returns:
            TaskOutput with structured data
        """
        output = TaskOutput(
            task_id=task.config.id,
            raw_output=raw_output,
            metadata={
                "agent_id": self.id,
                "timestamp": time.time()
            }
        )
        
        # Convert to JSON/Pydantic if specified
        if task.config.output_json or task.config.output_pydantic:
            from .execution.output_converter import OutputConverter
            
            try:
                converter = OutputConverter(
                    llm=self.llm,
                    model=task.config.output_pydantic,
                    text=raw_output
                )
                
                if task.config.output_pydantic:
                    # Convert to Pydantic model
                    output.pydantic_output = converter.to_pydantic()
                    output.json_output = output.pydantic_output.model_dump()
                    logger.debug(f"Converted output to Pydantic model for task {task.config.id}")
                else:
                    # Convert to plain JSON dict
                    output.json_output = converter.to_json()
                    logger.debug(f"Converted output to JSON for task {task.config.id}")
                    
            except Exception as e:
                logger.error(f"Failed to convert output for task {task.config.id}: {e}")
                # Keep raw output, but mark as failed conversion
                output.metadata["conversion_error"] = str(e)
        
        return output
    
    def _save_outputs(self, task: Task, output: TaskOutput) -> None:
        """Save outputs to files.
        
        Saves both raw and JSON outputs if paths are specified in task config.
        Auto-creates directories if create_directory is True.
        
        Args:
            task: Task configuration
            output: Task output to save
        """
        # Save raw output
        if task.config.output_file:
            path = Path(task.config.output_file)
            
            # Create directory if needed
            if task.config.create_directory and not path.parent.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                logger.debug(f"Created directory: {path.parent}")
            
            path.write_text(output.raw_output, encoding="utf-8")
            logger.info(f"Saved raw output to: {path}")
        
        # Save JSON output
        if task.config.output_json and output.json_output:
            import json
            
            path = Path(task.config.output_json)
            
            # Create directory if needed
            if task.config.create_directory and not path.parent.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                logger.debug(f"Created directory: {path.parent}")
            
            path.write_text(
                json.dumps(output.json_output, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            logger.info(f"Saved JSON output to: {path}")


def create_agent(
    config: AgentConfig,
    llm: LLM,
    callbacks: dict[str, Callable] | None = None
) -> Agent:
    """Create an agent instance from configuration.
    
    Factory function that resolves callbacks and creates Agent instance.
    
    Args:
        config: AgentConfig loaded from YAML
        llm: LLM instance for this agent
        callbacks: Dict mapping callback names to functions
        
    Returns:
        Configured Agent instance
        
    Example:
        >>> callbacks = {"log_steps": my_logging_func}
        >>> agent = create_agent(agent_config, llm, callbacks)
    """
    callbacks = callbacks or {}
    
    # Resolve step_callback from name to function
    step_callback = None
    if config.step_callback and config.step_callback in callbacks:
        step_callback = callbacks[config.step_callback]
        logger.debug(f"Agent {config.id} using step_callback: {config.step_callback}")
    
    agent = Agent(
        id=config.id,
        role=config.role,
        goal=config.goal,
        backstory=config.backstory,
        llm=llm,
        max_iter=config.max_iter,
        max_rpm=config.max_rpm,
        max_execution_time=config.max_execution_time,
        step_callback=step_callback,
        max_retry_limit=config.max_retry_limit,
    )
    
    logger.info(
        f"Created agent: {config.id} (role: {config.role}, "
        f"max_rpm: {config.max_rpm}, max_execution_time: {config.max_execution_time}s)"
    )
    
    return agent

