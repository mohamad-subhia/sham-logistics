from app.ai.providers.costing import estimate_cost_usd


def test_estimate_cost_usd_openai():
    value = estimate_cost_usd("openai", input_tokens=1000, output_tokens=1000)
    assert value == 0.002


def test_estimate_cost_usd_unknown_provider():
    value = estimate_cost_usd("local", input_tokens=1000, output_tokens=1000)
    assert value == 0.0
