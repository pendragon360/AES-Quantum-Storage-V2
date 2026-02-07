# AES-Quantum-Storage v2

**AES-256-GCM encrypted local vault** for text notes/conversations **and files**.  
~128-bit quantum-resistant symmetric encryption (Grover-proof).  
Single-device, offline use only. No cloud sync.

### Features
- Encrypt/decrypt **text strings** (prompts, notes, secrets)
- Encrypt/decrypt **whole files** (.txt, .pdf, .jpg, etc.) → outputs .enc hex files or hex strings
- Store encrypted conversations in SQLite DB
- Secure master key on disk (0600 permissions)
- Basic CLI commands (no code needed for simple use)
- Status check + future placeholders for real post-quantum KEM (ML-KEM/Kyber)

### Current Crypto (2026)
- Symmetric: **AES-256-GCM** (~128-bit quantum security)
- Key derivation: **HKDF-SHA512**
- **Not full post-quantum yet** — no quantum-resistant key exchange
- Designed for easy upgrade (see `_pqc_encrypt` placeholders)

### Installation
```bash
pip install cryptography


### Usage CLI
# Show status
python quantum_vault.py status

# Store encrypted text
python quantum_vault.py store-text --prompt "My secret" --response "Stay lowkey" --tag notes

# Encrypt a file (creates encrypted hex file)
python quantum_vault.py encrypt-file secret.txt --output secret.enc

# Or just print encrypted hex (no file output)
python quantum_vault.py encrypt-file photo.jpg

# Decrypt hex back to file
python quantum_vault.py decrypt-file "the_long_hex_string_here" decrypted_photo.jpg

### Usage python

from quantum_vault import QuantumVault

vault = QuantumVault()

# Text
vault.store_conversation("Question", "Answer", "chat")

# File
vault.encrypt_file("myfile.pdf", "myfile.enc")

# Later decrypt
vault.decrypt_file(open("myfile.enc").read(), "original.pdf")


### Security Notes

Strong symmetric protection today (AES-256).
No post-quantum key distribution yet — don't share the key file over insecure channels.
If you lose .quantum_master.key → all data is permanently lost.
Local only — perfect for personal OPSEC.
print(vault.get_status())

