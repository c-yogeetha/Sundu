import { lazy, Suspense, useEffect, useRef, useState } from 'react';

const BlobCursor = lazy(() => import('./reactbits/BlobCursor'));

function supportsWebGL() {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'));
  } catch {
    return false;
  }
}

function LiquidCursorFallback() {
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;

    let frame = 0;
    let x = window.innerWidth / 2;
    let y = window.innerHeight / 2;

    const update = (event: PointerEvent) => {
      if (event.pointerType === 'touch') return;
      x = event.clientX;
      y = event.clientY;
      if (frame) return;
      frame = requestAnimationFrame(() => {
        root.style.setProperty('--cursor-x', x + 'px');
        root.style.setProperty('--cursor-y', y + 'px');
        root.classList.add('is-active');
        frame = 0;
      });
    };

    const leave = () => root.classList.remove('is-active');
    const pointerOut = (event: PointerEvent) => {
      if (!event.relatedTarget) leave();
    };

    window.addEventListener('pointermove', update, { passive: true });
    window.addEventListener('blur', leave);
    document.addEventListener('pointerout', pointerOut);

    return () => {
      window.removeEventListener('pointermove', update);
      window.removeEventListener('blur', leave);
      document.removeEventListener('pointerout', pointerOut);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div ref={rootRef} className="sundu-liquid-cursor-fallback" aria-hidden="true">
      <span className="cursor-trail cursor-trail-one" />
      <span className="cursor-trail cursor-trail-two" />
      <span className="cursor-core" />
    </div>
  );
}

export default function BlobCursorOverlay() {
  const [enabled, setEnabled] = useState(false);
  const [webgl, setWebgl] = useState(false);
  const [pointerStarted, setPointerStarted] = useState(false);

  useEffect(() => {
    const coarsePointer = window.matchMedia('(pointer: coarse)');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => {
      const desktopPointer = !coarsePointer.matches;
      setEnabled(desktopPointer && !reducedMotion.matches);
    };

    setWebgl(supportsWebGL());
    update();
    let startTimer = 0;
    const startOnPointer = (event: PointerEvent) => {
      if (event.pointerType === 'touch') return;
      window.removeEventListener('pointermove', startOnPointer);
      startTimer = window.setTimeout(() => setPointerStarted(true), 180);
    };
    window.addEventListener('pointermove', startOnPointer, { passive: true });
    coarsePointer.addEventListener('change', update);
    reducedMotion.addEventListener('change', update);

    return () => {
      coarsePointer.removeEventListener('change', update);
      reducedMotion.removeEventListener('change', update);
      window.removeEventListener('pointermove', startOnPointer);
      window.clearTimeout(startTimer);
    };
  }, []);

  if (!enabled) return null;
  if (!webgl || !pointerStarted) return <LiquidCursorFallback />;

  return (
    <Suspense fallback={<LiquidCursorFallback />}>
      <BlobCursor
        material="jelly"
        color="#B9E9FF"
        size={82}
        morph={0.24}
        morphSpeed={0.38}
        depth={0.46}
        trail={14}
        lag={0.28}
        goo={0.9}
        stretch={0.52}
        wobble={0.68}
        drip={0.12}
        splash
        splashCount={4}
        splashSpeed={0.38}
        splashSize={0.44}
        splashGravity={0.24}
        regrow={0.5}
        shine={0.82}
        shadow={false}
        blend="screen"
        hideCursor
        className="sundu-blob-cursor"
        style={{ position: 'fixed', inset: 0, width: '100vw', height: '100vh', zIndex: 1100 }}
      />
    </Suspense>
  );
}
