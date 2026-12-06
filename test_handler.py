import pytest
from decimal import Decimal
from handler import execute_action, handle_webhook

@pytest.fixture
def base_payload():
    return {
        "ad_account_id": "act_1234567890",
        "start_date": "2024-11-01",
        "end_date": "2024-11-30",
        "conversion_value": 45230.75,
        "currency": "USD",
        "budget_alert_threshold": 0.85,
        "include_inactive_sets": False
    }

@pytest.fixture
def tenant_ctx():
    return {"access_token": "test_token_abc_123"}

def test_fetch_ad_spend_invariants(base_payload, tenant_ctx):
    """Verifies fetch_ad_spend returns expected structure and default numeric values."""
    result = execute_action("fetch_ad_spend", base_payload, tenant_ctx)
    
    assert result["action"] == "fetch_ad_spend"
    assert "timestamp" in result
    assert result["spend"] == 1234.56
    assert result["conversions"] == 78
    assert isinstance(result["spend"], float)

def test_compute_roas_logic(base_payload, tenant_ctx):
    """Verifies ROAS, CPA, and fee breakdown calculations."""
    payload = {**base_payload, "spend": 5000.0}
    result = execute_action("compute_roas", payload, tenant_ctx)
    
    # ROAS = 45230.75 / 5000 = 9.04615 -> 9.05
    assert result["roas"] == 9.05
    # CPA = 5000 / 45230.75 = 0.1105... -> 0.11
    assert result["cpa"] == 0.11
    # Profit = 45230.75 - 5000 = 40230.75
    assert result["profit"] == 40230.75
    assert "fee_breakdown" in result
    assert result["fee_breakdown"]["platform_fee"] == 2261.54

def test_alert_budget_overrun_logic():
    """Verifies budget overrun detection with threshold logic."""
    payload = {"budget": 1000.0, "spend": 900.0, "budget_alert_threshold": 0.8}
    # Limit = 1000 * 0.8 = 800.0. Spend 900 > 800, so overrun = True
    result = execute_action("alert_budget_overrun", payload, {})
    
    assert result["overrun"] is True
    assert result["limit"] == 800.0
    
    payload_safe = {"budget": 1000.0, "spend": 700.0, "budget_alert_threshold": 0.8}
    result_safe = execute_action("alert_budget_overrun", payload_safe, {})
    assert result_safe["overrun"] is False

def test_handle_webhook_success(base_payload, tenant_ctx):
    """Verifies webhook wrapper handles valid payloads correctly."""
    response = handle_webhook("conversion_event", base_payload, tenant_ctx)
    
    assert response["handled"] is True
    assert response["event_type"] == "conversion_event"
    assert "action_result" in response
    assert "processed_at" in response

def test_boundary_and_invalid_values():
    """Verifies resilience against zero values and invalid types."""
    # Test division by zero in ROAS
    payload = {"ad_account_id": "act_1", "start_date": "2024-01-01", "end_date": "2024-01-01", "spend": 0}
    result = execute_action("compute_roas", payload, {})
    assert result["roas"] == 0.0
    
    # Test invalid input types
    with pytest.raises(TypeError):
        execute_action("fetch_ad_spend", None, None)
        
    # Test malformed webhook
    bad_webhook = handle_webhook("test", "not_a_dict", {})
    assert bad_webhook["handled"] is False
    assert bad_webhook["error"] == "Processing failed"