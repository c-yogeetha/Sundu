export default function GoldfishArt({ sad = false, className = '' }: { sad?: boolean; className?: string }) {
  return (
    <svg className={`goldfish-art ${className}`} viewBox="0 0 520 360" role="img" aria-label={sad ? 'Illustration of a goldfish looking thoughtful' : 'Illustration of a goldfish swimming'}>
      <defs>
        <linearGradient id="fishBody" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ffcf83"/><stop offset=".55" stopColor="#ff9b4b"/><stop offset="1" stopColor="#ed6b35"/></linearGradient>
        <linearGradient id="fishFin" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ffbd79"/><stop offset="1" stopColor="#f07843"/></linearGradient>
        <filter id="fishShadow" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="16" stdDeviation="13" floodColor="#0b2a4a" floodOpacity=".13"/></filter>
      </defs>
      <ellipse cx="252" cy="282" rx="172" ry="19" fill="#1f6feb" opacity=".09" />
      <g filter="url(#fishShadow)" transform={sad ? 'rotate(-5 260 180)' : ''}>
        <path d="M124 178C79 122 35 116 18 94c-9 62 4 117 51 144 26 15 49 7 70-17Z" fill="url(#fishFin)" stroke="#e8874f" strokeWidth="3"/>
        <path d="M107 168c-28-39-53-49-73-56 7 46 24 75 58 91" fill="none" stroke="#ffe0b9" strokeWidth="4" strokeLinecap="round" opacity=".7"/>
        <path d="M159 130c22-42 81-65 150-49 61 14 102 55 104 99 2 51-56 91-129 91-72 0-133-31-145-78-7-25 1-47 20-63Z" fill="url(#fishBody)" stroke="#ef874d" strokeWidth="3"/>
        <path d="M214 111c-2-34 18-58 51-69 20 27 23 50 11 72" fill="url(#fishFin)" stroke="#ed8a51" strokeWidth="3"/>
        <path d="M236 263c19 28 57 38 92 24-12-31-34-47-66-47" fill="url(#fishFin)" stroke="#ed8a51" strokeWidth="3"/>
        <path d="M265 117c-12 41-9 91 11 130" fill="none" stroke="#ffe1bd" strokeWidth="5" strokeLinecap="round" opacity=".55"/>
        <path d="M307 119c22 19 32 48 30 78" fill="none" stroke="#ffdaaa" strokeWidth="4" strokeLinecap="round" opacity=".6"/>
        <path d="M392 181c20-4 31-1 42 8-12 10-24 12-43 7" fill="#f07943" stroke="#e8874f" strokeWidth="2"/>
        <circle cx="358" cy="157" r="10" fill="#0b2a4a"/><circle cx="361" cy="154" r="3" fill="#fff"/>
        {sad ? <path d="M345 190c10 9 20 10 30 3" fill="none" stroke="#a64c31" strokeWidth="3" strokeLinecap="round"/> : <path d="M344 187c8 6 17 6 25 0" fill="none" stroke="#a64c31" strokeWidth="2.4" strokeLinecap="round"/>}
        <g fill="none" stroke="#f7b06e" strokeWidth="2" opacity=".7"><path d="M170 167c17-9 27-8 39 0"/><path d="M175 188c15-7 28-5 39 3"/><path d="M182 209c13-5 24-4 34 3"/></g>
      </g>
      <g fill="none" stroke="#8ec9ff" strokeWidth="3" opacity=".8"><circle cx="444" cy="86" r="11"/><circle cx="468" cy="51" r="6"/><circle cx="82" cy="64" r="8"/><circle cx="105" cy="37" r="4"/></g>
      <path d="M425 110c18-9 27-8 38 0" stroke="#8ec9ff" strokeWidth="2" fill="none" strokeLinecap="round" opacity=".6"/>
    </svg>
  );
}
