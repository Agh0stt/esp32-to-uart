/* user_config_override.h - ESP32-C3 SuperMini as a serial console adapter
 * SPDX-License-Identifier: Apache-2.0
 * Copied into tasmota/ of the Tasmota checkout by firmware/build.py.
 *
 * Only settings that suit everyone belong here. WiFi names, passwords and
 * addresses are set on the adapter: see config/example.txt. */
#ifndef _USER_CONFIG_OVERRIDE_H_
#define _USER_CONFIG_OVERRIDE_H_

#ifndef FIRMWARE_SAFEBOOT               // Tasmota's recovery image stays as it is
#define USE_CONSOLE_BRIDGE              // xdrv_41_0_console_bridge.ino
#endif
#ifndef USE_TCP_BRIDGE
#define USE_TCP_BRIDGE                  // offers the "TCP Tx" and "TCP Rx" GPIO functions, which the bridge uses
#endif
#ifndef USE_UFILESYS
#define USE_UFILESYS                    // where the Con* settings are kept
#endif

#undef  PROJECT
#define PROJECT             "uart"
#undef  FRIENDLY_NAME
#define FRIENDLY_NAME       "Serial console"
#undef  OTA_URL
#define OTA_URL             ""          // a stock tasmota32c3 image would not have the bridge
#undef  APP_TIMEZONE
#define APP_TIMEZONE        0           // UTC until it is set; 99 would be Tasmota's Amsterdam rules

#ifndef DISABLE_REFERER_CHK
#define DISABLE_REFERER_CHK             // SetOption128: commands over HTTP, as gdoc2netcfg sends them, without a Referer.
#endif                                  // Set a WebPassword: without one, anyone on the network can send them.

#undef  WIFI_SCAN_AT_RESTART
#define WIFI_SCAN_AT_RESTART true       // SetOption56: start on the strongest access point, not on the last one.
                                        // Such a scan doesn't find a hidden network: that needs SetOption56 0.

#undef  APP_DISABLE_POWERCYCLE
#define APP_DISABLE_POWERCYCLE true     // SetOption65: seven quick power cycles would forget all settings,
                                        // and the Pi is what switches the adapter's power

// GPIO3 = TCP Rx (from the Pi's TXD), GPIO4 = TCP Tx (to the Pi's RXD).
// Left as "User" on purpose: GPIO0 and GPIO1 for ConFlow, GPIO5 for a reset line.
#undef  USER_TEMPLATE
#define USER_TEMPLATE "{\"NAME\":\"ESP32 to UART\",\"GPIO\":[1,1,1,5504,5472,1,1,1,1,1,1,0,0,0,0,0,0,0,1,1,1,1],\"FLAG\":0,\"BASE\":1}"
#undef  MODULE
#define MODULE              USER_MODULE

/* ---------- guardrails, as in esp32-to-433mhz and esp32-to-gps ----------
 * Changes that would remove the USB recovery path become build errors. */
#if defined(ESP32C3) && !defined(USE_USB_CDC_CONSOLE)
#error "esp32-to-uart: the USB console must stay enabled (board esp32c3, never esp32c3ser)."
#endif
#if defined(CONFIG_SECURE_BOOT) || defined(CONFIG_SECURE_FLASH_ENC_ENABLED) || defined(CONFIG_FLASH_ENCRYPTION_ENABLED)
#error "esp32-to-uart: secure boot and flash encryption must not be enabled."
#endif
#if defined(CONFIG_SECURE_DISABLE_ROM_DL_MODE) || defined(CONFIG_SECURE_UART_ROM_DL_MODE)
#error "esp32-to-uart: ROM download mode must stay reachable."
#endif

#endif  // _USER_CONFIG_OVERRIDE_H_
