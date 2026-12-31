"""Allocate recorded work using operator-supplied local prices, no network calls."""

import json
import os
from pathlib import Path


def allocation(k, seconds, wh, device, tariff, fx, hours):
    if min(k, seconds, device, tariff, fx, hours) <= 0 or wh < 0:
        raise ValueError("Expected valid positive units")
    hardware = device * seconds / (3600 * hours)
    power = tariff * wh / 1000
    return dict(
        active_hours=hours,
        hardware_inr=hardware,
        energy_inr=power,
        total_inr=hardware + power,
        per_1000_inr=(hardware + power) * 1000 / k,
        per_1000_usd=(hardware + power) * 1000 / (fx * k),
    )


def run():
    device = float(os.environ["DEVICE_INR"])
    tariff = float(os.environ["KWH_INR"])
    fx = 92.84
    data = json.loads(Path("reports/volume.json").read_text())
    w = data["sampled_wh"] / data["elapsed_s"] * 3600
    result = dict(
        inr_per_usd=fx,
        fx_date="2026-12-24",
        fx_source="https://fred.stlouisfed.org/series/DEXINUS",
        sampled_avg_w=w,
    )
    workloads = {"volume": data}
    workloads.update(json.loads(Path("reports/recheck-cost.json").read_text()))
    for name, row in workloads.items():
        k = row["kept"]
        wh = row.get("sampled_wh") or row.get("whole_device_wh")
        result[name] = dict(
            kept=k,
            elapsed_s=row["elapsed_s"],
            measured_energy=bool(wh),
            energy_wh=wh or w * row["elapsed_s"] / 3600,
            api_usd=0,
        )
        if k:
            result[name]["allocations"] = [
                allocation(
                    k,
                    row["elapsed_s"],
                    result[name]["energy_wh"],
                    device,
                    tariff,
                    fx,
                    h,
                )
                for h in (6000, 2000)
            ]
    Path("reports/accounting.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()
