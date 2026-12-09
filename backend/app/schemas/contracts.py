from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator


class SuiteCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    labels: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("labels")
    @classmethod
    def validate_labels(cls, values: list[str]) -> list[str]:
        normalized = sorted({value.strip().lower() for value in values if value.strip()})
        if any(len(value) > 40 for value in normalized):
            raise ValueError("Each suite label must be 40 characters or fewer.")
        return normalized


class SuiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    labels: list[str] | None = Field(default=None, max_length=10)

    @field_validator("labels")
    @classmethod
    def validate_update_labels(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        normalized = sorted({value.strip().lower() for value in values if value.strip()})
        if any(len(value) > 40 for value in normalized):
            raise ValueError("Each suite label must be 40 characters or fewer.")
        return normalized


class SuiteOut(BaseModel):
    id: int
    name: str
    description: str
    created_at: datetime
    case_count: int = 0
    labels: list[str] = Field(default_factory=list)
    archived: bool = False
    archived_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class CaseOwnerUpdate(BaseModel):
    owner: str = Field(min_length=1, max_length=80)

    @field_validator("owner")
    @classmethod
    def normalize_owner(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Owner cannot be blank.")
        return value


class CaseCreate(BaseModel):
    suite_id: int
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    target_path: str = Field(min_length=1, max_length=2048)
    expected_status: int = Field(default=200, ge=100, le=599)
    priority: str = Field(default="normal", pattern="^(critical|high|normal|low)$")
    tags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, values: list[str]) -> list[str]:
        normalized = sorted({value.strip().lower() for value in values if value.strip()})
        if any(len(value) > 40 for value in normalized):
            raise ValueError("Each tag must be 40 characters or fewer.")
        return normalized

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
    priority: str | None = Field(default=None, pattern="^(critical|high|normal|low)$")
    tags: list[str] | None = Field(default=None, max_length=20)


    @field_validator("tags")
    @classmethod
    def validate_update_tags(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        normalized = sorted({value.strip().lower() for value in values if value.strip()})
        if any(len(value) > 40 for value in normalized):
            raise ValueError("Each tag must be 40 characters or fewer.")
        return normalized


class CaseOut(BaseModel):
    id: int
    suite_id: int
    name: str
    description: str
    target_path: str
    expected_status: int
    priority: str = "normal"
    tags: list[str] = Field(default_factory=list)
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class RunNoteCreate(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    author: str = Field(default="", max_length=80)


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
