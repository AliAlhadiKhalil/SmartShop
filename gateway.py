import os, hashlib
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import Response
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse
import core
app=FastAPI();core.init()
@app.get('/health')

def health():return {'status':'ok'}
@app.post('/twilio/message')
async def message(request:Request):
 form=dict(await request.form());token=os.getenv('TWILIO_AUTH_TOKEN');url=os.getenv('PUBLIC_WEBHOOK_URL')
 if not token or not url or not RequestValidator(token).validate(url,form,request.headers.get('X-Twilio-Signature','')):raise HTTPException(403,'Invalid signature or configuration')
 sender=form.get('From','');session=hashlib.sha256(sender.encode()).hexdigest();sid=form.get('MessageSid','')
 if not sid:raise HTTPException(400,'Missing message SID')
 # Reserve inbound message before processing; duplicates never execute tools again.
 with core.db() as db:
  result=db.execute('INSERT OR IGNORE INTO incoming VALUES(?,?)',(sid,''))
  fresh=result.rowcount==1
 response=MessagingResponse()
 if fresh:
  # Only explicitly configured demo number maps to fictional customer.
  owner='demo' if sender and sender==os.getenv('DEMO_TWILIO_FROM') else None
  import asyncio
  reply=await asyncio.to_thread(core.answer,form.get('Body',''),session,'whatsapp' if sender.startswith('whatsapp:') else 'sms',owner)
  with core.db() as db:db.execute('UPDATE incoming SET reply=? WHERE sid=?',(reply,sid))
  response.message(reply)
 return Response(str(response),media_type='application/xml')
