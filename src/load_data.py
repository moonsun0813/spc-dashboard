"""讀取 SECOM 原始檔、清理，並存進 SQLite。"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "secom.db"
MISSING_THRESHOLD = 0.5


def load_raw(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """讀取兩個原始檔，合併成一張表，並依時間排序。"""
    X = pd.read_csv(raw_dir / "secom.data", sep=" ", header=None)
    X.columns = [f"s{i:03d}" for i in range(X.shape[1])]

    y = pd.read_csv(raw_dir / "secom_labels.data", sep=" ", header=None,
                    names=["label", "timestamp"])
    y["timestamp"] = pd.to_datetime(y["timestamp"], format="%d/%m/%Y %H:%M:%S")
    y["label"] = (y["label"] == 1).astype(int)

    df = pd.concat([y, X], axis=1)
    df = df.sort_values("timestamp", kind="stable").reset_index(drop=True)
    df = df.copy()
    df.insert(0, "id", range(1, len(df) + 1))
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """刪除缺值超過 50% 的感測器與常數感測器；其餘缺值不填補。"""
    sensor_cols = [c for c in df.columns if c.startswith("s")]
    missing_ratio = df[sensor_cols].isna().mean()
    std = df[sensor_cols].std()
    drop = missing_ratio[missing_ratio > MISSING_THRESHOLD].index.union(
        std[std == 0].index)
    return df.drop(columns=drop)


def save_to_db(df: pd.DataFrame, path: Path = DB_PATH) -> None:
    """存成 measurements（每筆一列）與 sensors（長格式）兩張表。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    measurements = df[["id", "timestamp", "label"]]
    sensors = df.drop(columns=["timestamp", "label"]).melt(
        id_vars="id", var_name="sensor", value_name="value")

    conn = sqlite3.connect(path)
    try:
        measurements.to_sql("measurements", conn, if_exists="replace", index=False)
        sensors.to_sql("sensors", conn, if_exists="replace", index=False)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sensor ON sensors(sensor)")
        conn.commit()
    finally:
        conn.close()


def main() -> None:
    df = clean(load_raw())
    save_to_db(df)
    n_sensors = df.shape[1] - 3
    print(f"已寫入 {DB_PATH}：{len(df)} 筆紀錄，{n_sensors} 個感測器")


if __name__ == "__main__":
    main()