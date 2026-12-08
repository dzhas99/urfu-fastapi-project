from fastapi.testclient import TestClient
from todo_app.main import create_app as todo_app
from shorturl_app.main import create_app as shorturl_app


def test_todo_crud(tmp_path):
    with TestClient(todo_app(tmp_path)) as client:
        assert client.get('/docs').status_code == 200
        assert client.get('/items').json() == []
        response = client.post('/items', json={'title': 'Учебное задание'})
        assert response.status_code == 201
        item = response.json()
        assert item['description'] is None and item['completed'] is False
        path = f"/items/{item['id']}"
        assert client.get(path).json() == item
        assert client.get('/items').json() == [item]
        response = client.put(path, json={'title': 'Готово', 'description': 'Проверено', 'completed': True})
        assert response.status_code == 200
        assert response.json()['completed'] is True
        assert client.delete(path).status_code == 204
        assert client.get(path).status_code == 404
        assert client.get('/items').json() == []


def test_todo_validation_and_missing(tmp_path):
    with TestClient(todo_app(tmp_path)) as client:
        assert client.post('/items', json={}).status_code == 422
        assert client.post('/items', json={'title': '  '}).status_code == 422
        assert client.put('/items/999', json={'title': 'missing'}).status_code == 404
        assert client.delete('/items/999').status_code == 404
        assert client.get('/items/abc').status_code == 422


def test_todo_persistence(tmp_path):
    with TestClient(todo_app(tmp_path)) as client:
        item = client.post('/items', json={'title': "O'Reilly; DROP TABLE items;"}).json()
    with TestClient(todo_app(tmp_path)) as restarted:
        assert restarted.get('/items').json() == [item]
        assert restarted.get(f"/items/{item['id']}").status_code == 200


def test_shortener_routes(tmp_path):
    url = 'https://example.com/page?q=1'
    with TestClient(shorturl_app(tmp_path)) as client:
        assert client.get('/docs').status_code == 200
        response = client.post('/shorten', json={'url': url})
        assert response.status_code == 201
        link = response.json()
        short_id = link['short_id']
        assert len(short_id) == 8
        assert link['short_url'] == 'http://testserver/' + short_id
        assert client.get('/stats/' + short_id).json() == {'short_id': short_id, 'full_url': url}
        redir = client.get('/' + short_id, follow_redirects=False)
        assert redir.status_code == 307 and redir.headers['location'] == url


def test_shortener_validation(tmp_path):
    with TestClient(shorturl_app(tmp_path)) as client:
        for url in ('', 'not-a-url', 'javascript:alert(1)', 'ftp://example.com'):
            assert client.post('/shorten', json={'url': url}).status_code == 422
        assert client.get('/missing').status_code == 404
        assert client.get('/stats/missing').status_code == 404


def test_shortener_persistence(tmp_path):
    url = 'https://example.org/'
    with TestClient(shorturl_app(tmp_path)) as client:
        link = client.post('/shorten', json={'url': url}).json()
    with TestClient(shorturl_app(tmp_path)) as restarted:
        short_id = link['short_id']
        assert restarted.get('/stats/' + short_id).json()['full_url'] == url
        assert restarted.get('/' + short_id, follow_redirects=False).headers['location'] == url


def test_shortener_collision(tmp_path, monkeypatch):
    import shorturl_app.main as service
    ids = iter(['abcd1234', 'abcd1234', '1234abcd'])
    monkeypatch.setattr(service.secrets, 'token_hex', lambda _: next(ids))
    with TestClient(shorturl_app(tmp_path)) as client:
        first = client.post('/shorten', json={'url': 'https://example.com'}).json()
        second = client.post('/shorten', json={'url': 'https://example.org'}).json()
        assert first['short_id'] != second['short_id']
        assert client.get('/stats/' + first['short_id']).json()['full_url'] == 'https://example.com'
