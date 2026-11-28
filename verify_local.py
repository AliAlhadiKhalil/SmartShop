"""Optional local Ollama smoke test. Uses a temporary runtime DB; no Twilio calls."""
import json
from pathlib import Path
import tempfile
import core
import intent

def main():
    oid='000e906b789b55f64edcb1f84030f90d'
    persona=core.business.demo_customer()
    results=[]
    with tempfile.TemporaryDirectory(prefix='smartshop-live-') as directory:
        core.DB=Path(directory)/'runtime.db'
        for question in [f'Was my order {oid} late?', 'How many days late was it?',
                         'What is your refund policy?', f'Can I get a refund for order {oid}?']:
            reply=core.answer(question, session='local-verification', owner=persona['customer_unique_id'])
            results.append({'question':question,'reply':reply})
        assert '2 calendar day(s) late' in results[0]['reply'], results
        assert '2 calendar day(s) late' in results[1]['reply'], results
        assert not core.rows('SELECT * FROM tickets')
        events=core.rows('SELECT event,detail FROM logs')
        report={'model':'qwen2.5:3b','results':results,'tickets':0,'events':events}
        Path('local_verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(results,indent=2))
        print('PASS: historical two-day delay and no unrequested tickets')

if __name__=='__main__':main()
