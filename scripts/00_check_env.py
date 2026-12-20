import opendssdirect as dss
import numpy as np
import pandas as pd

dss.Basic.ClearAll()
dss.Text.Command("Clear")
dss.Text.Command("New Circuit.Test basekv=11 pu=1.0 phases=3 bus1=SourceBus")
dss.Text.Command("New Line.L1 bus1=SourceBus bus2=LoadBus R1=0.1 X1=0.2 Length=1")
dss.Text.Command("New Load.LD1 bus1=LoadBus kv=11 kw=500 pf=0.95")
dss.Text.Command("Solve")

bus_pu = []
for bus in dss.Circuit.AllBusNames():
    dss.Circuit.SetActiveBus(bus)
    v_ang = dss.Bus.puVmagAngle()
    bus_pu.append((bus, [round(v_ang[i], 4) for i in range(0, len(v_ang), 2)]))

print("OpenDSS:", dss.Basic.Version())
print("Converged:", dss.Solution.Converged())
print("AllBusMagPu (raw V/kV):", [round(v, 2) for v in dss.Circuit.AllBusMagPu()])
print("Bus voltages (p.u.):", bus_pu)