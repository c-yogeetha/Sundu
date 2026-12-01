export default function Waves({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`waves ${compact ? 'waves-compact' : ''}`} aria-hidden="true">
      <svg viewBox="0 0 1440 220" preserveAspectRatio="none">
        <path className="wave wave-one" d="M0 95 C180 10 300 180 500 100 S820 20 1010 100 1280 160 1440 65 V220 H0Z" />
        <path className="wave wave-two" d="M0 125 C190 45 320 190 520 125 S840 35 1040 125 1270 185 1440 105 V220 H0Z" />
        <path className="wave wave-three" d="M0 155 C170 95 350 210 550 150 S880 90 1080 150 1300 195 1440 140 V220 H0Z" />
      </svg>
    </div>
  );
}
