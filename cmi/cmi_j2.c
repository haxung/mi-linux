// SPDX-License-Identifier: GPL-2.0-only
/* Xiaomi J2 38:0c:0a command-mode OLED, cmi overlay 24, 60 Hz mode. */
#include <linux/delay.h>
#include <linux/gpio/consumer.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/unaligned.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_modes.h>
#include <drm/drm_panel.h>
#include <drm/display/drm_dsc.h>
#include <drm/display/drm_dsc_helper.h>

struct cmi_j2 {
	struct drm_panel panel;
	struct mipi_dsi_device *dsi;
	struct gpio_desc *reset;
	struct drm_dsc_config dsc;
};

/* Downstream packet headers carry type, VC/flags, delay and BE16 length.
 * The 0x39 packet starting with 0x0a is the panel vendor's DSC payload.
 */
static int send_sequence(struct cmi_j2 *j, const char *name)
{
	int left, ret;
	const u8 *seq = of_get_property(j->dsi->dev.of_node, name, &left);

	if (!seq)
		return -EINVAL;
	while (left >= 7) {
		const u8 *data = seq + 7;
		unsigned int len = get_unaligned_be16(seq + 5);
		if (!len || len > left - 7)
			return -EINVAL;
		switch (seq[0]) {
		case 0x07:
			ret = mipi_dsi_compression_mode(j->dsi, data[0] == 1);
			break;
		case 0x05:
			ret = mipi_dsi_dcs_write(j->dsi, data[0], NULL, 0);
			break;
		case 0x15:
		case 0x39:
			ret = mipi_dsi_dcs_write_buffer(j->dsi, data, len);
			break;
		default:
			return -EINVAL;
		}
		if (ret < 0) {
			dev_err(&j->dsi->dev, "%s packet %02x/%02x failed: %d\n",
				name, seq[0], data[0], ret);
			return ret;
		}
		if (seq[4])
			msleep(seq[4]);
		seq += 7 + len;
		left -= 7 + len;
	}
	return left ? -EINVAL : 0;
}

static int j2_prepare(struct drm_panel *panel)
{
	struct cmi_j2 *j = container_of(panel, struct cmi_j2, panel);
	struct drm_dsc_picture_parameter_set pps;
	int ret;

	gpiod_set_value_cansleep(j->reset, 0);
	usleep_range(1000, 1500);
	gpiod_set_value_cansleep(j->reset, 1);
	usleep_range(6000, 7000);
	drm_dsc_pps_payload_pack(&pps, &j->dsc);
	ret = mipi_dsi_compression_mode(j->dsi, true);
	if (!ret)
		ret = mipi_dsi_picture_parameter_set(j->dsi, &pps);
	if (!ret)
		ret = send_sequence(j, "xiaomi,on-sequence");
	if (ret)
		gpiod_set_value_cansleep(j->reset, 0);
	return ret;
}

static int j2_enable(struct drm_panel *panel)
{
	struct cmi_j2 *j = container_of(panel, struct cmi_j2, panel);
	/* Factory initial level, 307 out of 2047, most significant byte first. */
	int ret = mipi_dsi_dcs_set_display_brightness_large(j->dsi, 307);

	return ret < 0 ? ret : 0;
}

static int j2_unprepare(struct drm_panel *panel)
{
	struct cmi_j2 *j = container_of(panel, struct cmi_j2, panel);
	int ret = send_sequence(j, "xiaomi,off-sequence");

	gpiod_set_value_cansleep(j->reset, 0);
	return ret;
}

static int j2_modes(struct drm_panel *panel, struct drm_connector *connector)
{
	static const struct drm_display_mode timing = {
		.clock = 235655, .hdisplay = 1080, .hsync_start = 1096,
		.hsync_end = 1104, .htotal = 1112, .vdisplay = 2340,
		.vsync_start = 2940, .vsync_end = 2972, .vtotal = 3532,
		.type = DRM_MODE_TYPE_DRIVER | DRM_MODE_TYPE_PREFERRED,
	};
	struct drm_display_mode *mode = drm_mode_duplicate(connector->dev, &timing);

	if (!mode)
		return -ENOMEM;
	drm_mode_set_name(mode);
	drm_mode_probed_add(connector, mode);
	connector->display_info.width_mm = 71;
	connector->display_info.height_mm = 154;
	return 1;
}

static const struct drm_panel_funcs j2_ops = {
	.prepare = j2_prepare, .enable = j2_enable,
	.unprepare = j2_unprepare, .get_modes = j2_modes,
};

static int j2_probe(struct mipi_dsi_device *dsi)
{
	struct cmi_j2 *j;
	int ret;

	j = devm_drm_panel_alloc(&dsi->dev, struct cmi_j2, panel,
				 &j2_ops, DRM_MODE_CONNECTOR_DSI);
	if (IS_ERR(j))
		return PTR_ERR(j);
	j->reset = devm_gpiod_get(&dsi->dev, "reset", GPIOD_OUT_LOW);
	if (IS_ERR(j->reset))
		return dev_err_probe(&dsi->dev, PTR_ERR(j->reset), "panel reset\n");
	j->dsi = dsi;
	/* The reset release and the first command both need a live DSI host. */
	j->panel.prepare_prev_first = true;
	j->dsc = (struct drm_dsc_config){
		.dsc_version_major = 1, .dsc_version_minor = 1,
		.slice_count = 2, .slice_width = 540, .slice_height = 65,
		.bits_per_component = 8, .bits_per_pixel = 8 << 4,
		.block_pred_enable = true,
	};
	dsi->dsc = &j->dsc;
	dsi->lanes = 4;
	dsi->format = MIPI_DSI_FMT_RGB888;
	dsi->mode_flags = MIPI_DSI_MODE_LPM | MIPI_DSI_CLOCK_NON_CONTINUOUS;
	mipi_dsi_set_drvdata(dsi, j);
	drm_panel_add(&j->panel);
	ret = mipi_dsi_attach(dsi);
	if (ret)
		drm_panel_remove(&j->panel);
	return ret;
}

static void j2_remove(struct mipi_dsi_device *dsi)
{
	struct cmi_j2 *j = mipi_dsi_get_drvdata(dsi);

	mipi_dsi_detach(dsi);
	drm_panel_remove(&j->panel);
}

static const struct of_device_id j2_ids[] = {
	{ .compatible = "xiaomi,cmi-j2-38-0c-0a" }, {}
};
MODULE_DEVICE_TABLE(of, j2_ids);
static struct mipi_dsi_driver j2_driver = {
	.probe = j2_probe, .remove = j2_remove,
	.driver = { .name = "cmi-j2", .of_match_table = j2_ids },
};
module_mipi_dsi_driver(j2_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Xiaomi cmi J2 command-mode OLED");
