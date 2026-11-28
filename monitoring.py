"""Read-only monitoring queries and compatibility with older unstructured events."""
import json
from datetime import datetime
import core


def decode(detail):
    try:
        value=json.loads(detail)
    except (ValueError, TypeError):
        return '', detail
    if isinstance(value,dict) and 'request_id' in value:
        return value['request_id'],value.get('detail','')
    return '', value


def dashboard(limit=500):
    counts={row['event']:row['n'] for row in core.rows('SELECT event,COUNT(*) AS n FROM logs GROUP BY event')}
    tickets={row['status']:row['n'] for row in core.rows('SELECT status,COUNT(*) AS n FROM tickets GROUP BY status')}
    events=[]
    for row in core.rows('SELECT * FROM logs ORDER BY id DESC LIMIT ?', (limit,)):
        request_id, detail=decode(row['detail'])
        events.append({'id':row['id'],'time':datetime.fromtimestamp(row['ts']).isoformat(timespec='seconds'),
                       'channel':row['channel'],'event':row['event'],'request_id':request_id,
                       'detail':detail if isinstance(detail,str) else json.dumps(detail)})
    latency=[]
    for row in core.rows("SELECT detail FROM logs WHERE event='latency_ms' ORDER BY id DESC LIMIT 100"):
        _, value=decode(row['detail'])
        if type(value) in (int,float):latency.append(value)
        elif isinstance(value,str):
            try:latency.append(float(value))
            except ValueError:pass
    return {'counts':counts,'tickets':tickets,'events':events,
            'mean_latency_ms':sum(latency)/len(latency) if latency else None,'latency_sample':len(latency)}
