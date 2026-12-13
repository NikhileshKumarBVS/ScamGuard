import json
import re
from pydantic import BaseModel, Field, ValidationError
from typing import List

class ScamDetectionOutput(BaseModel):
    label: str = Field(..., description="Scam | Not Scam | Uncertain")
    reasoning: str = Field(..., description="Step-by-step analysis of why the label was assigned")
    intent: str = Field(..., description="Short description of the user's intent")
    risk_factors: List[str] = Field(..., description="List of red flags identified in the message")

def validate_output(response: dict) -> ScamDetectionOutput:
    """
    Validate and return structured ScamDetectionOutput model.
    
    Args:
        llm_response: Dictionary containing the LLM response data
        
    Returns:
        Validated ScamDetectionOutput instance
        
    Raises:
        ValueError: If validation fails with details about what went wrong
    """
    try:
        return ScamDetectionOutput(**response)
    except ValidationError as e:
        raise ValueError(f"LLM output failed schema validation: {str(e)}")


class OutputParser:
    """Turns the LLM's raw text response into a validated result dict."""

    def parse_llm_output(self, raw_response: str) -> dict:
        """Extract the JSON object from the response and validate it."""
        text = raw_response.strip()
        # Strip markdown code fences such as ```json ... ```
        fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
        if fenced:
            text = fenced.group(1).strip()
        # Fall back to the outermost {...} if there is surrounding prose
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("LLM response contains no JSON object")
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM response is not valid JSON: {e}")
        return validate_output(data).model_dump()
