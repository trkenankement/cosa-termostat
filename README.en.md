# COSA Termostat

[![Tests](https://github.com/trkenankement/cosa-termostat/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/trkenankement/cosa-termostat/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/trkenankement/cosa-termostat?label=release)](https://github.com/trkenankement/cosa-termostat/releases/latest)
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom%20repository-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Control your Cosa v5 thermostat over your local network with Home Assistant. Heating control requires no Cosa account. The device may still contact an internet time server. See [local clock options](docs/tamamen-yerel.md).

**[Wiki – User guide (Turkish)](https://github.com/trkenankement/cosa-termostat/wiki)** · [Türkçe](README.md) · [Setup guide (Turkish)](docs/kurulum.md) · [User manual (Turkish)](docs/kullanim.md)

Panel, dialogs and card are in Turkish and English. The pages under `docs/` are in Turkish.

## Features

- **Temperature and profiles:** set the target temperature; switch between Home, Sleep, Away and Custom.
- **Weekly program:** edit the heating hours on a phone or a computer. Start from ready-made programs and keep your own as templates.
- **Ventilation and open windows:** heating rests while a window is open and then carries on.
- **Statistics:** heating time, comfort and a comparison with last year.
- **[Heat report and bills](docs/isi-karnesi.md):** review weather effects on gas use and local calendar-month gas/cost projections when sufficient records exist. [Compare one hour with learned warm-up times](docs/learning.en.md), see the last five completed heating demands and expand the latest 50 and pause learning without changing the schedule.
- **[Radiator water recommendation](docs/petek-suyu-sicakligi.md):** a boiler setting that fits the weather and your home. If your boiler is connected to Home Assistant, it can be [written by itself](docs/otomatik-yazma.md).
- **Dashboard card and thermostat dialog:** the same controls from anywhere in Home Assistant.
- **[Automations](docs/ornekler.md):** the thermostat is an ordinary `climate` entity.

## How it works

The boiler control unit normally connects to the manufacturer's server. COSA Termostat moves that connection to Home Assistant's local address (MQTT over TLS, port 8883).

- **The device keeps deciding about the heating.** Home Assistant sends the target and the program; the control unit still runs the boiler. The thermostat can run its own schedule while Home Assistant is offline. Schedules managed by Home Assistant require it to be running.
- **The device's firmware is not changed.** Only the address it connects to is. You can [go back to the official app](docs/kurulum.md#resmî-uygulamaya-dönmek) at any time.
- **The official app shows the device as offline.** Remote access goes through Home Assistant.

## Requirements

- A Cosa v5 control unit and thermostat in heating mode
- Home Assistant 2026.12.0 or newer with a fixed IP address
- 2.4 GHz Wi-Fi for the device
- A weather integration or an outdoor temperature sensor for the water recommendation and the savings estimate

## Install

1. In Home Assistant open **Settings → Marketplace → Add from link** and enter `https://github.com/trkenankement/cosa-termostat`.
2. Install **COSA Termostat** and restart Home Assistant if asked.
3. Open **Settings → Devices & services → Add integration → COSA Termostat** and choose **Set up a new or reset Cosa**.
4. In the same dialog choose **Send the Wi-Fi details to the Cosa**. The dialog tells you when the Cosa has connected.

To look around without a device, choose **Try the simulation first (no device needed)** in step 3.

Detailed steps and troubleshooting: [setup guide](docs/kurulum.md). To keep the device off the internet: [fully local use](docs/tamamen-yerel.md).

## Local clock and port 80

For fully local use, keep Cosa's internet access blocked while allowing local access to Home Assistant. The thermostat can use its own clock without the optional local clock service. The Device clock offset sensor shows the difference from Home Assistant in seconds (positive means the device is ahead); a difference of around one minute alone is not a failure. A measured offset greater than five minutes, or a missing clock for ten minutes, is reported under Repairs.

The optional local clock service requires TCP port 80 to be available on the configured Home Assistant address. It cannot share that address and port with Home Assistant's web server. Modern Home Assistant OS installations may already use port 80. Do not stop the web server, open the device's internet access or forward a port to enable the clock. Leave the service off. If you already added a local name rewrite for the clock, remove only that clock-related rewrite, not the device's other local records. If exact weekly switching times are important, use **Configure → Weekly program and manual mode** to let Home Assistant run the schedule; while Home Assistant is off, no new scheduled transitions occur. This does not set the device's physical clock.

If the port is actually free and you choose the optional local clock service, enter the Cosa's own IP under **Configure → Local name and clock service** and confirm the service starts before arranging a device-specific local name rewrite as described in the [local guide](docs/tamamen-yerel.md#2-saati-home-assistanttan-vermek). Do not use the integration's local name service as your entire network's DNS server.

## Statistics dashboard

The selected interval controls heating demand, room/target temperature, comfort, model savings, and recorded heating cycles and thermal diagnostics where records are sufficient. Month-end gas/cost projection and this month versus the previous three calendar months always describe the current month independently of the date filter. Missing data is not fabricated. [Calculation and scope (Turkish)](docs/isi-karnesi.md).

For the statistics panel, measured heating demand and recorded gas are distinct from estimated savings, usage disaggregation and projected month-end consumption. The forecast assumes recent observed conditions continue (no future weather service), calibrates against complete recorded gas periods or uses comparable seasonal history, or displays a separately labelled recorded prior-year calendar-month benchmark if weather is insufficient; it estimates spending only from recent recorded effective unit cost. See [forecast methods and limitations](docs/isi-karnesi.md#ay-sonu-gaz-ve-maliyet-tahmini).

## Good to know

- Works with Cosa v5 (`KKU1_230V`, firmware 3.4.0). Other models and firmware have not been tried.
- The child lock can only be changed in the thermostat's own menu (P04); COSA Termostat shows its state.
- The statistics show how long the thermostat asked for heat. That is neither the time the burner was on nor the gas used.
- Savings and efficiency figures are estimates.

## Contributing

Reports, tries with another Cosa model, better translations and code are all welcome. The [contributing guide](CONTRIBUTING.md) (Turkish) says where to start; feel free to write in English. [Open an issue](https://github.com/trkenankement/cosa-termostat/issues/new/choose) for bugs and ideas, and use the [private way](SECURITY.md) for security problems.

## Disclaimer

COSA Termostat is an independent project. It is not an official product of Cosa or Nuvia and has no connection with them. "Cosa" and "Nuvia" are trademarks of their owners and are used only to name the device. The repository contains no software, certificate, key or logo of the manufacturer.

You are responsible for the changes you make to your heating system, and they may affect the manufacturer's warranty. The safety devices of the boiler and the control unit are not switched off.

## License

[MIT](LICENSE)
