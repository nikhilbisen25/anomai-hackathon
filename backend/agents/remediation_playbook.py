"""What Agent_04 would actually DO, broken into reviewable steps.

Agent_03 hands Agent_04 a single `primary_action` string -- "Audit GTM Tag
Fire-Once Rule" -- and Agent_04 dispatches it as one atomic act. That is fine
for autopilot, but it gives a human nothing to review: you cannot approve
"audit the tag rule" any more meaningfully than you can approve "fix it".

This module expands each action into the ordered steps an operator would
recognise, and classifies every step by what it touches:

    READ   inspects a system and changes nothing. Pre-approved, because
           approving a read adds friction without adding control.
    WRITE  mutates a live system -- pauses spend, publishes a container
           version, pushes a firewall rule. Always requires an explicit tick.

A step also records whether it can be undone and how, because "reversible" is
the question an operator actually asks before ticking the box.

The catalogue is keyed on the diagnostic `category` emitted by Agent_03
(backend/agents/orchestrator.py), with a fallback keyed on the action string so
a category this module has not seen yet still yields a reviewable plan rather
than an empty one.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

READ = "READ"
WRITE = "WRITE"

# Categories emitted by Agent_03.
CATEGORY_OUTAGE = "LANDING_PAGE_OR_GATEWAY_OUTAGE"
CATEGORY_BOT_FARM = "BOT_FARM_TRAFFIC"
CATEGORY_GTM_LOOP = "GTM_TAG_LOOP"
CATEGORY_CPA = "CPA_ESCALATION"
CATEGORY_OUTLIER = "STATISTICAL_OUTLIER"


def _step(
    ordinal: int,
    title: str,
    system: str,
    effect: str,
    detail: str,
    rollback: Optional[str] = None,
    est_seconds: int = 5,
) -> Dict[str, Any]:
    """One reviewable step.

    `requires_approval` is derived from `effect`, never passed in: a WRITE that
    could be marked as not needing approval is the whole failure mode this
    module exists to prevent.
    """
    return {
        "ordinal": ordinal,
        "title": title,
        "system": system,
        "effect": effect,
        "detail": detail,
        "requires_approval": effect == WRITE,
        "reversible": rollback is not None,
        "rollback": rollback,
        "est_seconds": est_seconds,
    }


# --- The playbooks ---------------------------------------------------------

PLAYBOOKS: Dict[str, List[Dict[str, Any]]] = {
    # The pixel-loop case the storefront demonstrates: analytics are lying,
    # shoppers are fine. Nothing here should touch spend.
    CATEGORY_GTM_LOOP: [
        _step(1, "Read the live GTM container", "Google Tag Manager", READ,
              "Fetch the published container version and list every tag bound to the "
              "purchase event.", est_seconds=4),
        _step(2, "Identify tags firing more than once per purchase", "Google Tag Manager", READ,
              "Correlate container triggers against the conversion timestamps in the last "
              "hour to name the duplicated tag rather than guessing.", est_seconds=6),
        _step(3, "Compare recorded conversions against order records", "GA4 / Orders", READ,
              "Establish the true duplication multiple, so the correction below is sized "
              "from evidence instead of from the alert.", est_seconds=8),
        _step(4, "Set the tag trigger to fire once per page", "Google Tag Manager", WRITE,
              "Change the offending tag's trigger to 'Once per page' in a new container "
              "workspace. No traffic is affected until the version is published.",
              rollback="Discard the workspace; the live container is untouched.", est_seconds=5),
        _step(5, "Publish the corrected container version", "Google Tag Manager", WRITE,
              "Publish the workspace so live traffic stops double-counting. Every visitor "
              "picks this up on their next page load.",
              rollback="Republish the previous container version from GTM history.",
              est_seconds=7),
        _step(6, "Deduplicate the conversions already recorded", "GA4 / Warehouse", WRITE,
              "Mark the duplicate conversion rows so reporting and bid automation stop "
              "reading the inflated figure.",
              rollback="Restore the marked rows from the pre-correction snapshot.",
              est_seconds=12),
        _step(7, "Verify one purchase produces one conversion", "GA4 / Orders", READ,
              "Watch the next conversions land and confirm the multiple is back to 1.0.",
              est_seconds=10),
    ],

    # Checkout is returning 500. Spend is burning against a broken funnel, so
    # the first WRITE stops the bleeding before anything is diagnosed further.
    CATEGORY_OUTAGE: [
        _step(1, "Confirm the destination is actually failing", "Synthetic Monitor", READ,
              "Request the checkout URL directly and record the status code, so the pause "
              "below is justified by a response and not by a metric.", est_seconds=4),
        _step(2, "Read current spend rate and conversion count", "Ads Platform", READ,
              "Quantify the burn against a funnel that cannot convert.", est_seconds=3),
        _step(3, "Pause the campaign ad budget", "Ads Platform", WRITE,
              "Stop spend immediately. This is the step that saves the money; everything "
              "after it is diagnosis.",
              rollback="Resume the campaign; the daily budget is unchanged.", est_seconds=6),
        _step(4, "Check the payment gateway's own status", "Payment Gateway", READ,
              "Distinguish our outage from the processor's, which changes who fixes it.",
              est_seconds=5),
        _step(5, "Open an incident with the checkout owner", "Incident Tracker", WRITE,
              "File the incident with the evidence gathered above attached.",
              rollback="Close the incident as filed in error.", est_seconds=8),
        _step(6, "Re-test checkout and resume spend when it passes", "Synthetic Monitor", READ,
              "Hold the pause until a synthetic purchase succeeds twice in a row.",
              est_seconds=15),
    ],

    # Bot flood. The shield goes up first; the refund claim is paperwork.
    CATEGORY_BOT_FARM: [
        _step(1, "Profile the incoming traffic", "Edge / CDN Logs", READ,
              "Group the last hour of requests by ASN, user agent and IP to establish "
              "whether this is one source or many.", est_seconds=6),
        _step(2, "Confirm the traffic does not convert", "Ads Platform", READ,
              "Bot traffic that converts is a measurement problem, not a fraud problem, "
              "and would need a different response.", est_seconds=4),
        _step(3, "Deploy the bot shield rule", "Edge / WAF", WRITE,
              "Apply a challenge to the identified ASN so real shoppers queue behind "
              "nothing while automated traffic is filtered.",
              rollback="Delete the WAF rule; traffic returns to unfiltered within a minute.",
              est_seconds=9),
        _step(4, "Blacklist the publisher placement", "Ads Platform", WRITE,
              "Stop paying for the placement that sourced the traffic.",
              rollback="Remove the placement exclusion.", est_seconds=6),
        _step(5, "File the ad platform refund claim", "Ads Platform", WRITE,
              "Submit the invalid-traffic claim with the log evidence from step 1.",
              rollback="Withdraw the claim before the platform reviews it.", est_seconds=11),
        _step(6, "Confirm legitimate traffic is unaffected", "Edge / CDN Logs", READ,
              "Check that the challenge rate for known-good sources stayed flat.",
              est_seconds=8),
    ],

    # CPA escalation. Bids are money, so every adjustment is a WRITE.
    CATEGORY_CPA: [
        _step(1, "Read the current bid strategy and CPA target", "Ads Platform", READ,
              "Record what the campaign is set to before changing it.", est_seconds=3),
        _step(2, "Break the escalation down by audience segment", "Ads Platform", READ,
              "Identify whether the spike is campaign-wide or concentrated in a few "
              "segments, which decides between a bid cut and an exclusion.", est_seconds=7),
        _step(3, "Lower the target CPA and apply CPC caps", "Ads Platform", WRITE,
              "Bring the unit cost back toward baseline without pausing delivery.",
              rollback="Restore the target CPA and caps recorded in step 1.", est_seconds=6),
        _step(4, "Exclude the lowest-ROAS segments", "Ads Platform", WRITE,
              "Stop serving to the segments identified in step 2.",
              rollback="Remove the segment exclusions.", est_seconds=5),
        _step(5, "Hold and re-measure for one optimisation window", "Ads Platform", READ,
              "Bid changes need a window before the result means anything.",
              est_seconds=20),
    ],

    # The catch-all outlier. Deliberately has no WRITE step: the diagnostic
    # says "monitor", so a plan that proposed a change would be overreach.
    CATEGORY_OUTLIER: [
        _step(1, "Re-run the anomaly model on the latest window", "Anomaly Engine", READ,
              "Confirm the outlier persists rather than being a single noisy tick.",
              est_seconds=6),
        _step(2, "Inspect audience targeting parameters", "Ads Platform", READ,
              "Check whether a targeting change explains the metric combination.",
              est_seconds=5),
        _step(3, "Watch the campaign for 24 hours", "Anomaly Engine", READ,
              "Keep the record on the watchlist; escalate only if it recurs.",
              est_seconds=10),
    ],
}

# Fallback when the diagnostic carries an action this module has no category
# for. Keyed on a distinctive substring of the action string, lowercased.
ACTION_FALLBACKS: Dict[str, str] = {
    "gtm": CATEGORY_GTM_LOOP,
    "pixel": CATEGORY_GTM_LOOP,
    "pause campaign": CATEGORY_OUTAGE,
    "bot shield": CATEGORY_BOT_FARM,
    "ip block": CATEGORY_BOT_FARM,
    "cpa": CATEGORY_CPA,
    "bid": CATEGORY_CPA,
    "monitor": CATEGORY_OUTLIER,
}


# The simulator recognises four action codes (backend/simulator/engine.py,
# CampaignSimulator.remediate); anything else falls through to a "custom policy"
# that clears the incident but sets no remediation state. Mapping the playbook
# to real codes is what makes a completed plan show up as a mitigation rather
# than as an unlabelled custom action.
#
# CATEGORY_OUTLIER maps to None deliberately: its playbook is entirely
# read-only, so a plan built from it can never complete a mutating step and has
# nothing to report to the simulator.
ACTION_CODES: Dict[str, Optional[str]] = {
    CATEGORY_OUTAGE: "PAUSE_BUDGET",
    CATEGORY_BOT_FARM: "ENABLE_BOT_SHIELD",
    CATEGORY_GTM_LOOP: "AUDIT_GTM_PIXEL",
    CATEGORY_CPA: "LOWER_BIDS",
    CATEGORY_OUTLIER: None,
}


def action_code_for(category: str) -> Optional[str]:
    """The simulator action code a completed plan for this category applies."""
    return ACTION_CODES.get(category)


def resolve_category(category: Optional[str], action: Optional[str]) -> str:
    """Pick the playbook for a diagnostic.

    Category wins when it is one we know. Otherwise the action string is
    matched against ACTION_FALLBACKS, and failing that the outlier playbook is
    used -- it is entirely read-only, which is the safe thing to fall back to.
    """
    if category and category.upper() in PLAYBOOKS:
        return category.upper()

    haystack = (action or "").lower()
    for needle, mapped in ACTION_FALLBACKS.items():
        if needle in haystack:
            return mapped

    return CATEGORY_OUTLIER


def steps_for(category: Optional[str], action: Optional[str] = None) -> List[Dict[str, Any]]:
    """The ordered steps for a diagnostic, as fresh dicts the caller may mutate."""
    resolved = resolve_category(category, action)
    return [dict(step) for step in PLAYBOOKS[resolved]]
