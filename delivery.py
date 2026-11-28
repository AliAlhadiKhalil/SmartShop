"""Calendar-day arithmetic for historical records; no live ETA inference."""
from datetime import datetime

def calendar_delay(delivered, estimated):
    try:
        actual = datetime.fromisoformat(delivered).date()
        expected = datetime.fromisoformat(estimated).date()
    except (ValueError, TypeError):
        return None
    return max(0, (actual - expected).days)

def delivery_summary(order):
    days = calendar_delay(order.get('delivered'), order.get('estimated'))
    if days is None:
        return 'The historical record does not contain valid delivery and estimated dates, so I cannot calculate a delivery delay.'
    actual = datetime.fromisoformat(order['delivered']).strftime('%B %d, %Y')
    expected = datetime.fromisoformat(order['estimated']).strftime('%B %d, %Y')
    result = f'Order {order["id"]} was delivered on {actual}, with an estimated delivery date of {expected}. '
    result += f'It was {days} calendar day(s) late.' if days else 'It was on time or early.'
    return result + ' These are historical records; the delay reason and live shipment information are unavailable.'
