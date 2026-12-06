"""Environment settings and database selection for Splitly."""

from ipaddress import ip_address
import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict


POSTGRES_FIELDS = {
    "NAME": "DB_NAME",
    "USER": "DB_USER",
    "PASSWORD": "DB_PASSWORD",
    "HOST": "DB_HOST",
}
SSL_MODES = {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}
TLS_MODES = {"require", "verify-ca", "verify-full"}
HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.IGNORECASE)


def setting(process, file, *names, default=""):
    for source in (process, file):
        for name in names:
            if name in source:
                return source[name]
    return default


def boolean(value, name):
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(f"{name} must be a boolean (true or false).")


def running_on_render(process):
    # Render sets these in the hosting process, not through a project .env.
    return process.get("RENDER", "").strip().lower() == "true" or bool(process.get("RENDER_SERVICE_ID"))


def environment_mode(process, file):
    mode = setting(process, file, "DJANGO_ENV", default="local").strip().lower()
    if mode not in {"local", "production"}:
        raise ImproperlyConfigured("DJANGO_ENV must be local or production.")

    if running_on_render(process):
        return "production"
    return mode


def comma_list(value):
    return [part.strip() for part in value.split(",") if part.strip()]


def public_hostname(value):
    host = value.lower().removesuffix(".")
    try:
        address = ip_address(host)
    except ValueError:
        labels = host.split(".")
        return (
            len(host) <= 253
            and len(labels) > 1
            and not labels[-1].isdigit()
            and all(HOST_LABEL.fullmatch(label) for label in labels)
            and not host.endswith((".localhost", ".local", ".localdomain"))
            and not host.startswith("localhost.")
        )
    mapped = getattr(address, "ipv4_mapped", None)
    address = mapped or address
    return not (address.is_loopback or address.is_unspecified or address.is_link_local)


def exact_web_host(value):
    if value.startswith("[") and value.endswith("]"):
        return ":" in value and public_hostname(value[1:-1])
    return ":" not in value and public_hostname(value)


def trusted_https_origin(value):
    # urlsplit normalizes certain whitespace and accepts userinfo. Reject both.
    if any(char.isspace() or ord(char) < 32 for char in value) or any(
        char in value for char in ("?", "#", "\\", "@")
    ):
        return False
    try:
        origin = urlsplit(value)
        host = origin.netloc.rsplit(":", 1)[0] if origin.port is not None else origin.netloc
        return (
            origin.scheme == "https"
            and exact_web_host(host)
            and not origin.path
            and (origin.port is None or origin.port > 0)
        )
    except ValueError:
        return False


def render_endpoint(process):
    host = process.get("RENDER_EXTERNAL_HOSTNAME", "").strip().lower()
    url = process.get("RENDER_EXTERNAL_URL", "").strip()
    if host and not exact_web_host(host):
        raise ImproperlyConfigured("RENDER_EXTERNAL_HOSTNAME must be an exact public hostname.")
    if url:
        if not trusted_https_origin(url):
            raise ImproperlyConfigured("RENDER_EXTERNAL_URL must be an exact HTTPS origin.")
        endpoint = urlsplit(url)
        if endpoint.port is not None:
            raise ImproperlyConfigured("RENDER_EXTERNAL_URL must use the default HTTPS port.")
        url_host = endpoint.netloc.lower()
        if host and host != url_host:
            raise ImproperlyConfigured("RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_URL must match.")
        host = url_host
    return host


def security_settings(process, file, production):
    secret = setting(process, file, "DJANGO_SECRET_KEY", "SECRET_KEY")
    if not secret.strip():
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY or SECRET_KEY to a nonblank value.")
    debug = boolean(setting(process, file, "DJANGO_DEBUG", "DEBUG", default="False"), "DEBUG")
    hosts = comma_list(setting(
        process, file, "DJANGO_ALLOWED_HOSTS", "ALLOWED_HOSTS",
        default="" if production else "127.0.0.1,localhost",
    ))
    origins = comma_list(setting(
        process, file, "DJANGO_CSRF_TRUSTED_ORIGINS", "CSRF_TRUSTED_ORIGINS",
    ))
    if production:
        if debug:
            raise ImproperlyConfigured("DEBUG must be false in production.")
        if running_on_render(process):
            render_host = render_endpoint(process)
            if render_host:
                if render_host not in hosts:
                    hosts.append(render_host)
                render_origin = f"https://{render_host}"
                if render_origin not in origins:
                    origins.append(render_origin)
        if not hosts or not all(exact_web_host(host) for host in hosts):
            raise ImproperlyConfigured("Set ALLOWED_HOSTS to exact production hostnames without wildcards.")
        if not origins or not all(trusted_https_origin(origin) for origin in origins):
            raise ImproperlyConfigured("Set CSRF_TRUSTED_ORIGINS to exact HTTPS origins without paths or wildcards.")
    return secret, debug, hosts, origins


def parse_postgres_url(url):
    if not url.startswith(("postgres://", "postgresql://")):
        raise ImproperlyConfigured("DATABASE_URL must use the postgres or postgresql scheme.")
    try:
        options = conninfo_to_dict(url)
    except (ProgrammingError, ValueError, UnicodeError):
        raise ImproperlyConfigured("DATABASE_URL is not a valid PostgreSQL connection URL.") from None

    fields = {
        "NAME": options.pop("dbname", ""),
        "USER": options.pop("user", ""),
        "PASSWORD": options.pop("password", ""),
        "HOST": options.pop("host", ""),
        "PORT": options.pop("port", "5432"),
    }
    return fields, options


def database_settings(process, file, base_dir, production):
    use_sqlite = boolean(setting(process, file, "DJANGO_USE_SQLITE", default="0"), "DJANGO_USE_SQLITE")
    sqlite = {"ENGINE": "django.db.backends.sqlite3", "NAME": base_dir / "db.sqlite3"}
    if use_sqlite:
        if production:
            raise ImproperlyConfigured("DJANGO_USE_SQLITE is only supported in local mode.")
        return sqlite

    # Choose the connection format from the highest-priority source that
    # specifies a URL or a connection field. Then resolve individual fields.
    process_uses_fields = any(name in process for name in POSTGRES_FIELDS.values())
    url = setting(process, file, "DATABASE_URL").strip()
    if process_uses_fields and "DATABASE_URL" not in process:
        url = ""

    if url:
        fields, options = parse_postgres_url(url)
        config_label = "DATABASE_URL"
    elif any(name in process or name in file for name in (*POSTGRES_FIELDS.values(), "DB_PORT", "DB_SSLMODE")):
        fields = {key: setting(process, file, name) for key, name in POSTGRES_FIELDS.items()}
        fields["PORT"] = setting(process, file, "DB_PORT", default="5432")
        options = {"sslmode": setting(process, file, "DB_SSLMODE", default="require").strip().lower()}
        config_label = "DB_NAME, DB_USER, DB_PASSWORD and DB_HOST"
    elif production:
        raise ImproperlyConfigured("Production requires DATABASE_URL or a complete DB_* PostgreSQL configuration.")
    else:
        return sqlite

    if not all(fields[key].strip() for key in POSTGRES_FIELDS):
        raise ImproperlyConfigured(f"Incomplete PostgreSQL configuration. Check {config_label}.")
    port = fields["PORT"].strip()
    if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
        raise ImproperlyConfigured("PostgreSQL requires a valid TCP port (1–65535).")
    fields["PORT"] = port
    fields["HOST"] = fields["HOST"].strip()
    # Splitly uses one TCP endpoint, including a Supabase pooler when specified.
    if any(char in fields["HOST"] for char in (",", "/", "\\")):
        raise ImproperlyConfigured("PostgreSQL configuration requires a single TCP hostname.")

    sslmode = options.setdefault("sslmode", "require")
    if sslmode not in SSL_MODES:
        raise ImproperlyConfigured("Use a valid PostgreSQL sslmode or DB_SSLMODE.")
    if production:
        if sslmode not in TLS_MODES:
            raise ImproperlyConfigured("Production PostgreSQL requires TLS (sslmode=require, verify-ca or verify-full).")
        if not public_hostname(fields["HOST"]) or {"hostaddr", "service"} & options.keys():
            raise ImproperlyConfigured("Production PostgreSQL requires an explicit nonlocal hosted endpoint.")
        # libpq can otherwise prefer GSS encryption over TLS when available.
        if options.get("gssencmode") == "require":
            raise ImproperlyConfigured("Production PostgreSQL must negotiate TLS; gssencmode=require is unsupported.")
        options["gssencmode"] = "disable"

    return {
        "ENGINE": "django.db.backends.postgresql",
        **fields,
        "OPTIONS": options,
        "CONN_MAX_AGE": 0,
    }
