"""End-to-end test against a throwaway instance: all tools, limits, auth, OAuth flow. Started by run.sh."""
import json,urllib.request,urllib.parse,urllib.error,gzip,hashlib,base64,secrets,re,time
B='http://127.0.0.1:3999'; K='testkey'; PIN='4711'
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
op=urllib.request.build_opener(NR)
def req(m,path,body=None,h=None,url=None):
    r=urllib.request.Request(url or B+path,data=body,method=m,headers=h or {})
    try: x=op.open(r,timeout=25)
    except urllib.error.HTTPError as e: x=e
    return x.status if hasattr(x,'status') else x.code,dict(x.headers),x.read().decode(errors='replace')
def rpc(method,params,tok=K,raw=None,extra=None):
    b=raw or json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode()
    h={'Content-Type':'application/json','Accept':'application/json, text/event-stream'}
    if tok: h['Authorization']='Bearer '+tok
    h.update(extra or {})
    s,_,t=req('POST','/mcp',b,h)
    m=re.search(r'^data: (.*)$',t,re.M)
    try: return s,json.loads(m.group(1) if m else t)
    except Exception: return s,t[:200]
def tool(n,a,**k):
    s,r=rpc('tools/call',{'name':n,'arguments':a},**k); return s,(r.get('result') or r) if isinstance(r,dict) else r
FAILED=[]
def ok(n,c,i=''):
    print('OK  ' if c else 'FAIL',n,i)
    if not c: FAILED.append(n)
for _ in range(60):
    try:
        if req('GET','/health')[0]==200: break
    except Exception: pass
    time.sleep(1)
print(req('GET','/health')[2])
s,r=rpc('initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'t','version':'1'}}); ok('initialize',s==200 and 'serverInfo' in r.get('result',{}))
s,r=rpc('tools/list',{}); T=r['result']['tools']; ok('tools/list',len(T)==6,[t['name'] for t in T])
s,r=tool('memory_store',{'content':'Der Käse liegt im Kühlschrank – Prüfung äöüß','tags':['test','küche'],'metadata':{'a':{'b':[1,2]}}}); t=r['content'][0]['text']; i=re.search(r'[0-9a-f-]{36}',t).group(0); ok('store',s==200 and 'Käse' in t)
tool('memory_store',{'content':'Das Motorrad braucht neue Reifen','tags':['test']})
s,r=tool('memory_search',{'query':'Wo ist das Milchprodukt?'}); x=r['content'][0]['text']; ok('semantic search',x.find('Käse')<x.find('Motorrad') and 'Käse' in x)
s,r=tool('memory_search',{'query':'Lebensmittel','tags':['küche']}); ok('search with tag','Motorrad' not in r['content'][0]['text'])
s,r=tool('memory_list',{'limit':5}); ok('list','Reifen' in r['content'][0]['text'])
s,r=tool('memory_update',{'id':i,'content':'Der Käse ist aufgegessen','metadata':{'x':1}}); ok('update','aufgegessen' in r['content'][0]['text'])
s,r=tool('memory_stats',{}); ok('stats',s==200 and not r.get('isError'))
s,r=tool('memory_delete',{'id':i}); ok('delete',not r.get('isError'))
s,r=tool('memory_store',{'content':'x','tags':['t']*2000}); ok('2000 elements rejected',bool(r.get('isError') or r.get('error')),str(r)[:110])
s,r=rpc('',{},raw=b'{"jsonrpc":"2.0","id":1,"method":"ping","x":"'+b'a'*1500000+b'"}'); ok('1.5 MB rejected',s==413,s)
s,r=rpc('ping',{},tok=None); ok('no token',s==401,s)
s,r=rpc('ping',{},tok='falsch'); ok('wrong token',s==401,s)
g=gzip.compress(b'{"a":"'+b'0'*50_000_000+b'"}')
s,r=rpc('',{},raw=g,tok=None,extra={'Content-Encoding':'gzip'}); ok('gzip bomb without login',s==401,s)
s,_,_=req('POST','/mcp',b'{kaputt',{'Content-Type':'application/json'}); ok('broken JSON without login: only 401',s==401,s)
s,_,t=req('POST','/confirm',gzip.compress(b'pin=1'),{'Content-Type':'application/x-www-form-urlencoded','Content-Encoding':'gzip'}); ok('gzip to /confirm rejected',s==415,s)
# OAuth like claude.ai
s,_,t=req('GET','/.well-known/oauth-authorization-server'); md=json.loads(t); ok('OAuth metadata',s==200)
s,_,t=req('POST','/register',json.dumps({'client_name':'t','redirect_uris':['https://claude.ai/api/mcp/auth_callback'],'token_endpoint_auth_method':'none','grant_types':['authorization_code','refresh_token'],'response_types':['code']}).encode(),{'Content-Type':'application/json'}); c=json.loads(t); ok('registration',s==201,s)
v=secrets.token_urlsafe(48); ch=base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b'=').decode()
q=urllib.parse.urlencode({'response_type':'code','client_id':c['client_id'],'redirect_uri':c['redirect_uris'][0],'code_challenge':ch,'code_challenge_method':'S256','state':'zz','scope':'mcp:tools'})
s,h,_=req('GET','/authorize?'+q); L=h.get('Location') or h.get('location') or ''; ok('authorize -> consent',s==302 and '/consent' in L,s)
q2=urllib.parse.urlparse(L).query
F={'Content-Type':'application/x-www-form-urlencoded'}
s,_,_=req('POST','/confirm?'+q2,b'pin=0000',F); ok('wrong PIN',s==403,s)
s,h,t=req('POST','/confirm?'+q2,('pin='+PIN).encode(),F); L=h.get('Location') or h.get('location') or ''; code=urllib.parse.parse_qs(urllib.parse.urlparse(L).query).get('code',[None])[0]; ok('correct PIN -> code',bool(code),(s,t[:120] if not code else ''))
s,_,t=req('POST','/token',urllib.parse.urlencode({'grant_type':'authorization_code','code':code,'redirect_uri':c['redirect_uris'][0],'client_id':c['client_id'],'code_verifier':v}).encode(),F); tk=json.loads(t); ok('token',s==200 and 'access_token' in tk,s)
s,r=tool('memory_list',{'limit':1},tok=tk.get('access_token')); ok('tool with OAuth token',s==200 and 'Reifen' in str(r),s)
s,_,t=req('POST','/token',urllib.parse.urlencode({'grant_type':'refresh_token','refresh_token':tk.get('refresh_token'),'client_id':c['client_id']}).encode(),F); ok('refresh',s==200,s)
raise SystemExit(1 if FAILED else 0)
