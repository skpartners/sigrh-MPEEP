/**
 * Sons de connexion et de déconnexion, joués par le navigateur : aucun fichier à charger.
 * Quelques notes douces, montantes à l'arrivée, descendantes au départ.
 */
let contexte: AudioContext | null = null;

/** À appeler dans le clic ou l'envoi du formulaire : les navigateurs refusent le son sans geste. */
export function amorcerSon() {
  try {
    contexte ??= new AudioContext();
    void contexte.resume().catch(() => undefined);
  } catch {
    contexte = null; // Son indisponible : l'animation se joue seule.
  }
}

const NOTES = {
  in: [523.25, 659.25, 783.99, 1046.5],
  out: [783.99, 659.25, 523.25],
} as const;

export function jouerSonSession(sens: keyof typeof NOTES) {
  if (!contexte || contexte.state !== "running") return;
  const audio = contexte;
  const sortie = audio.createGain();
  sortie.gain.value = 0.09;
  sortie.connect(audio.destination);

  const debut = audio.currentTime + 0.02;
  NOTES[sens].forEach((frequence, index) => {
    const instant = debut + index * (sens === "in" ? 0.095 : 0.13);
    const duree = index === NOTES[sens].length - 1 ? 1.1 : 0.55;
    // La note et son octave, plus discrète : un timbre de cloche.
    for (const [rapport, niveau] of [
      [1, 1],
      [2, 0.22],
    ]) {
      const ton = audio.createOscillator();
      const enveloppe = audio.createGain();
      ton.type = "sine";
      ton.frequency.value = frequence * rapport;
      enveloppe.gain.setValueAtTime(0.0001, instant);
      enveloppe.gain.exponentialRampToValueAtTime(niveau, instant + 0.015);
      enveloppe.gain.exponentialRampToValueAtTime(0.0001, instant + duree);
      ton.connect(enveloppe).connect(sortie);
      ton.start(instant);
      ton.stop(instant + duree + 0.05);
    }
  });
  window.setTimeout(() => sortie.disconnect(), 2500);
}
