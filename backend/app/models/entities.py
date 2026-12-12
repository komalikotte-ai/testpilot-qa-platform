from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utc_now():
    return datetime.now(timezone.utc)


class TestSuite(Base):
    __tablename__ = "test_suites"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    cases: Mapped[list["TestCase"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan"
    )
    label_records: Mapped[list["TestSuiteLabel"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan", order_by="TestSuiteLabel.name"
    )
    archive_record: Mapped["TestSuiteArchive | None"] = relationship(
        back_populates="suite", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def labels(self) -> list[str]:
        return [record.name for record in self.label_records]

    @labels.setter
    def labels(self, values: list[str]) -> None:
        normalized = sorted({value.strip().lower() for value in values if value.strip()})
        self.label_records = [TestSuiteLabel(name=value) for value in normalized]


class TestSuiteArchive(Base):
    __tablename__ = "test_suite_archives"

    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), primary_key=True)
    archived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    reason: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    suite: Mapped["TestSuite"] = relationship(back_populates="archive_record")


class TestSuiteLabel(Base):
    __tablename__ = "test_suite_labels"
    __table_args__ = (UniqueConstraint("suite_id", "name", name="uq_test_suite_label_name"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    suite: Mapped["TestSuite"] = relationship(back_populates="label_records")


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    target_path: Mapped[str] = mapped_column(String(2048), nullable=False)
    expected_status: Mapped[int] = mapped_column(Integer, default=200)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    suite: Mapped["TestSuite"] = relationship(back_populates="cases")
    priority_record: Mapped["TestCasePriority | None"] = relationship(back_populates="case", uselist=False, cascade="all, delete-orphan")
    tag_records: Mapped[list["TestCaseTag"]] = relationship(back_populates="case", cascade="all, delete-orphan", order_by="TestCaseTag.name")

    @property
    def priority(self) -> str:
        return self.priority_record.priority if self.priority_record else "normal"

    @priority.setter
    def priority(self, value: str) -> None:
        if self.priority_record is None:
            self.priority_record = TestCasePriority(priority=value)
        else:
            self.priority_record.priority = value

    @property
    def tags(self) -> list[str]:
        return [record.name for record in self.tag_records]

    @tags.setter
    def tags(self, values: list[str]) -> None:
        normalized = sorted({value.strip().lower() for value in values if value.strip()})
        self.tag_records = [TestCaseTag(name=value) for value in normalized]


class TestCaseOwner(Base):
    __tablename__ = "test_case_owners"

    case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), primary_key=True)
    owner: Mapped[str] = mapped_column(String(80), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class TestCasePriority(Base):
    __tablename__ = "test_case_priorities"

    case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), primary_key=True)
    priority: Mapped[str] = mapped_column(String(12), nullable=False, default="normal")
    case: Mapped["TestCase"] = relationship(back_populates="priority_record")


class TestCaseTag(Base):
    __tablename__ = "test_case_tags"
    __table_args__ = (UniqueConstraint("case_id", "name", name="uq_test_case_tag_name"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    case: Mapped["TestCase"] = relationship(back_populates="tag_records")


class TestRun(Base):
    __tablename__ = "test_runs"
    __table_args__ = (
        Index("ix_test_runs_suite_started", "suite_id", "started_at"),
        Index("ix_test_runs_status_started", "status", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), index=True)
    target_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    total: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    results: Mapped[list["TestResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class TestResult(Base):
    __tablename__ = "test_results"
    __table_args__ = (
        Index("ix_test_results_case_run", "case_id", "run_id"),
        Index("ix_test_results_run_status", "run_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), index=True)
    case_id: Mapped[int] = mapped_column(Integer, nullable=False)
    case_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    actual_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expected_status: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    run: Mapped["TestRun"] = relationship(back_populates="results")


class TestRunNote(Base):
    __tablename__ = "test_run_notes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class TestAttempt(Base):
    __tablename__ = "test_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), index=True)
    case_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    actual_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
