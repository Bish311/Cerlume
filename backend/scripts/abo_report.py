from dataclasses import dataclass, field


@dataclass
class ImportReport:
    imported: int = 0
    skipped: int = 0
    failed: list[str] = field(default_factory=list[str])
    not_attempted: list[str] = field(default_factory=list[str])
    rejected: list[str] = field(default_factory=list[str])
