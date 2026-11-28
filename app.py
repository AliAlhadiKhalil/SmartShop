"""Local SmartShop demonstration and administration dashboard."""
import json
import uuid
from pathlib import Path
import streamlit as st
import core as c
import monitoring

st.set_page_config(page_title='SmartShop | Local Agent Factory', layout='wide')
st.title('SmartShop | Local Agent Factory')
try:
    c.init()
except c.sqlite3.OperationalError as exc:
    if getattr(exc,'sqlite_errorcode',None) not in (c.sqlite3.SQLITE_BUSY,c.sqlite3.SQLITE_LOCKED):raise
    st.error('The SmartShop database is busy. In DB Browser for SQLite, choose Write Changes to keep pending edits or Revert Changes to discard them, then close the database. Stop any other SmartShop instance that is writing to it.')
    if st.button('Retry database connection'):st.rerun()
    st.stop()

if 'conversation_id' not in st.session_state:
    st.session_state.conversation_id='web-'+uuid.uuid4().hex
session=st.session_state.conversation_id
st.caption('Local academic prototype | Historical Olist records | Ollama + semantic retrieval | Human review')
with st.sidebar:
    st.header('Agent lifecycle')
    page=st.radio('Workspace',['Customer chat','Build','Test','Snapshots','Monitor','Human handoff'])
    st.caption('Six specialists, one coordinator. No online services are required.')
    st.write('Workflow: '+('Paused' if c.setting('paused')=='1' else 'Running'))

if page=='Customer chat':
    with st.sidebar:
        st.subheader('Saved conversations')
        conversations=c.saved_conversations()
        if conversations:
            labels={item['conversation_id']:item['title'][:65]+' | '+str(item['message_count'])+' messages | '+item['conversation_id'][-8:] for item in conversations}
            selected=st.selectbox('Choose a conversation',list(labels),format_func=lambda value:labels[value],key='saved_conversation')
            if st.button('Open conversation'):
                st.session_state.conversation_id=selected
                st.rerun()
        else:st.caption('Your saved conversations will appear here after your first message.')
    left,right=st.columns([3,1])
    with left:
        st.subheader('Customer conversation')
        st.caption('Conversation '+session[-8:]+' | Recent context is isolated to this conversation.')
    with right:
        if st.button('New Conversation',type='primary'):
            new_session='web-'+uuid.uuid4().hex
            # A new context must not silently revoke an existing opt-out.
            if c.setting('optout:'+session)=='1':c.set_setting('optout:'+new_session,'1')
            st.session_state.conversation_id=new_session
            st.rerun()
    st.caption('New Conversation starts empty context. Previous messages, logs, tickets and business records remain saved.')
    if c.business.ready():
        persona=c.business.demo_customer()
        st.info('Historical demo persona, not customer authentication. Example order: '+(persona['order_id'] if persona else 'unavailable'))
    else:st.warning('Synthetic demo mode. Example order: 1001. Import Olist to use historical records.')
    with st.expander('Example questions and recovery demonstration'):
        st.write('Ask whether your order was late, then ask: How much did I pay?')
        st.write('Try: What are your return rules? Or: Please connect me to a human.')
        fail=st.checkbox('Simulate temporary routing timeout',help='Fails the first routing attempt. The next attempt runs normally; Monitor records recovery.')
    history=c.conversation_history(session)
    if not history:st.info('Start with an order ID. Follow-up questions can refer to that order.')
    for message in history:
        with st.chat_message(message['role']):st.write(message['body'])
    if text:=st.chat_input('Ask about an order, delivery, policy or product'):
        with st.spinner('Coordinator and specialists are working...'):
            c.answer(text,session=session,fail=fail)
        st.rerun()

elif page=='Build':
    st.subheader('Specialists and permissions')
    st.dataframe(c.rows('SELECT * FROM agents'),hide_index=True,use_container_width=True)
    st.subheader('Approved knowledge')
    st.caption('Fictional academic policies, not official Olist policies. Saving updates the working configuration immediately.')
    st.dataframe(c.rows('SELECT * FROM knowledge'),hide_index=True,use_container_width=True)
    with st.form('knowledge'):
        ident=st.text_input('Source ID (include version)')
        roles=st.multiselect('Allowed specialists',list(c.AGENTS))
        body=st.text_area('Approved policy text')
        if st.form_submit_button('Save approved source'):
            if ident.strip() and roles and body.strip():
                with c.db() as db:db.execute('INSERT OR REPLACE INTO knowledge VALUES(?,?,?)',(ident.strip(),','.join(roles),body.strip()))
                st.success('Saved locally. Run checks before taking a configuration snapshot.')
            else:st.warning('Provide a source ID, at least one role and policy text.')

elif page=='Test':
    st.subheader('Local verification')
    if st.button('Run deterministic release checks'):st.json(c.checks())
    st.code('.\\.venv\\Scripts\\python.exe -m pytest -q',language='powershell')
    st.code('.\\.venv\\Scripts\\python.exe evaluate_local.py',language='powershell')
    st.caption('The full evaluation uses actual Ollama models and a temporary runtime database. Run it in the terminal; results are saved in local_evaluation.json.')

    st.subheader('Evaluation conversations')
    st.caption('Read-only test transcripts. Opening these does not add them to your chat memory.')
    report_path=Path(__file__).with_name('local_evaluation.json')
    if report_path.is_file():
        try:
            evaluation=json.loads(report_path.read_text(encoding='utf-8'))
            cases=evaluation['cases']
            if not isinstance(cases,list) or any(not isinstance(case,dict) or not all(key in case for key in ('question','reply')) for case in cases):
                raise ValueError('Invalid transcript data')
        except (OSError,ValueError,KeyError,TypeError):st.warning('The evaluation report cannot be read. Run the evaluation again to regenerate it.')
        else:
            for index,case in enumerate(cases,1):
                with st.expander(f"{index}. {case.get('expected_agent','agent')} | {case['question']}"):
                    with st.chat_message('user'):st.write(case['question'])
                    with st.chat_message('assistant'):st.write(case['reply'])
                    st.caption('Result: '+('Passed' if case.get('passed') else 'Failed')+' | Routes: '+', '.join(case.get('routes',[])))
    else:st.info('Run the local evaluation to save test conversations here.')

elif page=='Snapshots':
    st.subheader('Local configuration snapshots')
    st.info('Snapshots save agent descriptions and policies. They do not deploy online, restore source code or roll back customer data.')
    st.write('Active snapshot:',c.setting('active','0'))
    if st.button('Save tested configuration snapshot'):st.success(f'Snapshot {c.deploy()} saved')
    if st.button('Roll back previous snapshot'):
        try:st.success(f'Restored {c.rollback()}')
        except ValueError as exc:st.warning(str(exc))
    st.dataframe(c.rows('SELECT id,created FROM releases'),hide_index=True)

elif page=='Monitor':
    st.subheader('Runtime monitoring')
    report=monitoring.dashboard()
    counts=report['counts']
    columns=st.columns(4)
    columns[0].metric('Recorded events',sum(counts.values()))
    columns[1].metric('Successful routing retries',counts.get('routing_recovered',0))
    columns[2].metric('Routing fallbacks',counts.get('routing_fallback',0))
    columns[3].metric('Pending tickets',report['tickets'].get('pending',0))
    latency=report['mean_latency_ms']
    st.caption('Mean response time, latest '+str(report['latency_sample'])+' recorded responses: '+(f'{latency/1000:.2f} seconds' if latency is not None else 'no data yet')+'. Counts above cover all saved events; major failures can include recovered routing attempts.')
    event_filter=st.multiselect('Event types',sorted(counts))
    request_filter=st.text_input('Request ID contains')
    events=[event for event in report['events'] if (not event_filter or event['event'] in event_filter) and (not request_filter or request_filter in event['request_id'])]
    st.caption('Showing matching events from the latest 500. Old events without request IDs remain visible when no ID filter is set.')
    st.dataframe(events,hide_index=True,use_container_width=True)
    st.download_button('Download displayed events',json.dumps(events,indent=2),file_name='smartshop-events.json',mime='application/json')
    if st.button('Refresh monitoring'):st.rerun()
    if st.button('Pause workflow'):c.set_setting('paused','1');st.rerun()
    if st.button('Resume workflow'):c.set_setting('paused','0');st.rerun()

else:
    selected_ticket=st.session_state.get('handoff_ticket')
    if selected_ticket is not None:
        found=c.rows('SELECT * FROM tickets WHERE id=?',(selected_ticket,))
        if st.button('Back to handoff queue'):
            st.session_state.pop('handoff_ticket',None)
            st.rerun()
        if not found:
            st.warning('This ticket no longer exists.')
            st.stop()
        ticket=found[0]
        st.subheader(f"Conversation for ticket #{ticket['id']}")
        st.caption('Local operator view | '+ticket['status']+' | '+ticket['reason'])
        st.info('Reply here as Human support. Sending your reply resolves this ticket and saves the response to this conversation. No AI answer or external message is sent.')
        with st.expander('Escalation context'):
            st.write(ticket['context'])
        messages=c.rows('SELECT role,body FROM messages WHERE session=? ORDER BY id',(ticket['session'],))
        if not messages:st.info('No saved messages exist for this ticket. Its escalation context is shown above.')
        for message in messages:
            with st.chat_message(message['role']):st.write(message['body'])
        if ticket['status']=='resolved':st.success('This ticket has been resolved.')
        if reply:=st.chat_input('Reply as Human support and resolve ticket',disabled=ticket['status']=='resolved',key=f"handoff_reply_{ticket['id']}"):
            try:c.resolve_ticket(ticket['id'],reply)
            except ValueError as exc:st.warning(str(exc))
            else:st.rerun()
        st.stop()
    st.subheader('Human review queue')
    status=st.selectbox('Ticket status',['pending','resolved','all'])
    tickets=c.rows('SELECT * FROM tickets ORDER BY id DESC') if status=='all' else c.rows('SELECT * FROM tickets WHERE status=? ORDER BY id DESC',(status,))
    if not tickets:st.info('No tickets match this status.')
    for ticket in tickets:
        with st.expander(f"#{ticket['id']} | {ticket['reason']} | {ticket['status']}"):
            st.write(ticket['context'])
            st.caption('Conversation: '+ticket['session'])
            if st.button('Open conversation',key=f"open_ticket_{ticket['id']}"):
                st.session_state.handoff_ticket=ticket['id']
                st.rerun()
            reply=st.text_area('Human resolution',value=ticket['reply'],key=f"r{ticket['id']}",disabled=ticket['status']=='resolved')
            if st.button('Record resolution',key=f"b{ticket['id']}",disabled=ticket['status']=='resolved'):
                try:c.resolve_ticket(ticket['id'],reply)
                except ValueError as exc:st.warning(str(exc))
                else:st.success('Resolution saved to the original conversation. No payment or external message was sent.')
