from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SuiteCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)


class SuiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class SuiteOut(BaseModel):
    id: int
    name: str
    description: str
    created_at: datetime
    case_count: int = 0
    model_config = ConfigDict(from_attributes=True)


class CaseCreate(BaseModel):
    suite_id: int
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    target_path: str = Field(min_length=1, max_length=2048)
    expected_status: int = Field(default=200, ge=100, le=599)

    @field_validator("target_path")
    @classmethod
    def validate_target_path(cls, value: str) -> str:
        if value.startswith(("http://", "https://")):
            raise ValueError("Use a path such as '/' or '/health', not a full URL.")
        if not value.startswith("/"):
            raise ValueError("Target path must start with '/'.")
        return value


class CaseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    target_path: str | None = Field(default=None, min_length=1, max_length=2048)
    expected_status: int | None = Field(default=None, ge=100, le=599)


class CaseOut(BaseModel):
    id: int
    suite_id: int
    name: str
    description: str
    target_path: str
    expected_status: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class RunCreate(BaseModel):
    target_url: str = Field(min_length=8, max_length=2048)

    @field_validator("target_url")
    @classmethod
    def validate_target_url(cls, value: str) -> str:
        from urllib.parse import urlparse
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Target URL must be a valid http:// or https:// URL.")
        return value.rstrip("/")


class ResultOut(BaseModel):
    id: int
    case_id: int
    case_name: str
    status: str
    actual_status: int | None
    expected_status: int
    duration_ms: int
    error_message: str


class RunOut(BaseModel):
    id: int
    suite_id: int
    target_url: str
    status: str
    total: int
    passed: int
    failed: int
    started_at: datetime
    results: list[ResultOut] = []



class CaseBulkCreate(BaseModel):
    cases: list[CaseCreate] = Field(min_length=1, max_length=100)



class CaseBulkDelete(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)

    @field_validator("ids")
    @classmethod
    def validate_unique_ids(cls, value: list[int]) -> list[int]:
        if any(item < 1 for item in value):
            raise ValueError("Case IDs must be positive integers.")
        if len(set(value)) != len(value):
            raise ValueError("Duplicate case IDs are not allowed.")
        return value


class SelectedRunCreate(RunCreate):
    case_ids: list[int] = Field(min_length=1, max_length=100)

    @field_validator("case_ids")
    @classmethod
    def validate_case_ids(cls, value: list[int]) -> list[int]:
        if any(case_id < 1 for case_id in value):
            raise ValueError("Case IDs must be positive integers.")
        if len(set(value)) != len(value):
            raise ValueError("Duplicate case IDs are not allowed.")
        return value


class RunBulkDelete(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)

    @field_validator("ids")
    @classmethod
    def validate_unique_run_ids(cls, value: list[int]) -> list[int]:
        if any(item < 1 for item in value):
            raise ValueError("Run IDs must be positive integers.")
        if len(set(value)) != len(value):
            raise ValueError("Duplicate run IDs are not allowed.")
        return value


class CaseTagsUpdate(BaseModel):
    """Replace the complete tag set for a test case."""

    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, values: list[str]) -> list[str]:
        normalized = []
        for raw in values:
            value = raw.strip().lower()
            if not value or len(value) > 40:
                raise ValueError("Tags must contain between 1 and 40 characters.")
            if not all(char.isalnum() or char in {"-", "_"} for char in value):
                raise ValueError("Tags may contain only letters, numbers, hyphens, and underscores.")
            if value not in normalized:
                normalized.append(value)
        return normalized



class RetryPolicyCreate(BaseModel):
    """Bounded retry configuration for failed cases in a previous run."""

    max_attempts: int = Field(default=3, ge=1, le=5)
    initial_delay_ms: int = Field(default=0, ge=0, le=5000)
    backoff_multiplier: float = Field(default=2.0, ge=1.0, le=3.0)



class QualityGatePolicyUpsert(BaseModel):
    minimum_pass_rate: float = Field(default=100.0, ge=0, le=100)
    maximum_failed_cases: int = Field(default=0, ge=0, le=10000)
    maximum_duration_ms: int | None = Field(default=None, ge=1, le=3600000)
    enabled: bool = True
