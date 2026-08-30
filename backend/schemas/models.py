from pydantic import BaseModel
from typing import Optional, Any, Dict, List

class OrchestrateRequest(BaseModel):
    dataset: str = "campaign_data.csv"
    contamination: float = 0.15
    use_bqml: bool = False

class ExecuteActionRequest(BaseModel):
    id: Any
    action: str

class RunCustomQueryRequest(BaseModel):
    sql: str

class MockInjectRequest(BaseModel):
    scenario: str = "NONE"

class MockRemediateRequest(BaseModel):
    action_code: str = "PAUSE_BUDGET"
    triggered_by: str = "USER_CLICK"
    alert_id: Optional[str] = None
    campaign_id: Optional[str] = None

class StagedRemediateRequest(BaseModel):
    """An operator-reviewed remediation: which plan, and which steps they approved."""
    action_code: str = "PAUSE_BUDGET"
    approved_steps: List[str] = []
    triggered_by: str = "USER_OPERATOR_REVIEWED"
    alert_id: Optional[str] = None
    campaign_id: Optional[str] = None


class SwitchAccountRequest(BaseModel):
    account: str = "Nike"

class MockToggleAutoRequest(BaseModel):
    enabled: Optional[bool] = None

class GuardrailsSettingsRequest(BaseModel):
    execution_mode: Optional[str] = "hybrid"  # autopilot | hybrid | manual
    burn_threshold: Optional[float] = 500.0
    auto_pause_500: Optional[bool] = True
    quarantine_proxy: Optional[bool] = True
    cpa_ceiling_cap: Optional[bool] = True
