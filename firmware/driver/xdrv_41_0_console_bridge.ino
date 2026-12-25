/*
  xdrv_41_0_console_bridge.ino - serial console to TCP (conserver, telnet) and syslog

  SPDX-License-Identifier: Apache-2.0

  Part of https://github.com/mithro/esp32-to-uart. This file is Apache 2.0.
  Firmware built from it together with Tasmota is GPL-3.0, like Tasmota.

  Takes the place of Tasmota's own TCP bridge (xdrv_41_tcp_bridge.ino): it is
  named to sort before that file, uses the same "TCP Tx" and "TCP Rx" GPIO
  functions and driver number, and turns the other one off at the end.
*/

#ifdef USE_CONSOLE_BRIDGE
#ifdef XDRV_41
#error "xdrv_41_0_console_bridge.ino has to come before xdrv_41_tcp_bridge.ino"
#endif

#define XDRV_41                 41
#define XDRV_41_KEY             "drvset41"

#ifndef CON_BUFFER_SIZE
#define CON_BUFFER_SIZE         65536      // a power of two: how much console output is kept
#endif
#define CON_UART_BUFFER         4096       // 0.35 s at 115200, on top of the UART's own 128 bytes
#define CON_PORT                4001
#define CON_TASK_PRIORITY       5          // above Tasmota's loop (1), below WiFi
#define CON_SYSLOG_HOLD_MS      1000       // after the first message, so that ARP can finish
#define CON_SYSLOG_TIME_MS      30000      // how long to wait for the clock to be set
#define CON_SYSLOG_RETRY_MS     30000      // after the syslog host's name was not found
#define CON_BREAK_MS            250

#include <TasmotaSerial.h>
#include "console_core.h"

struct {
  uint32_t crc32;
  uint32_t baud;
  uint16_t port;
  uint8_t  config;                         // Tasmota's serial_config numbering, 3 is 8N1
  uint8_t  write;                          // 0 leaves the TX pin unconnected
  uint8_t  protocol;                       // 0 raw, 1 telnet
  uint8_t  replay;                         // 0 none, 1 what nobody has had yet, 2 all of the buffer
  uint8_t  syslog;
  char     name[33];                       // host name in syslog, empty for Tasmota's own
  char     allow[97];
} ConSettings;

struct {
  TasmotaSerial *serial = nullptr;
  con_ring_t     ring;
  con_server_t   server;
  con_lines_t    lines;
  volatile bool  hold = false;             // the task keeps its hands off the UART
  volatile uint32_t overrun = 0;           // times the UART was not emptied in time
  volatile uint32_t frame = 0;             // frame and parity errors: usually the wrong speed
  uint32_t       sent = 0;                 // bytes typed by clients
  bool           loaded = false;           // ConSettings is filled in
  uint32_t       start_ms = 0;             // when the UART was opened
  uint32_t       rejected = 0;             // already logged
  bool           reopen = true;
  int            udp = -1;
  uint32_t       syslog_ip = 0;            // network byte order
  uint32_t       syslog_hash = 0;
  uint32_t       syslog_up_ms = 0;
  uint32_t       syslog_wait = 0;
  uint32_t       syslog_lines = 0;
  bool           syslog_up = false;
} Con;

/*********************************************************************************************\
 * Settings
\*********************************************************************************************/

void ConSettingsLoad(bool erase) {
  Con.loaded = true;
  memset(&ConSettings, 0, sizeof(ConSettings));
  ConSettings.baud = 115200;
  ConSettings.port = CON_PORT;
  ConSettings.config = 3;
  ConSettings.write = 1;
  ConSettings.protocol = 1;
  ConSettings.replay = CON_REPLAY_NEW;
  ConSettings.syslog = 1;

  char key[] = XDRV_41_KEY;
  if (erase) {
    UfsJsonSettingsDelete(key);
    return;
  }
  String json = UfsJsonSettingsRead(key);
  if (!json.length()) { return; }
  JsonParser parser((char*)json.c_str());
  JsonParserObject root = parser.getRootObject();
  if (!root) { return; }
  ConSettings.crc32 = root.getUInt(PSTR("Crc"), 0);
  ConSettings.baud = root.getUInt(PSTR("Baud"), ConSettings.baud);
  ConSettings.port = root.getUInt(PSTR("Port"), ConSettings.port);
  ConSettings.config = root.getUInt(PSTR("Config"), ConSettings.config);
  ConSettings.write = root.getUInt(PSTR("Write"), ConSettings.write);
  ConSettings.protocol = root.getUInt(PSTR("Protocol"), ConSettings.protocol);
  ConSettings.replay = root.getUInt(PSTR("Replay"), ConSettings.replay);
  ConSettings.syslog = root.getUInt(PSTR("Syslog"), ConSettings.syslog);
  strlcpy(ConSettings.name, root.getStr(PSTR("Name"), ""), sizeof(ConSettings.name));
  strlcpy(ConSettings.allow, root.getStr(PSTR("Allow"), ""), sizeof(ConSettings.allow));
}

void ConSettingsSave(void) {
  if (!Con.loaded) { return; }
  uint32_t crc32 = GetCfgCrc32((uint8_t*)&ConSettings +4, sizeof(ConSettings) -4);
  if (crc32 == ConSettings.crc32) { return; }
  ConSettings.crc32 = crc32;
  Response_P(PSTR("{\"" XDRV_41_KEY "\":{\"Crc\":%u,\"Baud\":%u,\"Port\":%u,\"Config\":%u,\"Write\":%u,\"Protocol\":%u,"
                  "\"Replay\":%u,\"Syslog\":%u,\"Name\":\"%s\",\"Allow\":\"%s\"}}"),
             ConSettings.crc32, ConSettings.baud, ConSettings.port, ConSettings.config, ConSettings.write, ConSettings.protocol,
             ConSettings.replay, ConSettings.syslog, ConSettings.name, ConSettings.allow);
  if (!UfsJsonSettingsWrite(ResponseData())) {
    AddLog(LOG_LEVEL_ERROR, PSTR("CON: Could not save the settings"));
  }
}

/*********************************************************************************************\
 * UART
\*********************************************************************************************/

void ConTask(void *arg) {
  static uint8_t data[CON_WRITE_MAX];
  for (;;) {
    size_t n = 0;
    if (!Con.hold && Con.serial->available() > 0) {
      n = Con.serial->read(data, sizeof(data));
      if (n > sizeof(data)) { n = 0; }     // -1: nothing there after all
      if (n) { con_ring_write(&Con.ring, data, n, millis()); }
    }
    if (n < sizeof(data)) { vTaskDelay(pdMS_TO_TICKS(5)); }
  }
}

bool ConUartBegin(void) {
  Con.hold = true;
  delay(20);                               // let the task finish what it was doing
  bool ok = Con.serial->begin(ConSettings.baud, ConvertSerialConfig(ConSettings.config));
  if (ok) {
    // The UART holds 128 bytes. Tasmota has it ask for attention at 120, which leaves
    // 0.7 ms at 115200 before the next byte is lost. Ask at 64 instead.
    uart_set_rx_full_threshold((uart_port_t)Con.serial->getUart(), 64);
  }
  Con.hold = false;
  return ok;
}

size_t ConRoom(void *ctx) {
  int room = Con.serial->getesp32hws()->availableForWrite();
  return room > 0 ? room : 0;
}

void ConType(void *ctx, const uint8_t *data, size_t len) {
  Con.serial->getesp32hws()->write(data, len);
  Con.sent += len;
}

void ConBreak(void *ctx) {
  uart_port_t uart = (uart_port_t)Con.serial->getUart();
  Con.serial->getesp32hws()->flush();      // finish what is being sent
  uart_set_line_inverse(uart, UART_SIGNAL_TXD_INV);
  delay(CON_BREAK_MS);
  uart_set_line_inverse(uart, UART_SIGNAL_INV_DISABLE);
  AddLog(LOG_LEVEL_INFO, PSTR("CON: Break sent"));
}

void ConInit(void) {
  ConSettingsLoad(false);
  if (!PinUsed(GPIO_TCP_RX)) { return; }

  uint32_t size = CON_BUFFER_SIZE;
  uint8_t *buf;
  while (!(buf = (uint8_t*)malloc(size)) && size > 8192) { size /= 2; }
  if (!buf) {
    AddLog(LOG_LEVEL_ERROR, PSTR("CON: No memory for the buffer"));
    return;
  }
  con_ring_init(&Con.ring, buf, size);
  con_server_init(&Con.server, &Con.ring);

  int tx = ConSettings.write && PinUsed(GPIO_TCP_TX) ? Pin(GPIO_TCP_TX) : -1;
  Con.serial = new TasmotaSerial(Pin(GPIO_TCP_RX), tx, 1, 0, CON_UART_BUFFER);
  if (!ConUartBegin()) {
    AddLog(LOG_LEVEL_ERROR, PSTR("CON: Could not open the UART"));
    delete Con.serial;
    Con.serial = nullptr;
    free(buf);
    return;
  }
  Con.serial->getesp32hws()->onReceiveError([](hardwareSerial_error_t e) {
    if (UART_FIFO_OVF_ERROR == e || UART_BUFFER_FULL_ERROR == e) { Con.overrun = Con.overrun + 1; }
    else if (UART_FRAME_ERROR == e || UART_PARITY_ERROR == e) { Con.frame = Con.frame + 1; }
  });
  if (Con.serial->hardwareSerial()) { ClaimSerial(); }
  Con.start_ms = millis();
  xTaskCreate(ConTask, "console", 3072, nullptr, CON_TASK_PRIORITY, nullptr);

  AddLog(LOG_LEVEL_INFO, PSTR("CON: UART%d %u %s, buffer %u kB, listening since %u ms after start%s"),
         Con.serial->getUart(), ConSettings.baud, GetSerialConfig(ConSettings.config).c_str(), size / 1024, Con.start_ms,
         tx < 0 ? PSTR(", read only") : "");
}

/*********************************************************************************************\
 * TCP
\*********************************************************************************************/

void ConServerLoop(void) {
  if (Con.reopen) {
    Con.reopen = false;
    con_server_t *s = &Con.server;
    con_server_close(s);
    s->allow_n = max(con_allow_parse(ConSettings.allow, s->allow, CON_NETS), 0);
    s->write_ok = ConSettings.write && PinUsed(GPIO_TCP_TX);
    s->telnet = ConSettings.protocol;
    s->replay = ConSettings.replay;
    s->room = ConRoom;
    s->tx = ConType;
    s->brk = ConBreak;
    if (con_server_open(s, ConSettings.port)) {
      AddLog(LOG_LEVEL_INFO, PSTR("CON: Port %d open to %s"), ConSettings.port, ConSettings.allow);
      if (!strlen(SettingsText(SET_WEBPWD))) {
        AddLog(LOG_LEVEL_INFO, PSTR("CON: No WebPassword is set, so anyone who can open the web page can change that"));
      }
    } else if (ConSettings.port && s->allow_n) {
      AddLog(LOG_LEVEL_ERROR, PSTR("CON: Could not open port %d"), ConSettings.port);
    } else {
      AddLog(LOG_LEVEL_INFO, PSTR("CON: Port closed, ConAllow says who may connect"));
    }
  }
  con_server_poll(&Con.server);
  if (Con.server.rejected != Con.rejected) {
    Con.rejected = Con.server.rejected;
    AddLog(LOG_LEVEL_INFO, PSTR("CON: Refused %s"), IPAddress(htonl(Con.server.last_ip)).toString().c_str());
  }
}

/*********************************************************************************************\
 * Syslog
\*********************************************************************************************/

const char* ConName(void) {
  return ConSettings.name[0] ? ConSettings.name : NetworkHostname();
}

bool ConSyslogSend(const char *msg, uint32_t line_ms) {
  static char out[CON_LINE_MAX + 128];
  uint64_t utc = 0;
  if (UtcTime() > START_VALID_TIME) { utc = RtcUtcMillis() - (uint32_t)(millis() - line_ms); }
  int len = con_syslog_format(out, sizeof(out), msg, utc, Rtc.time_timezone, ConName(), "console");
  struct sockaddr_in to;
  memset(&to, 0, sizeof(to));
  to.sin_family = AF_INET;
  to.sin_port = htons(Settings->syslog_port);
  to.sin_addr.s_addr = Con.syslog_ip;
  return sendto(Con.udp, out, len, MSG_DONTWAIT, (struct sockaddr*)&to, sizeof(to)) >= 0;
}

void ConSyslogLoop(bool network) {
  // A reader that is not reading still has to be moved along, or its position would go stale.
  if (con_load(&Con.ring.head) - Con.lines.pos > 0x40000000) { Con.lines.pos = con_load(&Con.ring.head) - 0x20000000; }

  const char *host = SettingsText(SET_SYSLOG_HOST);
  if (!network || !ConSettings.syslog || !host[0]) {
    Con.syslog_up = false;
    return;
  }
  if (Con.syslog_wait && !TimeReached(Con.syslog_wait)) { return; }
  Con.syslog_wait = 0;

  uint32_t hash = GetHash(host, strlen(host));
  if (!Con.syslog_up || hash != Con.syslog_hash) {
    IPAddress ip;
    if (Con.udp < 0) { Con.udp = socket(AF_INET, SOCK_DGRAM, 0); }
    if (Con.udp < 0 || !WifiHostByName(host, ip)) {
      AddLog(LOG_LEVEL_INFO, PSTR("CON: Syslog host %s not found"), host);
      Con.syslog_wait = millis() + CON_SYSLOG_RETRY_MS;
      return;
    }
    Con.syslog_ip = (uint32_t)ip;
    Con.syslog_hash = hash;
    Con.syslog_up = true;
    Con.syslog_up_ms = millis();
    char msg[96];
    snprintf_P(msg, sizeof(msg), PSTR("[" CON_TAG ": connected, %u bytes waiting]"), con_lines_waiting(&Con.ring, &Con.lines));
    ConSyslogSend(msg, millis());
    Con.syslog_wait = millis() + CON_SYSLOG_HOLD_MS;
    return;
  }
  // The lines carry the time they were printed, which is only known once the clock is set.
  if (UtcTime() <= START_VALID_TIME && (millis() - Con.syslog_up_ms) < CON_SYSLOG_TIME_MS) { return; }

  for (uint32_t i = 0; i < 4 && con_lines_next(&Con.ring, &Con.lines, millis()); i++) {
    if (!ConSyslogSend(Con.lines.line, Con.lines.line_ms)) {
      Con.syslog_wait = millis() + 50;     // out of packet buffers: keep the line and try again
      return;
    }
    con_lines_done(&Con.lines);
    Con.syslog_lines++;
  }
}

void ConLoop(void) {
  static uint32_t last = 0;
  if ((millis() - last) < 5) { return; }
  last = millis();
  bool network = !TasmotaGlobal.global_state.network_down;
  if (network || !Con.reopen) { ConServerLoop(); }  // no sockets before the network has been up once
  ConSyslogLoop(network);
}

/*********************************************************************************************\
 * Commands
\*********************************************************************************************/

const char kConCommands[] PROGMEM = "Con|"  // Prefix
  "Port|Allow|Write|Protocol|Replay|Syslog|Name|Baud|Serial|Break|Status";

void (* const ConCommand[])(void) PROGMEM = {
  &CmndConPort, &CmndConAllow, &CmndConWrite, &CmndConProtocol, &CmndConReplay, &CmndConSyslog, &CmndConName,
  &CmndConBaud, &CmndConSerial, &CmndConBreak, &CmndConStatus };

void CmndConPort(void) {
  if (XdrvMailbox.data_len && XdrvMailbox.payload >= 0 && XdrvMailbox.payload <= 65535) {
    ConSettings.port = XdrvMailbox.payload;
    Con.reopen = true;
  }
  ResponseCmndNumber(ConSettings.port);
}

void CmndConAllow(void) {
  // ConAllow 192.0.2.10, 198.51.100.0/24
  // ConAllow any
  // ConAllow none
  if (XdrvMailbox.data_len) {
    con_net_t nets[CON_NETS];
    if (!strcasecmp_P(XdrvMailbox.data, PSTR("none"))) { XdrvMailbox.data[0] = 0; }
    if (strlen(XdrvMailbox.data) >= sizeof(ConSettings.allow) || con_allow_parse(XdrvMailbox.data, nets, CON_NETS) < 0) {
      ResponseCmndError();
      return;
    }
    strlcpy(ConSettings.allow, XdrvMailbox.data, sizeof(ConSettings.allow));
    Con.reopen = true;
  }
  ResponseCmndChar(ConSettings.allow[0] ? ConSettings.allow : "none");
}

void ConCmndSmall(uint8_t *value, uint32_t max_value) {
  if (XdrvMailbox.data_len && XdrvMailbox.payload >= 0 && XdrvMailbox.payload <= (int)max_value) {
    *value = XdrvMailbox.payload;
    Con.reopen = true;
  }
  ResponseCmndNumber(*value);
}

void CmndConWrite(void) {
  uint8_t was = ConSettings.write;
  ConCmndSmall(&ConSettings.write, 1);
  if (was != ConSettings.write) { TasmotaGlobal.restart_flag = 2; }  // the TX pin is set up at start
}

void CmndConProtocol(void) { ConCmndSmall(&ConSettings.protocol, 1); }
void CmndConReplay(void) { ConCmndSmall(&ConSettings.replay, 2); }

void CmndConSyslog(void) {
  if (XdrvMailbox.data_len && XdrvMailbox.payload >= 0 && XdrvMailbox.payload <= 1) { ConSettings.syslog = XdrvMailbox.payload; }
  ResponseCmndNumber(ConSettings.syslog);
}

void CmndConName(void) {
  // Letters, digits, dot and dash only: it goes into the syslog header. "none" goes back to Tasmota's host name.
  if (XdrvMailbox.data_len) {
    bool ok = XdrvMailbox.data_len < sizeof(ConSettings.name);
    for (uint32_t i = 0; ok && i < XdrvMailbox.data_len; i++) {
      char c = XdrvMailbox.data[i];
      ok = isalnum(c) || '.' == c || '-' == c;
    }
    if (!ok) {
      ResponseCmndError();
      return;
    }
    strlcpy(ConSettings.name, strcasecmp_P(XdrvMailbox.data, PSTR("none")) ? XdrvMailbox.data : "", sizeof(ConSettings.name));
  }
  ResponseCmndChar(ConName());
}

void CmndConBaud(void) {
  if (XdrvMailbox.payload >= 300 && XdrvMailbox.payload <= 5000000) {
    ConSettings.baud = XdrvMailbox.payload;
    if (Con.serial) { ConUartBegin(); }
  }
  ResponseCmndNumber(ConSettings.baud);
}

void CmndConSerial(void) {
  if (XdrvMailbox.data_len) {
    int config = ParseSerialConfig(XdrvMailbox.data);
    if (config < 0) {
      ResponseCmndError();
      return;
    }
    ConSettings.config = config;
    if (Con.serial) { ConUartBegin(); }
  }
  ResponseCmndChar(GetSerialConfig(ConSettings.config).c_str());
}

void CmndConBreak(void) {
  if (!Con.serial || !ConSettings.write) {
    ResponseCmndError();
    return;
  }
  ConBreak(nullptr);
  ResponseCmndDone();
}

void ConResponseStatus(void) {
  ResponseAppend_P(PSTR("{\"Rx\":%u,\"Tx\":%u,\"Overruns\":%u,\"FrameErrors\":%u,\"Buffer\":%u,\"StartMs\":%u,\"Refused\":%u,"
                        "\"Syslog\":{\"Lines\":%u,\"Waiting\":%u,\"Lost\":%u},\"Clients\":["),
                   Con.ring.head, Con.sent, Con.overrun, Con.frame, Con.ring.size, Con.start_ms, Con.server.rejected,
                   Con.syslog_lines, con_lines_waiting(&Con.ring, &Con.lines), Con.lines.lost);
  bool more = false;
  for (uint32_t i = 0; i < CON_CLIENTS; i++) {
    if (Con.server.c[i].fd < 0) { continue; }
    ResponseAppend_P(PSTR("%s\"%s\""), more ? "," : "", IPAddress(htonl(Con.server.c[i].ip)).toString().c_str());
    more = true;
  }
  ResponseAppend_P(PSTR("]}"));
}

void CmndConStatus(void) {
  if (!Con.serial) {
    ResponseCmndError();
    return;
  }
  Response_P(PSTR("{\"%s\":"), XdrvMailbox.command);
  ConResponseStatus();
  ResponseJsonEnd();
}

#ifdef USE_WEBSERVER
const char HTTP_CON_STATUS[] PROGMEM =
  "{s}Console received{m}%u bytes{e}"
  "{s}Console clients{m}%d{e}"
  "{s}Console lines to syslog{m}%u{e}"
  "{s}Console errors{m}%u overruns, %u framing{e}";
#endif  // USE_WEBSERVER

/*********************************************************************************************\
 * Interface
\*********************************************************************************************/

bool Xdrv41(uint32_t function) {
  bool result = false;

  switch (function) {
    case FUNC_PRE_INIT:
      ConInit();
      break;
    case FUNC_RESET_SETTINGS:
      ConSettingsLoad(true);
      break;
    case FUNC_SAVE_SETTINGS:
      ConSettingsSave();
      break;
    case FUNC_COMMAND:
      result = DecodeCommand(kConCommands, ConCommand);
      break;
    case FUNC_ACTIVE:
      result = Con.serial != nullptr;
      break;
    default:
      if (!Con.serial) { break; }
      switch (function) {
        case FUNC_LOOP:
        case FUNC_SLEEP_LOOP:
          ConLoop();
          break;
        case FUNC_JSON_APPEND:
          ResponseAppend_P(PSTR(",\"Console\":"));
          ConResponseStatus();
          break;
#ifdef USE_WEBSERVER
        case FUNC_WEB_SENSOR:
          WSContentSend_P(HTTP_CON_STATUS, Con.ring.head, con_server_clients(&Con.server), Con.syslog_lines, Con.overrun, Con.frame);
          break;
#endif  // USE_WEBSERVER
      }
  }
  return result;
}

#undef USE_TCP_BRIDGE                      // Tasmota's own bridge would take the same pins
#endif  // USE_CONSOLE_BRIDGE
