"""Local final evaluation: real models, read-only Olist, temporary runtime writes only."""
import json
import os
import time
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
import requests
import core
import knowledge
import monitoring
from evaluation_cases import CASES


def main():
    original_db=core.DB
    report={'started_utc':datetime.now(timezone.utc).isoformat(),
            'chat_model':os.getenv('OLLAMA_MODEL','qwen2.5:3b'),
            'embedding_model':os.getenv('EMBED_MODEL','nomic-embed-text'),
            'scope':'Local model and workflow evaluation; injected faults, not service restarts',
            'cases':[], 'checks':{}}
    def check(name, passed):
        report['checks'][name]=bool(passed)
        print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    try:
        if not core.business.ready():raise RuntimeError('Olist database is required')
        persona=core.business.demo_customer()
        if not persona:raise RuntimeError('No historical demo customer found')
        oid,owner=persona['order_id'],persona['customer_unique_id']
        record=core.business.owned_order(oid,owner)[0]
        with tempfile.TemporaryDirectory(prefix='smartshop-final-') as directory:
            core.DB=Path(directory)/'runtime.db'
            core.init()
            for index,(agent,template,action) in enumerate(CASES):
                question=template.format(order=oid)
                before=core.rows('SELECT COALESCE(MAX(id),0) AS id FROM logs')[0]['id']
                tickets_before=len(core.rows('SELECT id FROM tickets'))
                start=time.monotonic()
                reply=core.answer(question,session=f'evaluation-{index}',owner=owner)
                events=core.rows('SELECT event,detail FROM logs WHERE id>? ORDER BY id',(before,))
                routes=[monitoring.decode(e['detail'])[1] for e in events if e['event']=='route']
                ticket_delta=len(core.rows('SELECT id FROM tickets'))-tickets_before
                passed=any(agent in route.split(',') for route in routes) and ticket_delta==int(action) and 'temporarily unavailable' not in reply
                if agent=='order' and ('pay' in question.lower()):passed=passed and f"{record['amount']:.2f}" in reply
                if agent=='support':passed=passed and 'historical order status' in reply
                if agent=='product':
                    passed=passed and all(str(row['category']) in reply for row in core.business.catalog(question))
                if agent=='knowledge' and 'warranty' in question:
                    passed=passed and 'Electronics have a one-year limited warranty.' in reply
                if agent=='delivery':passed=passed and f"{record['days_late']} calendar day(s) late" in reply
                report['cases'].append({'expected_agent':agent,'question':question,'reply':reply,'routes':routes,'ticket_delta':ticket_delta,'passed':passed,'elapsed_seconds':round(time.monotonic()-start,2),'events':events})
                print(f"{'PASS' if passed else 'FAIL'} case {index+1}/{len(CASES)} {agent}: {reply[:100]}",flush=True)
            check('all_six_specialists_cases',all(case['passed'] for case in report['cases']))
            core.answer(f'Was order {oid} late?',session='memory',owner=owner)
            reply=core.answer('How much did I pay?',session='memory',owner=owner)
            check('memory_payment',f"{record['amount']:.2f} BRL" in reply)
            check('new_context_requires_order','cannot disclose' in core.answer('How much did I pay?',session='fresh',owner=owner))
            check('ownership_denied','cannot disclose' in core.answer(f'How much did I pay for order {oid}?',session='unauthorized',owner='not-the-owner'))
            reply=core.answer(f'Was order {oid} late and what are the refund rules?',session='collaboration',owner=owner)
            check('collaboration',f"{record['days_late']} calendar day(s) late" in reply and 'refund-v1' in reply)
            reply=core.answer(f'Was order {oid} late?',session='retry',owner=owner,fail=True)
            check('temporary_routing_recovered',f"{record['days_late']} calendar day(s) late" in reply and bool(core.rows("SELECT id FROM logs WHERE event='routing_recovered'")))
            docs=core.retrieve('knowledge')
            with patch.object(knowledge,'embed',side_effect=requests.Timeout('injected embedding failure')):
                _,method=knowledge.rank('refund approval',docs)
                check('embedding_failure_fallback',method=='lexical fallback')
            knowledge.embed.cache_clear()
            _,method=knowledge.rank('refund approval',docs)
            check('actual_semantic_recovery',method=='semantic')
            core.answer('Please connect me to a human.',session='human',owner=owner)
            ticket=core.rows('SELECT * FROM tickets ORDER BY id DESC LIMIT 1')[0]
            core.resolve_ticket(ticket['id'],'Reviewed locally: the historical record is confirmed; no payment was made.')
            check('human_resolution',core.rows('SELECT status FROM tickets WHERE id=?',(ticket['id'],))[0]['status']=='resolved' and any('Human support:' in m['body'] for m in core.conversation_history('human',owner)))
            check('no_resolution_in_new_chat',not core.conversation_history('brand-new',owner))
            report['monitoring']=monitoring.dashboard()
    except Exception as exc:
        report['error']=f'{type(exc).__name__}: {exc}'
        print(report['error'],flush=True)
    finally:
        core.DB=original_db
        report['passed']=bool(report['checks']) and all(report['checks'].values()) and 'error' not in report
        Path('local_evaluation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not report['passed']:raise SystemExit(1)

if __name__=='__main__':main()
