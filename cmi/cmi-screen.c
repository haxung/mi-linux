// SPDX-License-Identifier: MIT
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <linux/tiocl.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/inotify.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#define VIDEO_FONT_SIZE(count, width, height) ((count) * (width) * (height) / 8)
#include "font.h"

static int open_key(void)
{
	glob_t events = {0};
	int found = -1;
	if (glob("/dev/input/event*", 0, NULL, &events) == 0) {
		for (size_t i = 0; i < events.gl_pathc; i++) {
			char name[80] = {0};
			int fd = open(events.gl_pathv[i], O_RDONLY | O_CLOEXEC);
			if (fd < 0)
				continue;
			if (ioctl(fd, EVIOCGNAME(sizeof(name)), name) >= 0 &&
			    strcmp(name, "pm8941_pwrkey") == 0) {
				found = fd;
				break;
			}
			close(fd);
		}
	}
	globfree(&events);
	return found;
}

static long long now_ms(void)
{
	struct timespec t;
	if (clock_gettime(CLOCK_MONOTONIC, &t) < 0)
		exit(1);
	return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static int set_screen(int fb, int vt, bool on)
{
	/* Keep ordinary console activity from undoing a requested power-down. */
	unsigned char command = on ? TIOCL_UNBLANKSCREEN : TIOCL_BLANKSCREEN;
	if (ioctl(vt, TIOCLINUX, &command) < 0) {
		perror("TIOCLINUX");
		return -1;
	}
	if (ioctl(fb, FBIOBLANK, on ? FB_BLANK_UNBLANK : FB_BLANK_POWERDOWN) < 0) {
		perror("FBIOBLANK");
		return -1;
	}
	fputs(on ? "cmi screen on\n" : "cmi screen off\n", stderr);
	return 0;
}

/* A DRM client can restore the connector while fb0 still reports powerdown. */
static int open_panel_status(void)
{
	glob_t panels = {0};
	int fd = -1;
	if (glob("/sys/class/drm/card*-DSI-1/dpms", 0, NULL, &panels) == 0 &&
	    panels.gl_pathc == 1)
		fd = open(panels.gl_pathv[0], O_RDONLY | O_CLOEXEC);
	globfree(&panels);
	return fd;
}

static int show_shutdown_hint(int fb)
{
	static const char hint[] = "Release POWER to shut down";
	enum { CELL = 24, HEIGHT = 48, ROW_BYTES = CELL / 8,
	       COUNT = sizeof(hint) - 1, WIDTH = (COUNT + 2) * CELL };
	struct fb_var_screeninfo var;
	struct fb_fix_screeninfo fix;
	uint32_t line[WIDTH];
	if (ioctl(fb, FBIOGET_VSCREENINFO, &var) < 0 ||
	    ioctl(fb, FBIOGET_FSCREENINFO, &fix) < 0)
		return -1;
	if (var.bits_per_pixel != 32 || var.xres < WIDTH || var.yres < HEIGHT ||
	    (uint64_t)(var.xoffset + var.xres) * sizeof(line[0]) > fix.line_length) {
		errno = EINVAL;
		return -1;
	}

	off_t pos = (off_t)(var.yoffset + (var.yres - HEIGHT) / 2) * fix.line_length +
		(off_t)(var.xoffset + (var.xres - WIDTH) / 2) * sizeof(line[0]);
	for (unsigned y = 0; y < HEIGHT; y++, pos += fix.line_length) {
		memset(line, 0, sizeof(line));
		for (unsigned cell = 0; cell < COUNT; cell++) {
			unsigned glyph = (unsigned char)hint[cell];
			const unsigned char *row =
				video_fontdata_24x48 + (glyph * HEIGHT + y) * ROW_BYTES;
			for (unsigned x = 0; x < CELL; x++) {
				if (row[x / 8] & (0x80u >> (x % 8)))
					line[(cell + 1) * CELL + x] = UINT32_MAX;
			}
		}
		ssize_t written = pwrite(fb, line, sizeof(line), pos);
		if (written != sizeof(line)) {
			if (written >= 0)
				errno = EIO;
			return -1;
		}
	}
	return 0;
}

int main(void)
{
	long timeout_ms = 15000;
	const char *seconds = getenv("SCREEN_TIMEOUT_SEC");
	if (seconds) {
		char *end;
		long value = strtol(seconds, &end, 10);
		if (*end || value < 1 || value > 300)
			fputs("Invalid SCREEN_TIMEOUT_SEC (1..300), using 15 seconds\n", stderr);
		else
			timeout_ms = value * 1000;
	}
	int fb = open("/dev/fb0", O_RDWR | O_CLOEXEC);
	int vt = open("/dev/tty0", O_RDWR | O_NOCTTY | O_CLOEXEC);
	int panel = open_panel_status();
	int drm = inotify_init1(IN_CLOEXEC | IN_NONBLOCK);
	if (drm >= 0 && (panel < 0 || inotify_add_watch(drm, "/dev/dri",
	    IN_OPEN | IN_CLOSE) < 0)) {
		close(drm);
		drm = -1;
	}
	struct pollfd inputs[] = {
		{.fd = open_key(), .events = POLLIN},
		{.fd = drm, .events = POLLIN},
	};
	int clock_id = CLOCK_MONOTONIC;
	/* Stay below the PMIC reset threshold. */
	const long long hold_ms = 3000;
	long long pressed = -1;
	bool shutdown_ready = false;
	long long deadline = now_ms() < timeout_ms ? timeout_ms : 0;
	long long panel_check = 0;
	if (fb < 0 || vt < 0 || inputs[0].fd < 0) {
		fprintf(stderr, "waiting for cmi framebuffer, console and pm8941_pwrkey\n");
		return 1;
	}
	if (set_screen(fb, vt, deadline != 0))
		return 1;
	if (ioctl(inputs[0].fd, EVIOCSCLOCKID, &clock_id) < 0)
		return 1;
	for (;;) {
		long long next = deadline ? deadline : panel_check;
		if (pressed >= 0 && !shutdown_ready &&
		    (!next || pressed + hold_ms < next))
			next = pressed + hold_ms;
		long long remain = next - now_ms();
		int timeout = !next ? -1 : remain > 0 ? (int)remain : 0;
		int ready = poll(inputs, 2, timeout);
		if (ready < 0 && errno == EINTR)
			continue;
		if (ready < 0 || (inputs[0].revents | inputs[1].revents) &
		    (POLLERR | POLLHUP | POLLNVAL))
			return 1;
		long long now = now_ms();
		bool release = false;
		if (inputs[1].revents & POLLIN) {
			char events[4096];
			if (read(drm, events, sizeof(events)) < 0 && errno != EAGAIN)
				return 1;
			if (!shutdown_ready && !deadline && !panel_check)
				panel_check = now + 250;
		}
		if (panel_check && now >= panel_check) {
			char status[8];
			if (!deadline && pread(panel, status, sizeof(status), 0) >= 2 &&
			    memcmp(status, "On", 2) == 0 &&
			    ioctl(fb, FBIOBLANK, FB_BLANK_POWERDOWN) < 0) {
				perror("restore DSI powerdown");
				return 1;
			}
			panel_check = 0;
		}
		if (inputs[0].revents & POLLIN) {
			struct input_event e;
			if (read(inputs[0].fd, &e, sizeof(e)) != sizeof(e))
				return 1;
			if (e.type != EV_KEY || e.code != KEY_DISPLAYTOGGLE)
				continue;
			now = (long long)e.time.tv_sec * 1000 + e.time.tv_usec / 1000;
			if (e.value == 1 && pressed < 0)
				pressed = now;
			release = e.value == 0 && pressed >= 0;
		}
		if (release && now - pressed >= hold_ms) {
			fprintf(stderr, "power key released after %lld ms: requesting poweroff\n",
				now - pressed);
			execl("/usr/bin/systemctl", "systemctl", "--no-block", "poweroff", (char *)NULL);
			perror("systemctl");
			return 1;
		}
		if (!release && pressed >= 0 && !shutdown_ready && now - pressed >= hold_ms) {
			shutdown_ready = true;
			deadline = 0;
			panel_check = 0;
			if (set_screen(fb, vt, true) || show_shutdown_hint(fb) < 0)
				perror("cmi shutdown hint");
			else
				fputs("cmi shutdown hint shown; waiting for release\n", stderr);
		}
		if (release) {
			bool on = !deadline && !shutdown_ready;
			shutdown_ready = false;
			pressed = -1;
			if (set_screen(fb, vt, on))
				return 1;
			deadline = on ? now + timeout_ms : 0;
			panel_check = 0;
		} else if (deadline && now >= deadline) {
			if (set_screen(fb, vt, false))
				return 1;
			deadline = 0;
		}
	}
}
