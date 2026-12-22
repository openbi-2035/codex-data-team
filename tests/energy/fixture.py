import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / 'docs/codex-team/tasks/general/meter-energy-v2/inputs'
BASE = ROOT / 'warehouse/energy/maxcompute'
SOURCES = {
    'assets': 'ods_device_asset_df',
    'zones_v2': 'ods_device_zone_df',
    'events': 'ods_energy_meter_event_di',
    'runtime': 'ods_device_runtime_di',
}


def read_rows(name):
    with (INPUTS / f'{name}.csv').open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream)
        return next(rows), list(rows)


def load_sql(name, table, fields, rows):
    queries = []
    for row in rows:
        if any(not value or any(c in value for c in "'\\$;\n\r") for value in row):
            raise ValueError(name)
        columns = [f"'{v}' AS `{k}`" for k, v in zip(fields, row, strict=True)]
        queries.append('SELECT ' + ', '.join(columns))
    return "INSERT OVERWRITE TABLE " + table + " PARTITION (pt='${bizdate}')\n" + '\nUNION ALL\n'.join(queries) + ';'


def seed_sql(name, table):
    return load_sql(name, table, *read_rows(name))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--first-batch', action='store_true', help='事件只装载批次 1，其余三表保持完整')
    args = parser.parse_args()
    for source, target in SOURCES.items():
        fields, rows = read_rows(source)
        if args.first_batch and source == 'events':
            rows = [r for r in rows if r[fields.index('batch')] == '1']
        print(load_sql(source, target, fields, rows))
