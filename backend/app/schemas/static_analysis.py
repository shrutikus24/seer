from pydantic import BaseModel


class StaticAnalysisFinding(BaseModel):
    analyzer: str
    filename: str
    rule: str
    message: str
    line: int
    column: int
    end_line: int | None = None
    end_column: int | None = None


class StaticAnalysisResponse(BaseModel):
    analyzer: str
    status: str
    findings: list[StaticAnalysisFinding]
    total_findings: int
    error: str | None = None
