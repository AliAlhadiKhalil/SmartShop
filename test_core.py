import core as c
import pytest, requests, json
@pytest.fixture(autouse=True)
def fresh(tmp_path,monkeypatch):
 monkeypatch.setattr(c,'DB',tmp_path/'test.db');monkeypatch.setattr(c.business,'DB',tmp_path/'absent.db');monkeypatch.setattr(c.rag,'rank',lambda text,docs:(docs,'test'));c.init()
def fake(names,reply='Evidence-based demo answer'):
 def model(messages):return json.dumps({'mode':'information','agents':json.loads(names),'confidence':0.9}) if 'Select one' in messages[0]['content'] else reply
 return model
def test_checks():assert all(c.checks().values())
def test_order():assert c.answer('Where is 1001?',model=fake('["order"]'))=='Evidence-based demo answer'
def test_other_order():assert 'cannot disclose' in c.answer('Where is 9001?',model=fake('["order"]'))
def test_anonymous():assert 'cannot disclose' in c.answer('Where is 1001?',owner=None,model=fake('["order"]'))
def test_refund():assert 'human review' in c.answer('Refund 1001',model=fake('["order","refund"]'));assert 'above $50' in c.rows('SELECT reason FROM tickets')[0]['reason']
def test_human():assert 'human review' in c.answer('I want a human')
def test_emergency():assert 'emergency services' in c.answer('medical emergency')
def test_retry():c.answer('Order 1001',model=fake('["order"]'),fail=True);assert c.rows("SELECT * FROM logs WHERE event='minor_retry'")
def test_failure():
 def broken(m):raise requests.Timeout()
 assert 'temporarily unavailable' in c.answer('Order 1001',model=broken)
 assert not c.rows('SELECT * FROM tickets')
def test_optout():c.answer('STOP');assert 'opted out' in c.answer('Order 1001')
def test_pause():c.set_setting('paused',1);assert 'paused' in c.answer('hi')
def test_version():assert c.deploy()==1;assert c.deploy()==2;assert c.rollback()==1

def test_public_refund_policy():
 assert 'manager approval' in c.answer('What is your refund policy?',owner=None,model=fake('["refund"]'))
 assert not c.rows('SELECT * FROM tickets')
def test_missing_order_number():
 assert 'provide your order number' in c.answer('Where is my order?',model=fake('["support"]'))
 assert not c.rows('SELECT * FROM tickets')

@pytest.mark.parametrize('question', ['Can I send back an item that I purchased two days ago?', 'How long do I have to return something?', 'Is there a deadline for sending back an item?'])
def test_public_return_inquiry(question):
 assert '14 days' in c.answer(question,owner=None,model=fake('["refund"]'))
 assert not c.rows("SELECT * FROM logs WHERE event='tool'")
 assert not c.rows('SELECT * FROM tickets')
@pytest.mark.parametrize('question', ['Please initiate a refund for my purchase.', 'Can you process a refund for me?', 'Can I return my order 1001?'])
def test_action_not_public(question):
 assert not c.public_return_inquiry(question)
 assert 'cannot disclose' in c.answer(question,owner=None,model=fake('["refund"]'))
