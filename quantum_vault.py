#!/usr/bin/env python3
"""
quantum_vault v2 - AES-256-GCM encrypted storage for text & files
~128-bit quantum-resistant symmetric encryption (Grover-proof)
Local only. No cloud. Single-device use.

Current: AES-256-GCM + HKDF-SHA512
Future-ready: placeholders for ML-KEM/Kyber hybrid
"""

import argparse
import base64
import json
import os
import sqlite3
import sys
import time
from typing import Any, Dict, List, Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

QUANTUM_PQC_AVAILABLE = False  # Placeholder for real PQ libs later


class QuantumVault:
    """Encrypted vault for text conversations and file contents."""

    def __init__(
        self,
        db_path: str = "quantum_vault.db",
        master_key_path: str = ".quantum_master.key",
    ):
        self.db_path = db_path
        self.master_key_path = master_key_path
        self._master_key: bytes = self._load_or_generate_master_key()
        self._init_database()

    def _load_or_generate_master_key(self) -> bytes:
        if os.path.isfile(self.master_key_path):
            with open(self.master_key_path, "rb") as f:
                key = f.read()
                if len(key) != 32:
                    raise ValueError("Invalid master key length")
                return key

        key = os.urandom(32)
        key = self._hkdf_derive(key)

        tmp = self.master_key_path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(key)
        os.replace(tmp, self.master_key_path)

        try:
            os.chmod(self.master_key_path, 0o600)
        except OSError:
            pass

        return key

    def _hkdf_derive(self, ikm: bytes) -> bytes:
        hkdf = HKDF(
            algorithm=hashes.SHA512(),
            length=32,
            salt=None,
            info=b"quantum-vault-v2-2026",
        )
        return hkdf.derive(ikm)

    def _encrypt_bytes(self, data: bytes) -> str:
        """Core encryption: returns nonce(12B hex) + ciphertext(hex)"""
        aesgcm = AESGCM(self._master_key)
        nonce = os.urandom(12)
        ct = aesgcm.encrypt(nonce, data, None)
        return nonce.hex() + ct.hex()

    def _decrypt_bytes(self, encrypted_hex: str) -> Optional[bytes]:
        try:
            aesgcm = AESGCM(self._master_key)
            nonce = bytes.fromhex(encrypted_hex[:24])
            ct = bytes.fromhex(encrypted_hex[24:])
            return aesgcm.decrypt(nonce, ct, None)
        except (ValueError, InvalidTag):
            return None

    def encrypt_text(self, text: str) -> str:
        """Encrypt string → hex string"""
        return self._encrypt_bytes(text.encode("utf-8"))

    def decrypt_text(self, encrypted_hex: str) -> Optional[str]:
        decrypted = self._decrypt_bytes(encrypted_hex)
        return decrypted.decode("utf-8") if decrypted else None

    def encrypt_file(self, input_path: str, output_path: Optional[str] = None) -> str:
        """Encrypt file → returns hex (for DB) or saves .enc file"""
        if not os.path.isfile(input_path):
            raise FileNotFoundError(f"File not found: {input_path}")

        with open(input_path, "rb") as f:
            data = f.read()

        encrypted_hex = self._encrypt_bytes(data)

        if output_path:
            with open(output_path, "w") as f:
                f.write(encrypted_hex)
            print(f"Encrypted file saved: {output_path}")
            return encrypted_hex

        return encrypted_hex

    def decrypt_file(self, encrypted_hex: str, output_path: str) -> None:
        decrypted = self._decrypt_bytes(encrypted_hex)
        if decrypted is None:
            raise ValueError("Decryption failed - wrong key or corrupted data")
        with open(output_path, "wb") as f:
            f.write(decrypted)
        print(f"Decrypted file saved: {output_path}")

    # ─── Text Conversation Storage ──────────────────────────────────────────────

    def _init_database(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            c.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    context_tag TEXT,
                    prompt_enc TEXT NOT NULL,
                    response_enc TEXT NOT NULL
                )
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS security_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    event_type TEXT NOT NULL,
                    description TEXT,
                    risk_level TEXT DEFAULT 'medium'
                )
            """)
            conn.commit()

    def store_conversation(self, prompt: str, response: str, context_tag: str = "general"):
        prompt_enc = self.encrypt_text(prompt)
        response_enc = self.encrypt_text(response)
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            c.execute(
                "INSERT INTO conversations (timestamp, context_tag, prompt_enc, response_enc) VALUES (?, ?, ?, ?)",
                (time.time(), context_tag, prompt_enc, response_enc),
            )
            conn.commit()

    def get_recent_conversations(self, limit: int = 10, context_tag: Optional[str] = None) -> List[Dict]:
        query = "SELECT timestamp, context_tag, prompt_enc, response_enc FROM conversations"
        params = []
        if context_tag:
            query += " WHERE context_tag = ?"
            params.append(context_tag)
        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            c.execute(query, params)
            rows = c.fetchall()

        result = []
        for ts, tag, p_enc, r_enc in rows:
            prompt = self.decrypt_text(p_enc)
            response = self.decrypt_text(r_enc)
            if prompt and response:
                result.append({"timestamp": ts, "context_tag": tag, "prompt": prompt, "response": response})
        return result

    def get_status(self) -> Dict:
        with sqlite3.connect(self.db_path) as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM conversations")
            conv_count = c.fetchone()[0]
            c.execute("SELECT COUNT(*) FROM security_events WHERE risk_level = 'high'")
            high_risk = c.fetchone()[0]

        return {
            "current_crypto": "AES-256-GCM + HKDF-SHA512 (~128-bit quantum security)",
            "pqc_available": QUANTUM_PQC_AVAILABLE,
            "conversations_stored": conv_count,
            "high_risk_events": high_risk,
            "db_path": os.path.abspath(self.db_path),
            "key_path": os.path.abspath(self.master_key_path),
        }


# ─── CLI Interface ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Quantum Vault v2 - AES-256 encrypted storage")
    subparsers = parser.add_subparsers(dest="command")

    # Status
    subparsers.add_parser("status", help="Show vault status")

    # Store text
    text_parser = subparsers.add_parser("store-text", help="Store encrypted text")
    text_parser.add_argument("--prompt", required=True)
    text_parser.add_argument("--response", required=True)
    text_parser.add_argument("--tag", default="general")

    # Encrypt file
    enc_file = subparsers.add_parser("encrypt-file", help="Encrypt a file")
    enc_file.add_argument("input", help="Path to file to encrypt")
    enc_file.add_argument("--output", help="Optional: save encrypted hex to this file")

    # Decrypt file (from hex)
    dec_file = subparsers.add_parser("decrypt-file", help="Decrypt hex to file")
    dec_file.add_argument("hex", help="Encrypted hex string")
    dec_file.add_argument("output", help="Path to save decrypted file")

    args = parser.parse_args()

    vault = QuantumVault()

    if args.command == "status":
        print(json.dumps(vault.get_status(), indent=2))

    elif args.command == "store-text":
        vault.store_conversation(args.prompt, args.response, args.tag)
        print("Text stored successfully")

    elif args.command == "encrypt-file":
        encrypted = vault.encrypt_file(args.input, args.output)
        if not args.output:
            print("Encrypted hex (copy this):")
            print(encrypted)

    elif args.command == "decrypt-file":
        vault.decrypt_file(args.hex, args.output)

    else:
        parser.print_help()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main()  # CLI mode
    else:
        # Interactive demo if run without args
        print("Quantum Vault v2 Demo (run with --help for CLI)")
        vault = QuantumVault()
        print(json.dumps(vault.get_status(), indent=2))
