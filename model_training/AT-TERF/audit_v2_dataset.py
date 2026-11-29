
import pandas as pd
import numpy as np

df = pd.read_csv("data/at_terf_v2_sequences.csv")

print("\n========== DATASET OVERVIEW ==========")
print("Shape:", df.shape)
print("\nMissing values:")
print(df.isnull().sum().sum())

print("\n========== ATTACK DISTRIBUTION ==========")
print(df["Attack_Type"].value_counts())

print("\n========== MALICIOUS NODE DISTRIBUTION ==========")
print(df.groupby("Is_Malicious_Node")["Node_ID"].nunique())

print("\n========== INTERFERENCE ANALYSIS ==========")
print(pd.crosstab(
    df["Interference"],
    df["Attack_Type"],
    margins=True
))

print("\n========== ATTACK ACTIVITY ==========")
print(pd.crosstab(
    df["Is_Malicious_Node"],
    df["Is_Attack"],
    margins=True
))

print("\n========== FEATURE MEANS BY ATTACK TYPE ==========")
features = [
    "Energy",
    "Direct_Trust",
    "Energy_Trust",
    "Control_Trust",
    "Composite_Trust",
    "DATA_S",
    "DATA_R",
    "DATA_F",
    "DATA_D",
    "ADV_S",
    "JOIN_S",
    "SCH_S"
]

print(df.groupby("Attack_Type")[features].mean().round(3))

print("\n========== ENERGY RANGE ==========")
print(df.groupby("Attack_Type")["Energy"].agg(
    ["min", "mean", "max"]
).round(3))

print("\n========== NODE ENERGY CHECK ==========")
print(df.groupby("Node_ID")["Energy"].agg(
    ["min", "mean", "max"]
).round(3).head(10))

print("\n========== DUPLICATE CHECK ==========")
print("Duplicate rows:", df.duplicated().sum())

print("\n========== NON-FINITE VALUES ==========")
numeric = df.select_dtypes(include=np.number)
print("Non-finite values:", (~np.isfinite(numeric)).sum().sum())
