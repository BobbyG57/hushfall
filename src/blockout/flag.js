// ?blockout in the address plays the greybox of the crafted map (src/blockout) instead of the open
// valley. ?blockout=east starts in that map. It has no imports so save.js can read it safely.
const params = new URLSearchParams(location.search);
export const BLOCKOUT = params.has('blockout') ? (params.get('blockout') || 'hub') : null;
// the blockout keeps its own save file, so trying it never touches your real journey
export const BLOCKOUT_SLOT = BLOCKOUT && !params.get('slot') ? 'blockout' : null;
