import unittest
from unittest.mock import patch
from mail_transport import MailConfig, build_message, submit


class MailTransportTests(unittest.TestCase):
    def setUp(self):
        self.config = MailConfig("mail.example.test", "service@example.test",
                                 "test-secret", "service@example.test")

    def test_disabled_by_default(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "mail_disabled"):
                MailConfig.from_env()

    def test_header_injection(self):
        for recipient, subject in [
            ("a@example.test\r\nBcc: b@example.test", "hello"),
            ("a@example.test", "hello\nBcc: b@example.test"),
        ]:
            with self.assertRaises(ValueError):
                build_message(self.config, recipient, subject, "body")

    def test_message_and_tls(self):
        msg = build_message(self.config, "a@example.test", "Привет", "Тест")
        with patch("mail_transport.smtplib.SMTP_SSL") as smtp:
            client = smtp.return_value.__enter__.return_value
            client.send_message.return_value = {}
            self.assertEqual(submit(self.config, msg), {})
            client.login.assert_called_once_with("service@example.test", "test-secret")
            client.send_message.assert_called_once_with(
                msg, from_addr="service@example.test", to_addrs=["a@example.test"])
            self.assertTrue(smtp.call_args.kwargs["context"].check_hostname)

    def test_starttls_before_authentication(self):
        config = MailConfig("mail.example.test", "service@example.test",
                            "test-secret", "service@example.test", 587)
        msg = build_message(config, "a@example.test", "Hello", "Body")
        with patch("mail_transport.smtplib.SMTP") as smtp:
            client = smtp.return_value.__enter__.return_value
            submit(config, msg)
            self.assertEqual([c[0] for c in client.method_calls],
                             ["ehlo", "starttls", "ehlo", "login", "send_message"])

    def test_secret_not_in_repr(self):
        self.assertNotIn("test-secret", repr(self.config))
