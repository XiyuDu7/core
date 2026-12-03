"""Tests for the Transmission base entity."""

from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock, Mock, call

import pytest
from transmission_rpc import TransmissionError
from transmission_rpc.torrent import Torrent

from homeassistant.components.number import (
    ATTR_VALUE,
    DOMAIN as NUMBER_DOMAIN,
    SERVICE_SET_VALUE,
)
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from . import setup_integration

from tests.common import MockConfigEntry

WRITE_PATHS = [
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        "switch.transmission_switch",
        {},
        "start_all",
        call.write(),
        id="on_off_turn_on",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        "switch.transmission_switch",
        {},
        "stop_torrent",
        call.write([1]),
        id="on_off_turn_off",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        "switch.transmission_turtle_mode",
        {},
        "set_session",
        call.write(alt_speed_enabled=True),
        id="turtle_mode_turn_on",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        "switch.transmission_turtle_mode",
        {},
        "set_session",
        call.write(alt_speed_enabled=False),
        id="turtle_mode_turn_off",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        "switch.transmission_download_speed_limit_enabled",
        {},
        "set_session",
        call.write(speed_limit_down_enabled=True),
        id="download_speed_limit_enabled_turn_on",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        "switch.transmission_download_speed_limit_enabled",
        {},
        "set_session",
        call.write(speed_limit_down_enabled=False),
        id="download_speed_limit_enabled_turn_off",
    ),
    pytest.param(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        "number.transmission_download_speed_limit",
        {ATTR_VALUE: 500},
        "set_session",
        call.write(speed_limit_down=500),
        id="download_speed_limit_set_value",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        "switch.transmission_upload_speed_limit_enabled",
        {},
        "set_session",
        call.write(speed_limit_up_enabled=True),
        id="upload_speed_limit_enabled_turn_on",
    ),
    pytest.param(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        "switch.transmission_upload_speed_limit_enabled",
        {},
        "set_session",
        call.write(speed_limit_up_enabled=False),
        id="upload_speed_limit_enabled_turn_off",
    ),
    pytest.param(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        "number.transmission_upload_speed_limit",
        {ATTR_VALUE: 500},
        "set_session",
        call.write(speed_limit_up=500),
        id="upload_speed_limit_set_value",
    ),
]


@pytest.mark.parametrize(
    ("domain", "service", "entity_id", "service_data", "api_method", "expected_call"),
    WRITE_PATHS,
)
async def test_write_error(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    mock_torrent: Callable[..., Torrent],
    domain: str,
    service: str,
    entity_id: str,
    service_data: dict[str, Any],
    api_method: str,
    expected_call: Any,
) -> None:
    """Test a failed write raises a translated error and keeps the previous state."""
    client = mock_transmission_client.return_value
    client.get_torrents.return_value = [mock_torrent()]
    await setup_integration(hass, mock_config_entry)
    previous_state = hass.states.get(entity_id)
    assert previous_state is not None

    # Record the write and the refresh on one mock to show nothing runs after the write.
    manager = Mock()
    manager.attach_mock(getattr(client, api_method), "write")
    manager.attach_mock(client.session_stats, "refresh")
    manager.write.side_effect = TransmissionError("boom")

    with pytest.raises(HomeAssistantError) as exc_info:
        await hass.services.async_call(
            domain,
            service,
            {ATTR_ENTITY_ID: entity_id, **service_data},
            blocking=True,
        )

    # ServiceValidationError is reserved for user mistakes, not lost connections.
    assert type(exc_info.value) is HomeAssistantError
    assert exc_info.value.translation_domain == "transmission"
    assert exc_info.value.translation_key == "service_error"
    assert manager.mock_calls == [expected_call]

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == previous_state.state
