import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
  ArrowDown, ArrowRight, Bell, ChartNoAxesCombined, Fish, Heart,
  Layers3, LockKeyhole, Menu, ScanSearch, ShieldCheck,
  X, Github, Linkedin
} from 'lucide-react';
import { Link } from 'react-router-dom';
import Brand from '../components/Brand';
import Waves from '../components/Waves';
import GlassIcons from '../components/reactbits/GlassIcons';
import ScrollStack, { ScrollStackItem } from '../components/reactbits/ScrollStack';
import SpotlightCard from '../components/reactbits/SpotlightCard';

const Folder = lazy(() => import('../components/reactbits/Folder'));
const Dither = lazy(() => import('../components/reactbits/Dither'));
const LiquidEther = lazy(() => import('../components/reactbits/LiquidEther'));

function DeferredMount({
  className,
  children,
  rootMargin = '520px 0px',
  decorative = false
}: {
  className: string;
  children: ReactNode;
  rootMargin?: string;
  decorative?: boolean;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    if (!('IntersectionObserver' in window)) {
      setReady(true);
      return;
    }

    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setReady(true);
        observer.disconnect();
      }
    }, { rootMargin });

    observer.observe(host);
    return () => observer.disconnect();
  }, [rootMargin]);

  return (
    <div ref={hostRef} className={className} aria-hidden={decorative || undefined}>
      {ready ? children : null}
    </div>
  );
}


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
    detail: 'Designed to prepare video frames and check clip quality before the fish-detection model analyses them.',
    icon: ScanSearch,
    visual: 'scan'
  },
  {
    number: '02',
    title: 'Behaviour tracking',
    text: 'Follow individual fish and observe how their movement changes over time.',
    detail: 'The planned tracking stage follows individual fish and measures movement features such as speed and direction changes.',
    icon: Fish,
    visual: 'track'
  },
  {
    number: '03',
    title: 'Stress detection',
    text: 'Bring possible stress signs into view through measurable behaviour.',
    detail: 'The planned behaviour score will highlight patterns that may deserve a closer look. It is not a veterinary diagnosis.',
    icon: ChartNoAxesCombined,
    visual: 'pulse'
  },
  {
    number: '04',
    title: 'Alert system',
    text: 'Bring notable events, possible causes and suggested actions together.',
    detail: 'When the analysis pipeline is connected, notable observations can be recorded with context and possible next steps.',
    icon: Bell,
    visual: 'alert'
  },
  {
    number: '05',
    title: 'Stress history & prediction',
    text: 'Build a record of earlier observations and look for patterns across uploaded clips.',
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
      <div className="nav-glass-surface">
      <div className="nav-shell">
        <Brand />
        <nav className={`desktop-nav ${open ? 'nav-open' : ''}`} aria-label="Main navigation">
          {navItems.map(item => (
            <a key={item.href} href={item.href} onClick={() => setOpen(false)}>
              {item.label}
            </a>
          ))}
          <Link to="/app/login" target="_blank" rel="noopener noreferrer" className="nav-try mobile-nav-try">
            Try it out <ArrowUpRight />
          </Link>
        </nav>
        <div className="nav-actions">
          <Link to="/app/login" target="_blank" rel="noopener noreferrer" className="nav-try">
            Try it out <ArrowUpRight />
          </Link>
          <Link to="/app/login" target="_blank" rel="noopener noreferrer" className="nav-signin">Sign in</Link>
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
      </div>
    </header>
  );
}

function Hero() {
  const reduce = useReducedMotion();
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || reduce) return;

    let timer: number | undefined;
    const schedulePlayback = () => {
      if (document.visibilityState !== 'visible' || timer !== undefined) return;
      timer = window.setTimeout(() => {
        timer = undefined;
        if (document.visibilityState !== 'visible') return;
        video.src = '/media/Sundu_whale_hero.mp4';
        video.load();
        void video.play().catch(() => undefined);
      }, 650);
    };

    schedulePlayback();
    document.addEventListener('visibilitychange', schedulePlayback);
    return () => {
      document.removeEventListener('visibilitychange', schedulePlayback);
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [reduce]);

  return (
    <section className="hero hero-video" id="home">
      <div className="hero-video-background" aria-hidden="true">
        <video
          ref={videoRef}
          className="hero-background-video"
          autoPlay
          muted
          loop
          playsInline
          preload="none"
          poster="/media/whale-hero-poster.webp"
          disablePictureInPicture
          tabIndex={-1}
        />
        <div className="hero-video-overlay" />
        <div className="hero-video-vignette" />
      </div>


      <div className="hero-inner hero-inner-video">
        <motion.div
          className="hero-copy hero-copy-video"
          initial={reduce ? false : { opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.72 }}
        >
          <h1>Every little<br /><em>movement</em> matters.</h1>
          <p className="hero-lede hero-lede-light">
            Fish cannot tell us when something feels wrong. Sundu helps you notice the little changes in their behaviour, one video at a time.
          </p>
          <div className="hero-buttons">
            <Link className="button button-primary" to="/app/login" target="_blank" rel="noopener noreferrer">
              Try it out <ArrowRight size={17} />
            </Link>
            <a className="button button-glass" href="#solution">
              Discover Sundu <ArrowDown size={16} />
            </a>
          </div>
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
    { n: '02', title: 'Processing', text: 'The clip is prepared for analysis. Fish detection and tracking become available when the validated model is connected.', helper: 'A little patience while we look closer.', icon: '◌' },
    { n: '03', title: 'Understand', text: 'When model analysis is available, review the annotated video, observed behaviour and possible next steps.', helper: 'Clear observations, with limitations made visible.', icon: '↗' }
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
        <Link to="/app/login" target="_blank" rel="noopener noreferrer" className="text-link">
          Try Sundu <ArrowRight size={16} />
        </Link>
      </div>
    </section>
  );
}

function FeatureArtwork({ visual, Icon }: { visual: string; Icon: typeof Fish }) {
  return (
    <div className={`feature-art feature-art-${visual}`}>
      {visual !== 'storage' && <div className="feature-art-orbit" />}
      {visual !== 'storage' && <div className="feature-art-icon"><Icon size={34} strokeWidth={1.55} /></div>}
      {visual === 'scan' && <div className="scan-squares" aria-hidden="true"><i /><i /><i /><i /></div>}
      {visual === 'track' && <div className="track-path" aria-hidden="true"><i /><i /><i /></div>}
      {visual === 'pulse' && (
        <svg className="pulse-graphic" viewBox="0 0 220 70" aria-hidden="true">
          <path d="M4 42 H46 L62 42 L76 16 L91 56 L106 34 L120 42 H216" />
        </svg>
      )}
      {visual === 'alert' && <div className="alert-chip"><span /> Observation noted</div>}
      {visual === 'history' && <div className="history-bars" aria-hidden="true"><i /><i /><i /><i /><i /><i /><i /></div>}
      {visual === 'storage' && (
        <div className="feature-folder-animation">
          <DeferredMount className="feature-folder-load" rootMargin="430px 0px">
            <Suspense fallback={<div className="feature-folder-placeholder" aria-hidden="true" />}>
              <Folder
              label="Smart storage"
              items={[
                { title: 'Original clips', description: 'Uploaded videos' },
                { title: 'Analysis results', description: 'Saved observations' },
                { title: 'Care notes', description: 'Tank history' }
              ]}
              color="#0F3774"
              paperColor="#EAF2FB"
              variant="solid"
              theme="light"
              size={0.62}
              openOn="click"
              layout="spread"
              draggable={false}
              tilt={0.1}
              bounce={0.2}
                intro
              />
            </Suspense>
          </DeferredMount>
        </div>
      )}
    </div>
  );
}

function FeatureCard({ feature, className = '' }: { feature: (typeof features)[number]; className?: string }) {
  const Icon = feature.icon;
  return (
    <div className={className ? "feature-card-inner " + className : "feature-card-inner"}>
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
  const [isMobile, setIsMobile] = useState(() => window.matchMedia('(max-width: 760px)').matches);

  useEffect(() => {
    const media = window.matchMedia('(max-width: 760px)');
    const update = () => setIsMobile(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);
  return (
    <section className="section features-section" id="features">
      <DeferredMount className="features-dither-mount" decorative>
        <Suspense fallback={null}>
          <Dither
            className="features-dither"
            waveSpeed={0.022}
            waveFrequency={1.9}
            waveAmplitude={0.12}
            waveColor="#75A9D8"
            backgroundColor="transparent"
            colorNum={3}
            pixelSize={5}
            disableAnimation
            enableMouseInteraction
            mouseRadius={0.42}
            ditherMode="bayer4"
            scale={1.15}
            contrast={0.74}
            brightness={0}
            mouseEffect="ripple"
            mouseStrength={0.34}
            trail={0.48}
            clickRipple
            intro={false}
            dpr={0.78}
          />
        </Suspense>
      </DeferredMount>
      <div className="section-heading section-heading-center">
        <span className="eyebrow">What Sundu brings together</span>
        <h2>Thoughtful tools.<br /><em>Gentler care.</em></h2>
        <p>
          Each part has a purpose. Together, they turn a short clip into a more useful picture of fish behaviour.
        </p>
      </div>

      {!isMobile && <div className="feature-stack-desktop">
        <ScrollStack
          className="feature-scroll"
          itemDistance={214}
          itemStackDistance={22}
          stackPosition={116}
          itemScale={0.035}
          baseScale={0.96}
          dimAmount={0}
          blurAmount={0}
          tiltAmount={0}
          rotationAmount={0}
          holdDistance={190}
          smoothScroll={false}
          useWindowScroll
        >
          {features.map(feature => (
            <ScrollStackItem
              key={feature.number}
              itemClassName="feature-stack-item"
              style={{
                height: '350px',
                padding: 0,
                background: '#FFFFFF',
                color: '#0F3774',
                border: '1px solid #D8E5F1',
                borderRadius: '26px',
                boxShadow: '0 18px 44px rgba(15, 55, 116, 0.12)'
              }}
            >
              <FeatureCard feature={feature} className="feature-stack-card-content" />
            </ScrollStackItem>
          ))}
        </ScrollStack>
      </div>}

      {isMobile && <div className="feature-grid feature-grid-mobile">
        {features.map((feature, index) => (
          <motion.article
            className="feature-card"
            key={feature.number}
            initial={reduce ? false : { opacity: 0, y: 22 }}
            whileInView={reduce ? undefined : { opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.18 }}
            whileHover={reduce ? undefined : { y: -5 }}
            transition={reduce ? { duration: 0 } : { duration: 0.46, delay: (index % 2) * 0.07, ease: [0.22, 1, 0.36, 1] }}
          >
            <FeatureCard feature={feature} />
          </motion.article>
        ))}
      </div>}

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
      <DeferredMount className="about-liquid-backdrop" decorative rootMargin="480px 0px">
        <Suspense fallback={null}>
          <LiquidEther
            colors={['#0F3774', '#2E78BD', '#8CCDE8']}
            intensity={0.24}
            mouseForce={6}
            cursorSize={100}
            persistence={0.9}
            viscosity={0.08}
            resolution={0.15}
            bounceEdges
            clickBurst
            autoDemo={false}
            autoSpeed={0.18}
            autoIntensity={0.3}
            autoResumeDelay={1400}
            intro
            backgroundColor="transparent"
            maxDevicePixelRatio={0.82}
          />
        </Suspense>
      </DeferredMount>
      <SpotlightCard
        className="about-card-spotlight"
        theme="light"
        spotlightColor="#0F3774"
        intensity={0.14}
        spotlightSize={270}
        softness={0.88}
        borderGlow={0.26}
        proximity={110}
        smoothing={0.24}
        flare
        grain={0.025}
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
              tint="#0F3774"
              tintOpacity={0.24}
              iconColor="#0F3774"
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
        <Link className="footer-cta" to="/app/login" target="_blank" rel="noopener noreferrer">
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
