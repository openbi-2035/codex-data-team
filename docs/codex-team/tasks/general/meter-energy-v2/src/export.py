"""从已验证的迁移结果生成消费日报与字段级差异。"""
import csv
import json
from pathlib import Path
from metrics import COLUMNS

ROOT = Path(__file__).resolve().parents[1] / 'evidence'


def write(name, fields, rows):
    with (ROOT / name).open('w', newline='', encoding='utf-8') as stream:
        writer=csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def export():
    data=json.loads((ROOT/'migration.json').read_text())
    for name in ('keys','v2'):
        write(name+'.csv', COLUMNS, data[name])
    diffs=[]
    for old,new in zip(data['keys'],data['v2'],strict=True):
        if (old['day'],old['zone'])!=(new['day'],new['zone']):
            raise ValueError('日期或分区不对应')
        for field in COLUMNS[2:]:
            if old[field]!=new[field]:
                diffs.append(dict(day=new['day'],zone=new['zone'],field=field,
                                  before=old[field],after=new[field]))
    write('diff.csv', ['day','zone','field','before','after'],diffs)


if __name__=='__main__':
    export()
