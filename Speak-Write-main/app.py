from flask import Flask, render_template, request, jsonify, send_file, url_for
import speech_recognition as sr
from gtts import gTTS
import os
from datetime import datetime
import tempfile
import uuid
import mimetypes
import io
from pydub import AudioSegment
# If ffmpeg is not on PATH, point pydub to an ffmpeg executable found on this machine.
# Adjust the path if you prefer a different ffmpeg installation.
AudioSegment.converter = r"C:\Users\bumbl\AppData\Local\Programs\Softdeluxe\Free Download Manager\ffmpeg.exe"
AudioSegment.converter = r"C:\ffmpeg\bin\ffmpeg.exe"

app = Flask(__name__)

# Create a temporary directory for audio files
TEMP_DIR = tempfile.gettempdir()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/speech-to-text', methods=['POST'])
def speech_to_text():
    """Convert speech from uploaded audio file to text"""
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400
        
        audio_file = request.files['audio']
        # Save uploaded file with a unique name
        original_ext = os.path.splitext(audio_file.filename)[1]
        if not original_ext:
            # try to guess from content-type
            guessed = mimetypes.guess_extension(audio_file.mimetype or '') or '.webm'
            original_ext = guessed

        unique_name = f"upload_{uuid.uuid4().hex}{original_ext}"
        saved_path = os.path.join(TEMP_DIR, unique_name)
        audio_file.save(saved_path)

        # Convert to WAV if necessary for SpeechRecognition
        wav_path = os.path.join(TEMP_DIR, f"conv_{uuid.uuid4().hex}.wav")
        try:
            # Try pydub conversion first (requires ffmpeg)
            AudioSegment.from_file(saved_path).export(wav_path, format='wav')
        except Exception as e:
            # pydub conversion failed; try invoking ffmpeg directly as a fallback
            try:
                import subprocess
                ffmpeg_candidates = [
                    r"C:\ffmpeg\bin\ffmpeg.exe",
                    r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
                    r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
                    r"C:\Users\bumbl\AppData\Local\Programs\Softdeluxe\Free Download Manager\ffmpeg.exe",
                    "ffmpeg"
                ]
                converted = False
                for ff in ffmpeg_candidates:
                    try:
                        res = subprocess.run([ff, '-y', '-i', saved_path, wav_path], capture_output=True, text=True, check=False)
                        if res.returncode == 0 and os.path.exists(wav_path):
                            converted = True
                            break
                    except FileNotFoundError:
                        continue

                if not converted:
                    try:
                        os.remove(saved_path)
                    except Exception:
                        pass
                    return jsonify({'success': False, 'error': f'Audio conversion failed: {str(e)}. Ensure ffmpeg is installed.'}), 500
            except Exception:
                try:
                    os.remove(saved_path)
                except Exception:
                    pass
                return jsonify({'success': False, 'error': f'Audio conversion failed: {str(e)}. Ensure ffmpeg is installed.'}), 500

        # Initialize recognizer and perform recognition on WAV
        recognizer = sr.Recognizer()
        with sr.AudioFile(wav_path) as source:
            audio_data = recognizer.record(source)

        # Get language from form (default to English US). Accept language codes like 'hi-IN', 'te-IN'.
        lang = request.form.get('lang') or request.values.get('lang') or 'en-US'
        # Validate common short names
        if lang.lower() in ('hindi', 'hi'):
            lang = 'hi-IN'
        if lang.lower() in ('telugu', 'te'):
            lang = 'te-IN'

        try:
            text = recognizer.recognize_google(audio_data, language=lang)
        except sr.UnknownValueError:
            text = ''

        # Build a URL so the frontend can play the original uploaded audio normally
        audio_url = url_for('serve_audio', filename=os.path.basename(saved_path))

        # Clean up converted wav file (keep original so it can be played back)
        try:
            os.remove(wav_path)
        except Exception:
            pass

        return jsonify({
            'success': True,
            'text': text,
            'audio_url': audio_url
        })
        
    except sr.UnknownValueError:
        return jsonify({
            'success': False,
            'error': 'Could not understand audio'
        }), 400
    except sr.RequestError as e:
        return jsonify({
            'success': False,
            'error': f'Recognition service error: {str(e)}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/text-to-speech', methods=['POST'])
def text_to_speech():
    """Convert text to speech and return audio file"""
    try:
        data = request.get_json()
        text = data.get('text', '')
        
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        # Generate speech into memory so it can be streamed inline
        tts = gTTS(text=text, lang='en', slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)

        return send_file(
            buf,
            mimetype='audio/mpeg',
            as_attachment=False,
            download_name='speech.mp3'
        )
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
@app.route('/audio/<filename>')
def serve_audio(filename):
    """Serve uploaded original audio back to the client for normal playback."""
    safe_path = os.path.join(TEMP_DIR, filename)
    if not os.path.exists(safe_path):
        return jsonify({'error': 'File not found'}), 404

    # Try to guess mimetype
    mimetype = mimetypes.guess_type(safe_path)[0] or 'application/octet-stream'
    return send_file(safe_path, mimetype=mimetype, as_attachment=False)


if __name__ == '__main__':
    app.run(debug=True, port=5000)