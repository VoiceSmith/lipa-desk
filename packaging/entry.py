"""What the bundled engine runs (PyInstaller): the same as the lipa-speech command."""
import multiprocessing
import os

import certifi

# Secure sites (YouTube, weather, your lipa agent): the bundled OpenSSL looks for root certificates where the build
# machine's Python keeps them, which another computer doesn't have. Use the ones bundled with it, unless you set your own.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

from lipa_speech.server import main  # noqa: E402 (after the certificates are set)

if __name__ == "__main__":
    multiprocessing.freeze_support()  # Helper processes (the libraries start some) must not start a second engine
    main()
