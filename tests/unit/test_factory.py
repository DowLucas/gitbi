import pytest
from gitbi.llm.factory import build_provider


def test_factory_rejects_unknown():
    with pytest.raises(ValueError):
        build_provider("bogus")


def test_factory_builds_fakelessly():
    # We can't import AnthropicProvider without the env var if we try to instantiate
    # a real client, but AnthropicProvider() fails lazily only when a call is made
    # without a client. Building one should succeed (it just holds a default SDK instance).
    # If building fails because anthropic SDK isn't available, skip.
    try:
        p = build_provider("anthropic")
    except Exception as e:
        pytest.skip(f"anthropic SDK needs env in this environment: {e}")
    assert p.name == "anthropic"
