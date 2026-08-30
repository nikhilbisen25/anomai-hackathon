"""Staged remediation plans for Agent_04.

The default path executes a remediation as one atomic click: the operator sees
an action name, presses a button, and a receipt appears. That is fine for a
budget pause and wrong for anything that touches a live tag container, because
the operator cannot see what the agent is about to do until it is done.

This module breaks each action code into the discrete steps the agent would
take, so the steps can be shown, individually approved, and then run in order.

Three rules shape the catalogue:

  * Reads and computations are free. Writes are not. Only writes name an
    external system and the scope they would need.
  * Anything with a wide blast radius (publishing a container version, pausing
    delivery, promoting a WAF rule from log-only to block) is optional and
    starts unticked. The operator opts in; they do not opt out.
  * Every plan ends by writing the audit receipt, and that step cannot be
    declined -- an action that happened but was not recorded is worse than one
    that did not happen.

NOTHING HERE CALLS AN EXTERNAL API. This build has no ad-platform, tag-manager
or WAF integration, and the project's working rules are explicit that removed
integrations must not be re-implied. Every write step therefore carries
`simulated: True`, and the surface that renders it is expected to say so. The
`system` and `scope` fields describe what a real integration *would* require;
they are documentation of an interface, not evidence of one.

Gated by ANOMAI_APPROVAL_FLOW_ENABLED, default off. With the flag unset the
API does not expose any of this and the one-click path is untouched.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Sequence

TRUE_VALUES = {"1", "true", "yes", "on"}


def approval_flow_enabled() -> bool:
    """Whether the staged-approval path is available. Default: no."""
    return os.environ.get("ANOMAI_APPROVAL_FLOW_ENABLED", "").strip().lower() in TRUE_VALUES


def _step(
    id: str,
    title: str,
    detail: str,
    kind: str,
    *,
    system: Optional[str] = None,
    scope: Optional[str] = None,
    risk: str = "none",
    reversible: bool = True,
    required: bool = False,
    default_approved: bool = True,
    duration_ms: int = 400,
) -> Dict[str, Any]:
    """One line of a plan.

    `required`  -- cannot be declined; execute_plan refuses without it.
    `default_approved` -- whether the checkbox starts ticked. Forced to False
                   for high-risk steps so a wide-blast-radius action is always
                   a deliberate choice rather than an inherited default.
    """
    if risk == "high":
        default_approved = False
    return {
        "id": id,
        "title": title,
        "detail": detail,
        "kind": kind,
        "system": system,
        "scope": scope,
        "risk": risk,
        "reversible": reversible,
        "required": required,
        "default_approved": default_approved,
        # Only a write could ever reach outside this process, so only a write
        # needs the disclaimer.
        "simulated": kind == "write",
        "duration_ms": duration_ms,
    }


_AUDIT_STEP = _step(
    "audit_receipt",
    "Write the signed audit receipt",
    "Records the incident, the evidence, every step approved and declined, and the "
    "approving actor. Hashes the record with SHA-256 and appends it to the governance "
    "ledger. Cannot be declined.",
    "compute",
    required=True,
    duration_ms=250,
)


def _gtm_plan() -> List[Dict[str, Any]]:
    """PIXEL_LOOP -- a purchase tag firing more than once per order."""
    return [
        _step(
            "read_container",
            "Read the live GTM container",
            "Fetches the published container version and its tag, trigger and variable "
            "definitions. Read-only; changes nothing.",
            "read",
            system="Google Tag Manager",
            scope="tagmanager.readonly",
            required=True,
            duration_ms=700,
        ),
        _step(
            "diff_tags",
            "Diff purchase tags against the fire-once policy",
            "Compares every tag that emits a purchase event against the policy that says "
            "one order may produce exactly one conversion hit.",
            "compute",
            duration_ms=350,
        ),
        _step(
            "locate_duplicate_trigger",
            "Identify the trigger causing the repeat fire",
            "Isolates the specific trigger — typically a History Change or All Pages "
            "trigger left on the purchase tag — responsible for the duplicate hits.",
            "compute",
            duration_ms=400,
        ),
        _step(
            "create_version",
            "Create a new container version with a fire-once trigger",
            "Builds a draft version that adds a once-per-event firing limit to the purchase "
            "tag. Creates a draft only — nothing is served to users at this step.",
            "write",
            system="Google Tag Manager",
            scope="tagmanager.edit.containers",
            risk="low",
            reversible=True,
            duration_ms=900,
        ),
        _step(
            "publish_version",
            "Publish the new version to the live container",
            "Promotes the draft to the live container. This is what real visitors execute. "
            "Reversible by republishing the previous version, but it takes effect immediately "
            "for every session on the site.",
            "write",
            system="Google Tag Manager",
            scope="tagmanager.publish",
            risk="high",
            reversible=True,
            duration_ms=1200,
        ),
        _step(
            "verify_dedup",
            "Re-check conversion counts over a 15-minute window",
            "Confirms reported conversions have fallen back to one per order and that the "
            "inflation has stopped.",
            "read",
            duration_ms=800,
        ),
        _AUDIT_STEP,
    ]


def _pause_budget_plan() -> List[Dict[str, Any]]:
    """500_OUTAGE -- spend continuing into a checkout that is returning errors."""
    return [
        _step(
            "read_campaign_state",
            "Read campaign and ad-group state",
            "Fetches current status, daily budget and bid strategy for the affected campaign.",
            "read",
            system="Google Ads",
            scope="adwords.readonly",
            required=True,
            duration_ms=600,
        ),
        _step(
            "snapshot_budget",
            "Snapshot current budget and bids for rollback",
            "Stores the pre-change configuration so the pause can be reversed exactly. "
            "Required — no write proceeds without a rollback point.",
            "read",
            required=True,
            duration_ms=300,
        ),
        _step(
            "pause_campaign",
            "Set campaign status to PAUSED",
            "Stops delivery entirely. Spend goes to zero, and so does every conversion the "
            "campaign would have produced while paused.",
            "write",
            system="Google Ads",
            scope="adwords",
            risk="high",
            reversible=True,
            duration_ms=1000,
        ),
        _step(
            "verify_spend_stopped",
            "Confirm no further spend accrues",
            "Watches the spend counter for 60 seconds to confirm the pause took effect "
            "upstream rather than only in local state.",
            "read",
            duration_ms=900,
        ),
        _step(
            "open_incident",
            "Open an incident ticket with the correlated evidence",
            "Files a ticket carrying the paid, CRM and web evidence for this window so the "
            "team fixing the checkout has the full picture.",
            "write",
            system="Incident tracker",
            scope="issues.write",
            risk="low",
            duration_ms=500,
        ),
        _AUDIT_STEP,
    ]


def _bot_shield_plan() -> List[Dict[str, Any]]:
    """BOT_FLOOD -- automated traffic crowding out real shoppers.

    Deliberately two-phase: deploy in log-only, watch what it would have caught,
    and only then promote to block. Blocking on a bad match takes real customers
    off the site, so it is the one step that must be ticked by hand.
    """
    return [
        _step(
            "read_waf_ruleset",
            "Read the current WAF ruleset",
            "Fetches active rules so the new one cannot collide with an existing block.",
            "read",
            system="Edge WAF",
            scope="waf.readonly",
            required=True,
            duration_ms=600,
        ),
        _step(
            "resolve_ranges",
            "Resolve the offending ASN and IP ranges",
            "Derives the source ranges from the web-analytics evidence for this window "
            "rather than from a static blocklist.",
            "compute",
            duration_ms=700,
        ),
        _step(
            "deploy_rule_log_only",
            "Deploy the rule in log-only mode",
            "Installs the match rule without enforcing it. Nothing is blocked; the rule "
            "only records what it would have caught.",
            "write",
            system="Edge WAF",
            scope="waf.rules.write",
            risk="low",
            reversible=True,
            duration_ms=800,
        ),
        _step(
            "observe_match_rate",
            "Observe two minutes of matches",
            "Checks that the rule is matching automated traffic and not real sessions "
            "before anything is enforced.",
            "read",
            duration_ms=1200,
        ),
        _step(
            "promote_rule_to_block",
            "Promote the rule from log-only to block",
            "Starts enforcing. Any real visitor matching the rule is turned away, so this "
            "is the step that can cost real orders if the match is wrong.",
            "write",
            system="Edge WAF",
            scope="waf.rules.write",
            risk="high",
            reversible=True,
            duration_ms=900,
        ),
        _AUDIT_STEP,
    ]


def _lower_bids_plan() -> List[Dict[str, Any]]:
    """CPA_SPIKE -- acquisition cost climbing past its ceiling."""
    return [
        _step(
            "read_bid_strategy",
            "Read the current bid strategy and CPA target",
            "Fetches the live bidding configuration for the affected ad groups.",
            "read",
            system="Google Ads",
            scope="adwords.readonly",
            required=True,
            duration_ms=600,
        ),
        _step(
            "compute_new_ceiling",
            "Compute the corrected CPA ceiling",
            "Derives a new ceiling from the observed spike and the campaign's target, rather "
            "than applying a flat percentage cut.",
            "compute",
            duration_ms=400,
        ),
        _step(
            "snapshot_bids",
            "Snapshot current bids for rollback",
            "Stores the pre-change bids so the ceiling can be lifted again exactly. Required.",
            "read",
            required=True,
            duration_ms=300,
        ),
        _step(
            "apply_cpa_ceiling",
            "Apply the new CPA ceiling",
            "Writes the corrected ceiling. Delivery narrows rather than stopping, so the "
            "campaign keeps running at a controlled cost.",
            "write",
            system="Google Ads",
            scope="adwords",
            risk="low",
            reversible=True,
            duration_ms=900,
        ),
        _step(
            "verify_delivery",
            "Confirm delivery has not collapsed",
            "Checks after five minutes that the ceiling reduced cost without throttling the "
            "campaign to zero impressions.",
            "read",
            duration_ms=1000,
        ),
        _AUDIT_STEP,
    ]


def _generic_plan(action_code: str) -> List[Dict[str, Any]]:
    """Fallback for an action code with no bespoke plan."""
    return [
        _step(
            "read_target_state",
            "Read the current state of the target",
            f"Fetches the configuration '{action_code}' would change, so the diff can be shown "
            "before anything is written.",
            "read",
            required=True,
            duration_ms=500,
        ),
        _step(
            "snapshot_for_rollback",
            "Snapshot the target for rollback",
            "Stores the pre-change state. Required — no write proceeds without a rollback point.",
            "read",
            required=True,
            duration_ms=300,
        ),
        _step(
            "apply_policy",
            f"Apply policy {action_code}",
            "Writes the change. Because this action code has no bespoke plan, the change is "
            "applied as a single step rather than staged.",
            "write",
            system="Target system",
            scope="write",
            risk="high",
            reversible=True,
            duration_ms=900,
        ),
        _AUDIT_STEP,
    ]


_PLANS = {
    "AUDIT_GTM_PIXEL": (
        "GTM fire-once tag deduplication",
        "The purchase tag is firing more than once per order, so reported conversions are "
        "inflated and every downstream cost metric is wrong. The fix is a container change, "
        "which is why it is staged rather than applied in one click.",
        _gtm_plan,
    ),
    "PAUSE_BUDGET": (
        "Emergency budget pause",
        "Spend is continuing into a checkout that is failing. Pausing stops the bleed, but it "
        "also stops every conversion the campaign would still have produced — so the pause "
        "itself is the step that needs a deliberate decision.",
        _pause_budget_plan,
    ),
    "ENABLE_BOT_SHIELD": (
        "Edge bot shield",
        "Automated traffic is crowding out real shoppers. The rule is deployed in log-only "
        "mode first and only enforced once its match rate has been checked, because blocking "
        "on a bad match turns real customers away.",
        _bot_shield_plan,
    ),
    "LOWER_BIDS": (
        "CPA ceiling enforcement",
        "Acquisition cost has climbed past its ceiling. Narrowing delivery is lower risk than "
        "pausing it, so the write here is reversible and low blast radius.",
        _lower_bids_plan,
    ),
}


def plan_for(action_code: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The staged plan for an action code.

    Unknown codes get a conservative generic plan rather than an error, so a new
    action code added elsewhere degrades to "show me the steps" instead of
    breaking the approval screen.
    """
    context = context or {}
    entry = _PLANS.get(action_code)
    generic = entry is None

    if generic:
        title = f"Staged execution: {action_code}"
        summary = (
            f"No bespoke plan is defined for '{action_code}', so the agent falls back to a "
            "read, a rollback snapshot and a single guarded write."
        )
        steps = _generic_plan(action_code)
    else:
        title, summary, builder = entry
        steps = builder()

    writes = [s for s in steps if s["kind"] == "write"]
    return {
        "action_code": action_code,
        "title": title,
        "summary": summary,
        "generic": generic,
        "campaign": context.get("campaign_id") or "CMP_0002",
        "incident": context.get("alert_id"),
        "steps": steps,
        "totals": {
            "steps": len(steps),
            "writes": len(writes),
            "high_risk": len([s for s in steps if s["risk"] == "high"]),
            "required": len([s for s in steps if s["required"]]),
            "estimated_ms": sum(s["duration_ms"] for s in steps),
        },
        # Repeated here so a client that renders only the header still shows it.
        "simulated_notice": (
            "Dry run. No outbound call is made to any ad platform, tag manager or WAF — "
            "this build has no such integration. Each write step shows the system and scope "
            "a real integration would require."
        ),
    }


def execute_plan(
    action_code: str,
    approved_step_ids: Sequence[str],
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run a plan against the operator's approved subset.

    Returns a trace covering *every* step in the plan, approved or not, so the
    receipt can record what was declined as well as what ran. Raises ValueError
    if an unknown step id is supplied, or if a required step was withheld.
    """
    plan = plan_for(action_code, context)
    known = {s["id"] for s in plan["steps"]}
    approved = list(dict.fromkeys(approved_step_ids))  # de-dupe, keep order

    unknown = [s for s in approved if s not in known]
    if unknown:
        raise ValueError(f"unknown step id(s) for {action_code}: {', '.join(sorted(unknown))}")

    withheld_required = [
        s["id"] for s in plan["steps"] if s["required"] and s["id"] not in approved
    ]
    if withheld_required:
        raise ValueError(
            f"required step(s) not approved: {', '.join(withheld_required)}"
        )

    trace: List[Dict[str, Any]] = []
    executed = declined = 0
    for step in plan["steps"]:
        if step["id"] in approved:
            executed += 1
            trace.append({
                **step,
                "outcome": "executed",
                "note": (
                    "Simulated — no outbound call was made."
                    if step["kind"] == "write"
                    else "Completed."
                ),
            })
        else:
            declined += 1
            trace.append({**step, "outcome": "skipped", "note": "Declined by the operator."})

    writes_run = [s for s in trace if s["outcome"] == "executed" and s["kind"] == "write"]
    return {
        "action_code": action_code,
        "title": plan["title"],
        "steps": trace,
        "executed": executed,
        "declined": declined,
        "writes_executed": len(writes_run),
        "high_risk_executed": len([s for s in writes_run if s["risk"] == "high"]),
        # A plan where the operator declined every write changed nothing outside
        # the ledger; the caller uses this to decide whether to move simulator
        # state or only record the review.
        "state_changing": bool(writes_run),
        "simulated_notice": plan["simulated_notice"],
    }
