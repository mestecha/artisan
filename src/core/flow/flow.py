"""Flow orchestration with decorator-based composition.

This module provides Flow functionality following CrewAI's patterns.
Flows use @start and @listen decorators to define execution order.
"""

from __future__ import annotations

import inspect
import logging
from typing import Any, Callable, Generic, TypeVar, get_type_hints

from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Type variable for flow state
T = TypeVar("T", bound=dict | BaseModel)


def start(condition: str | Callable | None = None):
    """Mark a method as a flow entry point.
    
    Decorator that designates a method as a starting point for flow execution.
    
    Args:
        condition: Optional condition for conditional start (future feature)
        
    Returns:
        Decorator function
        
    Example:
        >>> class MyFlow(Flow):
        ...     @start()
        ...     def begin(self):
        ...         self.state.step = 1
    """
    def decorator(func: Callable) -> Callable:
        func.__is_start_method__ = True
        func.__start_condition__ = condition
        return func
    return decorator


def listen(*triggers: Callable | str):
    """Mark a method to execute after specified methods.
    
    Decorator that creates a dependency on other flow methods.
    The decorated method will only execute after all trigger methods complete.
    
    Args:
        *triggers: Methods or method names this method depends on
        
    Returns:
        Decorator function
        
    Example:
        >>> class MyFlow(Flow):
        ...     @start()
        ...     def step1(self):
        ...         pass
        ...     
        ...     @listen(step1)
        ...     def step2(self):
        ...         pass  # Runs after step1
    """
    def decorator(func: Callable) -> Callable:
        trigger_names = []
        for trigger in triggers:
            if callable(trigger):
                trigger_names.append(trigger.__name__)
            else:
                trigger_names.append(trigger)
        func.__listen_to__ = trigger_names
        return func
    return decorator


class Flow(Generic[T]):
    """Base class for flows with state management.
    
    Flows orchestrate high-level workflows using decorated methods.
    They maintain state and execute methods in dependency order.
    
    Key Features:
    - State management (dict or Pydantic model)
    - Decorator-based method ordering (@start, @listen)
    - Automatic execution graph building
    - Topological sorting for correct order
    
    Example:
        >>> class WebFlow(Flow[WebState]):
        ...     @start()
        ...     def load_samples(self):
        ...         self.state.samples = {...}
        ...     
        ...     @listen(load_samples)
        ...     def execute_crew(self):
        ...         crew = Crew(...)
        ...         result = crew.kickoff(...)
        ...         self.state.result = result
    """
    
    def __init__(self, initial_state: T | None = None):
        """Initialize flow with optional initial state.
        
        Args:
            initial_state: Optional initial state (dict or Pydantic model)
        """
        # Determine state type from Generic parameter
        type_hints = get_type_hints(self.__class__)
        state_annotation = type_hints.get("state")
        
        # Initialize state
        if initial_state is not None:
            self.state = initial_state
        elif state_annotation and state_annotation != Any:
            # Try to instantiate from type hint
            origin = getattr(state_annotation, "__origin__", None)
            if origin is dict or state_annotation is dict:
                self.state = {}
            elif isinstance(state_annotation, type) and issubclass(state_annotation, BaseModel):
                self.state = state_annotation()
            else:
                self.state = {}
        else:
            self.state = {}
        
        # Execution tracking
        self._execution_order: list[str] = []
        self._method_results: dict[str, Any] = {}
        
        logger.debug(f"Initialized {self.__class__.__name__} with state type: {type(self.state).__name__}")
    
    def kickoff(self) -> T:
        """Execute the flow.
        
        Main entry point for flow execution:
        1. Discover methods with flow decorators
        2. Build execution graph
        3. Execute methods in topological order
        4. Return final state
        
        Returns:
            Final state after all methods execute
            
        Example:
            >>> flow = WebFlow(initial_state=WebState())
            >>> final_state = flow.kickoff()
            >>> print(final_state.completed)
        """
        logger.info(f"Starting flow: {self.__class__.__name__}")
        
        # Discover flow methods
        methods = self._discover_flow_methods()
        logger.debug(f"Discovered {len(methods)} flow methods")
        
        # Build execution order
        execution_plan = self._build_execution_plan(methods)
        logger.info(f"Execution plan: {' → '.join(execution_plan)}")
        
        # Execute in order
        for method_name in execution_plan:
            logger.info(f"Executing: {method_name}")
            method = methods[method_name]
            
            try:
                result = method()
                self._method_results[method_name] = result
                self._execution_order.append(method_name)
                logger.debug(f"Completed: {method_name}")
            except Exception as e:
                logger.error(f"Flow method {method_name} failed: {e}")
                raise
        
        logger.info(f"Flow {self.__class__.__name__} completed successfully")
        return self.state
    
    def _discover_flow_methods(self) -> dict[str, Callable]:
        """Find all methods with flow decorators.
        
        Returns:
            Dictionary mapping method names to method objects
        """
        methods = {}
        
        for name, method in inspect.getmembers(self, predicate=inspect.ismethod):
            # Skip private methods and built-ins
            if name.startswith("_"):
                continue
            
            # Check for flow decorators
            if hasattr(method, "__is_start_method__") or hasattr(method, "__listen_to__"):
                methods[name] = method
                logger.debug(f"Found flow method: {name}")
        
        return methods
    
    def _build_execution_plan(self, methods: dict[str, Callable]) -> list[str]:
        """Build execution order using topological sort.
        
        Creates a dependency graph and sorts methods to respect dependencies.
        
        Args:
            methods: Dictionary of flow methods
            
        Returns:
            List of method names in execution order
            
        Raises:
            ValueError: If no start method or circular dependencies
        """
        # Find start methods
        start_methods = [
            name for name, method in methods.items()
            if hasattr(method, "__is_start_method__")
        ]
        
        if not start_methods:
            raise ValueError(
                f"No start method found in {self.__class__.__name__}. "
                f"Use @start() decorator on at least one method."
            )
        
        logger.debug(f"Start methods: {start_methods}")
        
        # Build dependency graph
        graph: dict[str, list[str]] = {}
        for name, method in methods.items():
            if hasattr(method, "__listen_to__"):
                graph[name] = method.__listen_to__
            else:
                graph[name] = []
        
        logger.debug(f"Dependency graph: {graph}")
        
        # Topological sort
        visited = set()
        order = []
        
        def visit(node: str, path: set[str] | None = None):
            """Visit node and its dependencies."""
            if path is None:
                path = set()
            
            if node in path:
                raise ValueError(
                    f"Circular dependency detected: {' → '.join(path)} → {node}"
                )
            
            if node in visited:
                return
            
            visited.add(node)
            path.add(node)
            
            # Visit dependencies first
            for dep in graph.get(node, []):
                if dep in graph:
                    visit(dep, path.copy())
                else:
                    logger.warning(
                        f"Method {node} depends on {dep} which doesn't exist"
                    )
            
            order.append(node)
        
        # Start from start methods
        for start_method in start_methods:
            visit(start_method)
        
        # Visit remaining nodes
        for node in graph:
            if node not in visited:
                visit(node)
        
        return order


class FlowState(BaseModel):
    """Base model for flow states with unique ID.
    
    Example:
        >>> class WebFlowState(FlowState):
        ...     use_case: str = ""
        ...     entities: dict = {}
        ...     completed: bool = False
    """
    
    id: str = ""
    
    class Config:
        arbitrary_types_allowed = True

