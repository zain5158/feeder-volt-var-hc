from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import opendssdirect as dss

ROOT = Path(r"C:\feeder-volt-var-hc")
DSS_FILE = (ROOT / "dss" / "Master.dss").as_posix()
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

dss.Basic.ClearAll()
dss.Text.Command(f'Compile "{DSS_FILE}"')

t_hours = np.arange(96) * 0.25
pv_curve = np.where(
    (t_hours >= 6.0) & (t_hours <= 18.0),
    np.maximum(0.0, np.sin((t_hours - 6.0) * np.pi / 12.0)) ** 1.2,
    0.0,
)
load_curve = 0.35 + 0.55 * np.exp(-0.5 * ((t_hours - 19.5) / 2.4) ** 2)
ev_curve = np.where((t_hours >= 18.0) & (t_hours <= 22.5), 1.0, 0.0)

pv_specs = {
    "PV5": {"bus": "Bus5", "kva": 120.0, "pmpp": 110.0},
    "PV6": {"bus": "Bus6", "kva": 150.0, "pmpp": 140.0},
}
for name, spec in pv_specs.items():
    dss.Text.Command(
        f"New PVSystem.{name} phases=3 bus1={spec['bus']} kv=0.415 "
        f"kVA={spec['kva']} Pmpp={spec['pmpp']} irradiance=0"
    )
dss.Text.Command("New Load.EV6 phases=3 bus1=Bus6 kv=0.415 kw=90 pf=0.98 model=1")

bus_names = [f"bus{i}" for i in range(1, 7)]
v_matrix = np.zeros((len(bus_names), 96))
sub_kw = np.zeros(96)
tap_trace = np.zeros(96)
curtailed_kwh = 0.0
tap_changes = 0
prev_tap = 1.0
high_v_streak = 0
low_v_streak = 0
cap_state = True

def feeder_minmax_pu():
    vals = []
    for b_name in bus_names:
        dss.Circuit.SetActiveBus(b_name)
        vals.append(float(np.mean(dss.Bus.puVmagAngle()[::2])))
    return min(vals), max(vals), vals

for step in range(96):
    dss.Text.Command(f"Set LoadMult={load_curve[step]:.4f}")
    dss.Text.Command(f"Load.EV6.kw={(90.0 * ev_curve[step]):.2f}")

    # Reset PV headroom and capacitor state for this step
    for name, spec in pv_specs.items():
        dss.Text.Command(
            f"PVSystem.{name}.irradiance={pv_curve[step]:.4f} "
            f"Pmpp={spec['pmpp']} kvar=0"
        )
    dss.Text.Command(f"Capacitor.Cap3.enabled={'True' if cap_state else 'False'}")
    dss.Solution.Solve()

    # 1. Fast layer: local Volt-VAR at PV buses
    for name, spec in pv_specs.items():
        dss.Circuit.SetActiveBus(spec["bus"])
        v_bus = float(np.mean(dss.Bus.puVmagAngle()[::2]))
        p_avail = spec["pmpp"] * pv_curve[step]
        q_max = float(np.sqrt(max(spec["kva"] ** 2 - p_avail ** 2, 0.0)))
        if v_bus > 1.03:
            q_cmd = -min(q_max, (v_bus - 1.03) / 0.07 * q_max)
        elif v_bus < 0.97:
            q_cmd = min(q_max, (0.97 - v_bus) / 0.07 * q_max)
        else:
            q_cmd = 0.0
        dss.Text.Command(f"PVSystem.{name}.kvar={q_cmd:.2f}")
    dss.Solution.Solve()

    min_v_now, max_v_now, _ = feeder_minmax_pu()

    # 2. Slow layer: capacitor switching + dwell-gated OLTC tap moves
    if max_v_now > 1.045 and cap_state:
        cap_state = False
        dss.Text.Command("Capacitor.Cap3.enabled=False")
        dss.Solution.Solve()
    elif min_v_now < 0.96 and not cap_state:
        cap_state = True
        dss.Text.Command("Capacitor.Cap3.enabled=True")
        dss.Solution.Solve()

    min_v_now, max_v_now, _ = feeder_minmax_pu()
    new_tap = prev_tap
    if max_v_now > 1.05:
        high_v_streak += 1
        low_v_streak = 0
        if high_v_streak >= 2 and prev_tap > 0.92:
            new_tap = round(prev_tap - 0.025, 4)
            high_v_streak = 0
    elif min_v_now < 0.95:
        low_v_streak += 1
        high_v_streak = 0
        if low_v_streak >= 2 and prev_tap < 1.08:
            new_tap = round(prev_tap + 0.025, 4)
            low_v_streak = 0
    else:
        high_v_streak = 0
        low_v_streak = 0
        if min_v_now > 1.02 and prev_tap > 1.0:
            new_tap = round(prev_tap - 0.0125, 4)

    if new_tap != prev_tap:
        prev_tap = new_tap
        dss.Text.Command(f"Transformer.SubXF.Taps=[1.0,{prev_tap}]")
        tap_changes += 1
        dss.Solution.Solve()

    tap_trace[step] = prev_tap

    # 3. Fallback: Volt-Watt curtailment only if overvoltage remains
    for _ in range(5):
        _, max_check, _ = feeder_minmax_pu()
        if max_check <= 1.05:
            break
        for name, spec in pv_specs.items():
            dss.Circuit.SetActiveElement(f"PVSystem.{name}")
            p_now = abs(dss.CktElement.Powers()[0])
            p_new = max(0.0, p_now * 0.85)
            curtailed_kwh += max(0.0, (p_now - p_new) * 0.25)
            dss.Text.Command(f"PVSystem.{name}.Pmpp={p_new:.2f}")
        dss.Solution.Solve()

    _, _, bus_v_final = feeder_minmax_pu()
    v_matrix[:, step] = bus_v_final

    p_total_kw, _ = dss.Circuit.TotalPower()
    sub_kw[step] = -p_total_kw

df_v = pd.DataFrame(v_matrix, index=bus_names, columns=[f"{h:05.2f}h" for h in t_hours])
df_v.to_csv(RESULTS_DIR / "controlled_voltages_pu.csv")

summary = pd.DataFrame([{
    "max_v_pu": round(float(v_matrix.max()), 4),
    "min_v_pu": round(float(v_matrix.min()), 4),
    "steps_above_1.05pu": int((v_matrix.max(axis=0) > 1.05).sum()),
    "steps_below_0.95pu": int((v_matrix.min(axis=0) < 0.95).sum()),
    "curtailed_kwh": round(curtailed_kwh, 2),
    "tap_changes": tap_changes,
    "peak_reverse_kw": round(float(sub_kw.min()), 2),
}])
summary.to_csv(RESULTS_DIR / "controlled_summary.csv", index=False)

plt.figure(figsize=(11, 4.2))
sns.heatmap(
    v_matrix,
    yticklabels=bus_names,
    cmap="RdYlBu_r",
    vmin=0.92,
    vmax=1.08,
    cbar_kws={"label": "Voltage (p.u.)"},
)
xticks = np.arange(0, 96, 8)
plt.xticks(xticks, [f"{int(t_hours[i]):02d}:00" for i in xticks], rotation=0)
plt.title("Controlled Feeder Voltage Profile (Volt-VAR + Cap + OLTC)")
plt.xlabel("Time of Day")
plt.ylabel("Bus")
plt.tight_layout()
plt.savefig(RESULTS_DIR / "voltage_heatmap_after.png", dpi=200)
plt.close()

print(summary.to_string(index=False))
