// @ts-check
/**
 * Short scanner feedback tones. They are intentionally tiny and non-blocking:
 * a cashier should hear "item added" without looking at the screen, and a
 * failed scan must sound clearly different.
 */
let audioContext = null;

function getAudioContext() {
  if (typeof window === "undefined") return null;
  const AudioCtor = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtor) return null;
  if (!audioContext) audioContext = new AudioCtor();
  return audioContext;
}

function tone(context, { frequency, start, duration, gain = 0.08, type = "sine" }) {
  const oscillator = context.createOscillator();
  const amplifier = context.createGain();
  oscillator.type = type;
  oscillator.frequency.setValueAtTime(frequency, start);
  amplifier.gain.setValueAtTime(0.0001, start);
  amplifier.gain.exponentialRampToValueAtTime(gain, start + 0.008);
  amplifier.gain.exponentialRampToValueAtTime(0.0001, start + duration);
  oscillator.connect(amplifier);
  amplifier.connect(context.destination);
  oscillator.start(start);
  oscillator.stop(start + duration + 0.02);
}

export function playScanFeedback(kind = "ok") {
  try {
    const context = getAudioContext();
    if (!context) return;
    if (context.state === "suspended") context.resume().catch(() => {});
    const now = context.currentTime;
    if (kind === "error") {
      tone(context, { frequency: 220, start: now, duration: 0.14, gain: 0.1, type: "square" });
      tone(context, { frequency: 180, start: now + 0.17, duration: 0.16, gain: 0.1, type: "square" });
      return;
    }
    if (kind === "duplicate") {
      tone(context, { frequency: 660, start: now, duration: 0.07, gain: 0.07 });
      tone(context, { frequency: 520, start: now + 0.09, duration: 0.09, gain: 0.07 });
      return;
    }
    // Single crisp "ok" beep, high enough to cut through a busy supermarket.
    tone(context, { frequency: 980, start: now, duration: 0.065, gain: 0.07 });
  } catch {
    // Audio is optional; scanning must never fail because sound is unavailable.
  }
}
