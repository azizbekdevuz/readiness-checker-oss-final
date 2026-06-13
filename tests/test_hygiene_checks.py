from repository_readiness_checker import DEFAULT_CONFIG, analyze_repository
def get(result,name): return next(c for c in result['checks'] if c['name']==name)
def test_env(basic_repository):
    (basic_repository/'.env').write_text('SECRET=x'); r=analyze_repository(basic_repository,DEFAULT_CONFIG); assert get(r,'No exposed environment files')['status']=='FAIL'
def test_env_example(basic_repository):
    (basic_repository/'.env.example').write_text('SECRET=replace'); r=analyze_repository(basic_repository,DEFAULT_CONFIG); assert get(r,'No exposed environment files')['passed']
def test_cache(basic_repository):
    d=basic_repository/'__pycache__'; d.mkdir(); (d/'x.pyc').write_bytes(b'x'); r=analyze_repository(basic_repository,DEFAULT_CONFIG); assert get(r,'No committed cache artifacts')['status']=='WARNING'
