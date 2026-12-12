// SPDX-License-Identifier: GPL-2.0-only
/* Session-only CPU voltage profiles for the pinned RK3566 4.19.172 tree.
 * This BSP predates dev_pm_opp_adjust_voltage. Use the same OPP structures
 * as rockchip_system_monitor and reapply through the kernel regulator path.
 * No clock, thermal policy, boot file or regulator register writes here.
 */
#include <linux/module.h>
#include <linux/cpu.h>
#include <linux/cpufreq.h>
#include <linux/of.h>
#include <linux/pm_opp.h>
#include "drivers/opp/opp.h"

static unsigned int level;
module_param(level, uint, 0444);
static const unsigned long mhz[] = {408,600,816,1104,1416,1608,1800,1992};
/* Keep the stock 100 mV step above 1800 MHz at the live 1992 MHz OPP. */
static const unsigned int mv[][8] = {
    {825,825,825,825,900,975,1050,1150},
    {800,800,800,800,850,900,950,1050},
    {775,800,800,800,850,900,925,1025},
    {760,775,790,800,825,850,875,975},
};

static struct dev_pm_opp *opps[ARRAY_SIZE(mhz)];
static struct cpufreq_policy *policy;
static struct device *cpu;

static int update_table(unsigned int from, unsigned int to)
{
    struct opp_table *table = opps[0]->opp_table;
    int i, err = 0;

    mutex_lock(&table->lock);
    for (i = 0; i < ARRAY_SIZE(mhz); i++) {
        struct dev_pm_opp_supply *s = opps[i]->supplies;
        if (opps[i]->opp_table != table || opps[i]->rate != mhz[i]*1000000 ||
            !s || s->u_volt != mv[from][i]*1000 ||
            s->u_volt_min != s->u_volt || s->u_volt_max != 1150000) {
            err = -EINVAL;
            goto out;
        }
    }
    for (i = 0; i < ARRAY_SIZE(mhz); i++) {
        struct dev_pm_opp_supply *s = opps[i]->supplies;
        s->u_volt = s->u_volt_min = mv[to][i]*1000;
    }
out:
    mutex_unlock(&table->lock);
    return err;
}

static void release_refs(int n)
{
    while (n)
        dev_pm_opp_put(opps[--n]);
    cpufreq_cpu_put(policy);
}

static int __init sx_start(void)
{
    int i, err;
    const char *name;

    if (level >= ARRAY_SIZE(mv) ||
        of_property_read_string(of_root, "model", &name) ||
        strcmp(name, "Powkiddy RGB30"))
        return -ENODEV;
    cpu = get_cpu_device(0);
    if (!cpu)
        return -ENODEV;
    policy = cpufreq_cpu_get(0);
    if (!policy)
        return -ENODEV;
    down_write(&policy->rwsem);
    for (i = 0; i < ARRAY_SIZE(mhz); i++) {
        opps[i] = dev_pm_opp_find_freq_exact(cpu, mhz[i]*1000000, true);
        if (IS_ERR(opps[i])) {
            err = PTR_ERR(opps[i]);
            goto out;
        }
    }
    err = update_table(0, level);
    if (!err && level) {
        err = dev_pm_opp_check_rate_volt(cpu, true);
        if (err) {
            update_table(level, 0);
            dev_pm_opp_check_rate_volt(cpu, true);
        }
    }
out:
    up_write(&policy->rwsem);
    if (err)
        release_refs(i);
    return err;
}

static void __exit sx_stop(void)
{
    down_write(&policy->rwsem);
    if (level && (update_table(level, 0) || dev_pm_opp_check_rate_volt(cpu, true)))
        pr_err("rgb20sx_uv: cannot verify stock voltage restoration, reboot required\n");
    up_write(&policy->rwsem);
    release_refs(ARRAY_SIZE(mhz));
}
module_init(sx_start);
module_exit(sx_stop);
MODULE_LICENSE("GPL");
