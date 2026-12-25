/* host_adapter.c - console_core.h on a PC, so that real programs can talk to it.
 * SPDX-License-Identifier: Apache-2.0
 *
 * Does what xdrv_41_0_console_bridge.ino does on the ESP32, with a pair of
 * pipes in place of the UART: standard input is what the Pi sends, standard
 * output is what the Pi receives. A serial BREAK is written as "<BREAK>".
 *
 *   host_adapter tcp-port allow write telnet replay syslog-port ring-bytes
 *
 * The first line on standard error is "ready". SIGUSR1 takes the network away
 * and SIGUSR2 brings it back.
 */
#include <signal.h>
#include <time.h>
#include "console_core.h"

static volatile sig_atomic_t net_up = 1;
static void on_usr1(int sig) { (void)sig; net_up = 0; }
static void on_usr2(int sig) { (void)sig; net_up = 1; }

static uint32_t now_ms(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return (uint32_t)((uint64_t)t.tv_sec * 1000u + (uint64_t)t.tv_nsec / 1000000u);
}

static uint64_t utc_ms(void) {
  struct timespec t;
  clock_gettime(CLOCK_REALTIME, &t);
  return (uint64_t)t.tv_sec * 1000u + (uint64_t)t.tv_nsec / 1000000u;
}

static size_t room(void *ctx) { (void)ctx; return 128; }
static void tx(void *ctx, const uint8_t *d, size_t n) { (void)ctx; if (write(1, d, n) < 0) { exit(1); } }
static void send_break(void *ctx) { tx(ctx, (const uint8_t *)"<BREAK>", 7); }

static con_ring_t ring;
static con_server_t srv;
static con_lines_t lines;

int main(int argc, char **argv) {
  if (argc != 8) { return 2; }
  uint32_t size = (uint32_t)atoi(argv[7]);
  con_ring_init(&ring, malloc(size), size);
  con_server_init(&srv, &ring);
  srv.allow_n = con_allow_parse(argv[2], srv.allow, CON_NETS);
  srv.write_ok = atoi(argv[3]);
  srv.telnet = atoi(argv[4]);
  srv.replay = (uint8_t)atoi(argv[5]);
  srv.room = room;
  srv.tx = tx;
  srv.brk = send_break;
  int slg = socket(AF_INET, SOCK_DGRAM, 0);
  struct sockaddr_in to = { .sin_family = AF_INET, .sin_port = htons((uint16_t)atoi(argv[6])), .sin_addr.s_addr = htonl(INADDR_LOOPBACK) };
  signal(SIGUSR1, on_usr1);
  signal(SIGUSR2, on_usr2);
  con_nonblock(0);
  bool listening = con_server_open(&srv, (uint16_t)atoi(argv[1]));
  fprintf(stderr, listening ? "ready\n" : "not listening\n");
  for (;;) {
    uint8_t b[256];
    ssize_t n = read(0, b, sizeof(b));
    if (n > 0) { con_ring_write(&ring, b, (size_t)n, now_ms()); }
    if (n == 0) { return 0; }
    if (net_up) {
      con_server_poll(&srv);
      while (to.sin_port && con_lines_next(&ring, &lines, now_ms())) {
        char out[CON_LINE_MAX + 128];
        int len = con_syslog_format(out, sizeof(out), lines.line, utc_ms() - (now_ms() - lines.line_ms), 630, "examplepi", "console");
        if (sendto(slg, out, (size_t)len, 0, (struct sockaddr *)&to, sizeof(to)) < 0) { break; }
        con_lines_done(&lines);
        usleep(200);
      }
    }
    if (n <= 0) { usleep(1000); }
  }
}
