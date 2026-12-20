# Feeder Hosting-Capacity & Volt-VAR Study (OpenDSS + Python)

Closed-loop 24-hour (15-minute, 96-step) distribution voltage and hosting-capacity study on a 3-phase radial feeder (`Bus1`–`Bus6`, 11 kV / 0.415 kV OLTC transformer, `Cap3` capacitor bank) with clustered tail-end rooftop PV (`PV5`, `PV6`) and an evening EV fast-charging node (`EV6`, 90 kW).

## Results Summary
| Case | Max Voltage (p.u.) | Min Voltage (p.u.) | Steps > 1.05 p.u. | Steps < 0.95 p.u. | Peak Reverse Flow (kW) | Curtailed Energy (kWh) | OLTC Tap Changes |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Baseline (Uncontrolled) | 1.1840 | 0.7606 | 31 | — | -151.20 | — | — |
| Coordinated Control | 1.0567 | 0.8868 | 6 | 20 | -115.93 | 6.09 | 11 |

![Before vs After Voltage Heatmaps](results/voltage_comparison_side_by_side.png)

## Control Architecture (`scripts/02_volt_var_opt.py`)
1. **Fast layer (Volt-VAR):** PV inverters absorb/inject reactive power within kVA headroom around a 0.97–1.03 p.u. deadband.
2. **Slow layer (Cap + OLTC):** Switches `Cap3` off during high-export overvoltage, restores it for evening sag, and applies dwell-gated tap moves to limit mechanical wear.
3. **Fallback (Volt-Watt):** Trims active power only if voltage still exceeds 1.05 p.u.

## Key Engineering Takeaway
Coordinated Volt-VAR, capacitor switching, and OLTC tap control cut peak overvoltage by **0.1273 p.u.** and reduced curtailment to **6.09 kWh/day**, but physics still limits evening EV charging on a radial LV tail (`0.8868 p.u.` min). Raising hosting capacity further requires conductor reinforcement, better phase balancing, or scheduled/throttled EV charging.