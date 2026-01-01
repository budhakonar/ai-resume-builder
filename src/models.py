from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field

QuestionKind = Literal["text", "yesno", "select", "multiselect"]


class QuizQuestion(BaseModel):
    """
    A single clarification quiz question.

    key: canonical key for storing answers in a flat dict, e.g. "contact.email"
    """
    id: str = Field(..., description="Stable identifier for this question")
    key: str = Field(..., description="Canonical key for storing the user's answer")
    prompt: str = Field(..., description="Question text shown to the user")
    kind: QuestionKind = Field(default="text", description="UI input type")
    options: Optional[List[str]] = Field(default=None, description="Options for select/multiselect")
    help: Optional[str] = Field(default=None, description="Helper text displayed under the prompt")
    required: bool = Field(default=True, description="Whether the user must answer before continuing")
