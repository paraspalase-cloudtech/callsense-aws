import html
from collections import Counter
from datetime import datetime, timedelta, timezone

import boto3

table = boto3.resource("dynamodb").Table("callsense-calls")
IST = timezone(timedelta(hours=5, minutes=30))

STYLE = """
body{font-family:Arial,sans-serif;margin:0;background:#f4f6f8;color:#1f2933}
header{background:#232f3e;color:#fff;padding:20px 32px}
header h1{margin:0;font-size:24px}
header p{margin:4px 0 0;color:#cbd5e1}
main{padding:24px 32px;max-width:1000px;margin:auto}
.cards{display:flex;gap:16px;flex-wrap:wrap;margin-bottom:24px}
.card{background:#fff;border-radius:8px;padding:16px 20px;min-width:150px;box-shadow:0 1px 3px rgba(0,0,0,.1)}
.card b{display:block;font-size:28px}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.1)}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #e5e7eb;font-size:14px}
th{background:#f1f5f9}
.tag{display:inline-block;padding:2px 8px;border-radius:10px;font-size:12px;color:#fff}
.NEGATIVE{background:#dc2626}.POSITIVE{background:#16a34a}.NEUTRAL{background:#64748b}.MIXED{background:#d97706}
.note{color:#64748b;font-size:13px;margin-top:16px}
"""


def load_calls():
    items = []
    response = table.scan()
    items.extend(response["Items"])
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response["Items"])
    items.sort(key=lambda i: i.get("created_at", 0), reverse=True)
    return items


def mood_tag(mood):
    css = mood if mood in ("NEGATIVE", "POSITIVE", "NEUTRAL", "MIXED") else "NEUTRAL"
    return f'<span class="tag {css}">{html.escape(str(mood))}</span>'


def lambda_handler(event, context):
    calls = load_calls()
    moods = Counter(c.get("sentiment", "UNKNOWN") for c in calls)
    hidden = Counter(t for c in calls for t in c.get("pii_types", []))
    calls_with_pii = sum(1 for c in calls if c.get("pii_types"))

    rows = ""
    for c in calls:
        when = datetime.fromtimestamp(int(c.get("created_at", 0)), IST)
        types = ", ".join(html.escape(t) for t in c.get("pii_types", [])) or "-"
        rows += (
            "<tr>"
            f"<td>{html.escape(str(c.get('call_id', '')))}</td>"
            f"<td>{when.strftime('%d %b %Y, %H:%M')}</td>"
            f"<td>{mood_tag(c.get('sentiment', 'UNKNOWN'))}</td>"
            f"<td>{float(c.get('negative', 0)):.2f}</td>"
            f"<td>{float(c.get('neutral', 0)):.2f}</td>"
            f"<td>{float(c.get('positive', 0)):.2f}</td>"
            f"<td>{types}</td>"
            "</tr>"
        )
    if not rows:
        rows = '<tr><td colspan="7">No calls yet. Upload a recording to see it here.</td></tr>'

    mood_text = ", ".join(f"{html.escape(k)}: {v}" for k, v in moods.items()) or "none yet"
    hidden_text = ", ".join(f"{html.escape(k)}: {v}" for k, v in hidden.items()) or "none yet"

    page = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>CallSense Dashboard</title><style>" + STYLE + "</style></head><body>"
        "<header><h1>CallSense</h1><p>AI-powered contact center analytics on AWS</p></header>"
        "<main><div class='cards'>"
        f"<div class='card'>Total calls<b>{len(calls)}</b></div>"
        f"<div class='card'>Negative calls<b>{moods.get('NEGATIVE', 0)}</b></div>"
        f"<div class='card'>Calls with private data hidden<b>{calls_with_pii}</b></div>"
        "</div>"
        f"<p><b>Mood breakdown:</b> {mood_text}</p>"
        f"<p><b>Private data hidden:</b> {hidden_text}</p>"
        "<table><tr><th>Call</th><th>Time (IST)</th><th>Mood</th><th>Negative</th>"
        "<th>Neutral</th><th>Positive</th><th>Hidden data</th></tr>"
        + rows +
        "</table>"
        "<p class='note'>This page shows moods and counts only. No call text is stored here. "
        "All data is fake test data.</p>"
        "</main></body></html>"
    )

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": page,
    }