"""I-MR 管制圖與 Western Electric 判異規則。"""
import pandas as pd

D2 = 1.128  # 樣本數 n = 2 時的 d2 常數
D4 = 3.267  # 樣本數 n = 2 時的 D4 常數（MR 圖上限用）


def moving_range(x: pd.Series) -> pd.Series:
    """MR_i = |x_i - x_(i-1)|；只要相鄰兩點有一個是缺值，該 MR 就是缺值。"""
    return x.diff().abs()


def imr_limits(x: pd.Series) -> dict:
    """用 Phase I 資料計算 I 圖與 MR 圖的管制界限。"""
    mr = moving_range(x).dropna()
    if len(mr) == 0:
        raise ValueError("至少需要兩個相鄰且非缺值的資料點")

    mr_bar = mr.mean()
    sigma = mr_bar / D2
    center = x.mean()
    return {
        "center": center,
        "sigma": sigma,
        "ucl": center + 3 * sigma,
        "lcl": center - 3 * sigma,
        "mr_bar": mr_bar,
        "mr_ucl": D4 * mr_bar,
    }