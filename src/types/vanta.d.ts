// Vanta ships no TypeScript types; this covers the subset SignSense uses.
// three r134 (the version Vanta's docs use) has no bundled types; it is only handed to Vanta.
declare module "three";
declare module "vanta/dist/vanta.net.min" {
  type VantaEffect = { destroy: () => void; resize: () => void; setOptions: (o: Record<string, unknown>) => void };
  const NET: (options: Record<string, unknown>) => VantaEffect;
  export default NET;
}
