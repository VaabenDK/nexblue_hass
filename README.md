# 🔌 NexBlue Home Assistant Integration

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)

[![hacs][hacsbadge]][hacs]
[![Project Maintenance][maintenance-shield]][user_profile]
[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

## 🌟 Welcome to the NexBlue Integration!

> 🚨 **Disclaimer:** I'm not a Python developer! This project is built with enthusiasm and a lot of trial and error. Expect some "vibe coding" along the way! 😅

This unofficial integration connects your [NexBlue](https://nexblue.com/) EV charging devices to Home Assistant, allowing you to monitor and control your chargers from your smart home dashboard.

## ✨ Features

**This integration sets up the following platforms:**

| Platform        | Description                                                                                    |
| --------------- | ---------------------------------------------------------------------------------------------- |
| `binary_sensor` | 🟢 Show charger connection status, vehicle connection, charging state, error status, and lock/disable diagnostics |
| `sensor`        | 📊 Display power, energy (session & total), current, voltage, access level, session history, and WiFi signal strength |
| `switch`        | 🔌 Control charging (start/stop)                                                               |
| `number`        | ⚙️ Set the charger current limit                                                               |

### Detailed Entity Information

#### Binary Sensors

- **Connected**: Shows if the charger is connected to the NexBlue cloud
- **Vehicle Connected**: Indicates if a vehicle is plugged into the charger
- **Charging**: Shows if the charger is actively charging a vehicle
- **Error**: Indicates if the charger is in an error state
- **Cable Locked** *(diagnostic)*: Reports whether the charging cable is currently locked
- **Charging Disabled** *(diagnostic)*: Indicates the charger is prevented from starting a session

#### Sensors

- **Power**: Current charging power in kW
- **Energy (Session)**: Energy delivered in the current charging session in kWh
- **Energy (Total)**: Total energy delivered by the charger in kWh
- **Current**: Charging current in amperes
- **Voltage**: Charging voltage in volts
- **Circuit Fuse** *(diagnostic)*: Fuse rating for the connected circuit
- **Cable Current Limit** *(diagnostic)*: Maximum current supported by the attached cable
- **Phase Measurements** *(diagnostic)*: Per-phase voltage and current readings
- **Access Level** *(diagnostic)*: Indicates whether the charger requires authorization or allows plug-and-charge
- **Phase Mode** *(diagnostic)*: Shows whether the charger is running in single-phase or three-phase mode
- **LED Brightness** *(diagnostic)*: Current brightness of the charger status LED
- **UK Regulation** *(diagnostic)*: Highlights whether UK regulation mode is active
- **Status**: Textual status of the charger
- **WiFi Signal**: Signal strength of the charger's WiFi connection
- **Session Energy** *(diagnostic)*: Energy delivered during the most recent session
- **Session Duration** *(diagnostic)*: Total minutes of the last session
- **Session End Time** *(diagnostic)*: Timestamp of the last session completion
- **Session Stop Reason** *(diagnostic)*: Reported stop reason for the last session

#### Switches

- **Charging**: Start or stop charging

#### Number Entities

- **Current Limit**: Configure the maximum current (6-32 A) delivered by the charger

> ℹ️ All diagnostic entities can be toggled on or off from the integration options flow. Diagnostics are enabled by default for quick access to troubleshooting data.

![example][exampleimg]

## 📱 Screenshots

![example][exampleimg]

## 📦 Installation

### 🏆 HACS (Recommended)

1. Make sure [HACS](https://hacs.xyz/) is installed in your Home Assistant instance
2. Add this repository as a custom repository in HACS:
   - Go to HACS → Integrations → ⋮ (menu) → Custom repositories
   - Enter `https://github.com/AndrewBarber/nexblue_hass` as the repository URL
   - Select `Integration` as the category
   - Click Add
3. Click on "+ Explore & Download Repositories" and search for "NexBlue"
4. Click "Download" on the NexBlue integration
5. Restart Home Assistant

### 🔧 Manual Installation

1. Using the tool of choice open the directory (folder) for your HA configuration (where you find `configuration.yaml`)
2. If you do not have a `custom_components` directory (folder) there, you need to create it
3. In the `custom_components` directory (folder) create a new folder called `nexblue_hass`
4. Download _all_ the files from the `custom_components/nexblue_hass/` directory (folder) in this repository
5. Place the files you downloaded in the new directory (folder) you created
6. Restart Home Assistant

## ⚙️ Setup

1. In the Home Assistant UI go to "Configuration" → "Integrations"
2. Click "+" and search for "NexBlue"
3. Enter your NexBlue account credentials (the same ones you use for the NexBlue app)

### Optional Settings

After onboarding you can open the integration options to enable or disable telemetry categories. Use the "Enable diagnostic sensors" switch to hide advanced entities if you prefer a simpler dashboard.

## 🔐 Authentication

This integration requires your NexBlue account credentials to authenticate with the NexBlue API. Your credentials are stored locally in Home Assistant and are only used to authenticate with the NexBlue API.

### Token Management

The integration handles authentication tokens securely:

- Access tokens expire after 1 day
- Refresh tokens expire after 30 days
- The integration automatically refreshes tokens when needed

### API Implementation

This integration uses the official NexBlue API endpoints as documented in their OpenAPI specification. The API specification is stored locally in the `docs/api` directory and can be updated using the provided script in `scripts/update_api_spec.sh`.

### Available Services

The integration registers Home Assistant services under the `nexblue_hass` domain:

- `set_current_limit`: Update the charger current limit (requires `serial_number` and `current_limit` fields)
- `update_schedule`: Create or update a schedule slot (supports off-peak and schedule-charge modes)
- `delete_schedule`: Remove a schedule entry for a given mode and index
- `set_schedule_mode`: Switch between supported scheduling modes (`off_peak` or `schedule_charge`)
- `refresh_sessions`: Force an immediate refresh of cached charging session history for one or all chargers

The services support Home Assistant selectors via `services.yaml`, making them easy to call from automations, scripts, or the UI developer tools.

## 🚧 Work in Progress

This integration is still under development! Features are being added and bugs are being fixed. If you encounter any issues, please report them on the [GitHub issues page](https://github.com/AndrewBarber/nexblue_hass/issues).

## 🤝 Contributions are welcome!

If you want to contribute to this project, please read the [Contribution guidelines](CONTRIBUTING.md). Even if you're not a Python expert (like me!), your input is valuable!

## 💖 Support My Work

[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

If you find this integration useful, consider buying me a coffee! It helps me continue developing and maintaining this project.

## 🙏 Credits

This project was generated from [@oncleben31](https://github.com/oncleben31)'s [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) template.

Code template was mainly taken from [@Ludeeus](https://github.com/ludeeus)'s [integration_blueprint][integration_blueprint] template.

---

[integration_blueprint]: https://github.com/custom-components/integration_blueprint
[buymecoffee]: https://www.buymeacoffee.com/andrewbarber
[buymecoffeebadge]: https://img.shields.io/badge/buy%20me%20a%20coffee-donate-yellow.svg?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/AndrewBarber/nexblue_hass.svg?style=for-the-badge
[commits]: https://github.com/AndrewBarber/nexblue_hass/commits/main
[hacs]: https://hacs.xyz
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[exampleimg]: example.png
[license-shield]: https://img.shields.io/github/license/AndrewBarber/nexblue_hass.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40AndrewBarber-blue.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/AndrewBarber/nexblue_hass.svg?style=for-the-badge
[releases]: https://github.com/AndrewBarber/nexblue_hass/releases
[user_profile]: https://github.com/AndrewBarber
