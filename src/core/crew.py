"""Crew orchestration for sequential task execution.

This module provides Crew functionality following CrewAI's patterns.
Crews orchestrate multiple tasks, passing context between them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

try:
    from .task import Task, TaskOutput
except ImportError:
    from task import Task, TaskOutput

logger = logging.getLogger(__name__)


@dataclass
class CrewOutput:
    """Result of crew execution.
    
    Contains all task outputs and aggregated results.
    
    Attributes:
        task_outputs: List of all task outputs in execution order
        final_output: The raw output from the final task
        json_output: JSON output from final task (if available)
        success: Whether all tasks succeeded
        metadata: Additional metadata about execution
    """
    
    task_outputs: list[TaskOutput]
    final_output: str
    json_output: dict | None = None
    success: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)
    
    @property
    def raw(self) -> str:
        """Get the final raw output (matches CrewAI's interface).
        
        Returns:
            Raw output from the last task
        """
        return self.final_output
    
    @property
    def tasks_output(self) -> list[TaskOutput]:
        """Alias for task_outputs (matches CrewAI's interface).
        
        Returns:
            List of task outputs
        """
        return self.task_outputs


class Crew:
    """Orchestrates agents and tasks working together.
    
    A Crew manages the execution of multiple tasks, passing context
    between them and aggregating results.
    
    Key Responsibilities:
    - Execute tasks in specified order (sequential/parallel)
    - Build context from previous task outputs
    - Aggregate results into CrewOutput
    - Handle task failures
    
    This follows CrewAI's pattern where Crew is the execution coordinator.
    """
    
    def __init__(
        self,
        tasks: list[Task],
        process: str = "sequential",
        verbose: bool = False
    ):
        """Initialize crew with tasks.
        
        Args:
            tasks: List of tasks to execute
            process: Execution process ("sequential" or "parallel" - future)
            verbose: Enable verbose logging
            
        Example:
            >>> crew = Crew(
            ...     tasks=[task1, task2],
            ...     process="sequential",
            ...     verbose=True
            ... )
            >>> result = crew.kickoff({"use_case": "Build a blog"})
        """
        self.tasks = tasks
        self.process = process
        self.verbose = verbose
        
        if verbose:
            logger.setLevel(logging.DEBUG)
        
        logger.info(
            f"Created crew with {len(tasks)} tasks "
            f"(process: {process})"
        )
    
    def kickoff(self, inputs: dict[str, Any]) -> CrewOutput:
        """Execute all tasks in the crew.
        
        Main entry point for crew execution. Routes to appropriate
        execution method based on process type.
        
        Args:
            inputs: Dictionary of input variables for task interpolation
            
        Returns:
            CrewOutput with all task results
            
        Raises:
            NotImplementedError: If process type is not supported
            
        Example:
            >>> crew = Crew(tasks=[task1, task2])
            >>> output = crew.kickoff({
            ...     "use_case": "Build a blog platform",
            ...     "sample_sql": "CREATE TABLE..."
            ... })
            >>> print(output.final_output)
        """
        logger.info(f"Kickoff crew with {len(self.tasks)} tasks")
        
        if self.process == "sequential":
            return self._execute_sequential(inputs)
        elif self.process == "parallel":
            raise NotImplementedError(
                "Parallel execution not implemented yet (Phase 2)"
            )
        else:
            raise ValueError(
                f"Unknown process type: '{self.process}'. "
                f"Supported: 'sequential', 'parallel' (future)"
            )
    
    def _execute_sequential(self, inputs: dict[str, Any]) -> CrewOutput:
        """Execute tasks one by one, passing context.
        
        This implements CrewAI's sequential execution pattern:
        1. Iterate through tasks in order
        2. Build context from previous task outputs
        3. Execute each task with its agent
        4. Aggregate results
        
        Args:
            inputs: Input variables for task interpolation
            
        Returns:
            CrewOutput with aggregated results
        """
        task_outputs: list[TaskOutput] = []
        context: dict[str, Any] = {}
        
        for idx, task in enumerate(self.tasks):
            if self.verbose:
                logger.info(f"Executing task {idx + 1}/{len(self.tasks)}: {task.config.id}")
            
            # Build context from tasks specified in task.config.context
            task_context = self._build_task_context(task, task_outputs)
            
            # Interpolate inputs into task description/expected_output
            task.interpolate_inputs(inputs, context)
            
            # Execute task with agent
            # Context string is built from previous tasks
            context_str = self._build_context_string(task_context)
            
            output = task.agent.execute_task(task, context=context_str)
            
            # Check if task failed
            if not output.success:
                logger.error(
                    f"Task {task.config.id} failed, stopping crew execution"
                )
                return CrewOutput(
                    task_outputs=task_outputs + [output],
                    final_output="",
                    success=False,
                    metadata={"failed_task": task.config.id}
                )
            
            # Add output to list
            task_outputs.append(output)
            
            # Update shared context for next tasks
            context[task.config.id] = output.raw_output
            if output.json_output:
                context[f"{task.config.id}_json"] = output.json_output
            
            if self.verbose:
                logger.info(
                    f"Task {task.config.id} completed "
                    f"({len(output.raw_output)} chars)"
                )
        
        # Build final output
        final_task = task_outputs[-1] if task_outputs else None
        
        crew_output = CrewOutput(
            task_outputs=task_outputs,
            final_output=final_task.raw_output if final_task else "",
            json_output=final_task.json_output if final_task else None,
            success=True,
            metadata={
                "total_tasks": len(task_outputs),
                "process": self.process
            }
        )
        
        logger.info(
            f"Crew execution complete: {len(task_outputs)} tasks succeeded"
        )
        
        return crew_output
    
    def _build_task_context(
        self,
        task: Task,
        previous_outputs: list[TaskOutput]
    ) -> dict[str, Any]:
        """Build context from tasks specified in task.config.context.
        
        This follows CrewAI's pattern where tasks can specify which
        previous tasks' outputs they need as context.
        
        Args:
            task: Task to build context for
            previous_outputs: List of outputs from previously executed tasks
            
        Returns:
            Dictionary with outputs from specified context tasks
            
        Example:
            >>> # task2.config.context = ["task1"]
            >>> context = crew._build_task_context(task2, [output1])
            >>> context["task1"]
            "Output from task 1..."
        """
        context: dict[str, Any] = {}
        
        if not task.config.context:
            return context
        
        # Find outputs for tasks in context list
        for task_id in task.config.context:
            for output in previous_outputs:
                if output.task_id == task_id:
                    context[task_id] = output.raw_output
                    if output.json_output:
                        context[f"{task_id}_json"] = output.json_output
                    break
            else:
                # Task not found in previous outputs
                logger.warning(
                    f"Task {task.config.id} requires context from '{task_id}' "
                    f"but it hasn't been executed yet"
                )
        
        return context
    
    def _build_context_string(self, context: dict[str, Any]) -> str | None:
        """Build context string from context dictionary.
        
        Converts context dict into a formatted string to pass to agent.
        
        Args:
            context: Context dictionary from previous tasks
            
        Returns:
            Formatted context string or None if no context
            
        Example:
            >>> context = {"task1": "Result 1", "task1_json": {...}}
            >>> crew._build_context_string(context)
            "task1: Result 1"
        """
        if not context:
            return None
        
        parts = []
        for key, value in context.items():
            # Skip _json suffixed keys (already included in raw)
            if key.endswith("_json"):
                continue
            
            parts.append(f"{key}: {value}")
        
        return "\n\n".join(parts) if parts else None

