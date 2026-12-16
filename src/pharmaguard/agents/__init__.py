"""Agents package — master §4.

Seven narrow-responsibility agents + typed contracts (master §4, §7).
Exports for tests and orchestration; the orchestration layer
(master §3.2/§5) is Phase 6.
"""

from .base import Agent
from .document_analysis import (
    DocumentAnalysisAgent,
    DocumentAnalysisInput,
    DocumentAnalysisOutput,
    DocumentObservation,
)
from .historical_investigation import (
    HistoricalComparisonContract,
    HistoricalIncidentRecord,
    HistoricalInvestigationAgent,
    HistoricalInvestigationInput,
)
from .report import ReportContract, ReportGenerationAgent, ReportGenerationInput
from .root_cause import (
    RootCauseAnalysisAgent,
    RootCauseAnalysisInput,
    RootCauseHypothesesContract,
)
from .capa import CAPARecommendationAgent, CAPARecommendationContract, CAPARecommendationInput
from .sop_consistency import SOPConsistencyAgent, SOPConsistencyContract, SOPConsistencyInput
from .timeline import TimelineContract, TimelineReconstructionAgent, TimelineReconstructionInput

__all__ = [
    "Agent",
    "CAPARecommendationAgent",
    "CAPARecommendationContract",
    "CAPARecommendationInput",
    "DocumentAnalysisAgent",
    "DocumentAnalysisInput",
    "DocumentAnalysisOutput",
    "DocumentObservation",
    "HistoricalComparisonContract",
    "HistoricalIncidentRecord",
    "HistoricalInvestigationAgent",
    "HistoricalInvestigationInput",
    "ReportContract",
    "ReportGenerationAgent",
    "ReportGenerationInput",
    "RootCauseAnalysisAgent",
    "RootCauseAnalysisInput",
    "RootCauseHypothesesContract",
    "SOPConsistencyAgent",
    "SOPConsistencyContract",
    "SOPConsistencyInput",
    "TimelineContract",
    "TimelineReconstructionAgent",
    "TimelineReconstructionInput",
]
