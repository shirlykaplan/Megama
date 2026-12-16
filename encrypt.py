import base64

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

from constants import AES_KEY_HEX, CHUNK_SIZE, MAX_MESSAGE_SIZE

NONCE_SIZE = 12
TAG_SIZE = 16


class Encryption:
    """AES-GCM encryption for messages sent between client and server.

    Every message gets a fresh random nonce, which is sent together with the ciphertext.
    """

    def __init__(self):
        self.AES_KEY = bytes.fromhex(AES_KEY_HEX)

    def encrypt_data(self, data: bytes) -> str:
        nonce = get_random_bytes(NONCE_SIZE)
        cipher = AES.new(self.AES_KEY, AES.MODE_GCM, nonce=nonce)
        ciphertext, tag = cipher.encrypt_and_digest(data)
        return base64.b64encode(nonce + ciphertext + tag).decode()

    def decrypt_data(self, data: str) -> bytes:
        raw = base64.b64decode(data)
        nonce = raw[:NONCE_SIZE]
        ciphertext, tag = raw[NONCE_SIZE:-TAG_SIZE], raw[-TAG_SIZE:]
        cipher = AES.new(self.AES_KEY, AES.MODE_GCM, nonce=nonce)
        return cipher.decrypt_and_verify(ciphertext, tag)

    def send_encrypted_message(self, sock, message):
        if isinstance(message, str):
            message = message.encode()
        encrypted_bytes = self.encrypt_data(message).encode()
        sock.sendall(len(encrypted_bytes).to_bytes(4, byteorder="big"))
        sock.sendall(encrypted_bytes)

    def _recv_exact(self, sock, size):
        data = b""
        while len(data) < size:
            chunk = sock.recv(min(CHUNK_SIZE, size - len(data)))
            if not chunk:
                return None
            data += chunk
        return data

    def receive_encrypted_message(self, sock) -> str:
        """Returns the decrypted message, or an empty string if the connection was closed."""
        raw_length = self._recv_exact(sock, 4)
        if raw_length is None:
            return ""
        message_length = int.from_bytes(raw_length, byteorder="big")
        if message_length > MAX_MESSAGE_SIZE:
            raise ValueError("message too large")
        data = self._recv_exact(sock, message_length)
        if data is None:
            return ""
        return self.decrypt_data(data.decode()).decode()
