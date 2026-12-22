from decimal import Decimal, ROUND_HALF_UP

COLUMNS = ('day','zone','events','meters','wh','peak_wh','peak_share','slots','paired',
           'missing','zero','matched_wh','run_seconds','wh_per_hour','pair_rate')
KEYS = ','.join(COLUMNS)


def ratio(n, d):
    return float((Decimal(n) / d).quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)) if d else None


def aggregate(db, source, group):
    db.create_function('ratio', 2, ratio, deterministic=True)
    day = 'day' if 'day' in group else "'ALL'"
    zone = 'zone' if 'zone' in group else "'ALL'"
    clause = 'GROUP BY ' + ','.join(group) if group else ''
    return f"""
    WITH sums AS (
      SELECT {day} AS day, {zone} AS zone, SUM(events) AS events, COUNT(DISTINCT asset) AS meters,
             SUM(wh) AS wh, SUM(peak_wh) AS peak_wh, COUNT(*) AS slots,
             SUM(CASE WHEN seconds>0 THEN 1 ELSE 0 END) AS paired,
             SUM(seconds IS NULL) AS missing,
             SUM(CASE WHEN seconds=0 THEN 1 ELSE 0 END) AS zero,
             SUM(CASE WHEN seconds>0 THEN wh ELSE 0 END) AS matched_wh,
             SUM(CASE WHEN seconds>0 THEN seconds ELSE 0 END) AS run_seconds
      FROM {source} {clause} HAVING COUNT(*)>0
    )
    SELECT day,zone,events,meters,wh,peak_wh,ratio(peak_wh,wh) AS peak_share,
           slots,paired,missing,zero,matched_wh,run_seconds,
           ratio(matched_wh*3600,run_seconds) AS wh_per_hour,ratio(paired,slots) AS pair_rate
    FROM sums ORDER BY day,zone"""
