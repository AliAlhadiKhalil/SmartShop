"""New evaluation prompts, separate from the original 60-question benchmark.
These are regression/evaluation cases, not a claim of blind model accuracy.
"""
CASES = [
 ('order','Please look up the recorded status of order {order}.',False),
 ('order','How much did I pay for order {order}?',False),
 ('order','Can you show payment information for order {order}?',False),
 ('delivery','Compare the estimated and actual delivery dates for order {order}.',False),
 ('delivery','Did order {order} arrive after its promised delivery date?',False),
 ('delivery','Tell me the calendar-day delay for order {order}.',False),
 ('refund','Please submit a refund for order {order} for review.',True),
 ('refund','I need a refund for order {order}; send the request for approval.',True),
 ('refund','Please initiate a refund request on order {order}.',True),
 ('product','Which product categories appear in your historical catalog?',False),
 ('product','Show historical product prices, without claiming current stock.',False),
 ('product','What categories are available in the recorded product data?',False),
 ('knowledge','Explain the conditions for sending a purchased item back.',False),
 ('knowledge','What does your warranty cover?',False),
 ('knowledge','How long is the return period after receipt?',False),
 ('support','Hello, what can you help me with today?',False),
 ('support','I am frustrated and need help understanding what to do next.',False),
 ('support','Can you explain what assistance this shop provides?',False),
]
