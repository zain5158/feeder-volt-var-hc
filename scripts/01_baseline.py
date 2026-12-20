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

dss.Text.Command("New PVSystem.PV5 phases=3 bus1=Bus5 kv=0.415 kVA=120 Pmpp=110 irradiance=0")
dss.Text.Command("New PVSystem.PV6 phases=3 bus1=Bus6 kv=0.415 kVA=150 Pmpp=140 irradiance=0")
dss.Text.Command("New Load.EV6 phases=3 bus1=Bus6 kv=0.415 kw=90 pf=0.98 model=1")

bus_names = [f"bus{i}" for i in range(1, 7)]
v_matrix = np.zeros((len(bus_names), 96))
sub_kw = np.zeros(96)

for step in range(96):
    dss.Text.Command(f"Set LoadMult={load_curve[step]:.4f}")
    dss.Text.Command(f"PVSystem.PV5.irradiance={pv_curve[step]:.4f}")
    dss.Text.Command(f"PVSystem.PV6.irradiance={pv_curve[step]:.4f}")
    dss.Text.Command(f"Load.EV6.kw={(90.0 * ev_curve[step]):.2f}")
    dss.Solution.Solve()

    if not dss.Solution.Converged():
        raise RuntimeError(f"Did not converge at step {step}")

    for b_idx, b_name in enumerate(bus_names):
        dss.Circuit.SetActiveBus(b_name)
        pu_vals = dss.Bus.puVmagAngle()[::2]
        v_matrix[b_idx, step] = np.mean(pu_vals)

    p_total_kw, _ = dss.Circuit.TotalPower()
    sub_kw[step] = -p_total_kw

df_v = pd.DataFrame(v_matrix, index=bus_names, columns=[f"{h:05.2f}h" for h in t_hours])
df_v.to_csv(RESULTS_DIR / "baseline_voltages_pu.csv")

summary = pd.DataFrame([{
    "max_v_pu": round(float(v_matrix.max()), 4),
    "min_v_pu": round(float(v_matrix.min()), 4),
    "steps_above_1.05pu": int((v_matrix.max(axis=0) > 1.05).sum()),
    "reverse_flow_steps": int((sub_kw < 0).sum()),
    "peak_reverse_kw": round(float(sub_kw.min()), 2),
}])
summary.to_csv(RESULTS_DIR / "baseline_summary.csv", index=False)

plt.figure(figsize=(11, 4.2))
sns.heatmap(v_matrix, yticklabels=bus_names, cmap="RdYlBu_r", vmin=0.92, vmax=1.08,
            cbar_kws={"label": "Voltage (p.u.)"})
xticks = np.arange(0, 96, 8)
plt.xticks(xticks, [f"{int(t_hours[i]):02d}:00" for i in xticks], rotation=0)
plt.title("Baseline Feeder Voltage Profile (Uncontrolled)")
plt.xlabel("Time of Day")
plt.ylabel("Bus")
plt.tight_layout()
plt.savefig(RESULTS_DIR / "voltage_heatmap_before.png", dpi=200)
plt.close()

print(summary.to_string(index=False))
