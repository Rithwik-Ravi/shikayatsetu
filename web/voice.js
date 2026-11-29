/* Web Speech API wrapper for Speech-to-Text (SpeechRecognition) and Text-to-Speech (speechSynthesis) */

(function () {
  const SpeechRecognitionAPI = window.SpeechRecognition || window.webkitSpeechRecognition || null;

  class VoiceController {
    constructor(options) {
      this.onResult = options.onResult || function () {};
      this.onStateChange = options.onStateChange || function () {};
      this.onError = options.onError || function () {};
      this.isRecording = false;
      this.recognition = null;

      if (SpeechRecognitionAPI) {
        this.recognition = new SpeechRecognitionAPI();
        this.recognition.continuous = false;
        this.recognition.interimResults = false;

        this.recognition.onstart = () => {
          this.isRecording = true;
          this.onStateChange(true);
        };

        this.recognition.onend = () => {
          this.isRecording = false;
          this.onStateChange(false);
        };

        this.recognition.onerror = (event) => {
          this.isRecording = false;
          this.onStateChange(false);
          this.onError(event.error || "speech-error");
        };

        this.recognition.onresult = (event) => {
          if (event.results && event.results.length > 0) {
            const transcript = event.results[0][0].transcript;
            if (transcript && transcript.trim()) {
              this.onResult(transcript.trim());
            }
          }
        };
      }
    }

    isSupported() {
      return Boolean(this.recognition);
    }

    toggle(lang) {
      if (!this.recognition) {
        this.onError("unsupported");
        return;
      }
      if (this.isRecording) {
        this.stop();
      } else {
        this.start(lang);
      }
    }

    start(lang) {
      if (!this.recognition) return;
      try {
        if (window.speechSynthesis) {
          window.speechSynthesis.cancel();
        }
        this.recognition.lang = lang || "hi-IN";
        this.recognition.start();
      } catch (err) {
        this.onError(err.message || "start-failed");
      }
    }

    stop() {
      if (!this.recognition) return;
      try {
        this.recognition.stop();
      } catch (_) {
        this.isRecording = false;
        this.onStateChange(false);
      }
    }

    speak(text, lang, enabled) {
      if (!enabled || !text || !("speechSynthesis" in window)) {
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = lang || "en-IN";
        utterance.rate = 1.0;
        window.speechSynthesis.speak(utterance);
      } catch (_) {
        // Ignore TTS errors in headless or muted browsers
      }
    }
  }

  window.VoiceController = VoiceController;
})();
