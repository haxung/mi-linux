// SPDX-License-Identifier: GPL-2.0-or-later
/* Sample the PMIC key without consuming input from the boot menu keyboard. */
#include <button.h>
#include <command.h>
#include <linux/delay.h>
#include <linux/string.h>
#include <time.h>

static int do_raphael_menu_key(struct cmd_tbl *cmdtp, int flag, int argc,
			       char *const argv[])
{
	struct udevice *key;
	unsigned long start;
	int state;

	if (argc != 2)
		return CMD_RET_USAGE;
	if (button_get_by_label("Volume Down", &key))
		return CMD_RET_FAILURE;

	if (!strcmp(argv[1], "press")) {
		start = get_timer(0);
		do {
			state = button_get_state(key);
			if (state == BUTTON_ON)
				return CMD_RET_SUCCESS;
			if (state != BUTTON_OFF)
				return CMD_RET_FAILURE;
			mdelay(40);
		} while (get_timer(start) < 4000);
		return CMD_RET_FAILURE;
	}

	if (!strcmp(argv[1], "release")) {
		do {
			mdelay(40);
			state = button_get_state(key);
		} while (state == BUTTON_ON);
		return state == BUTTON_OFF ? CMD_RET_SUCCESS : CMD_RET_FAILURE;
	}

	return CMD_RET_USAGE;
}

U_BOOT_CMD(raphael_menu_key, 2, 0, do_raphael_menu_key,
	   "read Raphael's volume-down menu key", "press | release");
