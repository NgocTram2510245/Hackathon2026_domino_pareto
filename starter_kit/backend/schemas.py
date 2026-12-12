from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DemoRecord(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    score: float = Field(ge=0, le=100)


class AnalysisContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str = Field(min_length=1)
    reasons: list[str] = Field(min_length=1)
    recommendation: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class AnalysisResult(AnalysisContent):
    source: Literal["fallback", "gemini"]
