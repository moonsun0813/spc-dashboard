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
    
def western_electric(x: pd.Series, center: float, sigma: float) -> pd.DataFrame:
    """回傳每一點觸發了哪些規則（布林值），欄位為 rule1 ~ rule4。

    缺值本身不會觸發規則；已知的點足以滿足條件時才觸發。
    """
    if sigma <= 0:
        raise ValueError("sigma 必須大於 0")

    z = (x - center) / sigma

    def count(cond: pd.Series, window: int) -> pd.Series:
        """最近 window 個位置中，確定符合條件的點數（缺值不計入）。"""
        return cond.astype(float).rolling(window, min_periods=1).sum()

    up1, down1 = z > 1, z < -1
    up2, down2 = z > 2, z < -2
    above, below = z > 0, z < 0

    rule1 = z.abs() > 3
    rule2 = (up2 & (count(up2, 3) >= 2)) | (down2 & (count(down2, 3) >= 2))
    rule3 = (up1 & (count(up1, 5) >= 4)) | (down1 & (count(down1, 5) >= 4))
    rule4 = (count(above, 8) == 8) | (count(below, 8) == 8)

    return pd.DataFrame(
        {"rule1": rule1, "rule2": rule2, "rule3": rule3, "rule4": rule4},
        index=x.index,
    )