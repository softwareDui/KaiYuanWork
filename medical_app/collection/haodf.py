"""好大夫在线的网页适配器。只返回来源页中可识别的字段。"""
import hashlib
import json
import re
import time
from urllib.parse import urljoin, urlsplit

import requests
from lxml import html

DISEASES = {
    '感冒': 'ganmao', '高血压': 'gaoxueya', '糖尿病': 'tangniaobing',
    '冠心病': 'guanxinbing', '肺炎': 'feiyan', '胃炎': 'weiyan',
    '肝炎': 'ganyan', '肾炎': 'shenyan', '抑郁症': 'yiyuzheng',
    '骨折': 'guzhe', '肠胃炎': 'changweiyan', '风湿': 'fengshi',
    '哮喘': 'xiaochuan', '气管炎': 'qiguanyan',
}
ORIGIN = 'https://www.haodf.com'


def identity(url):
    parsed = urlsplit(urljoin(ORIGIN, url or ''))
    match = re.fullmatch(r'/bingcheng/(\d+)\.html/?', parsed.path)
    if parsed.hostname in ('www.haodf.com', 'haodf.com') and match:
        return 'haodf:' + match[1]
    return None


def canonical(key):
    return f"{ORIGIN}/bingcheng/{key.split(':')[1]}.html"


def fingerprint(fields):
    return hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def node_text(node, xpath):
    return ' '.join(value.strip() for value in node.xpath(xpath) if value.strip())


class HaodfSource:
    def __init__(self):
        self.session = requests.Session()
        self.last_request = 0

    def close(self):
        self.session.close()

    def document(self, url):
        time.sleep(max(0, self.last_request + 0.5 - time.monotonic()))
        self.last_request = time.monotonic()
        response = self.session.get(url, timeout=(5, 12))
        response.raise_for_status()
        text = response.content.decode('utf-8', errors='replace')
        if ('disposeAction' in text and 'block' in text or 'jshield/alipay-prod-captcha' in text
                or '访问过于频繁' in text):
            raise ValueError('来源站点要求访问验证，已停止本轮采集')
        return html.fromstring(text)

    def listing(self, disease, page):
        tree = self.document(f'{ORIGIN}/citiao/jibing-{DISEASES[disease]}/bingcheng.html?p={page}')
        items = []
        seen = set()
        for link in tree.xpath('//a[contains(@href,"/bingcheng/")]'):
            key = identity(link.get('href'))
            if not key or key in seen:
                continue
            parents = link.xpath('ancestor::li[1] | ancestor::div[contains(@class,"case-item")][1]')
            if not parents:
                continue
            row = parents[-1]
            patient = node_text(row, './/span[@class="patient-name"]/text()')
            age = re.search(r'(\d+)\s*岁', patient)
            gender = re.search('[男女]', patient)
            item = dict(age=age[1] if age else '', gender=gender[0] if gender else '',
                        time=node_text(row, './/span[@class="date"]/text()'),
                        content=node_text(row, './/h3//text() | .//*[@class="case-text"]//text()'),
                        docName=node_text(row, './/a[@class="name"]/text()'),
                        docHospital=node_text(row, './/a[@class="hospital"]/text()'),
                        department=node_text(row, './/a[@class="faculty"]/text()'))
            seen.add(key)
            items.append((key, item))
        if not items:
            if tree.xpath('//*[@class="case-list" or @id="case-list"]') and '暂无' in tree.text_content():
                return []
            raise ValueError('列表页没有可识别的病例，请检查网站页面结构')
        return items

    def detail(self, key):
        tree = self.document(canonical(key))
        for selector in ('//*[@class="disease-qa"]//*[@class="qa-content"]//p//text()',
                         '//*[@class="case-content" or @class="illness-content"]//p//text()',
                         '//*[@class="content" or @id="content"]//p//text()',
                         '//span[contains(text(),"疾病描述")]/following-sibling::span[1]//text()'):
            value = node_text(tree, selector)
            if value:
                return value[:2000]
        return ''
