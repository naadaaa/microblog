def test_home_redirects_to_login(client):
    response = client.get('/')
    assert response.status_code == 302
    assert '/auth/login' in response.headers['Location']


def test_login_page(client):
    response = client.get('/auth/login')
    assert response.status_code == 200
    assert b'Microblog' in response.data
