"""SSRF guard for images embedded in reports."""

import ipaddress
import socket

import pytest

import maigret.report as report


def _getaddrinfo_for(ip):
    def fake(host, port):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))]
    return fake


class TestIsSafeReportImageUrl:
    def test_non_string_is_rejected(self):
        assert report._is_safe_report_image_url(None) is False
        assert report._is_safe_report_image_url(123) is False

    def test_non_http_schemes_are_rejected(self):
        assert report._is_safe_report_image_url("file:///etc/passwd") is False
        assert report._is_safe_report_image_url("ftp://example.com/x.png") is False
        assert report._is_safe_report_image_url("gopher://example.com/") is False

    def test_hostless_url_is_rejected(self):
        assert report._is_safe_report_image_url("https://") is False

    def test_loopback_literal_is_rejected(self):
        assert report._is_safe_report_image_url("http://127.0.0.1/x.png") is False

    def test_private_literal_is_rejected(self):
        assert report._is_safe_report_image_url("http://192.168.1.1/x.png") is False

    def test_cloud_metadata_address_is_rejected(self):
        assert report._is_safe_report_image_url("http://169.254.169.254/latest") is False

    def test_public_literal_is_accepted(self):
        assert report._is_safe_report_image_url("https://8.8.8.8/x.png") is True

    def test_dns_failure_is_rejected(self, monkeypatch):
        def boom(host, port):
            raise socket.gaierror("no such host")
        monkeypatch.setattr(socket, "getaddrinfo", boom)
        assert report._is_safe_report_image_url("https://nope.invalid/x.png") is False

    def test_hostname_resolving_to_private_ip_is_rejected(self, monkeypatch):
        monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo_for("10.0.0.5"))
        assert report._is_safe_report_image_url("https://internal.example/x.png") is False

    def test_hostname_resolving_to_public_ip_is_accepted(self, monkeypatch):
        monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo_for("93.184.216.34"))
        assert report._is_safe_report_image_url("https://example.com/x.png") is True

    def test_ipv4_mapped_public_address_is_accepted(self, monkeypatch):
        monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo_for("::ffff:8.8.8.8"))
        assert report._is_safe_report_image_url("https://example.com/x.png") is True

    def test_ipv4_mapped_private_address_is_rejected(self, monkeypatch):
        monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo_for("::ffff:127.0.0.1"))
        assert report._is_safe_report_image_url("https://example.com/x.png") is False

    def test_multicast_is_rejected(self, monkeypatch):
        monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo_for("224.0.0.1"))
        assert report._is_safe_report_image_url("https://example.com/x.png") is False


class TestPdfReportLinkCallback:
    def test_safe_public_url_passes_through(self, monkeypatch):
        monkeypatch.setattr(socket, "getaddrinfo", _getaddrinfo_for("93.184.216.34"))
        uri = "https://example.com/avatar.png"
        assert report._pdf_report_link_callback(uri, None) == uri

    def test_unsafe_url_gets_the_blank_placeholder(self):
        assert report._pdf_report_link_callback("file:///etc/passwd", None) == report._BLANK_IMAGE_PATH

    def test_metadata_url_gets_the_blank_placeholder(self):
        assert (
            report._pdf_report_link_callback("http://169.254.169.254/latest/meta-data", None)
            == report._BLANK_IMAGE_PATH
        )
