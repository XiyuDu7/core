"""Tests for the Transmission number platform."""

from unittest.mock import AsyncMock, patch

import pytest
from syrupy.assertion import SnapshotAssertion
from transmission_rpc import TransmissionError
from transmission_rpc.session import Session

from homeassistant.components.number import (
    ATTR_VALUE,
    DOMAIN as NUMBER_DOMAIN,
    SERVICE_SET_VALUE,
)
from homeassistant.components.transmission.number import MAX_SPEED_LIMIT
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er

from . import setup_integration

from tests.common import MockConfigEntry, snapshot_platform

DOWNLOAD_SPEED_LIMIT_ENTITY_ID = "number.transmission_download_speed_limit"


async def test_numbers(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    entity_registry: er.EntityRegistry,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the number entities."""
    with patch("homeassistant.components.transmission.PLATFORMS", [Platform.NUMBER]):
        await setup_integration(hass, mock_config_entry)

    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


@pytest.mark.parametrize(
    "confirmed_value",
    [
        pytest.param(500, id="normal_write"),
        pytest.param(400, id="different_readback"),
    ],
)
async def test_set_download_speed_limit(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    confirmed_value: int,
) -> None:
    """Test setting the download speed limit writes it to Transmission."""
    client = mock_transmission_client.return_value

    session_fields = dict(client.get_session.return_value.fields)

    def set_session_side_effect(**kwargs: int) -> None:
        if "speed_limit_down" in kwargs:
            session_fields["speed-limit-down"] = confirmed_value

    client.set_session.side_effect = set_session_side_effect
    client.get_session.side_effect = lambda: Session(fields=session_fields)

    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(DOWNLOAD_SPEED_LIMIT_ENTITY_ID)
    assert state is not None
    assert state.state == "100"

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: DOWNLOAD_SPEED_LIMIT_ENTITY_ID, ATTR_VALUE: 500},
        blocking=True,
    )

    client.set_session.assert_called_once_with(speed_limit_down=500)

    expected_states = {
        DOWNLOAD_SPEED_LIMIT_ENTITY_ID: str(confirmed_value),
        "switch.transmission_download_speed_limit_enabled": "off",
        "number.transmission_upload_speed_limit": "50",
        "switch.transmission_upload_speed_limit_enabled": "off",
    }

    for entity_id, expected_state in expected_states.items():
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == expected_state


async def test_set_upload_speed_limit(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test setting the upload speed limit leaves the download settings unchanged."""
    client = mock_transmission_client.return_value

    session_fields = dict(client.get_session.return_value.fields)

    def set_session_side_effect(**kwargs: int) -> None:
        for key, value in kwargs.items():
            session_fields[key.replace("_", "-")] = value

    client.set_session.side_effect = set_session_side_effect
    client.get_session.side_effect = lambda: Session(fields=session_fields)

    await setup_integration(hass, mock_config_entry)

    state = hass.states.get("number.transmission_upload_speed_limit")
    assert state is not None
    assert state.state == "50"

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: "number.transmission_upload_speed_limit", ATTR_VALUE: 200},
        blocking=True,
    )

    client.set_session.assert_called_once_with(speed_limit_up=200)

    expected_states = {
        "number.transmission_upload_speed_limit": "200",
        "switch.transmission_upload_speed_limit_enabled": "off",
        DOWNLOAD_SPEED_LIMIT_ENTITY_ID: "100",
        "switch.transmission_download_speed_limit_enabled": "off",
    }
    for entity_id, expected_state in expected_states.items():
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == expected_state


@pytest.mark.parametrize(
    ("entity_id", "initial_value"),
    [
        pytest.param(DOWNLOAD_SPEED_LIMIT_ENTITY_ID, "100", id="download"),
        pytest.param("number.transmission_upload_speed_limit", "50", id="upload"),
    ],
)
@pytest.mark.parametrize(
    "invalid_value",
    [
        pytest.param(-1, id="below_min"),
        pytest.param(MAX_SPEED_LIMIT + 1, id="above_max"),
    ],
)
async def test_speed_limit_rejects_invalid_values(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
    initial_value: str,
    invalid_value: int,
) -> None:
    """Test that invalid speed limits are rejected without an RPC write."""
    client = mock_transmission_client.return_value

    await setup_integration(hass, mock_config_entry)

    with pytest.raises(ServiceValidationError) as exc:
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: entity_id, ATTR_VALUE: invalid_value},
            blocking=True,
        )

    assert exc.value.translation_domain == NUMBER_DOMAIN
    assert exc.value.translation_key == "out_of_range"
    assert exc.value.translation_placeholders is not None
    assert float(exc.value.translation_placeholders["min_value"]) == 0
    assert float(exc.value.translation_placeholders["max_value"]) == MAX_SPEED_LIMIT

    client.set_session.assert_not_called()

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == initial_value


async def test_set_upload_speed_limit_readback_failure(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Report a failed readback after writing the upload limit."""
    client = mock_transmission_client.return_value
    entity_id = "number.transmission_upload_speed_limit"
    await setup_integration(hass, mock_config_entry)

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "50"

    client.get_session.reset_mock()

    def fail_readback_after_write(**kwargs: int) -> None:
        client.get_session.side_effect = TransmissionError("Readback failed")

    client.set_session.side_effect = fail_readback_after_write

    with pytest.raises(HomeAssistantError) as exc:
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: entity_id, ATTR_VALUE: 200},
            blocking=True,
        )

    client.set_session.assert_called_once_with(speed_limit_up=200)
    client.get_session.assert_called_once()
    assert exc.value.translation_domain == "transmission"
    assert exc.value.translation_key == "session_refresh_failed"

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
