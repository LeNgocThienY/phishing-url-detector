import pytest

from phishdet.features import FEATURE_COLUMNS, canonicalize, extract_features, registered_domain


@pytest.mark.parametrize(
    "raw, canon",
    [
        ("https://www.Example.com/a?b=1", "example.com/a?b=1"),
        ("http://example.com", "example.com"),
        ("example.com/path", "example.com/path"),
        ("HTTPS://WWW.EXAMPLE.COM/Path", "example.com/Path"),
    ],
)
def test_canonicalize_removes_scheme_and_www(raw, canon):
    assert canonicalize(raw) == canon


def test_scheme_and_www_do_not_change_features():
    a = extract_features("https://www.example.com/login")
    b = extract_features("http://example.com/login")
    assert a == b


def test_all_columns_present_and_numeric():
    f = extract_features("http://user@1.2.3.4:8080/a/b//c?x=1&y=%20")
    assert list(f) == FEATURE_COLUMNS
    assert all(isinstance(v, (int, float)) for v in f.values())


def test_ip_port_at_redirect():
    f = extract_features("http://user@1.2.3.4:8080/a/b//c?x=1")
    assert f["having_ip"] == 1
    assert f["has_port"] == 1
    assert f["at_count"] == 1
    assert f["redirection"] == 1


def test_shortener_regression():
    # the first version escaped dots twice (r"bit\\.ly"), so this was always 0 at serve time
    assert extract_features("https://bit.ly/3xyz")["is_shortener"] == 1
    assert extract_features("https://bitly-news.com/x")["is_shortener"] == 0


def test_brand_mismatch_and_shared_hosting():
    f = extract_features("https://paypal-secure.web.app/signin")
    assert f["brand_mismatch"] == 1
    assert f["shared_hosting"] == 1
    assert f["sensitive_word_count"] >= 1
    g = extract_features("https://www.paypal.com/signin")
    assert g["brand_mismatch"] == 0
    assert g["shared_hosting"] == 0


def test_suspicious_tld_and_subdomains():
    f = extract_features("http://a.b.secure-login.top/")
    assert f["suspicious_tld"] == 1
    assert f["subdomain_count"] == 2
    assert f["tld_length"] == 3


def test_registered_domain():
    assert registered_domain("https://docs.google.com/forms") == "google.com"
    assert registered_domain("http://news.bbc.co.uk/x") == "bbc.co.uk"


def test_garbage_input_does_not_raise():
    for u in ["", "://", "http://", "not a url", "http://[::1]/x", "http://a:99999/"]:
        extract_features(u)
