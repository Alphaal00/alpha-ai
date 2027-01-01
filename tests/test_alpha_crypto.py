import base64
import json
import unittest

from alpha_crypto import (
    AlphaCryptoError, decrypt_text, encrypt_text, load_keyring,
)


class AlphaCryptoTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "ALPHA_ENCRYPTION_KEYS": json.dumps({
                "1": base64.b64encode(b"a" * 32).decode("ascii"),
                "2": base64.b64encode(b"b" * 32).decode("ascii"),
            }),
            "ALPHA_ENCRYPTION_ACTIVE_VERSION": "2",
        }

    def test_round_trip(self):
        ciphertext, nonce, version = encrypt_text(
            "یادداشت محرمانه", user_id="tenant-a",
            record_type="memory", environ=self.env
        )
        self.assertEqual(version, 2)
        self.assertNotIn("یادداشت محرمانه".encode(), ciphertext)
        self.assertEqual(
            decrypt_text(ciphertext, nonce, version, user_id="tenant-a",
                         record_type="memory", environ=self.env),
            "یادداشت محرمانه",
        )

    def test_tenant_binding_prevents_cross_tenant_decryption(self):
        ciphertext, nonce, version = encrypt_text(
            "private", user_id="tenant-a", record_type="memory", environ=self.env
        )
        with self.assertRaises(AlphaCryptoError):
            decrypt_text(ciphertext, nonce, version, user_id="tenant-b",
                         record_type="memory", environ=self.env)

    def test_record_type_binding_prevents_cross_type_decryption(self):
        ciphertext, nonce, version = encrypt_text(
            "private", user_id="tenant-a", record_type="memory", environ=self.env
        )
        with self.assertRaises(AlphaCryptoError):
            decrypt_text(ciphertext, nonce, version, user_id="tenant-a",
                         record_type="note", environ=self.env)

    def test_tampering_is_rejected(self):
        ciphertext, nonce, version = encrypt_text(
            "private", user_id="tenant-a", record_type="note", environ=self.env
        )
        damaged = ciphertext[:-1] + bytes([ciphertext[-1] ^ 1])
        with self.assertRaises(AlphaCryptoError):
            decrypt_text(damaged, nonce, version, user_id="tenant-a",
                         record_type="note", environ=self.env)

    def test_key_rotation_keeps_old_key_readable(self):
        ciphertext, nonce, version = encrypt_text(
            "old record", user_id="tenant-a", record_type="memory", environ=self.env
        )
        self.assertEqual(version, 2)
        self.env["ALPHA_ENCRYPTION_ACTIVE_VERSION"] = "1"
        self.assertEqual(
            decrypt_text(ciphertext, nonce, version, user_id="tenant-a",
                         record_type="memory", environ=self.env),
            "old record",
        )

    def test_missing_key_fails_closed(self):
        with self.assertRaises(AlphaCryptoError):
            load_keyring({})


if __name__ == "__main__":
    unittest.main()
