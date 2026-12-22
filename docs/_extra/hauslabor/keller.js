// Should the cellar be aired right now? The one piece of building physics this page repeats in
// JavaScript, so that the answer is there at once, on a phone in the cellar, without loading Python.
// It mirrors homesweethome.cellar.airing_now; test/test_cellar.py compares the two.
window.airingNow = (thetaI, phiI, thetaE, phiE, wall = thetaI - 2) => {
  const sat = t => 610.5 * Math.exp(t >= 0 ? 17.269 * t / (237.3 + t) : 21.875 * t / (265.5 + t));
  const dew = p => { const l = Math.log(p / 610.5); return l >= 0 ? 237.3 * l / (17.269 - l) : 265.5 * l / (21.875 - l); };
  const pI = phiI * sat(thetaI), pE = phiE * sat(thetaE), dewI = dew(pI), dewE = dew(pE), d = dewI - dewE, phiWall = pI / sat(wall);
  return {answer: d >= 1 ? "yes" : d <= -1 ? "no" : "even", dew_i: dewI, dew_e: dewE, phi_mixed: pE / sat(thetaI),
    water: 1000 * (pI - pE) / (461.5 * (thetaI + 273.15)), theta_wall: wall, phi_wall: phiWall, mould: phiWall >= 0.8, condenses: dewE > wall};
};
