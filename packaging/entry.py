"""What the bundled engine runs (PyInstaller): the same as the lipa-speech command."""
import multiprocessing

from lipa_speech.server import main

if __name__ == "__main__":
    multiprocessing.freeze_support()  # Helper processes (the libraries start some) must not start a second engine
    main()
