import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from app import Handler

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = 'http://127.0.0.1:' + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, payload):
        request = Request(self.url + '/api/recommendations', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
        return json.load(urlopen(request))

    def test_options_and_plan(self):
        options = json.load(urlopen(self.url + '/api/options'))
        self.assertIn('Alcalá De Henares', options['municipios'])
        self.assertNotIn('Alcalá De Henares', options['municipios_con_eventos'])
        workshops = json.load(urlopen(self.url + '/api/workshops?municipio=Alcal%C3%A1%20de%20Henares'))
        self.assertEqual(workshops['latest_year'], 2024)
        self.assertGreater(workshops['count'], 0)
        result = self.post({'municipio':'Madrid', 'intereses':['cultura'], 'semana_inicio':options['today']})
        self.assertFalse(result['demo'])
        self.assertTrue(all(x['municipio'] == 'Madrid' and not x['demo'] for x in result['recommendations']))

    def test_invalid_payloads(self):
        for payload in [[], {'municipio':'Madrid', 'intereses':'cultura'}, {'municipio':'Madrid', 'intereses':['cultura'], 'limite':-1}, {'municipio':'Madrid', 'intereses':['cultura'], 'dias':[7]}]:
            with self.assertRaises(HTTPError) as error:
                self.post(payload)
            self.assertEqual(error.exception.code, 400)

    def test_static_path_traversal(self):
        for path in ['/%2e%2e/app.py', '/..%5capp.py']:
            with self.assertRaises(HTTPError) as error:
                urlopen(self.url + path)
            self.assertEqual(error.exception.code, 404)

if __name__ == '__main__':
    unittest.main()
