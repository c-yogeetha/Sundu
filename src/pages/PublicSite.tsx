import { lazy, Suspense, useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
  ArrowDown, ArrowRight, Bell, ChartNoAxesCombined, Fish, Heart,
  Layers3, LockKeyhole, Menu, ScanSearch, ShieldCheck,
  X, Github, Linkedin
} from 'lucide-react';
import { Link } from 'react-router-dom';
import Brand from '../components/Brand';
import Waves from '../components/Waves';
import Folder from '../components/reactbits/Folder';
import GlassIcons from '../components/reactbits/GlassIcons';
import ScrollStack, { ScrollStackItem } from '../components/reactbits/ScrollStack';
import SpotlightCard from '../components/reactbits/SpotlightCard';
import GlassSurface from '../components/reactbits/GlassSurface';

const BlobCursor = lazy(() => import('../components/reactbits/BlobCursor'));

const navItems = [
  { label: 'Home', href: '#home' },
  { label: 'Our Solution', href: '#solution' },
  { label: 'Features', href: '#features' },
  { label: 'About', href: '#about' }
];

const features = [
  {
    number: '01',
    title: 'AI processing',
    text: 'Video preparation and fish detection form the starting point of each analysis.',
    detail: 'The pipeline prepares frames, checks video quality and identifies fish for downstream observation.',
    icon: ScanSearch,
    visual: 'scan'
  },
  {
    number: '02',
    title: 'Behaviour tracking',
    text: 'Follow individual fish and observe how their movement changes over time.',
    detail: 'Track identities and calculate movement features such as speed and direction changes.',
    icon: Fish,
    visual: 'track'
  },
  {
    number: '03',
    title: 'Stress detection',
    text: 'Bring possible stress signs into view through measurable behaviour.',
    detail: 'A configurable behaviour score highlights patterns that may deserve a closer look. It is not a veterinary diagnosis.',
    icon: ChartNoAxesCombined,
    visual: 'pulse'
  },
  {
    number: '04',
    title: 'Alert system',
    text: 'Bring notable events, possible causes and suggested actions together.',
    detail: 'An observation can be recorded with its context, a possible cause and a practical next step.',
    icon: Bell,
    visual: 'alert'
  },
  {
    number: '05',
    title: 'Stress history & prediction',
    text: 'Keep a record of earlier observations and look for patterns across uploads.',
    detail: 'Any prediction is based on saved history—not live forecasting—and needs enough reliable observations.',
    icon: Layers3,
    visual: 'history'
  },
  {
    number: '06',
    title: 'Smart storage management',
    text: 'Keep original clips and their analysis outputs organised in one place.',
    detail: 'Review saved videos and results, manage storage and remove clips when they are no longer needed.',
    icon: LockKeyhole,
    visual: 'storage'
  }
];

function ArrowUpRight() {
  return <ArrowRight size={15} className="arrow-diagonal" />;
}

function Header() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 12);
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);

  return (
    <header className={`site-header ${scrolled ? 'site-header-scrolled' : ''}`}>
      <GlassSurface
        className="nav-glass-surface"
        width="100%"
        height="auto"
        borderRadius={24}
        borderWidth={0.12}
        brightness={96}
        opacity={0.88}
        blur={18}
        displace={0}
        backgroundOpacity={0.18}
        saturation={1.16}
        distortionScale={0}
        redOffset={0}
            greenOffset={0}
            blueOffset={0}
          >
      <div className="nav-shell">
        <Brand />
        <nav className={`desktop-nav ${open ? 'nav-open' : ''}`} aria-label="Main navigation">
          {navItems.map(item => (
            <a key={item.href} href={item.href} onClick={() => setOpen(false)}>
              {item.label}
            </a>
          ))}
          <Link to="/app/login" className="nav-try">
            Try it out <ArrowUpRight />
          </Link>
        </nav>
        <div className="nav-actions">
          <Link to="/app/login" className="nav-signin">Sign in</Link>
          <button
            className="mobile-menu"
            aria-label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            onClick={() => setOpen(value => !value)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
      </div>
      </GlassSurface>
    </header>
  );
}

function Hero() {
  const reduce = useReducedMotion();
  const [cursorEnabled, setCursorEnabled] = useState(false);

  useEffect(() => {
    const finePointer = window.matchMedia('(pointer: fine)');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setCursorEnabled(finePointer.matches && !reducedMotion.matches);
    update();
    finePointer.addEventListener?.('change', update);
    reducedMotion.addEventListener?.('change', update);
    return () => {
      finePointer.removeEventListener?.('change', update);
      reducedMotion.removeEventListener?.('change', update);
    };
  }, []);

  return (
    <section className="hero hero-video" id="home">
      <div className="hero-video-background" aria-hidden="true">
        <video
          className="hero-background-video"
          autoPlay
          muted
          loop
          playsInline
          preload="metadata"
          poster="/media/whale-hero-poster.webp"
          disablePictureInPicture
          tabIndex={-1}
        >
          <source src="/media/Sundu_whale_hero.mp4" type="video/mp4" />
        </video>
        <div className="hero-video-overlay" />
        <div className="hero-video-vignette" />
      </div>

      {cursorEnabled && (
        <Suspense fallback={null}>
          <BlobCursor
            material="pearl"
            color="#50D6EC"
            size={88}
            morph={0.24}
            morphSpeed={0.28}
            depth={0.34}
            trail={7}
            lag={0.72}
            goo={0.58}
            stretch={0.24}
            wobble={0.25}
            splash={false}
            shadow={false}
            blend="screen"
            hideCursor={false}
            className="hero-blob-cursor"
          />
        </Suspense>
      )}

      <div className="hero-inner hero-inner-video">
        <motion.div
          className="hero-copy hero-copy-video"
          initial={reduce ? false : { opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.72 }}
        >
          <span className="eyebrow eyebrow-light">
            <span className="eyebrow-dot" /> GOLDFISH-FIRST · VIDEO-BASED OBSERVATION
          </span>
          <h1>Every little<br /><em>movement</em> matters.</h1>
          <p className="hero-lede hero-lede-light">
            Fish cannot tell us when something feels wrong. Sundu helps you notice the little changes in their behaviour, one video at a time.
          </p>
          <GlassSurface
            className="hero-actions-glass"
            width="fit-content"
            height="auto"
            borderRadius={18}
            borderWidth={0.12}
            brightness={96}
            opacity={0.9}
            blur={15}
            displace={0}
            backgroundOpacity={0.14}
            saturation={1.18}
            distortionScale={0}
            redOffset={0}
            greenOffset={0}
            blueOffset={0}
          >
          <div className="hero-buttons">
            <Link className="button button-primary" to="/app/login">
              Try it out <ArrowRight size={17} />
            </Link>
            <a className="button button-glass" href="#solution">
              Discover Sundu <ArrowDown size={16} />
            </a>
          </div>
          </GlassSurface>
          <div className="hero-note hero-note-light">
            <Heart size={15} /> Made with care for the ones who cannot ask for it.
          </div>
        </motion.div>

      </div>

      <div className="hero-bottom-line hero-bottom-line-light">
        <span>Observe</span><i /><span>Understand</span><i /><span>Care</span>
      </div>
      <Waves />
    </section>
  );
}

function Solution() {
  const reduce = useReducedMotion();
  const steps = [
    { n: '01', title: 'Upload', text: 'Choose a clip from your device and tell us a little about the tank.', helper: 'Your video stays at the centre of the process.', icon: '↑' },
    { n: '02', title: 'Processing', text: 'The video is prepared, fish are detected and their movement is followed.', helper: 'A little patience while we look closer.', icon: '◌' },
    { n: '03', title: 'Understand', text: 'Review the annotated video, observed behaviour and possible next steps.', helper: 'Clear observations, with limitations made visible.', icon: '↗' }
  ];

  return (
    <section className="section solution-section" id="solution">
      <div className="section-heading">
        <span className="eyebrow">Our solution</span>
        <h2>They look fine.<br /><em>But are they?</em></h2>
        <p>
          Fish often hide signs of discomfort. A familiar swimming pattern can change long before we notice it by simply looking into the tank.
        </p>
      </div>

      <div className="story-panel story-panel-photo">
        <div className="story-text">
          <span className="story-kicker">A relatable story</span>
          <h3>“I wish someone<br />noticed sooner.”</h3>
          <p>
            From the outside, everything can look peaceful. Sundu is built around a simple thought: paying attention to small changes can help us care better.
          </p>
          <span className="story-signoff">A small fish. A lasting reason.</span>
        </div>
        <figure className="story-photo">
          <img
            src="/media/goldfish-story.webp?v=2"
            alt="Goldfish swimming in its aquarium"
            loading="lazy"
            decoding="async"
          />
          <figcaption className="story-label"><span /> A life worth noticing</figcaption>
        </figure>
      </div>

      <div className="steps-intro">
        <span className="eyebrow">Our solution</span>
        <h3>Three steps. A clearer picture.</h3>
        <p>From your video to observations you can act on.</p>
      </div>

      <div className="steps-grid">
        {steps.map((step, index) => (
          <motion.article
            className="step-card"
            key={step.n}
            initial={reduce ? false : { opacity: 0, y: 26 }}
            whileInView={reduce ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.28 }}
            whileHover={reduce ? undefined : { y: -7, scale: 1.012 }}
            transition={reduce ? { duration: 0 } : { duration: 0.52, delay: index * 0.08, ease: [0.22, 1, 0.36, 1] }}
          >
            <div className="step-card-top">
              <span>{step.n} / 03</span>
              <span className="step-symbol">{step.icon}</span>
            </div>
            <h4>{step.title}</h4>
            <p>{step.text}</p>
            <div className="step-helper"><span />{step.helper}</div>
            {index < 2 && <div className="step-connector"><ArrowRight size={18} /></div>}
          </motion.article>
        ))}
      </div>

      <div className="solution-cta">
        <span>Curious what your video could tell you?</span>
        <Link to="/app/login" className="text-link">
          Try Sundu <ArrowRight size={16} />
        </Link>
      </div>
    </section>
  );
}

function FeatureArtwork({ visual, Icon }: { visual: string; Icon: typeof Fish }) {
  if (visual === 'storage') {
    return (
      <div className="feature-folder-stage">
        <Folder
          label="Video library"
          items={[
            { title: 'Original clips', description: 'Uploaded footage' },
            { title: 'Analysis', description: 'Observed behaviour' },
            { title: 'History', description: 'Saved results' }
          ]}
          color="#0D72CD"
          paperColor="#EAF5FF"
          variant="solid"
          theme="light"
          size={0.82}
          draggable={false}
          tilt={0.18}
          bounce={0.28}
        />
      </div>
    );
  }

  return (
    <div className={`feature-art feature-art-${visual}`}>
      <div className="feature-art-orbit" />
      <div className="feature-art-icon"><Icon size={34} strokeWidth={1.55} /></div>
      {visual === 'scan' && <div className="scan-squares" aria-hidden="true"><i /><i /><i /><i /></div>}
      {visual === 'track' && <div className="track-path" aria-hidden="true"><i /><i /><i /></div>}
      {visual === 'pulse' && (
        <svg className="pulse-graphic" viewBox="0 0 220 70" aria-hidden="true">
          <path d="M4 42 H46 L62 42 L76 16 L91 56 L106 34 L120 42 H216" />
        </svg>
      )}
      {visual === 'alert' && <div className="alert-chip"><span /> Observation noted</div>}
      {visual === 'history' && <div className="history-bars" aria-hidden="true"><i /><i /><i /><i /><i /><i /><i /></div>}
    </div>
  );
}

function FeatureCard({ feature }: { feature: (typeof features)[number] }) {
  const Icon = feature.icon;
  return (
    <div className="feature-card-inner">
      <div className="feature-visual">
        <span className="feature-index">{feature.number}</span>
        <FeatureArtwork visual={feature.visual} Icon={Icon} />
        <span className="feature-watermark">SUNDU</span>
      </div>
      <div className="feature-copy">
        <span className="feature-overline">FEATURE {feature.number}</span>
        <h3>{feature.title}</h3>
        <p>{feature.text}</p>
        <small>{feature.detail}</small>
      </div>
    </div>
  );
}

function Features() {
  const reduce = useReducedMotion();
  return (
    <section className="section features-section" id="features">
      <div className="features-glow features-glow-one" aria-hidden="true" />
      <div className="features-glow features-glow-two" aria-hidden="true" />
      <div className="section-heading section-heading-center">
        <span className="eyebrow">What Sundu brings together</span>
        <h2>Thoughtful tools.<br /><em>Gentler care.</em></h2>
        <p>
          Each part has a purpose. Together, they turn a short clip into a more useful picture of fish behaviour.
        </p>
      </div>

      <div className="feature-stack-desktop">
        <ScrollStack
          className="feature-scroll"
          itemDistance={232}
          itemStackDistance={24}
          stackPosition={108}
          itemScale={0.035}
          baseScale={0.96}
          dimAmount={0.24}
          blurAmount={0}
          tiltAmount={0}
          rotationAmount={0}
          holdDistance={190}
          smoothScroll
          useWindowScroll
        >
          {features.map(feature => (
            <ScrollStackItem
              key={feature.number}
              itemClassName="feature-stack-item"
              style={{ height: '360px', background: 'transparent', borderRadius: '28px', boxShadow: 'none' }}
            >
              <GlassSurface
                className="feature-glass-surface"
                width="100%"
                height="100%"
                borderRadius={28}
                borderWidth={0.1}
                brightness={97}
                opacity={0.88}
                blur={16}
                displace={0}
                backgroundOpacity={0.3}
                saturation={1.14}
                distortionScale={0}
                redOffset={0}
                greenOffset={0}
                blueOffset={0}
              >
                <FeatureCard feature={feature} />
              </GlassSurface>
            </ScrollStackItem>
          ))}
        </ScrollStack>
      </div>

      <div className="feature-stack-mobile">
        {features.map((feature, index) => (
          <motion.article
            className="feature-mobile-card"
            key={feature.number}
            initial={reduce ? false : { opacity: 0, y: 24 }}
            whileInView={reduce ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.16 }}
            whileHover={reduce ? undefined : { y: -4 }}
            transition={reduce ? { duration: 0 } : { duration: 0.48, delay: index * 0.045 }}
          >
            <FeatureCard feature={feature} />
          </motion.article>
        ))}
      </div>

      <p className="feature-footnote">
        <ShieldCheck size={15} /> Behaviour scores are indicators for observation, not veterinary diagnoses.
      </p>
    </section>
  );
}

function About() {
  const socialItems = [
    {
      icon: <Linkedin />,
      label: 'LinkedIn',
      href: 'https://www.linkedin.com/in/c-yogeetha',
      target: '_blank',
      color: 'blue'
    },
    {
      icon: <Github />,
      label: 'GitHub',
      href: 'https://github.com/c-yogeetha',
      target: '_blank',
      color: 'graphite'
    }
  ];

  return (
    <section className="section about-section" id="about">
      <SpotlightCard
        className="about-card-spotlight"
        theme="light"
        spotlightColor="#50D6EC"
        intensity={0.24}
        spotlightSize={300}
        softness={0.82}
        borderGlow={0.3}
        proximity={100}
        ambient={false}
        flare={false}
        grain={0}
      >
        <div className="about-card-content">
          <div className="about-photo-column">
            <figure className="about-photo-frame">
              <img
                src="/media/yogeetha-portrait.webp"
                alt="C. Yogeetha, creator of Sundu"
                loading="lazy"
                decoding="async"
              />
              <figcaption><span className="about-caption-dot" /> THE PERSON BEHIND SUNDU</figcaption>
            </figure>
            <div className="about-photo-note">
              <span className="about-photo-note-line" />
              <span>A little world in motion</span>
            </div>
          </div>

          <div className="about-copy">
            <span className="eyebrow">About Sundu</span>
            <h2>Built from a bond.<br /><em>Made to care.</em></h2>
            <p>
              Sundu began with a small fish and a very human feeling: wanting to understand what a pet cannot say.
            </p>
            <p>
              This project is being built to make fish behaviour easier to observe through video analysis, while keeping the limits of automated interpretation clear.
            </p>
            <div className="about-project">
              <span>WHAT I'M BUILDING</span>
              <strong>Sundu</strong>
              <small>Video-based goldfish behaviour observation</small>
            </div>
            <GlassIcons
              className="about-glass-icons"
              items={socialItems}
              size={58}
              gap={18}
              columns={2}
              roundness={18}
              refraction={0.45}
              bevel={0.14}
              dispersion={0.1}
              frost={0.38}
              shine={0.34}
              tint="#50D6EC"
              tintOpacity={0.24}
              iconColor="#0B2A4A"
              plate="tilt"
              tilt={5}
              spread={0.14}
              hover="lift"
              labels="always"
              intro={false}
              theme="light"
            />
            <span className="about-signature">— C. Yogeetha</span>
          </div>
        </div>
      </SpotlightCard>

      <div className="about-bottom">
        <span>For the little lives that make a big difference.</span>
        <span className="about-heart">Made with care <Heart size={14} /></span>
      </div>
    </section>
  );
}

function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-main">
        <Brand light />
        <p>Notice the little things.<br />Care a little better.</p>
        <Link className="footer-cta" to="/app/login">
          Step inside <ArrowRight size={16} />
        </Link>
      </div>
      <div className="footer-bottom">
        <span>© {new Date().getFullYear()} Sundu. Built with care.</span>
        <span>Video-based observation · Goldfish first</span>
        <a href="#home">Back to top ↑</a>
      </div>
    </footer>
  );
}

export default function PublicSite() {
  return (
    <div className="public-site">
      <Header />
      <main>
        <Hero />
        <Solution />
        <Features />
        <About />
      </main>
      <Footer />
    </div>
  );
}
