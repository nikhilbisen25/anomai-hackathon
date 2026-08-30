from pydantic import BaseModel
from typing import Optional, Any, Dict, List

class OrchestrateRequest(BaseModel):
    dataset: str = "campaign_data.csv"
    contamination: float = 0.15
    use_bqml: bool = False

class ExecuteActionRequest(BaseModel):
    id: Any
    action: str
    # Optional, and only read when REMEDIATION_PLAN_GATE_ENABLED is on: hybrid
    # mode stages a plan when the money at stake clears the burn threshold, and
    # `category` picks the playbook (backend/agents/remediation_playbook.py).
    financial_risk_usd: Optional[float] = None
    category: Optional[str] = None

class RunCustomQueryRequest(BaseModel):
    sql: str

class MockInjectRequest(BaseModel):
    scenario: str = "NONE"

class MockRemediateRequest(BaseModel):
    action_code: str = "PAUSE_BUDGET"
    triggered_by: str = "USER_CLICK"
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
