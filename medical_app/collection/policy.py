"""只计算本轮应读取的条数，不接触数据库、文件或系统时钟。"""
from dataclasses import dataclass
from datetime import timedelta


def validate_interval(minutes):
    # bool 也是 int 的子类，必须显式拒绝 true 和 false。
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("自动采集时间间隔需为 1 至 1440 分钟的整数")


# 采集策略只保存本轮配置，不持有数据库连接或文件游标。
@dataclass(frozen=True)
class CollectionPolicy:
    # 冻结配置，避免采集过程中间隔或批量上限被改写。
    interval: timedelta
    minimum: int
    maximum: int

    # 计算本轮应读条数，文件读取和事务提交由调用方负责。
    def plan(self, method, *, elapsed, enabled, remaining, seed_count, requested, randint):
        """elapsed 为 None 表示尚无版本。返回 0 表示只提交心跳，不新增版本。"""
        # 调用方传入时间差和随机函数，测试可固定这两个输入。
        # 首次装载使用种子集，之后的增量采集才从采集池取数。
        if elapsed is None:
            return seed_count
        # 重启时已有首批数据，跳过初始化，避免重复导入种子集。
        if method == "initial" or remaining <= 0:
            return 0
        # 手动采集不受定时开关影响，两个入口都不能越过采集池末尾。
        if method == "auto" and (not enabled or elapsed < self.interval):
            return 0
        # 仅在未指定条数时，才从配置区间抽取目标值。
        target = requested if requested is not None else randint(self.minimum, self.maximum)
        # 末批可能少于最小批量，只读取池中剩余的医案。
        return min(target, remaining)
