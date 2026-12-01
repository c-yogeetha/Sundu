import { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { ArrowDown, ArrowRight, Bell, ChartNoAxesCombined, Fish, Heart, Layers3, LockKeyhole, Menu, ScanSearch, ShieldCheck, Sparkles, Waves as WavesIcon, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import Brand from '../components/Brand';
import BubbleTrail from '../components/BubbleTrail';
import GoldfishArt from '../components/GoldfishArt';
import Waves from '../components/Waves';

const navItems = [{ label: 'Home', href: '#home' }, { label: 'Our Solution', href: '#solution' }, { label: 'Features', href: '#features' }, { label: 'About', href: '#about' }];
const features = [
  { number: '01', title: 'AI processing', text: 'Video preparation and fish detection form the starting point of every analysis.', detail: 'The processing pipeline prepares frames, checks video quality and identifies fish for downstream analysis.', icon: ScanSearch },
  { number: '02', title: 'Behaviour tracking', text: 'Follow individual fish and observe how their movement changes over time.', detail: 'Track identities and calculate movement features such as speed and direction changes.', icon: Fish },
  { number: '03', title: 'Stress detection', text: 'Highlight possible stress signs from measured behaviour—not unexplained labels.', detail: 'A configurable behaviour score highlights patterns that may deserve a closer look. It is not a veterinary diagnosis.', icon: ChartNoAxesCombined },
  { number: '04', title: 'Alert system', text: 'Bring notable events and their possible causes into view.', detail: 'Events can be recorded with the observed behaviour, a possible cause and a suggested action.', icon: Bell },
  { number: '05', title: 'Stress history & prediction', text: 'Keep a record of past observations and look for patterns across uploads.', detail: 'Any prediction is based on saved history—not live forecasting—and needs enough reliable observations.', icon: Layers3 },
  { number: '06', title: 'Smart storage', text: 'Keep uploaded clips and analysis outputs organised.', detail: 'Manage saved videos, review stored results and remove clips when they are no longer needed.', icon: LockKeyhole },
];

function Header() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 12);
    update(); window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);
  return (
    <header className={`site-header ${scrolled ? 'site-header-scrolled' : ''}`}>
      <div className="nav-shell">
        <Brand />
        <nav className={`desktop-nav ${open ? 'nav-open' : ''}`} aria-label="Main navigation">
          {navItems.map(item => <a key={item.href} href={item.href} onClick={() => setOpen(false)}>{item.label}</a>)}
          <a href="/app/login" target="_blank" rel="noreferrer" className="nav-try">Try it out <ArrowUpRight /></a>
        </nav>
        <div className="nav-actions"><Link to="/app/login" target="_blank" className="nav-signin">Sign in</Link><button className="mobile-menu" aria-label={open ? 'Close menu' : 'Open menu'} onClick={() => setOpen(v => !v)}>{open ? <X /> : <Menu />}</button></div>
      </div>
    </header>
  );
}

function ArrowUpRight() { return <ArrowRight size={15} className="arrow-diagonal" />; }

function Hero() {
  const reduce = useReducedMotion();
  return (
    <section className="hero" id="home">
      <div className="hero-orb orb-one"/><div className="hero-orb orb-two"/>
      <div className="hero-inner">
        <motion.div className="hero-copy" initial={reduce ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .7 }}>
          <span className="eyebrow"><span className="eyebrow-dot"/> A little closer to their world</span>
          <h1>Every little<br/><em>movement</em> matters.</h1>
          <p className="hero-lede">Fish cannot tell us when something feels wrong. Sundu helps you notice the little changes in their behaviour, one video at a time.</p>
          <div className="hero-buttons"><a className="button button-primary" href="/app/login" target="_blank" rel="noreferrer">Try it out <ArrowRight size={17}/></a><a className="button button-quiet" href="#solution">Discover Sundu <ArrowDown size={16}/></a></div>
          <div className="hero-note"><Heart size={15}/> Made with care for the ones who cannot ask for it.</div>
        </motion.div>
        <motion.div className="hero-art-wrap" initial={reduce ? false : { opacity: 0, scale: .92, x: 20 }} animate={{ opacity: 1, scale: 1, x: 0 }} transition={{ duration: .85, delay: .12 }}>
          <div className="hero-art-glow"/><div className="hero-art-card"><GoldfishArt/><span className="art-caption"><span className="caption-pulse"/> A closer look at everyday behaviour</span></div>
          <div className="floating-tag tag-top"><WavesIcon size={15}/> Behaviour, observed</div><div className="floating-tag tag-bottom"><Sparkles size={15}/> Small signs matter</div>
        </motion.div>
      </div>
      <div className="hero-bottom-line"><span>Observe</span><i/><span>Understand</span><i/><span>Care</span></div>
      <Waves />
    </section>
  );
}

function Solution() {
  const steps = [
    { n: '01', title: 'Upload', text: 'Choose a clip from your device and tell us a little about the tank.', helper: 'Your video stays at the centre of the process.', icon: '↑' },
    { n: '02', title: 'Processing', text: 'The video is prepared, fish are detected and their movement is followed.', helper: 'A little patience while we look closer.', icon: '◌' },
    { n: '03', title: 'Understand', text: 'Review the annotated video, observed behaviour and possible next steps.', helper: 'Clear observations, with limitations made visible.', icon: '↗' },
  ];
  return (
    <section className="section solution-section" id="solution">
      <div className="section-heading"><span className="eyebrow">Our solution</span><h2>They look fine.<br/><em>But are they?</em></h2><p>Fish often hide signs of discomfort. A familiar swimming pattern can change long before we notice it by simply looking into the tank.</p></div>
      <div className="story-panel"><div className="story-text"><span className="story-kicker">A relatable story</span><h3>“I wish someone<br/>noticed sooner.”</h3><p>From the outside, everything can look peaceful. Sundu is built around a simple thought: paying attention to small changes can help us care better.</p><span className="story-signoff">A small fish. A lasting reason.</span></div><div className="story-art"><div className="story-art-circle"/><GoldfishArt sad/><span className="story-label">Looks okay from here…</span></div></div>
      <div className="steps-intro"><span className="eyebrow">Our solution</span><h3>Three steps. A clearer picture.</h3><p>From your video to observations you can act on.</p></div>
      <div className="steps-grid">{steps.map((step, i) => <motion.article className="step-card" key={step.n} whileHover={{ y: -7 }} transition={{ duration: .22 }}><div className="step-card-top"><span>{step.n} / 03</span><span className="step-symbol">{step.icon}</span></div><h4>{step.title}</h4><p>{step.text}</p><div className="step-helper"><span/>{step.helper}</div>{i < 2 && <div className="step-connector"><ArrowRight size={18}/></div>}</motion.article>)}</div>
      <div className="solution-cta"><span>Curious what your video could tell you?</span><a href="/app/login" target="_blank" rel="noreferrer" className="text-link">Try Sundu <ArrowRight size={16}/></a></div>
    </section>
  );
}

function Features() {
  return (
    <section className="section features-section" id="features">
      <div className="section-heading section-heading-center"><span className="eyebrow">What Sundu brings together</span><h2>Thoughtful tools.<br/><em>Gentler care.</em></h2><p>Each part has a purpose. Together, they turn a short clip into a more useful picture of fish behaviour.</p></div>
      <div className="feature-deck">{features.map((feature, index) => { const Icon = feature.icon; return <motion.article className="feature-card" key={feature.number} style={{ top: `calc(112px + ${index * 13}px)` }} initial={{ opacity: 0, y: 28 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, amount: .18 }} transition={{ duration: .48, delay: (index % 3) * .07 }}><div className="feature-visual"><span className="feature-index">{feature.number}</span><div className="feature-icon"><Icon size={27} strokeWidth={1.7}/></div><div className="feature-visual-lines"><i/><i/><i/></div><span className="feature-watermark">SUNDU</span></div><div className="feature-copy"><h3>{feature.title}</h3><p>{feature.text}</p><small>{feature.detail}</small></div></motion.article>; })}</div>
      <p className="feature-footnote"><ShieldCheck size={15}/> Behaviour scores are indicators for observation, not veterinary diagnoses.</p>
    </section>
  );
}

function About() {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    // Muted inline playback is the most reliable autoplay configuration.
    video.muted = true;
    video.defaultMuted = true;
    video.loop = true;
    video.playsInline = true;

    const resumePlayback = () => {
      if (document.visibilityState !== 'visible') return;
      if (video.ended) video.currentTime = 0;
      if (video.paused) {
        void video.play().catch(() => {
          // Browsers can defer autoplay until the first user gesture.
        });
      }
    };

    const restartAtEnd = () => {
      video.currentTime = 0;
      void video.play().catch(() => {});
    };

    const handlePause = () => {
      // Recover if the browser pauses the media while this page remains active.
      if (document.visibilityState === 'visible') {
        window.setTimeout(resumePlayback, 100);
      }
    };

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') resumePlayback();
    };

    video.addEventListener('ended', restartAtEnd);
    video.addEventListener('pause', handlePause);
    document.addEventListener('visibilitychange', handleVisibility);
    document.addEventListener('pointerdown', resumePlayback, { passive: true });
    window.addEventListener('focus', resumePlayback);
    window.addEventListener('pageshow', resumePlayback);

    resumePlayback();

    return () => {
      video.removeEventListener('ended', restartAtEnd);
      video.removeEventListener('pause', handlePause);
      document.removeEventListener('visibilitychange', handleVisibility);
      document.removeEventListener('pointerdown', resumePlayback);
      window.removeEventListener('focus', resumePlayback);
      window.removeEventListener('pageshow', resumePlayback);
    };
  }, []);

  return (
    <section className="section about-section" id="about">
      <div className="about-card">
        <div className="about-media">
          <figure className="about-photo-frame">
            <img
              src="/media/yogeetha-portrait.webp"
              alt="C. Yogeetha, creator of Sundu"
              loading="lazy"
              decoding="async"
            />
            <figcaption><span className="about-caption-dot" /> THE PERSON BEHIND SUNDU</figcaption>
          </figure>

          <div className="about-video-frame">
            <video
              ref={videoRef}
              className="about-loop-video"
              autoPlay
              muted
              loop
              playsInline
              preload="auto"
              disablePictureInPicture
              controls={false}
              aria-label="Aquarium footage playing continuously"
            >
              <source src="/media/aquarium-loop.mp4" type="video/mp4" />
              Your browser does not support embedded video.
            </video>
            <div className="about-video-caption">
              <WavesIcon size={13} />
              <span>A little world in motion</span>
              <i aria-hidden="true" />
            </div>
          </div>
        </div>

        <div className="about-copy">
          <span className="eyebrow">About Sundu</span>
          <h2>Built from a bond.<br/><em>Made to care.</em></h2>
          <p>Sundu began with a small fish and a very human feeling: wanting to understand what a pet cannot say.</p>
          <p>This project is being built to make fish behaviour easier to observe through video analysis, while keeping the limits of automated interpretation clear.</p>
          <div className="about-links">
            <a href="https://www.linkedin.com/in/c-yogeetha" target="_blank" rel="noreferrer">LinkedIn <ArrowUpRight/></a>
            <a href="https://github.com/c-yogeetha" target="_blank" rel="noreferrer">GitHub <ArrowUpRight/></a>
          </div>
          <div className="about-project">
            <span>WHAT I'M BUILDING</span>
            <strong>Sundu</strong>
            <small>Video-based goldfish behaviour observation</small>
          </div>
          <span className="about-signature">— C. Yogeetha</span>
        </div>
      </div>
      <div className="about-bottom">
        <span>For the little lives that make a big difference.</span>
        <span className="about-heart">Made with care <Heart size={14}/></span>
      </div>
    </section>
  );
}

function Footer() {
  return <footer className="site-footer"><div className="footer-main"><Brand light/><p>Notice the little things.<br/>Care a little better.</p><a className="footer-cta" href="/app/login" target="_blank" rel="noreferrer">Step inside <ArrowRight size={16}/></a></div><div className="footer-bottom"><span>© {new Date().getFullYear()} Sundu. Built with care.</span><span>Video-based observation · Goldfish first</span><a href="#home">Back to top ↑</a></div></footer>;
}

export default function PublicSite() {
  return <><BubbleTrail/><Header/><main><Hero/><Solution/><Features/><About/></main><Footer/></>;
}
