// SPDX-License-Identifier: GPL-2.0-only
/* 2026-12-31: append the local Q6 init-top overlay only to its paired initrd. */
#include <command.h>
#include <env.h>
#include <mapmem.h>
#include <u-boot/sha256.h>
#include "raphael-q6-data.h"

static int append_q6(struct cmd_tbl *cmdtp, int flag, int argc, char *const argv[])
{
	const char *file = env_get("initrd_file");
	ulong addr = env_get_hex("ramdisk_addr_r", 0);
	ulong size = env_get_hex("filesize", 0);
	ulong offset = (size + 3) & ~3UL;
	unsigned char digest[SHA256_SUM_LEN];
	unsigned char *buf;

	if (!file || !addr || !size || size > 0x8000000)
		return CMD_RET_FAILURE;
	if (strcmp(file, Q6_INITRD))
		return env_set_hex("rd_size", size) ? CMD_RET_FAILURE : CMD_RET_SUCCESS;
	if (offset + sizeof(q6_overlay) > 0x8000000)
		return CMD_RET_FAILURE;

	buf = map_sysmem(addr, offset + sizeof(q6_overlay));
	sha256_csum_wd(buf, size, digest, CHUNKSZ_SHA256);
	if (memcmp(digest, initrd_sha, sizeof(digest))) {
		unmap_sysmem(buf);
		printf("Q6 initrd SHA-256 mismatch\n");
		return CMD_RET_FAILURE;
	}
	memset(buf + size, 0, offset - size);
	memcpy(buf + offset, q6_overlay, sizeof(q6_overlay));
	unmap_sysmem(buf);
	return env_set_hex("rd_size", offset + sizeof(q6_overlay)) ?
		CMD_RET_FAILURE : CMD_RET_SUCCESS;
}

U_BOOT_CMD(raphael_q6, 1, 0, append_q6, "pair the Q6 overlay with the initrd", "");
