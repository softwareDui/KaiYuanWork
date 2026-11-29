import logging
import time
from medical_app.collection.haodf import DISEASES
from medical_app.collection.service import Unavailable, run
from datetime import datetime

# 配置日志 - 简化输出
logging.basicConfig(
    level=logging.WARNING,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('crawler_scheduler')

# 疾病类型列表，用于定时爬取
disease_types = list(DISEASES)

# 上次爬取时间记录
last_crawl_times = {}

class CrawlerScheduler:
    """爬虫调度器"""
    
    def crawl_disease(self, disease_name, pages=3):
        """兼容原有调用，复用网页手动采集的互斥与增量入库规则。"""
        try:
            result = run(disease_name, 'manual', pages)
        except Unavailable as exc:
            logger.info("%s：%s", disease_name, exc)
            return False
        last_crawl_times[disease_name] = datetime.now()
        return result['success']

    def crawl_all_diseases(self, pages=3):
        """爬取所有配置的疾病数据
        
        Args:
            pages: 每个疾病要爬取的页数
        """
        try:
            logger.info(f"开始爬取所有疾病数据，每种疾病爬取{pages}页")
            
            success_count = 0
            failed_count = 0
            
            for disease in disease_types:
                logger.info(f"准备爬取疾病: {disease}")
                # 执行爬取
                if self.crawl_disease(disease, pages):
                    success_count += 1
                else:
                    failed_count += 1
                
                # 爬取完一种疾病后休息一段时间
                if disease != disease_types[-1]:  # 不是最后一种疾病时
                    rest_time = 0.5  # 减少休息时间到0.5秒
                    logger.info(f"休息 {rest_time} 秒后继续爬取下一种疾病")
                    time.sleep(rest_time)
            
            logger.info(f"所有疾病爬取完成，成功: {success_count}, 失败: {failed_count}")
            return {
                'success_count': success_count,
                'failed_count': failed_count,
                'total_diseases': len(disease_types)
            }
        except Exception as e:
            logger.error(f"爬取所有疾病时发生错误: {e}")
            return None
    
    def get_last_crawl_time(self, disease_name):
        """获取指定疾病的上次爬取时间
        
        Args:
            disease_name: 疾病名称
        
        Returns:
            上次爬取时间，如果没有记录则返回None
        """
        return last_crawl_times.get(disease_name)
    
    def get_crawl_statistics(self):
        """获取爬取统计信息
        
        Returns:
            包含爬取统计信息的字典
        """
        stats = {
            'configured_diseases': len(disease_types),
            'last_crawl_times': {}
        }
        
        for disease in disease_types:
            last_time = self.get_last_crawl_time(disease)
            if last_time:
                stats['last_crawl_times'][disease] = last_time.strftime('%Y-%m-%d %H:%M:%S')
            else:
                stats['last_crawl_times'][disease] = '从未爬取'
        
        return stats

# 创建全局爬虫调度器实例
crawler_scheduler = CrawlerScheduler()

# 定义可被定时任务调用的函数
def scheduled_crawl_disease(disease_name, pages=3):
    """用于定时任务的疾病爬取函数
    
    Args:
        disease_name: 疾病名称
        pages: 要爬取的页数
    """
    logger.info(f"定时任务触发爬取疾病: {disease_name}")
    return crawler_scheduler.crawl_disease(disease_name, pages)

def scheduled_crawl_all_diseases(pages=3):
    """用于定时任务的全疾病爬取函数
    
    Args:
        pages: 每个疾病要爬取的页数
    """
    logger.info(f"定时任务触发爬取所有疾病")
    return crawler_scheduler.crawl_all_diseases(pages)

if __name__ == "__main__":
    # 测试爬取功能
    logger.info("测试爬虫调度器")
    
    # 爬取单个疾病测试，只爬取1页
    # result = scheduled_crawl_disease('感冒', pages=1)
    # logger.info(f"单个疾病爬取结果: {result}")
    
    # 爬取所有疾病测试
    result = scheduled_crawl_all_diseases(pages=1)
    logger.info(f"所有疾病爬取结果: {result}")
    
    # 打印爬取统计
    stats = crawler_scheduler.get_crawl_statistics()
    logger.info(f"爬取统计: {stats}")