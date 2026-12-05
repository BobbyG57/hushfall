// Draws the wool textures off the main thread.
import { feltTile, fuzzVolume } from './fibres.js';
self.onmessage = () => {
  const felt = feltTile(), fuzz = fuzzVolume();
  self.postMessage({ felt, fuzz }, [felt.buffer, fuzz.buffer]);
};
