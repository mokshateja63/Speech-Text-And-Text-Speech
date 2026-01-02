import tempfile
import requests
from gtts import gTTS
import os

# Generate a short TTS MP3
tts = gTTS(text='Hello world. This is a test of speech to text conversion.', lang='en')
with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tf:
    tpath = tf.name
    tts.write_to_fp(tf)

# Post to the running server
url = 'http://127.0.0.1:5000/speech-to-text'
with open(tpath, 'rb') as f:
    files = {'audio': ('test.mp3', f, 'audio/mpeg')}
    try:
        resp = requests.post(url, files=files, timeout=30)
        print('Status:', resp.status_code)
        print('Response:', resp.text)
    except Exception as e:
        print('Request failed:', e)

# cleanup
try:
    os.remove(tpath)
except Exception:
    pass
