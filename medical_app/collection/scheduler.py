"""Run with python -m medical_app.collection.scheduler after the web service has initialized."""

import logging
import time
from medical_app.common.db import connect
from medical_app.collection.dataset import collect, now


def run():
    collect("initial")
    print("自动采集服务已启动，请在医案管理中开启自动采集。", flush=True)
    # 每次轮询只检查是否到期，真正的采集间隔由策略结合上次提交时间判断。
    while True:
        try:
            collect("auto")
        except Exception:
            logging.exception("采集失败，稍后重试")
            # 原采集事务失败后另开连接记录故障，保留上次成功的进度。
            try:
                with connect() as c, c.cursor() as q:
                    q.execute("UPDATE tcm_state SET failed=1,scheduler_seen=%s WHERE id=1", (now(),))
                    c.commit()
            except Exception:
                logging.exception("状态更新失败")
        time.sleep(10)


if __name__ == "__main__":
    run()
