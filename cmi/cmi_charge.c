// SPDX-License-Identifier: GPL-2.0-only
/* Wired SMB5 charging on the cmi headless image. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/power_supply.h>
#include <linux/regmap.h>
#include <linux/workqueue.h>
#include <soc/qcom/qcom-spmi-pmic.h>

#define CHARGING_ENABLE_CMD 0x1042
#define ENABLE_CHARGING BIT(0)
#define USBIN_INT_RT_STS 0x1310
#define USBIN_PLUGIN BIT(4)
#define TYPEC_MISC_STATUS 0x150b
#define TYPEC_SOURCE_MODE BIT(6)

struct cmi_charge {
	struct device *dev;
	struct regmap *map;
	struct power_supply *gauge;
	struct delayed_work work;
	bool hold;
	bool closed_by_policy;
};

static void cmi_sample(struct work_struct *work)
{
	struct cmi_charge *ctl = container_of(to_delayed_work(work),
					      struct cmi_charge, work);
	union power_supply_propval soc;
	unsigned int cmd;
	bool changed;
	int ret;

	ret = power_supply_get_property(ctl->gauge, POWER_SUPPLY_PROP_CAPACITY, &soc);
	if (ret || soc.intval < 0 || soc.intval > 100) {
		dev_err_ratelimited(ctl->dev, "invalid battery sample (%d), holding charge\n", ret);
		ctl->hold = true;
	} else if (soc.intval >= 80) {
		ctl->hold = true;
	} else if (soc.intval <= 50) {
		ctl->hold = false;
	}

	/* Release only a gate this policy closed. Other inhibit sources belong
	 * to firmware; the PMIC still owns temperature, voltage and current limits.
	 */
	if (!ctl->hold && !ctl->closed_by_policy)
		goto next_sample;
	ret = regmap_update_bits_check(ctl->map, CHARGING_ENABLE_CMD, ENABLE_CHARGING,
				       ctl->hold ? 0 : ENABLE_CHARGING, &changed);
	if (!ret) {
		if (changed && ctl->hold)
			ctl->closed_by_policy = true;
		ret = regmap_read(ctl->map, CHARGING_ENABLE_CMD, &cmd);
	}
	if (ret || (!!(cmd & ENABLE_CHARGING) == ctl->hold)) {
		dev_err_ratelimited(ctl->dev, "SMB5 charge command readback failed (%d)\n", ret);
	} else {
		if (!ctl->hold)
			ctl->closed_by_policy = false;
		if (changed)
			dev_info(ctl->dev, "SMB5 charge gate %s\n", ctl->hold ? "closed" : "open");
	}

next_sample:
	schedule_delayed_work(&ctl->work, msecs_to_jiffies(10000));
}

static ssize_t charge_gate_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct cmi_charge *ctl = dev_get_drvdata(dev);
	unsigned int cmd;
	int ret = regmap_read(ctl->map, CHARGING_ENABLE_CMD, &cmd);

	if (ret)
		return ret;
	return sysfs_emit(buf, "%s\n", cmd & ENABLE_CHARGING ? "open" : "closed");
}
static DEVICE_ATTR_RO(charge_gate);

static ssize_t usb_present_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct cmi_charge *ctl = dev_get_drvdata(dev);
	unsigned int usbin, typec;
	int ret;

	ret = regmap_read(ctl->map, USBIN_INT_RT_STS, &usbin);
	if (ret)
		return ret;
	ret = regmap_read(ctl->map, TYPEC_MISC_STATUS, &typec);
	if (ret)
		return ret;
	return sysfs_emit(buf, "%u\n", !!(usbin & USBIN_PLUGIN) && !(typec & TYPEC_SOURCE_MODE));
}
static DEVICE_ATTR_RO(usb_present);

static struct attribute *cmi_attrs[] = {
	&dev_attr_charge_gate.attr,
	&dev_attr_usb_present.attr,
	NULL,
};
ATTRIBUTE_GROUPS(cmi);

static int cmi_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	const struct qcom_spmi_pmic *pmic = qcom_pmic_get(dev);
	struct cmi_charge *ctl;
	unsigned int cmd;
	int ret;

	if (IS_ERR(pmic))
		return PTR_ERR(pmic);
	if (pmic->subtype != PM8150B_SUBTYPE)
		return -ENODEV;
	ctl = devm_kzalloc(dev, sizeof(*ctl), GFP_KERNEL);
	if (!ctl)
		return -ENOMEM;
	ctl->dev = dev;
	ctl->map = dev_get_regmap(dev->parent, NULL);
	if (!ctl->map)
		return -ENODEV;
	ctl->gauge = devm_power_supply_get_by_reference(dev, "fuel-gauge");
	if (IS_ERR_OR_NULL(ctl->gauge))
		return dev_err_probe(dev, ctl->gauge ? PTR_ERR(ctl->gauge) : -EPROBE_DEFER,
				     "waiting for cmi gauge\n");
	ret = regmap_read(ctl->map, CHARGING_ENABLE_CMD, &cmd);
	if (ret)
		return ret;
	if (!(cmd & ENABLE_CHARGING))
		dev_warn(dev, "SMB5 already disabled on handoff, waiting for firmware enable\n");
	ctl->hold = true;
	platform_set_drvdata(pdev, ctl);
	INIT_DELAYED_WORK(&ctl->work, cmi_sample);
	schedule_delayed_work(&ctl->work, 0);
	return 0;
}

static void cmi_stop(struct platform_device *pdev)
{
	struct cmi_charge *ctl = platform_get_drvdata(pdev);

	cancel_delayed_work_sync(&ctl->work);
	if (ctl->closed_by_policy &&
	    regmap_update_bits(ctl->map, CHARGING_ENABLE_CMD, ENABLE_CHARGING, ENABLE_CHARGING))
		dev_err(&pdev->dev, "failed to restore firmware charge gate\n");
}

static void cmi_remove(struct platform_device *pdev)
{
	cmi_stop(pdev);
}

static const struct of_device_id cmi_ids[] = {
	{ .compatible = "xiaomi,cmi-charge-window" }, {}
};
MODULE_DEVICE_TABLE(of, cmi_ids);

static struct platform_driver cmi_driver = {
	.probe = cmi_probe,
	.remove = cmi_remove,
	.shutdown = cmi_stop,
	.driver = { .name = "cmi-charge", .of_match_table = cmi_ids, .dev_groups = cmi_groups },
};
module_platform_driver(cmi_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("cmi SMB5 50-80 percent wired charge window");
