import json
import pytest
from streamlit.testing.v1 import AppTest
import core
import intent
import monitoring
from evaluation_cases import CASES

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'DB',tmp_path/'runtime.db')
    monkeypatch.setattr(core.business,'DB',tmp_path/'absent.db')
    monkeypatch.setattr(core.rag,'rank',lambda text,docs:(docs,'test'))
    core.init()

def model(messages):
    if 'JSON schema:' in messages[0]['content']:
        return json.dumps({'mode':'information','agents':['support'],'confidence':0.8})
    return 'A response based on the supplied evidence.'

@pytest.mark.parametrize('agent,template,action',CASES)
def test_additional_questions(agent,template,action):
    question=template.format(order='1001')
    core.answer(question,session='new-cases',model=model)
    routes=[monitoring.decode(row['detail'])[1] for row in core.rows("SELECT detail FROM logs WHERE event='route'")]
    assert any(agent in route.split(',') for route in routes)
    assert len(core.rows('SELECT * FROM tickets'))==int(action)
    if agent=='order' and 'pay' in question.lower():
        assert '120.00' in core.conversation_history('new-cases')[-1]['body']

def test_new_conversation_preserves_records_and_resets_context():
    app=AppTest.from_file('app.py', default_timeout=10).run()
    previous=app.session_state['conversation_id']
    core.answer('Track order 1001',session=previous,model=model)
    core.answer('I want a human',session=previous,model=model)
    before={table:core.rows(f'SELECT * FROM {table}') for table in ('messages','tickets','logs','orders','products')}
    app.run()
    assert app.chat_message
    next(button for button in app.button if button.label=='New Conversation').click().run()
    current=app.session_state['conversation_id']
    assert current!=previous and not app.chat_message
    for table,rows in before.items():assert core.rows(f'SELECT * FROM {table}')==rows
    assert 'cannot disclose' in core.answer('How much did I pay?',session=current,model=model)
    assert '120.00' in core.answer('How much did I pay?',session=previous,model=model)

def test_new_conversation_preserves_optout():
    app=AppTest.from_file('app.py', default_timeout=10).run()
    core.answer('STOP',session=app.session_state['conversation_id'])
    next(button for button in app.button if button.label=='New Conversation').click().run()
    assert 'opted out' in core.answer('hello',session=app.session_state['conversation_id'],model=model)

def test_human_resolution_ui_and_no_duplicate():
    app=AppTest.from_file('app.py', default_timeout=10).run()
    session=app.session_state['conversation_id']
    core.answer('I want a human',session=session,model=model)
    app.sidebar.radio[0].set_value('Human handoff').run()
    app.text_area[0].set_value('Resolved by the local operator.')
    next(button for button in app.button if button.label=='Record resolution').click().run()
    ticket=core.rows('SELECT * FROM tickets')[0]
    assert ticket['status']=='resolved'
    assert any('Resolved by the local operator.' in row['body'] for row in core.conversation_history(session))
    count=len(core.rows('SELECT * FROM messages'))
    with pytest.raises(ValueError):core.resolve_ticket(ticket['id'],'Duplicate response')
    assert len(core.rows('SELECT * FROM messages'))==count
    assert not core.conversation_history('other-chat')
    app.sidebar.radio[0].set_value('Customer chat').run()
    assert any('Resolved by the local operator.' in message.markdown[0].value for message in app.chat_message)

def test_invalid_resolution():
    with pytest.raises(ValueError):core.resolve_ticket(999,'')
    with pytest.raises(ValueError):core.resolve_ticket(999,'Not found')

def test_recovery_monitoring_and_legacy_events():
    core.answer('Track order 1001',model=model,fail=True)
    core.log('web','latency_ms','100')
    core.log('web','legacy','plain text event')
    report=monitoring.dashboard()
    assert report['counts']['routing_recovered']==1
    assert report['mean_latency_ms'] is not None
    assert any(row['event']=='legacy' and row['request_id']=='' for row in report['events'])
    request_ids={row['request_id'] for row in report['events'] if row['event'] in ('minor_retry','routing_recovered')}
    assert len(request_ids)==1 and '' not in request_ids
    app=AppTest.from_file('app.py', default_timeout=10).run()
    app.sidebar.radio[0].set_value('Monitor').run()
    assert not app.exception
    app.multiselect[0].set_value(['routing_recovered']).run()
    assert len(app.dataframe[0].value)==1

def test_all_pages_render():
    app=AppTest.from_file('app.py', default_timeout=10).run()
    for page in ['Build','Test','Snapshots','Monitor','Human handoff','Customer chat']:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception

def test_generic_help_cannot_be_routed_to_private_lookup():
    def incorrect(messages):
        if 'JSON schema:' in messages[0]['content']:
            return json.dumps({'mode':'information','agents':['order'],'confidence':0.99})
        return 'We can help with historical orders and approved policies.'
    reply=core.answer('Hello, what can you help me with today?',owner=None,model=incorrect)
    assert 'cannot disclose' not in reply
    assert 'historical order status' in reply
    assert not core.rows("SELECT * FROM logs WHERE event='tool'")
    assert not core.rows('SELECT * FROM tickets')

def test_warranty_uses_approved_text():
    reply=core.answer('What does your warranty cover?',model=model)
    assert reply=='Electronics have a one-year limited warranty. [warranty-v1]'

def test_catalog_formats_verified_values(monkeypatch):
    monkeypatch.setattr(core.business,'ready',lambda:True)
    monkeypatch.setattr(core.business,'catalog',lambda text:[{'category':'example_category','min_price_brl':12.3,'max_price_brl':99.1}])
    reply=core.answer('Show historical product prices',owner='example-owner',model=model)
    assert 'example_category: 12.3 to 99.1 BRL' in reply
    assert 'not current stock' in reply

def test_saved_conversations_owner_filter_and_reopen():
    core.answer('Track order 1001',session='web-old',model=model)
    core.answer('Private other customer',session='web-other',owner='other',model=model)
    assert [item['conversation_id'] for item in core.saved_conversations()]==['web-old']
    assert not core.saved_conversations(None)
    app=AppTest.from_file('app.py', default_timeout=10).run()
    app.sidebar.selectbox[0].set_value('web-old').run()
    next(button for button in app.sidebar.button if button.label=='Open conversation').click().run()
    assert app.session_state['conversation_id']=='web-old'
    assert len(app.chat_message)==2
    assert '120.00' in core.answer('How much did I pay?',session='web-old',model=model)
    next(button for button in app.button if button.label=='New Conversation').click().run()
    assert not app.chat_message
    assert core.saved_conversations()[0]['message_count']==4

def test_evaluation_transcripts_read_only(monkeypatch):
    from pathlib import Path
    report={'cases':[{'question':'Test question','reply':'Test reply','expected_agent':'support','passed':True,'routes':['support']}]}
    original_read=Path.read_text
    original_exists=Path.is_file
    monkeypatch.setattr(Path,'read_text',lambda path,*a,**k: json.dumps(report) if path.name=='local_evaluation.json' else original_read(path,*a,**k))
    monkeypatch.setattr(Path,'is_file',lambda path: True if path.name=='local_evaluation.json' else original_exists(path))
    before=core.rows('SELECT * FROM messages')
    app=AppTest.from_file('app.py', default_timeout=10).run()
    app.sidebar.radio[0].set_value('Test').run()
    assert not app.exception
    assert len(app.chat_message)==2*len(report['cases'])
    assert core.rows('SELECT * FROM messages')==before

def test_handoff_open_conversation_and_reply():
    app=AppTest.from_file('app.py', default_timeout=10).run()
    customer_session=app.session_state['conversation_id']
    core.answer('I want a human',session=customer_session,model=model)
    ticket=core.rows('SELECT * FROM tickets')[0]
    app.sidebar.radio[0].set_value('Human handoff').run()
    next(button for button in app.button if button.key==f"open_ticket_{ticket['id']}").click().run()
    assert not app.exception
    assert len(app.chat_message)==2
    app.chat_input[0].set_value('I reviewed your request and resolved the issue.').run()
    assert not app.exception
    assert core.rows('SELECT status FROM tickets')[0]['status']=='resolved'
    assert len(app.chat_message)==3
    assert 'Human support: I reviewed' in app.chat_message[-1].markdown[0].value
    assert app.chat_input[0].disabled
    app.sidebar.radio[0].set_value('Customer chat').run()
    assert 'Human support: I reviewed' in app.chat_message[-1].markdown[0].value

def test_operator_ticket_uses_original_owner_and_preserves_active_chat():
    core.answer('I want a human',session='other-session',owner='other',model=model)
    ticket=core.rows('SELECT * FROM tickets')[0]
    app=AppTest.from_file('app.py', default_timeout=10).run()
    active=app.session_state['conversation_id']
    app.sidebar.radio[0].set_value('Human handoff').run()
    next(button for button in app.button if button.key==f"open_ticket_{ticket['id']}").click().run()
    app.chat_input[0].set_value('Reply for the original customer only.').run()
    assert any('original customer only' in row['body'] for row in core.conversation_history('other-session','other'))
    assert not core.conversation_history(active)
    assert app.session_state['conversation_id']==active
    next(button for button in app.button if button.label=='Back to handoff queue').click().run()
    assert not app.exception
    assert 'handoff_ticket' not in app.session_state
