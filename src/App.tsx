import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { FishMark } from './components/Brand';
import BlobCursorOverlay from './components/BlobCursorOverlay';
import Waves from './components/Waves';
import PublicSite from './pages/PublicSite';
import AppPortal, { AuthPage } from './pages/AppPortal';

function routePhase(pathname: string) {
  if (pathname === '/') return 'public';
  if (pathname === '/app/login' || pathname === '/app/signup') return 'auth';
  return 'workspace';
}

function RouteWaveLoader() {
  const location = useLocation();
  const reduceMotion = useReducedMotion();
  const previousPath = useRef<string | null>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const previous = previousPath.current;
    previousPath.current = location.pathname;

    if (!previous || previous === location.pathname || routePhase(previous) === routePhase(location.pathname) || reduceMotion) {
      setVisible(false);
      return;
    }

    setVisible(true);
    const timer = window.setTimeout(() => setVisible(false), 680);
    return () => window.clearTimeout(timer);
  }, [location.pathname, reduceMotion]);

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          className="route-wave-overlay"
          initial={{ opacity: 1 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.24 }}
          aria-hidden="true"
        >
          <div className="route-wave-center">
            <span className="route-wave-mark"><FishMark small /></span>
            <strong>Sundu<span>.</span></strong>
            <small>Every little movement matters</small>
          </div>
          <Waves compact />
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export default function App() {
  return (
    <>
      <BlobCursorOverlay />
      <Routes>
        <Route path="/" element={<PublicSite />} />
        <Route path="/app/login" element={<AuthPage mode="login" />} />
        <Route path="/app/signup" element={<AuthPage mode="signup" />} />
        <Route path="/app/*" element={<AppPortal />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <RouteWaveLoader />
    </>
  );
}
