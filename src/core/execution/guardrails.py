"""Guardrail validation for task outputs.

This module provides guardrail functionality following CrewAI's pattern.
Guardrails validate task outputs and return (success, result_or_error) tuples.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class GuardrailResult(BaseModel):
    """Result from guardrail execution.
    
    Standardizes the return format of guardrail validation.
    
    Attributes:
        success: Whether validation passed
        result: The validated/transformed result if successful
        error: Error message if validation failed
    """
    
    success: bool = Field(description="Whether the guardrail validation passed")
    result: Any | None = Field(
        default=None,
        description="The validated/transformed result if successful"
    )
    error: str | None = Field(
        default=None,
        description="Error message if validation failed"
    )
    
    @classmethod
    def from_tuple(cls, result: tuple[bool, Any | str]) -> GuardrailResult:
        """Create GuardrailResult from validation tuple.
        
        Args:
            result: Tuple of (success, data) where data is result or error message
            
        Returns:
            GuardrailResult instance
            
        Example:
            >>> guardrail_result = (True, {"entities": []})
            >>> result = GuardrailResult.from_tuple(guardrail_result)
            >>> result.success
            True
            >>> result.result
            {"entities": []}
        """
        success, data = result
        return cls(
            success=success,
            result=data if success else None,
            error=data if not success else None
        )


def execute_guardrail(
    output: str,
    guardrail: Callable[[str], tuple[bool, Any | str]],
    retry_count: int
) -> GuardrailResult:
    """Execute guardrail validation on output.
    
    Calls the guardrail function and wraps result in GuardrailResult.
    Guardrails must return (success: bool, result_or_error: Any).
    
    Args:
        output: Raw output string to validate
        guardrail: Validation function
        retry_count: Current retry attempt number
        
    Returns:
        GuardrailResult with validation status
        
    Example:
        >>> def validate_json(output: str) -> tuple[bool, Any | str]:
        ...     try:
        ...         data = json.loads(output)
        ...         return (True, data)
        ...     except json.JSONDecodeError as e:
        ...         return (False, f"Invalid JSON: {e}")
        >>> 
        >>> result = execute_guardrail('{"key": "value"}', validate_json, 0)
        >>> result.success
        True
    """
    try:
        # Execute guardrail
        validation_result = guardrail(output)
        
        # Convert to GuardrailResult
        result = GuardrailResult.from_tuple(validation_result)
        
        if result.success:
            logger.debug(f"Guardrail passed on attempt {retry_count + 1}")
        else:
            logger.warning(
                f"Guardrail failed on attempt {retry_count + 1}: {result.error}"
            )
        
        return result
        
    except Exception as e:
        logger.error(f"Guardrail execution error: {e}")
        return GuardrailResult(
            success=False,
            result=None,
            error=f"Guardrail execution error: {str(e)}"
        )


# Built-in guardrails

def validate_json_guardrail(output: str) -> tuple[bool, Any | str]:
    """Validate output is valid JSON.
    
    Args:
        output: String to validate
        
    Returns:
        (True, parsed_json) if valid, (False, error_message) otherwise
    """
    import json
    import re
    
    try:
        # Try direct parsing first
        data = json.loads(output)
        return (True, data)
    except json.JSONDecodeError:
        # Try extracting JSON from markdown code blocks
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', output, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return (True, data)
            except json.JSONDecodeError as e:
                return (False, f"Invalid JSON in code block: {str(e)}")
        
        return (False, "Output is not valid JSON and no JSON code block found")


def validate_non_empty_guardrail(output: str) -> tuple[bool, str]:
    """Validate output is not empty.
    
    Args:
        output: String to validate
        
    Returns:
        (True, output) if non-empty, (False, error_message) otherwise
    """
    if output.strip():
        return (True, output)
    return (False, "Output is empty or contains only whitespace")


def validate_min_length_guardrail(min_length: int) -> Callable[[str], tuple[bool, str]]:
    """Create a guardrail that validates minimum length.
    
    Args:
        min_length: Minimum required length
        
    Returns:
        Guardrail function
        
    Example:
        >>> validate_100_chars = validate_min_length_guardrail(100)
        >>> validate_100_chars("short")
        (False, "Output too short: 5 chars (minimum: 100)")
    """
    def guardrail(output: str) -> tuple[bool, str]:
        if len(output) >= min_length:
            return (True, output)
        return (False, f"Output too short: {len(output)} chars (minimum: {min_length})")
    
    return guardrail


def validate_contains_keywords_guardrail(
    keywords: list[str],
    case_sensitive: bool = False
) -> Callable[[str], tuple[bool, str]]:
    """Create a guardrail that validates presence of keywords.
    
    Args:
        keywords: List of required keywords
        case_sensitive: Whether to do case-sensitive matching
        
    Returns:
        Guardrail function
        
    Example:
        >>> sql_guardrail = validate_contains_keywords_guardrail(["CREATE TABLE", "PRIMARY KEY"])
        >>> sql_guardrail("CREATE TABLE users (id PRIMARY KEY)")
        (True, "CREATE TABLE users (id PRIMARY KEY)")
    """
    def guardrail(output: str) -> tuple[bool, str]:
        search_text = output if case_sensitive else output.upper()
        search_keywords = keywords if case_sensitive else [k.upper() for k in keywords]
        
        missing = [kw for kw in search_keywords if kw not in search_text]
        
        if not missing:
            return (True, output)
        
        return (False, f"Output missing required keywords: {', '.join(missing)}")
    
    return guardrail

