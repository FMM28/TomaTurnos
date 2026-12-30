import configparser
import io
import os
import threading
import time
import wave

import pygame
import requests
import socketio
from piper import PiperVoice, SynthesisConfig

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.ini")

VOZ = "es_MX-claude-high"
PIPER_MODEL = os.path.join(BASE_DIR, "voices", f"{VOZ}.onnx")

VOZ_CONFIG = SynthesisConfig(
    speaker_id=1 if "sharvard" in VOZ else None,
    length_scale=1.1,     # más alto = más lenta
    noise_scale=0.667,    # variación de la entonación
    noise_w_scale=0.8,    # variación en la duración de los sonidos
)

# ----- Volumen -----
BASE_VOLUME = 0.7
DUCK_VOLUME = 0.1

config = configparser.ConfigParser()
if not config.read(CONFIG_PATH):
    raise FileNotFoundError("No se encontró el archivo config.ini")

HOST = config.get("SERVER", "HOST")
PORT = config.getint("SERVER", "PORT")
SERVER_URL = f"http://{HOST}:{PORT}"

sio = socketio.Client()

pygame.mixer.init()

# Canales independientes
AUDIO_CHANNEL = pygame.mixer.Channel(0)
TTS_CHANNEL = pygame.mixer.Channel(1)

sound_lock = threading.Lock()
tts_lock = threading.Lock()

print(f"Cargando voz {VOZ}...")
voice = PiperVoice.load(PIPER_MODEL)


def sintetizar(texto):
    """Genera el audio en memoria y lo devuelve listo para leer."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        voice.synthesize_wav(texto, wav, syn_config=VOZ_CONFIG)
    buffer.seek(0)
    return buffer


def speak(texto):
    with tts_lock:
        try:
            sound = pygame.mixer.Sound(sintetizar(texto))
            sound.set_volume(BASE_VOLUME)

            # Bajar el anuncio y hablar
            with sound_lock:
                AUDIO_CHANNEL.set_volume(DUCK_VOLUME)
                TTS_CHANNEL.play(sound)

            while TTS_CHANNEL.get_busy():
                time.sleep(0.05)

        except Exception as e:
            print(f"Error en TTS: {e}")

        finally:
            with sound_lock:
                AUDIO_CHANNEL.set_volume(BASE_VOLUME)


def play_audio(audio_bytes):
    try:
        sound = pygame.mixer.Sound(io.BytesIO(audio_bytes))

        with sound_lock:
            # Detener el anuncio anterior
            AUDIO_CHANNEL.stop()
            AUDIO_CHANNEL.play(sound)

            # Si se está anunciando un turno, empezar con volumen bajo
            volumen = DUCK_VOLUME if TTS_CHANNEL.get_busy() else BASE_VOLUME
            AUDIO_CHANNEL.set_volume(volumen)

    except Exception as e:
        print(f"Error reproduciendo audio: {e}")


@sio.event
def connect():
    print(f"Conectado al servidor {SERVER_URL}")


@sio.event
def disconnect():
    print("Desconectado del servidor")


@sio.on("tts")
def on_tts(data):
    texto = data.get("texto")

    if not texto:
        return

    threading.Thread(target=speak, args=(texto,), daemon=True).start()


@sio.on("anuncio_play")
def on_anuncio(data):
    audio = data.get("audio")
    play_at = data.get("play_at")

    if not audio:
        return

    try:
        response = requests.get(f"{SERVER_URL}{audio}", timeout=10)
        response.raise_for_status()

        if play_at:
            delay = play_at - time.time()
            if delay > 0:
                time.sleep(delay)

        threading.Thread(
            target=play_audio,
            args=(response.content,),
            daemon=True
        ).start()

    except Exception as e:
        print(f"Error descargando audio: {e}")


def connect_loop():
    while True:
        try:
            print(f"Conectando a {SERVER_URL}...")
            sio.connect(SERVER_URL, transports=["websocket"])
            break

        except Exception as e:
            print("Reintentando conexión...", e)
            time.sleep(2)


if __name__ == "__main__":
    sintetizar("Listo")
    connect_loop()
    sio.wait()