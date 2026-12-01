import { Link } from 'react-router-dom';

export function FishMark({ small = false }: { small?: boolean }) {
  return (
    <svg viewBox="0 0 64 48" className={small ? 'fish-mark fish-mark-small' : 'fish-mark'} aria-hidden="true">
      <path d="M9 24c8-12 22-16 36-8l11-9-2 17 2 17-11-9C31 40 17 36 9 24Z" fill="currentColor" />
      <circle cx="20" cy="21" r="2.2" fill="#fff" />
      <path d="M32 10c4 6 4 20 0 28" fill="none" stroke="#fff" strokeOpacity=".55" strokeWidth="1.5" />
      <path d="M7 24H1" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export default function Brand({ light = false }: { light?: boolean }) {
  return (
    <Link to="/" className={`brand ${light ? 'brand-light' : ''}`} aria-label="Sundu home">
      <span className="brand-icon"><FishMark small /></span>
      <span>Sundu<span className="brand-period">.</span></span>
    </Link>
  );
}
