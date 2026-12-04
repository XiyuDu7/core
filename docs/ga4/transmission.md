# Transmission Integration — User and Developer Guide

DAT266 Software Evolution Project, Group 8 (GA3 and GA4)

This guide is based on the official Home Assistant [Transmission integration documentation](https://www.home-assistant.io/integrations/transmission/) and documents the custom regular download and upload speed limit controls in the group's [GA4 branch](https://github.com/XiyuDu7/core/tree/GA4). These custom controls are part of the course project, not the upstream release described by the original documentation. The integration lets users monitor and control the [Transmission](https://transmissionbt.com/) BitTorrent client from Home Assistant.

## Contents

- [User Guide](#user-guide) — for users configuring the integration, setting speed limits and creating automations.
- [Developer Guide](#developer-guide) — for contributors and reviewers building the custom version, reproducing the demonstration, running tests and maintaining the implementation.

## User Guide

You only need this section to configure and use the integration in a running Home Assistant installation.

### Prerequisites

- A running Home Assistant installation that includes the GA4 feature. To run the group's development version, see the [Developer Guide](#developer-guide).
- Transmission installed and running on your network (version 4.0.0 or later).
- The host address (IP address or hostname) and port of your Transmission instance.
- The username and password, if authentication is enabled.
- Remote access enabled in Transmission under **Preferences** > **Remote**.

### Configuration

Add the Transmission integration from **Settings > Devices & services > Add integration > Transmission** and enter:

| Field | Description |
| --- | --- |
| **Host** | IP address or hostname of the Transmission instance, for example `transmission.local` |
| **Path** | RPC request path, for example `/transmission/rpc` |
| **Port** | Transmission port, default `9091` |
| **Username / Password** | Only needed if Transmission requires authentication |
| **Uses an SSL certificate** | Connect over HTTPS |

Use a network address reachable from Home Assistant. Keep Transmission RPC access limited to the intended network.

### Options

Select the cogwheel on the integration card to adjust:

- **Limit**: Maximum number of torrents listed in the `torrent_info` attribute, from 1 to 500. Default: 10.
- **Order**: How the torrent list is sorted: oldest first (default), newest first, best ratio first, or worst ratio first.

### Supported functionality

#### Sensors

| Sensor | Description |
| --- | --- |
| Status | Current daemon status (downloading / seeding / up and down / idle) |
| Download speed / Upload speed | Current download / upload speed |
| Active / Paused / Total torrents | Number of active / paused / all torrents |
| Started / Completed torrents | Number of downloading / seeding torrents |
| Session download / upload | Data downloaded / uploaded in the current session |
| Total download / upload | Cumulative data downloaded / uploaded |
| Session ratio / Total ratio | Session / cumulative upload-to-download ratio |
| Available disk space | Free space in the download directory |

#### Switches

| Switch | Description |
| --- | --- |
| Switch | Start or stop all torrents |
| Turtle mode | Enables Transmission's alternative speed limits |
| Download speed limit enabled | Whether the global **download** speed limit is enforced (Transmission `speed-limit-down-enabled`) |
| Upload speed limit enabled | Whether the global **upload** speed limit is enforced (Transmission `speed-limit-up-enabled`) |

#### Numbers

| Number entity | Unit | Range | Description |
| --- | --- | --- | --- |
| Download speed limit | kB/s | 0 – 1,000,000, step 1 | Global download speed limit (Transmission `speed-limit-down`) |
| Upload speed limit | kB/s | 0 – 1,000,000, step 1 | Global upload speed limit (Transmission `speed-limit-up`) |

### Custom speed limits

The GA3 and GA4 changes provide **two Number entities** and **two Switch entities** per Transmission instance. GA3 introduced download controls; GA4 added upload controls. These settings manage regular global speed limits directly from Home Assistant.

#### How it works

Each speed limit consists of a value and a switch, which are independent of each other:

- The **number entity** only sets the limit value (kB/s). Changing it does **not** enable the limit.
- The **switch entity** only controls whether the limit is enforced. When turned on, Transmission uses the limit value it currently has stored.
- Upload and download are fully independent: changing the download limit does not affect the upload limit or its switch, and vice versa.

For example, to actually cap downloads at 500 kB/s:

1. Set **Download speed limit** to `500`.
2. Turn on **Download speed limit enabled**.

#### Entity details

- All four controls appear in the **Configuration** section of the Transmission device page. They are not added to auto-generated dashboards but can be added manually.
- The Number controls use an input box, with the unit kB/s, a range of 0–1,000,000, and a step of 1. Out-of-range values are rejected.
- The default entity IDs for a fresh registration are shown below. Installations registered before [PR #12](https://github.com/XiyuDu7/core/pull/12) keep the earlier switch IDs `switch.transmission_limit_download_speed` and `switch.transmission_limit_upload_speed`, because the switch names changed but their unique IDs did not. Check the actual IDs under **Settings > Devices & services > Transmission > Entities**.

| Entity | Default entity ID |
| --- | --- |
| Download speed limit | `number.transmission_download_speed_limit` |
| Download speed limit enabled | `switch.transmission_download_speed_limit_enabled` |
| Upload speed limit | `number.transmission_upload_speed_limit` |
| Upload speed limit enabled | `switch.transmission_upload_speed_limit_enabled` |

#### Write confirmation and error reporting

Each time you change a limit value or toggle a switch, the integration:

1. Writes the new setting to Transmission over RPC.
2. Waits about two seconds before reading the setting back.
3. Refreshes the session data, so the entity shows the state Transmission actually confirmed.

If something goes wrong, the action fails with an error message in the UI instead of failing silently:

- **Write failed**: An error occurred while communicating with Transmission, followed by the underlying error.
- **Write succeeded but readback failed**: Home Assistant could not confirm the current Transmission session state after the change. The setting may already have been applied, and the entity may become unavailable. Check the setting again after the next successful update.

#### Data updates and external changes

The integration polls Transmission every two minutes. If you change a limit in the Transmission Web UI, desktop client or another tool, the updated values and switch states appear after the next successful scheduled poll, normally within approximately two minutes. Changes submitted from Home Assistant trigger an additional readback after the write.

#### Relation to Turtle mode

Turtle mode uses a separate set of alternative speed limits in Transmission. While Turtle mode is on, Transmission runs at the alternative limits. The limits described here are the **regular** limits, which apply when Turtle mode is off. The two sets do not overwrite each other.

#### Examples

Replace the example entity IDs with the IDs shown in your Home Assistant entity registry, as described in [Entity details](#entity-details).

##### Set a limit with actions

```yaml
action: number.set_value
target:
  entity_id: number.transmission_download_speed_limit
data:
  value: 500
```

```yaml
action: switch.turn_on
target:
  entity_id: switch.transmission_download_speed_limit_enabled
```

##### Automation: enable regular limits during the day and disable them at night

```yaml
automation:
  - alias: "Transmission daytime limits"
    triggers:
      - trigger: time
        at: "08:00:00"
    actions:
      - action: number.set_value
        target:
          entity_id: number.transmission_download_speed_limit
        data:
          value: 1000
      - action: number.set_value
        target:
          entity_id: number.transmission_upload_speed_limit
        data:
          value: 200
      - action: switch.turn_on
        target:
          entity_id:
            - switch.transmission_download_speed_limit_enabled
            - switch.transmission_upload_speed_limit_enabled

  - alias: "Transmission remove limits at night"
    triggers:
      - trigger: time
        at: "01:00:00"
    actions:
      - action: switch.turn_off
        target:
          entity_id:
            - switch.transmission_download_speed_limit_enabled
            - switch.transmission_upload_speed_limit_enabled
```

##### Automation: limit uploads while someone is gaming

```yaml
automation:
  - alias: "Limit Transmission uploads while gaming"
    triggers:
      - trigger: state
        entity_id: binary_sensor.game_console_online
        to: "on"
    actions:
      - action: number.set_value
        target:
          entity_id: number.transmission_upload_speed_limit
        data:
          value: 50
      - action: switch.turn_on
        target:
          entity_id: switch.transmission_upload_speed_limit_enabled
```

##### Dashboard card

```yaml
type: entities
title: Transmission speed limits
entities:
  - entity: switch.transmission_download_speed_limit_enabled
  - entity: number.transmission_download_speed_limit
  - entity: switch.transmission_upload_speed_limit_enabled
  - entity: number.transmission_upload_speed_limit
  - entity: switch.transmission_turtle_mode
```

### Event entity

The event entity records the most recent torrent event. Its state is the time of the event, and it has these attributes:

| Attribute | Description |
| --- | --- |
| `event_type` | Event type: `started`, `downloaded` or `removed` |
| `name` | Torrent name |
| `id` | Torrent ID in Transmission |
| `download_path` | Download location |
| `labels` | Labels on the torrent |

Example: create a persistent notification when a download finishes.

```yaml
automation:
  - alias: "Transmission download finished"
    triggers:
      - trigger: state
        entity_id: event.transmission_torrent
    conditions:
      - condition: state
        entity_id: event.transmission_torrent
        attribute: event_type
        state: "downloaded"
    actions:
      - action: persistent_notification.create
        data:
          title: "Download finished"
          message: "{{ state_attr('event.transmission_torrent', 'name') }} has finished downloading."
```

### Event automation

The integration also fires events on the Home Assistant event bus when a torrent starts, finishes downloading or is removed:

- `transmission_started_torrent`
- `transmission_downloaded_torrent`
- `transmission_removed_torrent`

Each event includes the torrent name, ID, download path and labels. Example: send a notification when a download finishes, and remove the torrent (keeping the data) if it has the `Remove` label.

```yaml
automation:
  - alias: "Notify on completion and remove by label"
    triggers:
      - trigger: event
        event_type: transmission_downloaded_torrent
    actions:
      - action: notify.notify
        data:
          message: "{{ trigger.event.data.name }} has finished downloading"
      - if:
          - condition: template
            value_template: "{{ 'Remove' in trigger.event.data.labels }}"
        then:
          - action: transmission.remove_torrent
            data:
              entry_id: YOUR_ENTRY_ID
              id: "{{ trigger.event.data.id }}"
              delete_data: false
```

> Replace `YOUR_ENTRY_ID` with your own config entry ID.

### Actions

Each Transmission-specific action in the following table requires `entry_id` to select the instance.

| Action | Description | Other parameters |
| --- | --- | --- |
| `transmission.add_torrent` | Add a torrent | `torrent` (required; URL, magnet link or local path), `download_path` (optional), `labels` (optional, comma-separated) |
| `transmission.get_torrents` | Get the torrent list (returns response data) | `torrent_filter`: `all` / `active` / `started` / `paused` / `completed` |
| `transmission.remove_torrent` | Remove a torrent | `id` (required), `delete_data` (also delete the data, default `false`) |
| `transmission.start_torrent` | Start a specific torrent | `id` (required) |
| `transmission.stop_torrent` | Stop a specific torrent | `id` (required) |

> The speed limit feature adds no dedicated actions. Use the generic `number.set_value`, `switch.turn_on` and `switch.turn_off` actions instead (see the examples above).

### Templating

#### Attribute `torrent_info`

The torrent count sensors (such as Active torrents and Started torrents) have a `torrent_info` attribute listing the matching torrents. The number and order of torrents are set in **Options**. You can use it in a Markdown card like this:

```yaml
type: markdown
content: >
  {% set payload = state_attr('sensor.transmission_started_torrents', 'torrent_info') %}
  {% for torrent in payload.items() %}
  {% set name = torrent[0] %}
  {% set data = torrent[1] %}
  **{{ name }}**: {{ data.percent_done }}, ratio {{ data.ratio }}, time left {{ data.eta }}
  {% endfor %}
```

### Removing the integration

Removing the integration does not affect Transmission itself, which keeps its configuration (including any speed limit values and switch states set through this integration).

1. Go to **Settings > Devices & services** and select Transmission.
2. In the entry's menu, select **Delete** and confirm.
3. Restart Home Assistant if prompted.

---

## Developer Guide

This section is intended for developers and reviewers. It is not required for ordinary use. It explains how to reproduce the final GA4 implementation and verification results.

### 1. Development environment

The submitted GA4 revision is tagged [`ga4-submitted`](https://github.com/XiyuDu7/core/tree/ga4-submitted) in the group's [Home Assistant fork](https://github.com/XiyuDu7/core/tree/GA4). The code and the test and check results below were verified at [`3608679`](https://github.com/XiyuDu7/core/commit/36086793f052d00f22f087b798b32a1fdc4b06c2); later commits on the branch change documentation only.

Requirements:

- Git and a Home Assistant development environment.
- Python 3.14.5, as specified by the repository's `.python-version`.
- VS Code with Dev Containers and Docker, or a supported local environment with `uv`.
- Transmission 4.0.0 or later for a live demonstration. Automated tests use a mocked RPC client and do not require a running Transmission server.

Clone and select the verified revision:

```bash
git clone --branch GA4 https://github.com/XiyuDu7/core.git core-ga4
cd core-ga4
git switch --detach ga4-submitted
git log -1 --oneline
```

**Dev Container (recommended):** Open the repository in VS Code and select **Dev Containers: Reopen in Container**. The repository's Dev Container runs `script/setup` during creation to install dependencies and prepare a development configuration. Use the activated development environment in the container terminal.

**Local environment:** With `uv` available, create and activate a virtual environment and run the repository's setup script:

```bash
uv python install 3.14.5
uv venv --python 3.14.5 .venv
source .venv/bin/activate
script/setup
```

The local commands below use `uv run --no-sync`, assuming setup is complete. In the Dev Container, run the corresponding commands directly (for example, `pytest` instead of `uv run --no-sync pytest`) using the activated environment.

#### Generate translations

After changing `homeassistant/components/transmission/strings.json`, or switching from an earlier revision, regenerate the integration's translations before starting Home Assistant or running tests:

```bash
uv run --no-sync python -m script.translations develop --integration transmission
```

This is important because the translated entity names influence the IDs generated for newly registered entities. Stale translations can make tests and the demonstration use unexpected entity IDs.

### 2. Run Home Assistant and connect Transmission

From the repository root, start Home Assistant with the development configuration prepared by `script/setup`:

```bash
uv run --no-sync hass -c config
```

In the Dev Container, use `hass -c config`. Open `http://localhost:8123` in your browser and complete onboarding if this is a fresh development configuration.

Start the Transmission desktop client (version 4.0.0 or later) on the host machine and enable remote access under **Preferences > Remote**:

- Turn on **Allow remote access** and keep the HTTP port `9091`.
- Optionally turn on authentication and set a username and password.
- If **Only allow these IP addresses** is enabled, add the address Home Assistant connects from.

Then add the integration as described in [Configuration](#configuration). Use `host.docker.internal` as the host when Home Assistant runs in the Dev Container, or `localhost` when it runs directly on the host; `localhost` inside the container refers to the container, not the host machine. On Windows, port 9091 can fall into a range reserved by the system; if Transmission cannot use it, choose another port in **Preferences > Remote** and enter that port in Home Assistant.

Configure the integration using the [Configuration](#configuration) steps in the User Guide. Confirm that all four limit controls appear on the device page and that the correct entity IDs are registered (see [Entity details](#entity-details)). The switch labels were clarified in [PR #12](https://github.com/XiyuDu7/core/pull/12).

### 3. Demonstration procedure

Use a test Transmission instance. Record the initial settings so they can be restored after the demonstration. Turn off Turtle mode to demonstrate the regular global limits.

| Step | Action | Expected result |
| --- | --- | --- |
| 1 | With the download limit switch off, set the download limit to 500 kB/s. | The value changes; the switch remains off. |
| 2 | Turn the download limit switch on and then off. | Enforcement changes, but the configured value stays at 500 kB/s. |
| 3 | Set the upload limit to 200 kB/s and enable it. | Only the upload settings change; the download value and switch are unaffected. |
| 4 | Change a limit value or its enabled flag in the Transmission Web UI. | The new setting appears in Home Assistant after the next scheduled poll, normally within approximately two minutes. |

Check the corresponding values and flags in Transmission as well as in Home Assistant. The controls display configured limits, not the current transfer rate. Restore the initial settings when the demonstration is finished.

### 4. Automated tests and repository checks

Run the Transmission test suite from the repository root:

```bash
uv run --no-sync pytest tests/components/transmission -q
```

**Verified result at the GA4 revision: 107 tests passed and 42 snapshots passed.** Do not regenerate snapshots just to make a failing regression test pass; investigate the cause first.

The main acceptance tests are located under `tests/components/transmission/`:

| Criterion | Test |
| --- | --- |
| AC1, AC6, confirmed readback | `test_number.py::test_set_download_speed_limit` |
| AC2, AC6 | `test_switch.py::test_download_speed_limit_switch` |
| AC3, AC6 | `test_number.py::test_set_upload_speed_limit`, `test_switch.py::test_upload_speed_limit_switch` |
| AC4 | `test_number.py::test_speed_limit_rejects_invalid_values` |
| AC5 | `test_entity.py::test_write_error`, `test_number.py::test_set_upload_speed_limit_readback_failure` |
| AC7 | `test_coordinator.py::test_external_change_appears_after_one_poll` |

AC8 concerns first-time user interaction with the actual UI and is evaluated separately through a manual usability trial.

Run the same scoped repository checks used for the GA4 report:

```bash
uv run --no-sync ruff check homeassistant/components/transmission tests/components/transmission
uv run --no-sync ruff format --check homeassistant/components/transmission tests/components/transmission
uv run --no-sync pylint --ignore-missing-annotations=y homeassistant/components/transmission tests/components/transmission
uv run --no-sync mypy homeassistant/components/transmission
uv run --no-sync python -m script.hassfest --action validate --integration-path homeassistant/components/transmission
```

The verified results were: Ruff passed, 22 files already formatted; Pylint exit code 0; Mypy found no issues in 11 source files; Hassfest validated one integration with zero invalid integrations. Translation generation also completed successfully.

### 5. Implementation overview

The implementation is located in [`homeassistant/components/transmission/`](https://github.com/XiyuDu7/core/tree/36086793f052d00f22f087b798b32a1fdc4b06c2/homeassistant/components/transmission).

| File | Responsibility |
| --- | --- |
| `number.py` | Describes the download and upload limit values and their range, unit and setters. |
| `switch.py` | Describes whether each regular speed limit is enforced, independently of its configured value. |
| `coordinator.py` | Owns the Transmission RPC client, fetches the session and provides getters and setters for `speed_limit_down`, `speed_limit_up` and their enabled flags. |
| `entity.py` | Provides the shared `_async_write_and_refresh` helper, introduced in GA3 and extended in GA4 to handle RPC write and post-write refresh failures. |
| `strings.json`, `icons.json` | Define translated entity labels, error messages and icons. |
| `__init__.py` | Registers the integration's entity platforms. |

All four speed-limit entities use `EntityCategory.CONFIG`. The Number descriptions use `NumberMode.BOX`, the `data_rate` device class and a native step of 1 kB/s. The Number entities and enabled switches use `mdi:speedometer-slow`; disabled switches use `mdi:speedometer`.

The Number and Switch entities read the coordinator's cached session. When a user performs a write, the shared helper runs the blocking RPC operation through the executor, waits for the existing two-second delay, and awaits a coordinator refresh. The updated state comes from the session read back from Transmission, not from the requested value. A failed write raises a translated `HomeAssistantError` with the `service_error` key. A failed post-write readback raises `HomeAssistantError` with `session_refresh_failed`.

The scheduled coordinator update runs every 120 seconds. Under normal operation, it makes the same four RPC calls as before the extension: `session_stats`, `get_torrents`, `get_session` and `free_space`. The new entities reuse the fetched session and do not add a separate polling task or additional RPC calls per regular poll.

#### Adding another session setting

The upload controls were added this way without modifying existing production code (see QS2 in the GA4 report). To expose another Transmission session setting:

1. `coordinator.py`: add a getter that reads the field from the cached session and a setter that calls `set_session`.
2. `number.py` or `switch.py`: add one entity description that uses the getter and setter. No new entity class or write logic is needed; writes go through `_async_write_and_refresh`.
3. `strings.json` and `icons.json`: add the entity name and icon, then regenerate translations.
4. `tests/components/transmission/conftest.py`: add the field to the shared mock session, so that the new entity reads a defined value in every test.
5. Add tests that start their session overrides from the complete fixture, so that unrelated entities still initialise.
6. Run `pytest tests/components/transmission --snapshot-update` once, and check that the `.ambr` diff only adds the new entity.
7. Check with `git diff --numstat` that existing production files only gained lines.

### 6. Known limitations and future work

- A write waits for a fixed two-second delay before readback.  In a manual check against a local Transmission server with the wait removed, 10 changes to the limit values and enabled flags were applied correctly, which suggests the wait is not needed for these settings. It was kept because the same helper serves the existing Turtle mode and on/off switches; measuring the wait per setting or making it configurable per entity description is left as future work.
- Changes made outside Home Assistant are shown after the next successful scheduled poll. Actual latency depends on the polling cycle, network and server performance.
- If a write succeeds but readback fails, Transmission may already have applied the setting. The action reports the failure and the entity may become unavailable until a successful update.
- A reusable `SessionSetting` abstraction was deferred in GA4 to keep the extension experiment separate from additional refactoring. Recovery from a failed poll to newly updated limit values is also a candidate for more targeted regression testing.

