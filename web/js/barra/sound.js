// Aviso sonoro generado en el dispositivo (sin archivos). Safari exige un toque previo.
let context = null;

export function soundEnabled() {
  return context?.state === "running";
}

export async function enableSound() {
  context ||= new (window.AudioContext || window.webkitAudioContext)();
  await context.resume();
  chime();
}

export function chime() {
  if (!context) return;
  context.resume();
  [880, 1175].forEach((frequency, index) => {
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    const start = context.currentTime + index * 0.18;
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0.4, start);
    gain.gain.exponentialRampToValueAtTime(0.001, start + 0.35);
    oscillator.connect(gain).connect(context.destination);
    oscillator.start(start);
    oscillator.stop(start + 0.4);
  });
}
