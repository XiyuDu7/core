"""Tests for the Transmission switch platform."""

from unittest.mock import AsyncMock, patch

import pytest
from syrupy.assertion import SnapshotAssertion
from transmission_rpc.session import Session

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import setup_integration

from tests.common import MockConfigEntry, snapshot_platform


async def test_switches(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    entity_registry: er.EntityRegistry,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the switch entities."""
    with patch("homeassistant.components.transmission.PLATFORMS", [Platform.SWITCH]):
        await setup_integration(hass, mock_config_entry)

    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


@pytest.mark.parametrize(
    ("service", "api_method"),
    [
        (SERVICE_TURN_ON, "start_all"),
        (SERVICE_TURN_OFF, "stop_torrent"),
    ],
)
async def test_on_off_switch_without_torrents(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    mock_torrent,
    service: str,
    api_method: str,
) -> None:
    """Test on/off switch."""
    client = mock_transmission_client.return_value
    client.get_torrents.return_value = []

    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        SWITCH_DOMAIN,
        service,
        {ATTR_ENTITY_ID: "switch.transmission_switch"},
        blocking=True,
    )

    getattr(client, api_method).assert_not_called()


@pytest.mark.parametrize(
    ("service", "api_method"),
    [
        (SERVICE_TURN_ON, "start_all"),
        (SERVICE_TURN_OFF, "stop_torrent"),
    ],
)
async def test_on_off_switch_with_torrents(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    mock_torrent,
    service: str,
    api_method: str,
) -> None:
    """Test on/off switch."""
    client = mock_transmission_client.return_value
    client.get_torrents.return_value = [mock_torrent()]

    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        SWITCH_DOMAIN,
        service,
        {ATTR_ENTITY_ID: "switch.transmission_switch"},
        blocking=True,
    )

    getattr(client, api_method).assert_called_once()


@pytest.mark.parametrize(
    ("service", "alt_speed_enabled", "expected_state"),
    [
        (SERVICE_TURN_ON, True, "on"),
        (SERVICE_TURN_OFF, False, "off"),
    ],
)
async def test_turtle_mode_switch(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    service: str,
    alt_speed_enabled: bool,
    expected_state: str,
) -> None:
    """Test turtle mode switch."""
    client = mock_transmission_client.return_value

    session_fields = dict(client.get_session.return_value.fields)
    session_fields["alt-speed-enabled"] = not alt_speed_enabled

    def set_session_side_effect(**kwargs: bool) -> None:
        if "alt_speed_enabled" in kwargs:
            session_fields["alt-speed-enabled"] = kwargs["alt_speed_enabled"]

    client.set_session.side_effect = set_session_side_effect
    client.get_session.side_effect = lambda: Session(fields=session_fields)

    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        SWITCH_DOMAIN,
        service,
        {ATTR_ENTITY_ID: "switch.transmission_turtle_mode"},
        blocking=True,
    )

    client.set_session.assert_called_once_with(alt_speed_enabled=alt_speed_enabled)

    state = hass.states.get("switch.transmission_turtle_mode")
    assert state is not None
    assert state.state == expected_state


@pytest.mark.parametrize(
    ("service", "enabled", "expected_state"),
    [
        pytest.param(SERVICE_TURN_ON, True, "on", id="turn_on"),
        pytest.param(SERVICE_TURN_OFF, False, "off", id="turn_off"),
    ],
)
async def test_download_speed_limit_switch(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    service: str,
    enabled: bool,
    expected_state: str,
) -> None:
    """Test the switch that enforces the download speed limit."""
    client = mock_transmission_client.return_value

    session_fields = dict(client.get_session.return_value.fields)
    session_fields["speed-limit-down-enabled"] = not enabled

    def set_session_side_effect(**kwargs: bool) -> None:
        if "speed_limit_down_enabled" in kwargs:
            session_fields["speed-limit-down-enabled"] = kwargs[
                "speed_limit_down_enabled"
            ]

    client.set_session.side_effect = set_session_side_effect
    client.get_session.side_effect = lambda: Session(fields=session_fields)

    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        SWITCH_DOMAIN,
        service,
        {ATTR_ENTITY_ID: "switch.transmission_download_speed_limit_enabled"},
        blocking=True,
    )

    client.set_session.assert_called_once_with(speed_limit_down_enabled=enabled)

    expected_states = {
        "switch.transmission_download_speed_limit_enabled": expected_state,
        "number.transmission_download_speed_limit": "100",
        "number.transmission_upload_speed_limit": "50",
        "switch.transmission_upload_speed_limit_enabled": "off",
    }

    for entity_id, expected in expected_states.items():
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == expected


@pytest.mark.parametrize(
    ("service", "enabled", "expected_state"),
    [
        pytest.param(SERVICE_TURN_ON, True, "on", id="turn_on"),
        pytest.param(SERVICE_TURN_OFF, False, "off", id="turn_off"),
    ],
)
async def test_upload_speed_limit_switch(
    hass: HomeAssistant,
    mock_transmission_client: AsyncMock,
    mock_config_entry: MockConfigEntry,
    service: str,
    enabled: bool,
    expected_state: str,
) -> None:
    """Test the upload limit switch leaves the other limit settings unchanged."""
    client = mock_transmission_client.return_value

    session_fields = dict(client.get_session.return_value.fields)
    session_fields["speed-limit-up-enabled"] = not enabled

    def set_session_side_effect(**kwargs: bool) -> None:
        for key, value in kwargs.items():
            session_fields[key.replace("_", "-")] = value

    client.set_session.side_effect = set_session_side_effect
    client.get_session.side_effect = lambda: Session(fields=session_fields)

    await setup_integration(hass, mock_config_entry)

    await hass.services.async_call(
        SWITCH_DOMAIN,
        service,
        {ATTR_ENTITY_ID: "switch.transmission_upload_speed_limit_enabled"},
        blocking=True,
    )

    client.set_session.assert_called_once_with(speed_limit_up_enabled=enabled)

    expected_states = {
        "switch.transmission_upload_speed_limit_enabled": expected_state,
        "number.transmission_upload_speed_limit": "50",
        "switch.transmission_download_speed_limit_enabled": "off",
        "number.transmission_download_speed_limit": "100",
    }
    for entity_id, expected in expected_states.items():
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == expected
