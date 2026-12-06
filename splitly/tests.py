from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
from socket import socket
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.db import OperationalError
from django.db.utils import ConnectionHandler
from django.http import HttpResponse
from django.middleware.security import SecurityMiddleware
from django.test import RequestFactory, SimpleTestCase, override_settings

from .environment import database_settings, environment_mode, security_settings


class EnvironmentConfigurationTests(SimpleTestCase):
    base_dir = Path("/splitly-test")
    postgres = {
        "DB_NAME": "splitly",
        "DB_USER": "fixture_user",
        "DB_PASSWORD": "fixture_password",
        "DB_HOST": "db.example.test",
    }
    url = "postgresql://fixture_user:fixture_password@db.example.test/splitly"
    production = {
        "SECRET_KEY": "fixture-key",
        "DEBUG": "False",
        "ALLOWED_HOSTS": " splitly.example.test, www.splitly.example.test ",
        "CSRF_TRUSTED_ORIGINS": " https://splitly.example.test ",
    }

    def database(self, process=None, file=None, production=False):
        return database_settings(process or {}, file or {}, self.base_dir, production)

    def test_existing_postgres_fields_and_ssl_defaults(self):
        database = self.database(file=self.postgres)
        self.assertEqual(database["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(database["PORT"], "5432")
        self.assertEqual(database["OPTIONS"], {"sslmode": "require"})
        local = self.database({**self.postgres, "DB_HOST": "127.0.0.1", "DB_SSLMODE": "disable"})
        self.assertEqual(local["OPTIONS"]["sslmode"], "disable")

    def test_aliases_and_source_precedence(self):
        file = {
            "DJANGO_SECRET_KEY": "file-key", "DJANGO_DEBUG": "True",
            "DJANGO_ALLOWED_HOSTS": "localhost", "DJANGO_CSRF_TRUSTED_ORIGINS": "http://localhost",
        }
        settings = security_settings(self.production, file, True)
        self.assertEqual(settings, (
            "fixture-key", False, ["splitly.example.test", "www.splitly.example.test"],
            ["https://splitly.example.test"],
        ))
        process = {**self.production, "DJANGO_SECRET_KEY": "prefixed-key", "DJANGO_DEBUG": "0"}
        self.assertEqual(security_settings(process, {}, True)[:2], ("prefixed-key", False))
        self.assertEqual(security_settings({}, file, False), (
            "file-key", True, ["localhost"], ["http://localhost"],
        ))

    def test_url_decodes_credentials_and_preserves_options(self):
        for scheme in ("postgres", "postgresql"):
            with self.subTest(scheme=scheme):
                database = self.database({"DATABASE_URL": (
                    f"{scheme}://role%40tenant:p%40ss%3A%2F%25%23%2B@pooler.example.test:6543/"
                    "expense%20data?sslmode=verify-full&connect_timeout=3&application_name=splitly%20audit"
                )})
                self.assertEqual(database["USER"], "role@tenant")
                self.assertEqual(database["PASSWORD"], "p@ss:/%#+")
                self.assertEqual(database["NAME"], "expense data")
                self.assertEqual(database["HOST"], "pooler.example.test")
                self.assertEqual(database["PORT"], "6543")
                self.assertEqual(database["OPTIONS"], {
                    "sslmode": "verify-full", "connect_timeout": "3", "application_name": "splitly audit",
                })

    def test_database_method_precedence_and_field_overrides(self):
        file = {**self.postgres, "DATABASE_URL": self.url}
        self.assertEqual(self.database(file=file)["USER"], "fixture_user")
        self.assertEqual(self.database({"DB_USER": "process_user"}, file)["USER"], "process_user")
        both = {"DB_USER": "process_user", "DATABASE_URL": self.url.replace("fixture_user", "url_user")}
        self.assertEqual(self.database(both, file, True)["USER"], "url_user")

    def test_local_sqlite_defaults_and_explicit_override(self):
        fallback = self.database()
        self.assertEqual(fallback, {
            "ENGINE": "django.db.backends.sqlite3", "NAME": self.base_dir / "db.sqlite3",
        })
        self.assertEqual(self.database({"DJANGO_USE_SQLITE": "1", "DATABASE_URL": self.url}), fallback)
        self.assertEqual(self.database({"DJANGO_USE_SQLITE": "1", "DB_HOST": "incomplete"}), fallback)
        self.assertEqual(
            self.database({"DJANGO_USE_SQLITE": "0"}, {**self.postgres, "DJANGO_USE_SQLITE": "1"})["ENGINE"],
            "django.db.backends.postgresql",
        )

    def test_incomplete_and_malformed_configurations_fail_without_credentials_in_error(self):
        invalid = [
            {"DB_HOST": "db.example.test"}, {"DB_PORT": "5432"},
            {**self.postgres, "DB_PORT": "65536"}, {"DATABASE_URL": "postgresql://db.example.test"},
            {"DATABASE_URL": f"{self.url}?unrecognized_secret=fixture_password"},
            {"DATABASE_URL": "sqlite:///db.sqlite3"},
        ]
        for config in invalid:
            with self.subTest(keys=list(config)):
                with self.assertRaises(ImproperlyConfigured) as raised:
                    self.database(config)
                self.assertNotIn("fixture_password", str(raised.exception))

    def test_unreachable_postgres_does_not_switch_engines(self):
        # Reserve a loopback port without listening, so no server is contacted.
        with socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            url = f"postgresql://unused:unused@127.0.0.1:{reserved.getsockname()[1]}/unused"
            selected = self.database({"DATABASE_URL": url + "?connect_timeout=2&sslmode=disable"})
            wrapper = ConnectionHandler({"default": selected})["default"]
            with self.assertRaises(OperationalError), wrapper.wrap_database_errors:
                wrapper.get_new_connection(wrapper.get_connection_params())
            self.assertEqual(selected["ENGINE"], "django.db.backends.postgresql")

    def test_production_accepts_both_postgres_formats(self):
        security_settings(self.production, {}, True)
        for config in (self.postgres, {"DATABASE_URL": self.url}):
            with self.subTest(keys=list(config)):
                self.assertEqual(self.database(config, production=True)["OPTIONS"], {
                    "sslmode": "require", "gssencmode": "disable",
                })

    def test_production_rejects_absence_sqlite_insecure_ssl_and_local_hosts(self):
        invalid = [
            {}, {"DJANGO_USE_SQLITE": "1", **self.postgres}, {"DATABASE_URL": "sqlite:///local"},
            {"DB_HOST": "db.example.test"}, {**self.postgres, "DB_SSLMODE": "disable"},
            {"DATABASE_URL": self.url + "?sslmode=prefer"},
            {"DATABASE_URL": self.url + "?hostaddr=127.0.0.1"},
            {"DATABASE_URL": self.url + "?gssencmode=require"},
            *({**self.postgres, "DB_HOST": host} for host in
              ("localhost", "127.0.0.1", "::1", "0.0.0.0", "::ffff:127.0.0.1", "/tmp")),
        ]
        for config in invalid:
            with self.subTest(keys=list(config)):
                with self.assertRaises(ImproperlyConfigured):
                    self.database(config, production=True)

    def test_production_requires_secret_safe_hosts_and_https_origins(self):
        changes = [
            {"DEBUG": "true"}, {"SECRET_KEY": " "}, {"ALLOWED_HOSTS": ""},
            {"ALLOWED_HOSTS": "*"}, {"ALLOWED_HOSTS": "localhost"},
            {"CSRF_TRUSTED_ORIGINS": ""}, {"CSRF_TRUSTED_ORIGINS": "http://splitly.example.test"},
            {"CSRF_TRUSTED_ORIGINS": "https://*.example.test"},
            {"CSRF_TRUSTED_ORIGINS": "https://splitly.example.test/login/"},
            {"CSRF_TRUSTED_ORIGINS": "https://splitly.example.test:abc"},
        ]
        for override in changes:
            with self.subTest(override=override):
                with self.assertRaises(ImproperlyConfigured):
                    security_settings({**self.production, **override}, {}, True)

    def test_render_enforces_production_and_invalid_modes_and_booleans_fail(self):
        self.assertEqual(environment_mode({}, {}), "local")
        self.assertEqual(environment_mode({"DJANGO_ENV": "local"}, {"DJANGO_ENV": "production"}), "local")
        for marker in ({"RENDER": "true"}, {"RENDER_SERVICE_ID": "fixture"}):
            mode = environment_mode({**marker, "DJANGO_ENV": "local"}, {})
            self.assertEqual(mode, "production")
            with self.assertRaises(ImproperlyConfigured):
                self.database({"DJANGO_USE_SQLITE": "1"}, production=(mode == "production"))
        with self.assertRaises(ImproperlyConfigured):
            environment_mode({"DJANGO_ENV": "invalid"}, {})
        with self.assertRaises(ImproperlyConfigured):
            security_settings({**self.production, "DEBUG": "maybe"}, {}, True)
        with self.assertRaises(ImproperlyConfigured):
            self.database({"DJANGO_USE_SQLITE": "maybe"})


class RenderConfigurationTests(SimpleTestCase):
    host = "splitly-fixture.onrender.com"
    origin = "https://splitly-fixture.onrender.com"
    postgres = EnvironmentConfigurationTests.postgres
    render = {"RENDER": "true", "RENDER_EXTERNAL_HOSTNAME": host, "RENDER_EXTERNAL_URL": origin}

    def load_settings(self, overrides):
        process = {"DJANGO_SECRET_KEY": "fixture-key-for-render-settings-only", **overrides}
        specification = spec_from_file_location(
            "splitly._fixture_settings", Path(__file__).with_name("settings.py")
        )
        module = module_from_spec(specification)
        with patch.dict(os.environ, process, clear=True), patch("dotenv.dotenv_values", return_value={}):
            specification.loader.exec_module(module)
        return module

    def test_render_derives_host_and_origin(self):
        for endpoint in ({}, {"RENDER_EXTERNAL_HOSTNAME": ""}, {"RENDER_EXTERNAL_URL": ""}):
            with self.subTest(endpoint=endpoint):
                config = self.load_settings(self.render | self.postgres | endpoint | {"DJANGO_ENV": "local"})
                self.assertEqual(config.DJANGO_ENV, "production")
                self.assertEqual(config.ALLOWED_HOSTS, [self.host])
                self.assertEqual(config.CSRF_TRUSTED_ORIGINS, [self.origin])

    def test_render_preserves_explicit_entries_and_avoids_duplicates(self):
        config = self.load_settings(self.render | self.postgres | {
            "ALLOWED_HOSTS": f"custom.example.test,{self.host}",
            "CSRF_TRUSTED_ORIGINS": f"https://custom.example.test,{self.origin}",
        })
        self.assertEqual(config.ALLOWED_HOSTS, ["custom.example.test", self.host])
        self.assertEqual(config.CSRF_TRUSTED_ORIGINS, ["https://custom.example.test", self.origin])

    def test_render_rejects_unsafe_endpoint_or_explicit_entry(self):
        for changes in (
            {"RENDER_EXTERNAL_HOSTNAME": "*"}, {"RENDER_EXTERNAL_HOSTNAME": "localhost"},
            {"RENDER_EXTERNAL_URL": "http://splitly-fixture.onrender.com"},
            {"RENDER_EXTERNAL_URL": f"{self.origin}/login/"},
            {"RENDER_EXTERNAL_URL": f"{self.origin}:8443"},
            {"RENDER_EXTERNAL_URL": "https://other.onrender.com"},
            {"ALLOWED_HOSTS": "*"}, {"CSRF_TRUSTED_ORIGINS": "https://*.example.test"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ImproperlyConfigured):
                self.load_settings(self.render | self.postgres | changes)

    def test_render_retains_production_safety_requirements(self):
        for changes in (
            {"DEBUG": "True"}, {"DJANGO_USE_SQLITE": "1"}, {"DJANGO_SECRET_KEY": " "},
            {"DB_PASSWORD": ""}, {"DB_SSLMODE": "disable"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ImproperlyConfigured):
                self.load_settings(self.render | self.postgres | changes)
        with self.assertRaises(ImproperlyConfigured):
            self.load_settings(self.render)

    def test_production_enables_secure_cookies_and_static_storage(self):
        config = self.load_settings(self.render | self.postgres)
        self.assertTrue(config.SESSION_COOKIE_SECURE)
        self.assertTrue(config.CSRF_COOKIE_SECURE)
        self.assertEqual(config.MIDDLEWARE[:2], [
            "django.middleware.security.SecurityMiddleware",
            "whitenoise.middleware.WhiteNoiseMiddleware",
        ])
        self.assertEqual(
            config.STORAGES["staticfiles"]["BACKEND"],
            "whitenoise.storage.CompressedManifestStaticFilesStorage",
        )

    def test_render_proxied_https_does_not_redirect_again(self):
        config = self.load_settings(self.render | self.postgres)
        with override_settings(
            ALLOWED_HOSTS=config.ALLOWED_HOSTS,
            SECURE_PROXY_SSL_HEADER=config.SECURE_PROXY_SSL_HEADER,
            SECURE_SSL_REDIRECT=config.SECURE_SSL_REDIRECT,
            SECURE_HSTS_SECONDS=config.SECURE_HSTS_SECONDS,
        ):
            factory = RequestFactory()
            middleware = SecurityMiddleware(lambda _request: HttpResponse("OK"))
            redirected = middleware(factory.get("/login/", HTTP_HOST=self.host))
            self.assertEqual(redirected.status_code, 301)
            self.assertEqual(redirected["Location"], f"{self.origin}/login/")
            secure = middleware(factory.get("/login/", HTTP_HOST=self.host, HTTP_X_FORWARDED_PROTO="https"))
            self.assertEqual(secure.status_code, 200)
            self.assertEqual(secure["Strict-Transport-Security"], "max-age=300")

    def test_local_http_and_non_render_proxy_defaults_remain_safe(self):
        local = self.load_settings({"DJANGO_USE_SQLITE": "1"})
        self.assertEqual(local.DATABASES["default"]["ENGINE"], "django.db.backends.sqlite3")
        self.assertFalse(hasattr(local, "SECURE_PROXY_SSL_HEADER"))
        self.assertFalse(hasattr(local, "SECURE_SSL_REDIRECT"))
        self.assertFalse(hasattr(local, "STORAGES"))
        production = self.load_settings(self.postgres | {
            "DJANGO_ENV": "production", "ALLOWED_HOSTS": self.host, "CSRF_TRUSTED_ORIGINS": self.origin,
        })
        self.assertTrue(production.SECURE_SSL_REDIRECT)
        self.assertFalse(hasattr(production, "SECURE_PROXY_SSL_HEADER"))
