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


def seed_sql(name, table):
    fields, rows = read_rows(name)
    queries = []
    for row in rows:
        if any(not value or any(c in value for c in "'\\$;\n\r") for value in row):
            raise ValueError(name)
        columns = [f"'{v}' AS `{k}`" for k, v in zip(fields, row, strict=True)]
        queries.append('SELECT ' + ', '.join(columns))
    return "INSERT OVERWRITE TABLE " + table + " PARTITION (pt='${bizdate}')\n" + '\nUNION ALL\n'.join(queries) + ';'


if __name__ == '__main__':
    for source, target in SOURCES.items():
        print(seed_sql(source, target))
