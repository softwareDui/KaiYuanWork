"""病例文件列顺序与旧版接口字段映射。"""


TEMPLATE_COLUMNS = [
    'type', 'gender', 'age', 'time', 'content',
    'docName', 'docHospital', 'department', 'detailUrl',
    'height', 'weight', 'illDuration', 'allergy'
]

REQUIRED_COLUMNS = ['type', 'gender', 'age', 'time', 'content']


CASES_COLUMN_INDEX = {column: index for index, column in enumerate(TEMPLATE_COLUMNS, start=1)}


FIELD_LABELS = {
    'type': '疾病类型',
    'gender': '性别',
    'age': '年龄',
    'time': '就诊时间',
    'content': '病情描述',
    'docName': '医生',
    'docHospital': '医院',
    'department': '科室',
    'detailUrl': '详情链接',
    'height': '身高',
    'weight': '体重',
    'illDuration': '病程',
    'allergy': '过敏史',
}
