def test_desktop_protocol_and_local_request_boundary(monkeypatch,tmp_path):
    monkeypatch.setenv('ONQ_STATE',str(tmp_path/'state'))
    monkeypatch.setattr('onq.store.default_documents',lambda:tmp_path/'documents')
    from fastapi.testclient import TestClient
    from onq.app import app
    with TestClient(app) as client:
        assert client.get('/api/health').json()=={'application':'onq-library','protocol':2,'version':'0.4.1'}
        assert client.patch('/api/settings',json={'paused':True}).status_code==403
        assert client.patch('/api/settings',headers={'X-OnQ-Client':'dashboard','Origin':'https://external.test'},json={'paused':True}).status_code==403
        assert client.patch('/api/settings',headers={'X-OnQ-Client':'dashboard'},json={'paused':True}).status_code==200
        assert client.get('/api/state').json()['settings']['paused'] is True
        reply=client.post('/api/run',headers={'X-OnQ-Client':'dashboard'},json={'mode':'publish'})
        assert reply.status_code==409 and 'disabled' in reply.json()['detail']

        state=client.get('/api/state').json()
        course=state['courses'][0]
        response=client.post('/api/courses/'+course['id']+'/harness/queue',headers={'X-OnQ-Client':'dashboard'})
        assert response.status_code==409 and 'build bundles' in response.json()['detail']
