const leafName = /foliage|leaves|needles|fronds|canopy|crown|leaf|cherry blossom/i;

export function isFoliageMaterialName(name: string): boolean {
  return leafName.test(name);
}
