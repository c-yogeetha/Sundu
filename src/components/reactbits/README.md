# React Bits components used by Sundu

Sundu uses the free TypeScript + Tailwind variants of these React Bits components:

- **ScrollStack** — the desktop Features presentation. Each pinned item is styled as a fully opaque white card with the Sundu illustration panel and `#0F3774` typography.
- **Folder** — the interactive folder animation inside the Smart storage management feature card and on the app's Storage page.
- **Blob Cursor** — the desktop-only WebGL jelly cursor with a soft liquid trail, splash and hover morph.
- **Dither** — a low-contrast, interactive Bayer-dither wave texture behind the Features section.
- **Liquid Ether** — a restrained blue fluid simulation behind the About section; the white content card remains legible above it.
- **SpotlightCard** — the About/profile card uses a soft navy spotlight and edge glow that follows the pointer.
- **GlassIcons** — LinkedIn and GitHub links on the public About section.

Official catalogue: https://reactbits.dev/
Upstream repository: https://github.com/DavidHDev/react-bits
Upstream licence: [MIT + Commons Clause](./LICENSE.md)

The Folder source includes a local TypeScript type-narrowing fix for its object/ReactElement item renderer. Its runtime behavior and animation are unchanged.
