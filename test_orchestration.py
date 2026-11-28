import json
import pytest
import requests
import core as c
import intent
from delivery import calendar_delay
from routing_cases import CASES

@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(c, 'DB', tmp_path/'runtime.db')
    monkeypatch.setattr(c.business, 'DB', tmp_path/'absent.db')
    monkeypatch.setattr(c.rag, 'rank', lambda text, docs: (docs, 'test'))
    c.init()

def wrong_model(messages):
    if 'JSON schema:' in messages[0]['content']:
        return json.dumps({'mode':'action','agents':['refund'],'confidence':0.99})
    assert all('content' in m for m in messages)
    return 'Evidence-based answer'

@pytest.mark.parametrize('question,agent,action', CASES)
def test_benchmark(question, agent, action):
    plan = intent.classify(question, [], wrong_model)
    assert agent in plan['agents']
    assert intent.refund_authorized(question) is action
    assert (plan['mode'] == 'action') is action
    c.answer(question, session=question, model=wrong_model)
    if not action and question != 'I want to talk to a human':
        assert not c.rows('SELECT * FROM tickets')

@pytest.mark.parametrize('actual,estimated,expected', [
 ('2017-12-09 01:02:03','2017-12-07 23:59:59',2),
 ('2017-12-07 23:59:59','2017-12-07',0),
 ('2017-12-06','2017-12-07',0),
 ('2020-03-01','2020-02-28',2),
 ('2018-01-01','2017-12-31',1),
 ('','2017-12-07',None),(None,None,None),('invalid','2017-12-07',None)])
def test_calendar_days(actual, estimated, expected):
    assert calendar_delay(actual, estimated) == expected

@pytest.mark.parametrize('raw', ['["refund"]','{}','not JSON',
 '{"mode":"action","agents":["delete"],"confidence":1}',
 '{"mode":"action","agents":["refund"],"confidence":true}'])
def test_invalid_schema(raw):
    with pytest.raises((ValueError, TypeError)):
        intent.classify('hello', [], lambda _: raw)
    c.answer('Was order 1001 late?', model=lambda _:raw)
    assert not c.rows('SELECT * FROM tickets')
    assert c.rows("SELECT * FROM logs WHERE event='routing_fallback'")

def test_memory_and_owner_isolation():
    c.answer('Track order 1001', model=wrong_model)
    assert c.answer('Was it delivered late?', model=wrong_model) == 'Evidence-based answer'
    assert 'cannot disclose' in c.answer('Was it delivered late?', owner='other', model=wrong_model)
    assert not c.rows('SELECT * FROM tickets')

def test_switch_and_multiple_orders():
    c.answer('Track 1001', model=wrong_model)
    assert 'cannot disclose' in c.answer('Track 9001', model=wrong_model)
    assert 'cannot disclose' in c.answer('Was it delivered late?', model=wrong_model)
    assert 'one order' in c.answer('Compare orders 1001 and 1002', model=wrong_model)

def test_actual_dates_and_collaboration(monkeypatch):
    record={'id':'1001','delivered':'2017-12-09 10:00:00','estimated':'2017-12-07','amount':60}
    monkeypatch.setattr(c, 'owned_order', lambda order, owner: [record] if owner == 'demo' else [])
    answer=c.answer('Was order 1001 late and what is the refund policy?', model=wrong_model)
    assert '2 calendar day(s) late' in answer
    assert 'December 09, 2017' in answer and 'December 07, 2017' in answer
    assert 'refund-v1' in answer
    assert not c.rows('SELECT * FROM tickets')
    assert 'delivery' in c.rows("SELECT detail FROM logs WHERE event='collaboration'")[0]['detail']

def test_timeout_recovers_without_ticket(monkeypatch):
    monkeypatch.setattr(c, 'owned_order', lambda *_: [{'id':'1001','delivered':'2017-12-09','estimated':'2017-12-07'}])
    def timeout(_): raise requests.Timeout()
    assert '2 calendar day(s) late' in c.answer('Was order 1001 late?', model=timeout)
    assert not c.rows('SELECT * FROM tickets')

@pytest.mark.parametrize('question', [
    'What does "refund my order 1001" mean?',
    'Explain how to request a refund for 1001',
    'I do not want a refund for 1001',
    'Could I request a refund for order 1001?',
])
def test_information_never_authorizes(question):
    c.answer(question, model=wrong_model)
    assert not c.rows('SELECT * FROM tickets')

def test_compound_explicit_refund(monkeypatch):
    monkeypatch.setattr(c, 'owned_order', lambda *_: [{'id':'1001','delivered':'2017-12-09','estimated':'2017-12-07','amount':60}])
    reply=c.answer('Was 1001 late? Please request a refund for it.', model=wrong_model)
    assert '2 calendar day(s) late' in reply and 'human review' in reply
    assert len(c.rows('SELECT * FROM tickets')) == 1

def test_unauthorized_explicit_refund():
    assert 'cannot disclose' in c.answer('Refund order 9001', model=wrong_model)
    assert not c.rows('SELECT * FROM tickets')

@pytest.mark.parametrize('question', ['how much did i pay', 'What did I pay?', 'How much have I paid?', 'What was the payment amount?'])
@pytest.mark.parametrize('fail', [False, True])
def test_payment_followup(question, fail, monkeypatch):
    oid='000e906b789b55f64edcb1f84030f90d'
    record={'id':oid,'delivered':'2017-12-09','estimated':'2017-12-07','amount':73.25,'currency':'BRL'}
    calls=[]
    def owned(order, owner):
        calls.append((order, owner))
        return [record] if order==oid and owner=='demo' else []
    monkeypatch.setattr(c, 'owned_order', owned)
    assert '2 calendar day(s) late' in c.answer(f'Was my order {oid} late?', model=wrong_model)
    assert '73.25 BRL' in c.answer(question, model=wrong_model, fail=fail)
    assert calls==[(oid,'demo'),(oid,'demo')]
    assert 'cannot disclose' in c.answer(question, owner='other', model=wrong_model)
    assert 'cannot disclose' in c.answer(question, session='new-session', model=wrong_model)
    assert not c.rows('SELECT * FROM tickets')

def test_payment_followup_without_context():
    assert 'cannot disclose' in c.answer('how much did i pay', model=wrong_model)

def test_payment_followup_rechecks_latest_order():
    c.answer('Track order 1001', model=wrong_model)
    c.answer('Track order 9001', model=wrong_model)
    assert 'cannot disclose' in c.answer('how much did i pay', model=wrong_model)





