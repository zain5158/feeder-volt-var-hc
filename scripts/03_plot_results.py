from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(r"C:\feeder-volt-var-hc")
RESULTS_DIR = ROOT / "results"

before_df = pd.read_csv(RESULTS_DIR / "baseline_voltages_pu.csv", index_col=0)
after_df = pd.read_csv(RESULTS_DIR / "controlled_voltages_pu.csv", index_col=0)
base_sum = pd.read_csv(RESULTS_DIR / "baseline_summary.csv")
ctrl_sum = pd.read_csv(RESULTS_DIR / "controlled_summary.csv")

t_hours = np.arange(96) * 0.25
xticks = np.arange(0, 96, 8)
xtick_labels = [f"{int(t_hours[i]):02d}:00" for i in xticks]

fig, axes = plt.subplots(1, 2, figsize=(15, 4.4), sharey=True)
sns.heatmap(
    before_df.values, ax=axes[0], yticklabels=before_df.index,
    cmap="RdYlBu_r", vmin=0.88, vmax=1.12, cbar=False
)
axes[0].set_title("Before Control (Uncontrolled)")
axes[0].set_xticks(xticks)
axes[0].set_xticklabels(xtick_labels)
axes[0].set_xlabel("Time of Day")
axes[0].set_ylabel("Bus")

hm = sns.heatmap(
    after_df.values, ax=axes[1], yticklabels=after_df.index,
    cmap="RdYlBu_r", vmin=0.88, vmax=1.12, cbar_kws={"label": "Voltage (p.u.)"}
)
axes[1].set_title("After Control (Volt-VAR + Cap + OLTC)")
axes[1].set_xticks(xticks)
axes[1].set_xticklabels(xtick_labels)
axes[1].set_xlabel("Time of Day")

plt.suptitle("24-Hour Radial Feeder Voltage Profiles (15-min Resolution)", y=1.02)
plt.tight_layout()
plt.savefig(RESULTS_DIR / "voltage_comparison_side_by_side.png", dpi=220, bbox_inches="tight")
plt.close()

combined = pd.concat(
    [base_sum.assign(case="baseline"), ctrl_sum.assign(case="controlled")],
    ignore_index=True,
)
combined = combined[["case"] + [c for c in combined.columns if c != "case"]]
combined.to_csv(RESULTS_DIR / "hosting_capacity_summary.csv", index=False)

print(combined.to_string(index=False))
print(f"Saved: {RESULTS_DIR / 'voltage_comparison_side_by_side.png'}")
