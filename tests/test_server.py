"""Testes do ARA 426 Pulse — sem rede externa.

O banco vai para um arquivo temporário e os alvos de verificação são
endereços privados (recusados antes de qualquer requisição) ou IPs
públicos literais (validação sem DNS). O servidor HTTP sobe em
127.0.0.1 numa porta efêmera.
"""
import importlib.util
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="ara426-test-")
os.environ["ARA426_DB"] = str(Path(_TMP) / "pulse-test.db")
os.environ.pop("HOST", None)  # garante o padrão 127.0.0.1

_SPEC = importlib.util.spec_from_file_location(
    "ara426_server", Path(__file__).resolve().parents[1] / "src" / "server.py"
)
server = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(server)


class TestConfiguracao(unittest.TestCase):
    def test_bind_padrao_e_localhost(self):
        self.assertEqual(server.HOST, "127.0.0.1")

    def test_porta_e_intervalo_padrao(self):
        self.assertEqual(server.PORT, 4260)
        self.assertGreaterEqual(server.INTERVAL, 15)


class TestValidacaoDeUrl(unittest.TestCase):
    def test_recusa_loopback_e_privados(self):
        for url in (
            "http://127.0.0.1:4260/",
            "http://10.0.0.5/",
            "http://192.168.1.10/health",
            "http://[::1]/",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    server.public_url(url)

    def test_recusa_esquema_e_credenciais(self):
        for url in ("ftp://example.com/", "https://user:pass@8.8.8.8/", "sem-esquema"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    server.public_url(url)

    def test_aceita_ip_publico_literal_sem_dns(self):
        self.assertEqual(server.public_url("http://8.8.8.8/health"), "http://8.8.8.8/health")


class TestChecagemEHistorico(unittest.TestCase):
    def setUp(self):
        conn = server.db()
        conn.execute("DELETE FROM checks")
        conn.execute("DELETE FROM monitors")
        cur = conn.execute(
            "INSERT INTO monitors(name,url,created_at) VALUES(?,?,?)",
            ("alvo-local", "http://127.0.0.1:9/", 0),
        )
        conn.commit()
        self.monitor_id = cur.lastrowid
        conn.close()

    def test_alvo_privado_falha_sem_rede_e_grava_historico(self):
        resultado = server.perform_check(self.monitor_id, "http://127.0.0.1:9/")
        self.assertFalse(resultado["ok"])
        self.assertIsNone(resultado["status_code"])
        self.assertIn("privados", resultado["detail"])
        monitores = server.snapshot()
        self.assertEqual(len(monitores), 1)
        self.assertEqual(len(monitores[0]["history"]), 1)
        self.assertEqual(monitores[0]["latest"]["ok"], 0)


class TestServidorHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_get_raiz_200(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as resp:
            corpo = resp.read().decode("utf-8")
        self.assertEqual(resp.status, 200)
        self.assertIn("ARA 426 Pulse", corpo)

    def test_get_api_monitors(self):
        with urllib.request.urlopen(self.base + "/api/monitors", timeout=5) as resp:
            dados = json.loads(resp.read())
        self.assertEqual(resp.status, 200)
        self.assertIn("monitors", dados)
        self.assertEqual(dados["interval_seconds"], server.INTERVAL)

    def test_post_url_privada_recusado(self):
        req = urllib.request.Request(
            self.base + "/api/monitors",
            data=json.dumps({"name": "x", "url": "http://127.0.0.1/"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

    def test_rota_desconhecida_404(self):
        req = urllib.request.Request(self.base + "/api/nada", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
