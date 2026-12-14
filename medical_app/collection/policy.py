"""只计算本轮应读取的条数，不接触数据库、文件或系统时钟。"""
from dataclasses import dataclass
from datetime import timedelta


def validate_interval(minutes):
    # bool 也是 int 的子类，必须显式拒绝 true 和 false。
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("自动采集时间间隔需为 1 至 1440 分钟的整数")


@dataclass(frozen=True)
class CollectionPolicy:
    interval: timedelta
    minimum: int
    maximum: int

    def plan(self, method, *, elapsed, enabled, remaining, seed_count, requested, randint):
        """elapsed 为 None 表示尚无版本。返回 0 表示只提交心跳，不新增版本。"""
        # 首次装载使用种子集，之后的增量采集才从采集池取数。
        if elapsed is None:
            return seed_count
        if method == "initial" or remaining <= 0:
            return 0
        # 手动采集不受定时开关影响，两个入口都不能越过采集池末尾。
        if method == "auto" and (not enabled or elapsed < self.interval):
            return 0
        target = requested if requested is not None else randint(self.minimum, self.maximum)
        return min(target, remaining)
