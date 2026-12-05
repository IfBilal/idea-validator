import os,json,sys,urllib.request as u,urllib.error as e
m,fb=sys.argv[1],sys.argv[2]=='1'
r=u.Request('http://localhost:8000/llm/v1/chat/completions',json.dumps({'run_id':'keycheck','agent':'check','model':m,'allow_fallback':fb,'max_tokens':300,'messages':[{'role':'user','content':'Reply with the single word ok.'}]}).encode(),{'content-type':'application/json','x-internal-token':os.environ['INTERNAL_TOKEN']})
try:
    d=json.loads(u.urlopen(r,timeout=120).read())
    print({k:d.get(k) for k in ['alias','provider','model','fallback_from']}, repr((d.get('choices') or [{}])[0].get('message',{}).get('content'))[:60])
except e.HTTPError as x: print('HTTP',x.code,x.read().decode()[:200])
