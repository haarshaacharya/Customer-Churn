from __future__ import annotations

from typing import Any


def generate_customer_playbooks(
    *,
    customer_features: dict[str, Any] | None,
    shap_drivers: list[dict[str, Any]] | None,
    risk_level: str,
    monthly_charges: float,
) -> list[dict[str, Any]]:
    """
    Generate explainable retention playbooks anchored strictly in observed customer
    features and SHAP churn drivers (never inventing missing attributes).
    """
    features = customer_features or {}
    drivers = shap_drivers or []
    positive_driver_names = [
        str(d.get("feature", ""))
        for d in drivers
        if float(d.get("shap_value", 0.0)) > 0
    ]
    driver_blob = " ".join(positive_driver_names).lower()

    playbooks: list[dict[str, Any]] = []

    def _get_ci(key: str) -> Any:
        for k, v in features.items():
            if k.lower() == key.lower():
                return v
        return None

    contract = _get_ci("Contract")
    tenure = _get_ci("tenure") or _get_ci("Tenure")
    payment_method = _get_ci("PaymentMethod")
    tech_support = _get_ci("TechSupport")
    online_security = _get_ci("OnlineSecurity")
    internet_service = _get_ci("InternetService")
    is_active = _get_ci("IsActiveMember")
    num_products = _get_ci("NumOfProducts")

    # 1. Contract Commitment Playbook
    if (isinstance(contract, str) and "month" in contract.lower()) or "contract" in driver_blob:
        playbooks.append({
            "playbook_id": "contract_lock_in",
            "title": "Annual Contract Migration Incentive",
            "category": "Contract & Commitment",
            "priority": "high" if risk_level == "high" else "medium",
            "trigger_evidence": f"Contract='{contract}'" if contract else "Contract type increases SHAP churn risk",
            "recommended_action": "Offer a 10–15% loyalty discount or price-lock guarantee for upgrading from Month-to-Month to a 1-Year or 2-Year agreement.",
        })

    # 2. High Monthly Charges / Pricing Pressure
    if monthly_charges >= 70.0 or "monthly charges" in driver_blob or "balance" in driver_blob:
        playbooks.append({
            "playbook_id": "pricing_value_review",
            "title": "Billing Optimization & Right-Sizing Review",
            "category": "Pricing & Value",
            "priority": "high" if monthly_charges >= 85.0 else "medium",
            "trigger_evidence": f"Observed Monthly Charges = {monthly_charges:.2f}" if monthly_charges > 0 else "Pricing factor drives churn risk",
            "recommended_action": "Conduct a proactive plan audit to eliminate unused add-ons or bundle existing services at a predictable monthly rate.",
        })

    # 3. Early Tenure Onboarding
    try:
        tenure_num = float(tenure) if tenure is not None else None
    except (TypeError, ValueError):
        tenure_num = None
    if (tenure_num is not None and tenure_num <= 12) or "tenure" in driver_blob:
        playbooks.append({
            "playbook_id": "early_tenure_onboarding",
            "title": "90-Day High-Touch Onboarding Check-In",
            "category": "Customer Engagement",
            "priority": "high" if (tenure_num is not None and tenure_num <= 6) else "medium",
            "trigger_evidence": f"Observed Tenure = {int(tenure_num)} months" if tenure_num is not None else "Customer Tenure increases SHAP churn risk",
            "recommended_action": "Schedule a customer success check-in to confirm smooth activation, review feature adoption, and resolve early friction.",
        })

    # 4. Payment Method Friction
    if (isinstance(payment_method, str) and "electronic check" in payment_method.lower()) or "payment method" in driver_blob:
        playbooks.append({
            "playbook_id": "autopay_migration",
            "title": "Automatic Payment Enrollment Campaign",
            "category": "Payment Reliability",
            "priority": "medium",
            "trigger_evidence": f"PaymentMethod='{payment_method}'" if payment_method else "Payment Method increases SHAP churn risk",
            "recommended_action": "Encourage switching from manual Electronic Check to automatic bank transfer or card billing with a one-time bill credit.",
        })

    # 5. Service / Support Gaps (Telco)
    missing_protection = []
    if isinstance(tech_support, str) and tech_support.lower() == "no":
        missing_protection.append("TechSupport='No'")
    if isinstance(online_security, str) and online_security.lower() == "no":
        missing_protection.append("OnlineSecurity='No'")
    if missing_protection or "technical support" in driver_blob or "online security" in driver_blob or (isinstance(internet_service, str) and "fiber" in internet_service.lower()):
        ev_parts = missing_protection + ([f"InternetService='{internet_service}'"] if internet_service else [])
        playbooks.append({
            "playbook_id": "service_protection_bundle",
            "title": "Support & Security Value Bundle",
            "category": "Service Quality",
            "priority": "medium",
            "trigger_evidence": ", ".join(ev_parts) if ev_parts else "Service/support features increase SHAP risk",
            "recommended_action": "Provide a complimentary 60-day trial of Technical Support / Online Security and verify service quality or bandwidth stability.",
        })

    # 6. Bank Engagement / Product Depth
    if (is_active in (0, "0", False, "No")) or (num_products is not None and str(num_products) in {"1", "3", "4"}):
        playbooks.append({
            "playbook_id": "banking_engagement_outreach",
            "title": "Relationship Manager Re-Engagement",
            "category": "Engagement & Cross-Sell",
            "priority": "high" if risk_level == "high" else "medium",
            "trigger_evidence": f"IsActiveMember={is_active}, NumOfProducts={num_products}",
            "recommended_action": "Assign relationship outreach to review account utilization, simplify product fees, and re-activate digital banking engagement.",
        })

    if not playbooks:
        top_text = ", ".join(positive_driver_names[:3]) if positive_driver_names else "overall risk score"
        playbooks.append({
            "playbook_id": "proactive_retention_outreach",
            "title": "Targeted Account Manager Outreach",
            "category": "General Retention",
            "priority": "high" if risk_level == "high" else "low",
            "trigger_evidence": f"Top risk signals: {top_text}",
            "recommended_action": "Reach out with a brief satisfaction check-in and tailored account review before the next renewal cycle.",
        })

    return playbooks
