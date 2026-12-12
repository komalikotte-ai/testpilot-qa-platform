"""Regression tests for execution target validation."""

import socket

import pytest

from app.services.execution import _validate_target


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/resource",
        "https:///missing-host",
        "https://user:password@example.com/",
        "https://example.com:invalid/",
    ],
)
def test_rejects_malformed_or_unsupported_target_urls(url):
    with pytest.raises(ValueError):
        _validate_target(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000",
        "http://10.0.0.8",
        "http://172.16.0.4",
        "http://192.168.1.20",
        "http://169.254.10.2",
        "http://[::1]",
    ],
)
def test_rejects_non_public_ip_targets_by_default(monkeypatch, url):
    monkeypatch.delenv("ALLOW_PRIVATE_TARGETS", raising=False)
    with pytest.raises(ValueError, match="private or non-public"):
        _validate_target(url)


def test_rejects_hostname_that_resolves_to_private_address(monkeypatch):
    monkeypatch.delenv("ALLOW_PRIVATE_TARGETS", raising=False)
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.10", 80))
        ],
    )

    with pytest.raises(ValueError, match="private or non-public"):
        _validate_target("https://internal.example")


def test_accepts_public_ip_target(monkeypatch):
    monkeypatch.delenv("ALLOW_PRIVATE_TARGETS", raising=False)
    _validate_target("https://1.1.1.1/")


def test_accepts_public_hostname_resolution(monkeypatch):
    monkeypatch.delenv("ALLOW_PRIVATE_TARGETS", raising=False)
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        ],
    )

    _validate_target("https://public.example")


def test_private_targets_require_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("ALLOW_PRIVATE_TARGETS", "true")
    _validate_target("http://127.0.0.1:8000")
