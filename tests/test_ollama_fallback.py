import requests
from repository_readiness_checker import request_ollama_feedback
S={'score':75,'maximum_score':100,'category':'Needs Improvement','checks':[{'name':'README','status':'PASS','evidence':'present'}],'readme_excerpt':'# Example'}
def test_connection(monkeypatch):
    def boom(*a,**k): raise requests.ConnectionError('down')
    monkeypatch.setattr(requests,'post',boom); f=request_ollama_feedback(S,'qwen2.5:3b',10); assert f['status']=='connection_error'
