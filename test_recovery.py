"""Fault injection verifies real retrieval logic without network or production writes."""
import json
import pytest
import requests
import core
import knowledge

DOCS = [{'id':'shipping','body':'shipping delivery dates'},
        {'id':'refund','body':'refund review approval'}]

@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(core, 'DB', tmp_path/'runtime.db')
    monkeypatch.setattr(core.business, 'DB', tmp_path/'missing.db')
    cached_embed = knowledge.embed
    cached_embed.cache_clear()
    core.init()
    yield
    cached_embed.cache_clear()

class Response:
    def __init__(self, payload): self.payload = payload
    def raise_for_status(self): pass
    def json(self): return self.payload

@pytest.mark.parametrize('payload', [
    {}, {'embeddings':[]}, {'embeddings':None}, {'embeddings':[[]]},
    {'embeddings':[[0,0]]}, {'embeddings':[['bad',1]]},
    {'embeddings':[[True,1]]}, {'embeddings':[[float('nan'),1]]},
    {'embeddings':[[float('inf'),1]]},
])
def test_malformed_embedding_fallback(payload, monkeypatch):
    monkeypatch.setattr(knowledge.requests, 'post', lambda *a, **k:Response(payload))
    docs, mode=knowledge.rank('refund', DOCS)
    assert mode == 'lexical fallback' and docs[0]['id'] == 'refund'
    assert knowledge.embed.cache_info().currsize == 0

@pytest.mark.parametrize('failure', [requests.Timeout, requests.ConnectionError, requests.HTTPError])
def test_service_failure_then_recovery(failure, monkeypatch):
    def broken(*a, **k): raise failure('injected')
    monkeypatch.setattr(knowledge.requests, 'post', broken)
    assert knowledge.rank('refund', DOCS)[1] == 'lexical fallback'
    def healthy(*a, **k):
        text=k['json']['input']
        return Response({'embeddings':[[1,0] if 'refund' in text else [0,1]]})
    monkeypatch.setattr(knowledge.requests, 'post', healthy)
    docs, mode=knowledge.rank('refund', DOCS)
    assert mode == 'semantic' and docs[0]['id'] == 'refund'


def test_dimension_mismatch(monkeypatch):
    monkeypatch.setattr(knowledge, 'embed', lambda text:[1,0] if text=='refund' else [1])
    docs, mode=knowledge.rank('refund', DOCS)
    assert mode == 'lexical fallback' and docs[0]['id']=='refund'


def test_combined_outage_preserves_memory_and_collaboration(monkeypatch):
    record={'id':'1001','delivered':'2017-12-09','estimated':'2017-12-07','amount':60}
    lookups=[]
    def owned(order, owner):
        lookups.append((order, owner))
        return [record] if order=='1001' and owner=='demo' else []
    monkeypatch.setattr(core, 'owned_order', owned)
    calls=[]
    def unavailable(*args, **kwargs): raise requests.ConnectionError('injected')
    monkeypatch.setattr(knowledge.requests, 'post', unavailable)
    def offline_model(messages):
        calls.append(messages)
        raise requests.Timeout('injected')
    first=core.answer('Was order 1001 late?', model=offline_model)
    second=core.answer('Was it late and what are the refund rules?', model=offline_model)
    assert '2 calendar day(s) late' in first
    assert '2 calendar day(s) late' in second and 'refund-v1' in second
    assert lookups==[('1001','demo'),('1001','demo')]
    assert len(calls)==4  # two bounded routing attempts per answer
    assert not core.rows('SELECT * FROM tickets')
    modes=[json.loads(row['detail'])['detail'] for row in core.rows("SELECT detail FROM logs WHERE event='retrieval_mode'")]
    assert modes and set(modes)=={'lexical fallback'}
    assert len(core.rows("SELECT * FROM logs WHERE event='routing_fallback'"))==2
    assert 'cannot disclose' in core.answer('Was it late?', session='different', model=offline_model)
